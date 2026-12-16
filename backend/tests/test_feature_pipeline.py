from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.session import SessionLocal
from app.models import Loan, Repayment
from ml.training.feature_pipeline import CreditFeaturePipeline

AS_OF = datetime(2026, 10, 1)


@pytest.fixture
def db():
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture
def loans_db():
    """Only the two tables the labels are built from."""
    engine = create_engine("sqlite://")
    for model in (Loan, Repayment):
        model.__table__.create(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()


def _add_loan(session, loan_id, age_days, missed=()):
    disbursed = AS_OF - timedelta(days=age_days)
    session.add(Loan(id=loan_id, application_id=loan_id, customer_id=loan_id, principal_amount=1000.0,
                     annual_interest_rate=14.0, tenure_months=12, monthly_emi=90.0, disbursal_date=disbursed,
                     loan_status="Active", outstanding_principal=1000.0))
    for n in range(1, 13):
        due = disbursed + timedelta(days=30 * n)
        if due > AS_OF:
            break
        is_missed = n in missed
        session.add(Repayment(loan_id=loan_id, installment_number=n, due_date=due, amount_due=90.0,
                              principal_component=80.0, interest_component=10.0,
                              days_past_due=(AS_OF - due).days if is_missed else 0,
                              repayment_status="Missed" if is_missed else "Paid_On_Time"))
    session.commit()


def test_labels_use_one_fixed_window_for_every_loan(loans_db):
    _add_loan(loans_db, 1, age_days=200, missed=[2])  # missed early: defaulted
    _add_loan(loans_db, 2, age_days=200)              # old enough, paid: good
    _add_loan(loans_db, 3, age_days=60)               # too young to know
    _add_loan(loans_db, 4, age_days=170, missed=[1])  # already 90+ DPD but still inside the window
    _add_loan(loans_db, 5, age_days=360, missed=[6])  # defaulted after the window: good within it
    labels = CreditFeaturePipeline._observed_outcomes(loans_db).set_index("application_id")["target_default"]
    assert labels.to_dict() == {1: 1, 2: 0, 5: 0}


def test_feature_pipeline_extraction(db):
    df = CreditFeaturePipeline.extract_dataset_from_db(db)
    assert len(df) > 0
    assert set(CreditFeaturePipeline.FEATURE_COLUMNS).issubset(df.columns)
    assert set(df["target_default"].dropna().unique()) <= {0, 1}
    assert df["created_at"].is_monotonic_increasing


def test_applications_without_a_loan_are_never_labelled(db):
    df = CreditFeaturePipeline.extract_dataset_from_db(db)
    disbursed = {row.application_id for row in db.query(Loan.application_id)}
    assert set(df.loc[df["target_default"].notna(), "application_id"]) <= disbursed


def test_temporal_split_uses_only_labelled_loans_in_time_order(db):
    df = CreditFeaturePipeline.extract_dataset_from_db(db)
    X_train, X_test, y_train, y_test = CreditFeaturePipeline.temporal_train_test_split(df, 0.70)
    labelled = int(df["target_default"].notna().sum())
    assert len(X_train) == len(y_train) == int(labelled * 0.70)
    assert len(X_test) == len(y_test) == labelled - len(X_train)
    assert df.loc[X_train.index, "disbursal_date"].max() <= df.loc[X_test.index, "disbursal_date"].min()
    assert not X_train.isnull().any().any() and not X_test.isnull().any().any()
