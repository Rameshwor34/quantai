"""Private first-run/retained-run triage for the current generated return trial package."""
from __future__ import annotations

import io
import os
import subprocess
import sys
import tempfile
import zipfile
from html import escape
from pathlib import Path

from quantai.paper.model import canonical, strict_json
from quantai.research import current_return_trial_bundle as bundle
from quantai.research import private_validation_project as paths
from quantai.research.external_strategy_validation import write_receipt

SCHEMA="quantai-current-return-trial-support-v1"
JSON="support-status.json"
HTML="support-status.html"
PROOF="PRIVATE-support-commitments.json"
CAP=128*1024
AUTH=dict.fromkeys(("customer_acceptance","external_sharing","commercial_release","security_certification",
                    "install_authorized","production_approval","actual_orders"),False)
ACTIONS={
    "archive_untrusted":"Obtain a trusted exact archive pin and reviewed full Git revision. Do not execute or extract this archive.",
    "not_extracted":"Use the verified owner-controlled bundle extractor into a fresh directory; do not overwrite an existing folder.",
    "source_mismatch":"Retain the current folder and extract the trusted archive into a new directory. Do not execute the changed extraction.",
    "runtime_unavailable":"Use a compatible already-authorized Python 3.12+ final runtime. No installation is performed here.",
    "ready_not_run":"Run the verified extracted launcher with python -I -S -B START_RETURN_TRIAL.py; retain its completion pin.",
    "partial_unverified":"Preserve partial output for diagnosis; use a new trusted extraction rather than retrying in place.",
    "completion_unpinned":"Obtain the independently recorded completion pin before claiming a verified retained trial.",
    "completion_pin_mismatch":"Retain original output and pin; investigate identity mismatch without overwriting or re-pinning it as if trusted.",
    "replay_unavailable":"Independent fresh trusted-source replay could not complete on this runtime; no retained-result verdict.",
    "retained_output_mismatch":"A trusted fresh replay differs from the retained output. Investigate changed files or compatible-runtime differences; do not call the result verified.",
    "completed_reverified":"Generated exact retained result reproduced independently. A future consented evaluator still requires separate rights, runtime and actual task observation.",
}


def must(ok,message):
    if not ok:
        raise ValueError(message)


def runtime():
    # Current host probe itself is separate from evidence of a historical run.
    version=list(sys.version_info[:3])
    supported=sys.version_info[:2]>=(3,12) and sys.version_info.releaselevel=="final"
    probe="not_attempted_unsupported_minimum"
    if supported:
        statement=("import sys,hashlib,json,zipfile,tempfile,decimal,fractions,re;"
                   "assert sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode")
        try:
            process=subprocess.run([sys.executable,"-I","-S","-B","-c",statement],stdin=subprocess.DEVNULL,
                                   capture_output=True,timeout=15,check=False)
            probe="isolated_stdlib_probe_pass" if process.returncode==0 else "isolated_stdlib_probe_failed"
        except (OSError,subprocess.SubprocessError):
            probe="isolated_stdlib_probe_unavailable"
    return {"python_version":version,"platform":sys.platform,"minimum_final_runtime_met":supported,
            "isolated_stdlib_probe":probe,"installed_or_changed":False}


def source_tree(root,members):
    """Verify exact archive source tree, skipping only the ordinary artifacts root."""
    paths._directory(root)
    dirs={p.as_posix() for name in members for p in Path(name).parents if p.as_posix()!="."}
    seen_dirs=set()
    seen_files=set()
    artifacts_present=False
    for base,folders,files in os.walk(root,followlinks=False):
        for folder in list(folders):
            child=Path(base)/folder
            rel=child.relative_to(root).as_posix()
            paths._directory(child)
            if rel=="artifacts":
                artifacts_present=True
                folders.remove(folder)
                continue
            must(rel in dirs,"unrecognized source directory")
            seen_dirs.add(rel)
        for file in files:
            child=Path(base)/file
            rel=child.relative_to(root).as_posix()
            must(rel in members and rel not in seen_files,"unrecognized source file")
            must(paths.read_bounded(child,bundle.MAX_FILE)==members[rel],"trusted source bytes differ")
            seen_files.add(rel)
    must(seen_files==set(members) and seen_dirs==dirs,"source inventory incomplete")
    return artifacts_present


def fresh_reference(members):
    # Execute only independently trusted source in newly materialized scratch.
    # No retained extraction code is executed and no retained source data is supplied.
    with tempfile.TemporaryDirectory(prefix="quantai-return-trial-support-reference-") as tmp:
        root=Path(tmp)/"reference"
        root.mkdir()
        for name,raw in members.items():
            file=root/name
            file.parent.mkdir(parents=True,exist_ok=True)
            write_receipt(file,raw)
        bundle.buyer._inventory(root,members)
        first=bundle._execute(root)
        must(bundle._execute(root,"verify",first["completion_sha256"])==first,"trusted independent replay mismatch")
        expected={}
        for base,dirs,names in os.walk(root/"artifacts",followlinks=False):
            for folder in dirs:
                paths._directory(Path(base)/folder)
            for name in names:
                must(len(expected)<64,"generated artifact count exceeds bound")
                file=Path(base)/name
                expected[file.relative_to(root).as_posix()]=paths.read_bounded(file,bundle.MAX_FILE)
        must(sum(map(len,expected.values()))<=bundle.CAP,"generated artifact bytes exceed bound")
        bundle.buyer._inventory(root,{**members,**expected})
        return first,expected


def _status(result,value):
    result["status"]=value
    result["next_action"]=ACTIONS[value]
    return result


