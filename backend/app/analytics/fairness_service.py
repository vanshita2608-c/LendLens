"""
Fairness audit across customer groups.

Three lenses, each computed from live data:

1. Decisions: approval rate per group, the adverse impact ratio (AIR) against the
   most-approved group (four-fifths rule: AIR < 0.8 is a red flag), and whether the
   gap is statistically significant.
2. Pricing: average interest rate charged on disbursed loans.
3. Model errors: the credit model is scored on held-out loans whose outcome is known, and
   per group we compare how often real defaulters are caught (true positive rate),
   how often good payers are wrongly flagged (false positive rate), and whether
   predicted risk matches the actual default rate (calibration).

Honest scope: the synthetic data has no protected attributes (gender, age, religion,
caste, disability). The groups audited here are product segments that can act as
proxies for vulnerable borrowers; this is not a protected-class audit.
"""
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
from sqlalchemy.orm import Session

from app.ml.prediction_service import CreditPredictionService
from app.models.application import LoanApplication
from app.models.credit import CreditAssessment
from app.models.customer import Customer
from app.models.loan import Loan
from app.services.ab_stats import two_proportion_test
from ml.training.feature_pipeline import CreditFeaturePipeline

DIMENSIONS = {
    "customer_segment": "Customer segment",
    "income_band": "Income band",
    "acquisition_channel": "Acquisition channel",
}

# Which dimensions the credit model sees directly as input features.
MODEL_INPUT_DIMENSIONS = {"acquisition_channel"}

THRESHOLDS = {
    "air_flag": 0.80,              # four-fifths rule
    "error_rate_gap_flag_pp": 10.0,  # TPR / FPR gap vs reference, percentage points
    "calibration_gap_flag_pp": 5.0,  # |mean predicted PD - observed default rate|
    "min_group_size": 30,          # smaller groups are reported but never flagged
    "significance_alpha": 0.05,
}

_CACHE_TTL_SECONDS = 300
_cache: Dict[str, Tuple[float, pd.DataFrame]] = {}
_cache_lock = threading.Lock()


def clear_cache() -> None:
    _cache.clear()


def _load_frame(db: Session) -> pd.DataFrame:
    """Cached frame. The lock makes simultaneous requests share one build instead of each running it."""
    with _cache_lock:
        return _build_frame(db)


def _build_frame(db: Session) -> pd.DataFrame:
    """One row per assessed application with group attributes, decision, pricing and outcome."""
    cached = _cache.get("frame")
    if cached and time.time() - cached[0] < _CACHE_TTL_SECONDS:
        return cached[1]

    rows = db.query(
        LoanApplication.id.label("application_id"),
        LoanApplication.acquisition_channel,
        Customer.customer_segment,
        Customer.income_band,
        Customer.credit_score,
        CreditAssessment.underwriting_decision,
        Loan.annual_interest_rate,
    ).join(Customer, LoanApplication.customer_id == Customer.id) \
     .join(CreditAssessment, LoanApplication.id == CreditAssessment.application_id) \
     .outerjoin(Loan, LoanApplication.id == Loan.application_id) \
     .all()

    frame = pd.DataFrame([r._asdict() for r in rows])
    if frame.empty:
        _cache["frame"] = (time.time(), frame)
        return frame

    frame["approved"] = (frame["underwriting_decision"] == "Approve").astype(int)

    # Outcomes use the training label definition. Only loans disbursed after the training
    # period are scored: grading the model on loans it learned from would flatter it.
    features = CreditFeaturePipeline.extract_dataset_from_db(db)
    holdout_start = pd.Timestamp(CreditPredictionService.get_model_metrics()["holdout_start"])
    held_out = features[features["target_default"].notna()
                        & (pd.to_datetime(features["disbursal_date"]) >= holdout_start)].copy()
    frame["outcome"] = frame["model_pd"] = float("nan")
    if not held_out.empty:
        held_out["model_pd"] = CreditPredictionService.get_model().predict_proba(
            held_out[CreditFeaturePipeline.FEATURE_COLUMNS])[:, 1]
        held_out = held_out.set_index("application_id")
        frame["outcome"] = frame["application_id"].map(held_out["target_default"])
        frame["model_pd"] = frame["application_id"].map(held_out["model_pd"])

    _cache["frame"] = (time.time(), frame)
    return frame


