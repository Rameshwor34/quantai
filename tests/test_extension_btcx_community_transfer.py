import numpy as np
import pytest

from quantai.btcx.community_transfer import (
    generate,
    metrics,
    predict,
    run_generated_campaign,
    topology,
    validate_topology,
)


def test_fixed_matched_sets_and_historical_labels():
    f = generate(11)
    assert len(f["warm"]) == len(f["cold"]) == len(f["test"]) == 36
    assert not set(f["warm"]) & set(f["cold"])
    assert not set(f["warm"]+f["cold"]) & set(f["test"])
    assert all(f["labels"]["stable"][i] == f["labels"]["reversed"][i]
               for i in f["warm"]+f["cold"])
    assert {f["groups"][i] for i in f["cold"]}.isdisjoint(f["groups"][i] for i in f["test"])


def test_hidden_label_mutation_and_order_invariance():
    f = generate(37)
    y = f["labels"]["stable"]
    hist = {i:y[i] for i in f["warm"]}
    args = f["nodes"],f["clock"],topology(),hist,f["local"]["stable"],f["test"]
    a = predict(*args)
    for i in f["test"]:
        y[i] = 1-y[i]
    b = predict(f["nodes"][::-1],f["clock"],topology()[::-1],
                {i:y[i] for i in reversed(f["warm"])},f["local"]["stable"],f["test"][::-1])
    assert a == b
    with pytest.raises(ValueError):
        predict(f["nodes"],f["clock"],topology(),{**hist,f["test"][0]:1},
                f["local"]["stable"],f["test"])


def test_degree_preserving_control_and_fallback():
    f = generate(11)
    a = validate_topology(f["nodes"],f["clock"],topology())
    b = validate_topology(f["nodes"],f["clock"],topology(True))
    assert all(len(a[i]) == len(b[i]) == 6 for i in a)
    assert all(a[i] != b[i] for i in a)
    p = predict(f["nodes"],f["clock"],topology(),
                {i:f["labels"]["stable"][i] for i in f["cold"]},f["local"]["stable"],f["test"])
    assert all(v["neighbor_support"] == 0 and v["neighbor"] == .5 for v in p.values())


def test_topology_rejects_future_and_duplicate():
    f = generate(11)
    e = topology()
    for bad in (e+[e[0]],e+[(6,18)],e+[(999,6)]):
        with pytest.raises(ValueError):
            validate_topology(f["nodes"],f["clock"],bad)


def test_tie_ap_and_no_positive_undefined():
    assert metrics([1,0,1,0],[.5]*4)["average_precision"] == .5
    assert metrics([0,0],[.1,.2])["average_precision"] is None
    assert metrics([1,1],[.1,.2])["average_precision"] == 1
    with pytest.raises(ValueError):
        metrics([0,1],[.1,np.nan])


def test_campaign_reproducible_and_matched():
    d = run_generated_campaign()
    assert d == run_generated_campaign()
    assert d["degree_parity_all_seeds"]
    assert len(d["records"]) == 4
    for row in d["records"]:
        cond = row["conditions"]
        assert len({r["test_set_sha256"] for r in cond.values()}) == 1
        assert {r["train_count"] for r in cond.values()} == {36}
        for regime in ("stable","reversed"):
            a = [r["metrics"]["local"] for key,r in cond.items() if key.startswith(regime)]
            assert all(x == a[0] for x in a)
    s = d["summary"]
    assert s["stable/warm/aligned"]["mean_blend_minus_local_brier"] < 0
    assert s["reversed/warm/aligned"]["mean_blend_minus_local_brier"] > 0
    assert s["stable/warm/cyclic_placebo"]["mean_blend_minus_local_brier"] > 0
