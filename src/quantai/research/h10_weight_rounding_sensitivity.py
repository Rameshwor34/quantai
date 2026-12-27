"""Rounded official weight-version sensitivity; no realized market return.

Only a local manually reviewed weight transcription or explicit generated test
is admitted. Linear log-index shocks are hypothetical and identical across
versions. Rounding boxes are conditional, not statistical intervals.
"""
from __future__ import annotations

import hashlib
import json
from fractions import Fraction as F

from quantai.research import external_strategy_validation as native

SCHEMA = "quantai-h10-board-table2-weight-sensitivity-v1"
SOURCE = ("https://www.federalreserve.gov/econres/notes/feds-notes/"
          "revisions-to-the-federal-reserve-dollar-indexes-20190115.html")
PDF = ("https://www.federalreserve.gov/econres/notes/ifdp-notes/"
       "Revisions_to_the_Federal_Reserve_Dollar_Indexes_Jan_2019.pdf#page=7")
RIGHTS = "https://www.federalreserve.gov/disclaimer.htm"
MAX_BYTES = 32 * 1024
# Exact scope: the 31 rows with economy labels in the government Table 2.
COMMON = ("euro_area", "china", "canada", "mexico", "japan", "united_kingdom",
          "korea", "india", "switzerland", "brazil", "taiwan", "singapore", "hong_kong",
          "australia", "malaysia", "thailand", "israel", "indonesia", "philippines", "chile",
          "colombia", "saudi_arabia", "argentina", "russia", "sweden")
NEW_ONLY = ("vietnam",)
OLD_ONLY = ("venezuela",)
NEITHER = ("turkey", "united_arab_emirates", "dominican_republic", "peru")
AXIS = COMMON + NEW_ONLY + OLD_ONLY + NEITHER
AFE_SET = frozenset(("euro_area", "canada", "japan", "united_kingdom", "switzerland", "australia", "sweden"))
HALF_TICK = F(1, 2000)  # 0.05 percentage points in unit weights.


def _need(ok, message):
    if not ok:
        raise ValueError(message)


def _duplicate_safe(pairs):
    out = {}
    for k, v in pairs:
        _need(k not in out, "duplicate JSON key")
        out[k] = v
    return out


def _nonfinite(_):
    raise ValueError("nonfinite JSON constant")


def parse(blob, expected_sha, *, generated):
    _need(type(blob) is bytes and 0 < len(blob) <= MAX_BYTES
          and hashlib.sha256(blob).hexdigest() == expected_sha, "transcription pin mismatch")
    doc = json.loads(blob.decode("utf-8"), object_pairs_hook=_duplicate_safe, parse_constant=_nonfinite)
    _need(type(doc) is dict and set(doc) == {"schema", "mode", "source", "source_pdf", "table",
                                            "old_basis_year", "new_basis_year", "rows"},
          "fixed document fields required")
    _need(doc["schema"] == SCHEMA and doc["mode"] == ("generated_only" if generated else "private_board_table2_transcription")
          and doc["source"] == SOURCE and doc["source_pdf"] == PDF and type(doc["table"]) is int and doc["table"] == 2
          and type(doc["old_basis_year"]) is int and type(doc["new_basis_year"]) is int
          and doc["old_basis_year"] == 2016 and doc["new_basis_year"] == 2017,
          "source/version identity mismatch")
    _need(type(doc["rows"]) is list and len(doc["rows"]) == len(AXIS), "complete named axis required")
    old, new = {}, {}
    for name, row in zip(AXIS, doc["rows"], strict=True):
        _need(type(row) is dict and set(row) == {"economy", "old_tenth_pp", "new_tenth_pp"}
              and row["economy"] == name, "fixed economy identity/axis mismatch")
        for field, output, members in (("old_tenth_pp", old, COMMON+OLD_ONLY),
                                       ("new_tenth_pp", new, COMMON+NEW_ONLY)):
            x = row[field]
            if name in members:
                _need(type(x) is int and 1 <= x <= 1000, "positive integer tenths of percentage point required")
                output[name] = F(x, 1000)
            else:
                _need(x is None, "documented nonmember must be null, not an imputed weight")
                output[name] = None
    return old, new


def feasible(rounded):
    """Return explicit closed rounding box and one feasible point mass.

    Nonmembers are fixed zero only on the declared complete membership axis.
    The common total=1 constraint is retained; rounded sums need not be 1.
    """
    _need(type(rounded) is dict and 1 <= len(rounded) <= 64, "bounded weight vector required")
    center, lower, upper = {}, {}, {}
    for k, v in rounded.items():
        _need(type(k) is str and (v is None or isinstance(v, F) and 0 < v <= 1), "invalid rounded weight")
        center[k] = F(0) if v is None else v
        lower[k] = F(0) if v is None else max(F(0), v-HALF_TICK)
        upper[k] = F(0) if v is None else min(F(1), v+HALF_TICK)
    _need(sum(lower.values()) <= 1 <= sum(upper.values()), "rounded weights cannot reach exact unit total")
    residual = 1 - sum(center.values())
    endpoint = upper if residual >= 0 else lower
    room = sum(endpoint[k]-center[k] for k in center)
    point = center if residual == 0 else {k: center[k]+residual*(endpoint[k]-center[k])/room for k in center}
    _need(sum(point.values()) == 1 and all(lower[k] <= point[k] <= upper[k] for k in point),
          "feasible-point construction failed")
    return lower, upper, point


