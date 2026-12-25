"""Is the real data genuine? Pure helpers behind scripts/verify_data.py.

A dataset passes when an independent source agrees with it. Thresholds are set in the script, before the
numbers are seen, and every result is stored next to its threshold.
"""

from __future__ import annotations

import hashlib
import math
import re
from typing import Any

import pandas as pd

from quantai.data.manifest import register_dataset

MIN_OVERLAP = 60


def checksum_ok(data: bytes, checksum_line: str) -> bool:
    """True when the publisher's checksum line starts with the SHA-256 of the file."""
    parts = checksum_line.split()
    return bool(parts) and parts[0].lower() == hashlib.sha256(data).hexdigest()


def daily_returns(prices: pd.Series, max_gap_days: int = 1) -> pd.Series:
    """Returns between neighbouring rows, dropping any that span more than ``max_gap_days``."""
    s = prices.dropna().sort_index()
    gap = s.index.to_series().diff().dt.days
    return s.pct_change()[gap <= max_gap_days]


def compare_returns(a: pd.Series, b: pd.Series, max_gap_days: int = 1, min_overlap: int = MIN_OVERLAP) -> dict[str, Any] | None:
    """Agreement of two price series for one asset, or None when they share too few days."""
    both = pd.concat([a.rename("a"), b.rename("b")], axis=1, join="inner").dropna()
    if len(both) < 2:
        return None
    ra, rb = daily_returns(both["a"], max_gap_days), daily_returns(both["b"], max_gap_days)
    if len(ra) < min_overlap:
        return None
    corr, gap = float(ra.corr(rb)), float((ra - rb).abs().median())
    if not math.isfinite(corr) or not math.isfinite(gap):
        return None
    return {'n': int(len(ra)), 'corr': corr, 'median_abs_gap': gap}


def set_overlap(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a | b else float("nan")


def parse_wikipedia_members(text: str) -> dict[str, str]:
    """Symbol -> date added, from the wikitext of the constituents table."""
    start = text.index('id="constituents"')
    table = text[start : text.index("\n|}", start)]
    out: dict[str, str] = {}
    for row in table.split("\n|-")[1:]:
        sym = re.search(r"\{\{\s*(?:Nyse|Nasdaq|Cboe|BZX)\w*\s*\|\s*([A-Z.\-]+)", row, re.I)
        if sym:
            date = re.search(r"\b(?:19|20)\d\d-\d\d-\d\d\b", row)
            out[sym.group(1).upper()] = date.group(0) if date else ""
    return out


def register_new(manifest: dict[str, Any], entries: dict[str, dict[str, Any]], fresh: set[str], base_dir=None) -> list[str]:
    """Register only files that are new to the manifest or were just downloaded (``fresh`` paths).

    A file that is already registered keeps its old fingerprint, so a later change to it is caught.
    """
    added = [n for n, e in entries.items() if n not in manifest["datasets"] or e["path"] in fresh]
    for n in added:
        register_dataset(manifest, n, base_dir=base_dir, **entries[n])
    return added


def check(cid: str, dataset: str, against: str, measure: str, value: float | None, threshold: float, detail: str) -> dict[str, Any]:
    if not math.isfinite(threshold):
        raise ValueError('threshold must be finite')
    if value is not None and not math.isfinite(value):
        value = None
        detail += ' Non-finite measure; no valid comparison.'
    status = 'not run' if value is None else 'pass' if value >= threshold else 'fail'
    return {"id": cid, "dataset": dataset, "against": against, "measure": measure,
            "value": None if value is None else round(float(value), 4), "threshold": threshold, "status": status, "detail": detail}
