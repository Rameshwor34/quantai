"""Regression: time-only reviews must include every observation at their clock."""
from __future__ import annotations

import hashlib
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from quantai.paper_replace_lineage.model import load_fixture as load_lineage
from quantai.paper_replace_lineage.model import parse_fixture as parse_lineage
from quantai.paper_replace_lineage.review import study as lineage_study
from quantai.paper_session_tif_evidence.model import load_fixture as load_session
from quantai.paper_session_tif_evidence.model import parse_fixture as parse_session
from quantai.paper_session_tif_evidence.review import study as session_study
from quantai.quote_stream.model import canonical, strict_json

F=Path(__file__).resolve().parents[1]/"scripts/fixtures"
CASES=(
    ("paper_session_tif_evidence",parse_session,load_session,session_study,20),
    ("paper_replace_lineage",parse_lineage,load_lineage,lineage_study,4),
)


def fixture(name):
    return strict_json((F/(name+"_split_clock_adverse.json")).read_bytes())


def pin(d):
    return hashlib.sha256(canonical(d)+b"\n").hexdigest()


@pytest.mark.parametrize("name,parse,load,study,cut",CASES)
def test_actual_same_clock_omission_is_rejected(name,parse,load,study,cut):
    d=fixture(name)
    assert d["reviews"][0]["through_ordinal"]==cut
    with pytest.raises(ValueError,match="review cut"):
        parse(d)
    with pytest.raises(ValueError,match="review cut"):
        load(F/(name+"_split_clock_adverse.json"),pin(d))
    with pytest.raises(ValueError,match="review cut"):
        study(d,pin(d))


@pytest.mark.parametrize("name,parse,load,study,cut",CASES)
def test_whole_clock_includes_the_previously_omitted_state_change(name,parse,load,study,cut):
    d=fixture(name)
    d["reviews"][0]["through_ordinal"]=cut+1
    w=study(d,pin(d))["windows"][0]
    if name=="paper_session_tif_evidence":
        g=next(r for r in w["orders"] if r["tif"]=="GTC")
        assert g["conditional_observed_order_state"]=="explicit_terminal"
        assert g["outstanding_or_unknown_units"]==0
        assert g["explicit_terminal_residual_units"]==2
    else:
        assert w["roots"][0]["conditional_lineage_summary"]=={
            "filled_units":5,"active_units":5,"awaiting_successor_units":0,"closed_unfilled_units":0}
        assert w["roots"][0]["stale_pending_replace_intent_count"]==1


@pytest.mark.parametrize("name,parse,load,study,cut",CASES)
def test_partial_coverage_does_not_permit_hiding_observed_row(name,parse,load,study,cut):
    d=fixture(name)
    d["reviews"][0]["coverage"]="partial_generated_scope"
    with pytest.raises(ValueError,match="review cut"):
        parse(d)


@pytest.mark.parametrize("name,parse,load,study,cut",CASES)
def test_equal_clock_different_precision_rejected_but_one_nanosecond_before_allowed(name,parse,load,study,cut):
    d=fixture(name)
    at=d["reviews"][0]["at"]
    d["reviews"][0]["at"]=at[:-1]+".000000000Z"
    with pytest.raises(ValueError,match="review cut"):
        parse(d)
    prior=datetime.fromisoformat(at.replace("Z","+00:00"))-timedelta(seconds=1)
    d["reviews"][0]["at"]=prior.strftime("%Y-%m-%dT%H:%M:%S")+".999999999Z"
    assert parse(d) is d
    w=study(d,pin(d))["windows"][0]
    assert w["through_ordinal"]==cut