def extrema(lower, upper, shocks, *, maximize):
    """Greedy exact solution to bounded linear unit-mass problem."""
    _need(set(lower) == set(upper) == set(shocks) and
          sum(lower.values()) <= 1 <= sum(upper.values()) and
          all(isinstance(lower[k], F) and isinstance(upper[k], F) and isinstance(shocks[k], F)
              and F(0) <= lower[k] <= upper[k] <= 1 for k in lower),
          "infeasible box or incomplete rational shock vector")
    weights = lower.copy()
    residual = 1-sum(lower.values())
    ordered = sorted(shocks, key=lambda k: ((-1 if maximize else 1)*shocks[k], k))
    for k in ordered:
        amount = min(residual, upper[k]-lower[k])
        weights[k] += amount
        residual -= amount
    _need(residual == 0 and sum(weights.values()) == 1, "extremum mass mismatch")
    value = sum(weights[k]*shocks[k] for k in weights)
    return value, weights


def scenarios():
    names = {
        "uniform_usd_log_appreciation": {k: 100 for k in AXIS},
        "china_only": {"china": 100},
        "euro_only": {"euro_area": 100},
        "vietnam_only": {"vietnam": 100},
        "venezuela_only": {"venezuela": 100},
        "afe_labeled_set_vs_others": {k: 100 if k in AFE_SET else -100 for k in AXIS},
        "mixed_fixed": {"china": 150, "euro_area": -100, "canada": 50, "vietnam": 200, "venezuela": -200},
    }
    return {label: {k: F(s.get(k, 0)) for k in AXIS} for label, s in names.items()}


def audit(blob, expected_sha, *, generated=False):
    old, new = parse(blob, expected_sha, generated=generated)
    ol, ou, op = feasible(old)
    nl, nu, np = feasible(new)
    cells = []
    for label, shocks in scenarios().items():
        lo, high = extrema(ol, ou, shocks, maximize=False)[0], extrema(ol, ou, shocks, maximize=True)[0]
        nlo, nhi = extrema(nl, nu, shocks, maximize=False)[0], extrema(nl, nu, shocks, maximize=True)[0]
        a = sum(op[k]*shocks[k] for k in AXIS)
        b = sum(np[k]*shocks[k] for k in AXIS)
        old_new = b-a
        contributions = {k: str((np[k]-op[k])*shocks[k]) for k in AXIS}
        _need(sum(F(v) for v in contributions.values()) == old_new and
              lo <= a <= high and nlo <= b <= nhi and nlo-high <= old_new <= nhi-lo,
              "sensitivity reconciliation failed")
        cells.append({
            "scenario": label, "shock_log_bp": {k: str(v) for k, v in shocks.items()},
            "old_feasible_point_log_bp": str(a), "new_feasible_point_log_bp": str(b),
            "old_min_log_bp": str(lo), "old_max_log_bp": str(high),
            "new_min_log_bp": str(nlo), "new_max_log_bp": str(nhi),
            "new_minus_old_feasible_point_log_bp": str(old_new),
            "difference_min_log_bp": str(nlo-high), "difference_max_log_bp": str(nhi-lo),
            "membership_addition_contribution_log_bp": str(sum(F(contributions[k]) for k in NEW_ONLY)),
            "membership_removal_contribution_log_bp": str(sum(F(contributions[k]) for k in OLD_ONLY)),
            "common_reweight_contribution_log_bp": str(sum(F(contributions[k]) for k in COMMON)),
        })
    body = {
        "schema": SCHEMA, "input_mode": "generated_only" if generated else "private_board_table2_transcription",
        "input_sha256": expected_sha, "source": SOURCE, "source_pdf": PDF, "disclaimer": RIGHTS,
        "old_basis_year": 2016, "new_basis_year": 2017, "announcement": "2019-01-15",
        "economic_meaning": "hypothetical weighted log index changes; positive foreign currency per USD shock is USD appreciation",
        "rounding_assumption": "nearest displayed 0.1 percentage point; closed 0.05pp box and exact sum1, not verified unrounded weights",
        "old_member_count": len(COMMON)+len(OLD_ONLY), "new_member_count": len(COMMON)+len(NEW_ONLY),
        "common_member_count": len(COMMON), "union_member_count": len(COMMON)+len(OLD_ONLY)+len(NEW_ONLY),
        "nonmembers_both_count": len(NEITHER),
        "old_displayed_weight_sum_unit": str(sum(v for v in old.values() if v is not None)),
        "new_displayed_weight_sum_unit": str(sum(v for v in new.values() if v is not None)),
        "old_feasible_point": {k: str(v) for k, v in op.items()},
        "new_feasible_point": {k: str(v) for k, v in np.items()},
        "point_weight_total_variation": str(sum(abs(np[k]-op[k]) for k in AXIS)/2),
        "scenarios": cells, "actual_fx_movements_used": False, "realized_return_established": False,
        "exact_historical_constituent_weights_verified": False, "causal_methodology_attribution_established": False,
        "original_receipt_verified": False, "commercial_rights_certified": False,
    }
    return {**body, "body_sha256": hashlib.sha256(native.canonical_json(body)).hexdigest()}


def redacted(report, receipt):
    return {"schema": SCHEMA, "input_mode": report["input_mode"],
            "old_member_count": report["old_member_count"], "new_member_count": report["new_member_count"],
            "common_member_count": report["common_member_count"], "union_member_count": report["union_member_count"],
            "scenario_count": len(report["scenarios"]),
            "body_sha256": report["body_sha256"], "receipt_sha256": hashlib.sha256(receipt).hexdigest(),
            "causal_methodology_attribution_established": False, "actual_fx_movements_used": False,
            "commercial_rights_certified": False}
