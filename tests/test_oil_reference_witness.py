from datetime import date

import pytest

from quantai.research import oil_reference_witness as m


@pytest.mark.parametrize("token,value,missing",[("-25.50",-2550,None),("0.00",0,None),("12.3",1230,None),
    ("12",1200,None),(".",None,"dot"),("",None,"blank")])
def test_exact_cents_and_missing(token,value,missing):
    assert m.decode_price(token)==(value,missing)


@pytest.mark.parametrize("token",["NaN","INF","1e3","1.234","-"," 1.00","1,000","10000.01"])
def test_bad_price(token):
    with pytest.raises(ValueError):
        m.decode_price(token)


def csv_bytes(*rows):
    return ("observation_date,DCOILWTICO,DCOILBRENTEU\n"+"\n".join(rows)+"\n").encode()


@pytest.mark.parametrize("rows",[("2020-04-01,1.00,2.00","2020-04-01,3.00,4.00"),
    ("2020-04-02,1.00,2.00","2020-04-01,3.00,4.00"),("20200401,1.00,2.00",),
    ("2020-04-01,1.00",),("2018-04-01,1.00,2.00",)])
def test_bad_dates_width(rows):
    with pytest.raises(ValueError):
        m.parse_csv(csv_bytes(*rows))


def test_header_and_empty_reject():
    with pytest.raises(ValueError):
        m.parse_csv(b"date,WTI,BRENT\n2020-04-01,1,2\n")
    with pytest.raises(ValueError):
        m.parse_csv(b"observation_date,DCOILWTICO,DCOILBRENTEU\n")


def test_nonpositive_pct_undefined_but_dollar_change_valid():
    assert m.percent_change(-100,200) is None
    assert m.percent_change(100,-200) is None
    assert m.percent_change(0,200) is None
    assert m.percent_change(100,200)==100*m.SCALE
    rows=m.parse_csv(csv_bytes("2020-04-01,-1.00,2.00","2020-04-02,0.00,3.00",
                              "2020-04-03,1.00,4.00"))
    stats=m.analyze(rows)["2019-2020"]
    assert stats["coverage"]["wti_negative_numeric"]==1
    assert stats["coverage"]["wti_zero_numeric"]==1
    assert stats["pair_coverage"]["dollar_change_support"]==2
    assert stats["pair_coverage"]["nonpositive_endpoint_pct_excluded"]==2
    assert stats["pair_coverage"]["positive_pct_common_support"]==0


def test_common_support_no_gap_bridge():
    rows=m.parse_csv(csv_bytes("2020-04-01,1.00,2.00","2020-04-02,,3.00",
                              "2020-04-03,1.00,4.00","2020-04-10,2.00,5.00"))
    stats=m.analyze(rows)["2019-2020"]
    assert stats["coverage"]["both_levels_present"]==3
    assert stats["pair_coverage"]["missing_endpoint"]==2
    assert stats["pair_coverage"]["long_gap"]==1
    assert stats["pair_coverage"]["dollar_change_support"]==0


def test_fixture_deterministic_three_windows():
    a,b=m.fixture_bytes(),m.fixture_bytes()
    assert a==b
    result=m.analyze(m.parse_csv(a))
    assert set(result)=={"2019-2020","2021-2023","2024-2026"}
    assert result["2019-2020"]["coverage"]["wti_negative_numeric"]==1
    assert result["2019-2020"]["coverage"]["wti_zero_numeric"]==1
    assert result["2019-2020"]["spread_change_identity_ok"]


def test_discrete_quantile_and_small_sample():
    assert m.summary([1,2,3,4])["suppressed"]
    assert m.summary([1,2,3,4,5])["p50_nearest_rank"]==3
    assert m.quantile(list(range(1,101)),95)==95


def test_blocked_receipt_tamper(tmp_path):
    p=tmp_path/"eia.json"
    p.write_bytes(b"{}")
    with pytest.raises((ValueError,OSError)):
        m.receipt_bytes(p,p)


def test_row_day_exact():
    assert m.parse_csv(csv_bytes("2020-04-01,0,."))[0].day==date(2020,4,1)


def test_cli_really_runs_without_site_dependencies():
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "-I", "-S", "-B", str(root / "scripts/audit_oil_reference_witness.py"), "--help"],
        cwd=root, capture_output=True, text=True, timeout=10, check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "--blocked-eia-receipt" in result.stdout
