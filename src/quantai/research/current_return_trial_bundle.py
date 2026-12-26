"""Current generated-only portable return trial, distinct from historical multi-family bundle."""
from __future__ import annotations

import io
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from quantai.paper.model import strict_json
from quantai.research import buyer_evaluation_kit as buyer
from quantai.research import private_validation_project as paths
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.public_source_package import _write_member, canonical, safe_source_path, sha

SCHEMA="quantai-generated-return-trial-package-v1"
MANIFEST="RETURN_TRIAL_MANIFEST.json"
START="START_RETURN_TRIAL.py"
README="START_HERE.md"
CAP=2*1024*1024
MAX_FILE=512*1024
MODULES=(
    "__init__","local_validation_sdk","multicurrency/__init__","multicurrency/fx","multicurrency/intake",
    "multicurrency/model","multicurrency/replay","multicurrency/scenario","multicurrency/valuation",
    "paper/__init__","paper/adapter","paper/journal","paper/ledger","paper/model","paper/orders",
    "paper/replay","paper/risk","paper/simulator","research/__init__","research/commercial_sources",
    "research/cross_family_preflight","research/dossier_v2_receipt_checks","research/executed_fill_intake",
    "research/external_forecast_validation","research/external_strategy_validation","research/generated_evaluator_challenges",
    "research/generated_product_overview","research/generated_return_journey","research/intake_validation_handoff",
    "research/local_evidence_dossier","research/private_validation_project","research/return_workflow_parity",
    "research/separate_return_integration","research/separate_return_onboarding","research/validation_change_control",
    "sdk_job_archive","sdk_local_jobs","sdk_status_exchange",
)
ALLOW=frozenset({f"src/quantai/{n}.py" for n in MODULES}|{
    "reports/generated_return_journey_guide.md","reports/generated_product_overview_guide.md",
    "reports/generated_evaluator_challenges_guide.md","reports/commercial_source_policy.json",
})
AUTH=dict.fromkeys(("commercial_release","external_sharing","root_license_granted","actual_buyer_acceptance",
                    "production_approval","customer_savings","actual_orders"),False)
KEY_PATTERN=re.compile(rb"(?:-----BEGIN [A-Z ]*PRIVATE KEY-----|(?:AKIA|ASIA)[A-Z0-9]{16}|gh[pousr]_[A-Za-z0-9]{30,}|sk-[A-Za-z0-9_-]{32,})")

README_BYTES=b"""# Current offline generated return evaluation

This private local trial is not cleared for distribution or commercial use.
Root software ownership/license and third-party or data rights require separate
review. Do not run code solely because a hash matches an untrusted source.

After the owner independently verifies and extracts the exact archive from a
trusted committed repository, run from the extracted folder with Python 3.12+:

    python -I -S -B START_RETURN_TRIAL.py

No package installation, web/server, paid service, market feed, account or
customer data is needed. The launcher checks its exact source-tree manifest,
creates fresh artifacts, runs the native generated return journey, renders the
standalone overview, executes eight generated technical evaluator challenges,
and writes trial-complete.json last. Open artifacts/overview.html locally.
Keep the printed private completion SHA-256. Independently reverify:

    python -I -S -B START_RETURN_TRIAL.py verify YOUR_SAVED_PIN

A second run will refuse existing artifacts. For a clean repeat use a fresh
trusted verified extraction. Existing historical trial bundle is unchanged.
This current narrower bundle uses standard-library Python only; it does not
contain market history, real customer inputs, OpenStatz source, pandas,
third-party installed dependencies, web/static build, repository history,
weights or credentials. No archival runtime equality across platforms is
promised. No actual buyer/production/market-performance or order claim.
A partial trial without a completion marker is not accepted.
"""

