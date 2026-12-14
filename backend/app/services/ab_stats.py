"""
Frequentist A/B test statistics for conversion-rate experiments.

Everything here is computed from raw inputs (sample sizes and conversion rates),
so experiment results are never hand-typed: p-values, confidence intervals,
significance and power are all derived.

Conventions: rates are passed as percentages (e.g. 65.8 means 65.8%) to match
how the Experiment model stores them. Internally they are converted to proportions.
"""
from math import sqrt, ceil
from statistics import NormalDist
from typing import Optional, Dict, Any

_N = NormalDist()


def _z(q: float) -> float:
    return _N.inv_cdf(q)


def two_proportion_test(
    n_control: int,
    rate_control_pct: float,
    n_treatment: int,
    rate_treatment_pct: float,
    alpha: float = 0.05,
) -> Optional[Dict[str, Any]]:
    """
    Two-sided two-proportion z-test (pooled SE for the test statistic,
    unpooled SE for the confidence interval of the absolute difference).

    Returns None when there is not enough data to run the test.
    """
    if not n_control or not n_treatment or n_control < 1 or n_treatment < 1:
        return None

    p1 = rate_control_pct / 100.0
    p2 = rate_treatment_pct / 100.0
    if not (0.0 <= p1 <= 1.0 and 0.0 <= p2 <= 1.0):
        return None

    x1 = p1 * n_control
    x2 = p2 * n_treatment
    pooled = (x1 + x2) / (n_control + n_treatment)
    se_pooled = sqrt(pooled * (1 - pooled) * (1 / n_control + 1 / n_treatment))
    diff = p2 - p1

    if se_pooled == 0:
        z = 0.0
        p_value = 1.0
    else:
        z = diff / se_pooled
        p_value = 2 * (1 - _N.cdf(abs(z)))

    se_unpooled = sqrt(p1 * (1 - p1) / n_control + p2 * (1 - p2) / n_treatment)
    z_crit = _z(1 - alpha / 2)
    ci_low = diff - z_crit * se_unpooled
    ci_high = diff + z_crit * se_unpooled

    relative_lift = (diff / p1 * 100.0) if p1 > 0 else None

    # Post-hoc power to detect the observed difference at this sample size.
    if se_unpooled > 0 and diff != 0:
        power = _N.cdf(abs(diff) / se_unpooled - z_crit)
    else:
        power = 0.0

    return {
        "z_score": round(z, 4),
        "p_value": p_value,
        "alpha": alpha,
        "is_significant": p_value < alpha,
        "absolute_diff_pct_points": round(diff * 100, 3),
        "relative_lift_pct": round(relative_lift, 2) if relative_lift is not None else None,
        "ci_low_pct_points": round(ci_low * 100, 3),
        "ci_high_pct_points": round(ci_high * 100, 3),
        "confidence_level_pct": round((1 - alpha) * 100, 1),
        "observed_power": round(power, 4),
        "verdict": _verdict(p_value, alpha, diff),
    }


def _verdict(p_value: float, alpha: float, diff: float) -> str:
    if p_value >= alpha:
        return "inconclusive"
    return "treatment_wins" if diff > 0 else "control_wins"


def required_sample_size_per_arm(
    baseline_rate_pct: float,
    mde_relative_pct: float,
    alpha: float = 0.05,
    power: float = 0.80,
) -> Dict[str, Any]:
    """
    Sample size per variant to detect a relative lift of `mde_relative_pct`
    over `baseline_rate_pct` with a two-sided test.

    n = (z_{1-a/2} * sqrt(2 p̄ (1-p̄)) + z_{power} * sqrt(p1(1-p1) + p2(1-p2)))^2 / (p2-p1)^2
    """
    p1 = baseline_rate_pct / 100.0
    p2 = p1 * (1 + mde_relative_pct / 100.0)
    if not (0 < p1 < 1):
        raise ValueError("baseline_rate_pct must be between 0 and 100 (exclusive)")
    if not (0 < p2 < 1):
        raise ValueError("baseline × (1 + MDE) must stay below 100%")
    if p1 == p2:
        raise ValueError("mde_relative_pct must be non-zero")

    p_bar = (p1 + p2) / 2
    z_a = _z(1 - alpha / 2)
    z_b = _z(power)
    numerator = (z_a * sqrt(2 * p_bar * (1 - p_bar)) + z_b * sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2
    n = ceil(numerator / (p2 - p1) ** 2)

    return {
        "baseline_rate_pct": baseline_rate_pct,
        "target_rate_pct": round(p2 * 100, 3),
        "mde_relative_pct": mde_relative_pct,
        "alpha": alpha,
        "power": power,
        "sample_size_per_arm": n,
        "total_sample_size": 2 * n,
    }
