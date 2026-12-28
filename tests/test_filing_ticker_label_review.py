from copy import deepcopy

import pytest

from quantai.data.filing_ticker_label_review import filing_ticker_label_review


def fixture():
    t = "2024-05-01T12:00:00Z"
    ids = [
        {
            "id": "fund",
            "cik": "0000000001",
            "kind": "fund_class",
            "series": "S000000001",
            "contract": "C000000001",
            "class_label": "Fictitious fund",
            "venue": "Venue A",
        },
        {
            "id": "equity",
            "cik": "0000000002",
            "kind": "equity_class",
            "series": None,
            "contract": None,
            "class_label": "Class A",
            "venue": "Venue B",
        },
    ]

    def filing(id, identity, accession, period, filed, accepted, symbol, basis):
        return dict(
            id=id,
            identity=identity,
            accession=accession,
            period_end=period,
            filed_on=filed,
            accepted_label=accepted,
            symbol=symbol,
            label_basis=basis,
            recorded_at=t,
            source_ref="generated",
        )

    def notice(id, key, state, old, new, effective, label):
        return dict(
            id=id,
            identity=key,
            state=state,
            old_symbol=old,
            new_symbol=new,
            effective_day=effective,
            document_label_day=label,
            recorded_at=t,
            source_ref="generated",
        )

    return {
        "scope": "fictional_documentary_ticker_labels",
        "reviewed_at": t,
        "identities": ids,
        "filings": [
            filing(
                "F1",
                "fund",
                "0000000001-21-000001",
                "2021-09-30",
                "2021-11-29",
                "2021-11-29 15:15:07",
                "SAME",
                "edgar_class_contract_header",
            ),
            filing(
                "F2",
                "fund",
                "0000000001-22-000002",
                "2021-12-31",
                "2022-02-28",
                "2022-02-28 15:48:55",
                "FUND",
                "edgar_class_contract_header",
            ),
            filing(
                "F3",
                "equity",
                "0000000002-23-000003",
                "2022-12-31",
                "2023-02-02",
                "2023-02-01 20:26:31",
                "SAME",
                "filing_cover_security_class",
            ),
        ],
        "notices": [
            notice("N1", "fund", "announced", "SAME", "FUND", "2022-01-31", "2022-01-14"),
            notice("N2", "fund", "confirmed", "SAME", "FUND", "2022-01-31", None),
            notice("N3", "equity", "announced", "EQUITY", "PLANNED", "2021-12-01", "2021-10-28"),
            notice("N4", "equity", "confirmed", "EQUITY", "SAME", "2022-06-09", "2023-02-02"),
        ],
    }


def test_period_end_mismatch_and_reuse():
    result = filing_ticker_label_review(fixture())
    assert result["filing_label_count"] == 3
    assert result["multi_identity_ticker_labels"] == [{"symbol": "SAME", "identities": ["equity", "fund"]}]
    assert len(result["post_period_new_label_warnings"]) == 1
    w = result["post_period_new_label_warnings"][0]
    assert w["filing_id"] == "F2"
    assert w["period_to_effective_days"] == 31
    assert w["effective_to_filing_days"] == 28
    assert w["period_to_filing_days"] == 59
    assert w["symbol"] == "FUND"
    assert result["filing_acceptance_day_differences"] == [
        {"filing_id": "F3", "filing_minus_accepted_calendar_days": 1}
    ]
    assert result["point_in_time_mapping_admitted"] is False
    assert result["historical_receipt_verified"] is False


def test_plan_not_effective_without_confirmation():
    p = fixture()
    p["notices"].pop(1)
    r = filing_ticker_label_review(p)
    assert not r["post_period_new_label_warnings"]
    assert r["announced_notices"][0]["status"] == "not_confirmed_in_supplied_evidence"
    assert all(n["status"] != "documented_matching_confirmation" for n in r["announced_notices"])


def test_confirmed_plan_exact_match_not_alternative():
    r = filing_ticker_label_review(fixture())
    status = {n["id"]: n["status"] for n in r["announced_notices"]}
    assert status == {"N1": "documented_matching_confirmation", "N3": "not_confirmed_in_supplied_evidence"}


def test_later_observation_not_used():
    p = fixture()
    p["notices"][1]["recorded_at"] = "2024-05-01T12:00:01Z"
    r = filing_ticker_label_review(p)
    assert not r["post_period_new_label_warnings"]
    assert r["excluded_later_records"] == 1


def test_same_day_transition_is_withheld():
    p = fixture()
    p["filings"][1]["period_end"] = "2022-01-31"
    r = filing_ticker_label_review(p)
    assert not r["post_period_new_label_warnings"]
    assert r["same_day_boundary_warnings"] == [
        {"filing_id": "F2", "effective_day": "2022-01-31", "notice_id": "N2"}
    ]


