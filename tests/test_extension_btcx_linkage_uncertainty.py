from fractions import Fraction

import pytest

from quantai.btcx.linkage_uncertainty import (
    audit,
    enumerate_matchings,
    generated_fixture,
    metrics,
    run_generated_campaign,
)


def test_exact_match_counts_group_ambiguity_and_impossible():
    s,r,c,_,_=generated_fixture()
    for name,count in (("unique",1),("pair_ambiguity",16),("group_ambiguity",576)):
        keys,matches=enumerate_matchings(s,r,c[name])
        assert len(matches)==count
        assert all(set(m)==set(r) for m in matches)
        assert all(s[i]==r[j][0] for m in matches for i,j in zip(keys,m))
    with pytest.raises(ValueError,match="no feasible"):
        enumerate_matchings(s,r,c["hall_impossible"])


def test_candidates_validation_and_order_invariance():
    s,r,c,_,_=generated_fixture()
    opts=c["pair_ambiguity"]
    a=enumerate_matchings(s,r,opts)
    b=enumerate_matchings(dict(reversed(list(s.items()))),dict(reversed(list(r.items()))),
                          {i:tuple(reversed(links)) for i,links in reversed(list(opts.items()))})
    assert a==b
    for links in ((20,20),(24,),(),(100,)):
        with pytest.raises(ValueError):
            enumerate_matchings(s,r,{**opts,0:links})


def test_exact_tie_metrics():
    y=(1,0,1,0)
    p=(Fraction(1,2),)*4
    m=metrics(y,p,1)
    assert m["ap"]==Fraction(1,2)
    assert m["expected_yield"]==Fraction(1,2)
    assert m["brier"]==Fraction(1,4)
    assert m["tp"]==m["fp"]==2
    assert metrics((0,0),(Fraction(1,2),)*2,1)["ap"] is None


def test_group_support_relaxation():
    s,r,c,a,b=generated_fixture()
    d=audit(s,r,c["pair_ambiguity"],a,b,3)
    assert d["positive_records"]==4
    assert d["group_positive_support"]==[(4,2),(4,2)]
    assert d["feasible_distinct_label_vectors"]==16
    assert d["relaxed_distinct_label_vectors"]==36
    assert d["forced_labels"]==0
    assert d["score_a_bounds"]["brier"][0]==d["score_a_bounds"]["brier"][1]
    rel=d["group_support_relaxation"]["score_a"]["brier"]
    assert rel[0]<rel[1]


def test_paired_model_order_reversal_fixed_prevalence():
    s,r,c,a,b=generated_fixture()
    d=audit(s,r,c["group_ambiguity"],a,b,3)
    assert d["brier_order_reversal_possible"] and d["ap_order_reversal_possible"]
    p=d["paired_a_minus_b_bounds"]["brier"]
    i=d["independent_model_contrast_relaxation"]["brier"]
    assert i[0]<p[0]<p[1]<i[1]
    assert d["forced_links"]==0 and d["possible_links"]==32


def test_campaign_exact_permutation_parity_and_status():
    d=run_generated_campaign()
    for n in ("unique","pair_ambiguity","group_ambiguity"):
        assert d["reports"][n]["matching_parity"]
        assert d["reports"][n]["brute_permutations_checked"]==40320
    assert d["reports"]["hall_impossible"]["status"]=="infeasible"
    assert d["reports"]["unique"]["forced_links"]==8
