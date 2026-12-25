"""Synthetic-only fold admission for independently separated attested equity fixtures.

No training or market-performance claims. Fold labels are rebuilt at each fit/evaluation cutoff,
rather than using the globally evaluated target table as training truth.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.data.attested_equity_panel import _date, _time
from quantai.data.equity_causal_dataset import audit_separated, build_targets
from quantai.data.equity_provenance import lineage_digest
from quantai.data.manifest import load_manifest, register_dataset, save_manifest, sha256_file, verify_manifest

FEATURES = ("rolling_mean_return", "rolling_std_return", "rolling_cumulative_return")
FILES = {"supervised_admission_ledger": "ledger.parquet", "supervised_admission_features": "features.parquet",
         "supervised_admission_labels": "labels.parquet", "supervised_admission_metadata": "metadata.json"}


def _folds(path: Path, calendar: pd.DatetimeIndex) -> pd.DataFrame:
    cols = ["fold_id", "train_start", "train_end", "test_start", "test_end",
            "fit_at", "test_evaluation_cutoff", "embargo_sessions"]
    raw = pd.read_csv(path, dtype=str)
    if not set(cols).issubset(raw.columns) or raw.empty:
        raise ValueError("explicit nonempty fold plan required")
    f = raw[cols].copy()
    if f.isna().any().any() or f["fold_id"].duplicated().any():
        raise ValueError("missing or duplicate fold identity")
    for col in ("train_start", "train_end", "test_start", "test_end"):
        f[col] = f[col].map(_date)
        if not f[col].isin(calendar).all():
            raise ValueError("fold boundaries must be explicit expected calendar sessions")
    for col in ("fit_at", "test_evaluation_cutoff"):
        f[col] = f[col].map(_time)
    embargo = pd.to_numeric(f["embargo_sessions"], errors="coerce")
    if not np.isfinite(embargo).all() or (embargo < 0).any() or (embargo != embargo.round()).any():
        raise ValueError("embargo must be a nonnegative integer calendar-session count")
    f["embargo_sessions"] = embargo.astype(int)
    if not ((f["train_start"] <= f["train_end"]) & (f["train_end"] < f["test_start"])
            & (f["test_start"] <= f["test_end"]) & (f["fit_at"] < f["test_evaluation_cutoff"])).all():
        raise ValueError("invalid fold chronology or overlapping train/test sessions")
    f = f.sort_values(["test_start", "fold_id"]).reset_index(drop=True)
    if len(f) > 1 and (f["test_start"].iloc[1:].to_numpy() <= f["test_end"].iloc[:-1].to_numpy()).any():
        raise ValueError("test folds must not overlap")
    return f


def _joined_features(causal_root: Path, calendar: pd.DatetimeIndex) -> pd.DataFrame:
    features = pd.read_parquet(causal_root / "features.parquet")
    targets = pd.read_parquet(causal_root / "targets.parquet")
    if features["decision_id"].duplicated().any() or targets["decision_id"].duplicated().any():
        raise ValueError("duplicate feature or evaluation decision identifier")
    if set(features["decision_id"]) != set(targets["decision_id"]):
        raise ValueError("feature/evaluation decision ID mismatch")
    # Only identity and global-vintage diagnostics are joined, never global labels into numeric X.
    t = targets[["decision_id", "ticker", "target_anchor_session", "target_end_session", "target_status",
                 "target_provider_claim_return", "target_capture_at_utc"]].rename(columns={
                     "ticker": "target_ticker", "target_status": "global_target_status",
                     "target_provider_claim_return": "global_target_return", "target_capture_at_utc": "global_target_capture_at"})
    joined = features.merge(t, on="decision_id", validate="one_to_one")
    if not joined["ticker"].eq(joined["target_ticker"]).all() or not joined["anchor_session"].eq(joined["target_anchor_session"]).all():
        raise ValueError("feature/evaluation ticker or anchor mismatch")
    joined["anchor_date"] = joined["anchor_session"].map(_date)
    if not joined["anchor_date"].isin(calendar).all():
        raise ValueError("off-calendar feature anchor")
    joined["decision_clock"] = joined["decision_at_utc"].map(_time)
    if not set(FEATURES).issubset(joined.columns):
        raise ValueError("missing declared numeric features")
    # Predeclare earliest decision in each ticker/session cohort regardless of outcomes.
    joined = joined.sort_values(["decision_clock", "decision_id"]).reset_index(drop=True)
    joined["duplicate_cohort"] = joined.duplicated(["ticker", "anchor_session"], keep="first")
    return joined


def _label_gate(root: Path, scope: str, horizon: int, ids: set[str], cutoff) -> dict:
    if not ids:
        return {}
    frame, _ = build_targets(root, scope=scope, horizon=horizon, evaluation_cutoff=cutoff.isoformat(), decision_ids=ids)
    return {r.decision_id: r for r in frame.itertuples(index=False)}


def build_admission(input_root: Path, causal_root: Path, fold_path: Path) -> dict:
    root, causal, fold_path = Path(input_root).resolve(), Path(causal_root).resolve(), Path(fold_path).resolve()
    causal_audit = audit_separated(root, causal)
    if causal_audit["source_scope"] != "synthetic_fixture" or causal_audit["real_market_evidence_admitted"]:
        raise ValueError("supervised admission is synthetic fixture only")
    fold_sha = sha256_file(fold_path)
    calendar = pd.DatetimeIndex(pd.read_csv(root / "calendar.csv")["date"].map(_date))
    if calendar.empty or not calendar.is_unique or not calendar.is_monotonic_increasing:
        raise ValueError("invalid explicit expected-session calendar")
    folds = _folds(fold_path, calendar)
    joined = _joined_features(causal, calendar)
    horizon = int(causal_audit["targets"]["horizon_sessions"])
    positions = {d: i for i, d in enumerate(calendar)}
    ledger, xrows, yrows, summaries = [], [], [], {}
    previous_embargo = set()
    for fold in folds.itertuples(index=False):
        train = joined[joined["anchor_date"].between(fold.train_start, fold.train_end)]
        test = joined[joined["anchor_date"].between(fold.test_start, fold.test_end)]
        if len(train) and (train["decision_clock"] >= fold.fit_at).any():
            raise ValueError("training decision clock reaches or follows fold fit cutoff")
        if len(test) and ((test["decision_clock"] <= fold.fit_at).any() or (test["decision_clock"] >= fold.test_evaluation_cutoff).any()):
            raise ValueError("fold fit/evaluation clocks do not bracket test decisions")
        selected = []
        for role, frame in (("train", train), ("test", test)):
            for r in frame.itertuples(index=False):
                anchor_pos = positions[r.anchor_date]
                target_end = calendar[anchor_pos + horizon] if anchor_pos + horizon < len(calendar) else None
                if target_end is not None and r.target_end_session != target_end.date().isoformat():
                    raise ValueError("evaluated target end differs from exact calendar horizon")
                row = {"fold_id": fold.fold_id, "role": role, "decision_id": r.decision_id, "ticker": r.ticker,
                       "anchor_session": r.anchor_session, "decision_at_utc": r.decision_at_utc,
                       "target_end_session": target_end.date().isoformat() if target_end is not None else None,
                       "feature_status": r.feature_status, "target_status": "not_evaluated",
                       "admission_status": "pending", "feature_snapshot_id": r.feature_snapshot_id,
                       "label_snapshot_id": None, "label_capture_at_utc": None, "label_cutoff_utc": None,
                       "later_vintage_comparable": False, "later_minus_fold_label": None}
                if r.duplicate_cohort:
                    row["admission_status"] = "duplicate_cohort_earliest_decision_only"
                elif role == "train" and target_end is not None and target_end >= fold.test_start:
                    row["admission_status"] = "purged_inclusive_label_overlap"
                elif role == "train" and r.anchor_date in previous_embargo:
                    row["admission_status"] = "embargoed_prior_test_block"
                elif target_end is None:
                    row["admission_status"] = "target_horizon_outside_calendar"
                elif r.feature_status != "provider_claim_only":
                    row["admission_status"] = "missing_feature"
                else:
                    if not np.isfinite([getattr(r, k) for k in FEATURES]).all():
                        raise ValueError("feature status claims availability but numeric feature is invalid")
                    if _time(r.feature_capture_at_utc) > r.decision_clock or _time(r.anchor_source_timestamp_utc) > r.decision_clock:
                        raise ValueError("feature snapshot or event timestamp exceeds decision")
                selected.append((row, r))
        train_ids = {r.decision_id for row, r in selected if row["role"] == "train" and row["admission_status"] == "pending"}
        test_ids = {r.decision_id for row, r in selected if row["role"] == "test" and row["admission_status"] == "pending"}
        labels_train = _label_gate(root, "synthetic_fixture", horizon, train_ids, fold.fit_at)
        labels_test = _label_gate(root, "synthetic_fixture", horizon, test_ids, fold.test_evaluation_cutoff)
        fold_rows = []
        for row, r in selected:
            if row["admission_status"] == "pending":
                cutoff = fold.fit_at if row["role"] == "train" else fold.test_evaluation_cutoff
                labels = labels_train if row["role"] == "train" else labels_test
                label = labels[r.decision_id]
                row["target_status"] = label.target_status
                row["label_snapshot_id"] = label.target_snapshot_id
                row["label_capture_at_utc"] = label.target_capture_at_utc
                row["label_cutoff_utc"] = cutoff.isoformat()
                if label.ticker != r.ticker or label.target_anchor_session != r.anchor_session or label.target_end_session != row["target_end_session"]:
                    raise ValueError("fold label ticker, anchor or exact horizon mismatch")
                if label.target_status != "provider_claim_only":
                    row["admission_status"] = "missing_fold_cutoff_label"
                elif _time(label.target_capture_at_utc) > cutoff or not (r.decision_clock < _time(label.target_end_source_timestamp_utc) <= cutoff):
                    raise ValueError("fold label capture/event timestamp violated decision or cutoff")
                elif not np.isfinite(label.target_provider_claim_return):
                    raise ValueError("invalid available fold label")
                else:
                    row["admission_status"] = "admitted"
                    key = {k: row[k] for k in ("fold_id", "role", "decision_id")}
                    xrows.append({**key, **{k: float(getattr(r, k)) for k in FEATURES}})
                    yrows.append({**key, "provider_claim_target": float(label.target_provider_claim_return)})
                    if r.global_target_status == "provider_claim_only" and _time(r.global_target_capture_at) > _time(label.target_capture_at_utc):
                        row["later_vintage_comparable"] = True
                        row["later_minus_fold_label"] = float(r.global_target_return) - float(label.target_provider_claim_return)
            ledger.append(row)
            fold_rows.append(row)
        for role in ("train", "test"):
            items = [row for row in fold_rows if row["role"] == role]
            counts = pd.Series([row["admission_status"] for row in items], dtype="object").value_counts()
            source_reasons = pd.Series([row["target_status"] for row in items if row["admission_status"] == "missing_fold_cutoff_label"],
                                       dtype="object").value_counts()
            feature_reasons = pd.Series([row["feature_status"] for row in items if row["admission_status"] == "missing_feature"],
                                        dtype="object").value_counts()
            revisions = [row["later_minus_fold_label"] for row in items if row["later_vintage_comparable"]]
            summaries[f"{fold.fold_id}:{role}"] = {"scheduled_decisions": len(items),
                "unique_ticker_session_cohorts": len({(row["ticker"], row["anchor_session"]) for row in items}),
                "admitted": int(counts.get("admitted", 0)), "status_counts": {str(k): int(v) for k, v in counts.sort_index().items()},
                "missing_label_reasons": {str(k): int(v) for k, v in source_reasons.sort_index().items()},
                "missing_feature_reasons": {str(k): int(v) for k, v in feature_reasons.sort_index().items()},
                "later_vintage_comparisons": len(revisions), "different_later_vintage_labels": sum(v != 0 for v in revisions),
                "max_abs_later_vintage_label_difference": max(map(abs, revisions)) if revisions else None}
        # Following each prior test block, exclude the configured number of calendar sessions from later train folds.
        endpoint = positions[fold.test_end]
        previous_embargo.update(calendar[endpoint + 1:endpoint + 1 + fold.embargo_sessions])
    lframe = pd.DataFrame(ledger)
    xframe = pd.DataFrame(xrows, columns=["fold_id", "role", "decision_id", *FEATURES])
    yframe = pd.DataFrame(yrows, columns=["fold_id", "role", "decision_id", "provider_claim_target"])
    if sha256_file(fold_path) != fold_sha:
        raise ValueError("fold plan changed during admission")
    if audit_separated(root, causal)["metadata_sha256"] != causal_audit["metadata_sha256"]:
        raise ValueError("causal source bundle changed during admission")
    meta = {"schema_version": 1, "source_scope": "synthetic_fixture", "fold_plan_sha256": fold_sha,
            "causal_bundle_metadata_sha256": causal_audit["metadata_sha256"], "causal_manifest_sha256": sha256_file(causal / "manifest.yaml"),
            "feature_columns": list(FEATURES), "horizon_sessions": horizon, "folds": len(folds),
            "candidate_decisions": len(joined), "admitted_fold_rows": len(xframe), "cohort_coverage": summaries,
            "cohort_policy": "earliest decision clock per ticker/session regardless of observed outcome",
            "purge_policy": "inclusive label endpoint reaching test start; prior-test post-block calendar-session embargo",
            "real_market_evidence_admitted": False, "model_training_performed": False,
            "interpretation": "Synthetic admission only; fold-cutoff labels rebuilt from local capture claims; global evaluation labels used solely for revision diagnostics."}
    return {"ledger": lframe, "features": xframe, "labels": yframe, "metadata": meta}


def write_admission(root: Path, causal: Path, fold_path: Path, output: Path) -> dict:
    out = Path(output).resolve()
    inputs = [Path(p).resolve() for p in (root, causal)]
    if out.exists() or any(out.is_relative_to(p) or p.is_relative_to(out) for p in inputs):
        raise ValueError("supervised output must be fresh and separate from input roots")
    result = build_admission(root, causal, fold_path)
    out.mkdir(parents=True, exist_ok=False)
    for k in ("ledger", "features", "labels"):
        result[k].to_parquet(out / f"{k}.parquet", index=False)
    meta = result["metadata"]
    meta["output_sha256"] = {k: sha256_file(out / f"{k}.parquet") for k in ("ledger", "features", "labels")}
    meta["metadata_sha256"] = lineage_digest(meta)
    (out / "metadata.json").write_text(json.dumps(meta, sort_keys=True, indent=2, allow_nan=False), encoding="utf-8")
    manifest = {"datasets": {}}
    for name, filename in FILES.items():
        key = filename.split(".")[0]
        register_dataset(manifest, name, source="Synthetic attested fold-cutoff admission", licence="Local synthetic fixture",
                         path=filename, rows=len(result[key]) if key != "metadata" else None, synthetic=True,
                         coverage={"folds": meta["folds"], "scheduled_decisions": meta["candidate_decisions"]},
                         notes="No fit or performance evidence. Separate X/y and denominator-first admission ledger.", base_dir=out)
    save_manifest(manifest, out / "manifest.yaml")
    return meta


def audit_admission(root: Path, causal: Path, fold_path: Path, output: Path) -> dict:
    out = Path(output)
    manifest = load_manifest(out / "manifest.yaml")
    if issues := verify_manifest(manifest, out, names=FILES):
        raise ValueError(f"supervised admission manifest gate: {issues}")
    meta = json.loads((out / "metadata.json").read_text(encoding="utf-8"))
    digest = meta.pop("metadata_sha256")
    if lineage_digest(meta) != digest:
        raise ValueError("supervised metadata digest mismatch")
    for name, filename in FILES.items():
        e = manifest["datasets"][name]
        if e["path"] != filename or e["synthetic"] is not True:
            raise ValueError("supervised manifest path or scope mismatch")
    hashes = meta.pop("output_sha256")
    rebuilt = build_admission(root, causal, fold_path)
    if meta != rebuilt["metadata"]:
        raise ValueError("supervised admission metadata differs from source replay")
    for key in ("ledger", "features", "labels"):
        p = out / f"{key}.parquet"
        if manifest["datasets"][f"supervised_admission_{key}"]["rows"] != len(rebuilt[key]) or sha256_file(p) != hashes[key] or not pd.read_parquet(p).equals(rebuilt[key]):
            raise ValueError(f"supervised {key} differs from source replay")
    return {"status": "synthetic_supervised_admission_replayed", "metadata_sha256": digest, **meta}
