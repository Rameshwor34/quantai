"""Independent precision oracles for the fixed actual BLS development errors."""
import math
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.research import bls_proxy_precision as m

FIX = Path(__file__).resolve().parents[1] / "scripts/fixtures"
RAW24 = (FIX / "bls_cpi_u_release_2024.public.json").read_bytes()
RAW25 = (FIX / "bls_cpi_u_release_2025.public.json").read_bytes()


def test_actual_development_anchor():
    r = m.audit(RAW24, RAW25)
    oracle = [Fraction(x, 3) for x in (-10,20,70,-50,50,30,0,0,20,30,-30,50,-90,-30,10,-30,0,-30)]
    assert r["development_differences_bp"] == list(map(str, oracle))
    assert r["development_mean_bp"] == "5/27"
    assert r["development_sample_variance_bp2"] == "242050/1377"
    assert not r["realized_confidence_interval_established"]
    assert not r["prospective_sample_adequacy_established"]
    assert not r["economic_effect_size_established"]
    assert not r["frozen_dec2026_plan_modified"]


def test_full_grid_independent_covariance_and_minimality():
    r = m.audit(RAW24, RAW25)
    scenarios = r["scenarios"]
    assert len(scenarios) == 24
    for cell in scenarios:
        sigma = cell["assumed_marginal_sd_bp"]
        phi = cell["assumed_ar1_phi"]
        target = cell["illustrative_half_width_target_bp"]
        n = cell["minimum_supported_contiguous_months"]
        def oracle(k, sigma=sigma, phi=phi):
            return 1.959963984540054 * sigma * math.sqrt(
                sum(phi ** abs(i-j) for i in range(k) for j in range(k))) / k
        assert cell["half_width_at_cap_bp"] == pytest.approx(oracle(360))
        if n is None:
            assert oracle(360) > target
        else:
            assert oracle(n) <= target
            assert oracle(n-1) > target or n == 2
            assert cell["half_width_at_required_n_bp"] == pytest.approx(oracle(n))


def test_reject_mutation_and_undeclared_scenarios():
    with pytest.raises(ValueError, match="pin"):
        m.audit(RAW24+b" ", RAW25)
    with pytest.raises(ValueError):
        m.minimum_n(1, .9, 5)
    with pytest.raises(ValueError):
        m.half_width(5, 0, .25)


def test_conditional_dependence_ranges():
    cells = m.audit(RAW24, RAW25)["scenarios"]
    expected = [16,4,25,6,45,10,103,23,28,7,45,11,80,19,186,44,61,16,101,25,181,45,None,103]
    assert [x["minimum_supported_contiguous_months"] for x in cells] == expected
    assert sum(x["status"] == "exceeds_cap" for x in cells) == 1
