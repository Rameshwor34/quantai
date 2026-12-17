"""Append-only, hash-chained trial log.

Every configuration tried is appended here. DSR and SPA count every trial. Lines are
never edited or deleted; each record stores the hash of the previous record.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from quantai.config import TRIALS_PATH


def _canonical(payload: dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


class TrialLog:
    GENESIS = "0" * 64

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else TRIALS_PATH

    def records(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        out: list[dict[str, Any]] = []
        with open(self.path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    out.append(json.loads(line))
        return out

    def count(self) -> int:
        return len(self.records())

    def _last(self) -> dict[str, Any] | None:
        recs = self.records()
        return recs[-1] if recs else None

    def append(
        self,
        config: dict[str, Any],
        metrics: dict[str, Any] | None = None,
        *,
        run_id: str | None = None,
        note: str = "",
    ) -> dict[str, Any]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        last = self._last()
        seq = 0 if last is None else int(last["seq"]) + 1
        prev_hash = self.GENESIS if last is None else str(last["hash"])
        body = {
            "seq": seq,
            "ts": datetime.now(UTC).isoformat(timespec="seconds"),
            "run_id": run_id or f"trial-{seq:05d}",
            "config": config,
            "metrics": metrics or {},
            "note": note,
            "prev_hash": prev_hash,
        }
        digest = hashlib.sha256(_canonical(body).encode("utf-8")).hexdigest()
        record = {**body, "hash": digest}
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, sort_keys=True, ensure_ascii=True) + "\n")
        return record

    def verify(self) -> tuple[bool, str]:
        recs = self.records()
        prev = self.GENESIS
        for i, rec in enumerate(recs):
            if int(rec.get("seq", -1)) != i:
                return False, f"sequence break at record {i}"
            if rec.get("prev_hash") != prev:
                return False, f"prev_hash mismatch at record {i}"
            body = {k: v for k, v in rec.items() if k != "hash"}
            digest = hashlib.sha256(_canonical(body).encode("utf-8")).hexdigest()
            if digest != rec.get("hash"):
                return False, f"hash mismatch at record {i}"
            prev = str(rec["hash"])
        return True, f"ok ({len(recs)} records)"

    def trial_srs(self) -> list[float]:
        out: list[float] = []
        for rec in self.records():
            sr = (rec.get("metrics") or {}).get("sharpe_per_period")
            if sr is not None and isinstance(sr, (int, float)):
                out.append(float(sr))
        return out
