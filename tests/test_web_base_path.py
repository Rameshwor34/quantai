"""The web app must work at a domain root and under a sub-path such as GitHub Pages."""

from __future__ import annotations

import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "apps" / "web"


def test_config_and_data_loader_share_one_base_path():
    config = (WEB / "next.config.mjs").read_text(encoding="utf-8")
    loader = (WEB / "src" / "lib" / "data.ts").read_text(encoding="utf-8")
    assert "basePath" in config
    assert "NEXT_PUBLIC_BASE_PATH" in config and "NEXT_PUBLIC_BASE_PATH" in loader
    assert "`${BASE_PATH}/data/" in loader


def test_no_page_bypasses_the_loader_or_next_link():
    bad = re.compile(r"""["'`]/data/|<a\s[^>]*href=["']/|<img\s[^>]*src=["']/""")
    offenders = [str(p.relative_to(WEB)) for p in (WEB / "src").rglob("*.ts*") if bad.search(p.read_text(encoding="utf-8"))]
    assert offenders == []
