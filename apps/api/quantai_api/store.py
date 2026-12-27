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
import stat
import sys
import threading
from collections import OrderedDict
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
from pydantic import ValidationError

from quantai.chart_contract import validate_gap_aware_chart
from quantai_api.schemas import RunRequest

RUN_ID_RE = re.compile(r"[a-z0-9][a-z0-9_-]{1,80}")
SET_RE = re.compile(r"[a-z0-9][a-z0-9_]{1,40}")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
MAX_JSON_BYTES = 8 * 1024 * 1024
MAX_ARTIFACT_DEPTH = 64
MAX_ARTIFACT_NODES = 1_000_000
MAX_ARTIFACT_STRING = 65_536
MAX_CACHE_ENTRIES = 128
MAX_CACHE_SOURCE_BYTES = 32 * 1024 * 1024
MAX_CACHE_OBJECT_BYTES = 64 * 1024 * 1024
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
RUN_METRICS = ("net_sharpe", "gross_sharpe", "cagr", "annual_volatility", "max_drawdown",
               "var_95", "cvar_95", "avg_turnover", "total_cost", "benchmark_sharpe",
               "hit_rate", "total_return", "sharpe_per_period", "n_obs")
_MAX_READ_SET = 8
_READ_SET = ContextVar("quantai_read_set", default=None)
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


def _validate_metrics(metrics: dict) -> None:
    for key in RUN_METRICS:
        if key not in metrics or metrics[key] is None:
            continue
        value = metrics[key]
        if not _is_number(value):
            raise StoreDataError("invalid run metric")
        if key == "n_obs" and (type(value) is not int or value <= 0):
            raise StoreDataError("invalid run observation count")
        if key in ("max_drawdown", "hit_rate") and not 0 <= value <= 1:
            raise StoreDataError("invalid bounded run metric")
        if key in ("annual_volatility", "avg_turnover", "total_cost") and value < 0:
            raise StoreDataError("invalid nonnegative run metric")


def _validate_probability(value) -> None:
    if value is not None and (not _is_number(value) or not 0 <= value <= 1):
        raise StoreDataError("invalid DSR probability")


def _validate_series(series, names, *, drawdown=False):
    series = _object(series)
    days = series.get("dates")
    if not isinstance(days, list) or not 1 <= len(days) <= MAX_RETURN_ROWS:
        raise StoreDataError("invalid run display dates")
    try:
        if not all(isinstance(day, str) and DATE_RE.fullmatch(day) for day in days):
            raise ValueError
        parsed = [date.fromisoformat(day) for day in days]
        if any(b <= a for a, b in zip(parsed, parsed[1:])):
            raise ValueError
    except ValueError as exc:
        raise StoreDataError("invalid run display dates") from exc
    for name in names:
        values = series.get(name)
        if (not isinstance(values, list) or len(values) != len(days) or not all(
                _is_number(x) and (-1 <= x <= 0 if drawdown else x >= 0) for x in values)):
            raise StoreDataError("invalid run display series")
    return days


def _validate_run_evidence(row, payload):
    metrics = _object(payload["metrics"])
    _validate_metrics(metrics)
    for key in RUN_METRICS:
        if key in row and key in metrics and row[key] != metrics[key]:
            raise StoreDataError("run metric disagrees with catalogue")
    counts = [metrics["n_obs"]] if metrics.get("n_obs") is not None else []
    if "dsr" in payload:
        dsr = _object(payload["dsr"])
        if "dsr" in dsr:
            _validate_probability(dsr["dsr"])
            if "dsr" in row and row["dsr"] != dsr["dsr"]:
                raise StoreDataError("DSR disagrees with catalogue")
        if "pass" in dsr:
            if type(dsr["pass"]) is not bool or ("dsr_pass" in row and row["dsr_pass"] != dsr["pass"]):
                raise StoreDataError("DSR verdict disagrees with catalogue")
        if "n_obs" in dsr:
            counts.append(dsr["n_obs"])
    days = None
    if "chart_path" in payload:
        try:
            validate_gap_aware_chart(payload)
        except ValueError as exc:
            raise StoreDataError("invalid gap-aware chart evidence") from exc
        days = payload["equity"]["dates"]
    else:
        if "equity" in payload:
            days = _validate_series(payload["equity"], ("gross", "net", "benchmark"))
        if "drawdown" in payload:
            dd_days = _validate_series(payload["drawdown"], ("net",), drawdown=True)
            if days is not None and days != dd_days:
                raise StoreDataError("run display date grids disagree")
    if "meta" in payload:
        meta = _object(payload["meta"])
        if "n_days" in meta:
            counts.append(meta["n_days"])
        if days is not None:
            for key, expected in (("eval_start", days[0]), ("eval_end", days[-1])):
                if key in meta and meta[key] != expected:
                    raise StoreDataError("run display calendar disagrees with metadata")
        if "periods_per_year" in meta and (not _is_number(meta["periods_per_year"]) or meta["periods_per_year"] <= 0):
            raise StoreDataError("invalid run annualisation")
    if any(type(count) is not int or count <= 0 or (days is not None and count < len(days)) for count in counts):
        raise StoreDataError("invalid run observation count")
    if counts and any(count != counts[0] for count in counts):
        raise StoreDataError("run observation counts disagree")


