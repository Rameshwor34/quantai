"""Generated private handoff fixtures; no real account or market data."""

import json
from pathlib import Path

import pytest

from quantai.multicurrency.intake import receipt_bytes as portfolio_receipt
from quantai.paper.model import canonical
from quantai.research import cross_family_preflight as preflight
from quantai.research.executed_fill_intake import receipt_bytes as ledger_receipt
from quantai.research.external_forecast_validation import receipt_bytes as forecast_receipt
from quantai.research.external_strategy_validation import receipt_bytes as strategy_receipt
from quantai.research.intake_validation_handoff import (
    FAMILY,
    SCHEMA,
    handoff,
    persist,
    receipt_bytes,
)
from quantai.research.validation_change_control import digest

FIX = Path(__file__).parent / "fixtures"
SOURCE = {
    "strategy": "import_preflight_strategy_synthetic.txt",
    "forecast": "external_forecasts_synthetic.txt",
    "portfolio": "private_portfolio_table_native_synthetic.json",
    "fill": "executed_fill_ledger_synthetic.json",
}


def supplied(family):
    source = (FIX / SOURCE[family]).read_bytes()
    metadata = (FIX / f"import_preflight_{family}_metadata_synthetic.json").read_bytes()
    return source, metadata


def native(family, source, metadata):
    dec = json.loads(metadata)["declarations"]
    if family == "strategy":
        return strategy_receipt(source, basis=dec["basis"], clock=dec["clock"])
    if family == "forecast":
        return forecast_receipt(source, horizon_minutes=dec["horizon_minutes"], as_of=dec["as_of_utc"],
                                block_length=dec["block_length_issue_clusters"])
    if family == "portfolio":
        return portfolio_receipt(source)
    return ledger_receipt(source, expected_source_sha256=digest(source))


def make_case(root, family="strategy", *, with_inputs=True, alternate_source=None, alternate_metadata=None,
              native_source=None, native_metadata=None, preflight_source=None, preflight_metadata=None,
              revision=1, prior=None):
    root.mkdir(exist_ok=True)
    source, metadata = supplied(family)
    psource = preflight_source if preflight_source is not None else source
    pmetadata = preflight_metadata if preflight_metadata is not None else metadata
    pre = preflight.receipt_bytes(psource, expected_family=family, metadata=pmetadata,
                                  expected_source_sha256=digest(psource),
                                  expected_metadata_sha256=digest(pmetadata))
    n = native(family, source if native_source is None else native_source,
               metadata if native_metadata is None else native_metadata)

    def local(name, blob):
        (root / name).write_bytes(blob)
        return {"file": name, "sha256": digest(blob)}

    doc = {
        "schema": SCHEMA, "family": family, "revision": revision,
        "prior_handoff": local("prior.json", prior) if prior else None,
        "preflight_receipt": local("preflight.json", pre), "native_receipt": local("native.json", n),
        "source": local("source.txt", source if alternate_source is None else alternate_source) if with_inputs else None,
        "metadata": local("metadata.json", metadata if alternate_metadata is None else alternate_metadata)
        if with_inputs else None,
    }
    raw = canonical(doc) + b"\n"
    path = root / "manifest.json"
    path.write_bytes(raw)
    return path, digest(raw)


@pytest.mark.parametrize("family", FAMILY)
def test_all_four_native_families(tmp_path, family):
    case = make_case(tmp_path, family)
    result = handoff(*case)
    assert result["decision"] == "packaged_for_review_only"
    assert result["links"]["supplied_source_vs_native_input"] == "supplied_source_matches_native_input_digest_only"
    assert result["links"]["supplied_preflight_diagnostic_replay"] == "supplied_inputs_reproduce_redacted_diagnostics_only"
    assert result["links"]["original_preflight_source_identity"] == "unknown_redacted_by_design"
    assert result["links"]["native_metadata_byte_identity"] == "unknown_no_native_metadata_digest"
    if family in ("strategy", "forecast"):
        assert result["links"]["native_vs_supplied_metadata_declarations"] == "all_declared_fields_equal_not_metadata_identity"
    elif family == "portfolio":
        assert result["links"]["native_vs_supplied_metadata_declarations"] == "shared_subset_equal_remaining_unknown"
    else:
        assert result["links"]["native_vs_supplied_metadata_declarations"] == "unknown_native_receipt_does_not_carry_declared_fields"
    assert not any(result["assertions"].values())


def test_same_length_diagnostic_collision_not_match(tmp_path):
    source, _ = supplied("strategy")
    alternative = source.replace(b"0.01", b"0.09")
    assert len(source) == len(alternative) and source != alternative
    result = handoff(*make_case(tmp_path, alternate_source=alternative))
    assert result["links"]["supplied_preflight_diagnostic_replay"] == "supplied_inputs_reproduce_redacted_diagnostics_only"
    assert result["links"]["supplied_source_vs_native_input"] == "supplied_source_differs_from_native_input"
    assert result["decision"] == "blocked"


def test_original_source_identity_unknown_even_with_collision(tmp_path):
    source, _ = supplied("strategy")
    result = handoff(*make_case(tmp_path, preflight_source=source.replace(b"0.01", b"0.09")))
    assert result["decision"] == "packaged_for_review_only"
    assert result["links"]["original_preflight_source_identity"] == "unknown_redacted_by_design"
    assert result["assertions"]["original_preflight_source_identity_established"] is False


def test_without_originals_no_link(tmp_path):
    result = handoff(*make_case(tmp_path, with_inputs=False))
    assert result["decision"] == "review_inputs_requested"
    assert result["links"]["recorded_source_length_comparison"] == "equal_lengths_not_identity"
    assert result["links"]["supplied_source_vs_native_input"] == "unknown_no_original_preflight_source_digest"


