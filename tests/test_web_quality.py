"""Accessibility and page basics of the web app that a build does not check."""

from __future__ import annotations

import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "apps" / "web" / "src"
CONFIG = (SRC.parent / "tailwind.config.ts").read_text(encoding="utf-8")
ROUTES = ("evidence", "risk", "btcx", "mine", "method")


def luminance(color: str) -> float:
    v = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in v)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_text_colours_reach_wcag_aa_on_every_dark_surface():
    surfaces = re.findall(r'\b(?:950|900|850|800): "(#[0-9a-fA-F]{6})"', CONFIG)
    assert surfaces
    for name in ("mist", "muted", "faint"):
        color = re.search(rf'{name}: "(#[0-9a-fA-F]{{6}})"', CONFIG).group(1)
        assert min(contrast(color, s) for s in surfaces) >= 4.5, name


def test_every_route_has_its_own_title():
    titles = [re.search(r'title: "([^"]+)"', (SRC / "app" / r / "layout.tsx").read_text(encoding="utf-8")).group(1) for r in ROUTES]
    assert len(set(titles)) == len(ROUTES)


def test_every_chart_has_a_text_label():
    for page in (SRC / "app").rglob("page.tsx"):
        for tag in re.findall(r"<EChart\b.*?/>", page.read_text(encoding="utf-8"), re.S):
            assert "label=" in tag, f"{page.parent.name}: {tag[:80]}"


def test_menu_marks_the_current_page_and_can_be_skipped():
    assert (SRC / "components" / "SiteHeader.tsx").read_text(encoding="utf-8").count("aria-current") == 2
    layout = (SRC / "app" / "layout.tsx").read_text(encoding="utf-8")
    assert 'href="#content"' in layout and 'id="content"' in layout


def test_every_table_scrolls_inside_its_own_box_on_a_phone():
    for page in (SRC / "app").rglob("page.tsx"):
        lines = page.read_text(encoding="utf-8").split("\n")
        for i, line in enumerate(lines):
            if "<table" in line:
                assert "overflow-x-auto" in "".join(lines[max(0, i - 3) : i]), f"{page.parent.name}:{i + 1}"
