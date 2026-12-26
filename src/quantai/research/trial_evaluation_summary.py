"""Owner review of one independently pinned generated trial and a recorded host probe."""
from __future__ import annotations

import subprocess
import sys
import tempfile
from collections import Counter
from html import escape
from pathlib import Path

from quantai.paper.model import canonical, strict_json
from quantai.research import buyer_evaluation_kit as buyer
from quantai.research import generated_trial_bundle as bundle
from quantai.research import private_validation_project as paths
from quantai.research import trial_install_readiness as install
from quantai.research.external_strategy_validation import write_receipt

JSON = "trial-evaluation-summary.json"
HTML = "trial-evaluation-summary.html"
PROOF = "PRIVATE-evaluation-proof.json"
MAX_BYTES = 128 * 1024
SCHEMA = "quantai-trial-evaluation-summary-v1"
PROOF_SCHEMA = "quantai-private-trial-evaluation-proof-v1"
AUTH = dict.fromkeys(("customer_acceptance", "commercial_release", "legal_clearance", "external_sharing",
                      "deployment", "market_performance", "customer_savings", "actual_orders"), False)
TRIAL = "artifacts/trial/"
NAMES = frozenset({TRIAL+"trial-complete.json",
                   *(TRIAL+"native/"+name for name in buyer.DEMO_NAMES),
                   TRIAL+"score/pilot-scorecard.json", TRIAL+"score/pilot-scorecard.html",
                   *(TRIAL+"score-inputs/"+name for name in
                     ("protocol.json", "observations.json", "strategy.txt", "forecast.txt", "ledger.json",
                      "strategy-receipt.json", "forecast-receipt.json", "ledger-receipt.json"))})
LIMITS = (
    "Retained exact generated trial tree is independently compared to a trusted-source same-runtime replay, not executed in place.",
    "A matching retained output does not prove who historically ran it or independently authenticate a human or customer.",
    "Installation readiness is a separately pinned historical observation of the same archive, not authenticated to the execution host, time or path.",
    "Archived Windows or other runtime receipt digests are not required to match a compatible-runtime replay. Each retained run requires its own compatible-runtime verification.",
    "No actual buyer, money, market performance, customer savings, security, operating deployment or rights clearance is established.",
)


def _must(ok, message):
    if not ok:
        raise ValueError(message)


def _trusted_replay(files):
    trusted = {k: files[k] for k in bundle.ALLOW}
    native_pin, native = buyer._native_reference({k: files[k] for k in buyer.SOURCE_ALLOWLIST})
    with tempfile.TemporaryDirectory(prefix="quantai-trial-owner-review-") as tmp:
        root = Path(tmp)
        for name, raw in {**trusted, bundle.START: bundle.START_BYTES}.items():
            p = root/name
            p.parent.mkdir(parents=True, exist_ok=True)
            write_receipt(p, raw)
        result = subprocess.run([sys.executable, "-I", "-S", "-B", str(root/bundle.START)], cwd=root,
                                timeout=60, capture_output=True, check=True)
        marker = strict_json(result.stdout)
        outputs = {name: paths.read_bounded(root/name, bundle.MAX_FILE) for name in NAMES}
        buyer._inventory(root, {**trusted, bundle.START: bundle.START_BYTES, **outputs})
        _must(marker == strict_json(outputs[TRIAL+"trial-complete.json"])
              and outputs[TRIAL+"trial-complete.json"] == canonical(marker)+b"\n", "marker mismatch")
        _must(marker["schema"] == "quantai-generated-trial-completion-v1"
              and marker["mode"] == "generated_only_no_human" and marker["verified"] is True
              and marker["commercial_release"] is False and marker["actual_customer_acceptance"] is False
              and type(marker["actual_orders"]) is int and marker["actual_orders"] == 0,
              "invalid generated completion scope")
        _must(marker["native_completion_sha256"] == native_pin
              and all(outputs[TRIAL+"native/"+k] == v for k, v in native.items()),
              "generated acceptance differs from independent source reference")
        score = outputs[TRIAL+"score/pilot-scorecard.json"]
        _must(marker["scorecard_sha256"] == paths._sha(score), "scorecard pin mismatch")
        card = strict_json(score)
        _must(card["mode"] == "generated_exercise" and card["actual_buyer_acceptance"] == "not_established"
              and not any(card["authorization"].values()), "invalid scorecard scope")
        tasks = card["task_results"]
        _must(set(tasks) == {"strategy", "forecast", "ledger"}
              and all(x["technical_status"] == "native_criteria_met"
                      and x["local_pilot_task_acceptance"] == "not_established" for x in tasks.values())
              and tasks["forecast"]["time_status"] == "not_proven_missing_elapsed"
              and all(tasks[k]["time_status"] == "synthetic_assigned_within_budget_not_human"
                      for k in ("strategy", "ledger")), "scorecard semantic oracle mismatch")
        return outputs, marker


