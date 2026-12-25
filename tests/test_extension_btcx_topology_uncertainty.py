import itertools
from fractions import Fraction

import pytest

from quantai.btcx.topology_uncertainty import (
    audit,
    degree,
    enumerate_graphs,
    generated_fixture,
    membership,
    predict,
    run_generated_campaign,
    swap_set,
)


def test_swap_degree_and_invalid_edges():
    h,t,e,c,_,_,_=generated_fixture(3)
    a,b=swap_set(h,t,e,c[0])
    assert degree(h,t,(set(e)-a)|b)==degree(h,t,e)
    for invalid in (((0,10),(0,17)),((0,10),(1,10)),((0,10),(99,13))):
        with pytest.raises(ValueError):
            swap_set(h,t,e,invalid)


def test_exhaustive_subset_oracle_and_budget_nesting():
    h,t,e,c,_,_,_=generated_fixture(3)
    base=frozenset(e)
    last=set()
    for budget in range(4):
        graphs,attempts,admissible=enumerate_graphs(h,t,e,c,budget)
        expected={base}
        count=1
        for size in range(1,budget+1):
            for combo in itertools.combinations(c,size):
                removed=[edge for s in combo for edge in s]
                added=[(s[0][0],s[1][1]) for s in combo]+[(s[1][0],s[0][1]) for s in combo]
                if len(set(removed))==len(removed) and len(set(added))==len(added):
                    expected.add(frozenset((base-set(removed))|set(added)))
                    count+=1
        assert set(graphs)==expected and admissible==count
        assert attempts>=admissible and last<=set(graphs)
        assert all(degree(h,t,g)==degree(h,t,e) for g in graphs)
        last=set(graphs)
    with pytest.raises(ValueError):
        enumerate_graphs(h,t,e,c+(c[0],),2)


def test_predict_order_and_unchanged_unaffected_nodes():
    h,t,e,c,hist,local,_=generated_fixture(3)
    a=predict(h,t,e,hist,local)
    assert a==predict(h[::-1],t[::-1],e[::-1],hist,local)
    removed,added=swap_set(h,t,e,c[0])
    b=predict(h,t,(set(e)-removed)|added,hist,local)
    affected={x[1] for x in added}
    assert all(a[i]==b[i] for i in t if i not in affected)
    with pytest.raises(ValueError):
        predict(h,t,e,{**hist,t[0]:1},local)


def test_exact_tie_membership():
    p={1:Fraction(9,10),2:Fraction(1,2),3:Fraction(1,2),4:Fraction(1,5)}
    assert membership(p,2)=={1:Fraction(1),2:Fraction(1,2),3:Fraction(1,2),4:Fraction(0)}
    with pytest.raises(ValueError):
        membership(p,0)


def test_exact_joint_vs_independent_relaxation():
    h,t,e,c,hist,local,y=generated_fixture(3)
    r=audit(h,t,e,c,1,hist,local,y,3)
    all_graphs,_,_=enumerate_graphs(h,t,e,c,1)
    ps=[predict(h,t,g,hist,local) for g in all_graphs]
    briers=[sum((p[i]-y[i])**2 for i in t)/len(t) for p in ps]
    yields=[sum(m[i]*y[i] for i in t) for m in (membership(p,3) for p in ps)]
    assert r["exact_brier_bounds"]==(min(briers),max(briers))
    assert r["exact_yield_bounds"]==(min(yields),max(yields))
    assert r["independent_brier_relaxation"][1]>r["exact_brier_bounds"][1]
    assert r["exact_yield_bounds"][0]>=r["independent_yield_relaxation"][0]
    for i in t:
        lo=min(1+sum(p[j]>p[i] for j in t) for p in ps)
        hi=max(sum(p[j]>=p[i] for j in t) for p in ps)
        assert r["exact_node_bounds_internal"]["rank"][i]==(lo,hi)


def test_campaign_no_node_rows_and_monotone_budget():
    d=run_generated_campaign()
    assert d==run_generated_campaign()
    assert len(d["records"])==3
    for row in d["records"]:
        assert len(row["budgets"])==4
        assert row["budgets"][0]["unique_graphs"]==1
        assert row["budgets"][0]["expected_membership_half_l1_bounds"][1]["exact"]=="0"
        assert all("exact_node_bounds_internal" not in b for b in row["budgets"])
        assert row["budgets"][-1]["unique_graphs"]>1
