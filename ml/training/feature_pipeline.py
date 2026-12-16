from datetime import timedelta
from typing import Tuple

import pandas as pd
from sqlalchemy.orm import Session
from app.models import Customer, LoanApplication, Loan, Repayment
from data.generation.credit_and_loan_generator import CreditAndLoanGenerator

# Target: 90+ days past due within 180 days of disbursal.
# An installment has to fall due by day 90 to be able to reach 90 DPD by day 180.
OUTCOME_WINDOW_DAYS = 180
DEFAULT_DPD = 90


class CreditFeaturePipeline:
    """
    Prepares training features and labels for credit-risk default prediction.

    Labels come only from observed repayments. An application has no label (NaN) when
    it was never disbursed, or when its loan is younger than the outcome window: a
    two-month-old loan that has not defaulted is not a good outcome, just an unknown one.
    Customer segment is deliberately not a feature; see docs/ml-model-card.md.
    """
    FEATURE_COLUMNS = [
        "monthly_income",
        "credit_score",
        "debt_to_income_ratio",
        "requested_amount",
        "requested_tenure_months",
        "loan_to_income_ratio",
        "estimated_emi_to_income_ratio",
        "channel_organic",
        "channel_paid_search",
        "channel_aggregators",
        "channel_partner_referral"
    ]

    @classmethod
    def _observed_outcomes(cls, db: Session) -> pd.DataFrame:
        """application_id, disbursal_date, target_default for loans past the outcome window."""
        missed = db.query(Repayment.loan_id, Repayment.due_date, Repayment.days_past_due)\
            .filter(Repayment.repayment_status == "Missed").all()
        columns = ["application_id", "disbursal_date", "target_default"]
        if not missed:
            return pd.DataFrame(columns=columns)

        # A missed installment keeps ageing, so due date + DPD is the data's as-of date.
        as_of = max(m.due_date + timedelta(days=m.days_past_due) for m in missed)
        first_missed = {}
        for m in missed:
            if m.loan_id not in first_missed or m.due_date < first_missed[m.loan_id]:
                first_missed[m.loan_id] = m.due_date

        latest_due = timedelta(days=OUTCOME_WINDOW_DAYS - DEFAULT_DPD)
        rows = []
        for loan in db.query(Loan.id, Loan.application_id, Loan.disbursal_date).all():
            if (as_of - loan.disbursal_date).days < OUTCOME_WINDOW_DAYS:
                continue
            miss = first_missed.get(loan.id)
            defaulted = miss is not None and miss - loan.disbursal_date <= latest_due
            rows.append((loan.application_id, loan.disbursal_date, int(defaulted)))
        return pd.DataFrame(rows, columns=columns)

    @classmethod
    def extract_dataset_from_db(cls, db: Session) -> pd.DataFrame:
        """
        Application-time features for every applicant, plus target_default:
        1 = defaulted, 0 = repaid, NaN = outcome not observed.
        """
        records = db.query(
            LoanApplication.id.label("application_id"),
            LoanApplication.created_at,
            LoanApplication.requested_amount,
            LoanApplication.requested_tenure_months,
            LoanApplication.acquisition_channel,
            Customer.monthly_income,
            Customer.credit_score,
            Customer.debt_to_income_ratio,
        ).join(Customer, LoanApplication.customer_id == Customer.id).all()

        rows = []
        for r in records:
            # Calculate application-time feature engineered variables
            annual_income = r.monthly_income * 12.0
            lti = r.requested_amount / annual_income if annual_income > 0 else 1.0
            
            # Estimated monthly EMI assuming benchmark rate
            emi = CreditAndLoanGenerator.calculate_monthly_emi(
                principal=r.requested_amount,
                annual_rate_pct=14.0,
                tenure_months=r.requested_tenure_months
            )
            emi_to_income = (emi / r.monthly_income) if r.monthly_income > 0 else 1.0

            rows.append({
                "application_id": r.application_id,
                "created_at": r.created_at,
                "monthly_income": float(r.monthly_income),
                "credit_score": float(r.credit_score if r.credit_score > 0 else 610), # Impute blank bureau
                "debt_to_income_ratio": float(r.debt_to_income_ratio),
                "requested_amount": float(r.requested_amount),
                "requested_tenure_months": int(r.requested_tenure_months),
                "loan_to_income_ratio": float(lti),
                "estimated_emi_to_income_ratio": float(emi_to_income),
                "channel_organic": 1 if r.acquisition_channel == "Organic" else 0,
                "channel_paid_search": 1 if r.acquisition_channel == "Paid Search" else 0,
                "channel_aggregators": 1 if r.acquisition_channel == "Aggregators" else 0,
                "channel_partner_referral": 1 if r.acquisition_channel == "Partner Referral" else 0,
            })

        df = pd.DataFrame(rows).merge(cls._observed_outcomes(db), on="application_id", how="left")
        df["target_default"] = df["target_default"].astype(float)
        df = df.sort_values(by="created_at").reset_index(drop=True)
        return df

    @classmethod
    def temporal_train_test_split(
        cls,
        df: pd.DataFrame,
        train_ratio: float = 0.75
    ) -> Tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
        """
        Keeps only loans with an observed outcome and splits them by disbursal date:
        the model trains on older loans and is tested on newer ones.
        """
        labelled = df[df["target_default"].notna()].sort_values(["disbursal_date", "application_id"])
        split_idx = int(len(labelled) * train_ratio)
        train_df, test_df = labelled.iloc[:split_idx], labelled.iloc[split_idx:]

        return (
            train_df[cls.FEATURE_COLUMNS], test_df[cls.FEATURE_COLUMNS],
            train_df["target_default"].astype(int), test_df["target_default"].astype(int),
        )
