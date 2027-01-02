"""Local pinned official TIPS auction clocks and nominal/real par context."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import date, datetime, time
from decimal import Decimal
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from audit_treasury_coupon_auctions import _pin, require  # noqa: E402
from audit_treasury_tips_auctions import PINS as RESULTS  # noqa: E402

from quantai.research.treasury_auction_curve_context import auction_context, parse_curve_xml  # noqa: E402

API_SHA = "5b9278c014ffc1be9ab32e45d0ea4828ff229870e835de8e5da144cd8fb196e9"
NOMINAL = (284423, "f83cea1dd355da1d341bb8d939479e4e3cfe7720b043b4b8d2e80b230819dc3a")
REAL = (166440, "06afdb927757977f6bd27fb4782e0095e54b4ebb1b2ffb2688c54663b240d706")
ANN = {
    "A_20240111_3.pdf": (57414, "4198d0c7fa35a2c7f3941529d81735ed9bfddcef8add63b4662ecd1beda23417"),
    "A_20240215_7.pdf": (57446, "c6657bd49107bfab22fbc83cec4d50c73355bc4355f960236d951600be5bd13d"),
    "A_20240314_3.pdf": (57485, "d9532839f79a7af7ab6d4e5ec21c74d8fa3a41f3a52412e640170bad4900101f"),
    "A_20240411_2.pdf": (57411, "49094ac2115f8119dc55ea969d2df4b85c621ea0acfe0f3e7107d58eb24a038e"),
    "A_20240516_3.pdf": (57495, "b6b4aa9c152498e81ba31c7471206a8934befe5e9b4837b78c1bb7198e5f78de"),
    "A_20240613_1.pdf": (57489, "c138eafa35f0ccb81c009e5f61b3b46f718cf5bba12925479779a970c07f55fc"),
    "A_20240711_4.pdf": (57423, "9291f92554560cfeec24ceaa556e12b141a79828c622dc578d9b32c3df956e4c"),
    "A_20240815_5.pdf": (57498, "653043eba2fd49c8827f15686f8be8a1b11f863770c53fdb9c949acd624c0576"),
}


def extract(raw, label):
    text = subprocess.check_output(["pdftotext", "-layout", "-", "-"], input=raw, timeout=10).decode()

    def field(name):
        found = re.findall(r"^\s*" + re.escape(name) + r"\s{2,}(.+?)\s*$", text, re.M)
        require(len(found) == 1, "PDF field not unique: " + name)
        return found[0]

    def day(s):
        return datetime.strptime(s, "%B %d, %Y").date().isoformat()

    release = re.search(r"^\s*([A-Z][a-z]+ \d{1,2}, \d{4})\s{2,}", text, re.M)
    require(release is not None, "missing publication date")
    if label == "announcement":
        return {"release": day(release[1]), "cusip": field("CUSIP Number"),
                "auction": day(field("Auction Date")),
                "comp": field("Competitive Closing Time"),
                "noncomp": field("Noncompetitive Closing Time")}
    return {"release": day(release[1]), "cusip": field("CUSIP Number"),
            "term": field("Term and Type of Security"),
            "yield": F(field("High Yield 1").rstrip("%"))}


def review(source):
    nominal = parse_curve_xml(_pin(source / "daily_treasury_yield_curve.xml", *NOMINAL),
                              kind="nominal", year=2024)
    real = parse_curve_xml(_pin(source / "daily_treasury_real_yield_curve.xml", *REAL), kind="real", year=2024)
    require(len(nominal) == len(real) == 250 and set(nominal) == set(real), "unexpected annual label coverage")
    data = json.loads(_pin(source / "auction.json", 5966, API_SHA))
    require(data["meta"]["total-count"] == data["meta"]["count"] == len(data["data"]) == len(ANN)
            and data["meta"]["total-pages"] == 1 and data["links"]["next"] is None, "unexpected cohort")
    out, seen, origins, used = [], set(), {}, set()
    for row in data["data"]:
        a, r = row["pdf_filenm_announcemt"], row["pdf_filenm_comp_results"]
        require(a in ANN and r in RESULTS and a not in seen and r not in used, "unexpected PDF identity")
        seen.add(a)
        used.add(r)
        a_doc = extract(_pin(source / a, *ANN[a]), "announcement")
        r_doc = extract(_pin(source / r, *RESULTS[r]), "result")
        require(a_doc == {"release": row["announcemt_date"], "cusip": row["cusip"], "auction": row["auction_date"],
                         "comp": "1:00 p.m. ET", "noncomp": "12:00 Noon ET"}
                and row["closing_time_comp"] == "01:00 PM" and row["closing_time_noncomp"] == "12:00 PM",
                "competitive / noncompetitive clock evidence differs")
        require(r_doc == {"release": row["auction_date"], "cusip": row["cusip"],
                          "term": row["security_term"] + " TIPS", "yield": F(row["high_yield"])},
                "result PDF evidence differs")
        require(row["inflation_index_security"] == "Yes", "not TIPS")
        if row["reopening"] == "No":
            require(row["cusip"] not in origins, "duplicate original")
            origins[row["cusip"]] = row
        else:
            require(row["reopening"] == "Yes" and row["cusip"] in origins, "missing origin")
            require(row["original_issue_date"] == origins[row["cusip"]]["issue_date"]
                    and row["maturity_date"] == origins[row["cusip"]]["maturity_date"], "origin mismatch")
        require(row["original_security_term"] == origins[row["cusip"]]["original_security_term"],
                "original tenor disagreement")
        tenor = int(row["original_security_term"].split("-")[0])
        d = date.fromisoformat(row["auction_date"])
        result = auction_context(nominal=nominal, real=real, auction=d, original_tenor=tenor,
                                 actual_term_label=row["security_term"], high_yield_percent=F(row["high_yield"]),
                                 competitive_close=time(13))
        # Independent Decimal difference and previous-session comparison.
        def dec(x):
            return Decimal(x.numerator) / Decimal(x.denominator)
        prior = date.fromisoformat(result["previous_native_label"])
        direct = (dec(nominal[d][tenor]) - Decimal(row["high_yield"])) * 100
        spread = (dec(nominal[d][tenor]) - dec(real[d][tenor])) * 100
        previous = (dec(nominal[prior][tenor]) - dec(real[prior][tenor])) * 100
        require(F(direct) == result["mixed_auction_proxy_bp"] and F(spread) == result["same_day_par_spread_bp"]
                and F(previous) == result["prior_day_par_spread_bp"]
                and F(direct - spread) == result["substitution_difference_bp"],
                "independent arithmetic disagreement")
        out.append({"auction_date": row["auction_date"], "original_tenor": tenor,
                    "reopening": row["reopening"] == "Yes", **{k: float(v) if type(v) is F else v
                                                                for k, v in result.items()}})
    require(len(origins) == 4, "unexpected original-security cohort")
    return {"status": "verified", "annual_native_labels_each": len(nominal), "auction_records": len(out),
            "announcement_and_result_document_comparisons": 9 * len(out), "independent_arithmetic_checks": 4 * len(out),
            "historical_actual_receipts": 0, "results": out}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-dir", type=Path, required=True)
    args = p.parse_args()
    try:
        print(json.dumps(review(args.source_dir), sort_keys=True, separators=(",", ":"), allow_nan=False))
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        print(json.dumps({"status": "blocked", "reason": str(exc)}))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