def test_different_length_detectable_without_originals(tmp_path):
    source, _ = supplied("strategy")
    result = handoff(*make_case(tmp_path, with_inputs=False, native_source=source.replace(b"0.01", b"0.011")))
    assert result["links"]["recorded_source_length_comparison"] == "different_recorded_source_lengths"
    assert result["decision"] == "blocked"


def test_metadata_shared_declaration_mismatch(tmp_path):
    _, metadata = supplied("strategy")
    different = metadata.replace(b'"net"', b'"gross"')
    result = handoff(*make_case(tmp_path, native_metadata=different))
    assert result["links"]["native_vs_supplied_metadata_declarations"] == "shared_declarations_mismatch"
    assert result["decision"] == "blocked"


def test_preflight_blocked_not_cured_by_native_receipt(tmp_path):
    source, _ = supplied("strategy")
    result = handoff(*make_case(tmp_path, preflight_source=source.replace(b"strategy_return", b"unrecognized_field")))
    assert result["decision"] == "blocked"
    assert "resolve_preflight_blockers" in result["required_actions"]
    assert "resolve_preflight_diagnostic_replay_mismatch" in result["required_actions"]


def test_unknown_rights(tmp_path):
    _, metadata = supplied("strategy")
    altered = metadata.replace(b"user_owned_or_authorized", b"unknown_or_not_verified")
    result = handoff(*make_case(tmp_path, preflight_metadata=altered, alternate_metadata=altered))
    assert "review_declared_source_rights" in result["required_actions"]
    assert result["decision"] == "blocked"


def test_revision_lineage(tmp_path):
    old = make_case(tmp_path / "one")
    prior = receipt_bytes(*old)
    new = make_case(tmp_path / "two", revision=2, prior=prior)
    result = handoff(*new)
    assert result["revision"] == 2 and result["prior_handoff_receipt_sha256"] == digest(prior)
    assert receipt_bytes(*new) == receipt_bytes(*new)


def test_wrong_family_predecessor(tmp_path):
    old = make_case(tmp_path / "one", "fill")
    new = make_case(tmp_path / "two", revision=2, prior=receipt_bytes(*old))
    with pytest.raises(ValueError):
        handoff(*new)


def test_missing_predecessor(tmp_path):
    with pytest.raises(ValueError):
        handoff(*make_case(tmp_path, revision=2))


@pytest.mark.parametrize("slot", ["source", "metadata", "preflight_receipt", "native_receipt"])
def test_replaced_bytes_refused(tmp_path, slot):
    path, sha = make_case(tmp_path)
    target = path.parent / json.loads(path.read_bytes())[slot]["file"]
    target.write_bytes(target.read_bytes() + b" ")
    with pytest.raises(ValueError):
        handoff(path, sha)


def test_wrong_family_refused_even_if_repinned(tmp_path):
    a, _ = make_case(tmp_path / "one", "forecast")
    b, _ = make_case(tmp_path / "two")
    other = (a.parent / "native.json").read_bytes()
    (b.parent / "native.json").write_bytes(other)
    doc = json.loads(b.read_bytes())
    doc["native_receipt"]["sha256"] = digest(other)
    new = canonical(doc) + b"\n"
    b.write_bytes(new)
    with pytest.raises(ValueError):
        handoff(b, digest(new))


def test_unsafe_source_path(tmp_path):
    path, _ = make_case(tmp_path)
    obj = json.loads(path.read_bytes())
    obj["source"]["file"] = "../private.txt"
    raw = canonical(obj) + b"\n"
    path.write_bytes(raw)
    with pytest.raises(ValueError):
        handoff(path, digest(raw))


def test_redaction_and_no_overwrite(tmp_path):
    case = make_case(tmp_path)
    raw = receipt_bytes(*case)
    assert raw == receipt_bytes(*case)
    for text in (b"2026-01-02", b"0.005", b"source.txt", b"native.json", b"calendar_daily", b"input_sha256"):
        assert text not in raw
    assert digest(supplied("strategy")[0]).encode() not in raw
    out = tmp_path / "receipt.json"
    persist(out, raw)
    with pytest.raises(FileExistsError):
        persist(out, b"replacement")
    assert out.read_bytes() == raw


def test_native_functions_not_dispatched(tmp_path, monkeypatch):
    case = make_case(tmp_path)
    from quantai.research import external_strategy_validation as strategy
    def stop(*args, **kwargs):
        pytest.fail("must not execute strategy scoring")
    monkeypatch.setattr(strategy, "validate_csv", stop)
    assert handoff(*case)["assertions"]["native_validation_dispatched"] is False


def test_reframed_ready_with_mismatch_rejected(tmp_path):
    path, _ = make_case(tmp_path)
    pre = path.parent / "preflight.json"
    b = json.loads(pre.read_bytes())
    del b["body_sha256"]
    b["source"]["pin_status"] = "mismatch"
    raw = canonical({**b, "body_sha256": digest(canonical(b))}) + b"\n"
    pre.write_bytes(raw)
    m = json.loads(path.read_bytes())
    m["preflight_receipt"]["sha256"] = digest(raw)
    encoded = canonical(m) + b"\n"
    path.write_bytes(encoded)
    with pytest.raises(ValueError):
        handoff(path, digest(encoded))


def test_native_withheld_blocks_even_with_matching_source(tmp_path):
    source, _ = supplied("portfolio")
    doc = json.loads(source)
    doc["positions"][0]["mark"] = None
    no_mark = canonical(doc)
    result = handoff(*make_case(tmp_path, "portfolio", alternate_source=no_mark,
                                preflight_source=no_mark, native_source=no_mark))
    assert result["decision"] == "blocked"
    assert "resolve_native_support_or_reconciliation" in result["required_actions"]
