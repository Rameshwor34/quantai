"""Allowlisted local synthetic-study orchestration, not an arbitrary command runner.

Only fixed Python profiles are available: no custom command, arbitrary input,
network/deployment/registered holdout jobs or credentials. Python audit hooks
deny common network, process and filesystem-write APIs in child processes;
they are defense-in-depth, not an operating-system sandbox for native code.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
from importlib.metadata import version
from pathlib import Path

from quantai.backtest.checkpoint_study import _atomic_write, _exclusive
from quantai.backtest.execution_study import PANEL_SHA256

SCHEMA="local_synthetic_experiment_plan_v1"
PROFILES={
    "prospective_fixture":{"script":"scripts/run_prospective_fixture.py","timeout_seconds":30,"max_output_bytes":262144,
                           "scope":"eight synthetic phase-lock fixtures","inputs":()},
    "econometric_control":{"script":"scripts/run_econometric_control.py","timeout_seconds":60,"max_output_bytes":524288,
                           "scope":"32 synthetic econometric cases, 96 lightweight cost paths","inputs":()},
    "execution_study":{"script":"scripts/run_execution_study.py","timeout_seconds":60,"max_output_bytes":524288,
                       "scope":"18 pinned synthetic cash-execution cases","inputs":tuple(f"apps/web/public/data/returns/{p}.json" for p in PANEL_SHA256)},
}
WRAPPER = r"""
import os, runpy, sys
def guard(event, args):
    if event.startswith("socket.") or event.startswith("subprocess.") or event in {
        "os.system","os.spawn","os.exec","os.fork","os.posix_spawn","os.chdir",
        "os.mkdir","os.rmdir","os.remove","os.rename","os.symlink","os.link","os.chmod",
        "os.truncate","os.utime","os.startfile",
    }:
        raise PermissionError("experiment profile prohibited side effect")
    if event == "open":
        flags=args[2]
        mask=os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND
        if isinstance(flags,int) and flags & mask:
            raise PermissionError("experiment profile filesystem write denied")
