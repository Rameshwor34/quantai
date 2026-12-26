"""Actual bounded feature-specific local readiness probes; no installs or deployment."""
from __future__ import annotations

import importlib.metadata as metadata
import os
import subprocess
import sys
import tempfile
import tomllib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from packaging.markers import default_environment
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

from quantai.paper.model import canonical, strict_json
from quantai.research import current_return_trial_bundle as bundle
from quantai.research import dependency_audit as dep
from quantai.research import npm_lock_audit as npm
from quantai.research import private_validation_project as paths
from quantai.research import return_trial_support as support
from quantai.research import static_package_acceptance as static
from quantai.research.external_strategy_validation import write_receipt

JSON="product-feature-readiness.json"
GUIDE="installation-free-plan.md"
CAP=128*1024
AUTH=dict.fromkeys(("commercial_release","external_sharing","actual_customer_acceptance","production_approval",
                    "security_certification","full_stack_verified","live_trading","installation_authorized"),False)
LANES={
    "numeric_tabular":("numpy","scipy","pandas","polars","duckdb","pyarrow"),
    "small_ml_cpu":("numpy","scikit-learn"),
    "small_convex_solver":("numpy","cvxpy"),
    "generated_api_factory":("fastapi","pydantic"),
    "unprobed_ml_graph_rendering":("lightgbm","torch","torch-geometric","networkx","matplotlib"),
    "unprobed_network_service":("mangum","uvicorn","requests"),
}
# Fixed trusted snippets only. No user code or model/data path is interpolated.
GUARD="""import sys
def guard(event,args):
    if event.startswith('socket.') or event in ('subprocess.Popen','os.system'):
        raise PermissionError('network and child execution disabled in feature probe')
sys.addaudithook(guard)
"""
SNIPPETS={
    "numeric_tabular":"""
import numpy as np, scipy.linalg, pandas as pd, polars as pl, duckdb, pyarrow as pa
assert np.allclose(scipy.linalg.solve(np.eye(2),np.array([1.,2.])),[1,2])
assert int(pd.Series([1,2,3]).sum())==6 and pl.Series([1,2,3]).sum()==6
assert pa.array([1,2,3]).to_pylist()==[1,2,3]
conn=duckdb.connect(':memory:',config={'enable_external_access':'false','autoload_known_extensions':'false','autoinstall_known_extensions':'false'})
try:
    assert conn.execute('SELECT sum(x) FROM (VALUES (1),(2),(3)) t(x)').fetchone()==(6,)
finally:
    conn.close()
print('generated_probe_pass')
""",
    "small_ml_cpu":"""
from sklearn.linear_model import LinearRegression
model=LinearRegression().fit([[0.],[1.],[2.]],[1.,3.,5.])
assert abs(float(model.predict([[3.]])[0])-7)<1e-9
print('generated_probe_pass')
""",
    "small_convex_solver":"""
import cvxpy as cp
x=cp.Variable()
p=cp.Problem(cp.Minimize(cp.square(x-2)),[x>=0])
p.solve(solver='CLARABEL')
assert p.status=='optimal' and abs(float(x.value)-2)<1e-6
print('generated_probe_pass')
""",
    "generated_api_factory":"""
from pathlib import Path
root=Path.cwd()
sys.path[:0]=[str(root/'src'),str(root/'apps/api')]
from quantai_api.generated_validation import create_generated_validation_app,load_fixture,expected_response,ROUTE,FIXTURES
app=create_generated_validation_app(root/'tests/fixtures')
schema=app.openapi()
assert set(schema['paths'])=={ROUTE}
for family in FIXTURES:
    receipt=expected_response(load_fixture(root/'tests/fixtures',family))
    assert receipt.family==family and receipt.scope=='fixed_synthetic_fixture_in_process_only'
print('generated_probe_pass')
""",
}
API_FILES=tuple("apps/api/quantai_api/"+n+".py" for n in
                ("__init__","generated_validation","resilience","schemas","contract","metrics"))
FIXTURE_NAMES=(
    "import_preflight_strategy_synthetic.txt","import_preflight_strategy_metadata_synthetic.json",
    "external_forecasts_synthetic.txt","import_preflight_forecast_metadata_synthetic.json",
    "private_portfolio_table_native_synthetic.json","import_preflight_portfolio_metadata_synthetic.json",
    "executed_fill_ledger_synthetic.json","import_preflight_fill_metadata_synthetic.json",
)


@dataclass(frozen=True)
class Core:
    archive_revision:str
    archive:Path
    archive_pin:str
    extraction:Path
    completion_pin:str
    support_dir:Path
    support_pin:str


def must(ok,message):
    if not ok:
        raise ValueError(message)


