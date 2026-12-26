"""Bounded generated strategy SDK scale profile, stable exact evidence separate from observations."""
from __future__ import annotations

import platform
import statistics
import subprocess
import sys
import time
import tracemalloc
from datetime import date, timedelta
from pathlib import Path

from quantai import local_validation_sdk as sdk
from quantai.paper.model import canonical, strict_json
from quantai.research import external_strategy_validation as native
from quantai.research import private_validation_project as paths
from quantai.research.external_strategy_validation import write_receipt

SIZES=(4,256,1024,4096)
REPEATS=3
WARM=3
CAP=128*1024
MAX_NS=120_000_000_000
STABLE="capacity-stable.json"
OBS="capacity-observations.json"
SCHEMA="quantai-native-strategy-capacity-v1"
WORKER=Path(__file__).resolve().parents[3]/"scripts"/"benchmark_native_strategy_capacity.py"
AUTH=dict.fromkeys(("production_capacity","concurrency_validated","service_level_agreement","customer_savings",
                    "actual_buyer_evidence","commercial_clearance","external_sharing","actual_orders"),False)


def must(ok,message):
    if not ok:
        raise ValueError(message)


def _integer(v,lo,hi):
    return paths._integer(v,lo,hi)


def fixture(rows):
    _integer(rows,native.MIN_ROWS,native.MAX_ROWS)
    choices=("0.001,0.0005,0.1","-0.002,-0.001,0.2","0,0.0002,0","0.003,0.0004,0.15")
    first=date(2000,1,1)
    data=(native.TURNOVER_HEADER+"\n"+"".join(
        f"{(first+timedelta(days=i)).isoformat()},{choices[i%4]}\n" for i in range(rows))).encode("ascii")
    must(len(data)<=native.MAX_BYTES,"generated fixture exceeds byte cap")
    return data


def request(rows):
    raw=fixture(rows)
    return raw,sdk.StrategyRequest(sdk.PinnedBytes(raw,paths._sha(raw)),"gross","calendar_daily")


def stable_case(rows):
    raw,req=request(rows)
    a=native.receipt_bytes(raw,basis="gross",clock="calendar_daily")
    b=sdk.run_strategy(req)
    v=sdk.verify_strategy(req,sdk.PinnedBytes(a,paths._sha(a)))
    return evidence(rows,raw,a,b,v)


def evidence(rows,raw,a,b,v):
    must(a==b.receipt==v.receipt and v.verification=="exact_recomputed_receipt_identity","native/SDK exact receipt parity")
    doc=strict_json(a)
    must(doc["coverage"]["observations"]==rows and doc["coverage"]["unobserved_nominal_slots"]==0
         and len(doc["cost_sensitivity"]["scenarios"])==5,"generated support/cost oracle")
    return {"rows":rows,"source_bytes":len(raw),"native_receipt_bytes":len(a),
            "source_sha256":paths._sha(raw),"receipt_sha256":paths._sha(a),
            "native_sdk_exact_replay":True,"cost_scenario_count":5}


def limits_control():
    must(native.MAX_ROWS==SIZES[-1] and native.MAX_BYTES==256*1024,"native limits changed; redesign profile")
    max_rows=fixture(native.MAX_ROWS)
    day=(date(2000,1,1)+timedelta(days=native.MAX_ROWS)).isoformat()
    bounds=[(max_rows+f"{day},0,0,0\n".encode(),"CSV row count outside bounds"),
            (b"x"*(native.MAX_BYTES+1),"empty or oversized CSV")]
    for raw,msg in bounds:
        try:
            native.parse_paired_csv(raw,clock="calendar_daily")
        except ValueError as error:
            must(msg==str(error),"unexpected capacity rejection reason")
        else:
            raise ValueError("native capacity rejection missing")
    return {"native_row_limit":native.MAX_ROWS,"native_byte_limit":native.MAX_BYTES,
            "one_extra_row_refused":True,"one_extra_byte_refused":True,
            "no_chunking_or_sampling_to_bypass_native_limit":True}


