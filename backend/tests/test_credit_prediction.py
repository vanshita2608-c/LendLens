import pytest
from app.ml.prediction_service import CreditPredictionService
from ml.training.feature_pipeline import CreditFeaturePipeline

def test_get_model_metrics():
    metrics = CreditPredictionService.get_model_metrics()
    assert "version" in metrics
    assert "baseline_model" in metrics
    assert "champion_model" in metrics
    assert "feature_importances" in metrics
    assert metrics["champion_model"]["roc_auc"] >= 0.6
    assert len(metrics["feature_importances"]) > 5

def test_predict_prime_applicant():
    res = CreditPredictionService.predict(
        monthly_income=120000,
        credit_score=780,
        debt_to_income_ratio=0.18,
        requested_amount=200000,
        requested_tenure_months=24,
        customer_segment="Salaried",
        acquisition_channel="Organic"
    )
    assert res["predicted_probability_of_default"] < res["operational_threshold"]
    assert "Prime" in res["risk_tier"]
    assert "disclaimer" in res
    assert len(res["all_feature_attributions"]) == len(CreditFeaturePipeline.FEATURE_COLUMNS)

def test_predict_subprime_applicant():
    res = CreditPredictionService.predict(
        monthly_income=25000,
        credit_score=520,
        debt_to_income_ratio=0.65,
        requested_amount=350000,
        requested_tenure_months=36,
        customer_segment="Gig Worker",
        acquisition_channel="Aggregators"
    )
    assert res["predicted_probability_of_default"] > res["operational_threshold"]
    assert "High Risk" in res["risk_tier"]
    assert len(res["top_risk_increasing_factors"]) > 0
    # Credit score or DTI should be a top risk increasing factor
    top_feats = [f["feature"] for f in res["top_risk_increasing_factors"]]
    assert any(feat in top_feats for feat in ["credit_score", "debt_to_income_ratio", "estimated_emi_to_income_ratio", "loan_to_income_ratio"])


def test_customer_segment_does_not_change_the_score():
    applicant = dict(monthly_income=45000, credit_score=660, debt_to_income_ratio=0.35,
                     requested_amount=150000, requested_tenure_months=24, acquisition_channel="Organic")
    scores = {CreditPredictionService.predict(customer_segment=s, **applicant)["predicted_probability_of_default"]
              for s in ("Salaried", "Self-Employed", "New-to-Credit", "Gig Worker")}
    assert len(scores) == 1
