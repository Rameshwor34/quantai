"""Review exact pinned historical CI source definitions, not hosted evidence."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research.ci_source_policy_drift import persist, review, verify  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path,default=ROOT)
    for side in ("old","new"):
        p.add_argument(f"--{side}-revision",required=True)
        p.add_argument(f"--{side}-archive",type=Path,required=True)
        p.add_argument(f"--{side}-archive-sha256",required=True)
        p.add_argument(f"--{side}-inventory-sha256",required=True)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--write",type=Path)
    mode.add_argument("--verify",type=Path)
    p.add_argument("--receipt-sha256")
    a=p.parse_args()
    try:
        args=(a.repo,a.old_revision,a.old_archive,a.old_archive_sha256,a.old_inventory_sha256,
              a.new_revision,a.new_archive,a.new_archive_sha256,a.new_inventory_sha256)
        if bool(a.verify)!=bool(a.receipt_sha256):
            raise ValueError("independent receipt pin required")
        if a.verify:
            print(json.dumps(verify(*args,a.verify,a.receipt_sha256),sort_keys=True))
        else:
            raw=review(*args)
            if a.write:
                persist(a.write,raw)
            sys.stdout.buffer.write(raw)
    except (ValueError,OSError,TypeError,KeyError,OverflowError,RecursionError,subprocess.SubprocessError):
        print("CI source review refused; verify exact input packages and supported YAML profile.",file=sys.stderr)
        return 2
    return 0


if __name__=="__main__":
    raise SystemExit(main())