def peak_rss():
    # Self-process high-water only; optional and never reported as zero on unsupported hosts.
    try:
        if sys.platform=="win32":
            import ctypes
            from ctypes import wintypes

            class Counters(ctypes.Structure):
                _fields_=[("cb",wintypes.DWORD),("PageFaultCount",wintypes.DWORD)]+[
                    (n,ctypes.c_size_t) for n in ("PeakWorkingSetSize","WorkingSetSize",
                    "QuotaPeakPagedPoolUsage","QuotaPagedPoolUsage","QuotaPeakNonPagedPoolUsage",
                    "QuotaNonPagedPoolUsage","PagefileUsage","PeakPagefileUsage")]
            kernel=ctypes.WinDLL("kernel32",use_last_error=True)
            psapi=ctypes.WinDLL("psapi",use_last_error=True)
            kernel.GetCurrentProcess.restype=wintypes.HANDLE
            psapi.GetProcessMemoryInfo.argtypes=[wintypes.HANDLE,ctypes.POINTER(Counters),wintypes.DWORD]
            psapi.GetProcessMemoryInfo.restype=wintypes.BOOL
            counter=Counters()
            counter.cb=ctypes.sizeof(counter)
            if psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(),ctypes.byref(counter),counter.cb):
                return int(counter.PeakWorkingSetSize)
        elif sys.platform in ("linux","darwin"):
            import resource
            value=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            return int(value)*(1024 if sys.platform=="linux" else 1)
    except (OSError,AttributeError,ImportError):
        pass
    return None


def clock(call):
    start=time.perf_counter_ns()
    value=call()
    elapsed=time.perf_counter_ns()-start
    _integer(elapsed,1,MAX_NS)
    return value,elapsed


def worker(rows):
    if rows==0:
        return {"rows":0,"process_peak_rss_bytes":peak_rss()}
    must(rows in SIZES,"fixed generated sizes only")
    (raw,req),generation_ns=clock(lambda:request(rows))
    def native_fn():
        return native.receipt_bytes(raw,basis="gross",clock="calendar_daily")
    def sdk_fn():
        return sdk.run_strategy(req)
    a,first_native=clock(native_fn)
    b,first_sdk=clock(sdk_fn)
    pinned=sdk.PinnedBytes(a,paths._sha(a))
    def verify_fn():
        return sdk.verify_strategy(req,pinned)
    v,first_verify=clock(verify_fn)
    stable=evidence(rows,raw,a,b,v)
    warm=[]
    for _ in range(WARM):
        n,nt=clock(native_fn)
        x,xt=clock(sdk_fn)
        y,yt=clock(verify_fn)
        must(evidence(rows,raw,n,x,y)==stable,"warm operation identity changed")
        warm.append({"native_ns":nt,"sdk_ns":xt,"verify_ns":yt})
    # Separate instrumented allocation run. Not included in uninstrumented timings.
    must(not tracemalloc.is_tracing(),"fresh trace required")
    tracemalloc.start()
    try:
        traced=sdk_fn()
        _,peak=tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    must(traced.receipt==a and peak>0,"traced operation changed native evidence")
    return {"rows":rows,"stable":stable,"fixture_and_request_ns":generation_ns,
            "first_native_ns":first_native,"first_sdk_after_native_ns":first_sdk,
            "first_verify_after_sdk_ns":first_verify,"warm":warm,
            "sdk_tracemalloc_peak_bytes":peak,"process_peak_rss_bytes":peak_rss()}


def stable():
    return {"schema":SCHEMA,"fixture":"fixed_generated_calendar_daily_gross_turnover",
            "limits":limits_control(),"cases":[stable_case(n) for n in SIZES],"authorization":dict(AUTH)}


def _summary(values):
    must(type(values) is list and bool(values),"nonempty measures")
    for x in values:
        _integer(x,1,MAX_NS)
    v=sorted(values)
    return {"count":len(v),"min":v[0],"median":statistics.median(v),"max":v[-1]}


def validate_worker(row,rows,expected):
    keys={"rows","process_peak_rss_bytes"} if rows==0 else {
        "rows","stable","fixture_and_request_ns","first_native_ns","first_sdk_after_native_ns",
        "first_verify_after_sdk_ns","warm","sdk_tracemalloc_peak_bytes","process_peak_rss_bytes"}
    paths._fields(row,keys)
    must(type(row["rows"]) is int and row["rows"]==rows,"worker size mismatch")
    rss=row["process_peak_rss_bytes"]
    if rss is not None:
        _integer(rss,1,2**40)
    if rows:
        must(canonical(row["stable"])==canonical(expected),"worker native identity mismatch")
        for k in ("fixture_and_request_ns","first_native_ns","first_sdk_after_native_ns","first_verify_after_sdk_ns"):
            _integer(row[k],1,MAX_NS)
        _integer(row["sdk_tracemalloc_peak_bytes"],1,2**40)
        must(type(row["warm"]) is list and len(row["warm"])==WARM,"warm sample mismatch")
        for item in row["warm"]:
            paths._fields(item,{"native_ns","sdk_ns","verify_ns"})
            for x in item.values():
                _integer(x,1,MAX_NS)


