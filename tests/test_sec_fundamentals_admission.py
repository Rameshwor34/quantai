"""Generated SEC metadata/period/availability contracts; no actual data."""
import hashlib
import json
from datetime import date
from decimal import Decimal

import pytest

from quantai.research import sec_fundamentals_admission as m


def fixture():
    a=m.generated_fixture()
    mm=m.manifest(a["manifest.json"])
    c=m.exact_json(a["concept.json"])
    s=m.exact_json(a["submissions.json"])
    return mm,c,s


def test_generated_classification_explicit():
    mm,c,s=fixture()
    assert mm["classification"]=="generated_fixture"
    facts,other=m.facts(c,mm)
    sub,older=m.submissions(s,mm)
    assert len(facts)==4 and other==1 and len(sub)==3 and older==1


@pytest.mark.parametrize("bad",[b'{"a":1,"a":2}',b'{"a":NaN}',b'{"a":Infinity}',
    b'{"a":-Infinity}',b'['*30+b'0'+b']'*30])
def test_bad_json_rejected(bad):
    with pytest.raises(ValueError):
        m.exact_json(bad)


@pytest.mark.parametrize("bad",["2024-01-01T00:00:00","2024-01-01T00:00:00-05:00","2024-01-01","2024-01-01T00:00:00+01:00"])
def test_no_naive_or_wrong_clock(bad):
    with pytest.raises(ValueError):
        m.instant(bad)


def test_filing_date_vs_acceptance_proxy():
    accepted=m.instant("2024-03-01T20:00:00Z")
    assert m.eligible_time(date(2024,3,4),accepted)==m.instant("2024-03-05T05:00:00Z")
    assert m.eligible_time(date(2024,3,1),accepted)==m.instant("2024-03-02T20:00:00Z")


def test_daylight_saving_file_date():
    accepted=m.instant("2024-07-01T13:00:00Z")
    assert m.eligible_time(date(2024,7,2),accepted)==m.instant("2024-07-03T04:00:00Z")


@pytest.mark.parametrize("bad",[True,0,-1,"AB","00000000000"])
def test_bad_cik(bad):
    with pytest.raises(ValueError):
        m.cik(bad)


def test_accession_prefix_not_issuer_cik():
    mm,c,s=fixture()
    sub,_=m.submissions(s,mm)
    assert any(not a.startswith(mm["cik"]) for a in sub)
    assert m.cik(c["cik"])==mm["cik"]


def test_strict_prior_and_revision_selection():
    mm,c,s=fixture()
    facts,_=m.facts(c,mm)
    sub,_=m.submissions(s,mm)
    q=[m.evaluate(facts,sub,mm,x) for x in mm["queries"]]
    assert q[0]["state"]=="no_eligible_fact"
    assert q[1]["counts"]["eligible"]==1
    assert q[2]["counts"]["eligible"]==2 and q[2]["eligible_amendments"]==1
    assert q[3]["state"]=="no_eligible_fact" and q[3]["counts"]["capture_not_strictly_prior"]==2
    assert q[4]["counts"]["eligible"]==3
    assert all(x["counts"]["no_recent_accession_match"]==1 for x in q)
    assert q[1]["selected_fact_commitment"]!=q[2]["selected_fact_commitment"]!=q[4]["selected_fact_commitment"]


def test_equal_cutoff_withholds():
    mm,c,s=fixture()
    facts,_=m.facts(c,mm)
    sub,_=m.submissions(s,mm)
    q=dict(mm["queries"][1],cutoff_utc="2024-02-02T20:00:00Z")
    assert m.evaluate(facts,sub,mm,q)["state"]=="no_eligible_fact"


def test_equal_capture_withholds():
    mm,c,s=fixture()
    facts,_=m.facts(c,mm)
    sub,_=m.submissions(s,mm)
    q=dict(mm["queries"][-1],cutoff_utc="2025-02-02T00:00:00Z")
    assert m.evaluate(facts,sub,mm,q)["counts"]["capture_not_strictly_prior"]==2