START_BYTES=rb'''"""Fixed generated-only local return trial; never dispatch arbitrary inputs."""
import hashlib
import json
import os
import re
import stat
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parent
MANIFEST="RETURN_TRIAL_MANIFEST.json"
CAP=2*1024*1024

def must(ok,message):
    if not ok:
        raise ValueError(message)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def read(path,limit=CAP):
    info=path.lstat()
    must(stat.S_ISREG(info.st_mode) and not getattr(info,"st_file_attributes",0)&0x400
         and 0<info.st_size<=limit,"ordinary bounded file required")
    with path.open("rb") as stream:
        raw=stream.read(limit+1)
    must(len(raw)==info.st_size,"file changed while reading")
    return raw

def manifest_check():
    data=read(ROOT/MANIFEST)
    doc=json.loads(data)
    must(set(doc)=={"schema","scope","revision","entries","authorization"} and doc["schema"]=="quantai-generated-return-trial-package-v1"
         and doc["scope"]=="generated_only_stdlib_trial" and re.fullmatch("[0-9a-f]{40}",doc["revision"])
         and set(doc["authorization"])=={"commercial_release","external_sharing","root_license_granted",
             "actual_buyer_acceptance","production_approval","customer_savings","actual_orders"}
         and all(v is False for v in doc["authorization"].values())
         and data==json.dumps(doc,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n",
         "unsupported source scope")
    entries=doc["entries"]
    must(type(entries) is dict and 2<len(entries)<=64,"bounded source inventory")
    for name,row in entries.items():
        must(re.fullmatch(r"[A-Za-z0-9_/-]+[.]([A-Za-z0-9]+)",name) is not None
             and not name.startswith("/") and all(piece not in ("",".","..") for piece in name.split("/")),
             "unsafe source name")
        must(type(row) is dict and set(row)=={"bytes","sha256"} and type(row["bytes"]) is int
             and 0<row["bytes"]<=CAP and re.fullmatch("[0-9a-f]{64}",row["sha256"]),"invalid entry declaration")
    expected=set(entries)|{MANIFEST}
    dirs={p.as_posix() for name in expected for p in Path(name).parents if p.as_posix()!="."}
    actual=set()
    seen_dirs=set()
    for base,folders,files in os.walk(ROOT,followlinks=False):
        for folder in list(folders):
            p=Path(base)/folder
            rel=p.relative_to(ROOT).as_posix()
            info=p.lstat()
            must(stat.S_ISDIR(info.st_mode) and not getattr(info,"st_file_attributes",0)&0x400,
                 "source directory not ordinary")
            if rel=="artifacts":
                folders.remove(folder)
                continue
            must(rel in dirs,"unexpected source directory")
            seen_dirs.add(rel)
        for name in files:
            rel=(Path(base)/name).relative_to(ROOT).as_posix()
            must(rel in expected,"unexpected source file")
            actual.add(rel)
    must(actual==expected and seen_dirs==dirs,"source inventory incomplete")
    # Check ordinary parent directories before opening any manifested source leaf.
    for name,row in entries.items():
        raw=read(ROOT/name)
        must(len(raw)==row["bytes"] and digest(raw)==row["sha256"],"source file mismatch")
    return digest(data)

def deny_network(event,args):
    if event.startswith("socket.") or event in ("subprocess.Popen","os.system"):
        raise PermissionError("offline generated trial cannot use network or child execution")

def main():
    must(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode,"use python -I -S -B")
    verify=len(sys.argv)==3 and sys.argv[1]=="verify" and re.fullmatch("[0-9a-f]{64}",sys.argv[2])
    must(len(sys.argv)==1 or verify,"fixed generated command or verify pin only")
    sys.addaudithook(deny_network)
    manifest_sha=manifest_check()
    sys.path.insert(0,str(ROOT/"src"))
    from quantai.paper.model import canonical,strict_json
    from quantai.research import generated_return_journey as journey
    from quantai.research import generated_product_overview as overview
    from quantai.research import generated_evaluator_challenges as challenges
    from quantai.research.external_strategy_validation import write_receipt
    artifacts=ROOT/"artifacts"
    marker=artifacts/"trial-complete.json"
    folder=artifacts/"journey"
    report=artifacts/"overview.html"
    challenge_dir=artifacts/"challenges"
    if verify:
        data=read(marker)
        must(digest(data)==sys.argv[2],"independent completion pin mismatch")
        old=strict_json(data)
        jpin=old["journey_sha256"]
        opin=old["overview_sha256"]
        cpin=old["challenge_sha256"]
    else:
        artifacts.mkdir()
        jpin=journey.create(folder)["completion_sha256"]
        opin=overview.create(folder,jpin,report)["report_sha256"]
        cpin=challenges.create(folder,jpin,report,opin,challenge_dir)["result_sha256"]
    must(journey.verify(folder,jpin)["verified"] and overview.verify(folder,jpin,report,opin)["verified"]
         and challenges.verify(folder,jpin,report,opin,challenge_dir,cpin)["verified"],"native trial replay")
    result={"schema":"quantai-generated-return-trial-completion-v1","scope":"generated_only_no_buyer",
            "manifest_sha256":manifest_sha,"journey_sha256":jpin,"overview_sha256":opin,
            "challenge_sha256":cpin,"verified":True,"commercial_release":False,
            "actual_buyer_acceptance":False,"actual_orders":0}
    encoded=canonical(result)+b"\n"
    must(set(p.name for p in artifacts.iterdir())==({"journey","overview.html","challenges","trial-complete.json"}
         if verify else {"journey","overview.html","challenges"}),"unexpected trial output inventory")
    must(manifest_check()==manifest_sha,"source changed")
    if verify:
        must(encoded==data,"trial completion differs from exact recomposition")
    else:
        write_receipt(marker,encoded)
    print(json.dumps({**result,"completion_sha256":digest(encoded)},sort_keys=True))
    return 0

if __name__=="__main__":
    try:
        raise SystemExit(main())
    except (ValueError,OSError,ArithmeticError,TypeError,KeyError,ImportError):
        print("Generated return trial refused; check trusted extraction, fixed flags and independent pin.",file=sys.stderr)
        raise SystemExit(2)
'''


def must(ok, message):
    if not ok:
        raise ValueError(message)