def invoke(rows):
    must(rows==0 or rows in SIZES,"fixed child size")
    try:
        cp,elapsed=clock(lambda:subprocess.run(
            [sys.executable,"-I","-B",str(WORKER),"--worker",str(rows)],
            stdin=subprocess.DEVNULL,capture_output=True,timeout=120,check=True))
    except subprocess.SubprocessError:
        raise ValueError("bounded capacity worker failed or timed out") from None
    must(len(cp.stdout)<=CAP,"worker output limit")
    return {"parent_child_wall_ns":elapsed,"worker":strict_json(cp.stdout)}


def summarize(observations,stable_doc):
    expected={x["rows"]:x for x in stable_doc["cases"]}|{0:None}
    must(type(observations) is list and len(observations)==len(expected)*REPEATS,"cold sample count")
    summaries=[]
    for i,(rows,case) in enumerate(expected.items()):
        # Baseline key is last in insertion order; actual observations use this exact order.
        group=observations[i*REPEATS:(i+1)*REPEATS]
        for item in group:
            paths._fields(item,{"parent_child_wall_ns","worker"})
            _integer(item["parent_child_wall_ns"],1,MAX_NS)
            validate_worker(item["worker"],rows,case)
        fields={"rows":rows,"parent_child_wall_ns":_summary([x["parent_child_wall_ns"] for x in group])}
        rss=[x["worker"]["process_peak_rss_bytes"] for x in group]
        must(all(v is None for v in rss) or all(type(v) is int for v in rss),"inconsistent RSS availability")
        fields["process_peak_rss_bytes"]=None if rss[0] is None else _summary(rss)
        if rows:
            for k in ("fixture_and_request_ns","first_native_ns","first_sdk_after_native_ns","first_verify_after_sdk_ns",
                      "sdk_tracemalloc_peak_bytes"):
                fields[k]=_summary([x["worker"][k] for x in group])
            for k in ("native_ns","sdk_ns","verify_ns"):
                fields["warm_"+k]=_summary([w[k] for x in group for w in x["worker"]["warm"]])
        summaries.append(fields)
    return summaries


def observation(stable_doc,observations):
    return {"schema":"quantai-native-strategy-capacity-observations-v1","stable_sha256":paths._sha(canonical(stable_doc)+b"\n"),
            "platform":sys.platform,"python_version":list(sys.version_info[:3]),"python_implementation":platform.python_implementation(),
            "cold_child_repeats":REPEATS,"warm_sequence_repeats_per_child":WARM,
            "observations":observations,"summaries":summarize(observations,stable_doc),
            "method":"Cold means fresh Python child, not cold OS cache; parent child wall includes startup, all work and exit. First SDK follows native; warm sequences are sequential. Import-only baseline is separate, not subtracted. Tracemalloc run separate; process peak RSS includes all child phases.",
            "limitations":"Observed generated local workload only, no concurrent/API request or production SLA inference; no peak disk/GPU/energy or actual buyer timing; historical measurements are not independently authenticated.",
            "authorization":dict(AUTH)}


def create(output):
    output=paths._output_path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError("fresh capacity output required")
    doc=stable()
    obs=[invoke(n) for n in (*SIZES,0) for _ in range(REPEATS)]
    note=observation(doc,obs)
    files={STABLE:canonical(doc)+b"\n",OBS:canonical(note)+b"\n"}
    output.mkdir()
    write_receipt(output/OBS,files[OBS])
    write_receipt(output/STABLE,files[STABLE])
    paths._readback(output,files)
    return {"stable_sha256":paths._sha(files[STABLE]),"observations_sha256":paths._sha(files[OBS]),
            "production_capacity_established":False}


def verify(output,stable_pin,observation_pin):
    output=paths._output_path(output)
    raw=paths._read_pin(output/STABLE,stable_pin,CAP)
    noise=paths._read_pin(output/OBS,observation_pin,CAP)
    doc=stable()
    must(raw==canonical(doc)+b"\n","native stable evidence mismatch")
    old=strict_json(noise)
    # Exact observation schema/arithmetic replay; platform/runtime are recorded metadata,
    # not independently authenticated, and no historical timing is recreated.
    rebuilt=observation(doc,old["observations"])
    for k in ("platform","python_version","python_implementation"):
        rebuilt[k]=old[k]
    must(old["platform"] in ("win32","linux","darwin")
         and type(old["python_version"]) is list and len(old["python_version"])==3
         and all(type(x) is int and 0<=x<=1000 for x in old["python_version"])
         and old["python_implementation"] in ("CPython","PyPy"),"recorded environment shape")
    must(noise==canonical(rebuilt)+b"\n","observation linkage or arithmetic mismatch")
    paths._readback(output,{STABLE:raw,OBS:noise})
    return {"stable_sha256":stable_pin,"observations_sha256":observation_pin,"verified":True,
            "historical_timing_authenticity_verified":False,"production_capacity_established":False}
