"""
Rule-based alert engine for the notification center.

Each rule reads live analytics and emits an alert only when a threshold is
breached, so the bell reflects the actual state of the database rather than
canned messages. Alert ids are stable per rule + subject, which lets the
frontend remember read/dismissed state across refreshes.
"""
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.analytics.portfolio_service import PortfolioAnalyticsService
from app.analytics.segment_service import SegmentAnalyticsService
from app.analytics.funnel_service import FunnelAnalyticsService
from app.models.experiment import Experiment
from app.models.scenario import Scenario
from app.services.ab_stats import two_proportion_test
from app.analytics.fairness_service import FairnessService

# Thresholds (percent). Kept in one place so they can be tuned or surfaced in Settings.
THRESHOLDS = {
    "par30_60_warning_pct": 4.0,        # share of outstanding book 1-60 DPD
    "default_critical_pct": 5.0,        # share of outstanding book 90+ DPD
    "vintage_default_warning_pct": 15.0,
    "vintage_min_loans": 5,
    "stage_dropoff_warning_pct": 15.0,
    "channel_conversion_gap_pct": 25.0,  # channel converts this much worse (relative) than average
    "channel_par30_critical_pct": 8.0,
    "channel_min_applications": 20,
}

SEVERITY_ORDER = {"critical": 0, "warning": 1, "success": 2, "info": 3}


def _alert(
    id: str, severity: str, category: str, title: str, message: str,
    link: str, link_label: str, metric: Optional[float] = None,
    threshold: Optional[float] = None, created_at: Optional[datetime] = None,
) -> Dict[str, Any]:
    return {
        "id": id,
        "severity": severity,
        "category": category,
        "title": title,
        "message": message,
        "metric_value": metric,
        "threshold": threshold,
        "link": link,
        "link_label": link_label,
        "created_at": (created_at or datetime.now(timezone.utc)).isoformat(),
    }


