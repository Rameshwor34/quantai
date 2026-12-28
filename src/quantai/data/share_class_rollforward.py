"""Exact two-class documentary share rollforward; economic and voting bases separate."""

import re
from datetime import date
from fractions import Fraction
from itertools import combinations


def _keys(r, expected):
    if not isinstance(r, dict) or set(r) != set(expected.split()):
        raise ValueError("unexpected exact record shape")


def _int(v, minimum=0):
    if type(v) is not int or not minimum <= v <= 10**12:
        raise ValueError("invalid bounded integer")
    return v


def _text(v):
    if not isinstance(v, str) or not 1 <= len(v) <= 512 or v != v.strip():
        raise ValueError("invalid identity or source label")
    return v


def _day(v):
    if not isinstance(v, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", v):
        raise ValueError("invalid calendar day")
    return date.fromisoformat(v)


def _year(v):
    if type(v) is not int or not 1900 <= v <= 9999:
        raise ValueError("invalid year")
    return v


def _snapshot(r, ratio):
    _keys(r, "a b reported_a_equivalent_rounded")
    cells = []
    for k in ("a", "b"):
        _keys(r[k], "issued treasury outstanding")
        issued, treasury, outstanding = (_int(r[k][a]) for a in ("issued", "treasury", "outstanding"))
        if issued - treasury != outstanding:
            raise ValueError("issued less treasury must equal outstanding")
        cells.extend((issued, treasury, outstanding))
    eq = Fraction(cells[2]) + Fraction(cells[5], ratio)
    reported = r["reported_a_equivalent_rounded"]
    if reported is not None and abs(eq - _int(reported)) > Fraction(1, 2):
        raise ValueError("reported rounded economic equivalent disagrees")
    return tuple(cells), eq


def share_class_rollforward(spec):
    """Reconcile reported same-unit, calendar-year two-class snapshots.

    Scope: one-way A-to-B conversion plus separately declared treasury
    acquisitions/reissues only. No assumption of transaction order, market
    prices, actual cash, beneficial ownership or exercise of voting rights.
    Retrospective source filing/recording dates are not historical receipt.
    """
    _keys(spec, "scope issuer class_a_id class_b_id rights split_bridge vintages")
    if spec["scope"] not in (
        "fictional_share_class_rollforward",
        "retrospective_documentary_share_class_rollforward",
    ):
        raise ValueError("documentary or fictional scope only")
    _text(spec["issuer"])
    if _text(spec["class_a_id"]) == _text(spec["class_b_id"]):
        raise ValueError("distinct class identities required")
    rights = spec["rights"]
    _keys(
        rights,
        "basis effective_day conversion_multiplier b_economic_denominator b_vote_denominator reverse_allowed",
    )
    ratio = _int(rights["conversion_multiplier"], 1)
    vote_denom = _int(rights["b_vote_denominator"], 1)
    basis, effective = _text(rights["basis"]), _day(rights["effective_day"])
    if _int(rights["b_economic_denominator"], 1) != ratio or rights["reverse_allowed"] is not False:
        raise ValueError("scope requires economic equivalence and one-way conversion")
    split = spec["split_bridge"]
    split_report = None
    if split is not None:
        _keys(
            split,
            "factor old_conversion_multiplier old_b_economic_denominator old_b_vote_denominator effective_day",
        )
        factor = _int(split["factor"], 2)
        old_ratio = _int(split["old_conversion_multiplier"], 1)
        old_vote = _int(split["old_b_vote_denominator"], 1)
        if (
            _int(split["old_b_economic_denominator"], 1) != old_ratio
            or factor * old_ratio != ratio
            or factor * old_vote != vote_denom
            or _day(split["effective_day"]) != effective
        ):
            raise ValueError("split basis must conserve economic and voting rights")
        split_report = {
            "factor": factor,
            "old_votes_after_conversion": str(Fraction(old_ratio, old_vote)),
            "new_votes_after_conversion": str(Fraction(ratio, vote_denom)),
        }
    vintages = spec["vintages"]
    if not isinstance(vintages, list) or not 1 <= len(vintages) <= 32:
        raise ValueError("bounded vintage count required")
    seen, parsed = set(), []

    def votes(s):
        return Fraction(s[2]) + Fraction(s[5], vote_denom)

    for v in vintages:
        _keys(v, "id source_filed_day recorded_day basis opening_year opening periods source_ref")
        ident, filed, captured = _text(v["id"]), _day(v["source_filed_day"]), _day(v["recorded_day"])
        _text(v["source_ref"])
        if ident in seen or filed > captured or v["basis"] != basis:
            raise ValueError("duplicate vintage or mismatched source/basis")
        seen.add(ident)
        year = _year(v["opening_year"])
        if effective > date(year, 12, 31):
            raise ValueError("opening earlier than declared unit basis")
        prev, econ = _snapshot(v["opening"], ratio)
        snapshots = {year: prev}
        reported = {year: v["opening"]["reported_a_equivalent_rounded"]}
        actions, rows = {}, []
        if not isinstance(v["periods"], list) or not 1 <= len(v["periods"]) <= 100:
            raise ValueError("invalid period count")
        for r in v["periods"]:
            _keys(
                r,
                "year converted_a created_b treasury_acquired_a treasury_acquired_b treasury_reissued_a treasury_reissued_b closing",
            )
            nxt = _year(r["year"])
            if nxt != year + 1 or date(nxt, 12, 31) > filed:
                raise ValueError("noncontiguous or not-yet-ended reporting period")
            ca, cb, aa, ab, ra, rb = (
                _int(r[k])
                for k in (
                    "converted_a",
                    "created_b",
                    "treasury_acquired_a",
                    "treasury_acquired_b",
                    "treasury_reissued_a",
                    "treasury_reissued_b",
                )
            )
            if cb != ca * ratio or ca > prev[2] + ra:
                raise ValueError("declared conversion differs from one-way ratio/support")
            close, end_econ = _snapshot(r["closing"], ratio)
            expected = (
                prev[0] - ca,
                prev[1] + aa - ra,
                prev[2] - ca - aa + ra,
                prev[3] + cb,
                prev[4] + ab - rb,
                prev[5] + cb - ab + rb,
            )
            if close != expected:
                raise ValueError("reported close does not reconcile conversion/treasury flows")
            conv_econ = -ca + Fraction(cb, ratio)
            tr_econ = ra - aa + Fraction(rb - ab, ratio)
            conv_vote = -ca + Fraction(cb, vote_denom)
            tr_vote = ra - aa + Fraction(rb - ab, vote_denom)
            assert conv_econ == 0 and end_econ - econ == conv_econ + tr_econ
            assert votes(close) - votes(prev) == conv_vote + tr_vote
            rows.append(
                {
                    "year": nxt,
                    "converted_a": ca,
                    "created_b": cb,
                    "opening_economic_a_equivalent": str(econ),
                    "closing_economic_a_equivalent": str(end_econ),
                    "conversion_economic_change": str(conv_econ),
                    "treasury_economic_change": str(tr_econ),
                    "opening_a_vote_equivalent": str(votes(prev)),
                    "closing_a_vote_equivalent": str(votes(close)),
                    "conversion_vote_change": str(conv_vote),
                    "treasury_vote_change": str(tr_vote),
                }
            )
            snapshots[nxt] = close
            reported[nxt] = r["closing"]["reported_a_equivalent_rounded"]
            actions[nxt] = (ca, cb, aa, ab, ra, rb)
            prev, econ, year = close, end_econ, nxt
        parsed.append((ident, rows, snapshots, actions, reported))

    match_snap = match_act = snap_conf = act_conf = round_conf = overlap_snap = overlap_act = 0
    for (_, _, s1, a1, r1), (_, _, s2, a2, r2) in combinations(parsed, 2):
        for year in s1.keys() & s2.keys():
            overlap_snap += 1
            match_snap += sum(a == b for a, b in zip(s1[year], s2[year], strict=True))
            snap_conf += s1[year] != s2[year]
            if r1[year] is not None and r2[year] is not None:
                round_conf += r1[year] != r2[year]
        for year in a1.keys() & a2.keys():
            overlap_act += 1
            match_act += sum(a == b for a, b in zip(a1[year], a2[year], strict=True))
            act_conf += a1[year] != a2[year]
    cross = {
        "overlapping_snapshots": overlap_snap,
        "overlapping_periods": overlap_act,
        "matched_snapshot_cells": match_snap,
        "matched_action_cells": match_act,
        "snapshot_conflicts": snap_conf,
        "action_conflicts": act_conf,
        "reported_rounded_conflicts": round_conf,
        "all_overlapping_cells_equal": bool(overlap_snap) and not (snap_conf or act_conf or round_conf),
    }
    return {
        "scope": spec["scope"],
        "issuer": spec["issuer"],
        "class_a_id": spec["class_a_id"],
        "class_b_id": spec["class_b_id"],
        "split_bridge": split_report,
        "vintages": [{"id": ident, "periods": rows} for ident, rows, _, _, _ in parsed],
        "cross_vintage": cross,
        "actual_holder_entitlements_verified": False,
        "historical_receipt_verified": False,
        "actual_cash_or_price_inferred": False,
        "trade_authorized": False,
    }
