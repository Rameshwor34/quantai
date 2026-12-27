"""Private, installed-package finance operator entrypoint.

Require explicit kind and source pin; no dynamic imports from user input, network,
execution or external authorization. Each model keeps its own financial semantics.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

KINDS = {
    "horizon-risk": "Multi-horizon loss, historical/EWMA tail diagnostics and censored drawdown",
    "factor-stress": "Signed exposure, coupled stress, reverse-stress and liquidity proxy",
    "liability-gap": "Dated conditional liability funding and duration gap",
    "option-chain": "Stipulated finite-grid European call quote feasibility",
    "cross-market-fund": "Stipulated fund NAV/market distributions, currency and ADR economics",
    "perpetual-economics": "Fictional fixed-position linear perpetual funding and collateral stress",
}
MAX_INPUT_BYTES = 5 * 1024 * 1024
_DIGEST = re.compile(r"[a-f0-9]{64}\Z")


def run_finance_review(kind: str, path: Path, expected_sha256: str) -> dict:
    from quantai.paper.journal import read_bounded
    from quantai.quote_stream.model import canonical, strict_json

    if kind not in KINDS or type(expected_sha256) is not str or not _DIGEST.fullmatch(expected_sha256):
        raise ValueError("explicit reviewed finance operation and exact SHA-256 required")
    raw = read_bounded(path, MAX_INPUT_BYTES)
    digest = hashlib.sha256(raw).hexdigest()
    if digest != expected_sha256:
        raise ValueError("local financial input pin mismatch")
    payload = strict_json(raw, maximum=MAX_INPUT_BYTES)
    if kind == "horizon-risk":
        from quantai.portfolio.horizon_audit import audit_horizon_risk

        result = audit_horizon_risk(payload)
    elif kind == "factor-stress":
        from quantai.portfolio.factor_stress_audit import audit_factor_stress

        result = audit_factor_stress(payload)
    elif kind == "liability-gap":
        from quantai.research.liability_gap_audit import audit_liability_gap

        result = audit_liability_gap(payload)
    elif kind == "option-chain":
        from quantai.research.option_chain_calibration import chain_report

        result = chain_report(payload)
    elif kind == "cross-market-fund":
        from quantai.research.cross_market_fund_economics import cross_market_report

        result = cross_market_report(payload)
    else:
        from quantai.research.crypto_perpetual_economics import review_economics

        result = review_economics(payload)
    if not isinstance(result, dict):
        raise ValueError("native financial model did not return a report")
    # Canonical serialization is local evidence binding, not source rights or authentication.
    return {"schema": "quantai-private-finance-review-v1", "operation": kind, "input_sha256": digest,
            "native_report_sha256": hashlib.sha256(canonical(result)).hexdigest(),
            "external_release_authorized": False, "commercial_clearance": False, "execution_authorized": False,
            "native_report": result,
            "note": "Private local output; native model scope and withheld values remain authoritative."}
