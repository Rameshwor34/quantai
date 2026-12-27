"""Design-only precision for paired net return differences, in bp per session.

Stationary Gaussian AR(1) with *known stipulated* marginal volatility and
nonnegative autocorrelation. Reuses exact finite-sample mean variance.
Not evidence that financial returns follow this model or a registered trial.
"""
from __future__ import annotations

import math

from scipy.stats import norm

from quantai.validate.equivalence_calibration import finite_mean_variance


def paired_precision_plan(*, margin_bp: float, assumed_daily_difference_sd_bp: list[float],
                          assumed_ar1: list[float], assumed_true_gap_bp: list[float],
                          alpha: float, target_equivalence_power: float, max_sessions: int,
                          sessions_per_year: int) -> dict:
    """Enumerate all supplied variance/dependence/gap design cells.

    Compute hypothetical probability of central (1-2*alpha) known-variance
    normal CI inside the open symmetric equivalence margin. Also report
    two-sided (1-alpha) half-width at the first qualifying sample size.
    No data loading or estimated test-period parameters.
    """
    def finite(x):
        return type(x) in {int,float} and math.isfinite(x)

    if not finite(margin_bp) or margin_bp <= 0 or not finite(alpha) or not 0 < alpha < .5:
        raise ValueError("positive economic margin and valid alpha required")
    if not finite(target_equivalence_power) or not 0 < target_equivalence_power < 1:
        raise ValueError("power must be strictly between zero and one")
    if type(max_sessions) is not int or not 2 <= max_sessions <= 20000 or type(sessions_per_year) is not int or not 1 <= sessions_per_year <= 366:
        raise ValueError("explicit bounded session cap and sessions per year required")
    for grid in (assumed_daily_difference_sd_bp, assumed_ar1, assumed_true_gap_bp):
        if type(grid) is not list or not 1 <= len(grid) <= 12 or not all(finite(x) for x in grid) or len(set(grid)) != len(grid):
            raise ValueError("each planning grid needs unique finite numeric scenarios")
    if min(assumed_daily_difference_sd_bp) <= 0 or any(not 0 <= x < 1 for x in assumed_ar1):
        raise ValueError("positive stipulated standard deviations and nonnegative stationary AR(1) required")
    if any(abs(x) >= margin_bp for x in assumed_true_gap_bp):
        raise ValueError("equivalence-power scenarios must lie strictly inside the margin")
    if len(assumed_daily_difference_sd_bp)*len(assumed_ar1)*len(assumed_true_gap_bp) > 64:
        raise ValueError("planning grid exceeds 64 cells")
    z90, z95 = float(norm.ppf(1-alpha)), float(norm.ppf(1-alpha/2))
    cells = []
    for sigma in assumed_daily_difference_sd_bp:
        for phi in assumed_ar1:
            for mean in assumed_true_gap_bp:
                def at(n, sigma=sigma, phi=phi, mean=mean):
                    se = sigma * math.sqrt(finite_mean_variance(n,phi))
                    if not math.isfinite(se) or se <= 0:
                        raise ValueError("numerically invalid stipulated sampling variance")
                    lower,upper = -margin_bp + z90*se, margin_bp - z90*se
                    power = float(norm.cdf((upper-mean)/se)-norm.cdf((lower-mean)/se)) if lower < upper else 0.
                    return power, z95*se
                capped_power, capped_width = at(max_sessions)
                if capped_power < target_equivalence_power:
                    n,power,width=None,capped_power,capped_width
                else:
                    lo,hi=2,max_sessions
                    # For stationary nonnegative AR(1), variance of the sample
                    # mean declines with n; interior-gap containment increases.
                    while lo < hi:
                        mid=(lo+hi)//2
                        if at(mid)[0] >= target_equivalence_power:
                            hi=mid
                        else:
                            lo=mid+1
                    n=lo
                    power,width=at(n)
                cells.append({"stipulated_sd_bp":sigma,"stipulated_ar1":phi,"stipulated_true_gap_bp":mean,
                              "minimum_sessions":n,"calendar_years_at_declared_cadence":n/sessions_per_year if n else None,
                              "equivalence_power_at_minimum_or_cap":power,
                              "two_sided_ci_half_width_bp_at_minimum_or_cap":width,
                              "reached":n is not None})
    return {"schema":"quantai-financial-precision-plan-v1","estimand":"paired per-session net return difference, bp",
            "margin_bp":margin_bp,"alpha":alpha,"target_equivalence_power":target_equivalence_power,
            "max_sessions":max_sessions,"sessions_per_year":sessions_per_year,"cells":cells,
            "model":"stationary Gaussian AR(1), known stipulated variance and autocorrelation; idealized assumptions only",
            "prospective_trial_registered":False,"real_data_used":False,"equivalence_established":False}
