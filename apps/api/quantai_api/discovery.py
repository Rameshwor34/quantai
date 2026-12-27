"""Read-only discovery and descriptive comparison of committed public evidence."""

from __future__ import annotations

import math
from datetime import date

from pydantic import ValidationError

from quantai_api.schemas import RunRequest
from quantai_api.store import CONFIG_FIELDS, DATE_RE, PERIODS_PER_YEAR, RUN_METRICS, StoreDataError, WebStore

METRICS = RUN_METRICS
MAX_PAGE_SIZE = 100


class IncomparableRuns(ValueError):
    """The requested historical snapshots do not share a comparison basis."""


def config_for(row: dict) -> dict:
    cfg = row.get("config", row)
    try:
        return RunRequest.model_validate({k: cfg[k] for k in CONFIG_FIELDS}).model_dump()
    except (KeyError, TypeError, ValidationError) as exc:
        raise StoreDataError("missing comparison or catalogue configuration") from exc


def catalogue(store: WebStore, filters: dict, offset: int, limit: int) -> dict:
    rows = []
    for row in store.runs_index():
        cfg = config_for(row)
        if any(value is not None and cfg[key] != value for key, value in filters.items()):
            continue
        rows.append({
            "run_id": row["run_id"],
            "config": cfg,
            "summary": {k: row[k] for k in (*METRICS, "dsr", "dsr_pass") if k in row},
        })
    rows.sort(key=lambda row: row["run_id"])
    return {
        "items": rows[offset:offset + limit], "total": len(rows),
        "offset": offset, "limit": limit,
        "next_offset": offset + limit if offset + limit < len(rows) else None,
        "sort": "run_id ascending",
        "scope": "precomputed public demo grid; no model training",
    }


def _numeric(value: object) -> bool:
    if type(value) not in (float, int):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _days(run: dict) -> tuple[dict, list[str]]:
    meta = run.get("meta")
    equity = run.get("equity")
    if not isinstance(meta, dict) or not isinstance(equity, dict):
        raise StoreDataError("comparison metadata unavailable")
    dates = equity.get("dates")
    if not isinstance(dates, list) or len(dates) < 2:
        raise StoreDataError("comparison dates unavailable")
    try:
        if not all(isinstance(d, str) and DATE_RE.fullmatch(d) for d in dates):
            raise ValueError
        parsed = [date.fromisoformat(d) for d in dates]
        if any(left >= right for left, right in zip(parsed, parsed[1:])):
            raise ValueError
    except ValueError as exc:
        raise StoreDataError("invalid comparison dates") from exc
    if meta.get("eval_start") != dates[0] or meta.get("eval_end") != dates[-1]:
        raise StoreDataError("comparison date bounds mismatch")
    if type(meta.get("n_days")) is not int or meta["n_days"] < len(dates):
        raise StoreDataError("comparison observation count unavailable")
    if not _numeric(meta.get("periods_per_year")) or meta["periods_per_year"] <= 0:
        raise StoreDataError("comparison annualisation unavailable")
    if not isinstance(meta.get("data"), str) or not meta["data"]:
        raise StoreDataError("comparison evidence family unavailable")
    if not isinstance(meta.get("git_commit"), str) or not meta["git_commit"]:
        raise StoreDataError("comparison vintage unavailable")
    return meta, dates


def compare(left: dict, right: dict) -> dict:
    a_meta, a_dates = _days(left)
    b_meta, b_dates = _days(right)
    a_cfg, b_cfg = config_for(left), config_for(right)
    matching = ("data", "eval_start", "eval_end", "n_days", "periods_per_year", "git_commit")
    if (a_cfg["universe"] != b_cfg["universe"] or a_dates != b_dates
            or any(a_meta.get(k) != b_meta.get(k) for k in matching)):
        raise IncomparableRuns("runs must match universe, evidence family, vintage and published evaluation dates")
    if ("chart_path" in left) != ("chart_path" in right):
        raise IncomparableRuns("legacy and validated chart paths have different evidence scope")
    # Do not compare legacy missing-value-dependent quantities across paths
    # with an explicitly incomplete chart. Incomplete path evidence is still
    # viewable on the run itself.
    for run in (left, right):
        contract = run.get("chart_path")
        if contract is not None and any(
                any(state != "validated" for state in states) for states in contract["status"].values()):
            raise IncomparableRuns("incomplete chart path; comparison metrics withheld")
    metrics = {}
    for name in METRICS:
        a, b = left["metrics"].get(name), right["metrics"].get(name)
        if (a is not None and not _numeric(a)) or (b is not None and not _numeric(b)):
            raise StoreDataError("invalid comparison metric")
        delta = float(b) - float(a) if a is not None and b is not None else None
        if delta is not None and not math.isfinite(delta):
            raise StoreDataError("comparison delta is not finite")
        metrics[name] = {"left": a, "right": b, "right_minus_left": delta}
    return {
        "left": {"run_id": left["run_id"], "config": a_cfg},
        "right": {"run_id": right["run_id"], "config": b_cfg},
        "basis": {k: a_meta.get(k) for k in matching} | {
            "universe": a_cfg["universe"], "published_dates": a_dates,
            "published_date_count": len(a_dates),
            "date_scope": "stored, potentially downsampled display dates; not verified raw return alignment",
        },
        "metrics": metrics,
        "configuration_differences": [k for k in CONFIG_FIELDS if a_cfg[k] != b_cfg[k]],
        "interpretation": (
            "Descriptive snapshot differences only; not paired inference, causal effects, "
            "a model ranking, new backtest, or investment recommendation."
        ),
    }


def returns_catalogue(store: WebStore) -> dict:
    with store.coherent_read():
        rows = []
        for name in store.returns_sets():
            frame = store.returns_set(name)
            if frame is None:
                raise StoreDataError("listed returns set is missing")
            rows.append({
                "id": name, "assets": list(frame.columns), "n_assets": len(frame.columns),
                "n_obs": len(frame), "start": frame.index[0].date().isoformat(),
                "end": frame.index[-1].date().isoformat(),
                "periods_per_year": PERIODS_PER_YEAR[name],
                "note": "Committed public demo panel; no live market feed.",
            })
        return {"items": rows, "total": len(rows)}

def provenance(store: WebStore) -> dict:
    with store.coherent_read():
        idx = store.index()
        manifest = store.manifest_summary()
        # Preserve the published evidence notes; never infer source validation from a digest.
        if manifest is not None and not isinstance(manifest.get("datasets"), list):
            raise StoreDataError("invalid dataset manifest")
        datasets = [] if manifest is None else manifest["datasets"]
        if not all(isinstance(row, dict) for row in datasets):
            raise StoreDataError("invalid dataset manifest entry")
        real = idx.get("real_data", {})
        if not isinstance(real, dict):
            raise StoreDataError("invalid real-data evidence metadata")
        return {
            "catalogue_generated_at": idx.get("generated_at"),
            "catalogue_git_commit": idx.get("git_commit"),
            "data_note": idx.get("data_note"),
            "evidence_status": idx.get("evidence_status"),
            "manifest_generated_at": manifest.get("generated_at") if manifest else None,
            "manifest_available": manifest is not None,
            "manifest_note": manifest.get("notes") if manifest else None,
            "datasets": [{k: row[k] for k in (
                "name", "source", "licence", "synthetic", "sha256_full", "coverage", "admission", "notes"
            ) if k in row} for row in datasets],
            "real_data_attribution": real.get("attribution"),
            "assurance": "Published metadata, not a new validation of raw data, licences, or currency.",
        }
