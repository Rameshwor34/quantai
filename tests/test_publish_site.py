"""Publishing the website: only web files go out, and the guide links to the app."""

from __future__ import annotations

import importlib.util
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
