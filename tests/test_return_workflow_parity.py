import json

import pytest

from quantai.paper.model import canonical
from quantai.research import return_workflow_parity as p

STRATEGY=b"date,daily_simple_return,turnover\n2026-01-02,0.01,0.1\n2026-01-05,-0.02,0.2\n2026-01-07,0,0\n2026-01-08,0.03,0.15\n"
BENCHMARK=b"date,daily_simple_return\n2026-01-02,0.002\n2026-01-05,0.001\n2026-01-07,-0.005\n2026-01-08,0.01\n"
LEDGER=b"date\n2026-01-02\n2026-01-05\n2026-01-07\n2026-01-08\n"


def config():
    return {"schema":p.SCHEMA,"mode":"generated_fixture","source_authorization":"generated_only_no_human",
            "basis":"gross","currency":"USD","clock":"business_daily","calendar_policy":"caller_declared_weekday_sessions",
            "fee_basis":"gross_before_reported_costs","external_cash_flows":"none_declared",
            "date_label_semantics":"utc_date_label_not_observation_timestamp","timezone":"UTC",
            "return_units":"daily_simple_fraction","turnover":"measured_one_way_notional_fraction_of_start_nav"}


def inputs(root,strategy=STRATEGY,benchmark=BENCHMARK,ledger=LEDGER,decl=None):
    files=[("strategy.txt",strategy),("benchmark.txt",benchmark),("ledger.txt",ledger),
           ("config.json",canonical(config() if decl is None else decl))]
    for name,raw in files:
        (root/name).write_bytes(raw)
    return tuple(x for name,raw in files for x in (root/name,p.paths._sha(raw)))


def test_same_canonical_fraction_exact_parity(tmp_path):
    files=p.compose(*inputs(tmp_path))
    doc=json.loads(files[p.JSON])
    assert doc["native_parsed_observations_equal"] and doc["paired_bytes_equal"]
    assert doc["native_receipt_bytes_equal"] and doc["all_native_descriptive_fields_equal"]
    assert doc["onboarding_preparation_dispatched_native"] is False
    assert doc["onboarding_generated_job_exact_replay_verified"] is True
    assert doc["matched_observations"]==4 and doc["native_nominal_unobserved_slots"]==1
    assert doc["native_cost_scenario_count"]==5
    assert not any(doc["authorization"].values())


def test_noncanonical_lexical_metrics_parity_not_digest(tmp_path):
    s=STRATEGY.replace(b"0.01,0.1",b"0.0100,0.10").replace(b",0,0\n",b",-0.0,0.00\n")
    files=p.compose(*inputs(tmp_path,strategy=s))
    doc=json.loads(files[p.JSON])
    assert doc["native_parsed_observations_equal"] and doc["all_native_descriptive_fields_equal"]
    assert doc["paired_bytes_equal"] is False and doc["native_receipt_bytes_equal"] is False
    proof=json.loads(files[p.PROOF])
    assert proof["onboarding_normalized_sha256"]!=proof["direct_normalized_sha256"]
    assert proof["onboarding_native_sha256"]!=proof["direct_native_sha256"]


def test_native_exponent_supported_onboarding_not_shared():
    source=STRATEGY.replace(b"-0.02",b"-2e-2")
    dates,_=p.onboarding._series(source,"business_daily",True)
    assert len(dates)==4
    with pytest.raises(ValueError,match="lexical intersection"):
        p.header_map(source,True)


def test_header_map_only_changes_header_and_framing():
    raw=STRATEGY.replace(b"0.01,0.1",b"0.0100,0.10").replace(b"\n",b"\r\n")
    mapped=p.header_map(raw,True)
    assert mapped.startswith(b"date,daily_return,turnover\n")
    assert b"0.0100,0.10" in mapped
    assert b"\r" not in mapped


@pytest.mark.parametrize("key,value",[("return_units","percent"),("external_cash_flows","already_source_adjusted_as_declared"),
    ("fee_basis","net_after_reported_costs"),("timezone","America/New_York"),("calendar_policy","guessed"),
    ("currency","usd"),("source_authorization","unknown"),("extra","field")])
def test_shared_scope_difference_rejected(key,value):
    d=config()
    d[key]=value
    with pytest.raises(ValueError):
        p.declaration(canonical(d))


def test_mismatched_ledger_before_scoring(tmp_path,monkeypatch):
    args=inputs(tmp_path,ledger=LEDGER.replace(b"2026-01-07",b"2026-01-06"))
    monkeypatch.setattr(p.sdk,"run_strategy",lambda *a:pytest.fail("no scoring on wrong ledger"))
    with pytest.raises(ValueError):
        p.compose(*args)


def test_calendar_consecutive_required(tmp_path,monkeypatch):
    d=config()
    d.update(clock="calendar_daily",calendar_policy="complete_utc_calendar_daily")
    args=inputs(tmp_path,decl=d)
    monkeypatch.setattr(p.sdk,"run_strategy",lambda *a:pytest.fail("no scoring on gapped calendar"))
    with pytest.raises(ValueError):
        p.compose(*args)


def test_net_cost_withheld_both_paths(tmp_path):
    d=config()
    d.update(basis="net",fee_basis="net_after_reported_costs")
    files=p.compose(*inputs(tmp_path,decl=d))
    body=json.loads(files[p.JSON])
    assert body["all_native_descriptive_fields_equal"]
    assert body["native_cost_sensitivity_status"]=="withheld_reported_net"


def test_no_turnover_withheld_both_paths(tmp_path):
    d=config()
    d["turnover"]="not_provided"
    source=b"date,daily_simple_return\n2026-01-02,0.01\n2026-01-05,-0.02\n2026-01-07,0\n2026-01-08,0.03\n"
    body=json.loads(p.compose(*inputs(tmp_path,strategy=source,decl=d))[p.JSON])
    assert body["all_native_descriptive_fields_equal"] and body["native_cost_sensitivity_status"]=="withheld_missing_turnover"


def test_contract_declared_currency_only():
    d=config()
    d["currency"]="NPR"
    a,b=p.mapped_configs(d)
    assert json.loads(b)["strategy_currency"]=="NPR"
    assert "strategy_currency" not in json.loads(a)
    assert p.AUTH["source_authenticity"] is False


def test_exact_replay_no_raw_source_output(tmp_path):
    args=inputs(tmp_path)
    a,z=tmp_path/"a",tmp_path/"z"
    first=p.create(a,*args)
    assert first==p.create(z,*args)
    assert p.verify(a,first["private_proof_sha256"],*args)==first
    assert set(x.name for x in a.iterdir())=={p.JSON,p.HTML,p.PROOF}
    assert b"2026-01-02" not in (a/p.JSON).read_bytes()
    assert b"2026-01-02" not in (a/p.HTML).read_bytes()
    with pytest.raises(ValueError):
        p.create(a,*args)
    with pytest.raises(ValueError):
        p.verify(z,"0"*64,*args)
    (a/p.HTML).write_bytes(b"tampered")
    with pytest.raises(ValueError):
        p.verify(a,first["private_proof_sha256"],*args)


def test_wrong_pin_leaves_no_output(tmp_path):
    args=list(inputs(tmp_path))
    args[1]="0"*64
    d=tmp_path/"missing"
    with pytest.raises(ValueError):
        p.create(d,*args)
    assert not d.exists()