def _status_counts(full, category):
    return None if full is None else dict(sorted(Counter(full[category].values()).items()))


def _body(readiness, runtime):
    criteria = readiness["criteria"]
    full = readiness["optional_full_stack"]
    return {"schema": SCHEMA, "technical_execution": "generated_trial_exact_same_runtime_replay_verified",
            "generated_workflow_arithmetic": "native_reference_hand_oracles_met",
            "generated_scorecard_technical_criteria_met": 3, "generated_time_missing": 1,
            "generated_time_assigned_not_human": 2,
            "recorded_installation": readiness["generated_trial_preflight"],
            "recorded_first_run_gates": criteria,
            "recorded_installation_actions": readiness["actions"],
            "recorded_node_engine_status": None if full is None else full["node_engine_status"],
            "recorded_python_direct_status_counts": _status_counts(full, "python_direct"),
            "recorded_npm_direct_status_counts": _status_counts(full, "npm_direct"),
            "optional_full_stack_action": readiness["optional_full_stack_action"],
            "verification_runtime": runtime,
            "archive_historical_runtime_digest_required": False,
            "host_probe_authenticated_to_execution": False,
            "authorization": dict(AUTH), "limitations": list(LIMITS)}


def _render(body):
    rows = ['<!doctype html><html lang="en"><meta charset="utf-8"><title>Local trial evaluation summary</title>',
            '<style>body{font:1rem system-ui;color:#203245;max-width:52rem;margin:2rem auto;padding:1rem}'
            'h1{color:#16536b}section{margin:1rem 0}li{margin:.3rem 0}</style>',
            '<h1>Local generated trial: owner review</h1><p>No customer or commercial clearance.</p>',
            '<section><h2>Technical demonstration</h2><p>Exact same-runtime replay verified. Native hand oracles met; '
            'three generated technical criteria met. One assigned-time record is missing and two are not human '
            'observations.</p></section><section><h2>Recorded installation probe (not current host state)</h2><ul>']
    rows.extend('<li>'+escape(k.replace("_", " "))+': '+("met" if v else "not proven")+'</li>'
                for k, v in body["recorded_first_run_gates"].items())
    rows.extend(['</ul><p>'+escape(body["recorded_installation"])+'</p><ul>',
                 *('<li>'+escape(x)+'</li>' for x in body["recorded_installation_actions"]),
                 '</ul></section><section><h2>Optional full-stack metadata</h2><p>Node: '
                 +escape(str(body["recorded_node_engine_status"]))+'</p><p>Python: '
                 +escape(canonical(body["recorded_python_direct_status_counts"]).decode())+'</p><p>npm: '
                 +escape(canonical(body["recorded_npm_direct_status_counts"]).decode())+'</p><p>'
                 +escape(body["optional_full_stack_action"])+'</p></section><h2>Limits and next gates</h2><ul>',
                 *('<li>'+escape(x)+'</li>' for x in LIMITS), '</ul></html>\n'])
    return "".join(rows).encode()


def compose(repo, revision, archive, archive_pin, trial_root, trial_pin, ready_root, obs_pin, ready_pin):
    files = install._read_archive(archive, archive_pin, repo, revision)
    trial_root = paths._output_path(trial_root)
    paths._directory(trial_root)
    prior = paths._read_pin(trial_root/(TRIAL+"trial-complete.json"), trial_pin, bundle.MAX_FILE)
    install.verify(ready_root, obs_pin, ready_pin)
    obs = strict_json(paths._read_pin(ready_root/install.OBS, obs_pin, install.MAX_BYTES))
    _must(obs["archive_sha256"] == archive_pin and obs["revision"] == revision,
          "host probe is for a different archive or source")
    readiness = strict_json(paths._read_pin(ready_root/install.REPORT, ready_pin, install.MAX_BYTES))
    outputs, marker = _trusted_replay(files)
    _must(prior == outputs[TRIAL+"trial-complete.json"], "retained run differs from compatible-runtime replay")
    buyer._inventory(trial_root, {**files, **outputs})
    # Revalidate readiness/source pins after replay, no retained code execution.
    install.verify(ready_root, obs_pin, ready_pin)
    _must(install._read_archive(archive, archive_pin, repo, revision) == files, "archive/source changed")
    runtime = {"python": ".".join(str(i) for i in sys.version_info[:3]),
               "platform_family": "windows" if sys.platform == "win32" else
               "linux" if sys.platform.startswith("linux") else "other"}
    body = _body(readiness, runtime)
    public = {JSON: canonical(body)+b"\n", HTML: _render(body)}
    proof = {"schema": PROOF_SCHEMA, "archive_sha256": archive_pin, "revision": revision,
             "native_completion_sha256": marker["native_completion_sha256"],
             "scorecard_sha256": marker["scorecard_sha256"], "trial_completion_sha256": trial_pin,
             "observation_sha256": obs_pin, "readiness_sha256": ready_pin,
             "retained_trial_file_count": len(outputs), "summary": body,
             "files": {k: paths._sha(v) for k,v in public.items()}, "authorization": dict(AUTH)}
    return {**public, PROOF: canonical(proof)+b"\n"}


