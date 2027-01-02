"""Bounded documentary S&P Composite 1500 ordinary-candidate rule review.

Historical dates label announced methodology, not authenticated knowable
publication instants, constituent membership, benchmark weights or return.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction
from itertools import product

RESTRICTION = date(2017, 7, 31)
REVERSAL = date(2023, 4, 17)
# Bounded documentary review; not an assertion about more recent amendments.
REVIEW_END = date(2023, 9, 18)
FAMILY = frozenset({"SP1500", "SP500", "SP400", "SP600"})
PATHS = frozenset({"outside_candidate", "incumbent_2017", "component_migration",
                   "spinoff", "mandatory_new_class", "unknown"})
STRUCTURES = frozenset({"single", "multiple", "unknown"})


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _day(value):
    _require(type(value) is date, "explicit calendar date required")
    return value


def vintage(family: str, label: date) -> str | None:
    _day(label)
    # Do not silently extrapolate to other index families or unreviewed dates.
    if family not in FAMILY or not RESTRICTION <= label <= REVIEW_END:
        return None
    return "2017_restriction" if label < REVERSAL else "2023_reversal"


def ordinary_dimension(family: str, label: date, *, path: str,
                       structure: str, tracking: bool | None) -> dict:
    """Only assess the share-structure dimension of an ordinary outside candidate."""
    _require(path in PATHS and structure in STRUCTURES
             and (type(tracking) is bool or tracking is None), "explicit path and share identity")
    policy = vintage(family, label)
    dimension = None
    if policy is None:
        reason = "unreviewed_index_or_vintage"
    elif path != "outside_candidate":
        reason = "special_or_incumbent_path_requires_separate_documentary_review"
    elif tracking is True:
        dimension, reason = False, "tracking_excluded"
    elif structure == "multiple" and policy == "2017_restriction":
        dimension, reason = False, "multiple_class_outside_excluded"
    elif tracking is False and (structure == "single" or policy == "2023_reversal"):
        dimension, reason = True, "not_excluded_by_reviewed_share_dimension"
    else:
        reason = "share_identity_unknown"
    return {"family": family, "label": label.isoformat(), "vintage": policy,
            "ordinary_share_dimension_pass": dimension, "reason": reason,
            "ordinary_full_eligibility": None, "actual_index_membership": None,
            "actual_publication_utc": None, "actual_receipt_utc": None,
            "boundary_day_clock_unresolved": label in (RESTRICTION, REVERSAL)}


def interval_segments(family: str, start: date, end: date) -> dict:
    """Label an inclusive calendar interval, refusing a single-vintage assertion."""
    _day(start)
    _day(end)
    _require(start <= end, "ordered dates required")
    cuts = [start] + [d for d in (RESTRICTION, REVERSAL, REVIEW_END + timedelta(days=1))
                      if start < d <= end]
    segments = []
    for i, cut in enumerate(cuts):
        last = cuts[i + 1] - timedelta(days=1) if i + 1 < len(cuts) else end
        segments.append({"from": cut.isoformat(), "through": last.isoformat(),
                         "vintage": vintage(family, cut)})
    known = {s["vintage"] for s in segments}
    return {"segments": segments, "single_reviewed_share_rule": len(known) == 1 and None not in known,
            "actual_benchmark_return_comparable": None,
            "other_methodology_changes_excluded": False}


@dataclass(frozen=True)
class OrdinaryCandidate:
    item: str
    structure: str
    tracking: bool | None
    hypothetical_weight: str

    def __post_init__(self):
        _require(type(self.item) is str and bool(re.fullmatch(r"[A-Z][A-Z0-9_]{0,31}", self.item)),
                 "fictional ID required")
        _require(self.structure in STRUCTURES and (type(self.tracking) is bool or self.tracking is None),
                 "explicit candidate properties")
        _require(type(self.hypothetical_weight) is str
                 and bool(re.fullmatch(r"(?:0|1)(?:\.[0-9]{1,12})?", self.hypothetical_weight))
                 and 0 < Fraction(self.hypothetical_weight) <= 1,
                 "positive explicit decimal weight")


def fixed_cohort_change(rows: tuple[OrdinaryCandidate, ...]) -> dict:
    """Compare pre/post policy with identical hypothetical candidate identities/weights.

    Missing identities are paired across versions; enumerate possible common
    binary share/tracking states per candidate. These are exact mass bounds,
    not a benchmark membership, constituent weight or financial attribution.
    """
    _require(0 < len(rows) <= 2000 and all(type(r) is OrdinaryCandidate for r in rows),
             "bounded explicit fixed cohort")
    _require(len({r.item for r in rows}) == len(rows), "duplicate hypothetical candidate")
    _require(sum(Fraction(r.hypothetical_weight) for r in rows) == 1, "weights must sum exactly one")
    lo = [Fraction(0)] * 3
    hi = [Fraction(0)] * 3
    details = []
    for r in rows:
        w = Fraction(r.hypothetical_weight)
        structures = ("single", "multiple") if r.structure == "unknown" else (r.structure,)
        tracking = (False, True) if r.tracking is None else (r.tracking,)
        outcomes = []
        for s, t in product(structures, tracking):
            pre = ordinary_dimension("SP1500", REVERSAL - timedelta(days=1),
                                     path="outside_candidate", structure=s, tracking=t)
            post = ordinary_dimension("SP1500", REVERSAL, path="outside_candidate",
                                      structure=s, tracking=t)
            a, b = pre["ordinary_share_dimension_pass"], post["ordinary_share_dimension_pass"]
            _require(type(a) is bool and type(b) is bool, "resolved scenario required")
            outcomes.append((int(a), int(b), int(b) - int(a)))
        for i in range(3):
            lo[i] += w * min(x[i] for x in outcomes)
            hi[i] += w * max(x[i] for x in outcomes)
        details.append({"item": r.item, "weight": str(w),
                        "possible_common_state_pairs": sorted(set((x[0], x[1]) for x in outcomes))})
    return {"hypothetical_only": True, "before_bounds": [str(lo[0]), str(hi[0])],
            "after_bounds": [str(lo[1]), str(hi[1])],
            "paired_change_bounds": [str(lo[2]), str(hi[2])],
            "membership_change": None, "financial_attribution": None, "details": details}


def documentary_addition_status(announcement_day: date, scheduled_day: date, as_of: date) -> str:
    """Distinguish dated notice from confirmed membership; never infer implementation."""
    _day(announcement_day)
    _day(scheduled_day)
    _day(as_of)
    _require(announcement_day < scheduled_day, "expected future-effective notice")
    if as_of < announcement_day:
        return "notice_not_yet_dated"
    if as_of == announcement_day:
        return "announcement_day_intraday_order_unknown"
    if as_of < scheduled_day:
        return "announced_future_addition_not_actual_membership"
    return "scheduled_date_reached_actual_membership_unverified"
