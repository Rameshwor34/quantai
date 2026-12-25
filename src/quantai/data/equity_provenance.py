"""Local, auditable lineage for the equity panel; no claim of independent data authenticity."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.data.audit import schema_check
from quantai.data.equities import MIN_OVERLAP, MIN_RETURN_CORR, Choice, member_days, neutralise_conflicts
from quantai.data.manifest import sha256_file

KEYS = ["date", "ticker"]


def membership_window(history, start, end, declared_known_through=None):
    """Effective snapshot coverage; explicit later cutoff is a caller assertion, not a publication proof."""
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    last = history["date"].max()
    through = pd.Timestamp(declared_known_through) if declared_known_through is not None else last
    if any(pd.isna(t) or t.tz is not None or t != t.normalize() for t in (start, end, through)):
        raise ValueError("membership window requires calendar dates")
    if start > end or start < history["date"].min() or end > through:
        raise ValueError("requested window outside known membership coverage")
    return {"start": start.date().isoformat(), "end": end.date().isoformat(),
            "last_effective_snapshot": last.date().isoformat(),
            "membership_known_through": through.date().isoformat(),
            "known_through_basis": "caller_declared" if declared_known_through is not None else "last_effective_snapshot",
            "historical_publication_latency_verified": False}


def yahoo_adjusted_frame(result: dict, start, end) -> pd.DataFrame:
    """Parse provider-supplied adjusted bars; never substitute unadjusted close silently."""
    indicators = result["indicators"]
    adjusted = indicators.get("adjclose") or []
    if not adjusted or adjusted[0].get("adjclose") is None:
        raise ValueError("Yahoo response lacks adjusted close; no raw close substitution")
    dates = pd.to_datetime(result["timestamp"], unit="s", utc=True).tz_convert(result["meta"]["exchangeTimezoneName"])
    local = dates.tz_localize(None).normalize()
    f = pd.DataFrame({"date": local, "close": adjusted[0]["adjclose"], "volume": indicators["quote"][0]["volume"]})
    f = f[f["date"].between(pd.Timestamp(start), pd.Timestamp(end))]
    # Null close or volume is an unavailable observation, not an observed zero volume.
    f = f.dropna(subset=["close", "volume"]).sort_values("date").reset_index(drop=True)
    if f.empty:
        raise ValueError("Yahoo adjusted response has no complete in-window observations")
    check = schema_check(f.assign(ticker="provider"))
    if not check["passed"]:
        raise ValueError(f"invalid Yahoo adjusted bars: {check['issues']}")
    f["price_basis"] = "provider_adjusted_close"
    f["exchange_timezone"] = result["meta"]["exchangeTimezoneName"]
    return f


def selected_lineage(ticker: str, symbol: str, primary, secondary, decision: Choice, spans):
    """Canonical selected rows plus separately retained source and sensitivity lineage."""
    pick = {"primary": primary, "secondary": secondary}.get(decision.source)
    if pick is None or pick.empty:
        return None, []
    pick = pick.copy().sort_values("date").reset_index(drop=True)
    pick["ticker"] = ticker
    pick["vendor"] = "yahoo" if decision.source == "primary" else "kaggle"
    if "source_symbol" not in pick:
        pick["source_symbol"] = symbol if decision.source == "primary" else ticker.lower().replace(".", "-")
    if "source_close" not in pick:
        pick["source_close"] = pick["close"]
    if "price_basis" not in pick:
        pick["price_basis"] = "legacy_cache_basis_unverified" if decision.source == "primary" else "archive_adjustment_claim_unverified"
    pick["price_basis"] = pick["price_basis"].fillna("legacy_cache_basis_unverified")
    if "exchange_timezone" not in pick:
        pick["exchange_timezone"] = "unknown"
    pick["exchange_timezone"] = pick["exchange_timezone"].fillna("unknown")
    pick["source_id"] = pick["vendor"] + ":" + pick["source_symbol"]
    for flag in ("identity_seam", "seam_return_assumed"):
        if flag not in pick:
            pick[flag] = False
    pick["vendor_conflict_assumed"] = False
    pick["vendor_conflict_return"] = np.nan
    pick["other_vendor_return"] = np.nan
    pick["member_on_date"] = member_days(pd.DatetimeIndex(pick["date"]), spans)
    conflicts = []
    if decision.source == "primary" and secondary is not None and decision.overlap >= MIN_OVERLAP and decision.corr is not None and decision.corr >= MIN_RETURN_CORR:
        dates = pd.DatetimeIndex(pick["date"])
        eligible = np.zeros(len(pick), dtype=bool)
        for span in spans:
            inside = member_days(dates, [span])
            eligible[1:] |= inside[1:] & inside[:-1]
        eligible &= ~pick["identity_seam"].to_numpy(dtype=bool)
        fixed, conflicts = neutralise_conflicts(pick.set_index("date")["close"], secondary.sort_values("date").set_index("date")["close"],
                                               eligible_endpoints=dates[eligible])
        pick["close"] = fixed.to_numpy()
        for conflict in conflicts:
            at = pick["date"].eq(pd.Timestamp(conflict["date"]))
            pick.loc[at, "vendor_conflict_assumed"] = True
            pick.loc[at, "vendor_conflict_return"] = conflict["return_kept"]
            pick.loc[at, "other_vendor_return"] = conflict["return_other"]
    return pick, [{"ticker": ticker, **record} for record in conflicts]


def validate_lineage(panel: pd.DataFrame, provenance: pd.DataFrame) -> dict:
    """Ensure one-to-one canonical price correspondence before writing any output."""
    for frame in (panel, provenance):
        if frame.duplicated(KEYS).any():
            raise ValueError("duplicate canonical provenance keys")
    if not panel[KEYS].reset_index(drop=True).equals(provenance[KEYS].reset_index(drop=True)):
        raise ValueError("canonical panel and provenance keys must match in order")
    if not np.array_equal(panel["close"], provenance["close"]):
        raise ValueError("canonical closes must match provenance result")
    if "volume" in panel and ("volume" not in provenance or not np.array_equal(panel["volume"], provenance["volume"])):
        raise ValueError("canonical volumes must match provenance result")
    if (provenance["identity_seam"] != provenance["seam_return_assumed"]).any():
        raise ValueError("identity seam assumption flags are inconsistent")
    if (provenance["identity_seam"] & provenance["vendor_conflict_assumed"]).any():
        raise ValueError("vendor conflict cannot be asserted at an identity seam")
    if provenance["source_id"].isna().any() or (provenance["source_id"] == "").any():
        raise ValueError("missing source identity")
    if not np.isfinite(provenance["source_close"].to_numpy(dtype=float)).all() or (provenance["source_close"] <= 0).any():
        raise ValueError("invalid provenance source close")
    return {"rows": len(provenance), "identity_seams": int(provenance["identity_seam"].sum()),
            "vendor_conflict_assumptions": int(provenance["vendor_conflict_assumed"].sum()),
            "legacy_unverified_basis_rows": int(provenance["price_basis"].eq("legacy_cache_basis_unverified").sum())}


def source_fingerprints(files: Mapping[str, Path], base: Path) -> dict:
    """Stable, relative-path source inventory, including empty/negative cache files."""
    return {name: {"path": path.resolve().relative_to(base.resolve()).as_posix(),
                   "sha256": sha256_file(path), "bytes": path.stat().st_size}
            for name, path in sorted(files.items())}


def lineage_digest(value: dict) -> str:
    """Canonical SHA-256 for replayable metadata (no timestamps or machine paths)."""
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


def verify_source_fingerprints(inventory: dict, base: Path) -> list[str]:
    issues = []
    for name, item in sorted(inventory.items()):
        path = (base / item["path"]).resolve()
        if not path.is_relative_to(base.resolve()) or not path.is_file():
            issues.append(f"{name}: missing or outside base")
        elif path.stat().st_size != item["bytes"] or sha256_file(path) != item["sha256"]:
            issues.append(f"{name}: source bytes changed")
    return issues