def python_metadata(repo,revision):
    lock=npm.git_blob(repo,revision,"requirements.lock")
    project=npm.git_blob(repo,revision,"pyproject.toml")
    pins,_=dep.parse_exact_lock(lock.decode("utf-8-sig"),default_environment())
    reqs={canonicalize_name(Requirement(x).name):Requirement(x) for x in tomllib.loads(project.decode())["project"]["dependencies"]}
    result={}
    for name in sorted({n for v in LANES.values() for n in v}):
        must(name in pins and name in reqs,"fixed feature dependency absent from declarations")
        pin=next(iter(pins[name].specifier)).version
        try:
            version=metadata.version(name)
        except metadata.PackageNotFoundError:
            version=None
        status=dep.compare_pin(pins[name],version)
        result[name]={"declared_exact":pin,"installed_metadata_version":version,"lock_status":status,
                      "range_met":version is not None and reqs[name].specifier.contains(version,prereleases=True)}
    return result,{"project_sha256":paths._sha(project),"lock_sha256":paths._sha(lock)}


def child(lane,directory=None):
    must(lane in SNIPPETS,"unsupported feature command")
    env=dict(os.environ)
    for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        env[key]="1"
    try:
        cp=subprocess.run([sys.executable,"-I","-B","-c",GUARD+SNIPPETS[lane]],cwd=directory,
                          env=env,stdin=subprocess.DEVNULL,capture_output=True,timeout=80,check=False)
    except (OSError,subprocess.SubprocessError):
        return "probe_unavailable_or_timeout"
    return "fixed_generated_probe_pass" if cp.returncode==0 and cp.stdout.strip()==b"generated_probe_pass" else "fixed_generated_probe_failed"


def api_probe(repo,revision):
    # Independently materialize only exact committed standard-library core and
    # reviewed generated factory modules/fixtures. No public app, historical data or config.
    files={n:v for n,v in bundle.sources(repo,revision).items() if n.startswith("src/")}
    for n in (*API_FILES,*("tests/fixtures/"+x for x in FIXTURE_NAMES)):
        files[n]=npm.git_blob(repo,revision,n)
    with tempfile.TemporaryDirectory(prefix="quantai-feature-api-probe-") as tmp:
        root=Path(tmp)
        for n,v in files.items():
            p=root/n
            p.parent.mkdir(parents=True,exist_ok=True)
            write_receipt(p,v)
        bundle.buyer._inventory(root,files)
        status=child("generated_api_factory",root)
        bundle.buyer._inventory(root,files)
    return status,{"source_files_and_generated_fixtures":len(files),
                   "exact_source_inventory_sha256":paths._sha(canonical({n:paths._sha(v) for n,v in sorted(files.items())})),
                   "four_generated_response_families_expected":True,"four_generated_response_families_completed":status=="fixed_generated_probe_pass",
                   "actual_http_or_public_server_started":False}


def web_metadata(repo,revision):
    lock=npm.git_blob(repo,revision,"apps/web/package-lock.json")
    project=npm.git_blob(repo,revision,"apps/web/package.json")
    declared=npm.audit_npm_lock(lock,project,revision=revision)
    host=None
    node_version=None
    try:
        cp=subprocess.run(["node","-p","JSON.stringify({version:process.version,platform:process.platform,arch:process.arch})"],
                          stdin=subprocess.DEVNULL,capture_output=True,timeout=10,check=True)
        doc=strict_json(cp.stdout)
        node_version=doc["version"]
        host={"platform":doc["platform"],"arch":doc["arch"],"libc":"none"}
        if host["platform"]=="linux":
            # Explicitly do not guess libc for an unknown runtime.
            host=None
    except (OSError,subprocess.SubprocessError,ValueError,KeyError):
        pass
    counts=None
    if host is not None:
        try:
            observed=npm.audit_npm_lock(lock,project,revision=revision,web_root=repo/"apps/web",host=host)
            counts=observed["observed_counts"]
        except (ValueError,OSError):
            pass
    return {"declared_lock_positions":declared["package_count"],"declared_edge_counts":declared["edge_counts"],
            "node_version_observed":node_version,"installed_metadata_counts":counts,
            "lock_sha256":paths._sha(lock),"project_sha256":paths._sha(project),
            "installed_package_code_executed":False,"full_build_executed":False}


def web_static(repo,revision,root):
    try:
        routes,expected,scope=static.committed_scope(repo,revision)
        root=paths._checked_local_path(root,exists=False)
        paths._directory(root)
        files,html,_=static.inventory(root,routes,expected)
    except (ValueError,OSError,subprocess.SubprocessError):
        return {"status":"current_committed_export_inventory_not_established","build_provenance_verified":False,
                "hydration_verified":False,"server_started":False}
    return {"status":"current_route_and_public_data_inventory_matched","route_count":len(html),
            "file_count":len(files),"logical_bytes":sum(map(len,files.values())),
            "inventory_sha256":paths._sha(canonical({n:paths._sha(v) for n,v in sorted(files.items())})),
            "committed_route_catalog_sha256":scope["route_catalog_sha256"],
            "build_provenance_verified":False,"hydration_verified":False,"server_started":False}


