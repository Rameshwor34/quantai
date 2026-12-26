import json

import pytest

from quantai.paper.model import canonical
from quantai.research import separate_return_integration as b

S=b"date,daily_return,turnover\n2024-01-02,2,50\n2024-01-03,-1,100\n2024-01-05,0.5,25\n"
B=b"date,daily_return\n2024-01-02,0.01\n2024-01-03,0\n2024-01-05,0.005\n"


def config():
    return {"schema":b.SCHEMA,"mode":"generated_fixture","source_authorization":"generated_only_no_human",
            "strategy_units":"percent","benchmark_units":"fraction","strategy_basis":"gross","benchmark_basis":"gross",
            "strategy_currency":"USD","benchmark_currency":"USD","clock":"business_daily",
            "return_convention":"daily_simple_return_no_external_cashflow_adjustment_declared",
            "turnover_units":"one_way_percent"}


def source_args(tmp_path,strategy=S,benchmark=B,decl=None):
    paths=[tmp_path/"strategy.txt",tmp_path/"benchmark.txt",tmp_path/"declarations.json"]
    raws=[strategy,benchmark,canonical(config() if decl is None else decl)]
    for p,raw in zip(paths,raws,strict=True):
        p.write_bytes(raw)
    return tuple(x for p,raw in zip(paths,raws,strict=True) for x in (p,b.paths._sha(raw)))


def test_generated_exact_hand_oracle(tmp_path):
    args=source_args(tmp_path)
    files=b.compose(*args)
    doc=json.loads(files[b.NATIVE])
    body=json.loads(files[b.JSON])
    assert doc["strategy"]["total_return"]==pytest.approx(.014849)
    assert doc["benchmark"]["total_return"]==pytest.approx(.01505)
    assert doc["coverage"]["unobserved_nominal_slots"]==1
    assert body["native_diagnostics"]["native_cost_scenarios_returned"]==5
    assert doc["cost_sensitivity"]["scenarios"][1]["strategy"]["total_return"]<doc["strategy"]["total_return"]
    assert b"2024-01" not in files[b.HTML] and b"2024-01" not in files[b.AGGREGATE]
    assert b"2024-01" not in files[b.JSON] and b"sha256" not in files[b.JSON]
    assert not any(body["authorization"].values())


@pytest.mark.parametrize("value,units,expected",[("2","percent","0.02"),("0.5","percent","0.005"),
    ("-1","percent","-0.01"),("0.0100","fraction","0.01"),("-0.000","percent","0"),
    ("1000","percent","10"),("0.000000000000000001","percent","0.00000000000000000001")])
def test_exact_decimal_scale(value,units,expected):
    assert b._decimal(value,units)==expected


@pytest.mark.parametrize("value",["1e2","+1","NaN","-100","1000.001","00.1"," 1","1%","1.2345678901234567890"])
def test_invalid_percent_domain_or_syntax(value):
    with pytest.raises(ValueError):
        b._decimal(value,"percent")


@pytest.mark.parametrize("field,value",[("benchmark_basis","net"),("benchmark_currency","EUR"),("strategy_units","unknown"),
    ("turnover_units","unknown"),("source_authorization","unknown"),("mode","customer_verified"),("extra","anything")])
def test_incompatible_declarations(field,value):
    c=config()
    c[field]=value
    with pytest.raises(ValueError):
        b.declarations(canonical(c))


def test_declared_actual_local_not_verified():
    c=config()
    c.update(mode="authorized_local_inputs",source_authorization="user_owned_or_authorized_declared")
    assert b.declarations(canonical(c))["mode"]=="authorized_local_inputs"
    assert b.AUTH["rights_verified"] is False


@pytest.mark.parametrize("source",[b"date,daily_return,turnover\n2024-01-03,1,1\n2024-01-02,1,1",
    b"date,daily_return,turnover\n2024-01-02,1,1\n2024-01-02,2,2",
    b"date,daily_return,turnover\n2024-01-06,1,1\n2024-01-08,1,1",
    b"date,daily_return,turnover\r\n2024-01-02,1,1\n2024-01-03,1,1",
    b"date,daily_return\n2024-01-02,1\n2024-01-03,1",
    b"date,daily_return,turnover\n2024-01-02,1,-5\n2024-01-03,1,1"])
def test_bad_export_rejected(source):
    with pytest.raises(ValueError):
        b.parse_csv(source,config(),"strategy")


def test_mismatch_withholds_native_no_row_drop(tmp_path,monkeypatch):
    args=source_args(tmp_path,benchmark=B.replace(b"2024-01-05",b"2024-01-04"))
    monkeypatch.setattr(b.sdk,"run_strategy",lambda *args:pytest.fail("must not call native on mismatch"))
    files=b.compose(*args)
    doc=json.loads(files[b.JSON])
    assert doc["status"]=="blocked_unequal_exact_date_support"
    assert doc["support"]["strategy_only_observations"]==1
    assert doc["support"]["benchmark_only_observations"]==1
    assert b.NATIVE not in files and b.AGGREGATE not in files


def test_net_withholds_cost_not_recomputed(tmp_path):
    c=config()
    c["strategy_basis"]=c["benchmark_basis"]="net"
    files=b.compose(*source_args(tmp_path,decl=c))
    assert json.loads(files[b.NATIVE])["cost_sensitivity"]["status"]=="withheld_reported_net"


def test_missing_turnover_withholds_cost(tmp_path):
    c=config()
    c["turnover_units"]="not_provided"
    s=b"date,daily_return\n2024-01-02,2\n2024-01-03,-1\n2024-01-05,0.5\n"
    files=b.compose(*source_args(tmp_path,strategy=s,decl=c))
    assert json.loads(files[b.NATIVE])["cost_sensitivity"]["status"]=="withheld_missing_turnover"


def test_input_roles_distinct(tmp_path):
    args=list(source_args(tmp_path))
    args[2:4]=args[0:2]
    with pytest.raises(ValueError):
        b.compose(*args)


def test_unknown_authorization_before_source_read(tmp_path,monkeypatch):
    c=config()
    c["source_authorization"]="unknown"
    args=source_args(tmp_path,decl=c)
    real=b.paths._read_pin
    def read(path,pin,limit):
        if path!=args[4]:
            pytest.fail("source read before rights declaration")
        return real(path,pin,limit)
    monkeypatch.setattr(b.paths,"_read_pin",read)
    with pytest.raises(ValueError):
        b.compose(*args)


def test_exact_create_verify_tamper(tmp_path):
    args=source_args(tmp_path)
    a=tmp_path/"a"
    z=tmp_path/"b"
    r=b.create(a,*args)
    assert r==b.create(z,*args)
    assert b.verify(a,r["private_proof_sha256"],*args)==r
    with pytest.raises(ValueError):
        b.create(a,*args)
    (a/b.HTML).write_bytes(b"tamper")
    with pytest.raises(ValueError):
        b.verify(a,r["private_proof_sha256"],*args)
    with pytest.raises(ValueError):
        b.verify(z,"0"*64,*args)


def test_wrong_source_pin_no_artifacts(tmp_path):
    args=list(source_args(tmp_path))
    args[1]="0"*64
    out=tmp_path/"missing"
    with pytest.raises(ValueError):
        b.create(out,*args)
    assert not out.exists()


def test_contract_no_vendor_mapping_claim():
    c=b.contract()
    assert c["network_required"] is False and c["never_auto_correct"] is True
    assert c["max_rows_each"]==b.native.MAX_ROWS
