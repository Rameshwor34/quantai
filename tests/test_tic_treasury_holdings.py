"""Generated TIC source contract and aggregate arithmetic; no captured data bundled."""
from __future__ import annotations

import pytest

from quantai.research import tic_treasury_holdings as tic


def fixture()->bytes:
    def padded(s):
        return s+"\t"*9
    lines=[padded(s) for s in ["Table 3: U.S. Treasury Securities Held by Foreign Residents 1/",
        "All Countries and International and Regional Organizations",
        "A positive number for net U.S. sales to foreigners denotes an increase in a foreign position",
        "Millions of dollars","Link: "+tic.SOURCE,""]]
    lines+=["\t".join(["","","","Total U.S. Treasuries","Total U.S. Treasuries",
        "Long-term U.S. Treasuries","Long-term U.S. Treasuries","Long-term U.S. Treasuries",
        "Short-term U.S. Treasuries","Short-term U.S. Treasuries"]),
        "\t".join(["Country","Country Code","Date","Holdings","Net U.S. Sales","Holdings",
            "Net U.S. Sales","Valuation Change","Holdings","Net U.S. Sales"]),"\t".join(tic.COLS)]
    for c,n in {**tic.SELECT,**{f"{i:05}":f"Fixture{i}" for i in range(84)}}.items():
        for m in tic.axis()[::-1]:
            v=["100","n.a.","80","n.a.","n.a.","20","0"] if m<tic.BREAK else ["100","3","80","2","-1","20","1"]
            lines.append("\t".join([n,c,m,*v]))
    tail=["","Notes:",""]+[""]+["",
        "2/ Short-term Treasury bill net transactions are estimated as the month-over-month change in position, with zero estimated valuation change."]
    tail+=[""]*(19-len(tail)-1)+["for_st_treas_net: current minus prior month of for_st_treas_pos"]
    return ("\n".join(lines+[padded(s) for s in tail])+"\n").encode()


def test_complete_generated_panel():
    p=tic.parse(fixture())
    assert len(p)==91 and len(p["99996"][1])==82
    assert p["42609"][1]["2023-01"][1] is None
    assert p["42609"][1]["2023-02"][4]==-1


@pytest.mark.parametrize(("raw","stock","expected"),[("0",True,0),("-0",True,0),("-12",False,-12),
    ("n.a.",True,None),("999999999",False,999999999)])
def test_native_values(raw,stock,expected):
    assert tic.integer(raw,stock)==expected


@pytest.mark.parametrize(("raw","stock"),[("-1",True),("NA",False),("01",False),
    ("1.0",False),("+1",False),("1000000000",False),("",False),("1e4",False)])
def test_invalid_native_values(raw,stock):
    with pytest.raises(ValueError):
        tic.integer(raw,stock)


@pytest.mark.parametrize(("before","after"),[(b"Millions of dollars",b"Billions of dollars"),
    (b"for_treas_pos\t",b"for_treas_return\t"),(b"Japan\t42609\t2026-10",b"Japan\t42609\t2026-09"),
    (b"Japan\t42609\t2026-10",b"JPN\t42609\t2026-10"),
    (b"Japan\t42609\t2023-01\t100\tn.a.",b"Japan\t42609\t2023-01\t100\t0"),
    (b"Japan\t42609\t2026-10\t100",b"Japan\t42609\t2026-10\t-100")])
def test_mutations_rejected(before,after):
    with pytest.raises(ValueError):
        tic.parse(fixture().replace(before,after,1))


def test_residual_is_not_inferred_flow():
    d=tic.diagnostics({"2023-02":(100,3,80,2,-1,20,1),
                       "2023-03":(110,3,90,2,-1,20,1)},"2023-02","2023-03")
    assert d["stock_delta_not_flow"]["min_USD_millions"]==10
    assert d["long_delta_minus_net_and_valuation_unexplained"]["min_USD_millions"]==9
    assert d["total_delta_minus_net_and_lt_valuation_unexplained"]["min_USD_millions"]==8
    assert d["short_delta_minus_estimated_flow"]["min_USD_millions"]==-1


def test_missing_not_zero_and_no_window_bridge():
    d=tic.diagnostics({"2023-01":(100,None,80,None,None,20,0),
                       "2023-02":(None,None,90,2,-1,None,None)},"2023-02","2023-02")
    assert d["missing_by_native_field"]["for_treas_pos"]==1
    assert d["stock_total_minus_lt_st"]["complete"]==0
    assert d["long_delta_minus_net_and_valuation_unexplained"]["complete"]==0


def test_residual_exact_vs_rounding():
    assert tic.residual([-1,0,2])=={"complete":3,"exact_zero":1,"within_one_display_million":2,
        "min_USD_millions":-1,"max_USD_millions":2,"absolute_sum_USD_millions":3}


def test_capture_pin_failure(tmp_path):
    (tmp_path/"tic-source-receipt.json").write_text("{}")
    with pytest.raises(ValueError,match="pin"):
        tic.load(tmp_path)


def test_bad_window():
    with pytest.raises(ValueError):
        tic.diagnostics({},"2026-11","2026-10")
