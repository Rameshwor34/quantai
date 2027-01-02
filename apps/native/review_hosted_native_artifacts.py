"""Bind native receipt ZIPs to exact GitHub workflow metadata before offline review.

The workflow provides the authenticated GitHub API listing and raw ZIP downloads.
This module performs no network requests and executes no archive content.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from review_debug_artifacts import (
    COMMIT,
    HEX,
    MAX_TOTAL,
    pinned_zip,
    require,
    review_android,
    review_ios,
    review_windows,
)

PLATFORMS = ("windows", "android", "ios")
REVIEWERS = {"windows": review_windows, "android": review_android, "ios": review_ios}
MAX_LISTING = 2 * 1024 * 1024


def select_artifacts(pages, run_id, repository_id, head_sha):
    require(type(run_id) is int and run_id > 0 and type(repository_id) is int and repository_id > 0,
            "run and repository IDs must be positive integers")
    require(type(head_sha) is str and COMMIT.fullmatch(head_sha), "invalid PR head SHA")
    require(type(pages) is list and pages, "expected paginated GitHub artifact listing")
    rows, totals = [], set()
    for page in pages:
        require(type(page) is dict and type(page.get("artifacts")) is list
                and type(page.get("total_count")) is int, "invalid artifact page")
        rows.extend(page["artifacts"])
        totals.add(page["total_count"])
    require(totals == {len(rows)}, "incomplete or inconsistent artifact pagination")
    require(all(type(row) is dict and type(row.get("id")) is int and row["id"] > 0 for row in rows),
            "invalid artifact identity")
    require(len({row["id"] for row in rows}) == len(rows), "repeated artifact ID")
    selected = []
    for platform in PLATFORMS:
        name = f"native-debug-receipt-{platform}"
        candidates = [row for row in rows if row.get("name") == name]
        require(len(candidates) == 1, f"expected exactly one {name}")
        row = candidates[0]
        metadata = row.get("workflow_run")
        require(type(metadata) is dict and metadata.get("id") == run_id
                and metadata.get("repository_id") == repository_id
                and metadata.get("head_sha") == head_sha, f"wrong workflow provenance for {name}")
        sha = row.get("digest")
        require(type(sha) is str and sha.startswith("sha256:") and HEX.fullmatch(sha[7:]),
                f"missing artifact digest for {name}")
        size = row.get("size_in_bytes")
        require(row.get("expired") is False and type(size) is int and 0 < size <= MAX_TOTAL,
                f"expired or oversized artifact {name}")
        selected.append({"platform": platform, "id": row["id"], "name": name,
                         "bytes": size, "sha256": sha[7:]})
    return {"run_id": run_id, "repository_id": repository_id, "source_head_sha": head_sha,
            "artifacts": selected}


def verify_selected(selection, directory, checkout_sha):
    require(type(checkout_sha) is str and COMMIT.fullmatch(checkout_sha), "invalid checkout SHA")
    result = {"schema": "quantai-hosted-native-receipt-cross-check-v1", **selection,
              "checkout_sha": checkout_sha,
              "scope": "Same-run GitHub API digest/identity pins, bounded ZIP receipt consistency and "
                       "independently recalculated navigation screenshot pixel gates. Compiled metadata "
                       "claims are checked, not independently reparsed; OCR/UI/cleanup are receipt assertions. "
                       "No release, signing, real-device, screen-reader or financial validity claim."}
    all_stages = set()
    for item in selection["artifacts"]:
        platform = item["platform"]
        path = directory / f"artifact-{item['id']}.zip"
        require(path.is_file() and not path.is_symlink() and path.stat().st_size == item["bytes"],
                f"artifact size mismatch for {platform}")
        with pinned_zip(path, item["sha256"]) as archive:
            checked = REVIEWERS[platform](archive)
        require(checked["compiled_policy_receipt_present"] is True
                and checked["compiled_policy_receipt_consistency"] ==
                {"consistent_with_declared_gate": True, "binary_metadata_independently_reparsed": False},
                f"compiled policy receipt missing or inconsistent for {platform}")
        result[platform] = checked
        all_stages.add(checked["build_receipt"]["stage_sha256"])
    require(len(all_stages) == 1, "cross-platform frontend stage mismatch")
    result["stage_sha256"] = all_stages.pop()
    result["verified_navigation_frames"] = sum(len(result[p]["navigation_frames"]) for p in PLATFORMS)
    result["verified_separate_ios_home_frame"] = True
    return result


def load_listing(path):
    require(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= MAX_LISTING,
            "artifact listing missing or oversized")
    with path.open("rb") as stream:
        raw = stream.read(MAX_LISTING + 1)
    require(len(raw) <= MAX_LISTING, "artifact listing oversized")
    def unique(pairs):
        out = {}
        for key, value in pairs:
            require(key not in out, "duplicate artifact listing key")
            out[key] = value
        return out
    def bad_constant(_):
        raise ValueError("nonfinite artifact listing value")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad_constant)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--listing", type=Path, required=True)
    parser.add_argument("--run-id", type=int, required=True)
    parser.add_argument("--repository-id", type=int, required=True)
    parser.add_argument("--head-sha", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--directory", type=Path)
    parser.add_argument("--checkout-sha")
    args = parser.parse_args()
    selection = select_artifacts(load_listing(args.listing), args.run_id, args.repository_id, args.head_sha)
    require((args.directory is None) == (args.checkout_sha is None), "review requires directory and checkout SHA")
    result = selection if args.directory is None else verify_selected(selection, args.directory, args.checkout_sha)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
