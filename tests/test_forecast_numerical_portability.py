"""Exact generated numerical contract; no claim of actual foreign-runtime tests here."""
import json
from math import nextafter
from pathlib import Path

import pytest

from quantai.research import forecast_numerical_portability as p
from quantai.research.validation_change_control import digest

FIXTURE = Path(__file__).parent/"fixtures/external_forecasts_synthetic.txt"


@pytest.fixture(scope="module")
def observed():
    return p.capture(FIXTURE)


def changed(raw, edit):
    doc=json.loads(raw)
    doc.pop("content_sha256")
    edit(doc)
    return p._seal(doc)


def pair(raw):
    # Unit-test declared counterpart only. Actual distinct Windows and Linux
    # observations are produced independently by the documented CLI.
    win=changed(raw,lambda d:d["runtime"].update({"system":"Windows","machine":"AMD64",
                                                 "python_version":[3,12,10]}))
    lin=changed(raw,lambda d:d["runtime"].update({"system":"Linux","machine":"x86_64",
                                                 "python_version":[3,12,16]}))
    return win,lin


def review(a,b):
    return p.compare(a,digest(a),b,digest(b))


def test_actual_runtime_capture_and_frozen_oracle(observed):
    doc=json.loads(observed)
    assert doc["status"]=="exact_numerical_contract_passed"
    assert doc["oracle_sha256"]==doc["observed_normal_sha256"]==doc["observed_low_precision_context_sha256"]==p.ORACLE
    assert doc["probability_count"]==104 and doc["label_case_count"]==208
    assert [v["observed_sha256"] for v in doc["native_variants"]]==list(p.NATIVE.values())
    assert doc["oracle_mismatch_count"]==doc["ambient_mismatch_count"]==0
    assert not any(doc["assertions"].values())
    assert p.capture(FIXTURE)==observed


def test_distinct_declared_runtime_and_order_stable(observed):
    a,b=pair(observed)
    raw=review(a,b)
    assert raw==review(b,a)
    doc=json.loads(raw)
    assert doc["status"]=="exact_declared_cross_platform_match"
    assert not any(doc["assertions"].values())
    assert doc["native_variant_count"]==5 and doc["label_case_count"]==208
    assert [x["runtime"]["system"] for x in doc["observations"]]==["Windows","Linux"]
    with pytest.raises(ValueError):
        review(a,a)


@pytest.mark.parametrize("key,val", [
    ("producer_source_sha256","0"*64),("fixture_sha256","0"*64),("oracle_sha256","0"*64),
    ("observed_normal_sha256","0"*64),("observed_low_precision_context_sha256","0"*64),
    ("oracle_mismatch_count",1),("ambient_mismatch_count",1),("label_case_count",207),
    ("probability_count",True),("status","exact_numerical_contract_failed"),
])
def test_resealed_nonmatching_observations_refuse(observed,key,val):
    a,b=pair(observed)
    altered=changed(b,lambda d:d.update({key:val}))
    with pytest.raises(ValueError):
        review(a,altered)


@pytest.mark.parametrize("mutate", [
    lambda d:d["runtime"].update({"python_version":[3,13,0]}),
    lambda d:d["runtime"].update({"float_mant_dig":52}),
    lambda d:d["runtime"].update({"machine":"arm64"}),
    lambda d:d["native_variants"][0].update({"block_length":True}),
    lambda d:d["native_variants"][1].update({"observed_sha256":"0"*64}),
    lambda d:d["assertions"].update({"runtime_identity_authenticated":True}),
])
def test_resealed_scope_or_native_pin_refuse(observed,mutate):
    a,b=pair(observed)
    altered=changed(b,mutate)
    with pytest.raises(ValueError):
        review(a,altered)


def test_expected_oracle_includes_extremes_and_binary_regression():
    rows=p.expected_rows()
    assert any(r["p"]==nextafter(0,1).hex() and r["clipped"] for r in rows)
    assert any(r["p"]==nextafter(1,0).hex() and r["clipped"] for r in rows)
    expected=next(r for r in rows if r["p"]==0.45.hex() and r["label"]==0)
    assert expected["log_loss"]=="0x1.3217b0fd2b117p-1"


def test_ulp_mutation_fails_capture_and_review(monkeypatch,observed):
    original=p.forecast._loss
    def wrong(v,y):
        b,loss,c=original(v,y)
        if v==0.45 and y==0:
            loss=nextafter(loss,0)
        return b,loss,c
    monkeypatch.setattr(p.forecast,"_loss",wrong)
    raw=p.capture(FIXTURE)
    assert json.loads(raw)["status"]=="exact_numerical_contract_failed"
    assert json.loads(raw)["oracle_mismatch_count"]==1
    a,_=pair(observed)
    altered=changed(raw,lambda d:d["runtime"].update({"system":"Linux","machine":"x86_64"}))
    with pytest.raises(ValueError):
        review(a,altered)


def test_untrusted_pin_and_no_overwrite(observed,tmp_path):
    a,b=pair(observed)
    with pytest.raises(ValueError):
        p.compare(a,"0"*64,b,digest(b))
    left,right,out=(tmp_path/name for name in ("left.json","right.json","review.json"))
    p.persist(left,a)
    p.persist(right,b)
    raw=p.compare_paths(left,digest(a),right,digest(b))
    p.persist(out,raw)
    assert out.read_bytes()==raw
    with pytest.raises((OSError,ValueError)):
        p.persist(out,raw)


def test_fixture_pin_refused_before_arithmetic(monkeypatch,tmp_path):
    fake=tmp_path/"bad.txt"
    fake.write_bytes(FIXTURE.read_bytes()+b"x")
    def forbidden(*a):
        pytest.fail("wrong source fixture must not execute oracle")
    monkeypatch.setattr(p,"_basis",forbidden)
    with pytest.raises(ValueError):
        p.capture(fake)
