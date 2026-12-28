"""Verify a real local wheel installation against six checked-in synthetic finance cases."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.package_witness import verify_wheel, verify_wheel_source  # noqa: E402
from quantai.research.release_preflight import inspect_tree  # noqa: E402

CASES = {
    "horizon-risk": "financial_horizon_risk_synthetic.json",
    "factor-stress": "financial_factor_stress_synthetic.json",
    "liability-gap": "financial_liability_gap_synthetic.json",
    "option-chain": "option_chain_scenario.json",
    "cross-market-fund": "cross_market_fund_scenario.json",
    "perpetual-economics": "crypto_perpetual_economics.synthetic.json",
}

PUBLIC_OPTION_FIXTURE_SHA256 = "88dce56a5974888a3a02a4cc6c7fd8dab74d38bdd88a88d8528f833e8312d35c"

IDENTITY = """
import importlib.metadata as meta, json, platform, sys
from pathlib import Path
import quantai
p=Path(sys.prefix).resolve()
loc=Path(quantai.__file__).resolve().parent
dist=meta.distribution("quantai")
assert p != Path(sys.base_prefix).resolve(), "requires a disposable virtual environment"
assert loc.is_relative_to(p), "module is not from the isolated installation"
assert Path(dist.locate_file("quantai")).resolve() == loc, "distribution/import path mismatch"
print(json.dumps({"prefix":str(p),"modules":str(loc),"version":dist.version,
 "python":platform.python_version(),"platform":sys.platform,"machine":platform.machine(),
 "dependency_versions":{n:meta.version(n) for n in
 ("numpy","pandas","scipy","scikit-learn","cvxpy","duckdb","polars","pyarrow")}}))
"""
SOURCE = """
import json,sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from quantai.research.finance_workbench import run_finance_review
print(json.dumps(run_finance_review(sys.argv[2],Path(sys.argv[3]),sys.argv[4]),allow_nan=False))
"""


# Publish only numerical backend labels/versions, not installation paths,
# hostname or arbitrary environment variables.
SOLVER_PROFILE = """
import json,numpy,scipy
profile={}
for module in (numpy,scipy):
    deps=module.show_config(mode="dicts").get("Build Dependencies",{})
    profile[module.__name__] = {
        kind:{key:deps[kind].get(key) for key in ("name","version")}
        for kind in ("blas","lapack") if isinstance(deps.get(kind),dict)
    }
