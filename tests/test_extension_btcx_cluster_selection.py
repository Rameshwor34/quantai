import numpy as np
import pytest

from quantai.btcx.cluster_selection import (
    components,
    design_truth,
    exact_witness,
    inclusion,
    mask_probability,
    run_generated_campaign,
    sample_estimate,
)


def test_components_deterministic_isolates_and_validation():
    assert components([9, 1, 8, 3], [(9, 8)]).tolist() == [2, 0, 2, 1]
    assert components([9, 1, 8, 3], [(8, 9)]).tolist() == [2, 0, 2, 1]
    for edges in ([(9, 8), (8, 9)], [(1, 1)], [(9, 99)]):
        with pytest.raises(ValueError):
            components([9, 1, 8, 3], edges)


def test_inclusion_and_positivity():
    p, j = inclusion([0, 0, 1], [.5, .8], [.4, .8, .5])
    np.testing.assert_allclose(p, [.2, .4, .4])
    assert j[0, 1] == pytest.approx(.16)
    assert j[0, 2] == pytest.approx(.08)
    for q, r in (([0], [.4, .4]), ([.1], [.001, .001]), ([1.1], [.4, .4])):
        with pytest.raises(ValueError):
            inclusion([0, 0], q, r)


def test_unrevealed_component_empty_mass_and_independent_case():
    assert mask_probability([False, False], [0, 0], [.5], [.4, .6]) == pytest.approx(.62)
    p, j = inclusion([0, 0], [1.], [.4, .6])
    z = np.array([[.6], [-.7]])
    _, v, iid = design_truth(z, p, j)
    np.testing.assert_allclose(v, iid)


def test_empty_and_negative_variance_preserved():
    p, j = inclusion([0, 0], [.2], [.8, .8])
    a, v = sample_estimate(np.empty((0, 1)), p, j, [False, False])
    assert a.tolist() == v.tolist() == [0.]
    # Oppositely signed contributions can cancel, but variance remains unbiased over masks.
    a, v = sample_estimate([[1.], [-1.]], p, j, [True, True])
    assert a[0] == 0
    assert v[0] > 0
    p, j = inclusion([0, 0], [.2], [1., 1.])
    a, v = sample_estimate([[1.], [-1.]], p, j, [True, True])
    assert a[0] == pytest.approx(0)
    assert v[0] == pytest.approx(0)
    # General HT joint design can yield negative variance estimates for positive pair covariance
    # only if signed contributions and diagonal terms permit it; retain signed output.
    p = np.array([.6, .6])
    j = np.array([[.6,.2],[.2,.6]])
    _, v = sample_estimate([[1.], [1.]], p, j, [True, True])
    assert v[0] < 0


def test_exact_all_masks():
    report = exact_witness()
    assert report["masks"] == 128
    assert max(report["absolute_errors"].values()) < 1e-12


def test_repeated_matched_marginals_dependence():
    report = run_generated_campaign(20)
    clustered, independent = report["repeated"]["clustered"][0], report["repeated"]["independent"][0]
    np.testing.assert_allclose(clustered["iid_variance"], independent["iid_variance"])
    assert clustered["exact_variance"][0] > independent["exact_variance"][0]
    assert report == run_generated_campaign(20)
    with pytest.raises(ValueError):
        run_generated_campaign(1)
