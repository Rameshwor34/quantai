"""Audit exact pinned npm lock graph and optional local installed metadata offline."""
import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research.npm_lock_audit import audit_repo  # noqa: E402


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path,default=ROOT)
    p.add_argument("--revision",required=True)
    p.add_argument("--observe",action="store_true")
    p.add_argument("--platform",choices=("win32","linux","darwin"))
    p.add_argument("--arch",choices=("x64","arm64","ia32"))
    p.add_argument("--libc",choices=("glibc","musl","unknown"),default="unknown")
    a=p.parse_args()
    if a.observe and not (a.platform and a.arch):
        p.error("--observe requires --platform and --arch")
    if not a.observe and (a.platform or a.arch):
        p.error("host flags require --observe")
    host={"platform":a.platform,"arch":a.arch,"libc":a.libc} if a.observe else None
    print(json.dumps(audit_repo(a.repo,a.revision,observe=a.observe,host=host),indent=2,sort_keys=True,allow_nan=False))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