print(json.dumps(profile,allow_nan=False))
"""


def fixed_option_diagnostic(kind: str, pin: str, actual: dict, backend: dict) -> dict | None:
    # Only the exact checked-in stipulated synthetic fixture is a public
    # diagnostic. A changed pin or other model never publishes report values.
    if kind!="option-chain" or pin!=PUBLIC_OPTION_FIXTURE_SHA256:
        return None
    return {"fixture_sha256":pin,"native_report_sha256":actual["native_report_sha256"],
            "backend":backend,"synthetic_report":actual["native_report"]}


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def run(args: list[str], cwd: Path, *, check: bool = True) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k.upper() in {
        "PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "TMPDIR", "HOME",
        "USERPROFILE", "LOCALAPPDATA", "APPDATA", "SYSTEMDRIVE", "PATHEXT", "LANG", "LC_ALL",
    }}
    env.update(PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1", PIP_NO_INDEX="1")
    return subprocess.run(args, cwd=cwd, env=env, capture_output=True, timeout=90, check=check)


def verify(repo: Path, revision: str, wheel: Path, expected: str, python: Path) -> dict:
    info = verify_wheel(wheel)
    if info["wheel_sha256"] != expected:
        raise ValueError("wheel pin mismatch")
    parity = verify_wheel_source(repo, inspect_tree(repo, revision), wheel)
    run(["git", "diff", "--exit-code", revision, "--", "src/quantai", "scripts/fixtures"], repo)
    if run(["git", "status", "--porcelain", "--untracked-files=all", "--", "src/quantai", "scripts/fixtures"], repo).stdout:
        raise ValueError("source or fixture checkout is not clean")
    # Keep direct console calls outside the repository and remove inherited PYTHONPATH.
    # Do not resolve the venv Python symlink: its path identifies the venv.
    python = python.absolute()
    with tempfile.TemporaryDirectory(prefix="quantai-installed-finance-") as directory:
        cwd = Path(directory)
        identity = json.loads(run([str(python), "-I", "-B", "-c", IDENTITY], cwd).stdout)
        prefix = Path(identity.pop("prefix"))
        modules = Path(identity.pop("modules"))
        if identity["version"] != info["version"]:
            raise ValueError("installed package version differs from wheel")
        with ZipFile(wheel) as archive:
            files = {name.removeprefix("quantai/"): name for name in archive.namelist() if name.startswith("quantai/")}
            if {str(p.relative_to(modules).as_posix()) for p in modules.rglob("*.py")} != set(files):
                raise ValueError("installed Python module inventory differs from wheel")
            for relative, name in files.items():
                if (modules / relative).read_bytes() != archive.read(name):
                    raise ValueError("installed Python module bytes differ from wheel")
        entry = prefix / ("Scripts/quantai.exe" if identity["platform"] == "win32" else "bin/quantai")
        if not entry.is_file():
            raise ValueError("installed console entrypoint missing")
        doctor = json.loads(run([str(entry), "doctor"], cwd).stdout)
        if doctor["schema"] != "quantai-doctor-v1" or doctor["quantai_version"] != info["version"]:
            raise ValueError("installed console doctor failed")
        cases = []
        option_diagnostic = None
        for kind, name in CASES.items():
            raw = run(["git", "show", f"{revision}:scripts/fixtures/{name}"], repo).stdout
            pin = digest(raw)
            fixture = cwd / name
            fixture.write_bytes(raw)
            args = [str(entry), "finance-review", "--kind", kind, "--input", str(fixture), "--expected-input-sha256"]
            actual = json.loads(run([*args, pin], cwd).stdout)
            reference = json.loads(run([str(python), "-I", "-B", "-c", SOURCE, str(repo / "src"),
                                        kind, str(fixture), pin], cwd).stdout)
            canonical = json.dumps(actual["native_report"], allow_nan=False, ensure_ascii=True,
                                   sort_keys=True, separators=(",", ":")).encode("ascii")
            if actual["schema"] != "quantai-private-finance-review-v1" or digest(canonical) != actual["native_report_sha256"]:
                raise ValueError(f"installed native result digest mismatch: {kind}")
            if actual != reference or actual["input_sha256"] != pin or actual["operation"] != kind:
                raise ValueError(f"installed/source model output mismatch: {kind}")
            if any(actual[k] is not False for k in ("execution_authorized", "external_release_authorized", "commercial_clearance")):
                raise ValueError(f"unexpected financial authorization: {kind}")
            invalid = run([*args, "0" * 64], cwd, check=False)
            if invalid.returncode == 0 or b"local financial input pin mismatch" not in invalid.stderr or invalid.stdout:
                raise ValueError(f"installed CLI accepted incorrect pin: {kind}")
            cases.append({"operation": kind, "fixture": name, "input_sha256": pin,
                          "native_report_sha256": actual["native_report_sha256"],
                          "source_equal": True, "incorrect_pin_rejected": True})
            if kind=="option-chain" and pin==PUBLIC_OPTION_FIXTURE_SHA256:
                backend=json.loads(run([str(python),"-I","-B","-c",SOLVER_PROFILE],cwd).stdout)
                option_diagnostic=fixed_option_diagnostic(kind,pin,actual,backend)
    return {"schema": "quantai-installed-finance-v1", "revision": revision, "wheel": info,
            "source_parity": parity, "installed_module_bytes_match": True, "console_doctor": True,
            "runtime": identity, "cases": cases, "passed": True,
            "fixed_public_option_chain_diagnostic": option_diagnostic,
            "scope": "Actual locally installed wheel with available dependency profile, six synthetic source-parity cases; not dependency completeness, user-install, financial validation, licensing, deployment or distribution approval."}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--expected-wheel-sha256", required=True)
    parser.add_argument("--python", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.repo.resolve(), args.revision, args.wheel.resolve(), args.expected_wheel_sha256, args.python)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
