"""Executable generated evaluator challenges; no manual or buyer evidence is collected."""
from __future__ import annotations

import tempfile
from fractions import Fraction
from html import escape
from pathlib import Path

from quantai.paper.model import canonical, strict_json
from quantai.research import generated_product_overview as overview
from quantai.research import generated_return_journey as journey
from quantai.research import private_validation_project as paths
from quantai.research.external_strategy_validation import write_receipt

SCHEMA = "quantai-generated-evaluator-challenges-v1"
JSON = "evaluator-challenges.json"
HTML = "evaluator-challenges.html"
PROOF = "PRIVATE-input-commitments.json"
CAP = 64 * 1024
GATES = (
    ("original_journey", "Recompute the pinned generated journey and exact local inventory."),
    ("overview", "Recompute the separately pinned standalone presentation from the journey."),
    ("hand_oracle", "Check independently compounded fractions, drawdown and exact common support."),
    ("wrong_source_pin", "Require rejection of a wrong original source commitment."),
    ("ledger_mismatch", "Require rejection of a repinned but mismatched expected-date ledger before scoring."),
    ("status_mismatch", "Require rejection of changed categorical status with both stale and fully re-pinned contradictory contracts."),
    ("archive_and_restore", "Reject repinned damaged backup, then restore original and recompute native job from original generated inputs."),
    ("overview_tamper", "Reject repinned changed local presentation despite the hash matching its changed bytes."),
)
AUTH = dict.fromkeys(("actual_buyer_evidence","consent_verified","customer_savings","independent_market_performance",
                      "current_dependency_security_cleared","root_license_granted","source_rights_verified",
                      "commercial_release","external_sharing","production_approval","actual_orders","valuation"),False)


def must(ok, message):
    if not ok:
        raise ValueError(message)


def reject(operation, expected_message):
    # An arbitrary crash or incidental I/O error is not a successful refusal.
    try:
        operation()
    except ValueError as error:
        must(expected_message in str(error), "wrong rejection reason")
    else:
        raise ValueError("negative control unexpectedly accepted")


def run_challenges(source, source_pin, report, report_pin):
    source = paths._output_path(source)
    report = overview._target(report, source, True)
    baseline_marker = paths._read_pin(source/journey.COMPLETE, source_pin, journey.CAP)
    baseline_report = paths._read_pin(report, report_pin, overview.REPORT_CAP)
    must(journey.verify(source, source_pin)["verified"], "original generated replay failed")
    must(overview.verify(source, source_pin, report, report_pin)["verified"], "overview replay failed")
    original = journey.inventory(source, True)
    marker = strict_json(baseline_marker)
    # Bound the snapshot and compare to already verified completion before using it.
    must(marker["scope"]=="generated_only_no_actual_buyer" and marker["eight_steps_completed"] is True
         and marker["files"]=={n:{"bytes":len(raw),"sha256":paths._sha(raw)} for n,raw in original.items()},
         "source snapshot differs")
    n = strict_json(original["direct/"+journey.direct.NATIVE])
    s = Fraction(101,100)*Fraction(98,100)*Fraction(103,100)-1
    b = Fraction(1002,1000)*Fraction(1001,1000)*Fraction(995,1000)*Fraction(101,100)-1
    # Fixed explicit small floating tolerance for the synthetic hand oracle only.
    must(abs(n["strategy"]["total_return"]-float(s)) <= 1e-12
         and abs(n["benchmark"]["total_return"]-float(b)) <= 1e-12
         and abs(n["strategy"]["max_drawdown"]-0.02) <= 1e-12
         and n["coverage"]["observations"]==4 and n["coverage"]["unobserved_nominal_slots"]==1,
         "synthetic hand oracle mismatch")
    wrong = "0"*64 if source_pin!="0"*64 else "1"*64
    reject(lambda: journey.verify(source,wrong), "pin")
    with tempfile.TemporaryDirectory(prefix="quantai-evaluator-challenges-") as scratch:
        root = Path(scratch)
        # All source material in scratch is from the independently verified generated fixture.
        values = {n.split("/",1)[1]: raw for n,raw in original.items() if n.startswith("inputs/")}
        altered = values["ledger.txt"].replace(b"2026-01-07", b"2026-01-06")
        must(altered!=values["ledger.txt"], "ledger control mutation absent")
        args = [journey.pinned(values[k]) for k in ("strategy.txt","benchmark.txt")]
        reject(lambda: journey.onboard.compose(*args,journey.pinned(altered),
                                               journey.pinned(values["onboard-config.json"])),
               "identical ordered labels")
        # Repin the modified bytes and keep the independently validated unchanged schema contract.
        ex = journey.exchange
        raw = original["status/"+ex.CSV]
        mutated = raw.replace(b"native_descriptive_receipt_completed",b"job_refused")
        must(mutated!=raw,"status control mutation absent")
        altered_csv = root/"altered-status.txt"
        contract = root/"contract.json"
        index_dir = root/"status-input"
        journey.put(index_dir,{n.split("/",1)[1]:v for n,v in original.items() if n.startswith("status-input/")})
        write_receipt(altered_csv,mutated)
        contract_bytes = original["status/"+ex.CONTRACT]
        write_receipt(contract,contract_bytes)
        index = index_dir/"index.json"
        reject(lambda: ex.verify(index,paths._sha(original["status-input/index.json"]),altered_csv,
                                 paths._sha(mutated),contract,paths._sha(contract_bytes)), "contract CSV identity mismatch")
        # Reframe the contradictory row using freshly matching CSV identity and contract digest.
        framed = strict_json(contract_bytes)
        del framed["content_sha256"]
        framed.update(csv_sha256=paths._sha(mutated),csv_bytes=len(mutated))
        reframe = canonical({**framed,"content_sha256":paths._sha(canonical(framed))})+b"\n"
        altered_contract=root/"altered-contract.json"
        write_receipt(altered_contract,reframe)
        reject(lambda: ex.verify(index,paths._sha(original["status-input/index.json"]),altered_csv,
                                 paths._sha(mutated),altered_contract,paths._sha(reframe)), "failure status mismatch")
        # Append a byte to a valid stored ZIP and re-pin it. Container canonicality must fail.
        damaged = root/"damaged.zip"
        damaged_bytes = original["backup.zip"]+b"x"
        write_receipt(damaged,damaged_bytes)
        reject(lambda: journey.archive.inspect(damaged,paths._sha(damaged_bytes)), "noncanonical archive container")
        backup = root/"backup.zip"
        write_receipt(backup, original["backup.zip"])
        restored = root/"restored"
        rr = journey.archive.restore(backup, marker["archive_sha256"], restored)
        prepared = root/"prepared"
        journey.put(prepared,{n.split("/",1)[1]:v for n,v in original.items() if n.startswith("prepared/")})
        spec = prepared/journey.onboard.MANIFEST
        must(rr["exact_restored_inventory_checked"] and not rr["private_native_present"]
             and journey.jobs.verify(spec,paths._sha(original["prepared/"+journey.onboard.MANIFEST]),restored,
                                     marker["job_completion_sha256"])["exact_local_recomputation"],
             "restored original source replay failed")
        changed_report = root/"mutated-overview.html"
        changed = baseline_report+b"<!-- mutated -->"
        write_receipt(changed_report,changed)
        reject(lambda: overview.verify(source,source_pin,changed_report,paths._sha(changed)),
               "presentation differs from exact generated source replay")
    must(paths._read_pin(source/journey.COMPLETE,source_pin,journey.CAP)==baseline_marker
         and journey.inventory(source,True)==original
         and paths._read_pin(report,report_pin,overview.REPORT_CAP)==baseline_report,"original evidence changed")
    return {"schema":SCHEMA,"scope":"generated_exercise_no_actual_buyer",
            "gates":[{"id":k,"criterion":v,"outcome":"passed_generated_technical_control"} for k,v in GATES],
            "technical_gates_completed":len(GATES),"observed_human_evaluations":0,
            "measured_customer_time":None,"actual_buyer_acceptance":"not_established",
            "local_stack_scope":"generated_standard_library_workflow_only",
            "unresolved":["owner_and_third_party_rights","current_full_stack_dependency_review",
                          "authorized_external_evaluator_and_actual_observation","production_and_commercial_release"],
            "authorization":dict(AUTH)}


