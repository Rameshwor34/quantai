"""The project website builder: tables copied from the paper, no silent skips, readable numbers."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_site", ROOT / "scripts" / "build_site.py")
site = importlib.util.module_from_spec(spec)
spec.loader.exec_module(site)

PAPER = """## 4. Results
#### 4.8.1 Equities
| Model | Net | Gross |
|---|---:|---:|
| lightgbm (best) | -0.56 | +0.10 |
| <b>x</b> | +1.00 | +2.00 |

#### 4.8.2 Crypto
| Model | Net | Gross |
|---|---:|---:|
| ridge | -0.37 | +1.14 |
"""


def test_table_comes_from_the_right_section():
    eq = site.paper_table(PAPER, "4.8.1", "Model", "Eq")
    cr = site.paper_table(PAPER, "4.8.2", "Model", "Cr")
    assert "LightGBM (best)" in eq and "-0.56" in eq and "Ridge" not in eq
    assert "Ridge" in cr and "-0.37" in cr


def test_table_keeps_only_named_columns_and_escapes_text():
    out = site.paper_table(PAPER, "4.8.1", "Model", "Eq", ["Model", "Net"])
    assert "Gross" not in out and "+0.10" not in out
    assert "<b>x</b>" not in out and "&lt;b&gt;x&lt;/b&gt;" in out


def test_missing_section_stops_the_build():
    with pytest.raises(KeyError):
        site.paper_table(PAPER, "9.9", "Model", "none")
    with pytest.raises(ValueError):
        site.set_section("<main></main>", "real-data-1", "x")


def test_committed_paper_has_every_table_the_page_uses():
    paper = (ROOT / "reports" / "paper.md").read_text(encoding="utf-8")
    for heading, first, keep in (
        ("4.1 ", "Market", None), ("4.2 ", "ID", None), ("4.3 ", "Market", None), ("4.4 ", "Rank", None),
        ("4.8.1", "Model (seed 42)", site.LADDER), ("4.8.2", "Model (seed 42)", site.LADDER), ("4.8.1", "Model", None), ("4.8.3", "Model", None),
    ):
        assert "<td>" in site.paper_table(paper, heading, first, "t", keep)
