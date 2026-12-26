"""Generated SDK runs → independent status exports → explicit comparison."""
import json
from pathlib import Path

import pytest

from quantai import sdk_local_jobs as jobs
from quantai import sdk_status_exchange as exchange
from quantai import sdk_status_snapshot_comparison as compare
from quantai.paper.model import canonical
from quantai.research.validation_change_control import digest

ROOT = Path(__file__).parent


def generated(root):
    from runpy import run_path
    make = run_path(str(ROOT/"test_sdk_local_jobs.py"))["make_case"]
    root.mkdir()
    left, lp = make(root/"left-input")
    lo = root/"left-output"
    lrun = jobs.run(left, lp, lo)["job_run_sha256"]
    right, _ = make(root/"right-input")
    doc = json.loads(right.read_bytes())
    old = doc["jobs"]
    doc["jobs"] = [old[3], old[8], {**old[6], "source": old[0]["source"]}, old[1],
                   {**old[0], "metadata": old[9]["metadata"]}, old[4], old[2]]
    portfolio = right.parent/"portfolio-data.json"
    body = json.loads(portfolio.read_bytes())
    body["positions"][0]["mark"] = None
    raw = canonical(body)
    portfolio.write_bytes(raw)
    doc["jobs"][0]["source"]["sha256"] = digest(raw)
    ledger = right.parent/"fill-data.json"
    body = json.loads(ledger.read_bytes())
    body["closing"]["cash"] = "1"
    raw = canonical(body)
    ledger.write_bytes(raw)
    doc["jobs"][5]["source"]["sha256"] = digest(raw)
    # Distinct stable job labels are required by the native runner, even though
    # they are never used to match snapshot identity.
    for i, row in enumerate(doc["jobs"], 1):
        row["job_id"] = f"PRIVATE_RIGHT_LABEL_{i}"
    raw = canonical(doc)+b"\n"
    right.write_bytes(raw)
    ro = root/"right-output"
    rrun = jobs.run(right, digest(raw), ro)["job_run_sha256"]

    def snapshot(side, output, run):
        folder = root/(side+"-exchange-input")
        folder.mkdir()
        (folder/"completion.json").write_bytes((output/jobs.COMPLETE).read_bytes())
        raw = canonical({"schema": exchange.SOURCE_SCHEMA, "runs": [
            {"file": "completion.json", "completion_sha256": run},
        ]})+b"\n"
        index = folder/"index.json"
        index.write_bytes(raw)
        target = root/(side+"-exchange")
        result = exchange.export(index, digest(raw), target)
        paths = target/exchange.CSV, target/exchange.CONTRACT
        rows = exchange.inspect(paths[0], result["csv_sha256"], paths[1], result["contract_sha256"])
        return paths, result, rows

    lpath, ls, lrows = snapshot("left", lo, lrun)
    rpath, rs, rrows = snapshot("right", ro, rrun)

    def ref(run, ordinal):
        return {"run_ref": "sha256:"+run, "ordinal": ordinal} if ordinal is not None else None

    def slot(number, left_ordinal, right_ordinal):
        scope = lrows[left_ordinal-1] if left_ordinal is not None else rrows[right_ordinal-1]
        return {"slot_id": f"PRIVATE_LOGICAL_SLOT_{number}",
                "expected_scope": {k: getattr(scope, k) for k in compare.SCOPE_FIELDS},
                "left": ref(lrun, left_ordinal), "right": ref(rrun, right_ordinal)}

    pairs = [(4, 1), (9, 2), (7, 3), (None, 4), (1, 5), (5, 6), (8, 7),
             (2, 12), (3, None), (6, None), (10, None), (11, None), (12, None)]
    mapping = {
        "schema": compare.MAP, "left_csv_sha256": ls["csv_sha256"], "left_contract_sha256": ls["contract_sha256"],
        "right_csv_sha256": rs["csv_sha256"], "right_contract_sha256": rs["contract_sha256"],
        "coverage_policy": "all_observed_rows_explicitly_mapped",
        "slots": [slot(i, left_ordinal, right_ordinal) for i, (left_ordinal, right_ordinal) in enumerate(pairs, 1)],
    }
    mp = root/"mapping.json"
    raw = canonical(mapping)+b"\n"
    mp.write_bytes(raw)
    return (lpath[0], ls["csv_sha256"], lpath[1], ls["contract_sha256"],
            rpath[0], rs["csv_sha256"], rpath[1], rs["contract_sha256"], mp, digest(raw))


