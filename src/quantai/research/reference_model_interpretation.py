"""Private interpretation of B39's fixed, retrospective reference ridge models.

No as-issued data claim, causal attribution, decision policy or trade.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import dataclass
from datetime import date
from fractions import Fraction as F
from pathlib import Path

from quantai.data.treasury_macro import load_pinned_sources
from quantai.research import fed_h10_broad_reference as h10
from quantai.research import reference_era_stability as era

GROUPS = {"rates_2y_10y": (0, 1), "dollar_reference": (2,)}
# Use exact integer coordinates equivalent to the B39 fixed scaled units.
COORDINATE_DENOMINATOR = era.SCALE * 100
MULTIPLIERS = tuple(100//s for s in era.FEATURE_SCALE_BP)
MAX_SQUARED_DISTANCE = COORDINATE_DENOMINATOR**2//4
K = 16
MIN_DONORS = 8
MIN_COMMON = 30
MIN_QUARTERS = 4
B39_BODY = "1c5e905274ff68bc8fd1bc57bac8349740eb7d49e7826dd6a7af4eac25d8c269"
DESIGN = {
    "base_design_sha256": era.DESIGN_SHA256,
    "groups": {key: list(value) for key, value in GROUPS.items()},
    "prior_only_fixed_model": True,
    "original_support": "coordinatewise prior range AND nearest full-vector radius <= 0.5 fixed scaled units",
    "conditional_donors": "up to 16 nearest prior distinct-date feature rows by complement squared distance <= 0.25 fixed-scaled units; at least 8; earliest date tie break",
    "replacement": "replace group from one prior row together; complement held fixed; no outcomes for selection",
    "scope": "prior empirical analogue sensitivity, not true conditional distribution, causal effect or calibrated confidence",
    "comparison": "common supported issue intersection for both arms and both groups; all refusal counts",
    "uncertainty": "within-row donor spread and deterministic leave-one-calendar-quarter-out ranges; not confidence intervals",
    "minimum_common_issues_for_global_summary": MIN_COMMON,
    "minimum_quarters_for_leave_out_range": MIN_QUARTERS,
}


def _hash(body):
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


DESIGN_SHA256 = _hash(DESIGN)


@dataclass(frozen=True)
class Features:
    issue_label: date
    ticks: tuple[int, int, int]

    def __post_init__(self):
        if (type(self.issue_label) is not date or type(self.ticks) is not tuple or len(self.ticks) != 3
                or any(type(v) is not int for v in self.ticks)):
            raise ValueError("exact feature-only issue and three integer ticks required")


def _feature(row: era.Sample) -> Features:
    return Features(row.issue_label, row.feature_ticks)


def _coords(features: Features):
    return tuple(v*m for v,m in zip(features.ticks, MULTIPLIERS, strict=True))


def _distance(a, b, indices):
    return sum((a[j]-b[j])**2 for j in indices)


@dataclass(frozen=True)
class PriorSupport:
    features: tuple[Features, ...]
    coords: tuple[tuple[int, int, int], ...]
    lower: tuple[int, int, int]
    upper: tuple[int, int, int]

    @classmethod
    def from_features(cls, rows: tuple[Features, ...]):
        if (len(rows) < era.MIN_TRAIN or any(type(row) is not Features for row in rows)
                or any(a.issue_label >= b.issue_label for a,b in zip(rows,rows[1:]))):
            raise ValueError("ordered distinct earlier feature rows required")
        coords = tuple(_coords(row) for row in rows)
        return cls(rows, coords, tuple(min(row[j] for row in coords) for j in range(3)),
                   tuple(max(row[j] for row in coords) for j in range(3)))

    def original_status(self, query: Features) -> str:
        if query.issue_label <= self.features[-1].issue_label:
            raise ValueError("query must follow all prior donor dates")
        x = _coords(query)
        if any(not self.lower[j] <= x[j] <= self.upper[j] for j in range(3)):
            return "outside_prior_coordinate_range"
        if min(_distance(x,row,range(3)) for row in self.coords) > MAX_SQUARED_DISTANCE:
            return "no_prior_full_vector_nearby"
        return "supported_original"

    def donors(self, query: Features, group: str) -> tuple[str, tuple[Features, ...]]:
        if group not in GROUPS:
            raise ValueError("unknown interpretation group")
        status = self.original_status(query)
        if status != "supported_original":
            return status, ()
        x = _coords(query)
        complement = tuple(j for j in range(3) if j not in GROUPS[group])
        ranked = sorted((_distance(x,row,complement), i) for i,row in enumerate(self.coords))
        accepted = tuple(self.features[i] for d,i in ranked[:K] if d <= MAX_SQUARED_DISTANCE)
        if len(accepted) < MIN_DONORS:
            return "insufficient_prior_complement_donors", ()
        return "supported_conditional_analogue", accepted


def local_contributions(model: era.Ridge, query: Features) -> dict:
    """Exact centered model decomposition, feature-only; not causal SHAP."""
    x = tuple(F(v,era.SCALE*s) for v,s in zip(query.ticks,era.FEATURE_SCALE_BP,strict=True))
    contributions = tuple(s*(v-c) for s,v,c in zip(model.slopes,x,model.center,strict=True))
    pred = model.predict(query.issue_label, query.ticks)
    if pred != model.mean+sum(contributions):
        raise ArithmeticError("centered contribution identity mismatch")
    grouped = {key:sum(contributions[j] for j in indices) for key,indices in GROUPS.items()}
    if pred != model.mean+sum(grouped.values()):
        raise ArithmeticError("group attribution identity mismatch")
    return {"base": model.mean, "contributions": contributions, "groups": grouped, "prediction": pred}


def conditional_predictions(model: era.Ridge, support: PriorSupport, query: Features, group: str):
    """No target argument: prior analogue selection and prediction-only replacements."""
    base = model.predict(query.issue_label, query.ticks)
    state, donors = support.donors(query, group)
    if not donors:
        return state, ()
    replaced = []
    for donor in donors:
        if donor.issue_label >= query.issue_label:
            raise ValueError("future donor")
        indices = GROUPS[group]
        hybrid = tuple(donor.ticks[j] if j in indices else query.ticks[j] for j in range(3))
        # By construction hybrid differs from the actual prior donor only in the
        # matched complement and lies inside its declared exact local radius.
        hybrid_coords = tuple(v*m for v,m in zip(hybrid,MULTIPLIERS,strict=True))
        if _distance(hybrid_coords,_coords(donor),range(3)) > MAX_SQUARED_DISTANCE:
            raise ArithmeticError("hybrid outside prior donor radius")
        prediction = model.predict(query.issue_label, hybrid)
        direct = sum(model.slopes[j]*F(hybrid[j]-query.ticks[j],era.SCALE*era.FEATURE_SCALE_BP[j])
                     for j in indices)
        if prediction-base != direct:
            raise ArithmeticError("replacement sensitivity identity mismatch")
        replaced.append(prediction)
    return state, tuple(replaced)


def _mean(values):
    if not values:
        raise ValueError("nonempty matched support required")
    return sum(values)/len(values)


def _quarter(day: date):
    return f"{day.year:04d}-Q{(day.month-1)//3+1}"


def _leave_quarter(days, values):
    quarters = tuple(_quarter(d) for d in days)
    uniq = sorted(set(quarters))
    if len(uniq) < MIN_QUARTERS:
        return {"quarter_count": len(uniq), "min": None, "max": None}
    left = [_mean([value for q,value in zip(quarters,values,strict=True) if q!=omit]) for omit in uniq]
    return {"quarter_count": len(uniq), "min": str(min(left)), "max": str(max(left))}


def _summary(rows, local, replacements):
    """Score only common supported rows; selection had no outcome input."""
    if len(rows) < MIN_COMMON:
        return None
    signed, absolute, ranges, losses, bases = [], [], [], [], []
    for row,explanation,alternatives in zip(rows,local,replacements,strict=True):
        base = explanation["prediction"]
        target = F(row.target_ticks,era.SCALE)
        differences = tuple(p-base for p in alternatives)
        signed.append(_mean(differences))
        absolute.append(_mean([abs(v) for v in differences]))
        ranges.append(max(alternatives)-min(alternatives))
        bases.append((base-target)**2)
        losses.append(_mean([(p-target)**2 for p in alternatives])-(base-target)**2)
    days = [row.issue_label for row in rows]
    return {
        "common_issues": len(rows),
        "mean_signed_prediction_change_bp": str(_mean(signed)),
        "mean_abs_donor_prediction_change_bp": str(_mean(absolute)),
        "mean_within_issue_donor_prediction_range_width_bp": str(_mean(ranges)),
        "base_mse_bp2_on_common_support": str(_mean(bases)),
        "mean_paired_mse_change_bp2": str(_mean(losses)),
        "leave_quarter_out_signed_prediction_change_bp": _leave_quarter(days,signed),
        "leave_quarter_out_paired_mse_change_bp2": _leave_quarter(days,losses),
    }


def _run_held(rows, prior_sets):
    models = {key:era.fit(prior) for key,prior in prior_sets.items()}
    supports = {key:PriorSupport.from_features(tuple(_feature(r) for r in prior))
                for key,prior in prior_sets.items()}
    local = {arm:[local_contributions(model,_feature(row)) for row in rows] for arm,model in models.items()}
    results = {}
    values = {}
    for arm, model in models.items():
        result = {
            "prior_rows": len(prior_sets[arm]),
            "frozen_model_last_label": model.last_target.isoformat(),
            "private_exact_slopes_bp_per_scaled_feature": [str(x) for x in model.slopes],
            "all_held_mean_abs_group_contribution_bp": {
                key:str(_mean([abs(e["groups"][key]) for e in local[arm]])) for key in GROUPS
            },
            "groups": {},
        }
        values[arm] = {}
        for group in GROUPS:
            pairs = [conditional_predictions(model,supports[arm],_feature(row),group) for row in rows]
            counts = Counter(state for state,_ in pairs)
            result["groups"][group] = {"status_counts": dict(sorted(counts.items())),
                                        "supported_issues": sum(bool(p) for _,p in pairs)}
            values[arm][group] = pairs
        results[arm] = result
    common = [i for i in range(len(rows)) if all(values[arm][group][i][1] for arm in models for group in GROUPS)]
    mask_rows = tuple(rows[i] for i in common)
    for arm in models:
        for group in GROUPS:
            results[arm]["groups"][group]["common_sensitivity"] = _summary(
                mask_rows,[local[arm][i] for i in common],[values[arm][group][i][1] for i in common])
        # First chronologically common supported local example, no label or
        # individual donor identity exported. Private receipt only.
        if common:
            i = common[0]
            example = local[arm][i]
            results[arm]["first_common_local_example"] = {
                "issue_label": rows[i].issue_label.isoformat(), "base_bp": str(example["base"]),
                "feature_contributions_bp": [str(v) for v in example["contributions"]],
                "group_contributions_bp": {k:str(v) for k,v in example["groups"].items()},
                "prediction_bp": str(example["prediction"]),
                "replacement_prediction_ranges_bp": {
                    group:[str(min(values[arm][group][i][1])),str(max(values[arm][group][i][1]))]
                    for group in GROUPS
                },
            }
        else:
            results[arm]["first_common_local_example"] = None
    return {"held_issues":len(rows),"common_supported_issues":len(common),"arms":results}


def assess(archive, panel, eras=era.ERAS):
    prepared = era.prepare(archive,panel,eras)
    all_prior = ()
    previous = ()
    out = []
    for ident,_,_,rows,_,_ in prepared:
        result = {"era":ident,"held_issues":len(rows),"status":"withheld_insufficient_fit_or_held_support",
                  "common_supported_issues":0,"arms":None}
        if len(rows)>=era.MIN_TEST and len(previous)>=era.MIN_TRAIN and len(all_prior)>=era.MIN_TRAIN:
            result.update(_run_held(rows,{"expanding_prior":all_prior,"previous_era":previous}))
            result["status"] = "retrospective_interpretation"
        out.append(result)
        all_prior += rows
        previous = rows
    return out


def audit(source_dir: Path, h10_dir: Path | None = None):
    base = era.audit(source_dir,h10_dir)
    if base["receipt_sha256"] != B39_BODY:
        raise ValueError("original exact B39 receipt differs")
    archive = load_pinned_sources(source_dir)["nominal"]
    panel,_ = h10.load(source_dir/"fed-h10-broad" if h10_dir is None else h10_dir)
    body = {
        "schema":"quantai-private-reference-model-interpretation-v1",
        "scope":"Private exploratory interpretation of the already examined B39 reference model, not causal effect, forecast coverage, as-issued validation, portfolio returns, or a new untouched experiment.",
        "design":DESIGN,"design_sha256":DESIGN_SHA256,
        "verified_b39_receipt_sha256":B39_BODY,
        "era_results":assess(archive,panel),
        "as_issued_verified":False,"causal_claim":False,
    }
    return {**body,"receipt_sha256":_hash(body)}
