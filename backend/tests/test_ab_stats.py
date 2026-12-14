import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.services.ab_stats import two_proportion_test, required_sample_size_per_arm

client = TestClient(app)


def test_two_proportion_known_values():
    # 70% vs 84%, n=1000 each. Pooled p=0.77, SE=sqrt(.77*.23*.002)=0.018820, z=0.14/0.018820=7.439
    r = two_proportion_test(1000, 70.0, 1000, 84.0)
    assert r["z_score"] == pytest.approx(7.439, abs=1e-3)
    assert r["p_value"] < 1e-12
    assert r["is_significant"] is True
    assert r["relative_lift_pct"] == pytest.approx(20.0)
    assert r["verdict"] == "treatment_wins"
    assert r["ci_low_pct_points"] < 14.0 < r["ci_high_pct_points"]


def test_two_proportion_inconclusive():
    # 10% vs 11%, n=500 each -> z ≈ 0.51, p ≈ 0.61
    r = two_proportion_test(500, 10.0, 500, 11.0)
    assert r["p_value"] == pytest.approx(0.6075, abs=2e-3)
    assert r["is_significant"] is False
    assert r["verdict"] == "inconclusive"
    assert r["ci_low_pct_points"] < 0 < r["ci_high_pct_points"]


def test_two_proportion_no_data():
    assert two_proportion_test(0, 0.0, 0, 0.0) is None
    assert two_proportion_test(100, 0.0, 0, 50.0) is None


def test_sample_size_reference_value():
    # Classic reference: baseline 10%, +20% relative (to 12%), alpha .05, power .8 -> ~3,841 per arm
    r = required_sample_size_per_arm(10.0, 20.0)
    assert 3800 <= r["sample_size_per_arm"] <= 3900
    assert r["total_sample_size"] == 2 * r["sample_size_per_arm"]


def test_sample_size_rejects_impossible_target():
    with pytest.raises(ValueError):
        required_sample_size_per_arm(90.0, 20.0)  # 108% target


def test_sample_size_endpoint():
    res = client.post("/api/experiments/sample-size",
                      json={"baseline_rate_pct": 65.8, "mde_relative_pct": 5, "weekly_traffic": 800})
    assert res.status_code == 200
    data = res.json()
    assert data["sample_size_per_arm"] > 0
    assert data["estimated_duration_weeks"] >= 1

    bad = client.post("/api/experiments/sample-size", json={"baseline_rate_pct": 95, "mde_relative_pct": 10})
    assert bad.status_code == 422


def test_patch_ignores_client_p_value_and_computes_statistics():
    created = client.post("/api/experiments", json={
        "experiment_name": "Stats derivation test",
        "problem_statement": "x", "hypothesis": "y",
    }).json()
    res = client.patch(f"/api/experiments/{created['id']}", json={
        "sample_size_control": 500, "sample_size_treatment": 500,
        "control_conversion_rate": 10.0, "treatment_conversion_rate": 11.0,
        "p_value": 0.0001,  # a typed-in "win" must be ignored
    })
    data = res.json()
    assert data["p_value"] == pytest.approx(0.6075, abs=2e-3)
    assert data["statistics"]["verdict"] == "inconclusive"
    client.delete(f"/api/experiments/{created['id']}")
