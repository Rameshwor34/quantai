"""Publish the project website: the guide at /quantai/ and the interactive web app at /quantai/app/.

GitHub Pages serves the `codex/project-site` branch. This script builds both parts from the current commit,
checks them, and commits them to that branch from a temporary checkout. Your working folder is not switched.

Usage:  python scripts/publish_site.py          # build and check only, nothing is published
        python scripts/publish_site.py --push   # publish, then wait until the live pages match
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
BRANCH = "codex/project-site"
SITE = "https://rameshwor34.github.io/quantai/"
BASE = "quantai/app"
PAGES = ("", "evidence", "risk", "btcx", "mine", "method", "validate", "paper", "forecast", "portfolio", "evidence-desk", "project-launcher", "portfolio-stress", "stress-review", "ledger", "demo-tour", "market-intake", "paper-risk", "buyer-readiness", "session-ledger", "source-coverage", "model-evidence", "portfolio-tables", "buyer-scorecard", "asia-pacific", "snapshot-bridge", "source-preflight", "treasury-coverage", "change-control", "macro-feature-review", "trial-evaluation", "oi-interval-review", "funding-reference", "uk-spot-coverage", "singapore-survey", "broad-dollar-reference", "tic-holdings", "tic-prior-context", "tic-stock-flow", "btc-regional-attribution", "industry-weighting", "trading-desk")
ALLOWED = {".html", ".js", ".css", ".json", ".txt", ".woff", ".woff2", ".svg", ".png", ".ico"}


def git(*args: str, cwd: Path = ROOT) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


class _StaticAssets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "link"}:
            self.urls.extend(value for attr, value in attrs if attr in {"src", "href"} and value)


def check_app(app: Path) -> None:
    """Reject missing assets, bad base paths, links and non-web files."""
    if app.is_symlink() or app.is_junction():
        raise ValueError("linked build root is not allowed")
    for f in app.rglob("*"):
        if f.is_symlink() or f.is_junction():
            raise ValueError(f"linked path not allowed: {f.relative_to(app)}")
        if f.is_file() and f.suffix.lower() not in ALLOWED:
            raise ValueError(f"file types not allowed on the website: {f.relative_to(app)}")
    # Every static source page must be explicitly checked. No silent omission.
    source = ROOT / "apps" / "web" / "src" / "app"
    source_pages = {"" if p.parent == source else p.parent.relative_to(source).as_posix() for p in source.rglob("page.tsx")}
    if source_pages != set(PAGES):
        raise ValueError(f"static route inventory mismatch: {sorted(source_pages.symmetric_difference(PAGES))}")
    prefix = f"/{BASE}/_next/"
    for page in PAGES:
        text = (app / page / "index.html").read_text(encoding="utf-8")
        if prefix not in text or '"/_next/' in text:
            raise ValueError(f"page '{page or 'home'}' was not built with the base path /{BASE}")
        parser = _StaticAssets()
        parser.feed(text)
        assets = []
        for raw in parser.urls:
            parsed = urlsplit(raw)
            if parsed.path.startswith(prefix):
                if parsed.scheme or parsed.netloc or not raw.startswith(prefix):
                    raise ValueError("foreign Next asset origin")
                assets.append(parsed.path)
        if not assets:
            raise ValueError(f"page '{page or 'home'}' has no Next static asset reference")
        for url in assets:
            relative = unquote(url.removeprefix(f"/{BASE}/"))
            if "\\" in relative or any(part in {"", ".", ".."} for part in relative.split("/")):
                raise ValueError("invalid Next asset reference")
            path = app.joinpath(*PurePosixPath(relative).parts)
            if not path.is_file() or app.resolve() not in path.resolve().parents:
                raise ValueError(f"missing Next asset: {relative}")


def build_app(dest: Path) -> None:
    npm = shutil.which("npm")
    if not npm:
        raise RuntimeError("npm not found")
    out = ROOT / "apps" / "web" / "out"
    subprocess.run([npm, "run", "build"], cwd=ROOT / "apps" / "web", env={**os.environ, "NEXT_PUBLIC_BASE_PATH": BASE, "NEXT_PUBLIC_API_BASE": ""}, check=True)
    check_app(out)
    subprocess.run([sys.executable, str(ROOT / "scripts" / "verify_public_artifacts.py"),
                    "--root", str(out / "data"), "--verify-receipt",
                    str(ROOT / "reports" / "public_artifact_receipt.json"), "--summary"], check=True)
    if dest.exists():
        shutil.rmtree(dest)
    shutil.move(str(out), str(dest))  # moved, so a sub-path build is never left where AWS deploys from


def require_main_ci(revision: str) -> None:
    """Only publish an exact main revision with all existing CI gates green."""
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("invalid source revision")
    gh = shutil.which("gh")
    if not gh:
        raise RuntimeError("GitHub CLI is required to check publication CI")
    repo = "repos/Rameshwor34/quantai"
    def request(endpoint: str) -> dict:
        response = subprocess.run([gh, "api", endpoint], check=True,
                                  capture_output=True, text=True, encoding="utf-8")
        return json.loads(response.stdout)
    runs = request(f"{repo}/actions/workflows/ci.yml/runs?head_sha={revision}&event=push&per_page=10")
    matching = [r for r in runs["workflow_runs"] if r["head_sha"] == revision
                and r["head_branch"] == "main" and r["event"] == "push"]
    if not matching:
        raise ValueError("No CI run exists for this main revision")
    run = max(matching, key=lambda r: (r["run_number"], r["run_attempt"]))
    if run["status"] != "completed" or run["conclusion"] != "success":
        raise ValueError("Current main CI has not succeeded")
    jobs = request(f"{repo}/actions/runs/{int(run['id'])}/jobs?per_page=100")
    required = {"lint-and-test", "web-build", "secret-scan"}
    for name in required:
        match = [j for j in jobs["jobs"] if j["name"] == name]
        if len(match) != 1 or match[0]["status"] != "completed" or match[0]["conclusion"] != "success":
            raise ValueError(f"Required publication gate did not succeed: {name}")
    print(f"[publish] verified main CI run {run['id']}")


def release_receipt(tree: Path, revision: str) -> bytes:
    """Identify all exported route HTML and the guide, not a trading certification."""
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("invalid source revision")
    paths = ["index.html", *(f"app/{page + '/' if page else ''}index.html" for page in PAGES)]
    records = {}
    for relative in sorted(paths):
        blob = (tree / relative).read_bytes()
        records[relative] = {"bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest()}
    receipt = {
        "schema_version": 1,
        "source_revision": revision,
        "scope": "public educational static build only",
        "live_execution_enabled": False,
        "broker_credentials_supported": False,
        "route_html": records,
    }
    return (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode("utf-8")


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

    if args.push:
        if head != git("rev-parse", "origin/main"):
            sys.exit("Public deployments require the exact current origin/main revision.")
        require_main_ci(head)

    tmp = Path(tempfile.mkdtemp(prefix="quantai-site-"))
    tree = tmp / "site"
    git("worktree", "add", "--detach", str(tree), f"origin/{BRANCH}")
    try:
        if not (tree / ".nojekyll").exists():
            raise ValueError(".nojekyll is missing: GitHub Pages would hide the app's _next folder")
        build_app(tree / "app")
        subprocess.run([sys.executable, str(ROOT / "scripts" / "build_site.py"), "--page", str(tree / "index.html"), "--ref", head], check=True)
        (tree / "site-release.json").write_bytes(release_receipt(tree, head))
        git("add", "-A", cwd=tree)
        print(git("diff", "--cached", "--shortstat", cwd=tree) or "[publish] no changes")
        if not args.push:
            print("[publish] build and checks passed. Nothing was published; add --push to publish.")
            return 0
        remote_head = git("ls-remote", "origin", "refs/heads/main").split()[0]
        if remote_head != head:
            sys.exit("Main changed during build; rebuild from the new CI-green revision.")
        if git("status", "--porcelain", cwd=tree):
            git("commit", "-m", f"Publish the guide and web app from {head[:7]}", *(["-m", args.note] if args.note else []), cwd=tree)
            git("push", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=tree)
        live = wait_live({p: (tree / p).read_bytes() for p in ("index.html", "app/index.html", "app/trading-desk/index.html", "site-release.json")})
        print(f"[publish] {'live and matching' if live else 'pushed, but the live pages do not match yet'}: {SITE} and {SITE}app/")
        return 0 if live else 1
    finally:
        git("worktree", "remove", "--force", str(tree))
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
