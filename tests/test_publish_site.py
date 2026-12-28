"""Publishing the website: only web files go out, and the guide links to the app."""

from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def make_app(root: Path) -> Path:
    for page in load("publish_site").PAGES:
        f = root / page / "index.html"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text('<script src="/quantai/app/_next/x.js"></script>', encoding="utf-8")
    asset = root / "_next" / "x.js"
    asset.parent.mkdir(parents=True, exist_ok=True)
    asset.write_text("/* fixture */", encoding="utf-8")
    return root


def test_a_complete_build_passes(tmp_path):
    load("publish_site").check_app(make_app(tmp_path))


@pytest.mark.parametrize("name", ["prices.csv", "panel.parquet", ".env", "x.js.map"])
def test_other_file_types_stop_the_publish(tmp_path, name):
    (make_app(tmp_path) / name).write_text("x", encoding="utf-8")
    with pytest.raises(ValueError, match="not allowed"):
        load("publish_site").check_app(tmp_path)


def test_a_build_without_the_base_path_stops_the_publish(tmp_path):
    (make_app(tmp_path) / "index.html").write_text('<script src="/_next/x.js"></script>', encoding="utf-8")
    with pytest.raises(ValueError, match="base path"):
        load("publish_site").check_app(tmp_path)


def test_readme_and_guide_link_to_the_website_and_app():
    site = load("build_site")
    assert site.APP == site.SITE + "app/"
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"]({site.SITE})" in readme and f"]({site.APP})" in readme
    assert f'href="{site.APP}"' in site.cta()

def test_missing_referenced_next_asset_stops_publish(tmp_path):
    app = make_app(tmp_path)
    (app / "_next" / "x.js").unlink()
    with pytest.raises(ValueError, match="missing Next asset"):
        load("publish_site").check_app(app)


def test_encoded_traversal_in_asset_url_stops_publish(tmp_path):
    app = make_app(tmp_path)
    (app / "index.html").write_text('<script src="/quantai/app/_next/%2e%2e/x.js"></script>', encoding="utf-8")
    with pytest.raises(ValueError, match="invalid Next asset"):
        load("publish_site").check_app(app)


def test_web_manifest_and_icons_are_allowed(tmp_path):
    app = make_app(tmp_path)
    (app / "manifest.webmanifest").write_text('{"name":"QuantAI"}', encoding="utf-8")
    (app / "icons").mkdir()
    (app / "icons" / "quantai-192.png").write_bytes(b"fixture")
    load("publish_site").check_app(app)


@pytest.mark.parametrize("base", ["", "quantai/app"])
def test_install_manifest_scope_and_icons(tmp_path, base):
    import json

    mod = load("publish_site")
    app = make_app(tmp_path)
    scope = f"/{base}/" if base else "/"
    icons = []
    for name, size, purpose in [("quantai-192", 192, "any"), ("quantai-512", 512, "any"), ("quantai-maskable-512", 512, "maskable")]:
        path = f"icons/{name}.png"
        target = app / path
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR" + size.to_bytes(4, "big") * 2)
        icons.append({"src": scope + path, "sizes": f"{size}x{size}", "purpose": purpose, "type": "image/png"})
    manifest = {"id": scope, "scope": scope, "start_url": scope, "display": "standalone", "icons": icons}
    file = app / "manifest.webmanifest"
    file.write_text(json.dumps(manifest))
    for page in mod.PAGES:
        f = app / page / "index.html"
        f.write_text(f'<link rel="manifest" href="{scope}manifest.webmanifest">', encoding="utf-8")
    mod.check_install_manifest(app, base)
    manifest["start_url"] = "/wrong/"
    file.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="scope"):
        mod.check_install_manifest(app, base)
    manifest["start_url"] = scope
    icons[0]["src"] = scope + "icons/../secret.png"
    file.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="unexpected install icon"):
        mod.check_install_manifest(app, base)


def test_project_root_404_uses_exported_recovery(tmp_path):
    mod = load("publish_site")
    app = tmp_path / "app"
    app.mkdir()
    source = app / "404.html"
    source.write_text('<h1>This research tool wasn\'t found</h1><a href="/quantai/app/">Home</a>')
    mod.copy_project_404(app, tmp_path)
    assert (tmp_path / "404.html").read_bytes() == source.read_bytes()
    source.write_text("broken")
    with pytest.raises(ValueError, match="missing terminal link"):
        mod.copy_project_404(app, tmp_path)


def test_reviewed_recovery_worker_bytes_required(tmp_path):
    mod = load("publish_site")
    name = "quantai-offline-worker.js"
    source = ROOT / "apps" / "web" / "public" / name
    with pytest.raises(ValueError, match="recovery worker"):
        mod.check_recovery_worker(tmp_path)
    target = tmp_path / name
    target.write_bytes(source.read_bytes())
    mod.check_recovery_worker(tmp_path)
    target.write_bytes(source.read_bytes() + b"// changed")
    with pytest.raises(ValueError, match="recovery worker"):
        mod.check_recovery_worker(tmp_path)

def test_recovery_worker_exact_checkout_under_windows_autocrlf(tmp_path):
    # Match the real Windows build's checkout conversion; do not normalize
    # potentially altered worker bytes in the publication validator.
    path="apps/web/public/quantai-offline-worker.js"
    raw=(ROOT/path).read_bytes()
    repo=tmp_path/"repo"
    repo.mkdir()
    checkout=tmp_path/"checkout"
    checkout.mkdir()
    (repo/path).parent.mkdir(parents=True)
    (repo/path).write_bytes(raw)
    (repo/".gitattributes").write_bytes((ROOT/".gitattributes").read_bytes())
    def git(*args):
        return subprocess.run(["git","-C",str(repo),*args],check=True,capture_output=True)
    git("init","-q")
    git("-c","core.autocrlf=false","add",path,".gitattributes")
    git("-c","core.autocrlf=true","checkout-index","--prefix="+checkout.as_posix()+"/",path)
    assert (checkout/path).read_bytes()==raw
    app=tmp_path/"app"
    app.mkdir()
    (app/"quantai-offline-worker.js").write_bytes(raw.replace(b"\n",b"\r\n"))
    with pytest.raises(ValueError,match="recovery worker"):
        load("publish_site").check_recovery_worker(app)
