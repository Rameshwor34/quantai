"""Audit the committed static demo's catalogue, cross-file identity and byte provenance.

This program never downloads data, executes a model, or changes the public data.
Its deterministic receipt identifies exact file bytes, not the scientific
correctness or external provenance of a study.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from datetime import date
from pathlib import Path, PurePosixPath
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from quantai.chart_contract import validate_gap_aware_chart  # noqa: E402

ROOT = Path(__file__).resolve().parents[1] / "apps" / "web" / "public" / "data"
RUN_ID = re.compile(r"[a-zA-Z0-9_-]+")
TOP_LEVEL = {"index.json", "manifest_summary.json", "hypotheses.json", "holdout.json", "btcx_metrics.json",
             "example_graph.json", "readings.json"}
METRIC_FIELDS = ("net_sharpe", "gross_sharpe", "cagr", "max_drawdown", "cvar_95")
MAX_JSON_BYTES = 16 * 1024 * 1024


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_constant(token: str) -> None:
    raise ValueError(f"non-finite JSON number: {token}")


def require_finite(value: Any) -> None:
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("non-finite JSON number")
    if isinstance(value, dict):
        for item in value.values():
            require_finite(item)
    if isinstance(value, list):
        for item in value:
            require_finite(item)


def parse_json(blob: bytes) -> Any:
    require(len(blob) <= MAX_JSON_BYTES, "JSON artifact exceeds size limit")
    val = json.loads(blob, object_pairs_hook=reject_duplicate_keys, parse_constant=reject_constant)
    require_finite(val)
    return val


def safe_relative(path: str) -> str:
    require(isinstance(path, str) and bool(path) and "\\" not in path, "invalid relative artifact path")
    parts = path.split("/")
    require(not any(part in {"", ".", ".."} for part in parts), "invalid relative artifact path")
    require(not PurePosixPath(path).is_absolute() and ":" not in path and path.endswith(".json"),
            "invalid relative artifact path")
    return path


def inventory(root: Path) -> tuple[dict[str, Any], dict[str, dict]]:
    require(root.is_dir(), "public data directory does not exist")
    require(not root.is_symlink() and not root.is_junction(), "public data root must not be a link")
    payloads, hashes = {}, {}
    for f in sorted(root.rglob("*")):
        rel = f.relative_to(root).as_posix()
        require(not f.is_symlink() and not f.is_junction(), f"link not allowed: {rel}")
        if f.is_dir():
            require(rel in {"runs", "risk", "returns"}, f"unexpected public data directory: {rel}")
            continue
        safe_relative(rel)
        require(f.is_file() and f.stat().st_size <= MAX_JSON_BYTES, f"invalid artifact: {rel}")
        blob = f.read_bytes()
        payloads[rel] = parse_json(blob)
        hashes[rel] = {"sha256": hashlib.sha256(blob).hexdigest(), "bytes": len(blob)}
    return payloads, hashes


def check_dates(values: list[str], name: str) -> None:
    require(isinstance(values, list) and bool(values), f"{name}: missing dates")
    parsed = [date.fromisoformat(s) for s in values]
    require(all(a < b for a, b in zip(parsed, parsed[1:])), f"{name}: dates must be unique and increasing")


def check_series(row: dict, date_key: str, value_keys: tuple[str, ...], name: str) -> None:
    dates = row[date_key]
    check_dates(dates, name)
    for key in value_keys:
        values = row[key]
        require(isinstance(values, list) and len(values) == len(dates), f"{name}: misaligned {key}")
        require(all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
                    for x in values), f"{name}: nonnumeric {key}")


def scalar_equal(a: Any, b: Any) -> bool:
    return type(a) in {int, float} and type(b) in {int, float} and math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-12)


def check_catalogue(payloads: dict[str, Any]) -> dict:
    expected = set(TOP_LEVEL)
    require(expected.issubset(payloads), "missing required public data artifact")
    index = payloads["index.json"]
    runs = index["runs"]
    require(index["n_runs"] == len(runs) > 0, "run count does not match catalogue")
    require("synthetic" in index["data_note"].lower(), "demo must be labelled synthetic")
    seen = set()
    for run in runs:
        ident = run["run_id"]
        require(isinstance(ident, str) and RUN_ID.fullmatch(ident) is not None and ident not in seen,
                "invalid or duplicate run ID")
        seen.add(ident)
        name = f"runs/{ident}.json"
        expected.add(name)
        obj = payloads[name]
        require(obj["run_id"] == ident and obj["config"] == run["config"], f"run identity mismatch: {ident}")
        for key in METRIC_FIELDS:
            require(scalar_equal(obj["metrics"][key], run[key]), f"run summary mismatch: {ident}/{key}")
        if "chart_path" in obj:
            validate_gap_aware_chart(obj)
        else:
            check_series(obj["equity"], "dates", ("gross", "net", "benchmark"), f"{ident}/equity")
            check_series(obj["drawdown"], "dates", ("net",), f"{ident}/drawdown")
            require(obj["equity"]["dates"] == obj["drawdown"]["dates"], f"{ident}: equity and drawdown dates differ")
    expected.add("risk/index.json")
    risk = payloads["risk/index.json"]
    for key in ("sets", "methods", "alphas", "bounds"):
        require(index["risk"][key] == risk[key], f"risk catalogue mismatch: {key}")
    sets = {row["id"]: row for row in risk["sets"]}
    require(len(sets) == len(risk["sets"]) and set(risk["files"]) == set(sets)
            and set(risk["returns_files"]) == set(sets), "risk sets mismatch")
    for sid, row in sets.items():
        source = safe_relative(risk["returns_files"][sid])
        require(source == f"returns/{sid}.json", "return file identity mismatch")
        expected.add(source)
        returns = payloads[source]
        require("synthetic" in row["title"].lower() and "synthetic" in returns["note"].lower(),
                "risk data must be labelled synthetic")
        require(returns["id"] == sid and returns["assets"] == row["assets"] and
                returns["n_obs"] == row["n_obs"] == len(returns["dates"]), "return panel identity mismatch")
        check_dates(returns["dates"], source)
        require(set(returns["returns"]) == set(row["assets"]), "return assets mismatch")
        for c in row["assets"]:
            check_series({"dates": returns["dates"], "values": returns["returns"][c]}, "dates", ("values",), source)
        require(set(risk["files"][sid]) == set(risk["methods"]), "missing risk method")
        for method in risk["methods"]:
            choices = risk["files"][sid][method]
            require(set(choices) == {str(alpha) for alpha in risk["alphas"]}, "risk confidence grid mismatch")
            for alpha, file in choices.items():
                name = safe_relative(file)
                require(name.startswith("risk/") and name not in expected, "risk file identity mismatch")
                expected.add(name)
                obj = payloads[name]
                cfg = obj["config"]
                require(cfg["returns_set"] == sid and cfg["method"] == method and
                        scalar_equal(cfg["alpha"], float(alpha)), f"risk config mismatch: {name}")
                require(set(obj["weights"]) == set(row["assets"]), f"risk weights assets mismatch: {name}")
                require(abs(sum(obj["weights"].values()) - 1.0) <= 1e-5, f"risk weights budget mismatch: {name}")
    require(set(payloads) == expected, f"unregistered public files: {sorted(set(payloads) - expected)[:5]}")
    return {"runs": len(runs), "risk_sets": len(sets), "risk_results": len(expected - TOP_LEVEL) - len(runs) - len(sets) - 1}


def audit(root: Path) -> dict:
    payloads, hashes = inventory(root)
    counts = check_catalogue(payloads)
    canonical = json.dumps(hashes, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    return {"schema_version": 1, "scope": "byte identity of committed public demo only",
            "snapshot_sha256": hashlib.sha256(canonical).hexdigest(), "file_count": len(hashes),
            "counts": counts, "files": hashes}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--verify-receipt", type=Path)
    ap.add_argument("--summary", action="store_true", help="print counts and digest only")
    ap.add_argument("--write-receipt", action="store_true", help="regenerate the repo receipt from default root")
    args = ap.parse_args()
    receipt = audit(args.root)
    if args.write_receipt:
        require(args.root.resolve() == ROOT.resolve() and not args.verify_receipt,
                "receipt regeneration requires the default root and no --verify-receipt")
        target = ROOT.parents[3] / "reports" / "public_artifact_receipt.json"
        target.write_text(json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    if args.verify_receipt:
        require(parse_json(args.verify_receipt.read_bytes()) == receipt, "public artifact receipt mismatch")
    output = {k: v for k, v in receipt.items() if k != "files"} if args.summary else receipt
    print(json.dumps(output, sort_keys=True, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
