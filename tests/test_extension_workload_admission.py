"""Weighted workload admission tests use only small synthetic/local requests."""
from __future__ import annotations

import hashlib
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from quantai_api import main, schemas, workload


def request_models():
    """Maximum valid request shapes; classification only, no model execution."""
    max_base = {"horizon_months":60,"n_paths":5000}
    sweep_base = {"horizon_months":50,"n_paths":4000}
    witness = {"start":"2025-01-01","days":365,"paths":512}
    scenario = {"tariff":[{"effective":"2025-01-01","usd_kwh":.06}]}
    panel = {"returns_set":"crypto_majors","window":366}
    return [
        (schemas.MineRequest(**max_base),{"path_time_cells":300000}),
        (schemas.MineSensitivityRequest(baseline=sweep_base,variants={
            str_name:{"tariff": .07} for str_name in ("a","b","c","d")}),{"path_time_cells":1000000}),
        (schemas.MineEconomicRequest(witness=witness,scenario=scenario),{"path_time_cells":186880}),
        (schemas.MinePairedEconomicRequest(witness=witness,baseline=scenario,variant=scenario),{"path_time_cells":373760}),
        (schemas.PortfolioRequest(returns_set="crypto_majors"),{"optimizer_slots":1}),
        (schemas.ExecutionCapacityRequest(returns_set="crypto_majors",observations=90,
             participation_limits=[.01,.02,.03,.04,.05]),{"execution_observation_scenarios":450}),
        (schemas.TailComparisonRequest(**panel,n_boot=1000),
         {"bootstrap_draws":1000,"rolling_window_proxy":7320000}),
        (schemas.ForecastBootstrapRequest(**panel,n_boot=1000),
         {"bootstrap_draws":1000,"rolling_window_proxy":3660000}),
        (schemas.CoverageStressRequest(**panel,shocks={k:{"CRY00":.1} for k in ("a","b","c","d","e","f")}),
         {"stress_scenarios":6,"rolling_window_proxy":3660000}),
        (schemas.ForecastRequest(**panel),{"rolling_window_proxy":3660000}),
        (schemas.DrawdownRequest(returns_set="crypto_majors"),{"drawdown_scan_proxy":10000}),
        (schemas.RunRequest(universe="crypto",model="ridge"),{}),
        (schemas.MineOperatingRequest(),{}),
    ]


@pytest.mark.parametrize("req,expected",request_models())
def test_classification_and_singleton_maxima(req,expected):
    cost = workload.estimate(req)
    assert {name:n for name,n in cost.items() if n} == expected
    gate = workload.WorkloadGate()
    with gate.reserve(cost):
        assert gate.snapshot()["active"] == cost
    assert not any(gate.snapshot()["active"].values())


def test_all_route_request_models_registered():
    for route in main.app.routes:
        dependant = getattr(route,"dependant",None)
        if dependant and "POST" in route.methods:
            models = {p.type_ for p in dependant.body_params}
            assert models and models <= {type(req) for req,_ in request_models()}


def test_unknown_models_fail_closed():
    with pytest.raises(ValueError,match="unregistered"):
        workload.estimate(schemas.RewardWitnessRequest(start="2025-01-01"))
    class NewForecast(schemas.ForecastRequest):
        pass
    with pytest.raises(ValueError,match="unregistered"):
        workload.estimate(NewForecast(returns_set="crypto_majors"))


@pytest.mark.parametrize("cost",[
    {}, workload.LIMITS|{"optimizer_slots":-1}, workload.LIMITS|{"optimizer_slots":True},
    workload.LIMITS|{"unexpected":1},
])
def test_invalid_reservation_rejected(cost):
    gate = workload.WorkloadGate()
    with pytest.raises(ValueError):
        with gate.reserve(cost):
            pytest.fail("invalid cost reserved")
    assert not any(gate.snapshot()["active"].values())


