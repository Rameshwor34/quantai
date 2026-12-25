"""Strict local reconstructed equity bundle inspection; aggregate counts, not forecast claims."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from quantai.data.audit import membership_check, schema_check
from quantai.data.equities import panel_coverage, spans_by_ticker
from quantai.data.equity_provenance import lineage_digest, validate_lineage, verify_source_fingerprints
from quantai.data.loaders import read_table
from quantai.data.manifest import load_manifest, sha256_file, verify_manifest

FILES = {
    "real_equities_panel_v2": "equities_panel.parquet",
    "real_equities_membership_v2": "equities_membership.parquet",
    "real_equities_candidate_membership_v1": "equities_candidate_membership.parquet",
    "real_equities_provenance_v1": "equities_provenance.parquet",
    "real_equities_provenance_metadata_v1": "equities_provenance.json",
}


def audit_reconstruction(bundle: Path, source_root: Path, *, old_panel: Path | None = None) -> dict:
    bundle, source_root = Path(bundle), Path(source_root)
    root = bundle / "raw/real"
    manifest = load_manifest(bundle / "manifest.yaml")
    if issues := verify_manifest(manifest, bundle, names=FILES):
        raise ValueError("reconstructed equity manifest gate: " + "; ".join(issues))
    for name, filename in FILES.items():
        path = Path(manifest["datasets"][name]["path"])
        if not path.is_absolute():
            path = bundle / path
        if path.resolve() != (root / filename).resolve():
            raise ValueError(f"noncanonical equity manifest path: {name}")
    metadata = json.loads((root / "equities_provenance.json").read_text(encoding="utf-8"))
    digest = metadata.pop("metadata_sha256")
    if lineage_digest(metadata) != digest:
        raise ValueError("equity provenance metadata digest mismatch")
    for filename in list(FILES.values())[:-1]:
        if metadata["output_sha256"].get(filename) != sha256_file(root / filename):
            raise ValueError(f"equity output fingerprint mismatch: {filename}")
    if issues := verify_source_fingerprints(metadata["inputs"], source_root):
        raise ValueError(f"equity source snapshot verification failed: {issues}")
    panel = read_table(root / "equities_panel.parquet")
    membership = read_table(root / "equities_membership.parquet")
    candidates = read_table(root / "equities_candidate_membership.parquet")
    provenance = read_table(root / "equities_provenance.parquet")
    for quality in (schema_check(panel), membership_check(membership, panel), membership_check(candidates, panel)):
        if not quality["passed"]:
            raise ValueError(f"equity reconstruction schema gate: {quality['issues']}")
    if not set(provenance["source_id"]).issubset(metadata["inputs"]):
        raise ValueError("unknown selected source identity")
    lineage = validate_lineage(panel, provenance)
    if lineage != metadata["lineage"]:
        raise ValueError("lineage counts do not match metadata")
    window = metadata["window"]
    dates = pd.to_datetime(panel["date"])
    if not dates.between(pd.Timestamp(window["start"]), pd.Timestamp(window["end"])).all():
        raise ValueError("equity bars outside requested study window")
    if pd.Timestamp(window["end"]) > pd.Timestamp(window["membership_known_through"]):
        raise ValueError("equity requested end exceeds membership coverage")
    span = spans_by_ticker(candidates)
    calendar = pd.DatetimeIndex(dates.unique()).sort_values()
    coverage = panel_coverage({t: pd.DatetimeIndex(g) for t, g in panel.assign(date=dates).groupby("ticker")["date"]}, span, calendar)
    result = {"status": "admitted_local_reconstruction", "rows": len(panel), "priced_tickers": int(panel["ticker"].nunique()),
              "candidate_tickers": int(candidates["ticker"].nunique()), "membership_rows": len(membership),
              "coverage": coverage, "lineage": lineage, "verified_source_files": len(metadata["inputs"]),
              "metadata_sha256": digest, "window": window, "cache_window": metadata["cache_window"],
              "independent_issuer_identity_verified": False, "old_empirical_results_revalidated": False}
    if old_panel is not None:
        old = read_table(old_panel)
        old_dates = pd.to_datetime(old["date"])
        same = old[old_dates.between(pd.Timestamp(window["start"]), pd.Timestamp(window["end"]))]
        result["old_observational_comparison"] = {"original_rows": len(old), "same_window_rows": len(same),
                                                "same_window_tickers": int(same["ticker"].nunique()),
                                                "new_minus_old_same_window_rows": len(panel) - len(same)}
    return result
