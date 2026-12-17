"""Read-only store for public web data (precomputed runs, BTC-X metrics, returns sets).

The public demo serves precomputed runs only: the API never trains a model. Data files are
public-safe JSON (synthetic / aggregate) written by scripts/export_web_data.py.
"""

from __future__ import annotations

import json
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

RUN_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,80}$")
SET_RE = re.compile(r"^[a-z0-9][a-z0-9_]{1,40}$")

REPO_ROOT = Path(__file__).resolve().parents[3]


def web_data_dir() -> Path:
    """Locate the public web data directory (env override, repo artifacts, or bundled copy)."""
    env = os.environ.get("QUANTAI_WEB_DATA_DIR", "").strip()
    candidates: list[Path] = []
    if env:
        candidates.append(Path(env))
    candidates.extend(
        [
            REPO_ROOT / "artifacts" / "public" / "web",
            REPO_ROOT / "apps" / "web" / "public" / "data",
            Path.cwd() / "data" / "web",
        ]
    )
    for c in candidates:
        if (c / "index.json").exists():
            return c
    for c in candidates:
        if c.exists():
            return c
    return candidates[0]


class WebStore:
    def __init__(self, base_dir: str | Path | None = None) -> None:
        self.base = Path(base_dir) if base_dir is not None else web_data_dir()

    # ---- generic json ----
    def _read(self, relative: str) -> Any:
        p = self.base / relative
        if not p.exists():
            return None
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)

    def _cached(self, relative: str) -> Any:
        p = self.base / relative
        if not p.exists():
            return None
        return _read_cached(str(p), p.stat().st_mtime_ns)

    # ---- public methods ----
    def index(self) -> dict:
        return self._cached("index.json") or {"runs": [], "markets": {}, "protocol": {}}

    def runs_index(self) -> list[dict]:
        return list(self.index().get("runs", []))

    def get_run(self, run_id: str) -> dict | None:
        if not RUN_ID_RE.match(run_id):
            return None
        return self._cached(f"runs/{run_id}.json")

    def find_run(self, universe: str, model: str, splitter: str, cost_bps: int, seed: int) -> str | None:
        for row in self.runs_index():
            cfg = row.get("config", row)
            if (
                cfg.get("universe") == universe
                and cfg.get("model") == model
                and cfg.get("splitter") == splitter
                and int(cfg.get("cost_bps", -1)) == int(cost_bps)
                and int(cfg.get("seed", -1)) == int(seed)
            ):
                return str(row["run_id"])
        return None

    def btcx_metrics(self) -> dict | None:
        return self._cached("btcx_metrics.json")

    def readings(self) -> dict | None:
        return self._cached("readings.json")

    def hypotheses(self) -> dict | None:
        return self._cached("hypotheses.json")

    def returns_set(self, name: str) -> pd.DataFrame | None:
        if not SET_RE.match(name):
            return None
        raw = self._cached(f"returns/{name}.json")
        if not raw:
            return None
        frame = pd.DataFrame(raw["returns"], index=pd.to_datetime(raw["dates"]))
        frame = frame[[str(c) for c in raw["assets"]]]
        return frame.astype(float)

    def returns_sets(self) -> list[str]:
        d = self.base / "returns"
        if not d.exists():
            return []
        return sorted(p.stem for p in d.glob("*.json"))


@lru_cache(maxsize=512)
def _read_cached(path: str, _mtime: int) -> Any:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def default_store() -> WebStore:
    return WebStore()
