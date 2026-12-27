"""Local candidate byte-only preflight or generated mock scoring witness."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.paper.journal import _checked_local_path, read_bounded  # noqa: E402
from quantai.research.pretrained_forecast_boundary import CONTEXT_LENGTH, mock_comparison, preflight  # noqa: E402


def make_mock():
    base = datetime(2025, 6, 1, 12, tzinfo=UTC)

    def z(x):
        return x.isoformat().replace("+00:00", "Z")

    rows = []
    # Explicit invented scenarios and predictions; never imply candidate output.
    for i, (quant, real) in enumerate(
        [([-80, 15, 80], -120), ([-100, 20, 100], 110), ([-50, -5, 50], -10), ([-75, 30, 80], -70)]
    ):
        issue = base + timedelta(days=3 * i)
        start = issue + timedelta(days=1)
        end = start + timedelta(days=1)
        # One fixed regular generated chronological series; values
        # shared across overlapping contexts are identical.
        context = []
        for j in range(CONTEXT_LENGTH):
            ce = issue - timedelta(days=CONTEXT_LENGTH - j)
            offset = (ce - base).days
            value = ((offset * 17 + 41) % 151) - 75
            # A previous generated target, when observed before the later
            # issue, must agree with the reused context observation.
            for prior in rows:
                pe = datetime.fromisoformat(prior["target_end_utc"])
                if pe == ce:
                    value = prior["realized_return_bp"]
            context.append({"end_utc": z(ce), "observed_utc": z(ce + timedelta(hours=2)), "return_bp": value})
        ctxhash = hashlib.sha256(
            json.dumps(context, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        rows.append(
            {
                "id": f"MOCK-{i + 1}",
                "issue_utc": z(issue),
                "prediction_recorded_utc": z(issue + timedelta(hours=1)),
                "target_start_utc": z(start),
                "target_end_utc": z(end),
                "label_observed_utc": z(end + timedelta(hours=2)),
                "context": context,
                "context_sha256": ctxhash,
                "mock_quantiles_bp": quant,
                "realized_return_bp": real,
            }
        )
    return (
        json.dumps(
            {
                "schema": "quantai-generated-pretrained-scoring-witness-v1",
                "classification": "generated_mock_not_pretrained_model",
                "freeze_utc": z(base - timedelta(days=1)),
                "report_utc": z(base + timedelta(days=13)),
                "issue_ids": [x["id"] for x in rows],
                "rows": rows,
            },
            sort_keys=True,
            indent=2,
        )
        + "\n"
    ).encode()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--candidate-dir", type=Path)
    mode.add_argument("--mock-input", type=Path)
    mode.add_argument("--make-generated-mock", type=Path)
    p.add_argument("--expected-manifest-sha256")
    a = p.parse_args()
    try:
        if a.candidate_dir:
            if not a.expected_manifest_sha256:
                raise ValueError("independent candidate manifest SHA required")
            print(
                json.dumps(preflight(a.candidate_dir, a.expected_manifest_sha256), indent=2, allow_nan=False)
            )
        elif a.mock_input:
            if a.expected_manifest_sha256:
                raise ValueError("manifest pin applies to local model preflight only")
            print(
                json.dumps(mock_comparison(read_bounded(a.mock_input, 2_000_000)), indent=2, allow_nan=False)
            )
        else:
            if a.expected_manifest_sha256:
                raise ValueError("manifest pin applies to local model preflight only")
            path = _checked_local_path(a.make_generated_mock, exists=False)
            raw = make_mock()
            with path.open("xb") as file:
                file.write(raw)
            print(json.dumps({"generated_mock_sha256": hashlib.sha256(raw).hexdigest()}))
    except (ValueError, ArithmeticError, TypeError, OSError, KeyError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