@pytest.mark.parametrize(
    "mutation",
    [
        "bad_cik",
        "missing_contract",
        "equity_contract",
        "duplicate_stable",
        "duplicate_record",
        "wrong_basis",
        "bad_symbol",
        "bad_period",
        "bad_acceptance",
        "unknown_identity",
        "bad_state",
        "conflicting_confirmation",
        "future_confirmed",
        "bad_recorded_at",
        "wrong_scope",
    ],
)
def test_invalid_contracts(mutation):
    p = fixture()
    if mutation == "bad_cik":
        p["identities"][0]["cik"] = "1"
    elif mutation == "missing_contract":
        p["identities"][0]["contract"] = None
    elif mutation == "equity_contract":
        p["identities"][1]["contract"] = "C000000001"
    elif mutation == "duplicate_stable":
        x = deepcopy(p["identities"][0])
        x["id"] = "different"
        p["identities"].append(x)
    elif mutation == "duplicate_record":
        p["filings"].append(deepcopy(p["filings"][0]))
    elif mutation == "wrong_basis":
        p["filings"][0]["label_basis"] = "filing_cover_security_class"
    elif mutation == "bad_symbol":
        p["filings"][0]["symbol"] = "S A M E"
    elif mutation == "bad_period":
        p["filings"][0]["period_end"] = "2024-01-01"
    elif mutation == "bad_acceptance":
        p["filings"][0]["accepted_label"] = "2021-11-29T15:15:07Z"
    elif mutation == "unknown_identity":
        p["filings"][0]["identity"] = "unknown"
    elif mutation == "bad_state":
        p["notices"][0]["state"] = "active"
    elif mutation == "conflicting_confirmation":
        x = deepcopy(p["notices"][1])
        x["id"] = "conflict"
        x["new_symbol"] = "OTHER"
        p["notices"].append(x)
    elif mutation == "future_confirmed":
        p["notices"][1]["effective_day"] = "2025-01-01"
    elif mutation == "bad_recorded_at":
        p["filings"][0]["recorded_at"] = "2021-01-01T12:00:00Z"
    else:
        p["scope"] = "verified_live_security_master"
    with pytest.raises(ValueError):
        filing_ticker_label_review(p)


def test_punctuation_not_normalized_or_merged():
    p = fixture()
    p["filings"][2]["symbol"] = "SAME.A"
    r = filing_ticker_label_review(p)
    assert r["multi_identity_ticker_labels"] == []


def test_fund_classes_in_same_registrant_are_distinct():
    p = fixture()
    x = deepcopy(p["identities"][0])
    x["id"] = "other-class"
    x["contract"] = "C000000002"
    p["identities"].append(x)
    row = deepcopy(p["filings"][0])
    row["id"] = "F4"
    row["identity"] = "other-class"
    p["filings"].append(row)
    r = filing_ticker_label_review(p)
    assert r["multi_identity_ticker_labels"] == [
        {"symbol": "SAME", "identities": ["equity", "fund", "other-class"]}
    ]


def test_late_filing_label_not_admitted_into_review():
    p = fixture()
    p["filings"][2]["recorded_at"] = "2024-05-01T12:00:01Z"
    r = filing_ticker_label_review(p)
    assert r["filing_label_count"] == 2
    assert r["excluded_later_records"] == 1
    assert r["multi_identity_ticker_labels"] == []


def test_equivalent_confirmation_duplicates_order_independent():
    p = fixture()
    row = deepcopy(p["notices"][1])
    row["id"] = "N5"
    p["notices"].append(row)
    first = filing_ticker_label_review(p)
    p["filings"].reverse()
    p["notices"].reverse()
    second = filing_ticker_label_review(p)
    assert first == second
    assert first["confirmed_notice_count"] == 3
    assert first["confirmed_transition_count"] == 2


def test_acceptance_native_calendar_day_difference_not_receipt():
    p = fixture()
    p["filings"][2]["accepted_label"] = "2023-02-03 10:00:00"
    r = filing_ticker_label_review(p)
    assert r["filing_acceptance_day_differences"] == [
        {"filing_id": "F3", "filing_minus_accepted_calendar_days": -1}
    ]
    assert r["historical_receipt_verified"] is False


def test_filing_day_equal_effective_is_intraday_boundary_not_proof():
    p = fixture()
    p["filings"][1]["filed_on"] = "2022-01-31"
    p["filings"][1]["accepted_label"] = "2022-01-31 12:00:00"
    r = filing_ticker_label_review(p)
    assert not r["post_period_new_label_warnings"]
    assert r["same_day_boundary_warnings"] == [
        {"filing_id": "F2", "effective_day": "2022-01-31", "notice_id": "N2"}
    ]


def test_pinned_cli_from_independent_workdir(tmp_path):
    import json
    import subprocess
    import sys
    from hashlib import sha256
    from pathlib import Path

    root = Path(__file__).parents[1]
    cli = [sys.executable, "-I", str(root / "scripts/audit_filing_ticker_labels.py"), "--input"]
    fixture_path = root / "scripts/fixtures/filing_ticker_label_review.synthetic.json"
    digest = sha256(fixture_path.read_bytes()).hexdigest()
    args = cli + [str(fixture_path), "--expected-input-sha256", digest]
    result = subprocess.check_output(args, cwd=tmp_path)
    assert json.loads(result) == filing_ticker_label_review(fixture())
    args[-1] = "0" * 64
    error = subprocess.run(args, cwd=tmp_path, capture_output=True)
    assert error.returncode == 2 and not error.stdout
