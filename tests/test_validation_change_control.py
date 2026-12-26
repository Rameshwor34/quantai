"""Generated native receipts only; no actual account or market data."""
import json
from pathlib import Path

import pytest

from quantai.multicurrency.intake import receipt_bytes as portfolio_receipt
from quantai.paper.model import canonical
from quantai.research.executed_fill_intake import receipt_bytes as ledger_receipt
from quantai.research.external_forecast_validation import receipt_bytes as forecast_receipt
from quantai.research.external_strategy_validation import receipt_bytes as strategy_receipt
from quantai.research.validation_change_control import (
    FAMILIES,
    SCHEMA,
    classify,
    digest,
    evidence,
    persist,
    receipt_bytes,
    review,
)

FIXTURES = Path(__file__).parent / "fixtures"
STRATEGY = b"date,strategy_return,benchmark_return\n2026-01-02,0.01,0.02\n2026-01-05,-0.03,0.01\n"
STRATEGY_CHANGED = STRATEGY.replace(b"-0.03", b"-0.02")


def generated_sources():
    return {
        "forecast": (FIXTURES / "external_forecasts_synthetic.txt").read_bytes(),
        "portfolio": (FIXTURES / "private_portfolio_table_native_synthetic.json").read_bytes(),
        "ledger": (FIXTURES / "executed_fill_ledger_synthetic.json").read_bytes(),
    }


def write_revision(path, number, parent_pin, blobs, changes=None):
    changes = changes or {}
    path.parent.mkdir(exist_ok=True)
    slots = {}
    for kind in FAMILIES:
        blob = blobs.get(kind)
        name = f"{kind}.json" if blob is not None else None
        if blob is not None:
            (path.parent / name).write_bytes(blob)
        slots[kind] = {
            "evidence_file": name, "evidence_sha256": digest(blob) if blob else None,
            "issue": "none", "retest": "not_requested",
            "reviewer": "declared_ready", **changes.get(kind, {}),
        }
    manifest = {"schema": SCHEMA, "revision": number, "prior_revision_sha256": parent_pin, "families": slots}
    raw = canonical(manifest) + b"\n"
    path.write_bytes(raw)
    return digest(raw)


def make_case(root):
    sources = generated_sources()
    ledger_source = sources["ledger"]
    native = {
        "strategy": strategy_receipt(STRATEGY, basis="net", clock="business_daily"),
        "forecast": forecast_receipt(sources["forecast"], horizon_minutes=60,
                                     as_of="2024-02-01T00:00:00Z", block_length=2),
        "portfolio": portfolio_receipt(sources["portfolio"]),
        "ledger": ledger_receipt(ledger_source, expected_source_sha256=digest(ledger_source)),
    }
    next_native = {**native}
    next_native["strategy"] = strategy_receipt(STRATEGY_CHANGED, basis="net", clock="business_daily")
    next_native["forecast"] = forecast_receipt(sources["forecast"], horizon_minutes=60,
                                               as_of="2024-02-02T00:00:00Z", block_length=2)
    del next_native["ledger"]
    first = root / "prior" / "revision.json"
    second = root / "current" / "revision.json"
    p1 = write_revision(first, 1, None, native, {"strategy": {"issue": "coverage", "retest": "pending"}})
    p2 = write_revision(second, 2, p1, next_native, {
        "strategy": {"issue": "changed_data", "retest": "declared_completed"},
        "forecast": {"issue": "changed_declarations", "retest": "pending"},
        "ledger": {"reviewer": "not_declared"},
    })
    return first, p1, second, p2, native


@pytest.fixture
def case(tmp_path):
    return make_case(tmp_path)


def rows(case):
    return {h["family"]: h for h in review(*case[:4])["family_histories"]}


def test_mixed_history(case):
    h = rows(case)
    assert h["strategy"]["revision_1"]["decision"] == "blocked"
    assert h["strategy"]["revision_2"]["decision"] == "accepted_for_review"
    assert h["strategy"]["revision_2"]["change"] == "input_changed"
    assert h["forecast"]["revision_2"]["change"] == "declarations_changed"
    assert h["forecast"]["revision_2"]["decision"] == "blocked"
    assert h["portfolio"]["revision_2"]["change"] == "identical_receipt"
    assert h["portfolio"]["revision_2"]["decision"] == "accepted_for_review"
    assert h["ledger"]["revision_2"]["change"] == "removed"
    assert h["ledger"]["revision_2"]["decision"] == "blocked"
    assert h["ledger"]["revision_1"]["native_receipt_sha256"] == digest(case[4]["ledger"])


def test_exact_repeat_redaction(case):
    raw = receipt_bytes(*case[:4])
    assert raw == receipt_bytes(*case[:4])
    for forbidden in (b"SYN0", b"2026-01-02", b"revision.json", b"strategy.json",
                      b"computed_closing", b"nav_base_minor", b"benchmark_return", b"input_sha"):
        assert forbidden not in raw
    body = json.loads(raw)
    assert not any(body["assertions"].values())
    assert all(not v.get("score") for v in body["family_histories"])
    pin = body.pop("content_sha256")
    assert pin == digest(canonical(body))


@pytest.mark.parametrize("kind", FAMILIES)
def test_native_families(case, kind):
    raw = case[4][kind]
    assert evidence(kind, raw, digest(raw))["receipt_sha"] == digest(raw)


