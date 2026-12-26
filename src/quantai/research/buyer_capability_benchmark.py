"""Bounded same-host generated buyer kit trial; stable evidence and noisy observations separated."""
from __future__ import annotations

import platform
import sys
import time
from fractions import Fraction
from pathlib import Path

from quantai.paper.model import canonical, strict_json
from quantai.research import buyer_evaluation_kit as buyer
from quantai.research import private_validation_project as paths
from quantai.research.external_strategy_validation import write_receipt

SCHEMA = "quantai-generated-kit-capability-v1"
OBS_SCHEMA = "quantai-generated-kit-operational-observations-v1"
COMPLETE = "capability-complete.json"
OBSERVATIONS = "operational-observations.json"
MAX_FILE = 64 * 1024
MIN_REPEATS, MAX_REPEATS = 3, 5
MAX_NS = 3_600_000_000_000
PHASES = ("rehearse", "independent_verify")
AUTHORIZATION = dict.fromkeys(("commercial_release", "external_sharing", "production_capacity",
                              "customer_savings", "customer_adoption", "pricing_or_valuation",
                              "service_level_agreement", "actual_orders"), False)
LIMITS = [
    "Generated fixture capability only; no actual customer trial, production load, or live orders.",
    "Exact archive/source parity and same-runtime independently recomputed native receipt evidence checked for each trial.",
    "Retained logical bytes are exact file lengths, not allocated disk space, peak temporary space or memory usage.",
    "Timings are separate same-host sequential observations, include I/O and subprocess startup; no warm-up removal or cold cache claim.",
    "No timing, environment fingerprint, resource observation or observation digest is part of deterministic capability evidence.",
    "No representative concurrency, capacity, service target, customer savings, adoption, pricing or commercial release inference.",
]
OBS_LIMITS = [
    "Observation values are noisy, not exactly reproducible; verifier checks structure, arithmetic and stable-receipt linkage, not historic measurement authenticity.",
    "Elapsed wall time includes child work/I/O; optional CPU time is for the harness parent process only, not subprocess CPU.",
    "Peak RSS, child/process-tree CPU, GPU memory and energy are not measured; null is not zero.",
    "No host name, user name, hardware serial, process list, paths, timestamps, network or other unrelated system information collected.",
]


def _must(condition, message):
    if not condition:
        raise ValueError(message)


def _names(n):
    return [f"trial-{i:02}" for i in range(1, n+1)]


def _repeat(n):
    return paths._integer(n, MIN_REPEATS, MAX_REPEATS)