def route_state(rows,status):
    counts=dict(sorted(Counter(x["lock_status"] for x in rows).items()))
    exact=all(x["lock_status"]=="exact" and x["range_met"] for x in rows)
    available=all(x["range_met"] for x in rows)
    if status=="not_probed":
        state="metadata_only_not_runtime_verified"
    elif status!="fixed_generated_probe_pass":
        state="probe_not_established"
    elif not exact:
        state="generated_probe_pass_but_exact_lock_not_established"
    else:
        state="generated_probe_pass_exact_direct_metadata_only"
    return {"state":state,"probe_status":status,"direct_metadata_counts":counts,
            "all_declared_ranges_met":available,"full_feature_or_transitive_readiness_verified":False}


def compose(repo,revision,core,static_root):
    v=support.verify(repo,core.archive_revision,core.archive,core.archive_pin,core.extraction,
                     core.completion_pin,core.support_dir,core.support_pin)
    must(v["verified"] and v["status"]=="completed_reverified","independently verified generated core required")
    packages,committed=python_metadata(repo,revision)
    api_status,api_evidence=api_probe(repo,revision)
    observations={}
    for lane,dependencies in LANES.items():
        status="not_probed" if lane.startswith("unprobed_") else api_status if lane=="generated_api_factory" else child(lane)
        observations[lane]=route_state([packages[n] for n in dependencies],status)
        observations[lane]["declared_direct_dependencies"]=list(dependencies)
    return {"schema":"quantai-private-product-feature-readiness-v1","current_source_revision":revision,
            "archived_generated_core_revision":core.archive_revision,"generated_core_status":"exact_local_generated_archive_replay_verified",
            "archived_core_is_current_full_stack":False,"python_version":list(sys.version_info[:3]),
            "committed_python":committed,"direct_package_metadata":packages,"feature_lanes":observations,
            "generated_api_exact_source_probe":api_evidence,"optional_web_metadata":web_metadata(repo,revision),
            "optional_existing_static_export":web_static(repo,revision,static_root),
            "authorization":dict(AUTH),"limits":"Metadata and tiny generated probes only. No source artifact authenticity, complete dependency resolution, runtime security, production capacity, full model training, live server, UI hydration or customer acceptance is established."}


def plan(doc):
    rows="".join(f'| {k} | {v["state"]} | {v["direct_metadata_counts"]} |\n' for k,v in doc["feature_lanes"].items())
    return (f'# Installation-free local product setup plan\n\nThe independently replayed packaged core is the safe narrow generated demo. '
            f'It is an archived scope, not current full-stack readiness. No installation or upgrade was attempted.\n\n'
            f'| Feature lane | Current generated probe status | Exact/range metadata summary |\n|---|---|---|\n{rows}'
            f'\nStatic export: {doc["optional_existing_static_export"]["status"]}. Existing path/data inventory alone does not prove build revision or hydration.\n\n'
            '## Next steps\n1. Run the verified local standard-library archive from a trusted fresh extraction with python -I -S -B START_RETURN_TRIAL.py. '
            'Keep the independent completion pin.\n2. For exploratory numeric/ML/solver features, use only the locally observed bounded generated probes; '
            'resolve exact relevant lock drift and review current dependency advisories before broader use. LightGBM, GPU/graph training and rendering were not exercised.\n'
            '3. The current generated API factory was tested without a server; review actual public API fixture/route/runtime tests before any service.\n'
            '4. Treat Node metadata and static export inventory separately. Rebuild only in an authorized isolated workspace if needed; no build or install is initiated here.\n'
            '5. Rights, user/customer authorization, operational/security review and production approval remain separate unresolved gates. Keep all evidence private.\n').encode()


def create(repo,revision,core,static_root,output):
    output=paths._output_path(output)
    must(not any(output.is_relative_to(paths._checked_local_path(p,exists=False)) for p in (core.extraction,core.support_dir,static_root)),
         "output inside evidence")
    if output.exists() or output.is_symlink():
        raise FileExistsError("fresh feature readiness directory required")
    doc=compose(repo,revision,core,static_root)
    files={JSON:canonical(doc)+b"\n",GUIDE:plan(doc)}
    output.mkdir()
    write_receipt(output/GUIDE,files[GUIDE])
    write_receipt(output/JSON,files[JSON])
    paths._readback(output,files)
    return {"readiness_sha256":paths._sha(files[JSON]),"full_stack_verified":False,"external_sharing_cleared":False}


def verify(repo,revision,core,static_root,output,expected):
    output=paths._output_path(output)
    old=paths._read_pin(output/JSON,expected,CAP)
    doc=compose(repo,revision,core,static_root)
    files={JSON:canonical(doc)+b"\n",GUIDE:plan(doc)}
    must(old==files[JSON],"current feature readiness differs; generate a new observation")
    paths._readback(output,files)
    return {"readiness_sha256":expected,"verified":True,"full_stack_verified":False,"external_sharing_cleared":False}
