from fastapi.testclient import TestClient
from app.main import app
from app.analytics import alert_service
from app.analytics.alert_service import AlertService, THRESHOLDS
from app.db.session import SessionLocal
from app.models.experiment import Experiment

client = TestClient(app)
VALID_SEVERITIES = {"critical", "warning", "success", "info"}


def test_alerts_endpoint_shape():
    res = client.get("/api/alerts")
    assert res.status_code == 200
    data = res.json()
    assert "generated_at" in data and "alerts" in data
    assert data["thresholds"] == THRESHOLDS
    ids = [a["id"] for a in data["alerts"]]
    assert len(ids) == len(set(ids)), "alert ids must be unique so read-state can be stored"
    order = [alert_service.SEVERITY_ORDER[a["severity"]] for a in data["alerts"]]
    assert order == sorted(order)
    for a in data["alerts"]:
        assert a["severity"] in VALID_SEVERITIES
        assert a["link"].startswith("/")


def test_significant_running_experiment_raises_alert():
    db = SessionLocal()
    exp = Experiment(
        experiment_name="Alert rule test", problem_statement="x", hypothesis="y",
        target_segment="All", primary_metric="Conversion", experiment_status="Running",
        sample_size_control=1000, sample_size_treatment=1000,
        control_conversion_rate=70.0, treatment_conversion_rate=84.0,
    )
    db.add(exp)
    db.commit()
    try:
        alerts = AlertService.get_alerts(db)["alerts"]
        match = [a for a in alerts if a["id"] == f"experiment-significant-{exp.id}"]
        assert len(match) == 1
        assert match[0]["severity"] == "success"
    finally:
        db.delete(exp)
        db.commit()
        db.close()


def test_broken_rule_degrades_gracefully(monkeypatch):
    def boom(db):
        raise RuntimeError("kaboom")
    monkeypatch.setattr(AlertService, "_funnel_rules", staticmethod(boom))
    db = SessionLocal()
    try:
        alerts = AlertService.get_alerts(db)["alerts"]
    finally:
        db.close()
    assert any(a["id"].startswith("rule-error-") for a in alerts)