@pytest.fixture
def case(tmp_path):
    return generated(tmp_path/"generated")


def body(case):
    return json.loads(compare.review_bytes(*case))


def test_actual_generated_comparison(case):
    result = body(case)
    slots = result["slots"]
    assert result["mapping_coverage"] == {
        "policy": "all_observed_rows_explicitly_mapped", "left_observed_rows": 12, "right_observed_rows": 7,
        "left_unmapped_rows": 0, "right_unmapped_rows": 0, "status": "all_observed_rows_referenced",
    }
    assert len(slots) == 13
    assert slots[0]["comparison_status"] == "categorical_state_changed"
    assert "native_withheld_or_mismatch_appeared" in slots[0]["reported_operational_transitions"]
    assert slots[0]["right_state"]["native_status"] == "support_withheld"
    assert slots[1]["comparison_status"] == "categorical_state_unchanged"
    assert "job_refusal_no_longer_reported" in slots[2]["reported_operational_transitions"]
    assert slots[3]["left_presence"] == "declared_absent"
    assert "rights_review_requirement_appeared" in slots[4]["reported_operational_transitions"]
    assert slots[5]["right_state"]["native_status"] == "reconciliation_blocked"
    assert slots[6]["comparison_status"] == "not_comparable_incompatible_scope"
    assert "family" in slots[6]["right_scope_mismatch_fields"]
    assert slots[6]["left_state"] is None and slots[6]["right_state"] is None
    assert slots[7]["right_presence"] == "expected_reference_missing"
    assert slots[8]["right_presence"] == "declared_absent"
    assert slots[8]["left_observed_status"] == "native_descriptive_receipt_completed"
    assert not any(result["assertions"].values())


def test_deterministic_redacted_review(case, tmp_path):
    raw = compare.review_bytes(*case)
    assert raw == compare.review_bytes(*case)
    for token in (b"PRIVATE_LOGICAL_SLOT", b"PRIVATE_RIGHT_LABEL", b"run_ref", b"2026-01-02",
                  b"portfolio-data.json", b"native_receipt_sha256", b"strategy_return", b"0.005"):
        assert token not in raw
    for path in (case[0], case[4]):
        # Original run references are only in the caller mapping and exchange.
        row = path.read_text().splitlines()[1].split(",")[0]
        assert row.encode() not in raw
    result = json.loads(raw)
    claimed = result.pop("content_sha256")
    assert claimed == digest(canonical(result))
    out = tmp_path/"review.json"
    compare.persist(out, raw)
    with pytest.raises(FileExistsError):
        compare.persist(out, b"replacement")
    assert out.read_bytes() == raw


def repin(case, mutate):
    path = case[-2]
    doc = json.loads(path.read_bytes())
    mutate(doc)
    raw = canonical(doc)+b"\n"
    path.write_bytes(raw)
    return (*case[:-1], digest(raw))


@pytest.mark.parametrize("change", [
    lambda m: m["slots"][1].update(slot_id=m["slots"][0]["slot_id"].lower()),
    lambda m: m["slots"][1].update(left=m["slots"][0]["left"]),
    lambda m: m["slots"][1].update(right=m["slots"][0]["right"]),
    lambda m: m["slots"][0].update(left=None, right=None),
    lambda m: m["slots"][0]["left"].update(ordinal=True),
    lambda m: m["slots"][0]["left"].update(run_ref="../secret"),
    lambda m: m["slots"][0]["expected_scope"].update(family="auto_detect"),
    lambda m: m.update(left_csv_sha256="0"*64),
    lambda m: m.update(coverage_policy="ignore_unmapped"),
])
def test_ambiguous_or_invalid_mapping_refused(case, change):
    with pytest.raises(ValueError):
        compare.review_bytes(*repin(case, change))


