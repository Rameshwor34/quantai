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


def with_v2_quarantine(p):
    p["source_contract"]["schema"] = "quantai-finance-source-contract-v2"
    for info in p["source_contract"]["roles"].values():
        info["quarantine"] = None
    return p


def declare_quarantine(p, role, receipts=(), rows=()):
    info = p["source_contract"]["roles"][role]
    info["known_error_status"] = "quarantined_declared"
    info["quarantine"] = {"excluded_source_receipt_sha256": list(receipts),
                          "excluded_input_row_sha256": list(rows),
                          "review_receipt_sha256": "c" * 64}


def test_v1_quarantine_declaration_cannot_substitute_for_row_exclusion():
    p = synthetic_payload()
    p["source_contract"]["roles"]["returns"]["known_error_status"] = "quarantined_declared"
    with pytest.raises(ValueError, match="explicit v2 exclusion receipt"):
        audit(p)


def test_v2_no_declared_known_errors_does_not_assert_no_errors():
    p = with_v2_quarantine(synthetic_payload())
    source = audit(p)["source_admission"]
    assert source["quarantine"] == {
        "status": "declared_exclusions_absent_from_admitted_rows",
        "excluded_source_receipts": 0, "excluded_input_rows": 0,
        "all_known_errors_independently_identified": False, "source_truth_verified": False,
    }
    assert source["source_correctness_verified"] is False


def test_v2_valid_exclusions_withhold_nothing_and_do_not_change_metrics():
    p = with_v2_quarantine(synthetic_payload())
    old = audit(synthetic_payload())
    declare_quarantine(p, "returns", receipts=("b" * 64,), rows=("e" * 64,))
    result = audit(p)
    assert result["metrics"] == old["metrics"]
    q = result["source_admission"]["quarantine"]
    assert q["excluded_source_receipts"] == q["excluded_input_rows"] == 1
    assert not q["all_known_errors_independently_identified"]
    assert result["source_admission"]["role_support"]["returns"]["quarantine_declarations"] == {
        "excluded_source_receipts": 1, "excluded_input_rows": 1}
    assert result["source_admission"]["commercial_release_cleared"] is False


def test_known_bad_source_receipt_refused_in_same_and_other_role():
    # A role-level declaration cannot accidentally leave a second operand using
    # a source file that was quarantined in the original role.
    p = with_v2_quarantine(synthetic_payload())
    declare_quarantine(p, "returns", receipts=(D,))
    with pytest.raises(ValueError, match="quarantined source receipt"):
        audit(p)
    p = with_v2_quarantine(synthetic_payload())
    for r in p["source_contract"]["roles"]["returns"]["records"]:
        r["source_receipt_sha256"] = "b" * 64
    declare_quarantine(p, "returns", receipts=(D,))
    with pytest.raises(ValueError, match="weights includes a quarantined"):
        audit(p)


def test_known_bad_input_row_refused_even_with_new_source_receipt():
    p = with_v2_quarantine(synthetic_payload())
    rec = p["source_contract"]["roles"]["returns"]["records"][1]
    bad_row = rec["row_sha256"]
    rec["source_receipt_sha256"] = "b" * 64
    declare_quarantine(p, "returns", rows=(bad_row,))
    with pytest.raises(ValueError, match="quarantined source receipt or input row"):
        audit(p)


def test_declared_corrected_replacement_with_new_bytes_and_row_can_replay():
    p = with_v2_quarantine(synthetic_payload())
    rec = p["source_contract"]["roles"]["returns"]["records"][1]
    old_row = rec["row_sha256"]
    p["returns"][1][0] = .03
    rec["row_sha256"] = _row_digest("returns", p["dates"][1], p["assets"], p["returns"][1])
    rec["source_receipt_sha256"] = "b" * 64
    declare_quarantine(p, "returns", rows=(old_row,))
    result = audit(p)
    assert result["metrics"]["net"]["total_return"] != audit(synthetic_payload())["metrics"]["net"]["total_return"]
    assert not result["source_admission"]["source_correctness_verified"]


@pytest.mark.parametrize("changes",[
    {"excluded_source_receipt_sha256":[],"excluded_input_row_sha256":[]},
    {"excluded_source_receipt_sha256":["b"*64,"b"*64]},
    {"excluded_source_receipt_sha256":["B"*64]},
    {"excluded_input_row_sha256":["bad"]},
    {"excluded_input_row_sha256":("e"*64,)},
    {"review_receipt_sha256":None},
    {"undeclared_field":True},
])
def test_v2_quarantine_receipt_malformed_fails_closed(changes):
    p = with_v2_quarantine(synthetic_payload())
    declare_quarantine(p,"returns",receipts=("b"*64,))
    p["source_contract"]["roles"]["returns"]["quarantine"].update(changes)
    with pytest.raises(ValueError):
        audit(p)


def test_v2_incomplete_or_inconsistent_declaration_refused():
    p = with_v2_quarantine(synthetic_payload())
    info=p["source_contract"]["roles"]["returns"]
    info["known_error_status"]="quarantined_declared"
    with pytest.raises(ValueError):
        audit(p)
    p=with_v2_quarantine(synthetic_payload())
    declare_quarantine(p,"returns",receipts=("b"*64,))
    p["source_contract"]["roles"]["returns"]["known_error_status"]="none_declared"
    with pytest.raises(ValueError):
        audit(p)
    p=with_v2_quarantine(synthetic_payload())
    del p["source_contract"]["roles"]["returns"]["quarantine"]
    with pytest.raises(ValueError):
        audit(p)
    p=synthetic_payload()
    p["source_contract"]["schema"]=[]
    with pytest.raises(ValueError):
        audit(p)


def test_shared_exclusion_digests_counted_once_not_distinct_errors():
    p = with_v2_quarantine(synthetic_payload())
    declare_quarantine(p,"returns",receipts=("b"*64,))
    declare_quarantine(p,"benchmark_returns",receipts=("b"*64,))
    assert audit(p)["source_admission"]["quarantine"]["excluded_source_receipts"]==1
