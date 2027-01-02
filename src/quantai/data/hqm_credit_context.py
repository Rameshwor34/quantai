"""Strict retrospective comparison of Treasury fitted HQM/TNC nominal spot rates.

These are aggregate reference curves, not OAS, tradeable prices, expected
default losses or a point-in-time investment dataset.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
TITLES = {
    "HQM": "The Treasury High Quality Market (HQM) Corporate Bond Yield Curve",
    "TNC": "The Treasury Nominal Coupon-Issue (TNC) Yield Curve",
}
AGGREGATIONS = {"average": "Monthly Average Spot Rates, Percent",
                "eom": "End of Month Spot Rates, Percent"}
TENORS = (1, 4, 10, 20, 40, 60)  # half-year counts
CurveKey = tuple[str, int]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def percent_bp(value: object) -> int:
    """Convert a published percent to exact integer bp without rounding."""
    require(type(value) in (str, int, float, Decimal), "numeric percent required")
    try:
        d = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("invalid percent") from exc
    require(d.is_finite() and -100 < d < 100, "finite, bounded yield required")
    exact = Fraction(d) * 100
    require(exact.denominator == 1, "source percent precision exceeds one bp")
    return int(exact)


@dataclass(frozen=True)
class Curve:
    family: str
    aggregation: str
    cells: Mapping[CurveKey, int]

    def __post_init__(self):
        require(self.family in TITLES and self.aggregation in AGGREGATIONS,
                "unknown curve identity")
        require(bool(self.cells), "empty curve")
        for (month, tenor), bp in self.cells.items():
            require(bool(re.fullmatch(r"[0-9]{4}-(?:0[1-9]|1[0-2])", month))
                    and type(tenor) is int and 1 <= tenor <= 200,
                    "invalid month/half-year key")
            require(type(bp) is int and -10000 < bp < 10000,
                    "integer bp within source domain required")


def parse_sheet(sheet, family: str, aggregation: str, first_year: int) -> Curve:
    """Read the archived five-year XLS schema, no inferred labels or fills."""
    require(family in TITLES and aggregation in AGGREGATIONS, "unknown curve identity")
    require((sheet.nrows, sheet.ncols) == (206, 62), "unexpected XLS dimensions")
    require(sheet.cell_value(0, 0) == TITLES[family], "unexpected curve family")
    require(sheet.cell_value(1, 0) == AGGREGATIONS[aggregation], "unexpected aggregation")
    require(sheet.cell_value(4, 0) == "Maturity", "unexpected maturity label")
    keys = []
    for col in range(2, 62):
        year = first_year + (col - 2) // 12
        month = (col - 2) % 12 + 1
        require(sheet.cell_value(3, col) == (str(year) if month == 1 else ""),
                "unexpected year label")
        require(sheet.cell_value(4, col) == MONTHS[month - 1], "unexpected month label")
        keys.append(f"{year:04d}-{month:02d}")
    cells = {}
    for row in range(6, 206):
        tenor = row - 5
        require(sheet.cell_type(row, 0) == 2
                and Fraction(str(sheet.cell_value(row, 0))) == Fraction(tenor, 2),
                "unexpected tenor grid")
        for col, month in enumerate(keys, start=2):
            require(sheet.cell_type(row, col) == 2, "missing or nonnumeric yield")
            cells[month, tenor] = percent_bp(sheet.cell_value(row, col))
    return Curve(family, aggregation, cells)


def parse_irs_table(text: str, month_label: str) -> dict[int, int]:
    """Parse the 40×5 repeated maturity/yield pairs after one exact table heading."""
    anchor = "Monthly Yield Curve for " + month_label
    require(text.count(anchor) == 1, "missing or ambiguous IRS table heading")
    lines = text.split(anchor, 1)[1].splitlines()
    require(any(line.strip() == "Derived from " + month_label + " Data" for line in lines[:4]),
            "IRS observation period mismatch")
    require(any(line.split() == ["Maturity", "Yield"] * 5 for line in lines[:5]),
            "unexpected IRS table header")
    rows = []
    for line in lines:
        fields = line.split()
        if len(fields) == 10 and all(re.fullmatch(r"-?[0-9]+\.[0-9]+", f) for f in fields):
            rows.append(fields)
    require(len(rows) == 40, "incomplete or extra IRS yield rows")
    out = {}
    for i, fields in enumerate(rows, start=1):
        for block in range(5):
            tenor = i + 40 * block
            require(Fraction(fields[2 * block]) == Fraction(tenor, 2),
                    "IRS maturity grid mismatch")
            require(bool(re.fullmatch(r"-?[0-9]+\.[0-9]{2}", fields[2 * block + 1])),
                    "unexpected IRS rate precision")
            out[tenor] = percent_bp(fields[2 * block + 1])
    return out


def check_irs(curve: Curve, month: str, published: Mapping[int, int]) -> int:
    require((curve.family, curve.aggregation) == ("HQM", "average"),
            "IRS table refers to HQM average only")
    require(set(published) == set(range(1, 201)), "incomplete IRS tenor coverage")
    require(all(type(bp) is int for bp in published.values()), "invalid IRS bp")
    for tenor, bp in published.items():
        require(curve.cells.get((month, tenor)) == bp, "IRS publication disagrees with XLS")
    return len(published)


def paired_context(hqm_average: Curve, tnc_average: Curve, hqm_eom: Curve,
                   tnc_eom: Curve, months: tuple[str, ...],
                   tenors: tuple[int, ...] = TENORS) -> list[dict]:
    """Exact same-period, same-tenor difference; no interpolation or stale match."""
    curves = (hqm_average, tnc_average, hqm_eom, tnc_eom)
    require(tuple((c.family, c.aggregation) for c in curves) ==
            (("HQM", "average"), ("TNC", "average"), ("HQM", "eom"), ("TNC", "eom")),
            "curve family or aggregation mismatch")
    require(bool(months) and tuple(sorted(set(months))) == months,
            "months must be nonempty, unique and chronological")
    require(bool(tenors) and tuple(sorted(set(tenors))) == tenors
            and all(type(t) is int and 1 <= t <= 200 for t in tenors),
            "tenors must be explicit unique half-year counts")
    rows = []
    for month in months:
        for tenor in tenors:
            key = (month, tenor)
            require(all(key in c.cells for c in curves), "matched quote absent; no context admitted")
            ca, ta, ce, te = (c.cells[key] for c in curves)
            avg = ca - ta
            eom = ce - te
            rows.append({"month": month, "half_years": tenor, "average_spread_bp": avg,
                         "eom_spread_bp": eom, "eom_minus_average_bp": eom - avg})
    return rows
