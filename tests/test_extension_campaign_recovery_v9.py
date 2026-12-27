"""Recovery witnesses on a generated bounded panel, no registered artifact writes."""
import numpy as np
import pandas as pd
import pytest

from quantai.research import campaign_recovery as cr


@pytest.fixture(scope="module")
def raw(tmp_path_factory):
    root = tmp_path_factory.mktemp("recovery-input")
    dates = pd.bdate_range("2019-01-01", periods=840)
    tickers = [f"T{i}" for i in range(8)]
    rng = np.random.default_rng(12)
    prices = 100*np.exp(np.cumsum(rng.normal(0,.01,(len(dates),len(tickers))),axis=0))
    volume = rng.uniform(1e6,5e6,prices.shape)
    panel = pd.DataFrame({"date":np.repeat(dates,len(tickers)),"ticker":np.tile(tickers,len(dates)),
                          "close":prices.ravel(),"volume":volume.ravel()})
    panel.to_parquet(root/"equities_panel.parquet")
    pd.DataFrame({"ticker":tickers,"start":dates[0],"end":pd.NaT}).to_parquet(root/"equities_membership.parquet")
    return root


ARGS = {"markets":("equities",),"models":("buy_and_hold","ridge"),"seeds":(42,),"costs":(0,5),
        "prior_trials":12,"holdout_reopen_note":"not opened; fixture only"}


def test_m327_identity_pins_exact_bytes_and_protocol(raw):
    camp = cr._campaign()
    spec = cr.identity(raw,campaign=camp,**ARGS)
    assert spec["input_files"]["equities/panel"]["sha256"] == cr._sha(raw/"equities_panel.parquet")
    assert spec["config"]["label_horizon"] == 5 and spec["config"]["holdout_opened"] is False
    assert spec["config"]["cost_models"]["5"]["impact_kappa"] == .1
    assert len(spec["source"]) > 10 and spec["runtime"]["versions"]["torch"]
    with pytest.raises(ValueError):
        cr.identity(raw,campaign=camp,**{**ARGS,"models":("unknown",)})


def test_m328_atomic_resume_budget_and_identity(raw,tmp_path):
    path=tmp_path/"resume"
    first = cr.run_recovery(raw,path,**ARGS,max_new_units=1)
    assert first["work_units"]==1 and first["actual_trial_count"]==2 and not first["complete"]
    assert cr.run_recovery(raw,path,**ARGS,max_new_units=0)==first
    with pytest.raises(ValueError,match="identity mismatch"):
        cr.run_recovery(raw,path,**{**ARGS,"prior_trials":13},max_new_units=0)


def test_m329_grid_alias_and_no_duplicate_trials(raw,tmp_path):
    path=tmp_path/"grid"
    receipt=cr.run_recovery(raw,path,**ARGS,max_new_units=20)
    assert receipt["complete"] and receipt["work_units"]==6
    assert receipt["actual_trial_count"]==12 and receipt["trial_count_including_prior"]==24
    assert len(receipt["lab_configurations"])==16
    camp = cr._campaign()
    spec = cr.identity(raw,campaign=camp,**ARGS)
    materialized = cr.materialize_results(path,spec,camp)["equities"]
    assert len(materialized)==16
    for value in materialized.values():
        for key in ("strategy_chart_support", "benchmark_chart_support"):
            assert value[key].dtype == bool and value[key].index.equals(value["net"].index)
    assert materialized["buy_and_hold","pit","pwf",5,42] is materialized["buy_and_hold","pit","kfold",5,42]
    assert sum(row["alias"] for row in receipt["lab_configurations"])==4
    assert cr.run_recovery(raw,path,**ARGS,max_new_units=20)==receipt
    unit=next(path.glob("unit-*.json"))
    unit.write_bytes(unit.read_bytes().replace(b'"unit_sha256":"',b'"unit_sha256":"0',1))
    with pytest.raises(ValueError,match="checksum"):
        cr.run_recovery(raw,path,**ARGS,max_new_units=0)


def test_m330_holdout_prices_not_in_prepared_model_features(raw,tmp_path):
    camp=cr._campaign()
    p1=cr.prepare_development(raw,"equities",camp)
    changed=pd.read_parquet(raw/"equities_panel.parquet")
    changed.loc[changed.date>=pd.Timestamp(p1["holdout_start"]),"close"] *= 10
    changed.to_parquet(tmp_path/"equities_panel.parquet")
    (tmp_path/"equities_membership.parquet").write_bytes((raw/"equities_membership.parquet").read_bytes())
    p2=cr.prepare_development(tmp_path,"equities",camp)
    for universe in ("pit","surv"):
        pd.testing.assert_frame_equal(p1["universes"][universe]["long"],p2["universes"][universe]["long"])
        assert len(p1["universes"][universe]["close"])==p1["n_dev"]
    for family in camp.development_folds(p1,42).values():
        for fold in family:
            assert fold.train.max()+camp.LABEL_HORIZON<p1["n_dev"]
            assert fold.test.max()+camp.LABEL_HORIZON<p1["n_dev"]


def test_m331_interrupted_and_uninterrupted_exact_parity(raw,tmp_path):
    a,b=tmp_path/"a",tmp_path/"b"
    cr.run_recovery(raw,a,**ARGS,max_new_units=2)
    resumed=cr.run_recovery(raw,a,**ARGS,max_new_units=20)
    complete=cr.run_recovery(raw,b,**ARGS,max_new_units=20)
    assert resumed==complete
    for unit in a.glob("unit-*.json"):
        assert unit.read_bytes()==(b/unit.name).read_bytes()
    assert resumed["holdout_opened"] is False


def test_m332_registered_function_arithmetic_witness(raw,tmp_path):
    camp=cr._campaign()
    spec=cr.identity(raw,campaign=camp,**ARGS)
    prep=cr.prepare_development(raw,"equities",camp)
    unit=("equities",42,"pit","buy_and_hold","pwf")
    record=cr._compute(prep,unit,spec,camp)
    u=prep["universes"]["pit"]
    weights=camp._weights_for(u,"buy_and_hold",None,prep["eval_idx"],42)
    direct=camp._backtest(u,weights,prep["eval_idx"],camp.cost_models()[5],prep["ppy"])
    np.testing.assert_array_equal(record["records"]["5"]["net"],direct["net"].to_numpy())
    for key in ("strategy_chart_support", "benchmark_chart_support"):
        assert record["records"]["5"][key] == direct[key].tolist()
        assert all(type(value) is bool for value in record["records"]["5"][key])
    np.testing.assert_allclose(np.array(record["records"]["5"]["gross"])-record["records"]["5"]["net"],
                               record["records"]["5"]["costs"],atol=1e-12)
    cr.run_recovery(raw,tmp_path/"partial",**ARGS,max_new_units=1)
    with pytest.raises(ValueError,match="incomplete"):
        cr.consolidate(tmp_path/"partial",spec,camp)
