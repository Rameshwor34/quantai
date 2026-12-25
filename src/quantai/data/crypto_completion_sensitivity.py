"""Retrospective Coin Metrics asset-completion clock sensitivity, not as-issued data.

The provider's AssetEODCompletionTime denotes the last completion of all EOD asset metrics.
It does not attest the first release time or exact historical vintage of PriceUSD/spot volume.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.data.coinmetrics import PRICE_COL, VOLUME_COL
from quantai.data.manifest import sha256_file

EOD = "AssetEODCompletionTime"
ALTERNATE = "AssetCompletionTime"
PROVIDER_DEFINITION = "https://coverage.coinmetrics.io/asset-metrics/AssetEODCompletionTime"
POLICIES = {"date_only_baseline": (False, 0), "completion_gate_same_window": (True, 0),
            "completion_gate_lag_1d": (True, 1), "completion_gate_lag_2d": (True, 2)}


def _dates(value) -> pd.Timestamp:
    ts = pd.Timestamp(value)
    if pd.isna(ts) or ts.tz is not None or ts != ts.normalize():
        raise ValueError("expected UTC-labelled timezone-naive calendar date")
    return ts


def _completion(raw: pd.Series, labels: pd.Series) -> tuple[pd.Series, pd.Series]:
    numeric = pd.to_numeric(raw, errors="coerce")
    arr = numeric.to_numpy(dtype=float, na_value=np.nan)
    present = raw.notna().to_numpy()
    integral = np.isfinite(arr) & (arr == np.floor(arr)) & (arr >= 0)
    stamp = pd.to_datetime(numeric.where(integral), unit="s", utc=True, errors="coerce")
    state = pd.Series("missing_completion", index=raw.index, dtype=object)
    state.loc[present & (~integral | stamp.isna().to_numpy())] = "invalid_completion"
    valid = integral & stamp.notna().to_numpy()
    before = valid & (stamp < labels.dt.tz_localize("UTC") + pd.Timedelta(days=1)).to_numpy()
    state.loc[valid] = "valid_completion"
    state.loc[before] = "before_assumed_day_end"
    return stamp.where(state.eq("valid_completion")), state


def read_completion_asset(path: Path) -> pd.DataFrame | None:
    """Parse reported price/volume and optional completion clocks without fabricating availability."""
    header = pd.read_csv(path, nrows=0).columns
    if not {"time", PRICE_COL, VOLUME_COL}.issubset(header):
        return None
    cols = ["time", PRICE_COL, VOLUME_COL] + [c for c in (EOD, ALTERNATE) if c in header]
    f = pd.read_csv(path, usecols=cols)
    f = f.rename(columns={"time": "date", PRICE_COL: "price", VOLUME_COL: "volume_usd"})
    f["date"] = pd.to_datetime(f["date"], errors="coerce")
    if f["date"].isna().any() or f["date"].dt.tz is not None or not f["date"].eq(f["date"].dt.normalize()).all() or f["date"].duplicated().any():
        raise ValueError(f"{path.stem}: invalid or duplicate daily labels")
    for col in ("price", "volume_usd"):
        number = pd.to_numeric(f[col], errors="coerce")
        if (f[col].notna() & ~np.isfinite(number)).any():
            raise ValueError(f"{path.stem}: malformed {col}")
        f[col] = number
    if (f["price"] <= 0).any() or (f["volume_usd"] < 0).any():
        raise ValueError(f"{path.stem}: invalid price or reported volume")
    f = f.dropna(subset=["price", "volume_usd"]).sort_values("date").reset_index(drop=True)
    if f.empty:
        return None
    for field, key in ((EOD, "eod"), (ALTERNATE, "alternate")):
        if field not in f:
            f[field] = np.nan
        f[key + "_completion"], f[key + "_state"] = _completion(f[field], f["date"])
    return f[["date", "price", "volume_usd", "eod_completion", "eod_state", "alternate_completion", "alternate_state"]]


def load_local_completion_archive(csv_dir: Path, *, assets: set[str] | None = None) -> tuple[dict, dict]:
    """Fixed base filename identity and content fingerprint inventory; no network or raw output."""
    folder = Path(csv_dir)
    raw, inventory = {}, {}
    for path in sorted(folder.glob("*.csv")):
        if assets is not None and path.stem not in assets:
            continue
        key = path.stem.lower()
        if key in inventory:
            raise ValueError("ambiguous case-insensitive asset identity")
        before = sha256_file(path)
        f = read_completion_asset(path)
        if sha256_file(path) != before:
            raise ValueError("archive file changed during read")
        inventory[key] = {"file": path.name, "sha256": before, "bytes": path.stat().st_size,
                          "complete_bars": 0 if f is None else len(f)}
        if f is not None:
            raw[path.stem] = f
    canonical = {}
    for s in sorted(raw):
        b = s.split("_", 1)[0]
        if b not in canonical or s == b:
            canonical[b] = s
    if not canonical or len({b.upper() for b in canonical}) != len(canonical):
        raise ValueError("empty or colliding canonical asset set")
    data = {b.upper(): raw[s] for b, s in canonical.items()}
    source = {"files_examined": len(inventory), "complete_source_files": len(raw), "canonical_candidates": len(data),
              "scope": "caller-specified subset" if assets is not None else "all local CSV files",
              "inventory_sha256": hashlib.sha256(json.dumps(inventory, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
              "identity_rule": "canonical base filename then lexical chain fallback; archive inventory is retrospective",
              "licence_note": "Coin Metrics community archive CC BY-NC 4.0; local non-commercial analysis only; do not republish raw rows"}
    return data, source


def completion_clock_audit(data: dict) -> dict:
    counts, alt_counts = {}, {}
    delays, alt_deltas = [], []
    both = disagreement = 0
    for f in data.values():
        for label, n in f["eod_state"].value_counts().items():
            counts[label] = counts.get(label, 0) + int(n)
        for label, n in f["alternate_state"].value_counts().items():
            alt_counts[label] = alt_counts.get(label, 0) + int(n)
        end = f["date"].dt.tz_localize("UTC") + pd.Timedelta(days=1)
        lag = (f["eod_completion"] - end).dt.total_seconds().dropna() / 3600
        delays.extend(lag.tolist())
        together = f["eod_completion"].notna() & f["alternate_completion"].notna()
        both += int(together.sum())
        delta = (f.loc[together, "alternate_completion"] - f.loc[together, "eod_completion"]).dt.total_seconds().abs()
        disagreement += int(delta.gt(0).sum())
        alt_deltas.extend(delta.tolist())
    return {"eod_states": dict(sorted(counts.items())), "alternate_states": dict(sorted(alt_counts.items())),
            "valid_eod_delay_hours_quantiles": {str(q): float(np.quantile(delays, q)) if delays else None for q in (0., .5, .9, .99, 1.)},
            "both_completion_fields_valid": both, "completion_field_disagreements": disagreement,
            "absolute_completion_field_difference_seconds_max": max(alt_deltas) if alt_deltas else None,
            "provider_definition": PROVIDER_DEFINITION,
            "historical_price_or_volume_first_publication_verified": False,
            "interpretation": "EOD field is last full asset EOD calculation; alternate is diagnostic only. Event label assumed UTC day start and completion after next UTC midnight; neither demonstrates exact historical metric vintage."}


def _candidate_table(volume: pd.DataFrame, completion: pd.DataFrame, state: pd.DataFrame,
                     cutoff: pd.Timestamp, rank_end: pd.Timestamp, gated: bool,
                     lookback: int, min_history: int) -> pd.DataFrame:
    """Vectorized candidate support computation, identical fixed-date denominators."""
    dates = pd.date_range(rank_end - pd.Timedelta(days=lookback - 1), rank_end)
    historical = volume.loc[:rank_end]
    window = historical.reindex(dates)
    complete = window.notna()
    raw_count = historical.notna().sum()
    raw_window = complete.sum()
    zeros = pd.Series(0, index=volume.columns)
    if gated:
        deadline = cutoff.tz_localize("UTC")
        usable = completion.loc[:rank_end].notna() & completion.loc[:rank_end].le(deadline)
        cutoff_count = (usable & historical.notna()).sum()
        window_state = state.reindex(dates)
        unknown = (complete & window_state.ne("valid_completion")).sum()
        late = (complete & window_state.eq("valid_completion") & completion.reindex(dates).gt(deadline)).sum()
    else:
        cutoff_count, unknown, late = raw_count, zeros, zeros
    scores = window.mean()
    reasons = pd.Series("eligible", index=volume.columns, dtype=object)
    # Assign in reverse precedence so each candidate gets the first applicable blocking reason.
    reasons.loc[scores.fillna(0).le(0)] = "nonpositive_rank_score"
    reasons.loc[cutoff_count.lt(min_history)] = "insufficient_cutoff_supported_history"
    reasons.loc[late.gt(0)] = "late_completion_in_rank_window"
    reasons.loc[unknown.gt(0)] = "unsupported_completion_in_rank_window"
    reasons.loc[raw_window.lt(lookback)] = "incomplete_reported_rank_window"
    reasons.loc[raw_count.lt(min_history)] = "insufficient_reported_history"
    return pd.DataFrame({"raw_history_observations": raw_count, "cutoff_history_observations": cutoff_count,
                         "raw_window_observations": raw_window, "completion_unsupported_window_days": unknown,
                         "completion_late_window_days": late, "score_usd": scores.where(reasons.eq("eligible")),
                         "eligibility_status": reasons})


def monthly_completion_sensitivity(data: dict, *, start, end, top_n: int = 40,
                                   lookback: int = 30, min_history: int = 60) -> dict:
    """Fixed month-start UTC decision; lag the rank window, not the membership beginning."""
    start, end = _dates(start), _dates(end)
    if start > end or any(type(x) is not int or x < 1 for x in (top_n, lookback, min_history)) or not data:
        raise ValueError("invalid completion sensitivity settings")
    months = pd.date_range(start.to_period("M").to_timestamp(), end, freq="MS")
    sources = {ticker: f.set_index("date").sort_index() for ticker, f in sorted(data.items())}
    volume = pd.DataFrame({t: f["volume_usd"] for t, f in sources.items()}).sort_index()
    completion = pd.DataFrame({t: f["eod_completion"] for t, f in sources.items()}).reindex(volume.index)
    state = pd.DataFrame({t: f["eod_state"] for t, f in sources.items()}).reindex(volume.index)
    rows, selected = [], []
    for month in months:
        decision = month
        for policy, (gated, lag) in POLICIES.items():
            rank_end = month - pd.Timedelta(days=1 + lag)
            candidates = []
            table = _candidate_table(volume, completion, state, decision, rank_end, gated, lookback, min_history)
            for ticker, r in table.iterrows():
                facts = r.to_dict()
                row = {"month": month, "decision_at_utc": decision.tz_localize("UTC").isoformat(),
                       "policy": policy, "ticker": ticker, "rank_end": rank_end, **facts}
                rows.append(row)
                if facts["eligibility_status"] == "eligible":
                    candidates.append((ticker, facts["score_usd"]))
            for rank, (ticker, score) in enumerate(sorted(candidates, key=lambda x: (-x[1], x[0]))[:top_n], 1):
                selected.append({"month": month, "policy": policy, "ticker": ticker, "rank": rank, "score_usd": score,
                                 "start": max(month, start), "end": min(month + pd.offsets.MonthEnd(0), end)})
    return {"ledger": pd.DataFrame(rows), "selection": pd.DataFrame(selected, columns=["month", "policy", "ticker", "rank",
                                                                                       "score_usd", "start", "end"]),
            "months": months, "start": start, "end": end, "top_n": top_n, "lookback": lookback, "min_history": min_history}


def aggregate_completion_sensitivity(study: dict, data: dict) -> dict:
    days = pd.date_range(study["start"], study["end"])
    cols = sorted(data)
    prices = pd.DataFrame({t: f.set_index("date")["price"] for t, f in data.items()}).reindex(index=days, columns=cols)
    volumes = pd.DataFrame({t: f.set_index("date")["volume_usd"] for t, f in data.items()}).reindex(index=days, columns=cols)
    observed = prices.notna() & volumes.notna()
    positive = observed & volumes.gt(0)
    rows = study["selection"]
    base = rows[rows["policy"] == "date_only_baseline"]
    month_sets = {m: set(base.loc[base["month"] == m, "ticker"]) for m in study["months"]}
    report, masks = {}, {}
    for policy in POLICIES:
        picks = rows[rows["policy"] == policy]
        planned = pd.DataFrame(False, index=days, columns=cols)
        for r in picks.itertuples(index=False):
            planned.loc[r.start:r.end, r.ticker] = True
        masks[policy] = planned
        sets = [set(picks.loc[picks["month"] == m, "ticker"]) for m in study["months"]]
        unions = [len(s | month_sets[m]) for s, m in zip(sets, study["months"], strict=True)]
        overlaps = [len(s & month_sets[m]) / n for s, m, n in zip(sets, study["months"], unions, strict=True) if n]
        total = int(planned.to_numpy().sum())
        have = int((planned & observed).to_numpy().sum())
        liquid = int((planned & positive).to_numpy().sum())
        ledger = study["ledger"][study["ledger"]["policy"] == policy]
        report[policy] = {"candidate_months": len(ledger), "eligibility_status_counts": {str(k): int(v) for k, v in ledger["eligibility_status"].value_counts().sort_index().items()},
                          "selected_asset_months": len(picks), "ever_selected": int(picks["ticker"].nunique()),
                          "empty_months": sum(not s for s in sets), "months_below_top_n": sum(len(s) < study["top_n"] for s in sets),
                          "mean_monthly_jaccard_vs_baseline": float(np.mean(overlaps)) if overlaps else None,
                          "additions_after_first_month": sum(len(b - a) for a, b in zip(sets[:-1], sets[1:], strict=True)),
                          "removals_after_first_month": sum(len(a - b) for a, b in zip(sets[:-1], sets[1:], strict=True)),
                          "planned_member_days": total, "observed_member_days": have, "positive_volume_member_days": liquid,
                          "missing_member_days": total - have, "zero_volume_member_days": have - liquid,
                          "observed_coverage": have / total if total else None}
    for policy, mask in masks.items():
        baseline = masks["date_only_baseline"]
        union = int((baseline | mask).to_numpy().sum())
        report[policy]["member_day_jaccard_vs_baseline"] = int((baseline & mask).to_numpy().sum()) / union if union else None
    return {"settings": {"start": study["start"].date().isoformat(), "end": study["end"].date().isoformat(),
                         "top_n": study["top_n"], "lookback_days": study["lookback"], "minimum_history_observations": study["min_history"],
                         "decision_clock": "month start 00:00 UTC", "decision_months": len(study["months"]),
                         "policies": {p: {"completion_gate": g, "rank_window_lag_days": lag} for p, (g, lag) in POLICIES.items()}},
            "completion_clocks": completion_clock_audit(data), "policies": report,
            "historical_publication_vintage_verified": False,
            "interpretation": "Completion-gated membership sensitivity only. Local archive is retrospective; completion times are not metric-specific first publication and values may have been revised. Observed-day coverage is retrospective, not execution."}
