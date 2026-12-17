"""Reference mining rigs. Efficiency values reproduce the guide's Reading A-B break-even tariffs."""

from __future__ import annotations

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


def get_rig(rig: str | dict) -> dict:
    """Resolve a rig id (or a full custom rig dict) with defaults."""
    if isinstance(rig, dict):
        base = dict(RIGS.get(str(rig.get("id", "")), RIGS["s21_pro"]))
        base.update({k: v for k, v in rig.items() if v is not None})
        if "hashrate_ths" not in rig and "power_w" in rig and "efficiency_j_th" in rig:
            base["hashrate_ths"] = float(rig["power_w"]) / float(rig["efficiency_j_th"])
        if "power_w" not in rig and "efficiency_j_th" in rig and "hashrate_ths" in rig:
            base["power_w"] = float(rig["efficiency_j_th"]) * float(rig["hashrate_ths"])
        return base
    key = str(rig).strip().lower()
    if key not in RIGS:
        raise ValueError(f"unknown rig {rig!r}; choose one of {sorted(RIGS)}")
    return dict(RIGS[key])


def list_rigs() -> list[dict]:
    return [dict(v) for v in RIGS.values()]
