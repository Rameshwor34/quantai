"""Compare two independently pinned status exchanges using caller-declared slots.

No job identity inference, raw path/label matching, native evidence comparison,
source replay, pooled quality score, or performance conclusions.
"""
from __future__ import annotations

import re
from pathlib import Path

from quantai import sdk_status_exchange as exchange
from quantai.paper.journal import _checked_local_path
from quantai.paper.model import canonical
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.validation_change_control import bounded_json, digest, fields, pin, pinned_read, require

MAP = "quantai-sdk-status-snapshot-map-v1"
RECEIPT = "quantai-sdk-status-snapshot-comparison-v1"
MAX_SLOTS = 2*exchange.MAX_RUNS*exchange.MAX_JOBS
MAX_MAP = 128*1024
MAX_RECEIPT = 256*1024
SLOT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
SCOPE_FIELDS = ("family", "mode", "output_retention")
STATE_FIELDS = (
    "status", "preflight_status", "native_status", "native_dispatch_attempted", "failure_code",
    "artifact_count", "private_native_retained",
)


def _enum(value, allowed):
    require(type(value) is str and value in allowed, "unsupported expected comparison scope")
    return value


def _reference(value):
    if value is None:
        return None
    row = fields(value, {"run_ref", "ordinal"})
    require(type(row["run_ref"]) is str and exchange.REF.fullmatch(row["run_ref"]) is not None,
            "invalid explicit completion/job reference")
    require(type(row["ordinal"]) is int and 1 <= row["ordinal"] <= exchange.MAX_JOBS,
            "invalid explicit ordinal")
    return row["run_ref"], row["ordinal"]


def _mapping(raw: bytes, expected: str, left_csv_pin: str, left_contract_pin: str,
             right_csv_pin: str, right_contract_pin: str) -> list[dict]:
    require(type(raw) is bytes and 0 < len(raw) <= MAX_MAP and digest(raw) == pin(expected),
            "bounded independently pinned mapping required")
    obj = fields(bounded_json(raw), {
        "schema", "left_csv_sha256", "left_contract_sha256", "right_csv_sha256", "right_contract_sha256",
        "coverage_policy", "slots",
    })
    require(obj["schema"] == MAP and obj["coverage_policy"] == "all_observed_rows_explicitly_mapped",
            "unsupported mapping schema or coverage policy")
    require((obj["left_csv_sha256"], obj["left_contract_sha256"], obj["right_csv_sha256"],
             obj["right_contract_sha256"]) == (left_csv_pin, left_contract_pin, right_csv_pin, right_contract_pin),
            "mapping is not bound to exact two supplied snapshots")
    require(type(obj["slots"]) is list and 1 <= len(obj["slots"]) <= MAX_SLOTS, "bounded explicit mapping required")
    seen_ids, seen_left, seen_right = set(), set(), set()
    out = []
    for row in obj["slots"]:
        row = fields(row, {"slot_id", "expected_scope", "left", "right"})
        sid = row["slot_id"]
        require(type(sid) is str and SLOT.fullmatch(sid) is not None and sid.casefold() not in seen_ids,
                "ambiguous or invalid logical slot identity")
        seen_ids.add(sid.casefold())
        scope = fields(row["expected_scope"], set(SCOPE_FIELDS))
        _enum(scope["family"], exchange.FAMILIES)
        _enum(scope["mode"], exchange.MODES)
        _enum(scope["output_retention"], exchange.OUTPUTS)
        require(scope["mode"] != "preflight_only" or scope["output_retention"] == "redacted_only",
                "incompatible expected action/retention scope")
        left_ref, right_ref = _reference(row["left"]), _reference(row["right"])
        require(left_ref is not None or right_ref is not None, "slot cannot omit both references")
        if left_ref is not None:
            require(left_ref not in seen_left, "ambiguous duplicate left job reference")
            seen_left.add(left_ref)
        if right_ref is not None:
            require(right_ref not in seen_right, "ambiguous duplicate right job reference")
            seen_right.add(right_ref)
        # Slot labels and references are never copied into the comparison receipt.
        out.append({"expected_scope": scope, "left": left_ref, "right": right_ref})
    return out


def _presence(ref, row) -> str:
    if ref is None:
        return "declared_absent"
    if row is None:
        return "expected_reference_missing"
    return "observed"


def _state(row: exchange.StatusRow) -> dict:
    return {name: getattr(row, name) for name in STATE_FIELDS}


def _scope_differences(row: exchange.StatusRow | None, expected: dict) -> list[str]:
    return [name for name in SCOPE_FIELDS if row is not None and getattr(row, name) != expected[name]]


def _transitions(a: exchange.StatusRow, b: exchange.StatusRow) -> list[str]:
    changed = []
    if a.native_status != b.native_status:
        if b.native_status in ("support_withheld", "reconciliation_blocked"):
            changed.append("native_withheld_or_mismatch_appeared")
        if a.native_status in ("support_withheld", "reconciliation_blocked") and b.native_status not in (
            "support_withheld", "reconciliation_blocked", "not_run",
        ):
            changed.append("native_reported_support_after_withholding")
        if b.native_status == "not_run" and a.native_status != "not_run":
            changed.append("native_result_no_longer_reported")
        if a.native_status == "not_run" and b.native_status != "not_run":
            changed.append("native_result_newly_reported")
    for status, label in (("preflight_blocked", "preflight_block"),
                          ("rights_review_required", "rights_review_requirement"),
                          ("job_refused", "job_refusal")):
        if a.status != status and b.status == status:
            changed.append(label+"_appeared")
        if a.status == status and b.status != status:
            changed.append(label+"_no_longer_reported")
    if not a.native_dispatch_attempted and b.native_dispatch_attempted:
        changed.append("native_dispatch_attempt_newly_reported")
    if a.native_dispatch_attempted and not b.native_dispatch_attempted:
        changed.append("native_dispatch_attempt_no_longer_reported")
    if a.private_native_retained != b.private_native_retained:
        changed.append("declared_private_native_retention_changed")
    return sorted(changed)


