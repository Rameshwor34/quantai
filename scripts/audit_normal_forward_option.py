"""Independent normal-model price integration and documentary regime labels."""
from __future__ import annotations

import json
import math
import sys
from datetime import date
from pathlib import Path

from scipy.integrate import quad

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.normal_forward_option import (  # noqa: E402
    NORMAL_VOL_UNIT,
    documented_cme_lc_regime,
    implied_normal_vol,
    normal_forward_option,
    signed_call_slice_report,
)


def review():
    # Deliberately fictional signed scenarios unrelated to the expired May
    # 2020 future or any actual LC/LO listed strike.
    result = []
    for f, k, t, df, v in ((-5, -10, .25, .98, 12), (-5, 0, .25, .98, 20),
                            (0, 0, .5, .99, 9), (5, -3, 1, .95, 7),
                            (6, 12, .2, 1, 15)):
        args = dict(forward=f, strike=k, years=t, discount=df, normal_vol_unit=NORMAL_VOL_UNIT)
        call = normal_forward_option(kind="call", **args, normal_vol=v)
        put = normal_forward_option(kind="put", **args, normal_vol=v)
        width = v * math.sqrt(t)
        cut = (k - f) / width
        # Independent integration of terminal payoff against N(0,1), rather
        # than the analytic normal CDF expression or the bisection solver.
        def density(z):
            return math.exp(-z*z/2)/(2*math.pi)**.5
        direct_call = df * quad(lambda z, f=f, width=width, k=k: (f + width*z - k)*density(z), cut, math.inf,
                                epsabs=1e-11, epsrel=1e-11)[0]
        direct_put = df * quad(lambda z, f=f, width=width, k=k: (k - f - width*z)*density(z), -math.inf, cut,
                               epsabs=1e-11, epsrel=1e-11)[0]
        assert abs(direct_call - call["premium_per_barrel"]) < 1e-10
        assert abs(direct_put - put["premium_per_barrel"]) < 1e-10
        assert abs(call["premium_per_barrel"] - put["premium_per_barrel"] - df*(f-k)) < 1e-10
        recovered = implied_normal_vol(kind="call", **args, target_premium=direct_call, max_normal_vol=100)
        assert recovered["status"] == "stipulated_bounded_inversion"
        assert abs(recovered["implied_normal_vol"] - v) < 1e-8
        result.append({"fictional_inputs": args | {"normal_vol": v}, "call": call, "put": put,
                       "independent_call_integral": direct_call, "independent_put_integral": direct_put,
                       "call_inversion": recovered})
    dates = [(date(2020, 4, 20), "end_cycle"), (date(2020, 4, 22), "pre_end_cycle"),
             (date(2020, 4, 22), "unknown"), (date(2020, 4, 22), "end_cycle"),
             (date(2020, 8, 28), "unknown"), (date(2020, 8, 31), "unknown")]
    # Fictional signed strikes, no actual option chain. Build a feasible
    # set from the same stipulated normal family and a deliberately crossed
    # monotonic shape (uncrossed individual bid/ask but calls rise with strike).
    grid = {"schema": "quantai-signed-normal-call-slice-v1", "data_scope": "stipulated_signed_european_calls",
            "reference_id": "GENERATED-SIGNED", "evaluation_at": "2026-12-01T12:00:00Z",
            "max_age_seconds": 60, "forward": -5, "years": .25, "discount": .98,
            "normal_vol_unit": NORMAL_VOL_UNIT, "max_normal_vol": 100, "quotes": []}
    for k in (-15, -10, -5, 0, 5):
        pm = normal_forward_option(kind="call", forward=-5, strike=k, years=.25,
                                   discount=.98, normal_vol=12, normal_vol_unit=NORMAL_VOL_UNIT)["premium_per_barrel"]
        grid["quotes"].append({"strike": k, "bid": max(0, pm-.01), "ask": pm+.01,
                               "source_at": "2026-12-01T11:59:30Z", "observed_at": "2026-12-01T11:59:31Z"})
    feasible = signed_call_slice_report(grid)
    assert feasible["status"] == "stipulated_finite_signed_grid_feasible"
    impossible = grid | {"quotes": [q | {"bid": 20+i, "ask": 20+i} for i, q in enumerate(grid["quotes"])]}
    bad = signed_call_slice_report(impossible)
    assert bad["status"] == "withheld_infeasible_signed_grid"
    return {"scope": "public dated model-regime documents and hypothetical signed European option arithmetic",
            "notice_labels": {"plan": "2020-04-08", "test_support": "2020-04-15",
                              "switch_notice": "2020-04-21", "switch_end_margin_cycle": "2020-04-22",
                              "reversion_notice": "2020-08-13", "reversion_trade_date": "2020-08-31"},
            "documentary_regimes": [documented_cme_lc_regime(d, clearing_code="LC", phase=p) for d, p in dates],
            "fictional_model_reviews": result, "independent_integrals": 10, "parity_checks": 5,
            "independent_premium_inversion_checks": 5, "actual_options_chain": None,
            "actual_clearing_markup_or_margin": None, "actual_exercise_or_assignment": None,
            "fictional_feasible_signed_slice": feasible, "fictional_infeasible_slice": bad}


if __name__ == "__main__":
    print(json.dumps(review(), sort_keys=True, separators=(",", ":"), allow_nan=False))
