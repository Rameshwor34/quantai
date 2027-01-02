"""Generated values on fixed documentary archive labels; no actual H.10 levels."""
import hashlib
import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.research import h10_methodology_vintages as m


def example():
    weeks = []
    for i, (key, start, display, updated, correction) in enumerate(m.PLAN):
        old = [f"{220+i*4+j}.0000" for j in range(5)] if i < 7 else None
        new = [f"{100+i*2+j}.0000" for j in range(5)] if i > 0 else None
        if i == 0:
            old[0] = None
        if i in (6, 7):
            if old is not None:
                old[2] = None
            new[2] = None
        weeks.append({"archive_day": key, "source": m.source_url(key),
                      "displayed_release_day": display, "footer_update_day": updated,
                      "additional_correction_day": correction, "labels": m.labels(start),
                      "modern_base": m._base(key), "legacy_levels": old, "modern_levels": new})
    return {"schema": m.SCHEMA, "input_kind": "generated_only", "weeks": weeks}


def run(doc):
    raw = json.dumps(doc).encode()
    return m.audit(raw, hashlib.sha256(raw).hexdigest(), generated=True)


def test_partition_and_archive_clock():
    r = run(example())
    assert r["counts"] == {"archive_documents": 8, "native_labels": 40, "legacy_numeric": 33,
                           "modern_numeric": 33, "parallel_numeric_labels": 29, "modern_pre_switch_backcast_labels": 5,
                           "consecutive_label_pairs": 37, "legacy_supported_pairs": 29, "modern_supported_pairs": 28,
                           "matched_method_pairs": 25, "late_update_documents": 2, "archive_display_mismatch": 1,
                           "historical_availability_admitted": 0}
    assert sum(r["pair_states"].values()) == 39
    assert r["documents"][2]["documentary_day_floor_not_receipt"] == "2019-03-25"
    assert r["documents"][-1]["archive_key_differs_from_displayed_date"]
    assert r["documents"][-1]["documentary_day_floor_not_receipt"] == "2020-01-30"
    assert all(x["actual_capture_utc"] is None for x in r["documents"])
    assert not r["methodology_causal_attribution_established"]


def test_switch_refused_but_legacy_pair_supported():
    p = next(x for x in run(example())["pairs"] if x["status"] == "identity_change_raw_splice_rejected")
    assert p["from"] == "2019-01-25" and p["to"] == "2019-01-28"
    assert Fraction(p["legacy_change_bp"]) == 0
    assert p["modern_compatible_base_change_bp"] is None
    assert p["modern_minus_legacy_change_bp"] is None
    assert p["inadmissible_raw_splice_or_base_change_bp"] is not None
    assert not p["economic_return_admitted"]


def test_rebase_factor_is_not_method_change():
    p = next(x for x in run(example())["pairs"] if x["status"] == "declared_rebase_bridge_not_verified_original")
    old, new = Fraction(110), Fraction(108)
    raw_ratio = new/old
    normalized_ratio = new/(old*Fraction("1.014163"))
    assert Fraction(p["inadmissible_raw_splice_or_base_change_bp"]) == 10000*(raw_ratio-1)
    assert Fraction(p["modern_compatible_base_change_bp"]) == 10000*(normalized_ratio-1)
    assert raw_ratio == normalized_ratio * m.REBASING
    assert Fraction(p["modern_minus_legacy_change_bp"]) == Fraction(p["modern_compatible_base_change_bp"]) - Fraction(p["legacy_change_bp"])
    assert not p["historical_decision_use_admitted"]


def test_no_bridge_missing_or_unsampled_labels_and_old_tail():
    pairs = run(example())["pairs"]
    for p in pairs:
        if p["status"] in ("gap_between_sampled_weeks", "missing_native_values"):
            assert p["legacy_change_bp"] is None and p["modern_compatible_base_change_bp"] is None
    tail = next(p for p in pairs if p["status"] == "legacy_row_absent_in_final_sampled_archive")
    assert tail["legacy_change_bp"] is None and tail["modern_compatible_base_change_bp"] is not None


@pytest.mark.parametrize("mutation", ["missing_week","wrong_key","wrong_clock","wrong_footer","wrong_base",
                                     "wrong_label","wrong_url","filled_legacy","filled_modern","bad_level","extra"])
def test_fail_closed_metadata_and_values(mutation):
    x = example()
    w = x["weeks"][2]
    if mutation == "missing_week":
        x["weeks"].pop()
    elif mutation == "wrong_key":
        w["archive_day"] = "2019-02-12"
    elif mutation == "wrong_clock":
        w["additional_correction_day"] = None
    elif mutation == "wrong_footer":
        w["footer_update_day"] = w["archive_day"]
    elif mutation == "wrong_base":
        w["modern_base"] = "january2006_mean"
    elif mutation == "wrong_label":
        w["labels"][0] = w["labels"][1]
    elif mutation == "wrong_url":
        w["source"] = "https://example.com/"
    elif mutation == "filled_legacy":
        x["weeks"][-1]["legacy_levels"] = ["100.0000"]*5
    elif mutation == "filled_modern":
        x["weeks"][0]["modern_levels"] = ["100.0000"]*5
    elif mutation == "bad_level":
        w["modern_levels"][0] = "0.0000"
    else:
        w["raw_text"] = "no extra fields"
    with pytest.raises(ValueError):
        run(x)


def test_pin_mode_and_redaction():
    raw = json.dumps(example()).encode()
    pin = hashlib.sha256(raw).hexdigest()
    with pytest.raises(ValueError, match="pin"):
        m.audit(raw+b" ", pin, generated=True)
    with pytest.raises(ValueError, match="kind"):
        m.audit(raw, pin)
    r = m.audit(raw, pin, generated=True)
    summary = m.redacted(r, json.dumps(r).encode())
    assert "pairs" not in summary and "documents" not in summary
    assert not summary["rights_certified"] and not summary["original_receipt_verified"]


def test_cli_explicit_mode_and_no_overwrite(tmp_path):
    raw = json.dumps(example()).encode()
    p = tmp_path/"generated.json"
    p.write_bytes(raw)
    cmd = [sys.executable, "-I", "-B", str(Path(__file__).resolve().parents[1]/"scripts/audit_h10_methodology_vintages.py"),
           "--transcription", str(p), "--expected-sha256", hashlib.sha256(raw).hexdigest()]
    assert subprocess.run(cmd, capture_output=True, check=False).returncode == 2
    out = tmp_path/"receipt.json"
    cmd += ["--generated-test-only", "--write-private-receipt", str(out)]
    first = subprocess.run(cmd, capture_output=True, check=False)
    assert first.returncode == 0 and "pairs" not in json.loads(first.stdout)
    before = out.read_bytes()
    assert subprocess.run(cmd, capture_output=True, check=False).returncode == 2
    assert out.read_bytes() == before


def test_documentary_events_separate_channels_and_avoid_uptime_claim():
    r = run(example())
    events = r["documentary_source_events"]
    assert len(events) == 5
    assert [e["calendar_day_difference_not_downtime"] for e in events] == [1,4,1,1,0]
    assert events[0]["channel_scope"] == "H10_weekly_HTML"
    assert events[2]["channel_scope"] == "DDP_H10_G5"
    assert all(e["actual_start_utc"] is None and e["actual_recovery_utc"] is None for e in events)
    assert not r["verified_service_uptime"]
