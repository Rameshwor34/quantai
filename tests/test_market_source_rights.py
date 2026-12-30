"""Generated rights declarations only: no provider data, contract, account or license."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.data import market_capture_store as store
from quantai.data import market_source_rights as rights

ROOT = Path(__file__).resolve().parents[1]
AS_OF = "2026-01-02T13:00:00Z"
CAPTURE = "2026-01-02T12:00:20Z"
START = "2026-01-01T00:00:00Z"
SCOPE = {("FICTIONAL", "DEMO")}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def contract(**changes):
    return {
        "schema": rights.SCHEMA, "provider_alias": "FICTIONAL-CONTRACT", "session": "local-demo",
        "source_venues": [{"source": "FICTIONAL", "venue": "DEMO"}],
        "tape_header_sha256": rights.header_sha256(store.parse_tape(tape())),
        "observation_start_utc": START, "observation_end_utc": None,
        "terms_sha256": sha(b"fictional terms"), "permission_sha256": sha(b"fictional permission"),
        "authorization": "operator_declared_reviewed_written", "reviewed_at_utc": START,
        "valid_from_utc": START, "valid_until_utc": None, "revoked_at_utc": None,
        "retention": "durable_nonrevocable_local",
        "permitted_uses": ["local_analysis", "durable_raw_retention", "local_raw_export"],
        **changes,
    }


def encoded(value):
    raw = store.canonical(value)
    return raw, sha(raw)


def inspect(value, **changes):
    raw, pin = encoded(value)
    return rights.review_rights(raw, pin, **{
        "as_of_utc": AS_OF, "session": "local-demo", "source_venues": SCOPE,
        "capture_utc": CAPTURE, "tape_header_sha256": rights.header_sha256(store.parse_tape(tape())),
        "observation_bounds": ("2026-01-02T12:00:01Z", "2026-01-02T12:00:01Z"), **changes,
    })


def tape(sequence=1, second=1):
    return store.canonical({
        "schema": store.SCHEMA, "session": "local-demo", "declaredMaxAgeSeconds": 10,
        "instruments": [{"id": "DEMO-X", "market": "us_equity", "display": "Fictional stock",
                         "venue": "DEMO", "source": "FICTIONAL", "kind": "trade", "unit": "USD",
                         "decimals": 2, "firstSequence": 1}],
        "events": [{"instrument": "DEMO-X", "sequence": sequence, "eventUtc": f"2026-01-02T12:00:{second:02d}Z",
                    "receivedUtc": f"2026-01-02T12:00:{second + 1:02d}Z", "priceTicks": "123"}],
    })


def metadata(value):
    raw, pin = encoded(value)
    return {"rights_record": raw, "expected_rights_sha256": pin, "rights_as_of_utc": AS_OF}


def append(db, raw, value=None, head=store.GENESIS, **changes):
    return store.append(db, raw, expected_raw_sha256=sha(raw), expected_head=head, rights_scope=store.RIGHTS[1],
                        captured_at_utc=CAPTURE, **(metadata(value) if value is not None else {}), **changes)


def replay(db, head, value=None, **kwargs):
    return store.replay(db, expected_head=head, cutoff_utc=CAPTURE,
                        **(metadata(value) if value is not None else {}), **kwargs)


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "capture.sqlite"
    store.initialize(p)
    return p


def test_metadata_only_candidate_and_no_implied_commercial_clearance():
    raw, pin = encoded(contract(permitted_uses=sorted(rights.USES)))
    decision = rights.review_rights(raw, pin, as_of_utc=AS_OF)
    assert decision["route"] == "durable_candidate_needs_exact_capture_binding"
    assert not decision["source_binding_checked"] and not decision["durable_archive_declared"]
    decision = inspect(contract(permitted_uses=sorted(rights.USES)))
    assert decision["durable_archive_declared"] and decision["declared_local_export"]
    for key in ("provider_entitlement_verified", "commercial_access_enabled", "public_display_enabled",
                "raw_redistribution_enabled", "derived_export_enabled", "ai_training_enabled", "revocable_storage_enabled",
                "lawful_access_or_deletion_verified"):
        assert decision[key] is False


@pytest.mark.parametrize(("modification", "reason"), [
    ({"authorization": "unverified"}, "authorization_unverified"),
    ({"reviewed_at_utc": "2026-01-03T00:00:00Z"}, "authority_not_yet_effective_or_reviewed"),
    ({"valid_from_utc": "2026-01-02T12:10:00Z"}, "capture_outside_declared_authority"),
    ({"valid_until_utc": AS_OF}, "authority_expired"),
    ({"valid_until_utc": "2026-01-03T00:00:00Z"}, "durable_retention_not_declared_indefinitely"),
    ({"revoked_at_utc": AS_OF}, "authority_revoked"),
    ({"revoked_at_utc": "2026-01-03T00:00:00Z"}, "durable_retention_not_declared_indefinitely"),
    ({"retention": "unknown"}, "retention_scope_unresolved"),
    ({"permitted_uses": ["durable_raw_retention"]}, "local_analysis_not_declared"),
    ({"permitted_uses": ["local_analysis"]}, "durable_retention_not_declared_indefinitely"),
    ({"session": "wrong"}, "exact_source_binding_mismatch"),
    ({"tape_header_sha256": sha(b"different header")}, "exact_source_binding_mismatch"),
    ({"observation_start_utc": "2026-01-02T12:00:02Z"}, "observation_outside_declared_scope"),
    ({"observation_end_utc": "2026-01-02T12:00:01Z"}, "observation_outside_declared_scope"),
    ({"source_venues": [{"source": "FICTIONAL", "venue": "OTHER"}]}, "exact_source_binding_mismatch"),
    ({"source_venues": [{"source": "FICTIONAL", "venue": "DEMO"}, {"source": "OTHER", "venue": "DEMO"}]},
     "exact_source_binding_mismatch"),
])
def test_durable_declines_unsupported_declarations_without_mutation(db, modification, reason):
    value = contract(**modification)
    decision = inspect(value)
    assert decision["route"] == "blocked" and reason in decision["reasons"]
    original = db.read_bytes()
    with pytest.raises(ValueError, match="rights or capture"):
        append(db, tape(), value)
    assert db.read_bytes() == original
    receipt, payload = replay(db, store.GENESIS)
    assert receipt["batch_count"] == 0 and payload is None


@pytest.mark.parametrize(("retention", "uses", "route"), [
    ("memory_only", ["local_analysis"], "memory_only_no_archive"),
    ("revocable_cache", ["local_analysis", "revocable_raw_cache"], "revocable_store_required_not_implemented"),
])
def test_revocable_and_memory_only_never_persist(db, retention, uses, route):
    value = contract(retention=retention, permitted_uses=uses, valid_until_utc="2026-01-03T00:00:00Z")
    decision = inspect(value)
    assert decision["route"] == route and not decision["durable_archive_declared"]
    assert decision["revocable_storage_enabled"] is False
    before = db.read_bytes()
    with pytest.raises(ValueError, match="rights or capture"):
        append(db, tape(), value)
    assert before == db.read_bytes()


def test_bound_archive_replay_original_metadata_idempotence_and_pin(db):
    value = contract()
    raw = tape()
    first = append(db, raw, value)
    head = first["head_sha256"]
    assert append(db, raw, value, head=head)["status"] == "already_present"
    with sqlite3.connect(db) as conn:
        scope = conn.execute("select rights_scope from capture_batch").fetchone()[0]
    assert scope == rights.BOUND_PREFIX + encoded(value)[1]
    receipt, out = replay(db, head, value)
    assert receipt["rights_scope"] == scope and out == raw
    before = db.read_bytes()
    with pytest.raises(ValueError, match="original pinned rights"):
        replay(db, head)
    modified = contract(permission_sha256=sha(b"different fictional evidence"))
    with pytest.raises(ValueError, match="does not match committed"):
        replay(db, head, modified)
    with pytest.raises(ValueError, match="rights or capture"):
        append(db, tape(2, 3), modified, head=head)
    assert db.read_bytes() == before


def test_export_needs_explicit_separate_declaration(db):
    value = contract(permitted_uses=["local_analysis", "durable_raw_retention"])
    assert inspect(value)["durable_archive_declared"]
    assert inspect(value, export=True)["reasons"] == ["local_raw_export_not_declared"]
    result = append(db, tape(), value)
    assert replay(db, result["head_sha256"], value)[1] == tape()
    with pytest.raises(ValueError, match="rights or capture"):
        replay(db, result["head_sha256"], value, require_export_permission=True)


def test_legacy_unbound_archive_withheld_without_deletion(db):
    raw = tape()
    scope = store.RIGHTS[1]
    head = store._chain_head(1, store.GENESIS, sha(raw), scope, CAPTURE)
    with sqlite3.connect(db) as conn:
        conn.execute("insert into capture_batch values (?,?,?,?,?,?,?)",
                     (1, store.GENESIS, sha(raw), head, scope, CAPTURE, raw))
    before = db.read_bytes()
    with pytest.raises(ValueError, match="legacy unbound"):
        replay(db, head)
    assert before == db.read_bytes()


@pytest.mark.parametrize("mutate", [
    lambda x: x.update(extra="unrecognized"),
    lambda x: x.update(source_venues=[]),
    lambda x: x.update(source_venues=x["source_venues"] * 2),
    lambda x: x.update(permitted_uses=["local_analysis", "local_analysis"]),
    lambda x: x.update(permitted_uses=[{}]),
    lambda x: x.update(permitted_uses=["everything"]),
    lambda x: x.update(permission_sha256="0" * 64),
    lambda x: x.update(terms_sha256="A" * 64),
    lambda x: x.update(valid_from_utc="2026-02-30T00:00:00Z"),
    lambda x: x.update(valid_until_utc="2025-12-31T00:00:00Z"),
    lambda x: x.update(revoked_at_utc="2025-12-31T00:00:00Z"),
    lambda x: x.update(provider_alias={"api_key": "fictional"}),
])
def test_invalid_contracts(mutate):
    value = contract()
    mutate(value)
    raw, pin = encoded(value)
    with pytest.raises(ValueError):
        rights.parse_rights(raw, pin)


@pytest.mark.parametrize("raw", [b'{"schema":"x","schema":"y"}', b'{"x":NaN}', b'{"__proto__":{}}',
                                  b"\xff", b" " * (rights.MAX_RECORD_BYTES + 1)])
def test_invalid_raw_rights(raw):
    with pytest.raises(ValueError):
        rights.parse_rights(raw, sha(raw))


def test_wrong_rights_pin_and_clock(db):
    raw, pin = encoded(contract())
    assert pin != "0" * 64
    with pytest.raises(ValueError, match="pin mismatch"):
        rights.parse_rights(raw, "0" * 64)
    assert "capture_outside_declared_authority" in inspect(
        contract(), as_of_utc="2026-01-02T12:00:00Z")["reasons"]
    with pytest.raises(ValueError, match="rights or capture"):
        append(db, tape())
    assert not inspect(contract(), source_venues=set())["durable_archive_declared"]


def test_cli_metadata_review_durable_append_and_export_denial(db, tmp_path):
    value = contract(permitted_uses=["local_analysis", "durable_raw_retention"])
    raw, pin = encoded(value)
    doc = tmp_path / "declaration.market-rights.json"
    doc.write_bytes(raw)
    source = tmp_path / "source.market-tape.json"
    source.write_bytes(tape())
    flags = ["--rights-record", str(doc), "--expected-rights-sha256", pin,
             "--rights-as-of-utc", AS_OF]
    cli = [sys.executable, str(ROOT / "scripts/review_market_capture.py")]

    def call(*args):
        return subprocess.run([*cli, *args], capture_output=True, text=True, check=False)

    result = call("review-rights", *flags)
    assert result.returncode == 0
    assert json.loads(result.stdout)["route"] == "durable_candidate_needs_exact_capture_binding"
    result = call("append", "--db", str(db), "--source", str(source), "--expected-raw-sha256", sha(tape()),
                  "--expected-head", store.GENESIS, "--rights-scope", store.RIGHTS[1],
                  "--captured-at-utc", CAPTURE, *flags)
    assert result.returncode == 0, result.stdout
    head = json.loads(result.stdout)["head_sha256"]
    destination = tmp_path / "export.market-tape.json"
    result = call("replay", "--db", str(db), "--expected-head", head, "--cutoff-utc", CAPTURE,
                  "--export-private-tape", str(destination), *flags)
    assert result.returncode == 2 and not destination.exists() and "FICTIONAL" not in result.stdout
    result = call("replay", "--db", str(db), "--expected-head", head, "--cutoff-utc", CAPTURE, *flags)
    assert result.returncode == 0 and json.loads(result.stdout)["private_export_written"] is False


def test_new_instrument_or_late_observation_cannot_reuse_rights(db):
    value = contract(observation_end_utc="2026-01-02T12:00:03Z")
    raw = tape()
    plus_instrument = store.parse_tape(raw)
    plus_instrument["instruments"].append({**plus_instrument["instruments"][0], "id": "DEMO-Y"})
    with pytest.raises(ValueError, match="rights or capture"):
        append(db, store.canonical(plus_instrument), value)
    head = append(db, raw, value)["head_sha256"]
    before = db.read_bytes()
    with pytest.raises(ValueError, match="rights or capture"):
        append(db, tape(2, 3), value, head=head)
    assert db.read_bytes() == before


def test_pinned_fictional_contract_archive_matches_browser_export(db):
    directory = ROOT / "scripts/fixtures"
    raw = (directory / "market_rights_demo.json").read_bytes()
    pin = "99e1acee4be1446201a1ecdad95aec2630e897152a439ae86825eadb874066a2"
    assert sha(raw) == pin
    head = store.GENESIS
    for i, capture, expected in (
        (1, "2026-01-02T12:00:47Z", "9e4ea1e6186c0490557f54c6619b60d92dafa71b8c2fa080816193d9cac1954d"),
        (2, "2026-01-02T12:01:27Z", "987529d8acbade42a90565d2f1cecbe3ae5b3b02108a43793874706c9b3c2dab"),
    ):
        tape_raw = (directory / f"market_capture_demo_batch_{i:02}.json").read_bytes()
        result = store.append(db, tape_raw, expected_raw_sha256=sha(tape_raw), expected_head=head,
                              rights_scope=store.RIGHTS[1], captured_at_utc=capture, rights_record=raw,
                              expected_rights_sha256=pin, rights_as_of_utc=AS_OF)
        head = result["head_sha256"]
        assert head == expected
    result, payload = store.replay(db, expected_head=head, cutoff_utc="2026-01-02T12:01:27Z",
                                   rights_record=raw, expected_rights_sha256=pin, rights_as_of_utc=AS_OF,
                                   require_export_permission=True)
    assert result["events"] == 30 and result["export_sha256"] == sha(payload)
    assert sha(payload) == "ab96257c9d3236dc8b03f76855623c7b7ffc27ec762e2a3b487e5f4ebbb55ae4"


def test_direct_bound_scope_and_generated_metadata_cannot_bypass_gate(db):
    raw = tape()
    info = metadata(contract())
    before = db.read_bytes()
    with pytest.raises(ValueError, match="unsupported rights declaration"):
        store.append(db, raw, expected_raw_sha256=sha(raw), expected_head=store.GENESIS,
                     rights_scope=rights.BOUND_PREFIX + info["expected_rights_sha256"],
                     captured_at_utc=CAPTURE)
    with pytest.raises(ValueError, match="generated scope"):
        store.append(db, raw, expected_raw_sha256=sha(raw), expected_head=store.GENESIS,
                     rights_scope=store.RIGHTS[0], captured_at_utc=CAPTURE, **info)
    assert db.read_bytes() == before


def test_revocable_declared_term_withholds_after_expiry_or_revocation():
    value = contract(retention="revocable_cache", permitted_uses=["local_analysis", "revocable_raw_cache"],
                     valid_until_utc="2026-01-03T00:00:00Z", revoked_at_utc="2026-01-02T14:00:00Z")
    assert inspect(value)["route"] == "revocable_store_required_not_implemented"
    decision = inspect(value, as_of_utc="2026-01-02T14:00:00Z")
    assert decision["route"] == "blocked" and "authority_revoked" in decision["reasons"]
    decision = inspect(value, as_of_utc="2026-01-03T00:00:00Z")
    assert decision["route"] == "blocked" and "authority_expired" in decision["reasons"]