sys.addaudithook(guard)
script=sys.argv[1]
sys.argv=[script]
runpy.run_path(script,run_name="__main__")
"""


def _root() -> Path:
    return Path(__file__).resolve().parents[3]


def _canonical(obj) -> bytes:
    return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")


def _digest(obj) -> str:
    return hashlib.sha256(_canonical(obj)).hexdigest()


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _input_fingerprint(root: Path, names: tuple[str,...]) -> dict:
    out={}
    for name in names:
        path=root/name
        if path.is_symlink() or not path.is_file() or path.stat().st_size>2_000_000:
            raise ValueError("missing/oversize pinned profile input")
        actual=_sha(path)
        if actual!=PANEL_SHA256[path.stem]:
            raise ValueError("pinned synthetic input digest mismatch")
        out[name]={"bytes":path.stat().st_size,"sha256":actual}
    return out


def _sources(root: Path, profiles: tuple[str,...]) -> dict:
    src=root/"src/quantai"
    files=[Path(__file__),src/"config.py",src/"__init__.py"]
    for package in ("backtest","validate"):
        files.extend(sorted((src/package).glob("*.py")))
    files.extend(root/PROFILES[name]["script"] for name in profiles)
    return {p.relative_to(root).as_posix():_sha(p) for p in files}


def create_plan(profiles: tuple[str,...], *, skip: tuple[str,...]=()) -> dict:
    if not profiles or len(profiles)!=len(set(profiles)) or not set(profiles)<=set(PROFILES):
        raise ValueError("only unique allowlisted profiles are accepted")
    if len(skip)!=len(set(skip)) or not set(skip)<=set(profiles):
        raise ValueError("skip must be a unique subset of selected profiles")
    root=_root()
    ordered=tuple(name for name in PROFILES if name in profiles)
    body={
        "schema":SCHEMA,"profiles":[{"name":name,"script":PROFILES[name]["script"],"argv":[],
            "scope":PROFILES[name]["scope"],"timeout_seconds":PROFILES[name]["timeout_seconds"],
            "max_output_bytes":PROFILES[name]["max_output_bytes"],
            "inputs":_input_fingerprint(root,PROFILES[name]["inputs"]),"skip":name in skip} for name in ordered],
        "source_sha256":_sources(root,ordered),"wrapper_sha256":hashlib.sha256(WRAPPER.encode()).hexdigest(),
        "runtime":{"python":sys.version,"system":platform.system(),"machine":platform.machine(),
                   "packages":{p:version(p) for p in ("numpy","pandas","scipy","scikit-learn")},
                   "thread_limit":1},
        "policy":{"network":False,"deployment":False,"registered_holdout":False,"raw_publication":False,
                  "arbitrary_commands":False,"write_policy":"child read-only via Python audit hooks"},
        "total_timeout_seconds":sum(PROFILES[name]["timeout_seconds"] for name in ordered if name not in skip),
    }
    return {**body,"plan_sha256":_digest(body)}


def _environment() -> dict[str,str]:
    # Do not forward API keys, cloud tokens, proxy or application credentials.
    names=("SystemRoot","WINDIR","TEMP","TMP","PATH","COMSPEC","LANG")
    env={k:os.environ[k] for k in names if k in os.environ}
    env.update({"OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1",
                "NUMEXPR_NUM_THREADS":"1","PYTHONDONTWRITEBYTECODE":"1"})
    return env


def _payload_ok(profile: str,payload: dict) -> bool:
    if not isinstance(payload,dict) or payload.get("holdout_opened",False) is not False:
        return False
    digest_key={"prospective_fixture":"family_sha256","econometric_control":"receipt_sha256","execution_study":"receipt_sha256"}[profile]
    expected={"prospective_fixture":("fixtures",8),"econometric_control":("runs",32),"execution_study":("runs",18)}[profile]
    actual=payload.get(expected[0])
    return (isinstance(actual,list) and len(actual)==expected[1] and
            payload.get(digest_key)==_digest({k:v for k,v in payload.items() if k!=digest_key}))


def _execute(profile: dict) -> dict:
    """Fixed argv only, bounded wall clock and output sizes; no shell."""
    if profile["skip"]:
        return {"status":"skipped","reason":"predeclared_skip","payload":None}
    name=profile["name"]
    root=_root()
    script=root/PROFILES[name]["script"]
    argv=[sys.executable,"-I","-B","-c",WRAPPER,str(script)]
    with tempfile.TemporaryDirectory(prefix="quantai-profile-") as temp:
        out,err=Path(temp)/"stdout",Path(temp)/"stderr"
        with out.open("wb") as stdout,err.open("wb") as stderr:
            proc=subprocess.Popen(argv,cwd=root,env=_environment(),stdout=stdout,stderr=stderr,shell=False)
            deadline=time.monotonic()+profile["timeout_seconds"]
            reason=None
            try:
                while proc.poll() is None:
                    if time.monotonic()>deadline:
                        reason="timeout"
                        break
                    if out.stat().st_size>profile["max_output_bytes"] or err.stat().st_size>profile["max_output_bytes"]:
                        reason="output_limit"
                        break
                    time.sleep(.05)
            finally:
                if proc.poll() is None:
                    proc.kill()
                proc.wait()
        if reason is None and (out.stat().st_size>profile["max_output_bytes"] or err.stat().st_size>profile["max_output_bytes"]):
            reason="output_limit"
        if reason is None and proc.returncode!=0:
            reason="nonzero_exit"
        if reason:
            # Do not expose arbitrary stderr content or environment details.
            return {"status":"failed","reason":reason,"payload":None,
                    "returncode":proc.returncode,"stderr_bytes":err.stat().st_size}
        try:
            payload=json.loads(out.read_bytes(),parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
            if not _payload_ok(name,payload):
                raise ValueError("profile receipt mismatch")
        except (ValueError,TypeError):
            return {"status":"failed","reason":"invalid_profile_receipt","payload":None,"returncode":proc.returncode}
        return {"status":"completed","reason":None,"payload":payload}


def _unit(plan: dict,profile: dict,result: dict) -> dict:
    body={"plan_sha256":plan["plan_sha256"],"profile":profile["name"],**result}
    return {**body,"unit_sha256":_digest(body)}


def _verify_plan(plan: dict) -> None:
    if plan.get("schema")!=SCHEMA or plan.get("plan_sha256")!=_digest({k:v for k,v in plan.items() if k!="plan_sha256"}):
        raise ValueError("plan receipt mismatch")
    profiles=plan["profiles"]
    names=[p["name"] for p in profiles]
    if names!=[n for n in PROFILES if n in names] or not names:
        raise ValueError("invalid plan allowlist")
    for p in profiles:
        cfg=PROFILES[p["name"]]
        if any(p[k]!=cfg[k] for k in ("script","scope","timeout_seconds","max_output_bytes")) or p["argv"]!=[]:
            raise ValueError("plan contains nonallowlisted execution settings")
        if set(p["inputs"])!=set(cfg["inputs"]):
            raise ValueError("plan input set mismatch")
        for name,row in p["inputs"].items():
            if row["sha256"]!=PANEL_SHA256[Path(name).stem] or not 0<row["bytes"]<=2_000_000:
                raise ValueError("plan input pin mismatch")
    if any(plan["policy"][k] is not False for k in ("network","deployment","registered_holdout","raw_publication","arbitrary_commands")):
        raise ValueError("unsafe policy")


def verify_experiment(directory: Path, *, expected_plan_sha256: str | None=None) -> dict:
    """Check terminal units and pending list independently of current source tree."""
    if directory.is_symlink() or not directory.is_dir() or (directory/"plan.json").is_symlink():
        raise ValueError("unsafe plan directory")
    plan=json.loads((directory/"plan.json").read_bytes())
    _verify_plan(plan)
    if expected_plan_sha256 is not None and plan["plan_sha256"]!=expected_plan_sha256:
        raise ValueError("externally pinned plan digest mismatch")
    names={p["name"] for p in plan["profiles"]}
    expected={f"unit-{name}.json" for name in names}
    found={p.name for p in directory.glob("unit-*.json")}
    if not found<=expected:
        raise ValueError("unexpected unit file")
    allowed=expected|{"plan.json","plan.json.lock"}
    # Atomic-write temporary siblings may survive process termination; they are
    # never considered units or opened by the verifier.
    for path in directory.iterdir():
        orphan=path.name.startswith("plan.json.tmp.") or any(path.name.startswith(name+".tmp.") for name in expected)
        if path.is_symlink() or not path.is_file() or (path.name not in allowed and not orphan):
            raise ValueError("unexpected experiment directory entry")
    records=[]
    pending=[]
    for profile in plan["profiles"]:
        name=profile["name"]
        file=directory/f"unit-{name}.json"
        if not file.exists():
            pending.append(name)
            continue
        if file.is_symlink():
            raise ValueError("unsafe unit file")
        row=json.loads(file.read_bytes())
        if row.get("unit_sha256")!=_digest({k:v for k,v in row.items() if k!="unit_sha256"}) or row["profile"]!=name or row["plan_sha256"]!=plan["plan_sha256"]:
            raise ValueError("unit checksum or identity mismatch")
        status=row["status"]
        if status=="completed":
            if profile["skip"] or row["reason"] is not None or not _payload_ok(name,row["payload"]):
                raise ValueError("invalid completed unit")
        elif status=="skipped":
            if not profile["skip"] or row["reason"]!="predeclared_skip" or row["payload"] is not None:
                raise ValueError("invalid skipped unit")
        elif status=="failed":
            if profile["skip"] or row["reason"] not in {"timeout","output_limit","nonzero_exit","invalid_profile_receipt"} or row["payload"] is not None:
                raise ValueError("invalid failed unit")
        else:
            raise ValueError("unknown unit status")
        records.append(row)
    body={"schema":SCHEMA,"plan_sha256":plan["plan_sha256"],"terminal_units":records,"pending":pending,
          "complete":not pending,"all_executed_successfully":not pending and all(r["status"]!="failed" for r in records),
          "counts":{status:sum(r["status"]==status for r in records) for status in ("completed","failed","skipped")}}
    return {**body,"receipt_sha256":_digest(body)}


def run_experiment(directory: Path, profiles: tuple[str,...], *, skip: tuple[str,...]=(),max_new_units: int=3) -> dict:
    if not directory.name.startswith("experiment-plan-"):
        raise ValueError("output directory must be explicitly named experiment-plan-*")
    root=_root()
    resolved=directory.resolve()
    if directory.is_symlink() or any(resolved.is_relative_to((root/name).resolve()) for name in ("data","apps/web/public","artifacts")):
        raise ValueError("output directory may not be in registered/public/raw paths")
    if type(max_new_units) is not int or not 0<=max_new_units<=len(PROFILES):
        raise ValueError("new unit budget must be in [0,3]")
    plan=create_plan(profiles,skip=skip)
    directory.mkdir(parents=True,exist_ok=True)
    p=directory/"plan.json"
    with _exclusive(p):
        if p.exists():
            if json.loads(p.read_bytes())!=plan:
                raise ValueError("experiment identity changed; use a new plan directory")
        else:
            if any(path.name!="plan.json.lock" for path in directory.iterdir()):
                raise ValueError("unidentified preexisting experiment directory contents")
            _atomic_write(p,plan)
        before=verify_experiment(directory,expected_plan_sha256=plan["plan_sha256"])
        pending=set(before["pending"])
        for profile in [p for p in plan["profiles"] if p["name"] in pending][:max_new_units]:
            result=_execute(profile)
            if create_plan(profiles,skip=skip)!=plan:
                raise ValueError("profile source/input changed during experiment")
            _atomic_write(directory/f"unit-{profile['name']}.json",_unit(plan,profile,result))
        return verify_experiment(directory,expected_plan_sha256=plan["plan_sha256"])
