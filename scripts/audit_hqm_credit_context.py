"""Private offline Treasury/IRS aggregate curve audit, no raw data publication.

Usage: python scripts/audit_hqm_credit_context.py PRIVATE_SOURCE_DIRECTORY
Requires xlrd 2.0.1 and pdftotext; inputs must match the exact documented hashes.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.data.hqm_credit_context import (  # noqa: E402
    TENORS,
    check_irs,
    paired_context,
    parse_irs_table,
    parse_sheet,
    require,
)
from quantai.data.treasury_bill_auction_review import _pin  # noqa: E402

FILES = (
    ("hqm_19_23.xls", 154624, "579f120ca7bbea0c224af350ebdc655386747b93031c92185e57a163943fb526",
     "HQM", "average", 2019),
    ("tnc_18_22.xls", 135680, "5466cb2764e1003c35b22a17433e8a2f4d793fc6fdb7252561eb18fc221febb4",
     "TNC", "average", 2018),
    ("hqmeom_19_23.xls", 159232, "cb6ea296f1f0ef68f54ba287f79e4112c6222184c769f32b4b040810715ddd58",
     "HQM", "eom", 2019),
    ("tnceom_18_22.xls", 139776, "1cd56715b1804c101838bb013a70db6bd3c2db804dbaeee54ca30639af062d70",
     "TNC", "eom", 2018),
)
NOTICES = (
    ("n-19-40.pdf", 42038, "b6a5db67aeacbc65c9bedbdc144577713e14100d37f5b485ade412fe010cfbe0",
     "2019-05", "May 2019", "2019-07-01"),
    ("n-20-27.pdf", 93760, "f624f8bb755f7a81f2bf11ba9d51a9466048b9fc6a37c306f256f1b056990f73",
     "2020-03", "March 2020", "2020-05-04"),
    ("n-20-37.pdf", 93071, "434b13a31195777f386fc498ea948f1d981ffe617af516929a9c83b08382cea9",
     "2020-04", "April 2020", "2020-06-01"),
    ("n-23-12.pdf", 225460, "33ca74f99cf5ecac05331e77913a994e3c211133e5c30371df68b97802662a41",
     "2022-12", "December 2022", "2023-02-06"),
)


def audit(root: Path) -> dict:
    import xlrd  # private audit only; not added to core runtime

    curves, sheets = [], []
    for name, size, digest, family, aggregation, year in FILES:
        raw = _pin(root / name, size, digest)
        book = xlrd.open_workbook(file_contents=raw)
        require([(s.name, s.nrows, s.ncols) for s in book.sheets()] ==
                [("Sheet1", 206, 62), ("Sheet2", 0, 0), ("Sheet3", 0, 0)],
                "unexpected workbook sheet inventory")
        sheets.append(book.sheet_by_index(0))
        curves.append(parse_sheet(sheets[-1], family, aggregation, year))
    independent = []
    for name, size, digest, month, label, bulletin in NOTICES:
        raw = _pin(root / name, size, digest)
        source = subprocess.run(["pdftotext", "-layout", "-", "-"], input=raw,
                                check=True, capture_output=True, timeout=20).stdout.decode()
        published = parse_irs_table(source, label)
        count = check_irs(curves[0], month, published)
        independent.append({"observation_month": month, "irs_bulletin_date": bulletin,
                            "matching_tenors": count})
    months = tuple(f"{year}-{m:02d}" for year in range(2019, 2023) for m in range(1, 13))
    rows = paired_context(*curves, months)
    # Independent Decimal oracle directly from the four worksheets, not the parsed maps.
    for row in rows:
        year, month = map(int, row["month"].split("-"))
        i = row["half_years"] + 5
        native = [Decimal(str(s.cell_value(i, 2 + (year - spec[-1]) * 12 + month - 1)))
                  for s, spec in zip(sheets, FILES, strict=True)]
        avg = (native[0] - native[1]) * 100
        eom = (native[2] - native[3]) * 100
        require((avg, eom, eom - avg) ==
                (row["average_spread_bp"], row["eom_spread_bp"], row["eom_minus_average_bp"]),
                "independent worksheet arithmetic disagrees")
    summaries = []
    for tenor in TENORS:
        group = [r for r in rows if r["half_years"] == tenor]
        result = {"half_years": tenor, "n": len(group)}
        for field in ("average_spread_bp", "eom_spread_bp", "eom_minus_average_bp"):
            values = [r[field] for r in group]
            result[field] = {"min": min(values), "max": max(values),
                             "mean_exact": str(Fraction(sum(values), len(values)))}
        summaries.append(result)
    return {"scope": "retrospective nominal fitted spot yield difference; no fills, OAS, default forecasts or strategy",
            "source_workbook_cells_checked": sum(len(c.cells) for c in curves),
            "irs_publications": independent, "irs_matching_tenors": sum(x["matching_tenors"] for x in independent),
            "matched_month_count": len(months), "matched_month_tenor_count": len(rows),
            "decimal_oracle_checks": len(rows) * 3, "summaries": summaries,
            "eom_larger_count": sum(r["eom_minus_average_bp"] > 0 for r in rows),
            "eom_smaller_count": sum(r["eom_minus_average_bp"] < 0 for r in rows),
            "eom_equal_count": sum(r["eom_minus_average_bp"] == 0 for r in rows),
            "max_abs_aggregation_gap_bp": max(abs(r["eom_minus_average_bp"]) for r in rows),
            "historical_publication_utc": None, "historical_receipt_utc": None,
            "commercial_rights_verified": False, "actual_bond_return": None,
            "actual_default_probability": None}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.directory), sort_keys=True, separators=(",", ":"), allow_nan=False))
