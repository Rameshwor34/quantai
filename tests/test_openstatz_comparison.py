import json
import math

import pytest

from quantai.research import openstatz_comparison as c

# Synthetic parser controls, not an independently captured vendor fixture.
SYNTHETIC = b"""
def comp(returns):
    return returns.add(1).prod(axis=0) - 1

def compsum(returns):
    return returns.add(1).cumprod(axis=0) - 1
"""


@pytest.fixture
def generated(tmp_path,monkeypatch):
    public=tmp_path/"source"
    public.mkdir()
    name="openstatz-stats.py.txt"
    (public/name).write_bytes(SYNTHETIC)
    monkeypatch.setattr(c,"PINS",{name:c.paths._sha(SYNTHETIC)})
    j=tmp_path/"journey"
    result=c.journey.create(j)
    return public,j,result["completion_sha256"]


def test_exact_reviewed_expression_control():
    import pandas as pd
    series=pd.Series([.01,-.02,0.,.03])
    comp=c.expression(SYNTHETIC,"comp")
    cumulative=c.expression(SYNTHETIC,"compsum")
    assert c.evaluate(comp,series)==pytest.approx(.019494)
    assert list(c.evaluate(cumulative,series))==pytest.approx([.01,-.0102,-.0102,.019494])


@pytest.mark.parametrize("raw", [
    b"def comp(returns):\n return __import__('os').system('echo unwanted')",
    b"def comp(returns):\n print('unexpected')\n return returns.add(1).prod(axis=0)-1",
    b"def comp(returns):\n return returns.add(1).prod(axis=1)-1",
    b"def comp(returns):\n return returns.add(1).prod(axis=0)-1\ndef comp(returns):\n return 1",
    b"def comp(returns):\n return returns.add(1).cumprod(axis=0)-1",
])
def test_unreviewed_expression_refuses(raw):
    with pytest.raises(ValueError):
        c.expression(raw,"comp")


def test_no_module_or_decorator_evaluation():
    # Module-level statement and decorator deliberately would raise if executed.
    raw=b"raise RuntimeError('module must not run')\n@unknown\n"+SYNTHETIC.lstrip()
    import pandas as pd
    assert c.evaluate(c.expression(raw,"comp"),pd.Series([.01,-.02,0.,.03]))==pytest.approx(.019494)


def test_operand_bounds():
    import pandas as pd
    code=c.expression(SYNTHETIC,"comp")
    for val in ([.01,-.02,0.,.03],pd.Series([.1,.2]),pd.Series([.1,.2,.3,math.nan])):
        with pytest.raises(ValueError):
            c.evaluate(code,val)


def test_synthetic_workflow_report_control(generated,tmp_path):
    a,b=tmp_path/"a",tmp_path/"b"
    result=c.create(*generated,a)
    assert c.create(*generated,b)==result
    assert c.verify(*generated,a,result["comparison_sha256"])["verified"]
    doc=json.loads((a/c.JSON).read_bytes())
    assert len(doc["scope_matrix"])==8 and not any(doc["authorization"].values())
    assert len(doc["cost_sensitivity"])==5 and doc["generated_observations"]==4
    assert doc["missing_nominal_weekdays"]==1
    assert "not established" in doc["scope_matrix"][6]["openstatz"].lower()
    assert not result["full_competitor_executed"]
    assert generated[2].encode() not in (a/c.JSON).read_bytes()
    with pytest.raises(FileExistsError):
        c.create(*generated,a)
    with pytest.raises(ValueError):
        c.verify(*generated,a,"0"*64)
    (a/c.HTML).write_bytes(b"tampered")
    with pytest.raises(ValueError):
        c.verify(*generated,a,result["comparison_sha256"])


def test_changed_public_source_refused_before_execution(generated,tmp_path):
    (generated[0]/"openstatz-stats.py.txt").write_bytes(SYNTHETIC+b"\n")
    target=tmp_path/"never"
    with pytest.raises(ValueError):
        c.create(*generated,target)
    assert not target.exists()


def test_extra_public_inventory_refused(generated):
    (generated[0]/"extra.txt").write_bytes(b"extra")
    with pytest.raises(ValueError):
        c.source_snapshot(generated[0])


def test_source_output_containment(generated):
    with pytest.raises(ValueError):
        c.create(*generated,generated[0]/"never")


def test_wrong_journey_pin_refused(generated,tmp_path):
    with pytest.raises(ValueError):
        c.create(*generated[:2],"0"*64,tmp_path/"never")
