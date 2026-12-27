"""Synthetic fixtures only: source binding and chronology gates, not real data rights."""
from __future__ import annotations

import copy
from pathlib import Path

import pytest

from quantai.backtest.source_admission import BASE_ROLES, _row_digest, content_sha256, review_source_contract
from scripts.run_financial_audit import audit

POLICY = Path(__file__).resolve().parents[1] / "reports/commercial_source_policy.json"
D = "a" * 64


def synthetic_payload(scope="synthetic", leaf="synthetic-fixture"):
    dates = ["2025-01-02T16:00:00Z", "2025-01-03T16:00:00Z", "2025-01-06T16:00:00Z"]
    initial = "2025-01-01T16:00:00Z"
    body = {"schema": "financial-audit-input-v1", "data_scope": scope, "dates": dates, "assets": ["A"],
            "weights": [[1.], [None], [None]], "returns": [[0.], [.02], [-.01]], "returns_basis": "total_return",
            "benchmark_basis": "total_return", "benchmark_returns": [0., .01, -.02], "benchmark_coverage": [1., 1., 1.],
            "benchmark_source": "synthetic reference fixture", "benchmark_currency": "USD",
            "risk_free_returns": [.001, .001, .003], "risk_free_source": "synthetic reference fixture", "risk_free_currency": "USD",
            "currency": "USD", "sampling": "declared session ends", "periods_per_year": 252.,
            "initial_valuation_time": initial, "cost_model": {"fee_bps": 1., "half_spread_bps": 2., "impact_kappa": .1, "capital": 10000.},
            "sigma": [[.02], [.02], [.02]], "adv": [[1e6], [1e6], [1e6]]}
    contract = {"schema": "quantai-finance-source-contract-v1", "evaluation_at": "2025-01-07T00:00:00Z", "roles": {},
                "rights": {leaf: {"acquisition": "declared_authorized", "local_analysis": "declared_authorized",
                                     "derived_output": "private_only", "redistribution": "not_authorized", "review_receipt_sha256": D}}}
    for role in (*BASE_ROLES, "sigma", "adv"):
        target = "role-" + role.replace("_", "-")
        records = []
        for i, end in enumerate(dates):
            event = ([initial, *dates[:-1]][i] if role in {"sigma", "adv"} else end)
            records.append({"event_at": event, "provider_published_at": None, "ingested_at": event,
                            "revision_at": None, "row_sha256": _row_digest(role, end, body["assets"], body[role][i]),
                            "source_receipt_sha256": D})
        contract["roles"][role] = {"lineage": {"nodes": {target: [leaf], leaf: []}, "target": target},
                                   "methodology_reference": "synthetic fixture", "comparison_status": "not_reviewed",
                                   "comparison_receipt_sha256": None, "known_error_status": "none_declared", "records": records}
    body["source_contract"] = contract
    return body


def test_synthetic_contract_is_consistent_but_never_verified():
    p = synthetic_payload()
    result = audit(p)
    source = result["source_admission"]
    assert source["input_canonical_sha256"] == content_sha256(p)
    assert source["source_count"] == 1 and source["role_support"]["risk_free_returns"]["publication_unknown"] == 3
    assert source["source_correctness_verified"] is source["rights_verified"] is source["data_lineage_verified"] is False
    assert result["metrics"]["net"]["total_return"] == pytest.approx((1.02 - .0005)*.99 - 1)


def test_local_research_scope_requires_declared_contract_and_no_synthetic_mixing():
    p = synthetic_payload("locally_authorized_research", "customer-authorized-data")
    # This exercise uses invented values and declarations to exercise the
    # local-research gate; it is not evidence of a real customer's authorization.
    assert review_source_contract(p, POLICY)["source_classes"] == ["customer-rights-required"]
    absent = copy.deepcopy(p)
    del absent["source_contract"]
    with pytest.raises(ValueError, match="complete source contract"):
        audit(absent)
    with pytest.raises(ValueError, match="must not be mixed"):
        review_source_contract(synthetic_payload("locally_authorized_research"), POLICY)
    with pytest.raises(ValueError, match="no admitted local access"):
        review_source_contract(synthetic_payload("locally_authorized_research", "sec-fundamentals"), POLICY)
    p["source_contract"]["rights"]["customer-authorized-data"]["acquisition"] = "unknown"
    with pytest.raises(ValueError, match="lacks declared permission"):
        review_source_contract(p, POLICY)


def test_row_receipts_bind_roles_values_and_axis_order():
    p = synthetic_payload()
    p["returns"][1][0] = .03
    with pytest.raises(ValueError, match="input does not match"):
        audit(p)
    p = synthetic_payload()
    p["source_contract"]["roles"]["benchmark_returns"]["records"][1]["row_sha256"] = p["source_contract"]["roles"]["returns"]["records"][1]["row_sha256"]
    with pytest.raises(ValueError, match="input does not match"):
        audit(p)
    p = synthetic_payload()
    p["assets"] = ["B"]
    with pytest.raises(ValueError, match="input does not match"):
        audit(p)


def test_event_publication_revision_and_ingest_clocks_are_separate():
    p = synthetic_payload()
    r = p["source_contract"]["roles"]["returns"]["records"][1]
    r.update(provider_published_at="2025-01-03T17:00:00Z", revision_at="2025-01-04T10:00:00Z", ingested_at="2025-01-04T12:00:00Z")
    assert review_source_contract(p, POLICY)["role_support"]["returns"]["revisions_declared"] == 1
    r["revision_at"] = "2025-01-05T12:00:00Z"
    with pytest.raises(ValueError, match="revision cannot"):
        review_source_contract(p, POLICY)
    p = synthetic_payload()
    p["source_contract"]["roles"]["risk_free_returns"]["records"][0]["provider_published_at"] = "2025-01-02"
    with pytest.raises(ValueError, match="explicit UTC timestamp"):
        review_source_contract(p, POLICY)
    p = synthetic_payload()
    p["source_contract"]["roles"]["returns"]["records"][0]["ingested_at"] = "2025-01-08T00:00:00Z"
    with pytest.raises(ValueError, match="evaluation cutoff"):
        review_source_contract(p, POLICY)


def test_post_decision_cost_inputs_not_admitted_and_known_errors_block():
    p = synthetic_payload()
    p["source_contract"]["roles"]["sigma"]["records"][1]["ingested_at"] = "2025-01-02T16:01:00Z"
    with pytest.raises(ValueError, match="prior decision cutoff"):
        audit(p)
    p = synthetic_payload()
    p["source_contract"]["roles"]["weights"]["records"][1]["ingested_at"] = "2025-01-03T16:01:00Z"
    with pytest.raises(ValueError, match="decision receipt"):
        audit(p)
    p = synthetic_payload()
    p["source_contract"]["roles"]["returns"]["known_error_status"] = "unresolved"
    with pytest.raises(ValueError, match="must be quarantined"):
        audit(p)
