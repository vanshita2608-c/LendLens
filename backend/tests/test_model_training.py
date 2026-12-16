import os
import json
from pathlib import Path
import joblib
import pytest

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
MODEL_PATH = str(_PROJECT_ROOT / "ml" / "artifacts" / "credit_model_v2.joblib")
METRICS_PATH = str(_PROJECT_ROOT / "ml" / "artifacts" / "model_metrics.json")

def test_model_artifact_and_metrics_files_exist():
    assert os.path.exists(MODEL_PATH), "Model artifact joblib not found"
    assert os.path.exists(METRICS_PATH), "Model metrics JSON not found"

def test_model_artifact_loading_and_prediction():
    model = joblib.load(MODEL_PATH)
    assert model is not None
    assert hasattr(model, "predict_proba")

    # Test single prediction vector
    # Features matching FEATURE_COLUMNS
    sample_features = [[
        75000.0, # monthly_income
        740.0,   # credit_score
        0.28,    # debt_to_income_ratio
        250000.0,# requested_amount
        24,      # requested_tenure_months
        0.27,    # loan_to_income_ratio
        0.16,    # estimated_emi_to_income_ratio
        1, 0, 0, 0  # channel one-hot (Organic)
    ]]
    probs = model.predict_proba(sample_features)
    assert len(probs) == 1
    pd = probs[0][1]
    assert 0.0 <= pd <= 1.0

def test_model_metrics_contents():
    with open(METRICS_PATH, "r") as f:
        metrics = json.load(f)

    assert metrics["version"] == "v2.0.0-rf"
    assert "baseline_model" in metrics
    assert "champion_model" in metrics
    assert "feature_importances" in metrics

    champ = metrics["champion_model"]
    assert 0.6 <= champ["roc_auc"] <= 0.75
    assert 0.0 <= champ["brier_score"] <= 1.0
    assert len(metrics["feature_importances"]) > 5


def test_recall_matches_confusion_matrix_on_holdout():
    with open(METRICS_PATH, "r") as f:
        metrics = json.load(f)
    for m in (metrics["baseline_model"], metrics["champion_model"]):
        cm = m["confusion_matrix"]
        assert sum(cm.values()) == metrics["test_sample_size"]
        assert m["recall"] == pytest.approx(cm["true_positives"] / (cm["true_positives"] + cm["false_negatives"]), abs=1e-4)
