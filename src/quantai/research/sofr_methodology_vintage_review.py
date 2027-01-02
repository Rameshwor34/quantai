"""Documented 2024 SOFR method transition and private indicative-versus-published comparison."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from statistics import median

CONSULTATION = date(2024,7,18)
FINAL_NOTICE = date(2024,10,23)
NEW_EFFECTIVE = date(2024,11,22)
NEW_PUBLICATION = date(2024,11,25)
INDICATIVE_START, INDICATIVE_END = date(2020,1,10),date(2024,6,28)
UPDATED_INDICATIVE_PLANNED_START, UPDATED_INDICATIVE_PLANNED_END = date(2024,7,1),date(2024,11,21)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def methodology_label(effective: date, publication_label: date | None) -> dict:
    require(type(effective) is date and effective.weekday()<5, "explicit weekday effective date")
    require(publication_label is None or (type(publication_label) is date and publication_label>effective
                                         and publication_label.weekday()<5), "separate later publication label")
    if effective < NEW_EFFECTIVE:
        method = "original_official_method"
    else:
        method = "modified_official_method"
        require(publication_label is None or publication_label >= NEW_PUBLICATION,
                "modified official publication cannot precede announced implementation")
    return {
        "effective_date":effective.isoformat(), "publication_label":publication_label.isoformat()
        if publication_label else None, "official_method":method,
        "indicative_workbook_label_in_captured_span":INDICATIVE_START<=effective<=INDICATIVE_END,
        "planned_update_label_not_verified":UPDATED_INDICATIVE_PLANNED_START<=effective<=UPDATED_INDICATIVE_PLANNED_END,
        "actual_publication_utc":None, "actual_historical_receipt":None,
    }


def compare_indicative(official: dict[date,int], indicative: dict[date,int]) -> dict:
    """Aggregates only; indicative counterfactual is never an historical official fixing."""
    for data in (official,indicative):
        require(type(data) is dict and bool(data), "nonempty explicit dated rate panel")
        for d,v in data.items():
            require(type(d) is date and INDICATIVE_START<=d<=INDICATIVE_END and d.weekday()<5,
                    "label outside bounded captured panel")
            require(type(v) is int and -10000<=v<=10000, "explicit integer annual bp")
    both=official.keys()&indicative.keys()
    counts=Counter(indicative[d]-official[d] for d in both)
    n=len(both)
    vals=[d for d,count in counts.items() for _ in range(count)]
    return {
        "official_labels":len(official),"indicative_labels":len(indicative),"matched":n,
        "official_only":len(official.keys()-indicative.keys()),
        "indicative_only":len(indicative.keys()-official.keys()),
        "same":counts[0],"higher":sum(c for x,c in counts.items() if x>0),
        "lower":sum(c for x,c in counts.items() if x<0),
        "min_delta_bp":min(vals) if vals else None,"max_delta_bp":max(vals) if vals else None,
        "median_delta_bp":str(Fraction(median(vals))) if vals else None,
        "mean_signed_delta_bp":str(Fraction(sum(vals),n)) if vals else None,
        "mean_absolute_delta_bp":str(Fraction(sum(map(abs,vals)),n)) if vals else None,
        "official_fixing_substituted":False,"official_fixing_revision_history_verified":False,
        "actual_as_issued_quote_verified":False,"actual_historical_receipt":None,
        "actual_funding_cost":None,
    }


@dataclass(frozen=True)
class FictionalDvpTrade:
    identifier: str
    rate_bp: int
    volume_units: int
    affiliated_nonfiduciary: bool

    def __post_init__(self):
        require(type(self.identifier) is str and bool(self.identifier), "explicit fictional trade identifier")
        require(type(self.rate_bp) is int and -10000<=self.rate_bp<=10000, "signed annual integer bp")
        require(type(self.volume_units) is int and 0<self.volume_units<=10**12, "positive integer volume")
        require(type(self.affiliated_nonfiduciary) is bool, "explicit known fictional affiliation treatment")


def _weighted_threshold(rows: list[FictionalDvpTrade], percentile: Fraction) -> int:
    total=sum(t.volume_units for t in rows)
    cumulative=0
    for rate in sorted({t.rate_bp for t in rows}):
        cumulative+=sum(t.volume_units for t in rows if t.rate_bp==rate)
        if cumulative>=total*percentile:
            return rate
    raise AssertionError("nonempty cohort has a threshold")


def fictional_trim_review(trades: list[FictionalDvpTrade]) -> dict:
    """DVP-only teaching fixture, not a reconstruction of a real benchmark or transaction tape."""
    require(type(trades) is list and 0<len(trades)<=1000 and all(type(t) is FictionalDvpTrade for t in trades),
            "explicit bounded fictional DVP cohort")
    require(len({t.identifier for t in trades})==len(trades),"duplicate fictional identity")
    old_threshold=_weighted_threshold(trades,Fraction(1,4))
    old_removed={t.identifier:Fraction(t.volume_units if t.rate_bp<old_threshold else 0) for t in trades}
    retained=[t for t in trades if not t.affiliated_nonfiduciary]
    require(bool(retained),"no eligible DVP volume after stipulated affiliate exclusion")
    total=sum(t.volume_units for t in retained)
    target=Fraction(total,5)
    threshold=_weighted_threshold(retained,Fraction(1,5))
    below=sum(t.volume_units for t in retained if t.rate_bp<threshold)
    tied=sum(t.volume_units for t in retained if t.rate_bp==threshold)
    tie_fraction=(target-below)/tied
    removed={t.identifier:Fraction(t.volume_units) if t.rate_bp<threshold else
             t.volume_units*tie_fraction if t.rate_bp==threshold else Fraction(0) for t in retained}
    excluded=sum(t.volume_units for t in trades if t.affiliated_nonfiduciary)
    require(sum(removed.values())==target and 0<=tie_fraction<=1,"exact proportional volume accounting")
    return {
        "scope":"fictional_DVP_only_not_all_SOFR_market_segments",
        "old_threshold_bp":old_threshold,"old_removed_units":str(sum(old_removed.values())),
        "old_removed_share":str(sum(old_removed.values())/sum(t.volume_units for t in trades)),
        "new_affiliate_excluded_units":excluded,"new_eligible_before_trim_units":total,
        "new_threshold_bp":threshold,"new_target_removed_units":str(target),
        "new_tie_fraction":str(tie_fraction),"new_trim_removed_by_id":{k:str(v) for k,v in removed.items()},
        "new_retained_units":str(total-target),"new_trim_share":str(target/total),
        "actual_transaction_level_SOFR":None,
    }