def _phase_summary(values):
    if all(v is None for v in values):
        return None
    _must(all(type(v) is int and 0 <= v <= MAX_NS for v in values), "invalid observation values")
    x = sorted(values)
    n = len(x)
    mid = Fraction(x[n//2]) if n%2 else Fraction(x[n//2-1]+x[n//2],2)
    return {"count":n,"min_ns":x[0],"median_ns_exact":str(mid),"max_ns":x[-1]}


def _clock(operation, cpu):
    start = time.perf_counter_ns()
    cpu_start = time.process_time_ns() if cpu else None
    result = operation()
    elapsed = time.perf_counter_ns()-start
    parent_cpu = time.process_time_ns()-cpu_start if cpu else None
    _must(type(elapsed) is int and 0 < elapsed <= MAX_NS, "elapsed time outside bounds")
    if cpu:
        _must(type(parent_cpu) is int and 0 <= parent_cpu <= MAX_NS, "parent CPU time outside bounds")
    return result, {"elapsed_wall_ns":elapsed,"harness_parent_cpu_ns":parent_cpu}


def _environment():
    system = sys.platform
    _must(system in ("win32","linux","darwin"), "unsupported platform")
    return {"platform":system,"python_implementation":platform.python_implementation(),
            "python_version":[sys.version_info.major,sys.version_info.minor,sys.version_info.micro]}


def _observation_body(stable_pin, trials, cpu):
    return {"schema":OBS_SCHEMA,"capability_receipt_sha256":stable_pin,
            "measurement_mode":"observed_same_host_generated_fixture_runs",
            "environment":_environment(),"clock":"time.perf_counter_ns",
            "optional_cpu_scope":"time.process_time_ns_harness_parent_only" if cpu else "not_requested",
            "unsupported_measurements":{"peak_rss_bytes":None,"process_tree_cpu_ns":None,
                                        "gpu_memory_bytes":None,"energy_joules":None},
            "trials":trials,
            "summary":{phase:{field:_phase_summary([trial[phase][field] for trial in trials])
                               for field in ("elapsed_wall_ns","harness_parent_cpu_ns")} for phase in PHASES},
            "limitations":OBS_LIMITS}


def _admit(archive, archive_pin, repo, revision):
    manifest, files = buyer._read(archive, archive_pin)
    _must(manifest["revision"] == buyer._revision(revision) and buyer.git_sources(repo,revision)==files,
          "archive differs from trusted committed source")
    raw = paths._read_pin(archive,archive_pin,buyer.MAX_ARCHIVE)
    # Count exact retained bytes of admitted archive payload + archive manifest.
    extracted_source_bytes=sum(len(v) for v in files.values())+len(buyer.NOTICE_BYTES)+len(canonical(manifest)+b"\n")
    return len(raw), extracted_source_bytes


def _proof(p, archive_pin, revision):
    _must(p.get("verified") is True and p.get("archive_sha256")==archive_pin and p.get("revision")==revision
          and p.get("source_commit_provenance_verified") is True and p.get("repeat_byte_identical") is True
          and p.get("repeat_files")==7 and p.get("stdlib_isolated_run_and_verify_count")==4
          and p.get("commercial_release_cleared") is False and p.get("actual_orders")==0,
          "native verified rehearsal required")
    paths._pin(p["rehearsal_sha256"])
    paths._pin(p["generated_completion_sha256"])
    commitments=paths._fields(p["output_commitments"],buyer.DEMO_NAMES)
    for value in commitments.values():
        row=paths._fields(value,{"bytes","sha256"})
        paths._integer(row["bytes"],1,buyer.MAX_FILE)
        paths._pin(row["sha256"])
    _must(commitments["acceptance-complete.json"]["sha256"]==p["generated_completion_sha256"],
          "native generated completion pin mismatch")
    return {"rehearsal_sha256":p["rehearsal_sha256"],"generated_completion_sha256":p["generated_completion_sha256"],
            "output_commitments":commitments}


def _stable(archive_pin,revision,n,archive_bytes,source_bytes,proof,rehearsal_bytes):
    receipt_bytes=sum(x["bytes"] for x in proof["output_commitments"].values())
    trial_bytes=source_bytes+2*receipt_bytes+rehearsal_bytes
    body={"schema":SCHEMA,"scope":"generated_offline_capability_evidence_only",
          "archive_sha256":archive_pin,"revision":revision,"repetitions":n,
          "trial_names":_names(n),"exact_trial_evidence":proof,
          "all_trials_independently_verified_equal":True,
          "logical_retained_bytes":{"input_archive":archive_bytes,"each_extracted_source_tree":source_bytes,
                                    "each_native_receipt_set":receipt_bytes,"each_rehearsal_manifest":rehearsal_bytes,
                                    "each_trial_tree":trial_bytes,"all_trial_trees":trial_bytes*n},
          "measurement_scope":"separate_nonreproducible_observations_not_hashed_here",
          "authorization":dict(AUTHORIZATION),"limitations":LIMITS}
    raw=canonical(body)+b"\n"
    _must(len(raw)<=MAX_FILE,"capability receipt exceeds bound")
    return raw


def _root_inventory(directory,n,complete,observations):
    paths._directory(directory)
    expected=set(_names(n))
    if complete:
        expected.add(COMPLETE)
    if observations:
        expected.add(OBSERVATIONS)
    actual=set()
    for p in directory.iterdir():
        _must(p.name in expected and len(actual)<len(expected),"unexpected benchmark entry")
        actual.add(p.name)
    _must(actual==expected,"unexpected benchmark directory inventory")
    for name in _names(n):
        paths._directory(directory/name)


def _same_trial_proof(p, reference):
    _must(p==reference,"generated trial evidence differs from first independently verified trial")


def _result(stable):
    return {"verified":True,"capability_receipt_sha256":buyer.sha(stable),
            "commercial_release_cleared":False,"external_sharing_cleared":False,
            "operational_observation_authenticity_verified":False}


def run(archive: Path, archive_pin: str, repo: Path, revision: str, directory: Path,
        repetitions: int=3, *, parent_cpu: bool=False):
    n=_repeat(repetitions)
    _must(type(parent_cpu) is bool,"explicit CPU observation option required")
    directory=paths._output_path(directory)
    if directory.exists() or directory.is_symlink():
        raise FileExistsError("fresh benchmark directory required")
    _environment()
    archive_bytes,source_bytes=_admit(archive,archive_pin,repo,revision)
    directory.mkdir()
    trials=[]
    reference=None
    rehearsal_size=None
    for name in _names(n):
        target=directory/name
        formed,t1=_clock(lambda target=target:buyer.rehearse(archive,archive_pin,repo,revision,target),parent_cpu)
        pin=paths._pin(formed["rehearsal_sha256"])
        verified,t2=_clock(lambda target=target,pin=pin:buyer.verify_rehearsal(archive,archive_pin,repo,revision,target,pin),parent_cpu)
        proof=_proof(verified,archive_pin,revision)
        size=len(paths._read_pin(target/buyer.REHEARSAL,pin,buyer.MAX_FILE))
        if reference is None:
            reference,rehearsal_size=proof,size
        else:
            _same_trial_proof(proof,reference)
            _must(size==rehearsal_size,"rehearsal manifest length differs")
        trials.append({"trial":name,"rehearse":t1,"independent_verify":t2})
    _root_inventory(directory,n,False,False)
    stable=_stable(archive_pin,revision,n,archive_bytes,source_bytes,reference,rehearsal_size)
    obs=canonical(_observation_body(buyer.sha(stable),trials,parent_cpu))+b"\n"
    _must(len(obs)<=MAX_FILE,"observations exceed bound")
    write_receipt(directory/OBSERVATIONS,obs)
    _must(paths.read_bounded(directory/OBSERVATIONS,MAX_FILE)==obs,"observations readback differs")
    _root_inventory(directory,n,False,True)
    write_receipt(directory/COMPLETE,stable)
    _must(paths.read_bounded(directory/COMPLETE,MAX_FILE)==stable,"stable receipt readback differs")
    _root_inventory(directory,n,True,True)
    return _result(stable)


def _verify_observations(raw,stable_pin,n):
    body=paths._fields(strict_json(raw),{"schema","capability_receipt_sha256","measurement_mode","environment","clock",
                                        "optional_cpu_scope","unsupported_measurements","trials","summary","limitations"})
    _must(canonical(body)+b"\n"==raw and body["schema"]==OBS_SCHEMA
          and body["capability_receipt_sha256"]==stable_pin
          and body["measurement_mode"]=="observed_same_host_generated_fixture_runs"
          and body["clock"]=="time.perf_counter_ns" and body["limitations"]==OBS_LIMITS,
          "observation envelope mismatch")
    env=paths._fields(body["environment"],{"platform","python_implementation","python_version"})
    _must(env["platform"] in ("win32","linux","darwin") and env["python_implementation"] in ("CPython","PyPy")
          and type(env["python_version"]) is list and len(env["python_version"])==3
          and all(type(v) is int and 0<=v<=999 for v in env["python_version"]), "observation environment invalid")
    cpu=body["optional_cpu_scope"]
    _must(cpu in ("time.process_time_ns_harness_parent_only","not_requested"),"invalid optional CPU scope")
    unsupported=paths._fields(body["unsupported_measurements"],{"peak_rss_bytes","process_tree_cpu_ns",
                                                                 "gpu_memory_bytes","energy_joules"})
    _must(all(v is None for v in unsupported.values()),"unsupported measurements must remain null")
    trials=body["trials"]
    _must(type(trials) is list and len(trials)==n,"wrong observation count")
    for name,trial in zip(_names(n),trials,strict=True):
        row=paths._fields(trial,{"trial",*PHASES})
        _must(row["trial"]==name,"wrong observed trial order")
        for phase in PHASES:
            value=paths._fields(row[phase],{"elapsed_wall_ns","harness_parent_cpu_ns"})
            paths._integer(value["elapsed_wall_ns"],1,MAX_NS)
            if cpu=="not_requested":
                _must(value["harness_parent_cpu_ns"] is None,"CPU reading must remain absent")
            else:
                paths._integer(value["harness_parent_cpu_ns"],0,MAX_NS)
    expected={phase:{field:_phase_summary([trial[phase][field] for trial in trials])
                    for field in ("elapsed_wall_ns","harness_parent_cpu_ns")} for phase in PHASES}
    _must(canonical(body["summary"])==canonical(expected),"observed summary arithmetic differs")
    return {"structure_and_summary_verified":True,"historic_measurement_authenticity_verified":False}


def verify(archive: Path, archive_pin: str, repo: Path, revision: str, directory: Path, expected: str):
    directory=paths._output_path(directory)
    paths._directory(directory)
    stable=paths._read_pin(directory/COMPLETE,expected,MAX_FILE)
    body=strict_json(stable)
    n=_repeat(body["repetitions"])
    _root_inventory(directory,n,True,True)
    archive_bytes,source_bytes=_admit(archive,archive_pin,repo,revision)
    reference=None
    rehearsal_size=None
    pin=paths._pin(body["exact_trial_evidence"]["rehearsal_sha256"])
    for name in _names(n):
        target=directory/name
        verified=buyer.verify_rehearsal(archive,archive_pin,repo,revision,target,pin)
        proof=_proof(verified,archive_pin,revision)
        size=len(paths._read_pin(target/buyer.REHEARSAL,pin,buyer.MAX_FILE))
        if reference is None:
            reference,rehearsal_size=proof,size
        else:
            _same_trial_proof(proof,reference)
            _must(size==rehearsal_size,"rehearsal manifest length differs")
    _must(stable==_stable(archive_pin,revision,n,archive_bytes,source_bytes,reference,rehearsal_size),
          "stable capability receipt differs from recomposition")
    _verify_observations(paths.read_bounded(directory/OBSERVATIONS,MAX_FILE),expected,n)
    _root_inventory(directory,n,True,True)
    return _result(stable) | {"observation_structure_and_summary_verified":True}
