"""Development-anchored precision sensitivity for matched CPI archive proxies.

No estimated confidence interval, economic margin, or prospective skill claim.
"""
from __future__ import annotations

import hashlib
import json
import math
from fractions import Fraction
from statistics import NormalDist

from quantai.research import bls_release_gap_surprise
from quantai.validate.equivalence_calibration import finite_mean_variance

DEV_BODY = "3c251b7e07e8a1258221ebd9d977ff75175daeee45a81830db06ae3b6ba72361"
MONTHS = tuple(f"{y}-{m:02}" for y, first, last in ((2024, 4, 12), (2025, 1, 9))
               for m in range(first, last + 1))
CAP = 360
Z = NormalDist().inv_cdf(0.975)


def half_width(n: int, sigma: float, phi: float) -> float:
    """Conditional normal half-width with known stationary marginal SD."""
    if not math.isfinite(sigma) or sigma <= 0:
        raise ValueError("positive finite marginal SD needed")
    return Z * sigma * math.sqrt(finite_mean_variance(n, phi))


def minimum_n(sigma: float, phi: float, target: float) -> int | None:
    """Minimum consecutive supported months within the declared design cap."""
    if phi not in (0, .25, .5, .75) or target not in (5, 10):
        raise ValueError("scenario outside declared grid")
    # Exhaustive scan leaves no assumption about numerical monotonicity.
    return next((n for n in range(2, CAP + 1) if half_width(n, sigma, phi) <= target), None)


def audit(raw24: bytes, raw25: bytes) -> dict:
    source = bls_release_gap_surprise.audit(raw24, raw25)
    if source["body_sha256"] != DEV_BODY:
        raise ValueError("development result pin mismatch")
    pairs = [r for r in source["rows"] if r["common_support"]]
    if tuple(r["month"] for r in pairs) != MONTHS:
        raise ValueError("fixed contiguous development support required")
    differences = [abs(Fraction(r["trailing_three_actual_minus_proxy_bp"]))
                   - abs(Fraction(r["persistence_actual_minus_proxy_bp"])) for r in pairs]
    n = len(differences)
    mean = sum(differences) / n
    centered = [x - mean for x in differences]
    ss = sum(x * x for x in centered)
    if ss <= 0:
        raise ValueError("nonzero development variance required")
    variance = ss / (n - 1)
    sd = math.sqrt(variance)
    lag1 = sum(x * y for x, y in zip(centered[:-1], centered[1:], strict=True)) / ss
    scenarios = []
    for multiplier in (.75, 1., 1.5):
        sigma = sd * multiplier
        for phi in (0., .25, .5, .75):
            for target in (5, 10):
                required = minimum_n(sigma, phi, target)
                scenarios.append({
                    "sd_multiplier": multiplier, "assumed_marginal_sd_bp": sigma,
                    "assumed_ar1_phi": phi, "illustrative_half_width_target_bp": target,
                    "minimum_supported_contiguous_months": required,
                    "calendar_years_if_every_month_supported": None if required is None else required / 12,
                    "half_width_at_required_n_bp": None if required is None else half_width(required, sigma, phi),
                    "half_width_at_cap_bp": half_width(CAP, sigma, phi),
                    "status": "within_cap" if required is not None else "exceeds_cap",
                })
    body = {
        "schema": "quantai-bls-proxy-precision-sensitivity-v1",
        "development_body_sha256": DEV_BODY, "source_transcription_pins": source["source_transcription_pins"],
        "estimand": "mean matched absolute headline error difference trailing-three minus persistence, bp",
        "development_months": list(MONTHS), "development_differences_bp": [str(x) for x in differences],
        "development_count": n, "development_mean_bp": str(mean),
        "development_sample_variance_bp2": str(variance), "development_sample_sd_bp": sd,
        "development_descriptive_lag1_autocorrelation": str(lag1),
        "lag1_reliable_covariance_estimate": False,
        "model": "stationary Gaussian AR(1), hypothetical known marginal SD, finite mean variance; sensitivity only",
        "normal_two_sided_level": .95, "cap_supported_months": CAP, "scenarios": scenarios,
        "targets": "5bp and 10bp illustrate half/one display increment; not economic equivalence margins",
        "historical_receipt_verified": False, "prospective_sample_adequacy_established": False,
        "realized_confidence_interval_established": False, "economic_effect_size_established": False,
        "frozen_dec2026_plan_modified": False,
    }
    return {**body, "body_sha256": hashlib.sha256(json.dumps(body, sort_keys=True,
            separators=(",", ":")).encode()).hexdigest()}
