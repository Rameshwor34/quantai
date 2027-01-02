"""Source-only native preview staging fail-closed boundaries; no mobile SDK required."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("native_stage", ROOT / "apps/native/stage.py")
assert SPEC is not None and SPEC.loader is not None
native = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(native)


def test_preview_inventory_rejects_raw_data_and_links(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (root / "index.html").write_text("fixture")
    assert set(native.inventory(root)) == {"index.html"}
    private = root / "private.csv"
    private.write_text("fictional")
    with pytest.raises(ValueError, match="non-web"):
        native.inventory(root)
    private.unlink()
    link = root / "linked.html"
    link.symlink_to(root / "index.html")
    with pytest.raises(ValueError, match="linked"):
        native.inventory(root)


def test_scoped_manifest_not_accepted_for_native_root(tmp_path):
    (tmp_path / "manifest.webmanifest").write_text(json.dumps({"id":"/quantai/app/","scope":"/quantai/app/","start_url":"/quantai/app/"}))
    with pytest.raises(ValueError, match="invalid install scope"):
        native.validate_root(tmp_path)


def test_stage_refuses_unknown_or_modified_destination(tmp_path, monkeypatch):
    source, target, receipt = tmp_path / "source", tmp_path / "web", tmp_path / "receipt.json"
    source.mkdir()
    target.mkdir()
    (source / "index.html").write_text("new public fixture")
    (target / "index.html").write_text("unknown existing file")
    expected = {"schema":native.STAGE_SCHEMA,"files":native.inventory(source),"sha256":"fixture"}
    monkeypatch.setattr(native,"validate_root",lambda _source:expected)
    with pytest.raises(ValueError, match="not an intact generated stage"):
        native.stage(source,target,receipt)
    assert (target / "index.html").read_text()=="unknown existing file"
    receipt.write_text(json.dumps({"schema":native.STAGE_SCHEMA,"files":native.inventory(target)}))
    assert native.stage(source,target,receipt)==expected
    assert native.inventory(target)==expected["files"]
    (target / "index.html").write_text("locally modified")
    with pytest.raises(ValueError, match="not an intact generated stage"):
        native.stage(source,target,receipt)
    assert (target / "index.html").read_text()=="locally modified"


def test_mobile_native_assets_exact_except_official_shims(tmp_path, monkeypatch):
    staged = tmp_path / "web"
    staged.mkdir()
    (staged / "index.html").write_text("fixture")
    receipt = tmp_path / "receipt.json"
    files = native.inventory(staged)
    receipt.write_text(json.dumps({"schema":native.STAGE_SCHEMA,"files":files,"bytes":7,"sha256":"fixture"}))
    dest = tmp_path / "android/app/src/main/assets/public"
    dest.mkdir(parents=True)
    (dest / "index.html").write_text("fixture")
    for shim in native.EXTRA_NATIVE:
        (dest / shim).write_text("shim")
    monkeypatch.setattr(native,"NATIVE",tmp_path)
    monkeypatch.setattr(native,"STAGE",staged)
    monkeypatch.setattr(native,"RECEIPT",receipt)
    assert native.verify_payload("android")["exact_payload"]
    (dest / "private.json").write_text("{}")
    with pytest.raises(ValueError, match="differ"):
        native.verify_payload("android")
    (dest / "private.json").unlink()
    (dest / "index.html").write_text("changed")
    with pytest.raises(ValueError, match="differ"):
        native.verify_payload("android")


def test_preview_inventory_enforces_byte_budget(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text("12345")
    monkeypatch.setattr(native, "MAX_FILE_BYTES", 4)
    with pytest.raises(ValueError, match="byte budget"):
        native.inventory(tmp_path)


def test_stage_rejects_linked_receipt_before_validation(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    original = tmp_path / "original.json"
    original.write_text("preserve me")
    receipt = tmp_path / "receipt.json"
    receipt.symlink_to(original)
    with pytest.raises(ValueError, match="linked stage or receipt"):
        native.stage(source, tmp_path / "web", receipt)
    assert original.read_text() == "preserve me"


def test_reviewed_release_routes_match_catalog_and_page_sources(monkeypatch):
    import publish_site

    publish_site.check_page_contract()
    assert "market-terminal" in publish_site.PAGES
    assert "trading-desk" in publish_site.PAGES
    baseline = publish_site.PAGES
    for invalid in (
        tuple(p for p in baseline if p != "market-terminal"),
        tuple(p for p in baseline if p != "trading-desk"),
        (*baseline, "market-terminal"),
        (*baseline, "unreviewed-route"),
    ):
        monkeypatch.setattr(publish_site, "PAGES", invalid)
        with pytest.raises(ValueError, match="route allowlist"):
            publish_site.check_page_contract()


def test_native_stage_rejects_unreviewed_web_directory(tmp_path):
    private = tmp_path / "unreviewed-route"
    private.mkdir()
    (private / "index.html").write_text("fictional private artifact")
    with pytest.raises(ValueError, match="unexpected root preview artifact"):
        native.validate_root(tmp_path)