def _rate(num: float, den: float) -> Optional[float]:
    return round(num / den * 100.0, 2) if den else None


class FairnessService:

    @classmethod
    def get_report(cls, db: Session, dimension: str = "customer_segment", threshold: Optional[float] = None) -> Dict[str, Any]:
        if dimension not in DIMENSIONS:
            raise ValueError(f"dimension must be one of {list(DIMENSIONS)}")
        if threshold is None:
            threshold = CreditPredictionService.get_model_metrics()[
                "decision_threshold_tradeoff"]["recommended_operational_threshold"]
        if not 0 < threshold < 1:
            raise ValueError("threshold must be between 0 and 1")

        frame = _load_frame(db)
        report: Dict[str, Any] = {
            "dimension": dimension,
            "dimension_label": DIMENSIONS[dimension],
            "available_dimensions": [{"key": k, "label": v} for k, v in DIMENSIONS.items()],
            "dimension_is_model_input": dimension in MODEL_INPUT_DIMENSIONS,
            "model_threshold": threshold,
            "thresholds": THRESHOLDS,
            "groups": [],
            "reference_group": None,
            "summary": {},
            "findings": [],
            "disclosures": cls._disclosures(dimension),
        }
        if frame.empty:
            return report

        groups = [cls._group_metrics(name, g, threshold) for name, g in frame.groupby(dimension)]
        eligible = [g for g in groups if g["applications"] >= THRESHOLDS["min_group_size"]]
        if not eligible:
            report["groups"] = groups
            return report

        ref = max(eligible, key=lambda g: g["approval_rate_pct"] or 0)
        ref_model = max(
            (g for g in eligible if g["model"]["true_positive_rate_pct"] is not None),
            key=lambda g: g["model"]["observed_loans"], default=None,
        )
        for g in groups:
            cls._compare_to_reference(g, ref, ref_model)

        report["groups"] = sorted(groups, key=lambda g: -g["applications"])
        report["reference_group"] = ref["group"]
        report["model_reference_group"] = ref_model["group"] if ref_model else None
        report["findings"] = cls._findings(groups, ref, ref_model)
        report["summary"] = cls._summary(groups, report["findings"])
        overall = cls._group_metrics("All borrowers", frame, threshold)
        report["overall_model"] = overall["model"]
        report["overall_approval_rate_pct"] = overall["approval_rate_pct"]
        return report

    @staticmethod
    def _group_metrics(name: str, g: pd.DataFrame, threshold: float) -> Dict[str, Any]:
        n = len(g)
        approved = int(g["approved"].sum())
        decisions = g["underwriting_decision"].value_counts()
        disbursed = g[g["annual_interest_rate"].notna()]

        observed = g[g["outcome"].notna() & g["model_pd"].notna()]
        defaulters = observed[observed["outcome"] == 1]
        payers = observed[observed["outcome"] == 0]
        flagged = observed["model_pd"] >= threshold

        return {
            "group": str(name),
            "applications": n,
            "approved": approved,
            "approval_rate_pct": _rate(approved, n),
            "manual_review_rate_pct": _rate(int(decisions.get("Manual Review", 0)), n),
            "rejection_rate_pct": _rate(int(decisions.get("Reject", 0)), n),
            "avg_credit_score": round(float(g["credit_score"].mean()), 1),
            "low_sample": n < THRESHOLDS["min_group_size"],
            "pricing": {
                "disbursed_loans": len(disbursed),
                "avg_interest_rate_pct": round(float(disbursed["annual_interest_rate"].mean()), 2) if len(disbursed) else None,
            },
            "model": {
                "observed_loans": len(observed),
                "observed_default_rate_pct": _rate(int(observed["outcome"].sum()), len(observed)),
                "mean_predicted_pd_pct": round(float(observed["model_pd"].mean()) * 100, 2) if len(observed) else None,
                "true_positive_rate_pct": _rate(int((defaulters["model_pd"] >= threshold).sum()), len(defaulters)),
                "false_positive_rate_pct": _rate(int((payers["model_pd"] >= threshold).sum()), len(payers)),
                "flag_rate_pct": _rate(int(flagged.sum()), len(observed)),
                "defaulters": len(defaulters),
                "good_payers": len(payers),
            },
        }

    @staticmethod
    def _compare_to_reference(g: Dict[str, Any], ref: Dict[str, Any], ref_model: Optional[Dict[str, Any]]) -> None:
        is_ref = g["group"] == ref["group"]
        air = None
        p_value = None
        if ref["approval_rate_pct"] and g["approval_rate_pct"] is not None:
            air = round(g["approval_rate_pct"] / ref["approval_rate_pct"], 3)
            if not is_ref:
                test = two_proportion_test(ref["applications"], ref["approval_rate_pct"],
                                           g["applications"], g["approval_rate_pct"])
                p_value = test["p_value"] if test else None
        g["adverse_impact_ratio"] = air
        g["approval_gap_p_value"] = p_value
        g["is_reference"] = is_ref

        rate_ref = ref["pricing"]["avg_interest_rate_pct"]
        rate = g["pricing"]["avg_interest_rate_pct"]
        g["pricing"]["rate_gap_pp"] = round(rate - rate_ref, 2) if rate is not None and rate_ref is not None else None

        m = g["model"]
        if ref_model:
            rm = ref_model["model"]
            m["tpr_gap_pp"] = round(m["true_positive_rate_pct"] - rm["true_positive_rate_pct"], 2) \
                if m["true_positive_rate_pct"] is not None else None
            m["fpr_gap_pp"] = round(m["false_positive_rate_pct"] - rm["false_positive_rate_pct"], 2) \
                if m["false_positive_rate_pct"] is not None and rm["false_positive_rate_pct"] is not None else None
        else:
            m["tpr_gap_pp"] = m["fpr_gap_pp"] = None
        m["calibration_gap_pp"] = round(m["mean_predicted_pd_pct"] - m["observed_default_rate_pct"], 2) \
            if m["mean_predicted_pd_pct"] is not None and m["observed_default_rate_pct"] is not None else None

    @staticmethod
    def _findings(groups: List[Dict[str, Any]], ref: Dict[str, Any], ref_model: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
        t = THRESHOLDS
        out = []
        for g in groups:
            if g["low_sample"] or g["is_reference"]:
                continue
            air, p = g["adverse_impact_ratio"], g["approval_gap_p_value"]
            if air is not None and air < t["air_flag"]:
                significant = p is not None and p < t["significance_alpha"]
                out.append({
                    "severity": "critical" if significant else "warning",
                    "lens": "decisions",
                    "group": g["group"],
                    "metric": "adverse_impact_ratio",
                    "value": air,
                    "message": (
                        f"{g['group']} applicants are approved at {g['approval_rate_pct']}% vs {ref['approval_rate_pct']}% "
                        f"for {ref['group']} (ratio {air:.2f}, below the 0.80 four-fifths line"
                        + ("; statistically significant)." if significant else "; not statistically significant yet).")
                    ),
                })
            m = g["model"]
            small_model_sample = m["defaulters"] < 10 or m["good_payers"] < 10
            if ref_model and g["group"] != ref_model["group"] and not small_model_sample:
                if m["fpr_gap_pp"] is not None and m["fpr_gap_pp"] > t["error_rate_gap_flag_pp"]:
                    out.append({
                        "severity": "warning", "lens": "model", "group": g["group"],
                        "metric": "false_positive_rate_gap", "value": m["fpr_gap_pp"],
                        "message": (f"The model wrongly flags {m['false_positive_rate_pct']}% of {g['group']} borrowers who repaid, "
                                    f"{m['fpr_gap_pp']:+.1f} pp vs {ref_model['group']}."),
                    })
                if m["tpr_gap_pp"] is not None and m["tpr_gap_pp"] < -t["error_rate_gap_flag_pp"]:
                    out.append({
                        "severity": "warning", "lens": "model", "group": g["group"],
                        "metric": "true_positive_rate_gap", "value": m["tpr_gap_pp"],
                        "message": (f"The model catches only {m['true_positive_rate_pct']}% of {g['group']} defaulters, "
                                    f"{m['tpr_gap_pp']:+.1f} pp vs {ref_model['group']}."),
                    })
            if not small_model_sample and m["calibration_gap_pp"] is not None \
                    and abs(m["calibration_gap_pp"]) > t["calibration_gap_flag_pp"]:
                direction = "over-states" if m["calibration_gap_pp"] > 0 else "under-states"
                out.append({
                    "severity": "info", "lens": "model", "group": g["group"],
                    "metric": "calibration_gap", "value": m["calibration_gap_pp"],
                    "message": (f"The model {direction} risk for {g['group']}: predicts {m['mean_predicted_pd_pct']}% "
                                f"default on average vs {m['observed_default_rate_pct']}% observed."),
                })
        order = {"critical": 0, "warning": 1, "info": 2}
        return sorted(out, key=lambda f: order[f["severity"]])

    @staticmethod
    def _summary(groups: List[Dict[str, Any]], findings: List[Dict[str, Any]]) -> Dict[str, Any]:
        eligible = [g for g in groups if not g["low_sample"]]
        airs = [(g["adverse_impact_ratio"], g["group"]) for g in eligible if g["adverse_impact_ratio"] is not None]
        fpr_gaps = [(g["model"]["fpr_gap_pp"], g["group"]) for g in eligible if g["model"]["fpr_gap_pp"] is not None]
        cal_gaps = [(abs(g["model"]["calibration_gap_pp"]), g["group"]) for g in eligible
                    if g["model"]["calibration_gap_pp"] is not None]
        min_air = min(airs) if airs else (None, None)
        max_fpr = max(fpr_gaps) if fpr_gaps else (None, None)
        max_cal = max(cal_gaps) if cal_gaps else (None, None)
        return {
            "groups_audited": len(eligible),
            "groups_flagged": len({f["group"] for f in findings if f["severity"] in ("critical", "warning")}),
            "min_adverse_impact_ratio": min_air[0],
            "min_air_group": min_air[1],
            "max_fpr_gap_pp": max_fpr[0],
            "max_fpr_gap_group": max_fpr[1],
            "max_abs_calibration_gap_pp": max_cal[0],
            "max_calibration_gap_group": max_cal[1],
        }

    @staticmethod
    def _disclosures(dimension: str) -> List[str]:
        notes = [
            "The data is synthetic and contains no protected attributes (gender, age, religion, caste, disability), "
            "so this is not a protected-class audit. Segments are audited because they can act as proxies for "
            "under-served borrowers.",
            "Outcomes are only observed for loans that were approved and disbursed, so model error rates describe "
            "approved borrowers, not everyone who applied (selection bias).",
            "Approval decisions come from the underwriting rules stored with each application; error rates come from "
            "scoring loans the credit model never saw in training, using 90+ days past due within 180 days of disbursal "
            "as the outcome. Younger loans are left out because their outcome is not known yet.",
            "A gap is not proof of unfair treatment: groups can differ in legitimate risk factors such as credit score. "
            "Check average credit score alongside each gap.",
        ]
        if dimension in MODEL_INPUT_DIMENSIONS:
            notes.insert(0, f"The credit model uses {DIMENSIONS[dimension].lower()} directly as an input feature, "
                            "so it can score groups differently even when every other factor is equal.")
        return notes
