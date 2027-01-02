"""Bounded official methodology-date and fictional fixed-cohort review."""
from __future__ import annotations

import json
import sys
from datetime import date
from fractions import Fraction
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.index_rule_vintage_review import (  # noqa: E402
    OrdinaryCandidate,
    documentary_addition_status,
    fixed_cohort_change,
    interval_segments,
    ordinary_dimension,
)


def review():
    rows = (
        OrdinaryCandidate("ILLUS_SINGLE", "single", False, "0.30"),
        OrdinaryCandidate("ILLUS_MULTIPLE", "multiple", False, "0.35"),
        OrdinaryCandidate("ILLUS_TRACKING", "multiple", True, "0.10"),
        OrdinaryCandidate("ILLUS_UNKNOWN_CLASS", "unknown", False, "0.15"),
        OrdinaryCandidate("ILLUS_UNKNOWN_TRACK", "multiple", None, "0.10"),
    )
    result = fixed_cohort_change(rows)
    # Independent exhaustive common-state oracle, not a second implementation
    # of the production rule. Fixed enumeration: unknown class can pass pre
    # or fail pre; unknown tracking multiple can pass post or remain excluded.
    oracle = []
    for unknown_single, unknown_nontracking in product((False, True), repeat=2):
        before = Fraction("0.30") + Fraction("0.15") * unknown_single
        after = Fraction("0.80") + Fraction("0.10") * unknown_nontracking
        oracle.append((before, after, after - before))
    for i, field in enumerate(("before_bounds", "after_bounds", "paired_change_bounds")):
        assert result[field] == [str(min(x[i] for x in oracle)), str(max(x[i] for x in oracle))]
    addition = {d.isoformat(): documentary_addition_status(date(2023, 9, 1), date(2023, 9, 18), d)
                for d in (date(2023, 8, 31), date(2023, 9, 1), date(2023, 9, 15), date(2023, 9, 18))}
    return {"scope": "official dated documentary rule labels and one addition notice, not historical index data",
            "cohort": result, "independent_bound_checks": 6,
            "rule_change_interval": interval_segments("SP500", date(2023, 4, 15), date(2023, 4, 19)),
            "announced_airbnb_addition": addition,
            "airbnb_document_scope": ordinary_dimension("SP500", date(2023, 9, 18),
                                                        path="outside_candidate",
                                                        structure="multiple", tracking=None),
            "historical_index_weights": None, "actual_benchmark_return": None}


if __name__ == "__main__":
    print(json.dumps(review(), sort_keys=True, separators=(",", ":"), allow_nan=False))
