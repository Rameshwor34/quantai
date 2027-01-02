from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from review_hosted_native_artifacts import (
    MAX_TOTAL,
    PLATFORMS,
    load_listing,
    select_artifacts,
    verify_selected,
)

RUN = 123
REPO = 456
HEAD = "a" * 40
CHECKOUT = "b" * 40


def fixture():
    rows = [
        {"name": f"native-debug-receipt-{p}", "id": i, "size_in_bytes": 10,
         "expired": False, "digest": "sha256:" + str(i) * 64,
         "workflow_run": {"id": RUN, "repository_id": REPO, "head_sha": HEAD}}
        for i, p in enumerate(PLATFORMS, 1)
    ]
    return [{"total_count": 3, "artifacts": rows[:2]}, {"total_count": 3, "artifacts": rows[2:]}]


class HostedArtifactReviewTests(unittest.TestCase):
    def test_exact_run_paginated_selection(self):
        result = select_artifacts(fixture(), RUN, REPO, HEAD)
        self.assertEqual([a["platform"] for a in result["artifacts"]], list(PLATFORMS))
        self.assertEqual([a["id"] for a in result["artifacts"]], [1, 2, 3])
        self.assertEqual(result["artifacts"][1]["sha256"], "2" * 64)

    def test_invalid_identity_pagination_and_duplicates(self):
        for args in ((124, REPO, HEAD), (RUN, 457, HEAD), (RUN, REPO, "c" * 40)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                select_artifacts(fixture(), *args)
        for pages in (fixture()[:1], [], [{"total_count": 0, "artifacts": []}]):
            with self.subTest(pages=pages), self.assertRaises(ValueError):
                select_artifacts(pages, RUN, REPO, HEAD)
        for field, value in (("id", 2), ("name", "native-debug-receipt-android"),
                             ("name", "native-debug-receipt-other")):
            pages = fixture()
            pages[0]["artifacts"][0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                select_artifacts(pages, RUN, REPO, HEAD)

    def test_invalid_or_expired_digest_and_size(self):
        for field, value in (("expired", True), ("digest", "x" * 64), ("digest", "sha256:" + "z" * 64),
                             ("size_in_bytes", 0), ("size_in_bytes", MAX_TOTAL + 1), ("size_in_bytes", True)):
            pages = fixture()
            pages[1]["artifacts"][0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                select_artifacts(pages, RUN, REPO, HEAD)

    def test_listing_parsing_rejects_duplicate_keys_and_nonfinite_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "listing.json"
            path.write_text(json.dumps(fixture()))
            self.assertEqual(load_listing(path), fixture())
            for value in ('[{"x": 1, "x": 2}]', '[{"x": NaN}]'):
                path.write_text(value)
                with self.assertRaises(ValueError):
                    load_listing(path)

    def test_review_requires_all_compiled_policy_and_same_stage(self):
        selection = select_artifacts(fixture(), RUN, REPO, HEAD)
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for item in selection["artifacts"]:
                (directory / f"artifact-{item['id']}.zip").write_bytes(b"0123456789")
            review = {"compiled_policy_receipt_present": True,
                      "compiled_policy_receipt_consistency": {"consistent_with_declared_gate": True,
                                                              "binary_metadata_independently_reparsed": False},
                      "build_receipt": {"stage_sha256": "a" * 64}, "navigation_frames": [{}]}
            with patch("review_hosted_native_artifacts.pinned_zip") as pin:
                pin.return_value.__enter__.return_value = object()
                for bad in ("missing_policy", "wrong_stage", None):
                    values = {platform: copy.deepcopy(review) for platform in PLATFORMS}
                    if bad == "missing_policy":
                        values["ios"]["compiled_policy_receipt_present"] = False
                    if bad == "wrong_stage":
                        values["ios"]["build_receipt"]["stage_sha256"] = "b" * 64
                    with patch.dict("review_hosted_native_artifacts.REVIEWERS",
                                    {p: lambda _, value=values[p]: value for p in PLATFORMS}):
                        if bad:
                            with self.assertRaises(ValueError):
                                verify_selected(selection, directory, CHECKOUT)
                        else:
                            result = verify_selected(selection, directory, CHECKOUT)
                            self.assertEqual(result["verified_navigation_frames"], 3)
                            self.assertEqual(result["checkout_sha"], CHECKOUT)
                (directory / "artifact-1.zip").write_bytes(b"short")
                with self.assertRaises(ValueError):
                    verify_selected(selection, directory, CHECKOUT)


if __name__ == "__main__":
    unittest.main()
