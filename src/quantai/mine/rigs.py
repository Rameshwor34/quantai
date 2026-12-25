"""Reference mining rigs. Efficiency values reproduce the guide's Reading A-B break-even tariffs."""

from __future__ import annotations

import math

RIGS: dict[str, dict] = {
    "s19j_pro": {
        "id": "s19j_pro",
        "name": "Antminer S19j Pro",
        "hashrate_ths": 104.0,
        "power_w": 3068.0,
        "efficiency_j_th": 29.5,
        "price_usd": 1800.0,
    },
    "s21_pro": {
        "id": "s21_pro",
        "name": "Antminer S21 Pro",
        "hashrate_ths": 234.0,
        "power_w": 3510.0,
        "efficiency_j_th": 15.0,
        "price_usd": 4200.0,
    },
    "s21_xp": {
        "id": "s21_xp",
        "name": "Antminer S21 XP",
        "hashrate_ths": 270.0,
        "power_w": 3645.0,
        "efficiency_j_th": 13.5,
        "price_usd": 5700.0,
    },
}


def _validate_rig(base: dict) -> dict:
    for key in ("hashrate_ths", "efficiency_j_th", "power_w", "price_usd"):
        try:
            value = float(base[key])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"rig {key} must be numeric") from exc
        if not math.isfinite(value) or value < 0 or (key != "price_usd" and value == 0):
            raise ValueError(f"rig {key} must be finite and {'nonnegative' if key == 'price_usd' else 'positive'}")
        base[key] = value
    if not math.isclose(base["power_w"], base["hashrate_ths"] * base["efficiency_j_th"], rel_tol=1e-6):
        raise ValueError("rig power_w must equal hashrate_ths * efficiency_j_th")
    return base


def get_rig(rig: str | dict) -> dict:
    """Resolve reference/custom hardware; derive missing physical quantities consistently."""
    if isinstance(rig, dict):
        base = dict(RIGS.get(str(rig.get("id", "")), RIGS["s21_pro"]))
        supplied = {k: v for k, v in rig.items() if v is not None}
        base.update(supplied)
        hardware = set(supplied) & {"hashrate_ths", "power_w", "efficiency_j_th"}
        try:
            if "power_w" not in hardware:
                base["power_w"] = float(base["hashrate_ths"]) * float(base["efficiency_j_th"])
            elif "hashrate_ths" not in hardware and "efficiency_j_th" in hardware:
                base["hashrate_ths"] = float(base["power_w"]) / float(base["efficiency_j_th"])
            elif "efficiency_j_th" not in hardware:
                base["efficiency_j_th"] = float(base["power_w"]) / float(base["hashrate_ths"])
        except (ZeroDivisionError, TypeError, ValueError) as exc:
            raise ValueError("invalid custom rig physical quantities") from exc
        return _validate_rig(base)
    key = str(rig).strip().lower()
    if key not in RIGS:
        raise ValueError(f"unknown rig {rig!r}; choose one of {sorted(RIGS)}")
    return _validate_rig(dict(RIGS[key]))


def list_rigs() -> list[dict]:
    return [dict(v) for v in RIGS.values()]
