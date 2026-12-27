"""Offline finance study and paired analyst-pilot decision review.

Input declares commitments; this program never opens market outcomes or
source data, authenticates a reviewer, or supplies release authorization.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from datetime import UTC, datetime
from fractions import Fraction
from pathlib import Path

MAX_BYTES = 262_144
SHA = re.compile(r"[0-9a-f]{64}\Z")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
PROTOCOL_FIELDS = {
    "schema", "status", "study", "revision", "market", "base_currency",
    "return_basis", "session_calendar", "decision_clock", "holding_horizon_sessions",
    "primary_estimand", "primary_margin_bp", "candidate_family", "comparisons",
    "windows", "cost_assumptions", "inference", "commitments",
    "rights", "custodian", "outcome_access",
}
PILOT_FIELDS = {"schema", "status", "protocol_sha256", "consent",
                "rights", "adjudicator", "rows"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def exact_keys(value, keys, label):
    require(isinstance(value, dict) and set(value) == set(keys),
            f"{label}: exact keys required")


def pairs(values):
    out = {}
    for k, v in values:
        require(k not in out, "duplicate input key")
        out[k] = v
    return out


def read_document(path, pin=None):
    require(path.is_file() and not path.is_symlink(), "ordinary local file required")
    with path.open("rb") as f:
        body = f.read(MAX_BYTES + 1)
    require(len(body) <= MAX_BYTES, "input too large")
    actual = hashlib.sha256(body).hexdigest()
    if pin is not None:
        require(isinstance(pin, str) and SHA.fullmatch(pin) and pin == actual,
                "independent input pin mismatch")
    value = json.loads(body.decode("utf-8"), object_pairs_hook=pairs,
                       parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))
    require(isinstance(value, dict), "JSON object required")
    return value, actual


def text_present(x):
    return isinstance(x, str) and 0 < len(x.strip()) <= 2048


def pin_present(x):
    return isinstance(x, str) and bool(SHA.fullmatch(x))


def utc(x):
    require(isinstance(x, str) and x.endswith("Z"), "UTC clock required")
    return datetime.fromisoformat(x[:-1] + "+00:00")


def integer(x, minimum=0, maximum=10**12):
    return type(x) is int and minimum <= x <= maximum


def review_design(d):
    exact_keys(d, PROTOCOL_FIELDS, "protocol")
    require(d["schema"] == "quantai-financial-study-design-v1", "unsupported protocol")
    require(d["status"] in {"draft", "locally_declared_frozen"}, "unsupported status")
    gates = {}
    gates["specific_question_and_clock"] = (
        all(text_present(d[k]) for k in ("study", "market", "base_currency",
                                          "return_basis", "session_calendar", "decision_clock"))
        and integer(d["holding_horizon_sessions"], 1, 365)
        and d["primary_estimand"] == "date_balanced_paired_net_return_gap_bp"
        and integer(d["primary_margin_bp"], 1, 10000))
    gates["reviewed_git_revision"] = isinstance(d["revision"], str) and bool(
        re.fullmatch(r"[0-9a-f]{40}", d["revision"]))
    family = d["candidate_family"]
    require(isinstance(family, list) and 2 <= len(family) <= 50
            and all(isinstance(a, str) and ID.fullmatch(a) for a in family)
            and len(set(family)) == len(family), "invalid candidate family")
    comparisons = d["comparisons"]
    require(isinstance(comparisons, list) and 1 <= len(comparisons) <= 100,
            "bounded comparisons required")
    pair_ids = set()
    primary = 0
    for c in comparisons:
        exact_keys(c, {"id", "model", "comparator", "role"}, "comparison")
        require(isinstance(c["id"], str) and ID.fullmatch(c["id"])
                and c["id"] not in pair_ids and c["model"] in family
                and c["comparator"] in family and c["model"] != c["comparator"]
                and c["role"] in {"primary", "secondary", "exploratory"}, "bad comparison")
        pair_ids.add(c["id"])
        primary += c["role"] == "primary"
    gates["single_primary_and_all_candidates"] = primary == 1 and len({
        a for c in comparisons for a in (c["model"], c["comparator"])}) == len(family)
    w = d["windows"]
    exact_keys(w, {"development_start_utc", "development_end_utc", "calibration_start_utc",
                   "calibration_end_utc", "test_start_utc", "test_end_utc",
                   "freeze_time_utc", "earliest_outcome_access_utc", "purge_embargo_sessions"},
               "windows")
    clock_fields = ("development_start_utc", "development_end_utc", "calibration_start_utc",
                    "calibration_end_utc", "freeze_time_utc", "test_start_utc", "test_end_utc",
                    "earliest_outcome_access_utc")
    if all(w[k] is not None for k in clock_fields):
        seq = [utc(w[k]) for k in clock_fields]
        gates["chronological_future_holdout"] = all(a < b for a, b in zip(seq, seq[1:]))
        gates["freeze_clock_not_future"] = seq[4] <= datetime.now(UTC)
    else:
        gates["chronological_future_holdout"] = False
        gates["freeze_clock_not_future"] = False
    gates["purge_embargo"] = integer(w["purge_embargo_sessions"], 1, 10000) and \
        integer(d["holding_horizon_sessions"], 1, 365) and \
        w["purge_embargo_sessions"] >= d["holding_horizon_sessions"]
    # Sessions are declared here, not established by checking calendar timestamps.
    cost = d["cost_assumptions"]
    exact_keys(cost, {"fee", "spread", "impact", "missing_cost", "cash_reference",
                      "total_return_adjustments", "fx_alignment", "capacity_limit"}, "cost")
    gates["defined_economic_inputs"] = all(text_present(cost[k]) for k in cost) and \
        cost["missing_cost"] == "withhold_not_zero"
    inf = d["inference"]
    exact_keys(inf, {"method", "alpha_bps", "block_rule", "multiplicity",
                     "power_reference", "regime_definition", "seed_rule",
                     "report_all_windows", "no_optional_stopping"}, "inference")
    gates["predeclared_inference"] = (
        all(text_present(inf[k]) for k in ("method", "block_rule", "multiplicity",
                                         "power_reference", "regime_definition", "seed_rule"))
        and integer(inf["alpha_bps"], 1, 2000)
        and inf["report_all_windows"] is True and inf["no_optional_stopping"] is True)
    com = d["commitments"]
    required_pins = {"development_manifest_sha256", "calibration_manifest_sha256",
                     "universe_rule_sha256", "calendar_sha256", "all_trials_registry_sha256",
                     "pipeline_source_sha256", "independent_timestamp_evidence_sha256"}
    exact_keys(com, required_pins, "commitments")
    gates["declared_pre_outcome_pins"] = all(pin_present(com[k]) for k in required_pins)
    rights = d["rights"]
    exact_keys(rights, {"data_review_sha256", "research_authorized", "output_review_required"},
               "rights")
    gates["declared_research_rights"] = pin_present(rights["data_review_sha256"]) and \
        rights["research_authorized"] is True and rights["output_review_required"] is True
    custody = d["custodian"]
    exact_keys(custody, {"independent_review_sha256", "sealed_until_utc",
                        "developer_has_outcome_access"}, "custodian")
    gates["declared_independent_custody"] = (
        pin_present(custody["independent_review_sha256"])
        and custody["developer_has_outcome_access"] is False
        and w["earliest_outcome_access_utc"] is not None
        and custody["sealed_until_utc"] == w["earliest_outcome_access_utc"])
    log = d["outcome_access"]
    require(isinstance(log, list) and len(log) <= 100, "bounded access log required")
    prev = None
    no_open = True
    for event in log:
        exact_keys(event, {"time_utc", "action", "evidence_sha256"}, "access event")
        when = utc(event["time_utc"])
        require(prev is None or when > prev, "nonchronological access log")
        require(event["action"] in {"seal", "attest_no_access", "open"},
                "unknown access event")
        require(pin_present(event["evidence_sha256"]), "access evidence pin required")
        no_open &= event["action"] != "open" and when <= datetime.now(UTC)
        prev = when
    gates["declared_no_prior_outcome_access"] = (
        no_open and bool(log) and log[0]["action"] == "seal"
        and w["freeze_time_utc"] is not None
        and utc(log[0]["time_utc"]) <= utc(w["freeze_time_utc"]))
    gates["status_declared_frozen"] = d["status"] == "locally_declared_frozen"
    return {"schema": "quantai-financial-study-design-review-v1",
            "gates": gates, "withheld": [k for k, v in gates.items() if not v],
            "local_declarations_complete": all(gates.values()),
            "independent_registration_authenticated": False,
            "data_access_authorized_by_tool": False, "new_holdout_opened": False,
            "note": "No economic result, chronology authentication or authorization."}


def rational(n, d=1):
    x = Fraction(n, d)
    return {"numerator": x.numerator, "denominator": x.denominator}


def review_pilot(d, protocol_pin):
    exact_keys(d, PILOT_FIELDS, "pilot observations")
    require(d["schema"] == "quantai-paired-finance-review-v1", "unknown pilot schema")
    require(d["status"] in {"not_started", "locally_declared_completed"},
            "unknown pilot status")
    require(pin_present(protocol_pin) and d["protocol_sha256"] == protocol_pin,
            "frozen external reviewer protocol pin required")
    require(isinstance(d["rows"], list) and len(d["rows"]) <= 100,
            "bounded observer rows required")
    consent, rights, adjud = d["consent"], d["rights"], d["adjudicator"]
    for value in (consent, rights, adjud):
        exact_keys(value, {"state", "evidence_sha256"}, "evidence gate")
        require(value["state"] in {"unknown", "refused", "declared_authorized"},
                "unknown consent/rights state")
    eligible = (d["status"] == "locally_declared_completed" and all(
        v["state"] == "declared_authorized" and pin_present(v["evidence_sha256"])
        for v in (consent, rights, adjud)))
    if not eligible:
        require(not d["rows"], "unapproved input cannot include observations")
    results = []
    seen = set()
    order_counts = Counter()
    for row in d["rows"]:
        exact_keys(row, {"reviewer_id", "task_id", "order", "matched_input_scope",
                        "protocol_deviation", "truth_check_count", "true_issue_count",
                        "manual", "quantai"}, "observation")
        require(all(isinstance(row[k], str) and ID.fullmatch(row[k])
                    for k in ("reviewer_id", "task_id")), "pseudonym/task ID required")
        key = row["reviewer_id"], row["task_id"]
        require(key not in seen, "duplicate observer/task")
        seen.add(key)
        require(row["order"] in {"manual_first", "quantai_first"}, "order required")
        require(type(row["matched_input_scope"]) is bool and
                type(row["protocol_deviation"]) is bool, "explicit paired scope required")
        require(integer(row["truth_check_count"], 1, 100000)
                and integer(row["true_issue_count"], 0, row["truth_check_count"]),
                "independent adjudication counts required")
        for arm in ("manual", "quantai"):
            a = row[arm]
            exact_keys(a, {"completed", "active_ms", "missed", "false_flags"}, "arm")
            require(type(a["completed"]) is bool, "completion required")
            if a["completed"]:
                require(integer(a["active_ms"], 1, 86_400_000)
                        and integer(a["missed"], 0, row["true_issue_count"])
                        and integer(a["false_flags"], 0, row["truth_check_count"] -
                                    row["true_issue_count"]), "bounded measured values required")
            else:
                require(all(a[k] is None for k in ("active_ms", "missed", "false_flags")),
                        "incomplete arm cannot claim success metrics")
        m, q = row["manual"], row["quantai"]
        admitted = (eligible and row["matched_input_scope"]
                    and not row["protocol_deviation"] and m["completed"] and q["completed"])
        output = {"task_id": row["task_id"], "order": row["order"], "admitted": admitted}
        if admitted:
            order_counts[row["order"]] += 1
            # Positive savings means the tool used less active time; positive
            # error deltas mean the tool created more missed/false findings.
            output.update({
                "time_saved_ms": m["active_ms"] - q["active_ms"],
                "time_saved_fraction_of_manual": rational(m["active_ms"] - q["active_ms"],
                                                           m["active_ms"]),
                "delta_missed": q["missed"] - m["missed"],
                "delta_false_flags": q["false_flags"] - m["false_flags"],
                "no_more_misses_or_false_flags": q["missed"] <= m["missed"]
                and q["false_flags"] <= m["false_flags"],
            })
        results.append(output)
    return {"schema": "quantai-paired-finance-review-summary-v1",
            "declared_gate_met": eligible, "pairs_declared": len(results),
            "pairs_admitted": sum(r["admitted"] for r in results),
            "order_balance_counts": dict(sorted(order_counts.items())),
            "paired_results": results, "pooled_inference": None,
            "actual_customer_traction_authenticated": False, "release_authorized": False,
            "note": "Local declarations only; no pooled efficacy, price or willingness-to-pay estimate."}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["review-design", "review-pilot"])
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--input-sha256")
    p.add_argument("--protocol-sha256")
    a = p.parse_args()
    try:
        value, source_pin = read_document(a.input, a.input_sha256)
        if a.mode == "review-design":
            require(a.protocol_sha256 is None, "unexpected protocol pin")
            require(value.get("status") != "locally_declared_frozen" or a.input_sha256 is not None,
                    "independent frozen design pin required")
            result = review_design(value)
        else:
            require(a.input_sha256 is not None, "independent observation pin required")
            result = review_pilot(value, a.protocol_sha256)
        print(json.dumps({"input_sha256": source_pin, **result}, indent=2, allow_nan=False))
    except (ValueError, OSError, TypeError, KeyError, OverflowError) as e:
        p.error(str(e))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