def _check(directory, files):
    paths._directory(directory)
    paths._inventory(directory, set(files))
    for name, raw in files.items():
        _must(paths.read_bounded(directory/name, MAX_BYTES) == raw, "summary readback mismatch")


def _result(files):
    return {"verified": True, "private_proof_sha256": paths._sha(files[PROOF]),
            "summary_sha256": paths._sha(files[JSON]), "commercial_release_cleared": False}


def create(directory, *args):
    directory = paths._output_path(directory)
    _must(not directory.exists() and not directory.is_symlink(), "fresh summary required")
    files = compose(*args)
    directory.mkdir()
    for name in (JSON, HTML, PROOF):
        write_receipt(directory/name, files[name])
    _check(directory, files)
    return _result(files)


def verify(directory, expected, *args):
    directory = paths._output_path(directory)
    paths._directory(directory)
    raw = paths._read_pin(directory/PROOF, expected, MAX_BYTES)
    files = compose(*args)
    _must(raw == files[PROOF], "summary differs from independently recomputed proof")
    _check(directory, files)
    return _result(files)


def _saved(directory, pin):
    """Identity/semantic check of an already independently verified review packet, not underlying replay."""
    directory = paths._output_path(directory)
    proof_raw = paths._read_pin(directory/PROOF, pin, MAX_BYTES)
    p = paths._fields(paths._checked_json(proof_raw), {"schema", "archive_sha256", "revision",
        "native_completion_sha256", "scorecard_sha256", "trial_completion_sha256", "observation_sha256",
        "readiness_sha256", "retained_trial_file_count", "summary", "files", "authorization"})
    for k in ("archive_sha256", "native_completion_sha256", "scorecard_sha256", "trial_completion_sha256",
              "observation_sha256", "readiness_sha256"):
        paths._pin(p[k])
    buyer._revision(p["revision"])
    _must(p["schema"] == PROOF_SCHEMA and type(p["authorization"]) is dict and set(p["authorization"]) == set(AUTH) and all(v is False for v in p["authorization"].values())
          and p["retained_trial_file_count"] == len(NAMES), "unexpected proof scope")
    body = p["summary"]
    _must(body["schema"] == SCHEMA and type(body["authorization"]) is dict and set(body["authorization"]) == set(AUTH) and all(v is False for v in body["authorization"].values())
          and body["technical_execution"] == "generated_trial_exact_same_runtime_replay_verified"
          and body["generated_workflow_arithmetic"] == "native_reference_hand_oracles_met"
          and body["generated_scorecard_technical_criteria_met"] == 3 and body["generated_time_missing"] == 1
          and body["generated_time_assigned_not_human"] == 2
          and body["archive_historical_runtime_digest_required"] is False
          and body["host_probe_authenticated_to_execution"] is False, "unexpected recorded summary semantics")
    public = {JSON: canonical(body)+b"\n", HTML: _render(body)}
    _must(p["files"] == {k: paths._sha(v) for k,v in public.items()}
          and proof_raw == canonical(p)+b"\n", "recorded proof framing mismatch")
    _check(directory, {**public, PROOF: proof_raw})
    return p


def compare_recorded(first, first_pin, second, second_pin):
    """Compare recorded semantic evidence without imposing cross-runtime receipt byte parity."""
    a, b = _saved(first, first_pin), _saved(second, second_pin)
    _must(a["archive_sha256"] == b["archive_sha256"] and a["revision"] == b["revision"],
          "different archive or revision")
    return {"scope": "recorded_review_packet_comparison_only",
            "same_archive": True, "same_verification_runtime_descriptor":
            a["summary"]["verification_runtime"] == b["summary"]["verification_runtime"],
            "same_generated_technical_oracles": True,
            "native_digest_equality_observed_not_required": a["native_completion_sha256"] == b["native_completion_sha256"],
            "scorecard_digest_equality_observed_not_required": a["scorecard_sha256"] == b["scorecard_sha256"],
            "underlying_runs_replayed_during_comparison": False,
            "independent_execution_count_authenticated": False, "authorization": dict(AUTH)}