class AlertService:

    @classmethod
    def get_alerts(cls, db: Session) -> Dict[str, Any]:
        alerts: List[Dict[str, Any]] = []
        for rule in (cls._portfolio_rules, cls._vintage_rules, cls._funnel_rules,
                     cls._channel_rules, cls._fairness_rules, cls._experiment_rules,
                     cls._scenario_rules):
            try:
                alerts.extend(rule(db))
            except Exception as e:  # one broken rule must not blank the whole bell
                alerts.append(_alert(
                    f"rule-error-{rule.__name__}", "info", "system",
                    "Alert rule could not run", f"{rule.__name__}: {e}", "/settings", "Check system status",
                ))
        alerts.sort(key=lambda a: SEVERITY_ORDER.get(a["severity"], 9))
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "thresholds": THRESHOLDS,
            "alerts": alerts,
        }

    @staticmethod
    def _portfolio_rules(db: Session) -> List[Dict[str, Any]]:
        out = []
        buckets = PortfolioAnalyticsService.get_portfolio_summary(db).get("delinquency_buckets", {})
        early = buckets.get("par30", {}).get("pct", 0.0) + buckets.get("par60", {}).get("pct", 0.0)
        default = buckets.get("par90_default", {}).get("pct", 0.0)
        t = THRESHOLDS
        if default > t["default_critical_pct"]:
            out.append(_alert(
                "portfolio-default", "critical", "portfolio",
                "Default share above risk limit",
                f"{default:.1f}% of outstanding principal is 90+ days past due (limit {t['default_critical_pct']}%).",
                "/portfolio", "Inspect loan book", default, t["default_critical_pct"],
            ))
        if early > t["par30_60_warning_pct"]:
            out.append(_alert(
                "portfolio-early-delinquency", "warning", "portfolio",
                "Early delinquency rising",
                f"{early:.1f}% of outstanding principal is 1–60 days past due (watch level {t['par30_60_warning_pct']}%).",
                "/portfolio", "Inspect loan book", early, t["par30_60_warning_pct"],
            ))
        return out

    @staticmethod
    def _vintage_rules(db: Session) -> List[Dict[str, Any]]:
        t = THRESHOLDS
        cohorts = [c for c in PortfolioAnalyticsService.get_vintage_analysis(db)
                   if c.get("disbursed_loans_count", 0) >= t["vintage_min_loans"]]
        if not cohorts:
            return []
        worst = max(cohorts, key=lambda c: c.get("default_rate_pct", 0.0))
        rate = worst.get("default_rate_pct", 0.0)
        if rate <= t["vintage_default_warning_pct"]:
            return []
        return [_alert(
            f"vintage-{worst['cohort']}", "warning", "portfolio",
            f"Cohort {worst['cohort']} defaulting fast",
            f"{rate:.1f}% of the {worst['disbursed_loans_count']} loans disbursed in {worst['cohort']} have defaulted.",
            "/portfolio", "View vintages", rate, t["vintage_default_warning_pct"],
        )]

    @staticmethod
    def _funnel_rules(db: Session) -> List[Dict[str, Any]]:
        t = THRESHOLDS
        b = FunnelAnalyticsService.get_funnel_overview(db).get("primary_bottleneck") or {}
        rate = b.get("drop_off_rate_pct", 0.0)
        if not b or rate <= t["stage_dropoff_warning_pct"]:
            return []
        return [_alert(
            f"funnel-bottleneck-{b.get('stage_label', 'unknown')}", "warning", "funnel",
            f"Biggest leak: {b.get('stage_label')}",
            f"{rate:.1f}% of applicants drop off at {b.get('stage_label')} ({b.get('drop_off_count', 0):,} people).",
            "/customer-journey", "Diagnose drop-offs", rate, t["stage_dropoff_warning_pct"],
        )]

    @staticmethod
    def _channel_rules(db: Session) -> List[Dict[str, Any]]:
        t = THRESHOLDS
        channels = [c for c in SegmentAnalyticsService.get_channel_performance(db)
                    if c.get("total_applications", 0) >= t["channel_min_applications"]]
        if len(channels) < 2:
            return []
        out = []
        total_apps = sum(c["total_applications"] for c in channels)
        avg_conv = sum(c["disbursal_conversion_rate_pct"] * c["total_applications"] for c in channels) / total_apps
        worst = min(channels, key=lambda c: c["disbursal_conversion_rate_pct"])
        gap = (1 - worst["disbursal_conversion_rate_pct"] / avg_conv) * 100 if avg_conv > 0 else 0.0
        if gap > t["channel_conversion_gap_pct"]:
            out.append(_alert(
                f"channel-conversion-{worst['channel']}", "warning", "channel",
                f"{worst['channel']} converting poorly",
                f"{worst['channel']} converts {worst['disbursal_conversion_rate_pct']:.1f}% of applicants to loans, "
                f"{gap:.0f}% below the {avg_conv:.1f}% average.",
                "/strategy-lab", "Simulate channel mix", round(gap, 1), t["channel_conversion_gap_pct"],
            ))
        breaching = sorted(
            [c for c in channels if c.get("par30_delinquency_rate_pct", 0.0) > t["channel_par30_critical_pct"]],
            key=lambda c: c["par30_delinquency_rate_pct"], reverse=True,
        )
        if breaching:
            w = breaching[0]
            others = f" {len(breaching) - 1} other channel(s) are also over the limit." if len(breaching) > 1 else ""
            out.append(_alert(
                "channel-par30", "critical", "channel",
                f"{w['channel']} loans going bad",
                f"PAR30 for {w['channel']} borrowers is {w['par30_delinquency_rate_pct']:.1f}% "
                f"(limit {t['channel_par30_critical_pct']}%).{others}",
                "/portfolio", "Inspect loan book", w["par30_delinquency_rate_pct"], t["channel_par30_critical_pct"],
            ))
        return out

    @staticmethod
    def _fairness_rules(db: Session) -> List[Dict[str, Any]]:
        report = FairnessService.get_report(db, "customer_segment")
        flagged = [f for f in report["findings"]
                   if f["metric"] == "adverse_impact_ratio" and f["severity"] == "critical"]
        if not flagged:
            return []
        worst = min(flagged, key=lambda f: f["value"])
        others = f" {len(flagged) - 1} other segment(s) are also below 0.80." if len(flagged) > 1 else ""
        return [_alert(
            "fairness-approval-parity", "warning", "fairness",
            f"Approval gap for {worst['group']}",
            f"{worst['group']} applicants are approved at {worst['value']:.2f}× the rate of "
            f"{report['reference_group']} (four-fifths line: 0.80).{others}",
            "/fairness", "Open fairness audit", worst["value"], 0.8,
        )]

    @staticmethod
    def _experiment_rules(db: Session) -> List[Dict[str, Any]]:
        out = []
        for e in db.query(Experiment).filter(Experiment.experiment_status == "Running").all():
            stats = two_proportion_test(e.sample_size_control, e.control_conversion_rate,
                                        e.sample_size_treatment, e.treatment_conversion_rate)
            if not stats or not stats["is_significant"]:
                continue
            won = stats["verdict"] == "treatment_wins"
            p = "p < 0.001" if stats["p_value"] < 0.001 else f"p = {stats['p_value']:.3f}"
            out.append(_alert(
                f"experiment-significant-{e.id}", "success" if won else "warning", "experiment",
                f"Ready to call: {e.experiment_name}",
                f"{'Treatment' if won else 'Control'} is ahead by {abs(stats['relative_lift_pct'] or 0):.1f}% "
                f"({p}). Check guardrails before rolling out.",
                "/experiments", "View results", stats["relative_lift_pct"], None,
            ))
        return out

    @staticmethod
    def _scenario_rules(db: Session) -> List[Dict[str, Any]]:
        s = db.query(Scenario).order_by(Scenario.created_at.desc()).first()
        if not s:
            return []
        try:
            res = json.loads(s.calculated_results_json)
        except (TypeError, ValueError):
            res = {}
        fin = res.get("financial_impact", {}) or res.get("marginal_portfolio_impact", {})
        net = fin.get("net_contribution") or fin.get("marginal_net_contribution_inr")
        detail = f" Projected net contribution: ₹{net:,.0f}." if isinstance(net, (int, float)) else ""
        created = s.created_at.replace(tzinfo=timezone.utc) if s.created_at and s.created_at.tzinfo is None else s.created_at
        return [_alert(
            f"scenario-latest-{s.id}", "info", "scenario",
            f"Scenario saved: {s.scenario_name}",
            f"Latest Strategy Lab scenario ({s.scenario_type.replace('_', ' ')}).{detail}",
            "/strategy-lab?view=comparison", "Compare scenarios", created_at=created,
        )]
