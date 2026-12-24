"""Data authenticity checks: they must catch wrong data, not only approve good data."""

from __future__ import annotations

import hashlib

import numpy as np
import pandas as pd
import pytest

from quantai.data.authenticity import (
    check,
    checksum_ok,
    compare_returns,
    parse_wikipedia_members,
    register_new,
    set_overlap,
)
from quantai.data.manifest import verify_manifest


def _walk(seed: int, n: int = 400) -> pd.Series:
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))), index=pd.date_range("2020-01-01", periods=n))


def test_same_asset_from_two_vendors_agrees_and_different_assets_do_not():
    a = _walk(1)
    noisy = a * (1 + np.random.default_rng(2).normal(0, 0.0005, len(a)))
    assert compare_returns(a, noisy)["corr"] > 0.99
    assert abs(compare_returns(a, _walk(3))["corr"]) < 0.3


def test_returns_never_span_a_gap_in_either_series():
    a = _walk(1)
    b = a.drop(a.index[100:200])
    assert compare_returns(a, b)["n"] == 400 - 100 - 2


def test_too_little_overlap_gives_no_verdict():
    a = _walk(1)
    assert compare_returns(a, a.iloc[:10]) is None


def test_checksum_accepts_the_file_and_rejects_a_changed_one():
    line = f"{hashlib.sha256(b'data').hexdigest()}  X.zip"
    assert checksum_ok(b"data", line)
    assert not checksum_ok(b"datA", line)
    assert not checksum_ok(b"data", "")


def test_set_overlap_uses_the_union():
    assert set_overlap({"A", "B", "C"}, {"B", "C", "D"}) == pytest.approx(0.5)


def test_wikipedia_table_gives_symbol_and_date_added():
    text = '{| id="constituents"\n|-\n|| {{NyseSymbol|MMM}}\n|| [[3M]]\n|| 1957-03-04\n|-\n|| {{NasdaqSymbol|TSLA}}\n|| [[Tesla]]\n|| 2020-12-21\n|}\n{{NyseSymbol|ZZZ}}'
    assert parse_wikipedia_members(text) == {"MMM": "1957-03-04", "TSLA": "2020-12-21"}


def test_check_records_the_threshold_and_fails_below_it():
    assert check("a", "d", "s", "m", 0.97, 0.95, "x")["status"] == "pass"
    assert check("a", "d", "s", "m", 0.94, 0.95, "x")["status"] == "fail"
    assert check("a", "d", "s", "m", None, 0.95, "x")["status"] == "not run"


def test_a_changed_file_is_caught_and_never_silently_registered_again(tmp_path):
    f = tmp_path / "x.csv"
    f.write_text("a", encoding="utf-8")
    entry = {"source": "s", "licence": "CC0", "path": "x.csv", "coverage": {"n": 1}}
    m: dict = {"datasets": {}}
    assert register_new(m, {"x": entry}, fresh=set(), base_dir=tmp_path) == ["x"]
    f.write_text("tampered", encoding="utf-8")
    assert register_new(m, {"x": entry}, fresh=set(), base_dir=tmp_path) == []
    assert verify_manifest(m, tmp_path) == ["x: SHA-256 mismatch"]
    assert register_new(m, {"x": entry}, fresh={"x.csv"}, base_dir=tmp_path) == ["x"]
    assert verify_manifest(m, tmp_path) == []
