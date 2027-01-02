"""Private local filing text admission or explicit generated fixture."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.paper.journal import _checked_local_path  # noqa: E402
from quantai.research.filing_text_admission import SCHEMA, audit, digest, project  # noqa: E402

# Written fictional clauses, not copied issuer or news text.
TEXTS = (
    "Fictional growth continued. No decline was expected.",
    "Fictional growth and recovery continued despite uncertainty.",
    "Fictional loss and impairment occurred. No evidence of recovery.",
    "Fictional resilience is not growth. Adverse uncertainty persisted.",
    "Fictional recovery and improvement continued. No default.",
    "Fictional decline and loss occurred. Not resilient.",
    "Fictional strength returned. Risk remained.",
    "Fictional uncertainty, risk and impairment persisted.",
    "Fictional growth and improvement are not certain. No adverse change.",
    "Fictional loss and decline continued. No recovery.",
    "Fictional improvement and recovery occurred. Risk remained.",
    "Fictional no loss or default was reported. Strength returned.",
    "Fictional uncertainty and adverse decline persisted. No growth.",
    "Fictional growth, strength and recovery continued.",
)
BASELINE = (35, -30, 120, -85, 50, 18, -120, 60, -30, 40, -20, 50, -90, 30)
TARGETS = (10, 80, -95, -30, 70, 20, -35, -45, 15, 60, -85, 25, -10, 55)


def _z(d):
    return d.isoformat().replace("+00:00", "Z")


def make_generated(root: Path):
    # Deliberately require a new directory, never alter an existing capture.
    root = _checked_local_path(root, exists=False)
    root.mkdir(parents=False, exist_ok=False)
    base = datetime(2025, 1, 1, 15, tzinfo=UTC)
    issuer = "9999999999"
    records = []
    queries = []
    evaluation = []
    for i, text in enumerate(TEXTS):
        accepted = base + timedelta(days=7 * i)
        mcap = accepted + timedelta(hours=3)
        dcap = accepted + timedelta(hours=4)
        issue = accepted + timedelta(days=2)
        target_end = issue + timedelta(days=1)
        target_observed = target_end + timedelta(hours=1)
        accession = f"{issuer}-25-{i + 1:06d}"
        primary = "fictional-8k.htm"
        form = "8-K/A" if i == 5 else "8-K"
        metadata = {
            "cik": issuer,
            "filings": {
                "recent": {
                    "accessionNumber": [accession],
                    "filingDate": [accepted.date().isoformat()],
                    "acceptanceDateTime": [_z(accepted)],
                    "form": [form],
                    "primaryDocument": [primary],
                },
                "files": [],
            },
        }
        meta = json.dumps(metadata, sort_keys=True, separators=(",", ":")).encode()
        source = f"<html><body><h2>Item 2.02</h2><p>{text}</p><script>Growth loss default.</script><h2>Item 9.01</h2><p>Fictional exhibit.</p></body></html>".encode()
        norm = project(source, primary)
        (root / f"metadata-{accession}.json").write_bytes(meta)
        (root / f"document-{accession}.bin").write_bytes(source)
        records.append(
            {
                "accession": accession,
                "primary_document": primary,
                "source_url": f"https://www.sec.gov/Archives/edgar/data/{int(issuer)}/{accession.replace('-', '')}/{primary}",
                "metadata_captured_utc": _z(mcap),
                "metadata_sha256": digest(meta),
                "metadata_bytes": len(meta),
                "document_captured_utc": _z(dcap),
                "document_sha256": digest(source),
                "document_bytes": len(source),
                "projection_sha256": digest(norm.encode()),
                "section_id": "Item 2.02",
                "section_start": 0,
                "section_end": norm.index("Item 9.01"),
                "following_heading": "Item 9.01",
                "section_coverage": "complete_declared_section",
            }
        )
        ident = f"F{i + 1:02d}"
        queries.append({"query_id": ident, "issue_utc": _z(issue), "section_id": "Item 2.02"})
        role = "lag_seed" if i == 0 else "fit" if i <= 8 else "later"
        evaluation.append(
            {
                "query_id": ident,
                "role": role,
                "baseline_bp": BASELINE[i],
                "baseline_observed_utc": _z(issue - timedelta(hours=1)),
                "target_bp": TARGETS[i],
                "target_end_utc": _z(target_end),
                "target_observed_utc": _z(target_observed),
            }
        )
    doc = {
        "schema": SCHEMA,
        "classification": "generated_fixture",
        "cik": issuer,
        "rights_scope": "generated_fixture",
        "approval_ref": None,
        "filings": records,
        "queries": queries,
        "generated_evaluation": {
            "fit_freeze_utc": _z(base + timedelta(days=63)),
            "report_utc": _z(base + timedelta(days=100)),
            "fit_ids": [r["query_id"] for r in evaluation if r["role"] == "fit"],
            "later_ids": [r["query_id"] for r in evaluation if r["role"] == "later"],
            "rows": evaluation,
        },
    }
    raw = (json.dumps(doc, sort_keys=True, indent=2) + "\n").encode()
    (root / "manifest.json").write_bytes(raw)
    return digest(raw)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-dir", type=Path, required=True)
    p.add_argument("--expected-manifest-sha256")
    p.add_argument("--make-generated-fixture", action="store_true")
    a = p.parse_args()
    try:
        if a.make_generated_fixture:
            if a.expected_manifest_sha256 is not None:
                raise ValueError("fixture generation is a separate operation")
            print(json.dumps({"generated_manifest_sha256": make_generated(a.source_dir)}))
        else:
            if not a.expected_manifest_sha256:
                raise ValueError("independently retained manifest SHA-256 required")
            print(json.dumps(audit(a.source_dir, a.expected_manifest_sha256), indent=2, allow_nan=False))
    except (ValueError, ArithmeticError, OSError, TypeError, KeyError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