@pytest.mark.parametrize("kind", FAMILIES)
def test_native_pin_and_wrong_family(case, kind):
    raw = case[4][kind]
    with pytest.raises(ValueError):
        evidence(kind, raw, "0"*64)
    other = next(k for k in FAMILIES if k != kind)
    with pytest.raises(ValueError):
        evidence(other, raw, digest(raw))


def test_repin_does_not_bypass_inner_checksum(case):
    raw = case[4]["strategy"]
    body = json.loads(raw)
    body["coverage"]["observations"] = 99
    changed = canonical(body) + b"\n"
    with pytest.raises(ValueError):
        evidence("strategy", changed, digest(changed))


@pytest.mark.parametrize("bad", ["../private.json", "CON.json", "C:/private.json", "x.csv"])
def test_invalid_path_even_repinned(case, bad):
    a, pin1, b, _, _ = case
    doc = json.loads(b.read_bytes())
    doc["families"]["strategy"]["evidence_file"] = bad
    raw = canonical(doc) + b"\n"
    b.write_bytes(raw)
    with pytest.raises(ValueError):
        review(a, pin1, b, digest(raw))


def test_parent_link_required(case):
    a, pin1, b, _, _ = case
    doc = json.loads(b.read_bytes())
    doc["prior_revision_sha256"] = "1"*64
    raw = canonical(doc) + b"\n"
    b.write_bytes(raw)
    with pytest.raises(ValueError):
        review(a, pin1, b, digest(raw))


def test_replacement_prior_or_current_denied(case):
    a, pin1, b, pin2, _ = case
    a.write_bytes(a.read_bytes() + b" ")
    with pytest.raises(ValueError):
        review(a, pin1, b, pin2)


def test_evidence_replacement_denied(case):
    a, pin1, b, pin2, _ = case
    (b.parent / "strategy.json").write_bytes((a.parent / "strategy.json").read_bytes())
    with pytest.raises(ValueError):
        review(a, pin1, b, pin2)


def test_unchanged_is_not_remediation(case):
    raw = case[4]["strategy"]
    facts = evidence("strategy", raw, digest(raw))
    prior = {"facts": facts, "issue": "coverage", "retest": "pending", "reviewer": "declared_ready"}
    curr = {**prior, "issue": "none", "retest": "declared_completed"}
    assert classify(prior, curr)["decision"] == "blocked"


def test_same_input_receipt_change_requires_investigation(case):
    raw = case[4]["strategy"]
    facts = evidence("strategy", raw, digest(raw))
    a = {"facts": facts, "issue": "none", "retest": "not_requested", "reviewer": "declared_ready"}
    b = {**a, "facts": {**facts, "receipt_sha": "1"*64}, "issue": "changed_method",
         "retest": "declared_completed"}
    result = classify(a, b)
    assert result["decision"] == "blocked"
    assert result["change"] == "receipt_only_changed"


@pytest.mark.parametrize("issue", ["rights_unresolved", "unknown"])
def test_retest_cannot_clear_unknown_rights(case, issue):
    raw = case[4]["strategy"]
    facts = evidence("strategy", raw, digest(raw))
    current = {"facts": facts, "issue": issue, "retest": "declared_completed", "reviewer": "declared_ready"}
    assert classify(None, current)["decision"] == "blocked"


def test_withheld_portfolio():
    source = json.loads(generated_sources()["portfolio"])
    source["positions"][0]["mark"] = None
    raw = portfolio_receipt(canonical(source))
    facts = evidence("portfolio", raw, digest(raw))
    assert facts["support"] == "support_withheld"
    current = {"facts": facts, "issue": "coverage", "retest": "declared_completed", "reviewer": "declared_ready"}
    assert classify(None, current)["decision"] == "blocked"


def test_no_overwrite(case, tmp_path):
    out = tmp_path / "report.json"
    raw = receipt_bytes(*case[:4])
    persist(out, raw)
    with pytest.raises(FileExistsError):
        persist(out, b"replacement")
    assert out.read_bytes() == raw


@pytest.mark.parametrize("issue", ["rights_unresolved", "unknown"])
def test_unresolved_prior_cannot_be_silently_cleared(case, issue):
    raw = case[4]["strategy"]
    facts = evidence("strategy", raw, digest(raw))
    prior = {"facts": facts, "issue": issue, "retest": "pending", "reviewer": "declared_ready"}
    changed = strategy_receipt(STRATEGY_CHANGED, basis="net", clock="business_daily")
    current = {"facts": evidence("strategy", changed, digest(changed)), "issue": "changed_data",
               "retest": "declared_completed", "reviewer": "declared_ready"}
    result = classify(prior, current)
    assert result["decision"] == "blocked"
    assert "prior_rights_or_unknown_issue_requires_independent_review" in result["required_actions"]


def test_missing_evidence_stays_unknown():
    row = {"facts": None, "issue": "unknown", "retest": "not_requested", "reviewer": "not_declared"}
    result = classify(None, row)
    assert result["decision"] == "unknown" and result["native_receipt_sha256"] is None


def test_duplicate_manifest_keys_denied(case):
    a, pin1, b, _, _ = case
    raw = b.read_bytes().replace(b'"revision":2', b'"revision":2,"revision":2')
    b.write_bytes(raw)
    with pytest.raises(ValueError):
        review(a, pin1, b, digest(raw))
