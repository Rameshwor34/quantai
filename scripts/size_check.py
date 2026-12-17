"""Disk guard: keep folder + Docker use under 10 GB (hard cap 15 GB). Prints sizes.

Usage: python scripts/size_check.py [--json]
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOFT_LIMIT_GB = 10.0
HARD_LIMIT_GB = 15.0


def dir_size(path: Path) -> int:
    if not path.exists():
        return 0
    total = 0
    for p in path.rglob("*"):
        try:
            if p.is_file() and not p.is_symlink():
                total += p.stat().st_size
        except OSError:
            continue
    return total


def docker_usage_gb() -> float | None:
    try:
        out = subprocess.run(
            ["docker", "system", "df", "--format", "{{.Type}} {{.Size}}"],
            capture_output=True,
            text=True,
            timeout=20,
        )
        if out.returncode != 0:
            return None
        total = 0.0
        for line in out.stdout.splitlines():
            parts = line.split()
            if len(parts) != 2:
                continue
            val = parts[1].lower()
            try:
                if val.endswith("gb"):
                    total += float(val[:-2])
                elif val.endswith("mb"):
                    total += float(val[:-2]) / 1024.0
                elif val.endswith("kb"):
                    total += float(val[:-2]) / (1024.0**2)
                elif val.endswith("b"):
                    total += float(val[:-1]) / (1024.0**3)
            except ValueError:
                continue
        return total
    except Exception:  # noqa: BLE001
        return None


def main() -> int:
    as_json = "--json" in sys.argv
    buckets = {
        "data": ROOT / "data",
        "artifacts": ROOT / "artifacts",
        "reports": ROOT / "reports",
        ".venv": ROOT / ".venv",
        "apps/web/node_modules": ROOT / "apps" / "web" / "node_modules",
        "apps/web/.next": ROOT / "apps" / "web" / ".next",
        "apps/web/out": ROOT / "apps" / "web" / "out",
        ".git": ROOT / ".git",
        "src+apps+scripts+tests": None,
    }
    sizes: dict[str, float] = {}
    for name, path in buckets.items():
        if path is None:
            total = 0
            for sub in ("src", "apps", "scripts", "tests", "infra", "docs"):
                total += dir_size(ROOT / sub)
            # avoid double counting web node_modules / .next
            total -= dir_size(ROOT / "apps" / "web" / "node_modules")
            total -= dir_size(ROOT / "apps" / "web" / ".next")
            sizes[name] = round(total / 1e9, 3)
        else:
            sizes[name] = round(dir_size(path) / 1e9, 3)
    folder_gb = round(dir_size(ROOT) / 1e9, 3)
    docker_gb = docker_usage_gb()
    combined = folder_gb + (docker_gb or 0.0)
    result = {
        "folder_gb": folder_gb,
        "buckets_gb": sizes,
        "docker_gb": docker_gb,
        "combined_gb": round(combined, 3),
        "soft_limit_gb": SOFT_LIMIT_GB,
        "hard_limit_gb": HARD_LIMIT_GB,
        "status": "OK" if combined < SOFT_LIMIT_GB else ("WARN" if combined < HARD_LIMIT_GB else "FAIL"),
    }
    if as_json:
        print(json.dumps(result, indent=2))
    else:
        print(f"QuantAI size guard (soft {SOFT_LIMIT_GB:.0f} GB, hard {HARD_LIMIT_GB:.0f} GB)")
        for k, v in sizes.items():
            print(f"  {k:26s} {v:7.3f} GB")
        print(f"  {'FOLDER TOTAL':26s} {folder_gb:7.3f} GB")
        dg = "n/a" if docker_gb is None else f"{docker_gb:7.3f} GB"
        print(f"  {'Docker (system df)':26s} {dg}")
        print(f"  {'COMBINED':26s} {combined:7.3f} GB  -> {result['status']}")
    return 1 if result["status"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
