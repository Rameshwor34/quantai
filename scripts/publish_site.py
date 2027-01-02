"""Publish the project website: the guide at /quantai/ and the interactive web app at /quantai/app/.

GitHub Pages serves the `codex/project-site` branch. This script builds both parts from the current commit,
checks them, and commits them to that branch from a temporary checkout. Your working folder is not switched.

Usage:  python scripts/publish_site.py          # build and check only, nothing is published
        python scripts/publish_site.py --push   # publish, then wait until the live pages match
"""
from __future__ import annotations

import argparse
import json
import os
import re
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
PAGES = ("", "evidence", "risk", "btcx", "mine", "method", "validate", "paper", "trading-desk", "forecast", "portfolio", "evidence-desk", "project-launcher", "portfolio-stress", "stress-review", "ledger", "demo-tour", "market-terminal", "market-intake", "paper-risk", "buyer-readiness", "session-ledger", "source-coverage", "model-evidence", "portfolio-tables", "buyer-scorecard", "asia-pacific", "snapshot-bridge", "source-preflight", "treasury-coverage", "change-control", "macro-feature-review", "trial-evaluation", "oi-interval-review", "funding-reference", "uk-spot-coverage", "singapore-survey", "broad-dollar-reference", "tic-holdings", "tic-prior-context", "tic-stock-flow", "btc-regional-attribution", "industry-weighting")
ALLOWED = {".html", ".js", ".css", ".json", ".txt", ".woff", ".woff2", ".svg", ".png", ".ico", ".webmanifest"}


def check_page_contract() -> None:
    """Fail closed when the reviewed release allowlist and actual app routes diverge."""
    src = ROOT / "apps/web/src"
    app = src / "app"
    pages = {"" if p.parent == app else p.parent.relative_to(app).as_posix()
             for p in app.rglob("page.tsx")}
    catalog_text = (src / "lib/routeCatalog.ts").read_text(encoding="utf-8")
    catalog = [route.strip("/") for route in re.findall(r'\{href:"([^"]+)"', catalog_text)]
    allowed = set(PAGES)
    if len(allowed) != len(PAGES) or len(catalog) != len(set(catalog)) or allowed != set(catalog) or allowed != pages:
        raise ValueError("reviewed release route allowlist, route catalog and application pages differ")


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
    check_page_contract()
    if app.is_symlink() or app.is_junction():
        raise ValueError("linked build root is not allowed")
    for f in app.rglob("*"):
        if f.is_symlink() or f.is_junction():
            raise ValueError(f"linked path not allowed: {f.relative_to(app)}")
        if f.is_file() and f.suffix.lower() not in ALLOWED:
            raise ValueError(f"file types not allowed on the website: {f.relative_to(app)}")
    prefix = f"/{BASE}/_next/"
    for page in PAGES:
        text = (app / page / "index.html").read_text(encoding="utf-8")
        if prefix not in text or '"/_next/' in text:
            raise ValueError(f"page '{page or 'home'}' was not built with the base path /{BASE}")
        parser = _StaticAssets()
        parser.feed(text)
        assets = [urlsplit(url).path for url in parser.urls if urlsplit(url).path.startswith(prefix)]
        if not assets:
            raise ValueError(f"page '{page or 'home'}' has no Next static asset reference")
        for url in assets:
            relative = unquote(url.removeprefix(f"/{BASE}/"))
            if "\\" in relative or any(part in {"", ".", ".."} for part in relative.split("/")):
                raise ValueError("invalid Next asset reference")
            path = app.joinpath(*PurePosixPath(relative).parts)
            if not path.is_file() or app.resolve() not in path.resolve().parents:
                raise ValueError(f"missing Next asset: {relative}")


def check_recovery_worker(app: Path) -> None:
    """A web service worker persists by origin; admit only reviewed exact public bytes."""
    name="quantai-offline-worker.js"
    source=ROOT/"apps"/"web"/"public"/name
    target=app/name
    if (not source.is_file() or not target.is_file() or target.is_symlink()
            or target.read_bytes()!=source.read_bytes()):
        raise ValueError("missing or modified reviewed web recovery worker")


def check_install_manifest(app: Path, base: str = BASE) -> None:
    """Verify the release manifest's exact scope and local, correctly sized icons."""
    scope = f"/{base.strip('/')}/" if base.strip("/") else "/"
    try:
        manifest = json.loads((app / "manifest.webmanifest").read_text(encoding="utf-8"))
        if not isinstance(manifest, dict) or any(manifest.get(key) != scope for key in ("id", "scope", "start_url")):
            raise ValueError("invalid install scope")
        expected = {
            "icons/quantai-192.png": (192, "any"),
            "icons/quantai-512.png": (512, "any"),
            "icons/quantai-maskable-512.png": (512, "maskable"),
        }
        icons = manifest["icons"]
        if manifest.get("display") != "standalone" or len(icons) != len(expected):
            raise ValueError("invalid install display or icon count")
        seen = set()
        for icon in icons:
            src = icon["src"]
            if not isinstance(src, str) or not src.startswith(scope):
                raise ValueError("install icon outside scope")
            relative = src.removeprefix(scope)
            if relative not in expected or relative in seen:
                raise ValueError("unexpected install icon")
            size, purpose = expected[relative]
            if (icon.get("sizes"), icon.get("purpose"), icon.get("type")) != (f"{size}x{size}", purpose, "image/png"):
                raise ValueError("invalid install icon descriptor")
            p = app / relative
            if p.is_symlink() or not p.is_file():
                raise ValueError("missing or linked install icon")
            with p.open("rb") as stream:
                header = stream.read(24)
            if not (header.startswith(b"\x89PNG\r\n\x1a\n") and header[12:16] == b"IHDR" and
                    int.from_bytes(header[16:20], "big") == int.from_bytes(header[20:24], "big") == size):
                raise ValueError("invalid install icon dimensions")
            seen.add(relative)
        for page in PAGES:
            text = (app / page / "index.html").read_text(encoding="utf-8")
            parser = _StaticAssets()
            parser.feed(text)
            if f"{scope}manifest.webmanifest" not in parser.urls:
                raise ValueError("missing scoped manifest link")
    except (OSError, KeyError, TypeError, AttributeError, json.JSONDecodeError) as exc:
        raise ValueError("missing or invalid install manifest") from exc


def copy_project_404(app: Path, project: Path) -> None:
    """GitHub Pages reads the project root 404.html, not app/404.html."""
    source = app / "404.html"
    if source.is_symlink() or not source.is_file():
        raise ValueError("missing exported recovery page")
    text = source.read_text(encoding="utf-8")
    if f'href="/{BASE}/"' not in text or "This research tool wasn" not in text:
        raise ValueError("exported recovery page missing terminal link or title")
    shutil.copyfile(source, project / "404.html")


def build_app(dest: Path) -> None:
    npm = shutil.which("npm")
    if not npm:
        raise RuntimeError("npm not found")
    out = ROOT / "apps" / "web" / "out"
    subprocess.run([npm, "run", "build"], cwd=ROOT / "apps" / "web", env={**os.environ, "NEXT_PUBLIC_BASE_PATH": BASE, "NEXT_PUBLIC_API_BASE": ""}, check=True)
    check_app(out)
    check_install_manifest(out)
    check_recovery_worker(out)
    subprocess.run([sys.executable, str(ROOT / "scripts" / "verify_public_artifacts.py"),
                    "--root", str(out / "data"), "--verify-receipt",
                    str(ROOT / "reports" / "public_artifact_receipt.json"), "--summary"], check=True)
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
        copy_project_404(tree / "app", tree)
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