def inspect(repo,revision,archive,archive_pin,extraction,completion_pin=None):
    # Malformed caller claims are request failures rather than useful support verdicts.
    bundle.buyer._revision(revision)
    paths._pin(archive_pin)
    if completion_pin is not None:
        paths._pin(completion_pin)
    report={"schema":SCHEMA,"scope":"generated_current_return_trial_only","runtime":runtime(),
            "archive_exact_committed_verified":False,"source_tree_exact":False,"artifact_state":"unobserved",
            "independent_completion_pin_supplied":completion_pin is not None,
            "trusted_fresh_replay_executed":False,"retained_output_exact_reverified":False,
            "rights_review_required":True,"authorization":dict(AUTH)}
    try:
        raw=bundle.verified_bytes(repo,revision,archive,archive_pin)
    except (ValueError,OSError,subprocess.SubprocessError):
        return _status(report,"archive_untrusted")
    report["archive_exact_committed_verified"]=True
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        members={n:z.read(n) for n in z.namelist()}
    try:
        root=paths._output_path(extraction)
        if not root.exists():
            return _status(report,"not_extracted")
        artifacts=source_tree(root,members)
    except (ValueError,OSError):
        return _status(report,"source_mismatch")
    report["source_tree_exact"]=True
    if not artifacts:
        report["artifact_state"]="not_started"
        if report["runtime"]["isolated_stdlib_probe"]!="isolated_stdlib_probe_pass":
            return _status(report,"runtime_unavailable")
        return _status(report,"ready_not_run")
    marker=root/"artifacts"/"trial-complete.json"
    if not marker.exists() and not marker.is_symlink():
        report["artifact_state"]="completion_missing"
        return _status(report,"partial_unverified")
    report["artifact_state"]="completion_present_unverified"
    if completion_pin is None:
        return _status(report,"completion_unpinned")
    try:
        observed=paths._read_pin(marker,completion_pin,CAP)
    except (ValueError,OSError):
        return _status(report,"completion_pin_mismatch")
    report["artifact_state"]="completion_bytes_pinned"
    if report["runtime"]["isolated_stdlib_probe"]!="isolated_stdlib_probe_pass":
        return _status(report,"runtime_unavailable")
    try:
        expected,output=fresh_reference(members)
    except (ValueError,OSError,subprocess.SubprocessError,TypeError,KeyError,ArithmeticError):
        return _status(report,"replay_unavailable")
    report["trusted_fresh_replay_executed"]=True
    try:
        must(expected["completion_sha256"]==completion_pin and output["artifacts/trial-complete.json"]==observed,
             "fresh completion differs")
        bundle.buyer._inventory(root,{**members,**output})
        must(paths._read_pin(marker,completion_pin,CAP)==observed,"retained completion changed")
    except (ValueError,OSError,KeyError):
        return _status(report,"retained_output_mismatch")
    report["artifact_state"]="generated_complete_exact_replay"
    report["retained_output_exact_reverified"]=True
    return _status(report,"completed_reverified")


def render(doc):
    labels=(("Archive exact committed verification",doc["archive_exact_committed_verified"]),
            ("Retained source exact",doc["source_tree_exact"]),("Artifact state",doc["artifact_state"]),
            ("Trusted replay completed",doc["trusted_fresh_replay_executed"]),
            ("Retained output reverified",doc["retained_output_exact_reverified"]))
    rows="".join(f"<li>{escape(k)}: {escape(str(v))}</li>" for k,v in labels)
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><title>Private generated trial support</title>'
            f'<h1>Generated return trial: {escape(doc["status"].replace("_"," "))}</h1><ul>{rows}</ul>'
            f'<h2>Next action</h2><p>{escape(doc["next_action"])}</p>'
            f'<p>Local generated support only. No customer, security, production, software license, external sharing or trade approval.</p></html>\n').encode()


def compose(repo,revision,archive,archive_pin,extraction,completion_pin=None,private_proof=False):
    must(type(private_proof) is bool,"explicit private proof mode")
    doc=inspect(repo,revision,archive,archive_pin,extraction,completion_pin)
    files={JSON:canonical(doc)+b"\n",HTML:render(doc)}
    if private_proof:
        files[PROOF]=canonical({"schema":"quantai-private-return-trial-support-commitments-v1",
                               "declared_revision":revision,"declared_archive_pin":archive_pin,
                               "declared_completion_pin":completion_pin,
                               "result_sha256":paths._sha(files[JSON]),"external_sharing_cleared":False})+b"\n"
    return files


def create(repo,revision,archive,archive_pin,extraction,completion_pin,output,private_proof=False):
    output=paths._output_path(output)
    # Keep report/optional commitments separate from the retained extraction.
    must(not output.is_relative_to(paths._output_path(extraction)),"support output inside extraction")
    if output.exists() or output.is_symlink():
        raise FileExistsError("fresh support output required")
    files=compose(repo,revision,archive,archive_pin,extraction,completion_pin,private_proof)
    output.mkdir()
    for n in sorted(set(files)-{JSON}):
        write_receipt(output/n,files[n])
    write_receipt(output/JSON,files[JSON])
    paths._readback(output,files)
    return {"support_sha256":paths._sha(files[JSON]),"status":strict_json(files[JSON])["status"],
            "private_proof":private_proof,"external_sharing_cleared":False}


def verify(repo,revision,archive,archive_pin,extraction,completion_pin,output,expected,private_proof=False):
    output=paths._output_path(output)
    raw=paths._read_pin(output/JSON,expected,CAP)
    files=compose(repo,revision,archive,archive_pin,extraction,completion_pin,private_proof)
    must(raw==files[JSON],"support state or current runtime differs; create a fresh diagnosis")
    paths._readback(output,files)
    return {"support_sha256":expected,"status":strict_json(raw)["status"],"verified":True,
            "private_proof":private_proof,"external_sharing_cleared":False}
