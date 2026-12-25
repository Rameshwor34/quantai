"""Admission and coverage for crypto decisions: eligibility is not observed execution."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.data.audit import membership_check, schema_check
from quantai.data.coinmetrics import monthly_selection
from quantai.data.loaders import read_table
from quantai.data.manifest import load_manifest, sha256_file, verify_manifest
from quantai.data.pit import PointInTimeUniverse

SELECTION_COLUMNS = ("ticker", "start", "end", "decision_date", "score_usd", "rank",
                     "history_observations", "lookback_observations")
MANIFEST_NAMES = ("real_cm_crypto_panel", "real_cm_crypto_membership", "real_cm_crypto_selection",
                  "real_cm_crypto_provenance", "real_cm_crypto_provenance_metadata")
REQUIRED_OUTPUTS = ("crypto_panel.parquet", "crypto_membership.parquet", "crypto_selection.parquet", "crypto_provenance.parquet")


def _dt(value):
    result = pd.Timestamp(value)
    if pd.isna(result) or result.tz is not None or result != result.normalize():
        raise ValueError("expected timezone-naive calendar date")
    return result


def validate_selection(selection: pd.DataFrame, *, top_n: int, start, end) -> pd.DataFrame:
    """Check the fixed decision schedule structurally, without fabricating missing selections."""
    start, end = _dt(start), _dt(end)
    if start > end or type(top_n) is not int or top_n < 1:
        raise ValueError("invalid selection settings")
    if not set(SELECTION_COLUMNS).issubset(selection.columns):
        raise ValueError("missing selection fields")
    frame = selection.loc[:, list(SELECTION_COLUMNS)].copy()
    for col in ("start", "end", "decision_date"):
        frame[col] = [_dt(v) for v in frame[col]]
    if not frame["ticker"].map(lambda v: isinstance(v, str) and bool(v) and v.strip() == v).all():
        raise ValueError("invalid selection ticker")
    if frame.duplicated(["ticker", "decision_date"]).any():
        raise ValueError("duplicate ticker selection in month")
    for col in ("rank", "history_observations", "lookback_observations"):
        v = pd.to_numeric(frame[col], errors="coerce")
        if not np.isfinite(v).all() or not (v == v.round()).all() or (v < 1).any():
            raise ValueError(f"invalid {col}")
        frame[col] = v.astype(int)
    score = pd.to_numeric(frame["score_usd"], errors="coerce")
    if not np.isfinite(score).all() or (score <= 0).any():
        raise ValueError("selection scores must be finite and positive")
    frame["score_usd"] = score
    if (frame["history_observations"] < frame["lookback_observations"]).any():
        raise ValueError("selection history count is below lookback count")
    for decision, group in frame.groupby("decision_date"):
        month_start = decision + pd.Timedelta(days=1)
        if month_start.day != 1 or not (group["start"] == max(month_start, start)).all():
            raise ValueError("decision date is not prior calendar month-end")
        if month_start > end or decision >= end or not (group["end"] == min(month_start + pd.offsets.MonthEnd(0), end)).all():
            raise ValueError("selection interval outside declared study window")
        if (group["start"] > group["end"]).any() or len(group) > top_n:
            raise ValueError("invalid selection interval or top-N cardinality")
        ranking = group.sort_values(["score_usd", "ticker"], ascending=[False, True])
        if ranking["rank"].tolist() != list(range(1, len(ranking) + 1)):
            raise ValueError("selection ranks violate deterministic score/ticker ordering")
    return frame.sort_values(["decision_date", "rank"]).reset_index(drop=True)


def admitted_matrices(panel: pd.DataFrame, selection: pd.DataFrame, *, top_n: int, start, end) -> dict:
    """Full-calendar separate planned eligibility, observed prices and positive liquidity.

    The intersection describes close/volume observability, not fillability at that close.
    No future observation alters the eligibility mask, even for an absent ticker.
    """
    quality = schema_check(panel)
    if not quality["passed"]:
        raise ValueError(f"invalid panel: {quality['issues']}")
    selection = validate_selection(selection, top_n=top_n, start=start, end=end)
    if selection.empty:
        raise ValueError("no planned selection rows to admit")
    p = panel.copy()
    p["date"] = [_dt(d) for d in p["date"]]
    dates = pd.date_range(_dt(start), _dt(end), freq="D", name="date")
    tickers = sorted(set(selection["ticker"]) | set(p["ticker"]))
    close = p.pivot(index="date", columns="ticker", values="close").reindex(index=dates, columns=tickers).astype(float)
    volume = p.pivot(index="date", columns="ticker", values="volume").reindex(index=dates, columns=tickers).astype(float)
    planned = pd.DataFrame(False, index=dates, columns=tickers)
    for r in selection.itertuples(index=False):
        planned.loc[r.start:r.end, r.ticker] = True
    observed = close.notna() & volume.notna()
    positive_liquidity = observed & volume.gt(0)
    return {"close": close, "volume": volume, "planned": planned, "observed": observed,
            "positive_liquidity": positive_liquidity, "eligible_observed": planned & observed,
            "eligible_positive_liquidity": planned & positive_liquidity, "selection": selection}


def missing_intervals(matrices: dict) -> pd.DataFrame:
    rows = []
    for status, mask in (
        ("no_complete_bar", matrices["planned"] & ~matrices["observed"]),
        ("zero_reported_volume", matrices["eligible_observed"] & ~matrices["positive_liquidity"]),
    ):
        for ticker in mask:
            dates = mask.index[mask[ticker]]
            segments = dates.to_series().diff().ne(pd.Timedelta(days=1)).cumsum()
            for _, segment in dates.to_series().groupby(segments.to_numpy()):
                rows.append({"ticker": ticker, "start": segment.iloc[0].date().isoformat(),
                             "end": segment.iloc[-1].date().isoformat(), "days": len(segment), "status": status})
    return pd.DataFrame(rows, columns=["ticker", "start", "end", "days", "status"])


def compare_observed_membership(matrices: dict, observed_intervals: pd.DataFrame) -> dict:
    """Validate legacy retrospective interval mask against planned and direct observations."""
    check = membership_check(observed_intervals)
    if not check["passed"]:
        raise ValueError(f"invalid observed membership: {check['issues']}")
    planned = matrices["planned"]
    actual = matrices["eligible_observed"]
    if set(observed_intervals["ticker"]) - set(planned.columns):
        raise ValueError("observed intervals reference unknown ticker")
    universe = PointInTimeUniverse.from_intervals(observed_intervals)
    ones = pd.DataFrame(1., index=planned.index, columns=planned.columns)
    recorded = universe.mask_frame(ones).notna()
    mismatch = int((recorded != actual).to_numpy().sum())
    return {"planned_member_days": int(planned.to_numpy().sum()), "observed_member_days": int(actual.to_numpy().sum()),
            "positive_liquidity_member_days": int(matrices["eligible_positive_liquidity"].to_numpy().sum()),
            "missing_bar_member_days": int((planned & ~matrices["observed"]).to_numpy().sum()),
            "zero_volume_member_days": int((actual & ~matrices["positive_liquidity"]).to_numpy().sum()),
            "recorded_observed_mask_mismatches": mismatch, "observed_mask_matches": mismatch == 0,
            "coverage_calendar_days": len(planned)}


def audit_selection_against_source(selection: pd.DataFrame, source_volume: pd.DataFrame, *,
                                   top_n: int, start, end, lookback_days: int = 30, min_history_days: int = 60) -> dict:
    """Recompute only from prior-date source observations; callers must supply the full candidate set."""
    provided = validate_selection(selection, top_n=top_n, start=start, end=end)
    expected = monthly_selection(source_volume, top_n=top_n, start=_dt(start), end=_dt(end),
                                 lookback_days=lookback_days, min_history_days=min_history_days)
    expected = validate_selection(expected, top_n=top_n, start=start, end=end)
    keys = ["ticker", "start", "end", "decision_date", "rank", "history_observations", "lookback_observations"]
    equal = provided[keys].equals(expected[keys]) and np.allclose(provided["score_usd"], expected["score_usd"], rtol=1e-12, atol=0)
    return {"provided_rows": len(provided), "recomputed_rows": len(expected), "matches": bool(equal),
            "publication_latency_verified": False, "basis": "caller-supplied candidate source observations"}


def load_crypto_admission(data_dir: Path) -> dict:
    """Read and authenticate new decision/lineage bundle; refuse legacy-only observational inputs."""
    data_dir = Path(data_dir)
    root = data_dir / "raw" / "real_cm"
    manifest = load_manifest(data_dir / "manifest.yaml")
    checks = verify_manifest(manifest, data_dir, names=MANIFEST_NAMES)
    if checks:
        raise ValueError("crypto planned membership admission failed: " + "; ".join(checks))
    expected_paths = dict(zip(MANIFEST_NAMES, (
        "crypto_panel.parquet", "crypto_membership.parquet", "crypto_selection.parquet",
        "crypto_provenance.parquet", "crypto_provenance.json"
    ), strict=True))
    for name, filename in expected_paths.items():
        registered = Path(manifest["datasets"][name]["path"])
        if not registered.is_absolute():
            registered = data_dir / registered
        if registered.resolve() != (root / filename).resolve():
            raise ValueError(f"noncanonical manifest path for {name}")
    metadata = json.loads((root / "crypto_provenance.json").read_text(encoding="utf-8"))
    recorded_digest = metadata.pop("metadata_sha256", None)
    digest = hashlib.sha256(json.dumps(metadata, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
    if digest != recorded_digest:
        raise ValueError("crypto provenance metadata digest mismatch")
    hashes = metadata["output_sha256"]
    for name in REQUIRED_OUTPUTS:
        if hashes.get(name) != sha256_file(root / name):
            raise ValueError(f"crypto output provenance mismatch: {name}")
    panel, observed, selection, lineage = [read_table(root / name) for name in REQUIRED_OUTPUTS]
    if not panel.equals(lineage[panel.columns]):
        raise ValueError("crypto provenance rows do not match panel")
    inputs = metadata["input_fingerprints"]
    expected = lineage["source_asset"].str.lower().map(lambda key: inputs.get(key, {}).get("sha256"))
    if expected.isna().any() or not expected.eq(lineage["source_sha256"]).all():
        raise ValueError("crypto row source hashes are not in input inventory")
    if not np.allclose(lineage["volume_usd"], lineage["close"] * lineage["volume"], rtol=1e-12, atol=1e-12):
        raise ValueError("crypto USD/unit volume lineage mismatch")
    settings = metadata["settings"]
    end = settings["end"] or metadata.get("resolved_end")
    if end is None:
        raise ValueError("crypto decision metadata lacks resolved requested end")
    matrices = admitted_matrices(panel, selection, top_n=settings["top_n"], start=settings["start"], end=end)
    coverage = compare_observed_membership(matrices, observed)
    if not coverage["observed_mask_matches"]:
        raise ValueError("retrospective observed membership differs from direct bar intersection")
    return {"matrices": matrices, "coverage": coverage, "gaps": missing_intervals(matrices),
            "metadata_sha256": recorded_digest, "selection_source_replayed": False,
            "publication_latency_verified": False}
