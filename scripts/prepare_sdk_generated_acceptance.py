"""Materialize a previously frozen generated SDK acceptance recipe, no scoring."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai import sdk_guarded_generated_run as guard  # noqa: E402
from quantai import sdk_local_jobs as jobs  # noqa: E402
from quantai import sdk_resource_budget as budget  # noqa: E402
from quantai.research import cross_family_preflight as preflight  # noqa: E402
from quantai.research.external_strategy_validation import write_receipt  # noqa: E402
from quantai.research.validation_change_control import bounded_json, digest, fields, pinned_read, require  # noqa: E402

RECIPE_SHA256 = "fb4c3b957c66d06db331ea948d5dfe8f70e1e1d38b68bd402a2f12d612d8fdd3"
SUITE_SHA256 = "4011d3eacf004f2559a6ec4a4fdda45f5eaff0742ef801d1a6b05bbfad3c4496"
REVIEW_SHA256 = "354ee3b850025b9b6717be9ec28d60941fb9888f0439ecf3ff04c2eef17361e2"
RECIPE_NAME = "generated_sdk_acceptance_recipe_v1.json"
NAMES = {"strategy": "import_preflight_strategy_synthetic.txt", "forecast": "external_forecasts_synthetic.txt",
         "portfolio": "private_portfolio_table_native_synthetic.json", "fill": "executed_fill_ledger_synthetic.json"}
FILES = {"manifest-a.json", "manifest-b.json", "suite.json"} | {
    f"{name}-{role}.json" for name in ("first-positive", "second-positive", "byte-negative", "row-negative")
    for role in ("budget", "admission")}


def prepare(fixtures: Path, output: Path):
    root = jobs._output_path(output)
    if root.exists() or root.is_symlink():
        raise FileExistsError("generated recipe output already exists")
    doc = fields(bounded_json(pinned_read(fixtures/RECIPE_NAME, RECIPE_SHA256, 32768)), {"schema", "files"})
    require(doc["schema"] == "quantai-sdk-generated-acceptance-recipe-v1"
            and type(doc["files"]) is list and len(doc["files"]) == len(FILES), "invalid frozen recipe")
    files = {}
    for row in doc["files"]:
        fields(row, {"file", "sha256", "utf8"})
        name = row["file"]
        require(type(name) is str and name in FILES and name not in files and type(row["utf8"]) is str,
                "invalid frozen role")
        raw = row["utf8"].encode("utf8")
        require(digest(raw) == row["sha256"] and 0 < len(raw) <= budget.MAX_RECEIPT,
                "frozen role byte mismatch")
        files[name] = raw
    require(set(files) == FILES and digest(files["suite.json"]) == SUITE_SHA256, "frozen suite digest mismatch")
    for family, name in NAMES.items():
        source_pin, metadata_pin = guard.FIXTURE_PINS[family]
        suffix = name.rsplit(".", 1)[1]
        files[f"{family}-data.{suffix}"] = pinned_read(fixtures/name, source_pin, preflight.FAMILIES[family][1])
        files[f"{family}-meta.json"] = pinned_read(fixtures/f"import_preflight_{family}_metadata_synthetic.json",
                                                  metadata_pin, preflight.MAX_METADATA)
    root.mkdir()
    for name, data in sorted(files.items()):
        if name != "suite.json":
            write_receipt(root/name, data)
    write_receipt(root/"suite.json", files["suite.json"])
    jobs._inventory(root, set(files))
    for name, data in files.items():
        require(pinned_read(root/name, digest(data), max(len(data), 1)) == data, "materialized readback mismatch")
    return {"suite_sha256": SUITE_SHA256, "expected_report_sha256": REVIEW_SHA256,
            "materialized_files": len(files), "native_scoring_run": False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    try:
        print(json.dumps(prepare(ROOT/"tests/fixtures", args.output), sort_keys=True))
    except (OSError, ValueError, TypeError, KeyError):
        print("Frozen generated recipe materialization refused.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
