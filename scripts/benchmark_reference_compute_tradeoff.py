"""Fresh single-threaded CPU workers for private reference-model tradeoff."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.research import external_strategy_validation as native  # noqa: E402
from quantai.research import reference_compute_tradeoff as m  # noqa: E402

MAX_RECEIPT_BYTES=256*1024


def redacted(report,receipt,child_wall):
    return {"scope":report["scope"],"design_sha256":report["design_sha256"],
            "receipt_sha256":hashlib.sha256(receipt).hexdigest(),
            "body_sha256":report["receipt_sha256"],"runtime":report["runtime"],
            "support":[{k:r[k] for k in ("era","train_rows","held_rows")} for r in report["matched_contrasts"]],
            "operational_observations":report["operational_observations"],
            "child_lifecycle_wall_ns_by_order":child_wall,
            "gpu_measured":False,"prospective_or_economic_gain_verified":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--source-dir",type=Path)
    mode.add_argument("--generated-size-matched",action="store_true")
    p.add_argument("--h10-source-dir",type=Path)
    p.add_argument("--worker",choices=m.ARMS)
    p.add_argument("--write-private-receipt",type=Path)
    a=p.parse_args()
    if a.generated_size_matched and a.h10_source_dir is not None:
        p.error("generated scope accepts no source directory")
    if a.worker:
        if a.write_private_receipt is not None:
            p.error("internal worker writes no file")
        sys.stdout.buffer.write(native.canonical_json(m.worker(a.worker,a.source_dir,a.h10_source_dir))+b"\n")
        return 0
    env=os.environ.copy()
    for key in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        env[key]="1"
    env["PYTHONDONTWRITEBYTECODE"]="1"
    option=["--generated-size-matched"] if a.generated_size_matched else ["--source-dir",str(a.source_dir)]
    if a.h10_source_dir is not None:
        option+=["--h10-source-dir",str(a.h10_source_dir)]
    runs=[]
    child_wall=[]
    failed=[]
    for ordinal,arm in enumerate(m.ORDER,1):
        start=time.perf_counter_ns()
        try:
            process=subprocess.run([sys.executable,"-I","-B",str(Path(__file__).resolve()),*option,"--worker",arm],
                                   env=env,capture_output=True,timeout=180,check=True)
            elapsed=time.perf_counter_ns()-start
            if len(process.stdout)>MAX_RECEIPT_BYTES:
                raise ValueError("worker output exceeds cap")
            runs.append(json.loads(process.stdout))
            child_wall.append(elapsed)
        except (subprocess.SubprocessError,ValueError,OSError):
            failed.append({"ordinal":ordinal,"arm":arm,"status":"worker_failed"})
    if failed:
        print(json.dumps({"status":"blocked","failed_workers":failed,"completed_workers":len(runs)}))
        return 2
    try:
        report=m.aggregate(runs)
        receipt=native.canonical_json(report)+b"\n"
        if len(receipt)>MAX_RECEIPT_BYTES:
            raise ValueError("receipt bound exceeded")
        if a.write_private_receipt is not None:
            native.write_receipt(a.write_private_receipt,receipt)
        sys.stdout.buffer.write(native.canonical_json(redacted(report,receipt,child_wall))+b"\n")
        return 0
    except (ValueError,OSError,ArithmeticError,KeyError,TypeError):
        print(json.dumps({"status":"blocked","reason":"worker identity, cohort, arithmetic or private file operation"}))
        return 2


if __name__=="__main__":
    raise SystemExit(main())
