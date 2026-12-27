"""Conditional partial identification of missing historical equity cohort observations.

This is not a trade simulation or delisting-return reconstruction. Returns and bounds are
conditional on unlevered nonnegative-price assets and correctness of unverified source values.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.data.audit import membership_check, schema_check
from quantai.data.equities import spans_by_ticker
from quantai.data.equity_provenance import lineage_digest, validate_lineage, verify_source_fingerprints
from quantai.data.equity_reconstruction_audit import FILES
from quantai.data.manifest import load_manifest, sha256_file, verify_manifest

FIXED_YEARS = (2018, 2025)
MISSING_CAPS = (0., .20, 1.)
BASIS_POLICIES = {
    "all_declared_and_unverified": {"provider_adjusted_close", "legacy_cache_basis_unverified", "archive_adjustment_claim_unverified"},
    "strict_provider_declared_adjusted": {"provider_adjusted_close"},
}
ENDPOINT_STATES = ("both_missing", "start_missing", "end_missing", "both_present")
RETURN_STATES = ("both_missing", "start_missing", "end_missing", "membership_boundary", "source_identity_boundary",
                 "unresolved_vendor_conflict", "basis_not_admitted", "known_source_return")


def return_bounds(known_returns, expected: int, *, missing_caps=MISSING_CAPS) -> dict:
    """Sharp mean and event-rate bounds given nonnegative prices, no finite unknown upside assumption."""
    x = np.asarray(known_returns, dtype=float)
    if type(expected) is not int or expected < len(x) or expected < 0 or not np.isfinite(x).all() or (x < -1).any():
        raise ValueError("invalid expected count or nonnegative-price simple-return support")
    if any(not np.isfinite(c) or c < -1 for c in missing_caps):
        raise ValueError("missing-return upper caps must be finite and at least -1")
    return _bounds(float(x.sum()), len(x), expected, int((x < 0).sum()), int((x <= -.10).sum()), missing_caps)


def _bounds(total, known, expected, negative, severe, caps):
    unknown = expected - known
    if not expected:
        return {"expected": 0, "known": 0, "unknown": 0, "observed_only_mean": None, "known_contribution_full_denominator": None,
                "conditional_lower": None, "conditional_upper": None, "upper_unbounded": False,
                "missing_cap_upper_sensitivity": {str(c): None for c in caps}, "negative_rate_bounds": None, "loss_ge_10pct_rate_bounds": None}
    return {"expected": expected, "known": known, "unknown": unknown,
            "observed_only_mean": total / known if known else None,
            "known_contribution_full_denominator": total / expected,
            "conditional_lower": (total - unknown) / expected,
            "conditional_upper": total / expected if not unknown else None, "upper_unbounded": bool(unknown),
            "missing_cap_upper_sensitivity": {str(c): (total + unknown * c) / expected for c in caps},
            "negative_rate_bounds": [negative / expected, (negative + unknown) / expected],
            "loss_ge_10pct_rate_bounds": [severe / expected, (severe + unknown) / expected]}


def _spell(dates, spans):
    result = np.full(len(dates), -1, dtype=int)
    for i, (start, end) in enumerate(spans):
        mask = (dates >= start) & ((dates <= end) if end is not None else True)
        if np.any(result[mask] >= 0):
            raise ValueError("overlapping membership intervals")
        result[mask] = i
    return result


def _longest_run(mask) -> int:
    ix = np.flatnonzero(mask)
    if len(ix) == 0:
        return 0
    return int(max(map(len, np.split(ix, np.flatnonzero(np.diff(ix) != 1) + 1))))


def cohort_transition_audit(lineage: pd.DataFrame, membership: pd.DataFrame, calendar,
                            *, year: int, basis_policy: str) -> dict:
    """Fixed start-session members; price presence, identity safety, and liquidity are distinct."""
    if basis_policy not in BASIS_POLICIES:
        raise ValueError("unknown basis policy")
    cal = pd.DatetimeIndex(calendar)
    if cal.hasnans or cal.tz is not None or not cal.is_unique or not cal.is_monotonic_increasing or not cal.equals(cal.normalize()):
        raise ValueError("invalid explicit observed-session calendar")
    cal = cal[cal.year == year]
    if len(cal) < 2:
        raise ValueError("year has fewer than two expected observed sessions")
    starts, ends = cal[:-1], cal[1:]
    spans = spans_by_ticker(membership)
    check = membership_check(membership)
    if not check["passed"]:
        raise ValueError(f"invalid candidate membership: {check['issues']}")
    required = {"date", "ticker", "close", "volume", "source_id", "identity_seam", "vendor_conflict_assumed", "price_basis"}
    if not required.issubset(lineage.columns):
        raise ValueError("missing source lineage fields")
    p = lineage.copy()
    p["date"] = pd.to_datetime(p["date"])
    p = p[p["date"].dt.year == year]
    if p.duplicated(["date", "ticker"]).any() or not p["date"].isin(cal).all():
        raise ValueError("invalid duplicate or off-calendar bars")
    if not p.empty and (not schema_check(p)["passed"] or not set(p["price_basis"]).issubset(BASIS_POLICIES["all_declared_and_unverified"])):
        raise ValueError("invalid observed prices or unrecognized basis category")
    if p[["source_id", "identity_seam", "vendor_conflict_assumed"]].isna().any().any():
        raise ValueError("missing mandatory source identity or assumption flag")
    groups = {t: g.set_index("date") for t, g in p.groupby("ticker")}
    expected = np.zeros(len(starts), dtype=int)
    known_count = np.zeros(len(starts), dtype=int)
    known_sum = np.zeros(len(starts))
    negative = np.zeros(len(starts), dtype=int)
    severe = np.zeros(len(starts), dtype=int)
    positive_volume = np.zeros(len(starts), dtype=int)
    endpoint_counts = dict.fromkeys(ENDPOINT_STATES, 0)
    reasons = dict.fromkeys(RETURN_STATES, 0)
    missing_assets = no_known_assets = cohort_assets = missing_runs = longest = 0
    for ticker, spell_ranges in sorted(spans.items()):
        s_spell, e_spell = _spell(starts, spell_ranges), _spell(ends, spell_ranges)
        eligible = s_spell >= 0
        if not eligible.any():
            continue
        cohort_assets += 1
        expected += eligible
        group = groups.get(ticker, pd.DataFrame(columns=p.columns.drop("date"), index=pd.DatetimeIndex([])))
        a, b = group.reindex(starts), group.reindex(ends)
        has_a = a["close"].notna().to_numpy()
        has_b = b["close"].notna().to_numpy()
        endpoint = np.select([~has_a & ~has_b, ~has_a, ~has_b], ["both_missing", "start_missing", "end_missing"], default="both_present")
        for state in ENDPOINT_STATES:
            endpoint_counts[state] += int((eligible & (endpoint == state)).sum())
        both = has_a & has_b
        same_spell = (e_spell == s_spell) & eligible
        a_source = a["source_id"].astype("string").fillna("<missing>").to_numpy()
        b_source = b["source_id"].astype("string").fillna("<missing>").to_numpy()
        same_identity = (a_source == b_source) & ~b["identity_seam"].eq(True).to_numpy()
        conflict = a["vendor_conflict_assumed"].eq(True).to_numpy() | b["vendor_conflict_assumed"].eq(True).to_numpy()
        basis = a["price_basis"].isin(BASIS_POLICIES[basis_policy]).to_numpy() & b["price_basis"].isin(BASIS_POLICIES[basis_policy]).to_numpy()
        reason = np.select([~has_a & ~has_b, ~has_a, ~has_b, ~same_spell, ~same_identity, conflict, ~basis],
                           ["both_missing", "start_missing", "end_missing", "membership_boundary", "source_identity_boundary",
                            "unresolved_vendor_conflict", "basis_not_admitted"], default="known_source_return")
        known = eligible & both & same_spell & same_identity & ~conflict & basis
        if not np.array_equal(known, eligible & (reason == "known_source_return")):
            raise ArithmeticError("return admission mask/reason disagreement")
        for state in RETURN_STATES:
            reasons[state] += int((eligible & (reason == state)).sum())
        # Positive volume is an independent observational condition, never a fillability claim.
        positive_volume += eligible & both & pd.to_numeric(a["volume"], errors="coerce").gt(0).to_numpy() & pd.to_numeric(b["volume"], errors="coerce").gt(0).to_numpy()
        if known.any():
            ra = pd.to_numeric(a.loc[known, "close"]).to_numpy(dtype=float)
            rb = pd.to_numeric(b.loc[known, "close"]).to_numpy(dtype=float)
            returns = rb / ra - 1.
            if not np.isfinite(returns).all() or (returns < -1).any():
                raise ValueError("invalid admitted source return")
            known_sum[known] += returns
            negative[known] += returns < 0
            severe[known] += returns <= -.10
            known_count += known
        unknown = eligible & ~known
        if unknown.any():
            missing_assets += 1
            no_known_assets += int(not known.any())
            ix = np.flatnonzero(unknown)
            missing_runs += 1 + int(np.sum(np.diff(ix) != 1))
            longest = max(longest, _longest_run(unknown))
    pooled = _bounds(float(known_sum.sum()), int(known_count.sum()), int(expected.sum()),
                     int(negative.sum()), int(severe.sum()), MISSING_CAPS)
    session_bounds = [_bounds(float(s), int(k), int(n), int(neg), int(sev), MISSING_CAPS)
                      for s, k, n, neg, sev in zip(known_sum, known_count, expected, negative, severe, strict=True) if n]
    def average(values):
        return float(np.mean(values)) if values else None
    return {"year": year, "basis_policy": basis_policy, "calendar_sessions": len(cal),
            "adjacent_intervals": len(starts), "nonempty_cohort_intervals": len(session_bounds), "candidate_assets": cohort_assets,
            "asset_cohorts_with_unknown_intervals": missing_assets, "asset_cohorts_with_no_known_intervals": no_known_assets,
            "unknown_interval_runs": missing_runs, "longest_consecutive_unknown_intervals": longest,
            "endpoint_availability_counts": endpoint_counts, "return_admission_reason_counts": reasons,
            "positive_volume_both_endpoints": int(positive_volume.sum()), "pooled_member_interval_bounds": pooled,
            "equal_session_mean_bounds": {"conditional_lower": average([b["conditional_lower"] for b in session_bounds]),
                "conditional_upper": None if any(b["upper_unbounded"] for b in session_bounds) else average([b["conditional_upper"] for b in session_bounds]),
                "upper_unbounded": any(b["upper_unbounded"] for b in session_bounds),
                "missing_cap_upper_sensitivity": {str(c): average([b["missing_cap_upper_sensitivity"][str(c)] for b in session_bounds]) for c in MISSING_CAPS}},
            "interpretation": "Start-session member cohort fixed; membership and source claims retrospective. Unknown is not delisting, zero, or executable position. Either endpoint vendor-conflict flag conservatively excludes the interval."}


def audit_missingness(bundle: Path, source_root: Path) -> dict:
    """Authenticate full stored bytes, then decode only fixed-year bounded panel rows."""
    bundle, source_root = Path(bundle), Path(source_root)
    root = bundle / "raw/real"
    manifest = load_manifest(bundle / "manifest.yaml")
    if issues := verify_manifest(manifest, bundle, names=FILES):
        raise ValueError(f"reconstruction manifest gate: {issues}")
    for name, filename in FILES.items():
        registered = Path(manifest["datasets"][name]["path"])
        if not registered.is_absolute():
            registered = bundle / registered
        if registered.resolve() != (root / filename).resolve():
            raise ValueError("noncanonical reconstruction manifest path")
    meta = json.loads((root / "equities_provenance.json").read_text(encoding="utf-8"))
    digest = meta.pop("metadata_sha256")
    if lineage_digest(meta) != digest:
        raise ValueError("reconstruction metadata digest mismatch")
    for filename in list(FILES.values())[:-1]:
        if meta["output_sha256"].get(filename) != sha256_file(root / filename):
            raise ValueError(f"reconstruction output fingerprint mismatch: {filename}")
    if issues := verify_source_fingerprints(meta["inputs"], source_root):
        raise ValueError(f"reconstruction source snapshot gate: {issues}")
    membership = pd.read_parquet(root / "equities_candidate_membership.parquet")
    output = {}
    for year in FIXED_YEARS:
        filters = [("date", ">=", f"{year}-01-01"), ("date", "<=", f"{year}-12-31")]
        panel = pd.read_parquet(root / "equities_panel.parquet", filters=filters)
        lineage = pd.read_parquet(root / "equities_provenance.parquet", filters=filters)
        validate_lineage(panel, lineage)
        if not set(lineage["source_id"]).issubset(meta["inputs"]):
            raise ValueError("unknown source lineage")
        calendar = pd.DatetimeIndex(pd.to_datetime(panel["date"]).unique()).sort_values()
        output[str(year)] = {policy: cohort_transition_audit(lineage, membership, calendar, year=year, basis_policy=policy)
                             for policy in BASIS_POLICIES}
    result = {"status": "conditional_missingness_sensitivity_only", "years": list(FIXED_YEARS),
              "source_metadata_sha256": digest, "verified_source_files": len(meta["inputs"]),
              "fixed_missing_return_caps": list(MISSING_CAPS), "years_summary": output,
              "real_market_returns_verified": False, "model_or_trading_run": False,
              "assumptions": "Conditional long-only unlevered simple-return lower support -1; no universal finite upper bound. Caps apply only to unknown returns, not clipping known observations. Source adjustment basis and historical publication not independently verified."}
    result["aggregate_sha256"] = lineage_digest(result)
    return result


def fixed_position_return_bounds(position_weights, observed_returns, *, cash_weight, cash_return,
                                 missing_upper_caps=MISSING_CAPS) -> dict:
    """One-period value-weighted partial identification, not a backtest.

    Explicit nonnegative *opening* NAV weights (not target weights) and
    same-currency total return claims. Missing long equity outcomes can
    lose at most their opening exposure under limited liability, but have
    no unconditional finite upper bound. No forced-sale or closing mark
    inference, renormalization, trading/cost, leverage, or path compounding.
    """
    from decimal import Decimal, InvalidOperation, localcontext

    def number(value):
        if type(value) not in {int,float,str}:
            raise ValueError("explicit numeric fraction required")
        try:
            d=Decimal(str(value))
        except InvalidOperation as exc:
            raise ValueError("invalid numeric fraction") from exc
        if not d.is_finite() or d.as_tuple().exponent < -18 or abs(d)>Decimal("1e12"):
            raise ValueError("finite bounded fractions of at most 18 decimal places required")
        return d

    if (type(position_weights) is not list or type(observed_returns) is not list
            or not 1<=len(position_weights)<=10000 or len(observed_returns)!=len(position_weights)):
        raise ValueError("one explicit opening weight per return cell required")
    with localcontext() as ctx:
        ctx.prec=60
        weights=[number(x) for x in position_weights]
        cw=number(cash_weight)
        if min(*weights,cw)<0 or sum(weights,Decimal(0))+cw!=1:
            raise ValueError("unlevered opening equity and cash weights must sum exactly to one")
        if cw>0 and cash_return is None:
            raise ValueError("positive opening cash requires its observed or stipulated period return")
        cr=number(cash_return) if cash_return is not None else Decimal(0)
        if cr < -1:
            raise ValueError("cash return below minus one is unsupported")
        if type(missing_upper_caps) not in {list,tuple} or not 1<=len(missing_upper_caps)<=50:
            raise ValueError("explicit bounded missing-outcome upper cap grid required")
        caps=[number(x) for x in missing_upper_caps]
        if not caps or len(caps)>50 or len(set(caps))!=len(caps) or min(caps)<-1:
            raise ValueError("explicit finite unique missing-outcome upper caps >= -1 required")
        missing=Decimal(0)
        contribution=cw*cr
        held=held_missing=unheld_missing=0
        for w, raw in zip(weights,observed_returns,strict=True):
            held+=w>0
            if raw is None:
                if w>0:
                    missing+=w
                    held_missing+=1
                else:
                    unheld_missing+=1
                continue
            r=number(raw)
            if r < -1:
                raise ValueError("unlevered equity total return below minus one is unsupported")
            contribution+=w*r
        lower=contribution-missing
        result={"schema":"quantai-fixed-position-return-bounds-v1",
                "held_asset_count":held,"missing_held_asset_count":held_missing,"missing_unheld_asset_count":unheld_missing,
                "opening_cash_weight":str(cw),"missing_opening_nav_weight":str(missing),
                "known_contribution_to_full_opening_nav":str(contribution),
                "conditional_gross_return_lower":str(lower),
                "conditional_gross_return_upper":str(contribution) if not missing else None,
                "upper_unbounded":bool(missing),
                "upper_cap_sensitivity":[{"stipulated_missing_return_cap":str(cap),"conditional_upper":str(contribution+missing*cap)} for cap in caps],
                "scope":"One unlevered long-equity opening allocation plus cash; missing equity outcome lower bound -100%, upper unbounded unless explicitly stipulated. Not realized performance or liquidation; do not compound across periods."}
    return result
