"""Exploratory AML operating-policy audits; unknown labels are never assumed licit."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from numbers import Integral

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.metrics import average_precision_score

from quantai.btcx.diagnostics import probability_diagnostics

EPS = 1e-6


def _arrays(labels, scores, steps=None):
    y, p = np.asarray(labels), np.asarray(scores, dtype=float)
    if y.ndim != 1 or p.shape != y.shape or not np.isin(y, [-1, 0, 1]).all():
        raise ValueError("aligned one-dimensional labels (-1/0/1) and scores required")
    if not np.isfinite(p).all() or np.any((p < 0) | (p > 1)):
        raise ValueError("scores must lie in finite [0,1]")
    if steps is None:
        return y, p
    t = np.asarray(steps)
    if t.shape != y.shape or not np.isin(t, np.arange(1, 50)).all():
        raise ValueError("aligned registered integer steps required")
    return y, p, t


def _integer(name, x, minimum, maximum):
    if isinstance(x, bool) or not isinstance(x, Integral) or not minimum <= x <= maximum:
        raise ValueError(f"{name} must be integer in [{minimum},{maximum}]")
    return int(x)


def _logit(p):
    p = np.clip(p, EPS, 1-EPS)
    return np.log(p) - np.log1p(-p)


@dataclass(frozen=True)
class DevelopmentCalibration:
    slope: float
    intercept: float
    fit_end: int
    dev_n: int
    dev_positive: int
    dev_unknown: int

    def apply(self, scores) -> np.ndarray:
        p = np.asarray(scores, dtype=float)
        _arrays(np.zeros(p.shape), p)
        return expit(self.slope * _logit(p) + self.intercept)


def fit_development_calibration(labels, scores, steps, *, fit_end: int = 27,
                                min_known: int = 20, min_each_class: int = 5) -> DevelopmentCalibration:
    """Nonnegative-slope Platt fit on dev-only known labels (steps fit_end+1..34).

    Fixed 1e-3 slope regularization stabilizes otherwise separable samples.
    The caller must ensure input scores came from a model fit only before dev.
    """
    fit_end = _integer("fit_end", fit_end, 1, 33)
    min_known = _integer("min_known", min_known, 2, 1000000)
    min_each_class = _integer("min_each_class", min_each_class, 1, 1000000)
    y, p, t = _arrays(labels, scores, steps)
    if not len(y) or not ((t > fit_end) & (t <= 34)).all():
        raise ValueError("calibration requires strictly development-only steps")
    known = y != -1
    pos = int(np.sum(y == 1))
    neg = int(np.sum(y == 0))
    if pos + neg < min_known or min(pos, neg) < min_each_class:
        raise ValueError("insufficient known development class support")
    x, target = _logit(p[known]), y[known]
    prior = pos / (pos+neg)

    def objective(params):
        slope, intercept = params
        z = slope*x + intercept
        err = expit(z) - target
        value = np.mean(np.logaddexp(0, z)-target*z) + .5e-3*slope*slope
        grad = [np.mean(err*x)+1e-3*slope, np.mean(err)]
        return float(value), np.asarray(grad)

    result = minimize(objective, [1., float(_logit(prior))], jac=True,
                      method="L-BFGS-B", bounds=[(0., None), (None, None)])
    if not result.success or not np.isfinite(result.x).all():
        raise ValueError("development calibration optimization failed")
    return DevelopmentCalibration(float(result.x[0]), float(result.x[1]), fit_end,
                                  pos+neg, pos, int(np.sum(~known)))


def quality_by_support(labels, scores, *, bins=10) -> dict:
    """Brier and explicitly clipped log loss; support recorded for every reliability bin."""
    y, p = _arrays(labels, scores)
    known = y != -1
    if not known.any():
        return {"n": len(y), "n_known": 0, "n_unknown": len(y), "quality": None}
    q = probability_diagnostics(y[known], p[known], bins=bins)
    a = np.clip(p[known], EPS, 1-EPS)
    z = y[known]
    q["clipped_log_loss"] = float(-np.mean(z*np.log(a)+(1-z)*np.log1p(-a)))
    q["log_loss_clip_epsilon"] = EPS
    q["log_loss_clipped_count"] = int(np.sum(a != p[known]))
    idx = np.minimum(np.floor(p[known] * bins).astype(int), bins-1)
    for i, row in enumerate(q["bins"]):
        row["n_positive"] = int(np.sum((idx==i) & (z==1)))
        row["n_negative"] = int(np.sum((idx==i) & (z==0)))
    return {"n": len(y), "n_known": int(known.sum()), "n_unknown": int((~known).sum()), "quality": q}


def review_weights(scores, budget: int) -> np.ndarray:
    """Marginal inclusion probabilities under uniform random boundary-tie selection."""
    p = np.asarray(scores, dtype=float)
    _arrays(np.zeros(p.shape), p)
    budget = _integer("budget", budget, 0, 1000000)
    k = min(len(p), budget)
    w = np.zeros(len(p))
    if k:
        cutoff = np.partition(p, len(p)-k)[len(p)-k]
        above, tie = p > cutoff, p == cutoff
        w[above] = 1.
        w[tie] = (k - int(above.sum())) / int(tie.sum())
    return w


def unknown_label_bounds(labels, weights) -> dict:
    """Sharp bounds on expected precision and recall over all binary unknown assignments.

    For each possible count j of unknown positives, extremize their expected
    selected mass by choosing the j smallest/largest inclusion probabilities.
    Optimize the resulting ratios over j. No missing-at-random assumption.
    """
    y, w = _arrays(labels, weights)
    pos, unknown = y == 1, y == -1
    known_pos = int(pos.sum())
    tp = float(w[pos].sum())
    uw = np.sort(w[unknown])
    u = len(uw)
    j = np.arange(u+1)
    denom = known_pos + j
    lo = tp + np.r_[0., np.cumsum(uw)]
    hi = tp + np.r_[0., np.cumsum(uw[::-1])]
    support = denom > 0
    k = float(w.sum())
    return {
        "expected_precision_lower": tp/k if k else None,
        "expected_precision_upper": (tp+float(uw.sum()))/k if k else None,
        "expected_recall_lower": float(np.min(lo[support]/denom[support])) if support.any() else None,
        "expected_recall_upper": float(np.max(hi[support]/denom[support])) if support.any() else None,
        "note": "Sharp descriptive assignment bounds for fixed marginal review probabilities; not empirical confidence intervals.",
    }


def queue_metrics(labels, scores, *, budget: int) -> dict:
    """Fixed budget, including unknowns; expected counts and conditional known metrics."""
    y, p = _arrays(labels, scores)
    w = review_weights(p, budget)
    expected_tp = float(w[y == 1].sum())
    expected_fp = float(w[y == 0].sum())
    expected_unknown = float(w[y == -1].sum())
    selected_known = expected_tp + expected_fp
    known_pos = int(np.sum(y == 1))
    return {"n": len(y), "known_positive": known_pos, "known_negative": int(np.sum(y == 0)),
            "unknown": int(np.sum(y == -1)), "requested_budget": int(budget),
            "actual_budget": min(len(y), int(budget)),
            "expected_known_positive_reviewed": expected_tp,
            "expected_known_negative_reviewed": expected_fp,
            "expected_unknown_reviewed": expected_unknown,
            "known_review_precision_ratio_of_expected_counts": expected_tp/selected_known if selected_known else None,
            "known_positive_expected_recall": expected_tp/known_pos if known_pos else None,
            "unknown_assignment_bounds": unknown_label_bounds(y, w),
            "tie_policy": "uniform marginal inclusion over boundary ties; known precision is ratio of expected counts"}


def temporal_policy_audit(labels, scores, steps, *, budget: int, bins: int = 10) -> dict:
    """Per-step queues plus pre/post regime quality and class support."""
    y,p,t = _arrays(labels, scores, steps)
    if not len(y) or np.any(t < 35):
        raise ValueError("policy audit requires held-out steps 35–49")
    budget = _integer("budget", budget, 0, 1000000)
    rows = []
    for step in range(35,50):
        m = t == step
        rows.append({"step": step, **queue_metrics(y[m],p[m],budget=budget)})
    regimes = {}
    for name, mask in (("pre", t < 43), ("post", t >= 43)):
        r = quality_by_support(y[mask],p[mask],bins=bins)
        known = mask & (y != -1)
        pos, neg = int(np.sum(y[known]==1)), int(np.sum(y[known]==0))
        r.update(known_positive=pos, known_negative=neg, known_label_coverage=float(known.sum()/mask.sum()) if mask.any() else None,
                 known_average_precision=float(average_precision_score(y[known],p[known])) if min(pos,neg)>0 else None)
        regimes[name] = r
    return {"version":"temporal-operating-policy-v1", "budget_per_step": budget,
            "per_step": rows, "regimes": regimes, "decision_valid": False,
            "note": "Descriptive review policy; no registered H3 verdict or operational recommendation."}


def compare_rankings_by_time(labels, scores_a, scores_b, steps, *, budget: int) -> dict:
    """Paired within-step policy comparison, including identical-budget tie-aware overlap."""
    y,a,t = _arrays(labels,scores_a,steps)
    _,b = _arrays(y,scores_b)
    if not len(y) or np.any(t<35):
        raise ValueError("ranking comparison requires held-out steps 35–49")
    budget = _integer("budget",budget,0,1000000)
    rows=[]
    for s in range(35,50):
        m=t==s
        yy,aa,bb=y[m],a[m],b[m]
        wa,wb=review_weights(aa,budget),review_weights(bb,budget)
        k=min(len(yy),budget)
        known=yy!=-1
        pos,neg=int(np.sum(yy==1)),int(np.sum(yy==0))
        ap_a=float(average_precision_score(yy[known],aa[known])) if min(pos,neg)>0 else None
        ap_b=float(average_precision_score(yy[known],bb[known])) if min(pos,neg)>0 else None
        rows.append({"step":s,"n":len(yy),"known_positive":pos,"known_negative":neg,
                     "unknown":int(np.sum(~known)),"budget":k,
                     "known_ap_a":ap_a,"known_ap_b":ap_b,
                     "known_ap_b_minus_a":ap_b-ap_a if ap_a is not None else None,
                     "expected_overlap_fraction_independent_ties":float(np.dot(wa,wb)/k) if k else None,
                     "expected_known_positive_delta_b_minus_a":float(np.sum((wb-wa)[yy==1]))})
    changes=[r["known_ap_b_minus_a"] for r in rows if r["known_ap_b_minus_a"] is not None]
    return {"version":"paired-time-ranking-v1","rows":rows,"supported_steps":len(changes),
            "macro_known_ap_delta":float(np.mean(changes)) if changes else None,
            "note":"AP excludes unknown labels; overlap assumes independent random boundary tie draws; no statistical superiority claim."}


def calibrated_policy_audit(labels,scores,steps,*,fit_end=27,budget=10,min_known=20,min_each_class=5,bins=10):
    """Fit only on development step subset, then compare raw/calibrated held-out policies."""
    y,p,t=_arrays(labels,scores,steps)
    dev=(t>fit_end)&(t<=34)
    test=t>=35
    cal=fit_development_calibration(y[dev],p[dev],t[dev],fit_end=fit_end,
                                    min_known=min_known,min_each_class=min_each_class)
    prediction=cal.apply(p[test])
    return {"version":"development-calibrated-policy-v1","calibrator":asdict(cal),
            "raw":temporal_policy_audit(y[test],p[test],t[test],budget=budget,bins=bins),
            "calibrated":temporal_policy_audit(y[test],prediction,t[test],budget=budget,bins=bins),
            "rank_comparison": compare_rankings_by_time(y[test],p[test],prediction,t[test],budget=budget),
            "decision_valid":False,
            "note":"Caller must supply pre-development-fit model scores; calibration excludes all test labels. Exploratory only."}
