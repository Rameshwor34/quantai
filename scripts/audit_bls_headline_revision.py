"""Local comparison of public-domain archived CPI headline and revised capture."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from quantai.paper.journal import read_bounded
from quantai.quote_stream.model import strict_json
from quantai.research.bls_headline_revision import review_headline_releases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-transcription", required=True, type=Path)
    parser.add_argument("--expected-transcription-sha256", required=True)
    parser.add_argument("--bls-source-dir", required=True, type=Path)
    args = parser.parse_args()
    try:
        raw = read_bounded(args.release_transcription, 64 * 1024)
        pin = hashlib.sha256(raw).hexdigest()
        if pin != args.expected_transcription_sha256:
            raise ValueError("release transcription digest mismatch")
        result = review_headline_releases(strict_json(raw, maximum=64 * 1024), args.bls_source_dir)
        result["manual_release_transcription_sha256"] = pin
        print(json.dumps(result, allow_nan=False, indent=2))
    except (ValueError, TypeError, ArithmeticError, OSError, KeyError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
