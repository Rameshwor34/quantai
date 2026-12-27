"""Vendor-error controls: schema checks, split / bad-tick detection and a cross-source audit.

Threat answered (guide, "Threats to validity"): *vendor error — splits, gaps, bad ticks*.
Control: schema checks on every panel, plus a sample audit of one source against another.

All functions take the long panel schema used across QuantAI (``date, ticker, close, volume``)
and the membership schema (``ticker, start, end``; empty ``end`` = still listed). They never
modify the data: they report what they find so a human decides what to drop or patch.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

PANEL_COLUMNS = ("date", "ticker", "close", "volume")
MEMBERSHIP_COLUMNS = ("ticker", "start", "end")
# Split / reverse-split ratios commonly seen in equity data.
SPLIT_RATIOS = (2.0, 3.0, 4.0, 5.0, 10.0, 1.5, 20.0)


def _issue(issues: list[str], cond: bool, message: str) -> None:
    if cond:
        issues.append(message)


def schema_check(panel: pd.DataFrame, *, max_zero_volume_share: float = 0.05) -> dict[str, Any]:
    """Check a long price panel. ``passed`` is False if any hard issue is found.

    Hard issues: missing columns, unparseable dates, null or non-positive prices, negative
    volume, duplicate (date, ticker) rows. Soft warning: zero-volume share above the threshold.
    """
    issues: list[str] = []
    warnings: list[str] = []
    missing = [c for c in PANEL_COLUMNS if c not in panel.columns]
    if missing:
        return {"passed": False, "issues": [f"missing columns: {missing}"], "warnings": [], "rows": int(len(panel))}

    d = panel.loc[:, list(PANEL_COLUMNS)].copy()
    dates = pd.to_datetime(d["date"], errors="coerce")
    close = pd.to_numeric(d["close"], errors="coerce")
    volume = pd.to_numeric(d["volume"], errors="coerce")

    n_bad_dates = int(dates.isna().sum())
    n_null_close = int((~np.isfinite(close.to_numpy(dtype=float, na_value=np.nan))).sum())
    n_nonpos_close = int((close <= 0).sum())
    n_neg_volume = int((volume < 0).sum())
    n_invalid_volume = int((~np.isfinite(volume.to_numpy(dtype=float, na_value=np.nan))).sum())
    n_null_ticker = int((~d["ticker"].map(lambda t: isinstance(t, str) and bool(t.strip()) and t == t.strip())).sum())
    n_dupes = int(pd.DataFrame({"date": dates, "ticker": d["ticker"]}).duplicated().sum())
    zero_vol_share = float((volume.fillna(0) == 0).mean()) if len(d) else 0.0

    _issue(issues, d.empty, "empty price panel")
    _issue(issues, n_bad_dates > 0, f"{n_bad_dates} unparseable dates")
    _issue(issues, n_null_ticker > 0, f"{n_null_ticker} rows without a ticker")
    _issue(issues, n_null_close > 0, f"{n_null_close} null, non-numeric or infinite prices")
    _issue(issues, n_nonpos_close > 0, f"{n_nonpos_close} non-positive prices")
    _issue(issues, n_neg_volume > 0, f"{n_neg_volume} negative volumes")
    _issue(issues, n_invalid_volume > 0, f"{n_invalid_volume} non-finite volumes")
    _issue(issues, n_dupes > 0, f"{n_dupes} duplicate (date, ticker) rows")
    _issue(warnings, zero_vol_share > max_zero_volume_share,
           f"zero-volume share {zero_vol_share:.1%} above {max_zero_volume_share:.0%}")

    valid_dates = dates.dropna()
    return {
        "passed": not issues,
        "issues": issues,
        "warnings": warnings,
        "rows": int(len(d)),
        "tickers": int(d["ticker"].nunique()),
        "start": valid_dates.min().date().isoformat() if len(valid_dates) else None,
        "end": valid_dates.max().date().isoformat() if len(valid_dates) else None,
        "duplicates": n_dupes,
        "non_positive_prices": n_nonpos_close,
        "null_prices": n_null_close,
        "negative_volumes": n_neg_volume,
        "invalid_volumes": n_invalid_volume,
        "zero_volume_share": zero_vol_share,
    }


def membership_check(membership: pd.DataFrame, panel: pd.DataFrame | None = None) -> dict[str, Any]:
    """Check membership intervals; if a panel is given, compare its rows with them.

    A ticker may leave a universe and come back, so several intervals are normal; intervals that
    *overlap* are an error. Prices outside membership are also normal (a stock trades before it joins
    an index, and its history feeds its features), so they are counted, not failed: the campaign masks
    them. A priced ticker with no interval at all is an error.
    """
    issues: list[str] = []
    missing = [c for c in MEMBERSHIP_COLUMNS if c not in membership.columns]
    if missing:
        return {"passed": False, "issues": [f"missing columns: {missing}"], "rows": int(len(membership))}
    m = membership.loc[:, list(MEMBERSHIP_COLUMNS)].copy()
    start = pd.to_datetime(m["start"], errors="coerce")
    end = pd.to_datetime(m["end"], errors="coerce")  # NaT = still listed
    n_bad_start = int(start.isna().sum())
    n_bad_end = int((end.isna() & m["end"].notna() & ~m["end"].astype(str).str.strip().isin(["", "NaT"])).sum())
    n_bad_ticker = int((~m["ticker"].map(lambda t: isinstance(t, str) and bool(t.strip()) and t == t.strip())).sum())
    n_inverted = int((end.notna() & start.notna() & (end < start)).sum())
    iv = pd.DataFrame({"ticker": m["ticker"], "start": start, "end": end}).sort_values(["ticker", "start"])
    prev_end = iv.groupby("ticker")["end"].shift(1)
    again = iv["ticker"].duplicated()
    n_overlap = int((again & (prev_end.isna() | (iv["start"] <= prev_end))).sum())
    _issue(issues, n_bad_start > 0, f"{n_bad_start} intervals without a start date")
    _issue(issues, n_bad_end > 0, f"{n_bad_end} intervals with malformed end dates")
    _issue(issues, n_bad_ticker > 0, f"{n_bad_ticker} intervals without a valid ticker")
    _issue(issues, n_inverted > 0, f"{n_inverted} intervals end before they start")
    _issue(issues, n_overlap > 0, f"{n_overlap} overlapping intervals")
    out: dict[str, Any] = {
        "rows": int(len(m)),
        "still_listed": int(end.isna().sum()),
        "ended": int(end.notna().sum()),
        "tickers_with_several_intervals": int(iv.loc[again, "ticker"].nunique()),
    }
    if panel is not None and not issues:
        dates = pd.to_datetime(panel["date"], errors="coerce").to_numpy()
        inside = np.zeros(len(panel), dtype=bool)
        rows_of = panel.reset_index(drop=True).groupby("ticker").indices
        for r in iv.itertuples(index=False):
            pos = rows_of.get(r.ticker)
            if pos is None or pd.isna(r.start):
                continue
            d = dates[pos]
            inside[pos] |= (d >= np.datetime64(r.start)) & (True if pd.isna(r.end) else d <= np.datetime64(r.end))
        no_interval = int((~panel["ticker"].isin(set(iv["ticker"]))).sum())
        out["panel_rows_without_interval"] = no_interval
        out["panel_rows_outside_interval"] = int((~inside).sum()) - no_interval
        _issue(issues, no_interval > 0, f"{no_interval} panel rows for tickers with no interval")
    out["issues"] = issues
    out["passed"] = not issues
    return out


def _nearest_split(ratio: float, tol: float) -> float | None:
    for r in SPLIT_RATIOS:
        for cand in (r, 1.0 / r):
            if abs(ratio / cand - 1.0) <= tol:
                return cand
    return None


def suspect_jumps(
    panel: pd.DataFrame,
    *,
    threshold: float = 0.4,
    revert_frac: float = 0.6,
    split_tol: float = 0.03,
) -> list[dict[str, Any]]:
    """Flag bar-to-bar price moves larger than ``threshold`` in absolute log terms.

    kind = ``bad_tick``  if the next bar undoes at least ``revert_frac`` of the move (a spike);
    kind = ``split_like`` if the price ratio is within ``split_tol`` of a common split ratio and
                          the move persists (unadjusted split or reverse split);
    kind = ``jump``       otherwise (a real crash or rally that a human should look at).
    """
    d = panel.loc[:, ["date", "ticker", "close"]].copy()
    d["date"] = pd.to_datetime(d["date"])
    d = d.sort_values(["ticker", "date"])
    out: list[dict[str, Any]] = []
    for ticker, g in d.groupby("ticker", sort=True):
        px = g["close"].to_numpy(dtype=float)
        if len(px) < 2:
            continue
        lr = np.diff(np.log(px))
        dates = g["date"].to_numpy()
        skip_next = -1
        for i in np.flatnonzero(np.abs(lr) > np.log1p(threshold)):
            if i == skip_next:  # the reverting leg of a bad tick already reported
                continue
            move = lr[i]
            nxt = lr[i + 1] if i + 1 < len(lr) else 0.0
            ratio = float(np.exp(move))
            if np.sign(nxt) == -np.sign(move) and abs(nxt) >= revert_frac * abs(move):
                kind = "bad_tick"
                skip_next = i + 1
            elif _nearest_split(ratio, split_tol) is not None:
                kind = "split_like"
            else:
                kind = "jump"
            out.append({
                "ticker": str(ticker),
                "date": pd.Timestamp(dates[i + 1]).date().isoformat(),
                "ratio": ratio,
                "kind": kind,
            })
    return out


def cross_source_audit(
    source_a: pd.DataFrame,
    source_b: pd.DataFrame,
    *,
    tol: float = 0.005,
    max_mismatch_rate: float = 0.01,
    max_tickers: int = 50,
    seed: int = 42,
) -> dict[str, Any]:
    """Compare two vendors on a deterministic sample of shared tickers and overlapping dates.

    Compares bar-to-bar simple returns (robust to adjusted vs unadjusted *levels* that differ by a
    constant factor) and the stability of the level ratio a/b. A split applied in one source but
    not the other shows up as a return mismatch on that date.
    """
    if not np.isfinite(tol) or tol < 0 or not 0 <= max_mismatch_rate <= 1 or max_tickers < 1:
        raise ValueError("invalid cross-source audit settings")
    a = source_a.loc[:, ["date", "ticker", "close"]].copy()
    b = source_b.loc[:, ["date", "ticker", "close"]].copy()
    for f in (a, b):
        f["date"] = pd.to_datetime(f["date"])
        f["close"] = pd.to_numeric(f["close"], errors="coerce")
        if (
            f["date"].isna().any() or not np.isfinite(f["close"].to_numpy(dtype=float, na_value=np.nan)).all() or (f["close"] <= 0).any()
            or f.duplicated(["date", "ticker"]).any()
            or not f["ticker"].map(lambda t: isinstance(t, str) and bool(t.strip()) and t == t.strip()).all()
        ):
            raise ValueError("invalid or duplicate cross-source observations")
    shared = sorted(set(a["ticker"]) & set(b["ticker"]))
    rng = np.random.default_rng(seed)
    if len(shared) > max_tickers:
        shared = sorted(rng.choice(np.array(shared, dtype=object), size=max_tickers, replace=False).tolist())
    result: dict[str, Any] = {
        "tickers_a": int(a["ticker"].nunique()),
        "tickers_b": int(b["ticker"].nunique()),
        "tickers_shared": int(len(set(a["ticker"]) & set(b["ticker"]))),
        "tickers_compared": int(len(shared)),
        "tolerance": float(tol),
        "max_mismatch_rate": float(max_mismatch_rate),
    }
    if not shared:
        result.update({"passed": False, "reason": "no shared tickers", "compared_returns": 0,
                       "mismatches": 0, "mismatch_rate": None, "worst": [], "per_ticker": []})
        return result

    per_ticker: list[dict[str, Any]] = []
    worst: list[dict[str, Any]] = []
    total = mism = only_a = only_b = 0
    for t in shared:
        sa = a[a["ticker"] == t].drop_duplicates("date").set_index("date")["close"].sort_index()
        sb = b[b["ticker"] == t].drop_duplicates("date").set_index("date")["close"].sort_index()
        lo, hi = max(sa.index.min(), sb.index.min()), min(sa.index.max(), sb.index.max())
        if lo > hi:
            per_ticker.append({"ticker": t, "overlap_days": 0})
            continue
        wa, wb = sa.loc[lo:hi], sb.loc[lo:hi]
        only_a += int(len(wa.index.difference(wb.index)))
        only_b += int(len(wb.index.difference(wa.index)))
        common = wa.index.intersection(wb.index)
        # Compare identical adjacent vendor intervals, not multi-bar changes spanning
        # a date observed by only one source. Calendar weekends remain admissible.
        prev_a = wa.index.to_series().shift(1).reindex(common)
        prev_b = wb.index.to_series().shift(1).reindex(common)
        matched = prev_a.eq(prev_b) & prev_a.notna()
        ra = wa.pct_change(fill_method=None).reindex(common)[matched]
        rb = wb.pct_change(fill_method=None).reindex(common)[matched]
        diff = (ra - rb).abs()
        bad = diff > tol
        n = int(diff.notna().sum())
        k = int(bad.sum())
        total += n
        mism += k
        ratio = np.log(wa.reindex(common) / wb.reindex(common))
        per_ticker.append({
            "ticker": t,
            "overlap_days": int(len(common)),
            "returns_compared": n,
            "mismatched_intervals_excluded": max(0, len(common) - 1 - n),
            "mismatches": k,
            "level_ratio_log_std": float(ratio.std(ddof=1)) if len(ratio) > 1 else 0.0,
        })
        for dt in diff[bad].sort_values(ascending=False).index[:3]:
            worst.append({"ticker": t, "date": dt.date().isoformat(),
                          "return_a": float(ra.loc[dt]), "return_b": float(rb.loc[dt])})
    worst.sort(key=lambda w: abs(w["return_a"] - w["return_b"]), reverse=True)
    rate = float(mism / total) if total else None
    result.update({
        "compared_returns": int(total),
        "mismatches": int(mism),
        "mismatch_rate": rate,
        "dates_only_in_a": int(only_a),
        "dates_only_in_b": int(only_b),
        "passed": bool(total > 0 and rate is not None and rate <= max_mismatch_rate),
        "worst": worst[:10],
        "per_ticker": per_ticker,
    })
    if total == 0:
        result["reason"] = "no overlapping dates"
    return result


def flagged_discrepancy_review(primary: pd.DataFrame, comparison: pd.DataFrame, *, tolerance: float = .005) -> dict:
    """Compare every retrospective jump candidate, not a sampled universe.

    Match exact ticker/current/prior observed date labels. Do not compress
    distinct native intervals into a joint-date return. A matched comparison
    is only agreement of price claims, never independent issuer identity,
    action terms, time of close, calendar completeness or entitlement.
    The second leg of a suspected spike is separately compared.
    """
    from collections import Counter, defaultdict

    if not np.isfinite(tolerance) or not 0 <= tolerance < 1:
        raise ValueError("comparison tolerance must be finite and in [0, 1)")
    fields = ["date", "ticker", "close"]

    def prepare(frame):
        if not set(fields) <= set(frame.columns) or frame.empty:
            raise ValueError("nonempty date, ticker and close inputs required")
        d = frame[fields].copy()
        if pd.api.types.is_numeric_dtype(d["date"]):
            raise ValueError("native date labels required, not inferred epoch numbers")
        d["date"] = pd.to_datetime(d["date"], errors="raise")
        if d["date"].isna().any() or d["date"].dt.tz is not None or not d["date"].eq(d["date"].dt.normalize()).all():
            raise ValueError("native date labels required, not inferred timestamp sessions")
        if not d["ticker"].map(lambda v: type(v) is str and bool(v) and v == v.strip()).all():
            raise ValueError("nonempty exact ticker labels required")
        d["close"] = pd.to_numeric(d["close"], errors="coerce")
        return d.sort_values(["ticker", "date"])

    a, b = prepare(primary), prepare(comparison)
    if a.duplicated(["ticker", "date"]).any() or not np.isfinite(a["close"]).all() or (a["close"] <= 0).any():
        raise ValueError("primary candidate scan needs unique labels and positive finite prices")
    hits = suspect_jumps(a)
    names = {h["ticker"] for h in hits}
    primary_groups = {t: g.set_index("date")["close"] for t, g in a[a["ticker"].isin(names)].groupby("ticker")}
    secondary_groups = {t: g.set_index("date")["close"] for t, g in b[b["ticker"].isin(names)].groupby("ticker")}
    counts, reversal = Counter(), Counter()
    by_kind = defaultdict(Counter)

    def compare(a, b, day):
        if b is None or day not in b.index:
            return "no_secondary_current_label"
        if not b.index.is_unique:
            return "secondary_duplicate_labels"
        i, j = a.index.get_loc(day), b.index.get_loc(day)
        if not i or not j:
            return "no_predecessor"
        if a.index[i-1] != b.index[j-1]:
            return "different_predecessor"
        vals = np.array([a.iloc[i-1], a.iloc[i], b.iloc[j-1], b.iloc[j]], dtype=float)
        if not np.isfinite(vals).all() or (vals <= 0).any():
            return "invalid_price"
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
            diff = abs(vals[1]/vals[0] - vals[3]/vals[2])
        if not np.isfinite(diff):
            return "invalid_price"
        return "comparison_agreement" if diff <= tolerance else "comparison_disagreement"

    for h in hits:
        x = primary_groups[h["ticker"]]
        y = secondary_groups.get(h["ticker"])
        date = pd.Timestamp(h["date"])
        status = compare(x, y, date)
        counts[status] += 1
        by_kind[h["kind"]][status] += 1
        if h["kind"] == "bad_tick":
            next_pos = x.index.get_loc(date)+1
            next_status = compare(x, y, x.index[next_pos]) if next_pos < len(x) else "no_primary_reversion_label"
            reversal[next_status] += 1
    if sum(counts.values()) != len(hits):
        raise ArithmeticError("candidate partition failed")
    return {"schema": "quantai-flagged-discrepancy-review-v1", "candidate_count": len(hits),
            "candidate_assets": len(names), "comparison_tolerance_absolute_simple_return": float(tolerance),
            "candidate_partition": dict(counts), "partition_by_candidate_kind": {k: dict(v) for k, v in by_kind.items()},
            "bad_tick_reversion_leg_partition": dict(reversal),
            "candidate_matching_basis": "exact ticker and current and native previous date labels; no calendar or identity certification",
            "unresolved_corporate_action_candidates": len(hits), "auto_corrected_candidates": 0,
            "scope": "Retrospective comparison of price claims; no corrections, entitlement, first-availability or trade claim."}