def _run_key(cfg: Any) -> tuple:
    cfg = _object(cfg)
    try:
        req = RunRequest.model_validate({k: cfg[k] for k in CONFIG_FIELDS})
    except (KeyError, ValidationError) as exc:
        raise StoreDataError("invalid run configuration") from exc
    return tuple(getattr(req, k) for k in CONFIG_FIELDS)


def _integer(token: str) -> int:
    if len(token.lstrip("-")) > 128:
        raise StoreDataError("artifact integer exceeds limit")
    return int(token)


def _structure_weight(value: Any) -> int:
    """Bound structure before clone; estimate retained Python object bytes conservatively.

    Repeated immutable references count repeatedly; not an exact process RSS limit.
    """
    def check_string(text):
        if len(text) > MAX_ARTIFACT_STRING or any(0xD800 <= ord(char) <= 0xDFFF for char in text):
            raise StoreDataError("invalid or oversized artifact string")

    count = weight = 0
    stack = [(value, 0)]
    while stack:
        node, depth = stack.pop()
        count += 1
        if count > MAX_ARTIFACT_NODES or depth > MAX_ARTIFACT_DEPTH:
            raise StoreDataError("artifact JSON structure exceeds limit")
        weight += sys.getsizeof(node)
        if isinstance(node, dict):
            if count + len(stack) + 2*len(node) > MAX_ARTIFACT_NODES:
                raise StoreDataError("artifact JSON structure exceeds limit")
            for key, item in node.items():
                check_string(key)
                weight += sys.getsizeof(key)
                count += 1
                stack.append((item, depth + 1))
        elif isinstance(node, list):
            if count + len(stack) + len(node) > MAX_ARTIFACT_NODES:
                raise StoreDataError("artifact JSON structure exceeds limit")
            stack.extend((item, depth + 1) for item in node)
        elif isinstance(node, str):
            check_string(node)
        if count > MAX_ARTIFACT_NODES:
            raise StoreDataError("artifact JSON structure exceeds limit")
    return weight


_CACHE = OrderedDict()
_CACHE_LOCK = threading.Lock()
_CACHE_SOURCE_BYTES = 0
_CACHE_OBJECT_BYTES = 0


def _parse_artifact(data: bytes) -> Any:
    global _CACHE_SOURCE_BYTES, _CACHE_OBJECT_BYTES
    key = (hashlib.sha256(data).digest(), len(data))
    with _CACHE_LOCK:
        # Exact bytes were freshly read before this lookup; metadata cannot
        # revive stale content. No raw bytes or filesystem paths are retained.
        hit = _CACHE.get(key)
        if hit is not None:
            _CACHE.move_to_end(key)
            return copy.deepcopy(hit[0])
        try:
            value = json.loads(data.decode("utf-8"), object_pairs_hook=_pairs,
                               parse_constant=_invalid_number, parse_float=_finite_float, parse_int=_integer)
            weight = _structure_weight(value)
        except (UnicodeError, ValueError, RecursionError) as exc:
            raise StoreDataError("invalid artifact JSON") from exc
        if (len(data) <= MAX_CACHE_SOURCE_BYTES and weight <= MAX_CACHE_OBJECT_BYTES
                and MAX_CACHE_ENTRIES > 0):
            while _CACHE and (len(_CACHE) >= MAX_CACHE_ENTRIES
                              or _CACHE_SOURCE_BYTES + len(data) > MAX_CACHE_SOURCE_BYTES
                              or _CACHE_OBJECT_BYTES + weight > MAX_CACHE_OBJECT_BYTES):
                _, (_, source_bytes, object_bytes) = _CACHE.popitem(last=False)
                _CACHE_SOURCE_BYTES -= source_bytes
                _CACHE_OBJECT_BYTES -= object_bytes
            _CACHE[key] = (value, len(data), weight)
            _CACHE_SOURCE_BYTES += len(data)
            _CACHE_OBJECT_BYTES += weight
        return copy.deepcopy(value)


