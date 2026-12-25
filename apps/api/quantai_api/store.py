"""Read-only, fail-closed access to the precomputed public demo bundle.

No training or raw market-data access happens in the API request path.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import re
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd
from pydantic import ValidationError

from quantai_api.schemas import RunRequest

RUN_ID_RE = re.compile(r"[a-z0-9][a-z0-9_-]{1,80}")
SET_RE = re.compile(r"[a-z0-9][a-z0-9_]{1,40}")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
MAX_JSON_BYTES = 8 * 1024 * 1024
MAX_RETURN_ROWS = 10_000
MAX_RETURN_ASSETS = 64
PERIODS_PER_YEAR = {"equity_sectors": 252.0, "multi_asset": 252.0, "crypto_majors": 365.0}
# Canonical JSON digests pin these new research endpoints to the three
# checked-in synthetic panels. Updating a panel requires explicit admission.
SYNTHETIC_PANEL_SHA256 = {
    "crypto_majors": "5cdd34dfcde2f4b849daf55bd1ee4dce586a1ed037765cb932b068996d1fbab5",
    "equity_sectors": "8c183646a355b376daa0cc4d2bcd542cbab034d908bcc3fa1927a5b604b96d50",
    "multi_asset": "564481143b12b9bb4f679714f36586cac2d1516d7208558f072e27c40c04298e",
}
CONFIG_FIELDS = ("universe", "model", "splitter", "cost_bps", "seed")
REPO_ROOT = Path(__file__).resolve().parents[3]


class StoreDataError(RuntimeError):
    """A public artifact is missing, invalid, or unsafe to serve."""


def web_data_dir() -> Path:
    """An explicit override is authoritative; otherwise use the discoverable bundle."""
    env = os.environ.get("QUANTAI_WEB_DATA_DIR", "").strip()
    if env:
        return Path(env)
    candidates = [
        REPO_ROOT / "artifacts" / "public" / "web",
        REPO_ROOT / "apps" / "web" / "public" / "data",
        Path.cwd() / "data" / "web",
    ]
    return next((p for p in candidates if (p / "index.json").is_file()), candidates[0])


def _pairs(pairs: list[tuple[str, Any]]) -> dict:
    out = {}
    for key, value in pairs:
        if key in out:
            raise StoreDataError("duplicate JSON key")
        out[key] = value
    return out


def _finite_float(value: str) -> float:
    out = float(value)
    if not math.isfinite(out):
        raise StoreDataError("non-finite JSON number")
    return out


def _invalid_number(value: str) -> Any:
    raise StoreDataError("invalid JSON number")


def _object(value: Any) -> dict:
    if not isinstance(value, dict):
        raise StoreDataError("artifact must be a JSON object")
    return value


def _is_number(value: Any) -> bool:
    if type(value) is int:
        # Converting hostile very large integers to float may overflow.
        try:
            return math.isfinite(float(value))
        except OverflowError:
            return False
    return type(value) is float and math.isfinite(value)


def _run_key(cfg: Any) -> tuple:
    cfg = _object(cfg)
    try:
        req = RunRequest.model_validate({k: cfg[k] for k in CONFIG_FIELDS})
    except (KeyError, ValidationError) as exc:
        raise StoreDataError("invalid run configuration") from exc
    return tuple(getattr(req, k) for k in CONFIG_FIELDS)


class WebStore:
    def __init__(self, base_dir: str | Path | None = None) -> None:
        try:
            self.base = (Path(base_dir) if base_dir is not None else web_data_dir()).resolve()
        except (OSError, RuntimeError) as exc:
            raise StoreDataError("public data directory is unavailable") from exc

    def _cached(self, relative: str) -> Any:
        try:
            p = (self.base / relative).resolve()
            if not p.is_relative_to(self.base):
                raise StoreDataError("artifact path leaves public data directory")
            if not p.exists():
                return None
            if not p.is_file():
                raise StoreDataError("artifact is not a file")
            st = p.stat()
            if st.st_size > MAX_JSON_BYTES:
                raise StoreDataError("artifact exceeds size limit")
            # Callers must not be able to poison an in-process cached snapshot.
            return copy.deepcopy(_read_cached(str(p), st.st_mtime_ns, st.st_size, st.st_ino))
        except (OSError, RuntimeError) as exc:
            if isinstance(exc, StoreDataError):
                raise
            raise StoreDataError("artifact cannot be read") from exc

    def index(self) -> dict:
        value = self._cached("index.json")
        if value is None:
            raise StoreDataError("public demo index is missing")
        idx = _object(value)
        runs = idx.get("runs")
        proto = idx.get("protocol")
        if not isinstance(runs, list) or not isinstance(proto, dict):
            raise StoreDataError("invalid run catalogue")
        trials = proto.get("trials_logged", 0)
        if type(trials) is not int or trials < 0:
            raise StoreDataError("invalid trial count")
        declared = idx.get("n_runs", len(runs))
        if type(declared) is not int or declared != len(runs):
            raise StoreDataError("run count mismatch")
        keys: set[tuple] = set()
        ids: set[str] = set()
        for row in runs:
            row = _object(row)
            run_id = row.get("run_id")
            if not isinstance(run_id, str) or not RUN_ID_RE.fullmatch(run_id):
                raise StoreDataError("invalid run identifier")
            key = _run_key(row.get("config", row))
            if run_id in ids or key in keys:
                raise StoreDataError("duplicate run identity or configuration")
            ids.add(run_id)
            keys.add(key)
        return idx

    def runs_index(self) -> list[dict]:
        return self.index()["runs"]

    def _run(self, row: dict) -> dict:
        run_id = row["run_id"]
        payload = self._cached(f"runs/{run_id}.json")
        if payload is None:
            raise StoreDataError("catalogued run artifact is missing")
        payload = _object(payload)
        if payload.get("run_id") != run_id:
            raise StoreDataError("run identity mismatch")
        _object(payload.get("metrics"))
        config = _object(payload.get("config"))
        # Older clients/fixtures may use minimal run payloads; any supplied
        # config field must agree exactly with the catalogue configuration.
        expected = dict(zip(CONFIG_FIELDS, _run_key(row.get("config", row)), strict=True))
        merged = expected | {k: config[k] for k in CONFIG_FIELDS if k in config}
        if _run_key(merged) != _run_key(expected):
            raise StoreDataError("run configuration mismatch")
        return payload

    def get_run(self, run_id: str) -> dict | None:
        if not RUN_ID_RE.fullmatch(run_id):
            return None
        for row in self.runs_index():
            if row["run_id"] == run_id:
                return self._run(row)
        return None

    def find_run(self, universe: str, model: str, splitter: str, cost_bps: int, seed: int) -> str | None:
        wanted = (universe, model, splitter, cost_bps, seed)
        for row in self.runs_index():
            if _run_key(row.get("config", row)) == wanted:
                self._run(row)  # never return a dangling or mismatched ID
                return row["run_id"]
        return None

    def _optional(self, relative: str) -> dict | None:
        value = self._cached(relative)
        return None if value is None else _object(value)

    def btcx_metrics(self) -> dict | None:
        return self._optional("btcx_metrics.json")

    def readings(self) -> dict | None:
        return self._optional("readings.json")

    def hypotheses(self) -> dict | None:
        return self._optional("hypotheses.json")

    def manifest_summary(self) -> dict | None:
        return self._optional("manifest_summary.json")

    def returns_set(self, name: str) -> pd.DataFrame | None:
        if not SET_RE.fullmatch(name) or name not in PERIODS_PER_YEAR:
            return None
        raw = self._optional(f"returns/{name}.json")
        if raw is None:
            return None
        return self._validate_returns(name, raw)

    def synthetic_panel(self, name: str) -> tuple[pd.DataFrame, str] | None:
        expected = SYNTHETIC_PANEL_SHA256.get(name)
        if expected is None:
            return None
        raw = self._optional(f"returns/{name}.json")
        if raw is None:
            return None
        canonical = json.dumps(raw, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        if digest != expected:
            raise StoreDataError("research panel is not an approved synthetic snapshot")
        return self._validate_returns(name, raw), digest

    def _validate_returns(self, name: str, raw: dict) -> pd.DataFrame:
        assets = raw.get("assets")
        dates = raw.get("dates")
        values = raw.get("returns")
        ppy = raw.get("periods_per_year")
        if raw.get("id") != name or not _is_number(ppy) or ppy != PERIODS_PER_YEAR[name]:
            raise StoreDataError("returns-set identity or annualisation mismatch")
        if (
            not isinstance(assets, list)
            or not 1 <= len(assets) <= MAX_RETURN_ASSETS
            or not all(isinstance(a, str) and a.strip() for a in assets)
            or len(set(assets)) != len(assets)
            or not isinstance(dates, list)
            or not 2 <= len(dates) <= MAX_RETURN_ROWS
            or not isinstance(values, dict)
            or set(values) != set(assets)
        ):
            raise StoreDataError("invalid returns-set shape")
        try:
            if not all(isinstance(d, str) and DATE_RE.fullmatch(d) for d in dates):
                raise ValueError("not an ISO day")
            days = [date.fromisoformat(d) for d in dates]
            if any(right <= left for left, right in zip(days, days[1:])):
                raise ValueError("non-increasing date")
            timestamps = pd.to_datetime(dates, format="%Y-%m-%d", errors="raise")
        except (ValueError, OverflowError) as exc:
            raise StoreDataError("invalid returns-set dates") from exc
        for asset in assets:
            col = values[asset]
            if not isinstance(col, list) or len(col) != len(dates) or not all(_is_number(x) for x in col):
                raise StoreDataError("invalid or missing returns observation")
        if any(raw[k] != expected for k, expected in (
            ("n_obs", len(dates)), ("start", dates[0]), ("end", dates[-1])
        ) if k in raw):
            raise StoreDataError("returns-set metadata mismatch")
        return pd.DataFrame({a: values[a] for a in assets}, index=timestamps, dtype=float)

    def returns_sets(self) -> list[str]:
        d = self.base / "returns"
        if not d.is_dir() or not d.resolve().is_relative_to(self.base):
            return []
        return sorted(p.stem for p in d.glob("*.json") if SET_RE.fullmatch(p.stem) and p.stem in PERIODS_PER_YEAR)


@lru_cache(maxsize=512)
def _read_cached(path: str, _mtime: int, size: int, _inode: int) -> Any:
    try:
        with open(path, "rb") as fh:
            data = fh.read(MAX_JSON_BYTES + 1)
        if len(data) > MAX_JSON_BYTES or len(data) != size:
            raise StoreDataError("artifact changed during read or exceeds limit")
        return json.loads(
            data.decode("utf-8"),
            object_pairs_hook=_pairs,
            parse_constant=_invalid_number,
            parse_float=_finite_float,
        )
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        raise StoreDataError("invalid artifact JSON") from exc


def default_store() -> WebStore:
    return WebStore()