def sources(repo,revision):
    buyer._revision(revision)
    must(buyer._git(repo,"cat-file","-t",revision)==b"commit\n","exact commit required")
    root=buyer._git(repo,"ls-tree","--name-only",revision).decode().splitlines()
    must(not any(x.upper().startswith(("LICENSE","COPYING","NOTICE")) for x in root),
         "root rights material changed; review required")
    listing=buyer._git(repo,"ls-tree","-rlz",revision,"--",*sorted(ALLOW))
    result={}
    for row in listing.split(b"\0"):
        if not row:
            continue
        info,name=row.split(b"\t",1)
        mode,kind,oid,size=info.decode().split()
        name=name.decode()
        must(name in ALLOW and name not in result and mode=="100644" and kind=="blob"
             and 0<int(size)<=MAX_FILE,"unexpected Git source entry")
        safe_source_path(name)
        raw=buyer._git(repo,"cat-file","blob",oid)
        must(len(raw)==int(size) and KEY_PATTERN.search(raw) is None,"source size or obvious credential marker")
        result[name]=raw
    must(set(result)==ALLOW,"incomplete allowlist")
    return result


def payload(repo,revision):
    files=sources(repo,revision)
    return {**files,START:START_BYTES,README:README_BYTES}


def archive_bytes(revision,files):
    buyer._revision(revision)
    must(set(files)==ALLOW|{START,README} and files[START]==START_BYTES and files[README]==README_BYTES
         and all(type(x) is bytes and 0<len(x)<=MAX_FILE for x in files.values()),"payload scope mismatch")
    must(all(KEY_PATTERN.search(raw) is None for raw in files.values()),"obvious credential marker")
    doc={"schema":SCHEMA,"scope":"generated_only_stdlib_trial","revision":revision,
         "entries":{n:{"sha256":sha(v),"bytes":len(v)} for n,v in sorted(files.items())},
         "authorization":dict(AUTH)}
    full={**files,MANIFEST:canonical(doc)+b"\n"}
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_STORED,allowZip64=False) as z:
        for n,v in sorted(full.items()):
            _write_member(z,n,v,0o100644)
    raw=out.getvalue()
    must(len(raw)<=CAP,"archive exceeds byte bound")
    return raw


def summary(raw,revision):
    return {"archive_sha256":sha(raw),"archive_bytes":len(raw),"revision":revision,
            "source_file_count":len(ALLOW),"archive_file_count":len(ALLOW)+3,
            "commercial_release_cleared":False}


def build(repo,revision,output):
    output=buyer._checked_archive(output,False)
    if output.exists() or output.is_symlink():
        raise FileExistsError("fresh archive required")
    raw=archive_bytes(revision,payload(repo,revision))
    write_receipt(output,raw)
    must(paths.read_bounded(output,CAP)==raw,"archive readback mismatch")
    return summary(raw,revision)


def verified_bytes(repo,revision,archive,expected):
    observed=paths._read_pin(buyer._checked_archive(archive,True),expected,CAP)
    must(observed==archive_bytes(revision,payload(repo,revision)),"archive differs from exact committed sources")
    return observed


def verify(repo,revision,archive,expected):
    return {**summary(verified_bytes(repo,revision,archive,expected),revision),"verified":True}


def extract(repo,revision,archive,expected,directory):
    directory=paths._output_path(directory)
    if directory.exists() or directory.is_symlink():
        raise FileExistsError("fresh extraction required")
    raw=verified_bytes(repo,revision,archive,expected)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        members={n:z.read(n) for n in z.namelist()}
    directory.mkdir()
    for name,blob in members.items():
        p=directory/name
        p.parent.mkdir(parents=True,exist_ok=True)
        write_receipt(p,blob)
    buyer._inventory(directory,members)
    return {**summary(raw,revision),"verified":True}


def _execute(root,*args):
    try:
        cp=subprocess.run([sys.executable,"-I","-S","-B",str(root/START),*args],
                          cwd=root,capture_output=True,timeout=90,check=True)
    except subprocess.SubprocessError:
        raise ValueError("extracted trial failed") from None
    must(0<len(cp.stdout)<=MAX_FILE,"trial output size")
    return strict_json(cp.stdout)


def rehearse(repo,revision,archive,expected,directory):
    directory=paths._output_path(directory)
    extract(repo,revision,archive,expected,directory)
    first=_execute(directory)
    pin=first["completion_sha256"]
    must(_execute(directory,"verify",pin)==first,"extracted trial independent verify mismatch")
    with tempfile.TemporaryDirectory(prefix="quantai-return-trial-reference-") as temp:
        reference=Path(temp)/"reference"
        # Independently materialize committed source, not a second blind extraction.
        raw=archive_bytes(revision,payload(repo,revision))
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            members={n:z.read(n) for n in z.namelist()}
        reference.mkdir()
        for name,blob in members.items():
            p=reference/name
            p.parent.mkdir(parents=True,exist_ok=True)
            write_receipt(p,blob)
        buyer._inventory(reference,members)
        other=_execute(reference)
        must(other==first and _execute(reference,"verify",other["completion_sha256"])==other,
             "trusted same-runtime reference mismatch")
    return {"archive_sha256":expected,"generated_completion_sha256":pin,"verified":True,
            "standard_library_only_execution":True,"actual_buyer_acceptance":False,"commercial_release_cleared":False}