def render(doc):
    rows="".join(f'<li><strong>{escape(x["id"].replace("_"," "))}</strong>: '
                 f'{escape(x["criterion"])} <span>Passed generated technical control.</span></li>' for x in doc["gates"])
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>QuantAI generated evaluator challenges</title><h1>Run your own generated acceptance exercise</h1>'
            f'<p>Eight machine-executed local technical controls. No observed human evaluator or actual buyer acceptance.</p>'
            f'<ol>{rows}</ol><h2>Next step for an actual pilot</h2><p>Obtain owner/source rights and authorized evaluator consent; '
            f'complete dependency and environment review, then define and observe one customer-local task. '
            f'No human time, actual savings, valuation, market performance, releases or trades are established.</p>'
            f'<p>Keep this generated evaluation private; external sharing is not cleared.</p></html>\n').encode()


def compose(source, source_pin, report, report_pin, private_proof=False):
    must(type(private_proof) is bool,"explicit private proof option")
    doc=run_challenges(source,source_pin,report,report_pin)
    files={JSON:canonical(doc)+b"\n",HTML:render(doc)}
    if private_proof:
        files[PROOF]=canonical({"schema":"quantai-generated-evaluator-private-proof-v1",
                               "source_completion_sha256":source_pin,"overview_sha256":report_pin,
                               "redacted_result_sha256":paths._sha(files[JSON]),"external_sharing_cleared":False})+b"\n"
    return files


def create(source, source_pin, report, report_pin, output, private_proof=False):
    output=paths._output_path(output)
    must(not output.is_relative_to(paths._output_path(source)),"output inside evidence inventory")
    if output.exists() or output.is_symlink():
        raise FileExistsError("fresh local output required")
    files=compose(source,source_pin,report,report_pin,private_proof)
    output.mkdir()
    for k in sorted(set(files)-{JSON}):
        write_receipt(output/k,files[k])
    write_receipt(output/JSON,files[JSON])  # completion last
    paths._readback(output,files)
    return {"result_sha256":paths._sha(files[JSON]),"private_proof":private_proof,"external_sharing_cleared":False}


def verify(source,source_pin,report,report_pin,output,expected,private_proof=False):
    output=paths._output_path(output)
    raw=paths._read_pin(output/JSON,expected,CAP)
    files=compose(source,source_pin,report,report_pin,private_proof)
    must(raw==files[JSON],"challenge result differs from exact recomputation")
    paths._readback(output,files)
    return {"result_sha256":expected,"private_proof":private_proof,"external_sharing_cleared":False,"verified":True}