def _file_identity(st, *, cross_source=False):
    basic = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)
    # Windows lstat and fstat can report different ctime semantics for the
    # same file. Compare ctime only within the same source on Windows.
    return basic if cross_source and os.name == "nt" else (*basic, st.st_ctime_ns)


def _is_link(st):
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0)
                                            & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))


class WebStore:
    def __init__(self, base_dir: str | Path | None = None) -> None:
        try:
            self.base = (Path(base_dir) if base_dir is not None else web_data_dir()).resolve()
        except (OSError, RuntimeError) as exc:
            raise StoreDataError("public data directory is unavailable") from exc

    def _checked_path(self, relative: str, *, directory=False):
        # Only internal relative paths, no symbolic links or reparse components.
        # Descriptor/path rechecks reduce races; not an OS sandbox against
        # an actively hostile writer with control over the directory tree.
        rel = Path(relative)
        if (not rel.parts or rel.is_absolute() or rel.drive or "\\" in relative or ":" in relative
                or any(part in ("..", ".") for part in rel.parts)):
            raise StoreDataError("artifact path leaves public data directory")
        path = self.base
        for i, part in enumerate(rel.parts):
            path = path / part
            try:
                entry = path.lstat()
            except FileNotFoundError:
                return None
            if _is_link(entry):
                raise StoreDataError("artifact link or reparse point is unsupported")
            is_directory = i < len(rel.parts)-1 or directory
            if not (stat.S_ISDIR(entry.st_mode) if is_directory else stat.S_ISREG(entry.st_mode)):
                raise StoreDataError("artifact is not a regular file or directory")
        if not path.resolve().is_relative_to(self.base):
            raise StoreDataError("artifact path leaves public data directory")
        return path, entry

    def _read_bytes(self, relative: str) -> bytes | None:
        try:
            checked = self._checked_path(relative)
            if checked is None:
                return None
            path, initial = checked
            if initial.st_size > MAX_JSON_BYTES:
                raise StoreDataError("artifact exceeds size limit")
            flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
            fd = os.open(path, flags)
            with os.fdopen(fd, "rb") as file:
                before = os.fstat(file.fileno())
                if not stat.S_ISREG(before.st_mode) or _file_identity(initial, cross_source=True) != _file_identity(before, cross_source=True):
                    raise StoreDataError("artifact changed before read")
                data = file.read(MAX_JSON_BYTES + 1)
                after = os.fstat(file.fileno())
                current = self._checked_path(relative)
                if (len(data) > MAX_JSON_BYTES or len(data) != before.st_size
                        or _file_identity(before) != _file_identity(after) or current is None
                        or _file_identity(initial) != _file_identity(current[1])
                        or _file_identity(after, cross_source=True) != _file_identity(current[1], cross_source=True)):
                    raise StoreDataError("artifact changed during read or exceeds limit")
            return data
        except (OSError, RuntimeError) as exc:
            if isinstance(exc, StoreDataError):
                raise
            raise StoreDataError("artifact cannot be read") from exc

    def _cached(self, relative: str) -> Any:
        data = self._read_bytes(relative)
        active = _READ_SET.get()
        if active is not None and active[0] is self:
            seen = active[1]
            digest = None if data is None else hashlib.sha256(data).digest()
            if relative in seen and seen[relative] != digest:
                raise StoreDataError("artifact generation changed within read set")
            if relative not in seen and len(seen) >= _MAX_READ_SET:
                raise StoreDataError("artifact read set exceeds limit")
            seen[relative] = digest
        return None if data is None else _parse_artifact(data)

    @contextmanager
    def coherent_read(self):
        # Context-local optimistic validation, no global file lock or claim
        # of true atomicity/ABA detection against concurrent external writers.
        active = _READ_SET.get()
        if active is not None and active[0] is self:
            yield
            return
        seen = {}
        token = _READ_SET.set((self, seen))
        try:
            yield
            for relative, digest in seen.items():
                current = self._read_bytes(relative)
                if (None if current is None else hashlib.sha256(current).digest()) != digest:
                    raise StoreDataError("artifact generation changed before response")
        finally:
            _READ_SET.reset(token)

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
            _validate_metrics(row)
            if "dsr" in row:
                _validate_probability(row["dsr"])
            if "dsr_pass" in row and type(row["dsr_pass"]) is not bool:
                raise StoreDataError("invalid catalogue DSR verdict")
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
        _validate_run_evidence(row, payload)
        return payload

    def get_runs(self, *run_ids: str) -> tuple[dict | None, ...]:
        if not 1 <= len(run_ids) <= 2:
            raise StoreDataError("invalid run selection size")
        with self.coherent_read():
            if not any(RUN_ID_RE.fullmatch(run_id) for run_id in run_ids):
                return (None,) * len(run_ids)
            rows = {row["run_id"]: row for row in self.runs_index()}
            loaded = {}
            for run_id in run_ids:
                if run_id not in loaded:
                    loaded[run_id] = self._run(rows[run_id]) if RUN_ID_RE.fullmatch(run_id) and run_id in rows else None
            return tuple(copy.deepcopy(loaded[run_id]) for run_id in run_ids)

    def get_run(self, run_id: str) -> dict | None:
        return self.get_runs(run_id)[0]

    def find_run(self, universe: str, model: str, splitter: str, cost_bps: int, seed: int) -> str | None:
        wanted = (universe, model, splitter, cost_bps, seed)
        with self.coherent_read():
            for row in self.runs_index():
                if _run_key(row.get("config", row)) == wanted:
                    self._run(row)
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

    def _validate_risk_descriptor(self, name: str, frame: pd.DataFrame) -> None:
        # Older standalone fixtures may lack a catalogue/risk section. If
        # descriptors are published, they must match the selected panel.
        index = self._optional("index.json")
        if index is None or "risk" not in index:
            return
        risk = _object(index["risk"])
        descriptors = risk.get("sets")
        if not isinstance(descriptors, list) or not all(isinstance(row, dict) for row in descriptors):
            raise StoreDataError("invalid published risk descriptors")
        matches = [row for row in descriptors if row.get("id") == name]
        if len(matches) != 1:
            raise StoreDataError("missing or duplicate published risk descriptor")
        expected = {"assets": list(frame.columns), "start": frame.index[0].date().isoformat(),
                    "end": frame.index[-1].date().isoformat(), "n_obs": len(frame),
                    "periods_per_year": PERIODS_PER_YEAR[name]}
        descriptor = matches[0]
        if any(descriptor.get(key) != value for key, value in expected.items()) or type(descriptor.get("n_obs")) is not int:
            raise StoreDataError("published risk descriptor disagrees with returns panel")

    def returns_set(self, name: str) -> pd.DataFrame | None:
        if not SET_RE.fullmatch(name) or name not in PERIODS_PER_YEAR:
            return None
        with self.coherent_read():
            raw = self._optional(f"returns/{name}.json")
            if raw is None:
                return None
            frame = self._validate_returns(name, raw)
            self._validate_risk_descriptor(name, frame)
            return frame

    def synthetic_panel(self, name: str) -> tuple[pd.DataFrame, str] | None:
        expected = SYNTHETIC_PANEL_SHA256.get(name)
        if expected is None:
            return None
        with self.coherent_read():
            raw = self._optional(f"returns/{name}.json")
            if raw is None:
                return None
            canonical = json.dumps(raw, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
            digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            if digest != expected:
                raise StoreDataError("research panel is not an approved synthetic snapshot")
            frame = self._validate_returns(name, raw)
            self._validate_risk_descriptor(name, frame)
            return frame, digest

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
        try:
            if self._checked_path("returns", directory=True) is None:
                return []
            return sorted(name for name in PERIODS_PER_YEAR if
                          self._checked_path(f"returns/{name}.json") is not None)
        except OSError as exc:
            raise StoreDataError("returns directory cannot be read") from exc


def default_store() -> WebStore:
    return WebStore()
