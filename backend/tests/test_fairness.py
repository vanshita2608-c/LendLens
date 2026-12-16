import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.analytics import fairness_service as fs
from app.analytics.fairness_service import FairnessService
from app.ml.prediction_service import CreditPredictionService

client = TestClient(app)


def _rows(group, n, approved, outcomes=(), pds=(), rate=14.0, score=700):
    """n applications; first `approved` are approved; outcome/pd pairs attach to the first loans."""
    rows = []
    for i in range(n):
        has_loan = i < len(outcomes)
        rows.append({
            "application_id": f"{group}-{i}",
            "customer_segment": group,
            "income_band": "x",
            "acquisition_channel": "Organic",
            "credit_score": score,
            "underwriting_decision": "Approve" if i < approved else "Reject",
            "approved": int(i < approved),
            "annual_interest_rate": rate if has_loan else None,
            "outcome": outcomes[i] if has_loan else None,
            "model_pd": pds[i] if has_loan else None,
        })
    return rows


@pytest.fixture
def synthetic_frame(monkeypatch):
    # A: 80% approved; model flags 1 of 50 good payers (2% FPR), catches 40/50 defaulters.
    a = _rows("A", 200, 160, outcomes=[1] * 50 + [0] * 50, pds=[0.9] * 40 + [0.1] * 10 + [0.9] + [0.1] * 49)
    # B: 40% approved (AIR 0.5); model flags 20 of 50 good payers (40% FPR).
    b = _rows("B", 200, 80, outcomes=[1] * 50 + [0] * 50, pds=[0.9] * 40 + [0.1] * 10 + [0.9] * 20 + [0.1] * 30, rate=16.0)
    # C: tiny group with a terrible ratio, must never be flagged.
    c = _rows("C", 10, 1)
    frame = pd.DataFrame(a + b + c)
    monkeypatch.setattr(fs, "_load_frame", lambda db: frame)
    return frame


def test_adverse_impact_ratio_and_significance(synthetic_frame):
    r = FairnessService.get_report(None, "customer_segment", threshold=0.5)
    groups = {g["group"]: g for g in r["groups"]}
    assert r["reference_group"] == "A"
    assert groups["A"]["adverse_impact_ratio"] == 1.0
    assert groups["B"]["adverse_impact_ratio"] == pytest.approx(0.5)
    assert groups["B"]["approval_gap_p_value"] < 0.001
    assert groups["B"]["pricing"]["rate_gap_pp"] == pytest.approx(2.0)


def test_error_rates_against_reference(synthetic_frame):
    r = FairnessService.get_report(None, "customer_segment", threshold=0.5)
    b = {g["group"]: g for g in r["groups"]}["B"]["model"]
    assert b["true_positive_rate_pct"] == 80.0
    assert b["false_positive_rate_pct"] == 40.0
    assert b["fpr_gap_pp"] == pytest.approx(38.0)
    assert b["tpr_gap_pp"] == pytest.approx(0.0)


def test_findings_flag_real_gaps_but_not_small_groups(synthetic_frame):
    r = FairnessService.get_report(None, "customer_segment", threshold=0.5)
    flagged = {(f["group"], f["metric"]) for f in r["findings"]}
    assert ("B", "adverse_impact_ratio") in flagged
    assert ("B", "false_positive_rate_gap") in flagged
    assert not any(g == "C" for g, _ in flagged)
    assert {g["group"]: g for g in r["groups"]}["C"]["low_sample"] is True
    assert r["findings"][0]["severity"] == "critical"
    assert r["summary"]["min_air_group"] == "B"


def test_threshold_changes_error_rates(synthetic_frame):
    strict = FairnessService.get_report(None, "customer_segment", threshold=0.95)
    b = {g["group"]: g for g in strict["groups"]}["B"]["model"]
    assert b["false_positive_rate_pct"] == 0.0 and b["true_positive_rate_pct"] == 0.0


def test_disclosures_mention_model_inputs_only_when_true(synthetic_frame):
    channel = FairnessService.get_report(None, "acquisition_channel")
    segment = FairnessService.get_report(None, "customer_segment")
    assert channel["dimension_is_model_input"] and "input feature" in channel["disclosures"][0]
    assert not segment["dimension_is_model_input"]
    assert all("input feature" not in d for d in segment["disclosures"])
    assert any("protected attributes" in d for d in segment["disclosures"])


def test_default_threshold_is_the_models_own_cutoff(synthetic_frame):
    cutoff = CreditPredictionService.get_model_metrics()["decision_threshold_tradeoff"]["recommended_operational_threshold"]
    assert FairnessService.get_report(None, "customer_segment")["model_threshold"] == cutoff


def test_invalid_arguments():
    with pytest.raises(ValueError):
        FairnessService.get_report(None, "gender")
    assert client.get("/api/fairness?dimension=gender").status_code == 422
    assert client.get("/api/fairness?threshold=1.5").status_code == 422


def test_endpoint_on_real_data():
    fs.clear_cache()
    for dim in ("customer_segment", "income_band", "acquisition_channel"):
        res = client.get(f"/api/fairness?dimension={dim}")
        assert res.status_code == 200
        data = res.json()
        assert data["dimension"] == dim
        assert {"groups", "findings", "summary", "disclosures"} <= set(data)
        for g in data["groups"]:
            assert 0 <= g["approval_rate_pct"] <= 100
