"""Publish the project website: the guide at /quantai/ and the interactive web app at /quantai/app/.

GitHub Pages serves the `codex/project-site` branch. This script builds both parts from the current commit,
checks them, and commits them to that branch from a temporary checkout. Your working folder is not switched.

Usage:  python scripts/publish_site.py          # build and check only, nothing is published
        python scripts/publish_site.py --push   # publish, then wait until the live pages match
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRANCH = "codex/project-site"
SITE = "https://rameshwor34.github.io/quantai/"
BASE = "quantai/app"
PAGES = ("", "evidence", "risk", "btcx", "mine", "method")
ALLOWED = {".html", ".js", ".css", ".json", ".txt", ".woff", ".woff2", ".svg", ".png", ".ico"}


def git(*args: str, cwd: Path = ROOT) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


def check_app(app: Path) -> None:
    """Stop if the build is incomplete, uses the wrong address, or holds anything but web files."""
    bad = [str(f.relative_to(app)) for f in app.rglob("*") if f.is_file() and f.suffix.lower() not in ALLOWED]
    if bad:
        raise ValueError(f"file types not allowed on the website: {bad[:5]}")
    for page in PAGES:
        text = (app / page / "index.html").read_text(encoding="utf-8")
        if f"/{BASE}/_next/" not in text or '"/_next/' in text:
            raise ValueError(f"page '{page or 'home'}' was not built with the base path /{BASE}")


def build_app(dest: Path) -> None:
    npm = shutil.which("npm")
    if not npm:
        raise RuntimeError("npm not found")
    out = ROOT / "apps" / "web" / "out"
    subprocess.run([npm, "run", "build"], cwd=ROOT / "apps" / "web", env={**os.environ, "NEXT_PUBLIC_BASE_PATH": BASE, "NEXT_PUBLIC_API_BASE": ""}, check=True)
    check_app(out)
    if dest.exists():
        shutil.rmtree(dest)
    shutil.move(str(out), str(dest))  # moved, so a sub-path build is never left where AWS deploys from


def wait_live(files: dict[str, bytes], seconds: int = 240) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        try:
            if all(urllib.request.urlopen(f"{SITE}{p}?v={time.time_ns()}", timeout=20).read() == b for p, b in files.items()):  # noqa: S310
                return True
        except OSError:
            pass
        time.sleep(8)
    return False


def main() -> int:
    ap = argparse.ArgumentParser(description="Build, check and publish the project website.")
    ap.add_argument("--push", action="store_true", help="publish to GitHub Pages (public)")
    ap.add_argument("--note", default="", help="extra text for the end of the commit message")
    args = ap.parse_args()
    head = git("rev-parse", "HEAD")
    if git("status", "--porcelain"):
        sys.exit("Commit your changes first, so the website matches a commit.")
    git("fetch", "origin")
    if not git("branch", "-r", "--contains", head):
        sys.exit("Push this commit first: the guide links to it on GitHub.")

    tmp = Path(tempfile.mkdtemp(prefix="quantai-site-"))
    tree = tmp / "site"
    git("worktree", "add", "--detach", str(tree), f"origin/{BRANCH}")
    try:
        if not (tree / ".nojekyll").exists():
            raise ValueError(".nojekyll is missing: GitHub Pages would hide the app's _next folder")
        build_app(tree / "app")
        subprocess.run([sys.executable, str(ROOT / "scripts" / "build_site.py"), "--page", str(tree / "index.html"), "--ref", head], check=True)
        git("add", "-A", cwd=tree)
        print(git("diff", "--cached", "--shortstat", cwd=tree) or "[publish] no changes")
        if not args.push:
            print("[publish] build and checks passed. Nothing was published; add --push to publish.")
            return 0
        if git("status", "--porcelain", cwd=tree):
            git("commit", "-m", f"Publish the guide and web app from {head[:7]}", *(["-m", args.note] if args.note else []), cwd=tree)
            git("push", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=tree)
        live = wait_live({p: (tree / p).read_bytes() for p in ("index.html", "app/index.html")})
        print(f"[publish] {'live and matching' if live else 'pushed, but the live pages do not match yet'}: {SITE} and {SITE}app/")
        return 0 if live else 1
    finally:
        git("worktree", "remove", "--force", str(tree))
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
