"""Generated event-type and explicit basis reconciliation, not tax advice."""
from __future__ import annotations

import copy
import hashlib

import pytest

from quantai.paper_dividend_distribution.model import V2, parse_fixture
from quantai.paper_dividend_distribution.review import study
from quantai.quote_stream.model import canonical
from tests.test_paper_dividend_distribution import fixture


def v2_fixture():
    d=fixture()
    d["schema"]=V2
    d["actions"][0]["ex_at"]="2026-01-05T14:00:09Z"
    d["actions"][1]["ex_at"]="2026-01-05T14:00:40Z"
    for review in d["reviews"]:
        for scope in review["coverage"].values():
            scope.update(classification="complete_generated_scope",basis="complete_generated_scope")
    events=[
        {"kind":"classification","id":"uc","action":"generated-usd","source_at":"2026-01-05T14:00:30Z","observed_at":"2026-01-05T14:00:30Z",
         "currency":"USD","distribution_type":"return_of_capital"},
        {"kind":"classification","id":"ec","action":"generated-eur-jpy","source_at":"2026-01-05T14:00:31Z","observed_at":"2026-01-05T14:00:31Z",
         "currency":"EUR","distribution_type":"special_cash_income"},
        {"kind":"basis_statement","id":"ub","action":"generated-usd","source_at":"2026-01-05T14:00:34Z","observed_at":"2026-01-05T14:00:34Z",
         "currency":"USD","basis_before_minor":600,"basis_reduction_minor":600,"basis_after_minor":0},
        {"kind":"basis_statement","id":"eb","action":"generated-eur-jpy","source_at":"2026-01-05T14:00:35Z","observed_at":"2026-01-05T14:00:35Z",
         "currency":"EUR","basis_before_minor":5000,"basis_reduction_minor":0,"basis_after_minor":5000}]
    for event in events:
        event["ordinal"]=len(d["events"])+1
        d["events"].append(event)
    complete=copy.deepcopy(d["reviews"][-2]["coverage"])
    d["reviews"] += [{"id":"classification-observed","at":"2026-01-05T14:00:32Z","through_ordinal":14,"coverage":complete},
                     {"id":"basis-observed","at":"2026-01-05T14:00:36Z","through_ordinal":16,"coverage":copy.deepcopy(complete)}]
    return d


def run(d):
    return study(d,hashlib.sha256(canonical(d)+b"\n").hexdigest())


def test_separate_capital_and_special_income_basis_no_tax_inference():
    d=v2_fixture()
    out=run(d)
    assert out["schema"].endswith(".v2")
    before=out["reviews"][-2]["actions"][0]
    assert before["declared_distribution_type"]=="return_of_capital"
    assert before["reconciled_basis_after_minor"] is None
    a,b=out["reviews"][-1]["actions"]
    assert a["basis_status"]==b["basis_status"]=="reconciled"
    assert a["reconciled_basis_before_minor"]==600 and a["reconciled_basis_after_minor"]==0
    assert a["unallocated_stated_capital_distribution_minor"]==400
    assert a["tax_treatment_inferred"] is a["ex_date_eligibility_inferred"] is False
    assert b["declared_distribution_type"]=="special_cash_income"
    assert b["ex_at"]>b["scheduled_pay_at"]
    assert b["reconciled_basis_after_minor"]==5000 and b["reconciled_basis_reduction_minor"]==0
    assert b["observed_payout_claim_minor"]==1280


def test_wrong_basis_statement_or_income_reduction_withholds():
    d=v2_fixture()
    d["events"][-2]["basis_after_minor"]=1
    assert run(d)["reviews"][-1]["actions"][0]["basis_status"]=="basis_arithmetic_mismatch"
    d=v2_fixture()
    d["events"][-1].update(basis_reduction_minor=1,basis_after_minor=4999)
    assert run(d)["reviews"][-1]["actions"][1]["basis_status"]=="basis_classification_or_amount_mismatch"


def test_late_classification_prefix_and_partial_support():
    d=v2_fixture()
    r=run(d)
    assert r["reviews"][0]["actions"][0]["declared_distribution_type"] is None
    early=r["reviews"][0]
    d["events"][-2]["basis_after_minor"]=1
    assert run(d)["reviews"][0]==early
    d=v2_fixture()
    d["reviews"][-1]["coverage"]["generated-usd"]["classification"]="partial_generated_scope"
    a=run(d)["reviews"][-1]["actions"][0]
    assert a["declared_distribution_type"] is None and a["reconciled_basis_after_minor"] is None


def test_basis_clock_and_declared_currency_must_match():
    d=v2_fixture()
    d["events"][-2]["source_at"]="2026-01-05T14:00:19Z"
    assert run(d)["reviews"][-1]["actions"][0]["basis_status"]=="basis_clock_unsupported"
    d=v2_fixture()
    d["events"][-2]["currency"]="EUR"
    with pytest.raises(ValueError,match="scope"):
        parse_fixture(d)


def test_v1_output_remains_separate():
    result=run(fixture())
    assert result["schema"].endswith(".v1") and "declared_distribution_type" not in result["reviews"][-1]["actions"][0]