def test_unmapped_observed_rows_not_silently_ignored(case):
    result = body(repin(case, lambda m: m["slots"].pop(0)))
    assert result["mapping_coverage"]["status"] == "unmapped_observed_rows_require_review"
    assert result["mapping_coverage"]["left_unmapped_rows"] == 1
    assert result["mapping_coverage"]["right_unmapped_rows"] == 1


@pytest.mark.parametrize("field,value", [("mode", "preflight_only"), ("output_retention", "redacted_only")])
def test_scope_mismatch_withholds_states(case, field, value):
    def change(m):
        scope = m["slots"][0]["expected_scope"]
        scope[field] = value
        if field == "mode":
            scope["output_retention"] = "redacted_only"
    result = body(repin(case, change))
    slot = result["slots"][0]
    assert slot["comparison_status"] == "not_comparable_incompatible_scope"
    assert field in slot["left_scope_mismatch_fields"]
    assert not slot["changed_state_fields"] and slot["left_state"] is None and slot["right_state"] is None


def test_expected_absence_distinct_from_declared_absence(case):
    result = body(case)
    assert result["slots"][7]["right_presence"] == "expected_reference_missing"
    assert result["slots"][8]["right_presence"] == "declared_absent"
    assert result["slots"][7]["right_state"] is None and result["slots"][8]["right_state"] is None


def test_two_expected_references_missing(case):
    def change(m):
        m["slots"][0]["left"]["run_ref"] = "sha256:"+"0"*64
        m["slots"][0]["right"]["run_ref"] = "sha256:"+"1"*64
    result = body(repin(case, change))
    slot = result["slots"][0]
    assert slot["left_presence"] == slot["right_presence"] == "expected_reference_missing"
    assert slot["comparison_status"] == "not_comparable_missing_or_declared_absent"
    assert result["mapping_coverage"]["left_unmapped_rows"] == 1


def test_pin_and_snapshot_contract_refusal(case):
    bad = list(case)
    bad[1] = "0"*64
    with pytest.raises(ValueError):
        compare.review_bytes(*bad)
    bad = list(case)
    bad[-1] = "0"*64
    with pytest.raises(ValueError):
        compare.review_bytes(*bad)
    case[4].write_bytes(case[4].read_bytes()+b" ")
    with pytest.raises(ValueError):
        compare.review_bytes(*case)


def test_no_native_source_replay_or_network(case, monkeypatch):
    import socket
    def refuse(*args, **kwargs):
        pytest.fail("unexpected source/native replay or network")
    monkeypatch.setattr(jobs, "compose", refuse)
    monkeypatch.setattr(exchange, "compose", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    assert body(case)["assertions"]["source_replayed"] is False


def test_caller_direction_reversed_reports_support_not_quality(case):
    path = case[-2]
    m = json.loads(path.read_bytes())
    for suffix in ("csv_sha256", "contract_sha256"):
        m["left_"+suffix], m["right_"+suffix] = m["right_"+suffix], m["left_"+suffix]
    for slot in m["slots"]:
        slot["left"], slot["right"] = slot["right"], slot["left"]
    raw = canonical(m)+b"\n"
    path.write_bytes(raw)
    reversed_case = (*case[4:8], *case[:4], path, digest(raw))
    result = body(reversed_case)
    assert "native_reported_support_after_withholding" in result["slots"][0]["reported_operational_transitions"]
    assert result["assertions"]["performance_validated"] is False


def test_invalid_mapping_scope_policy_and_no_comparison_on_missing(case):
    changed = repin(case, lambda m: m["slots"][1]["expected_scope"].update(output_retention="private_native_and_redacted"))
    with pytest.raises(ValueError):
        compare.review_bytes(*changed)