def test_latest_same_time_conflict_withheld():
    mm,c,s=fixture()
    facts,_=m.facts(c,mm)
    sub,_=m.submissions(s,mm)
    d,a,form=sub[facts[0]["accn"]]
    sub["0000000001-24-000009"]=(d,a,form)
    facts.append(dict(facts[0],accn="0000000001-24-000009",value="101"))
    q=m.evaluate(facts,sub,mm,mm["queries"][1])
    assert q["state"]=="ambiguous_latest_accepted_fact"
    assert q["selected_fact_commitment"] is None


def test_conflicting_duplicate_native_fact_rejected():
    mm,c,_=fixture()
    c["units"]["USD"].append(dict(c["units"]["USD"][0],val=101))
    with pytest.raises(ValueError,match="conflicting"):
        m.facts(c,mm)


def test_exact_duplicate_collapsed():
    mm,c,_=fixture()
    c["units"]["USD"].append(dict(c["units"]["USD"][0]))
    assert len(m.facts(c,mm)[0])==4


def test_conflicting_join_excluded():
    mm,c,s=fixture()
    facts,_=m.facts(c,mm)
    s["filings"]["recent"]["form"][0]="10-Q"
    sub,_=m.submissions(s,mm)
    q=m.evaluate(facts,sub,mm,mm["queries"][1])
    assert q["counts"]["join_conflict"]==1 and q["state"]=="no_eligible_fact"


def test_mismatched_array_rejected():
    mm,_,s=fixture()
    s["filings"]["recent"]["form"].pop()
    with pytest.raises(ValueError,match="cardinality"):
        m.submissions(s,mm)


def test_post_capture_acceptance_rejected():
    mm,_,s=fixture()
    s["filings"]["recent"]["acceptanceDateTime"][0]="2026-01-01T00:00:00Z"
    with pytest.raises(ValueError,match="post-capture"):
        m.submissions(s,mm)


def test_wrong_concept_identity_rejected():
    mm,c,_=fixture()
    c["tag"]="Cash"
    with pytest.raises(ValueError,match="identity"):
        m.facts(c,mm)


def test_duration_and_exact_period_no_ytd():
    mm,c,_=fixture()
    mm["tag"]="RevenueFromContractWithCustomerExcludingAssessedTax"
    c["tag"]=mm["tag"]
    for r in c["units"]["USD"]:
        r["start"]="2023-01-01"
    assert m.facts(c,mm)[0][0]["start"]=="2023-01-01"
    mm["queries"][0]["period_start"]="2023-07-01"
    for k,s in mm["sources"].items():
        s["url"]=m.source_url(mm["cik"],mm["tag"],k)
    with pytest.raises(ValueError,match="duration"):
        m.manifest(json.dumps(mm).encode())


def test_amount_exact_and_bounds():
    assert m.amount(Decimal("100.0100"))=="100.01"
    assert m.amount(-12)=="-12"
    with pytest.raises(ValueError):
        m.amount(Decimal("NaN"))
    with pytest.raises(ValueError):
        m.amount(True)


def test_tampered_manifest_pin(tmp_path):
    for k,v in m.generated_fixture().items():
        (tmp_path/k).write_bytes(v)
    with pytest.raises(ValueError,match="pin"):
        m.receipt_bytes(tmp_path,"0"*64)


def test_tampered_source_pin(tmp_path):
    files=m.generated_fixture()
    for k,v in files.items():
        (tmp_path/k).write_bytes(v)
    (tmp_path/"concept.json").write_bytes(b"{}")
    with pytest.raises(ValueError,match="pin"):
        m.receipt_bytes(tmp_path,hashlib.sha256(files["manifest.json"]).hexdigest())


def test_unsafe_url_rejected():
    mm,_,_=fixture()
    mm["sources"]["concept"]["url"]="https://example.org/data"
    with pytest.raises(ValueError,match="descriptor"):
        m.manifest(json.dumps(mm).encode())


def test_generated_receipt_no_fact_values(tmp_path):
    files=m.generated_fixture()
    for k,v in files.items():
        (tmp_path/k).write_bytes(v)
    r=json.loads(m.receipt_bytes(tmp_path,hashlib.sha256(files["manifest.json"]).hexdigest()))
    assert r["classification"]=="generated_fixture"
    assert not r["claims"]["actual_official_capture_verified"]
    assert all("value" not in q and not q["selected_value_exported"] for q in r["queries"])