def compare(left_csv: bytes, left_csv_pin: str, left_contract: bytes, left_contract_pin: str,
            right_csv: bytes, right_csv_pin: str, right_contract: bytes, right_contract_pin: str,
            mapping: bytes, mapping_pin: str) -> dict:
    left = exchange.import_rows(left_csv, left_csv_pin, left_contract, left_contract_pin)
    right = exchange.import_rows(right_csv, right_csv_pin, right_contract, right_contract_pin)
    slots = _mapping(mapping, mapping_pin, left_csv_pin, left_contract_pin, right_csv_pin, right_contract_pin)
    lrows = {(row.run_ref, row.ordinal): row for row in left}
    rrows = {(row.run_ref, row.ordinal): row for row in right}
    lcovered, rcovered = set(), set()
    reports = []
    for ordinal, slot in enumerate(slots, 1):
        lref, rref = slot["left"], slot["right"]
        lrow, rrow = lrows.get(lref), rrows.get(rref)
        if lrow is not None:
            lcovered.add(lref)
        if rrow is not None:
            rcovered.add(rref)
        lpresence, rpresence = _presence(lref, lrow), _presence(rref, rrow)
        lscope, rscope = _scope_differences(lrow, slot["expected_scope"]), _scope_differences(rrow, slot["expected_scope"])
        differences = []
        transitions = []
        if lscope or rscope:
            decision = "not_comparable_incompatible_scope"
        elif lrow is None or rrow is None:
            decision = "not_comparable_missing_or_declared_absent"
        else:
            differences = [name for name in STATE_FIELDS if getattr(lrow, name) != getattr(rrow, name)]
            transitions = _transitions(lrow, rrow)
            decision = "categorical_state_changed" if differences else "categorical_state_unchanged"
        comparable = decision in ("categorical_state_changed", "categorical_state_unchanged")
        reports.append({
            "slot_ordinal": ordinal, "expected_scope": slot["expected_scope"],
            "left_presence": lpresence, "right_presence": rpresence,
            "comparison_status": decision, "left_scope_mismatch_fields": lscope, "right_scope_mismatch_fields": rscope,
            "changed_state_fields": differences, "reported_operational_transitions": transitions,
            "left_observed_status": lrow.status if lrow is not None and not lscope else None,
            "right_observed_status": rrow.status if rrow is not None and not rscope else None,
            "left_state": _state(lrow) if comparable else None,
            "right_state": _state(rrow) if comparable else None,
        })
    left_unmapped = len(lrows)-len(lcovered)
    right_unmapped = len(rrows)-len(rcovered)
    body = {
        "schema": RECEIPT, "scope": "declared_job_status_snapshot_comparison_only",
        "mapping_sha256": mapping_pin, "left_csv_sha256": left_csv_pin, "left_contract_sha256": left_contract_pin,
        "right_csv_sha256": right_csv_pin, "right_contract_sha256": right_contract_pin,
        "mapping_coverage": {
            "policy": "all_observed_rows_explicitly_mapped",
            "left_observed_rows": len(left), "right_observed_rows": len(right),
            "left_unmapped_rows": left_unmapped, "right_unmapped_rows": right_unmapped,
            "status": "unmapped_observed_rows_require_review" if left_unmapped or right_unmapped
            else "all_observed_rows_referenced",
        },
        "slots": reports,
        "assertions": {
            "job_identity_independently_established": False, "source_input_identity_established": False,
            "artifact_bytes_verified": False, "source_replayed": False, "causal_change_established": False,
            "performance_validated": False, "public_sharing_cleared": False, "trade_authorized": False,
        },
        "limitations": [
            "Both exchange contracts and explicit mapping are caller-pinned, not independent proof of job identity.",
            "A declared null reference differs from an expected reference absent in the supplied snapshot.",
            "Unmapped observed rows require review; incompatible scopes have no state comparison.",
            "Compared status states and artifact counts are declared process facts, not actual native evidence results.",
            "No source identity, clocks, economic metrics, causal attribution, pooled quality or performance comparison.",
            "Receipt digest commitments and categorical status can identify private work; share deliberately.",
        ],
    }
    result = {**body, "content_sha256": digest(canonical(body))}
    require(len(canonical(result))+1 <= MAX_RECEIPT, "comparison receipt exceeds bound")
    return result


def _read(path: Path, expected: str, cap: int) -> bytes:
    return pinned_read(_checked_local_path(path, exists=True), expected, cap)


def review_bytes(left_csv: Path, left_csv_pin: str, left_contract: Path, left_contract_pin: str,
                 right_csv: Path, right_csv_pin: str, right_contract: Path, right_contract_pin: str,
                 mapping: Path, mapping_pin: str) -> bytes:
    result = compare(
        _read(left_csv, left_csv_pin, exchange.MAX_CSV), left_csv_pin,
        _read(left_contract, left_contract_pin, exchange.MAX_CONTRACT), left_contract_pin,
        _read(right_csv, right_csv_pin, exchange.MAX_CSV), right_csv_pin,
        _read(right_contract, right_contract_pin, exchange.MAX_CONTRACT), right_contract_pin,
        _read(mapping, mapping_pin, MAX_MAP), mapping_pin,
    )
    return canonical(result)+b"\n"


def persist(path: Path, raw: bytes) -> None:
    write_receipt(_checked_local_path(path, exists=False), raw)