def test_atomic_multidimension_reserve_and_exception_release():
    gate = workload.WorkloadGate()
    occupied = dict.fromkeys(workload.LIMITS,0)|{"bootstrap_draws":2000}
    candidate = dict.fromkeys(workload.LIMITS,0)|{"bootstrap_draws":1,"optimizer_slots":1}
    with gate.reserve(occupied):
        before = gate.snapshot()
        with pytest.raises(workload.WorkloadBusy):
            with gate.reserve(candidate):
                pytest.fail("partial reserve")
        assert gate.snapshot() == before
    with pytest.raises(RuntimeError,match="failure"):
        with gate.reserve(candidate):
            candidate["optimizer_slots"] = 1000  # caller mutation cannot alter release
            raise RuntimeError("controlled failure")
    assert not any(gate.snapshot()["active"].values())


def test_concurrent_weighted_gate_and_unrelated_work(monkeypatch):
    limits = workload.LIMITS|{"path_time_cells":200}
    gate = workload.WorkloadGate(limits)
    monkeypatch.setattr(workload,"GATE",gate)
    entered,release = threading.Event(),threading.Event()
    original = main.simulate_mine
    req = {"horizon_months":1,"n_paths":200}

    def blocked(data):
        entered.set()
        if not release.wait(5):
            raise RuntimeError("test deadline")
        return original(data)

    monkeypatch.setattr(main,"simulate_mine",blocked)
    with TestClient(main.app) as client, ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(client.post,"/mine/simulate",json=req)
        try:
            assert entered.wait(2)
            assert gate.snapshot()["active"]["path_time_cells"] == 200
            busy = client.post("/api/mine/simulate",json=req)
            assert busy.status_code == 429 and busy.headers["retry-after"] == "1"
            assert busy.headers["x-quantai-error-code"] == "capacity_busy"
            assert busy.json() == {"detail":"research workload capacity busy"}
            cheap = client.post("/mine/operating-cost",json={"uptime":.8})
            assert cheap.status_code == 200
            assert len(cheap.content) == 680
            assert hashlib.sha256(cheap.content).hexdigest() == "13832fbb4ad3fa1188eb98d48b62e3fd503e0e2f5795c8233c4e728cdf8fabf8"
            assert client.get("/health/live").status_code == 200
            lookup = client.post("/runs",json={"universe":"crypto","model":"ridge"})
            assert lookup.status_code == 200
            assert hashlib.sha256(lookup.content).hexdigest() == "a71aa54ba67e1d270e87b025b9c8ffd6b4a31115d7572b2f2fb9ec8fb873c6bf"
            # Separate dimension succeeds even while path-time allocation full.
            assert client.post("/portfolio/drawdowns",json={"returns_set":"crypto_majors"}).status_code == 200
        finally:
            release.set()
        assert first.result(timeout=5).status_code == 200
        assert not any(gate.snapshot()["active"].values())
        recovered = client.post("/mine/simulate",json=req)
        assert recovered.status_code == 200


def test_schema_validation_precedes_reservation_and_release_on_error(monkeypatch):
    gate = workload.WorkloadGate()
    monkeypatch.setattr(workload,"GATE",gate)
    original = workload.estimate
    calls = []
    def spy(req):
        calls.append(type(req))
        return original(req)
    monkeypatch.setattr(workload,"estimate",spy)
    def broken(*args):
        assert gate.snapshot()["active"]["path_time_cells"] > 0
        raise ValueError("controlled research failure")
    monkeypatch.setattr(main,"simulate_mine",broken)
    with TestClient(main.app) as client:
        assert client.post("/mine/simulate",json={"n_paths":0}).status_code == 422
        assert not calls
        assert client.post("/mine/simulate",json={"n_paths":100,"horizon_months":1}).status_code == 422
    assert calls == [schemas.MineRequest]
    assert not any(gate.snapshot()["active"].values())


def test_export_failure_releases_paired_reservation(monkeypatch):
    gate = workload.WorkloadGate()
    monkeypatch.setattr(workload,"GATE",gate)
    def broken(req):
        assert gate.snapshot()["active"]["path_time_cells"] == 4
        raise RuntimeError("private path")
    monkeypatch.setattr(main,"economic_pair_csv",broken)
    scenario = {"tariff":[{"effective":"2025-01-01","usd_kwh":.06}]}
    req = {"witness":{"start":"2025-01-01","days":2,"paths":1},"baseline":scenario,"variant":scenario}
    with TestClient(main.app) as client:
        response = client.post("/mine/economics/export",json=req)
        assert response.status_code == 500 and "private path" not in response.text
    assert not any(gate.snapshot()["active"].values())
