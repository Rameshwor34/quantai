"""Fixed nonoverlapping volatility-regime probability diagnostic; generated scope only."""

from fractions import Fraction
from math import log


def _bounded(x, low, high):
    if type(x) is not int or not low <= x <= high:
        raise ValueError("invalid bounded integer")
    return x


def regime_review(p):
    if set(p) != {"scope", "block_size", "threshold_bps_squared", "min_group", "blocks"}:
        raise ValueError("unexpected specification")
    if p["scope"] != "fictional_volatility_regime":
        raise ValueError("generated scope only")
    n = _bounded(p["block_size"], 2, 100)
    threshold = _bounded(p["threshold_bps_squared"], 1, 10**10)
    minimum = _bounded(p["min_group"], 1, 1000)
    blocks = p["blocks"]
    if not isinstance(blocks, list) or not 6 <= len(blocks) <= 1000:
        raise ValueError("invalid block count")
    admitted = []
    previous = None
    # Mean squared zero-target simple returns, not sample variance or annualized volatility.
    for row in blocks:
        if set(row) != {"start", "end", "observed", "role", "simple_return_bps"}:
            raise ValueError("unsupported block fields")
        left = _bounded(row["start"], 0, 10**9)
        right = _bounded(row["end"], 1, 10**9)
        observed = _bounded(row["observed"], 1, 10**9)
        if right - left != n or observed < right or previous is not None and left != previous:
            raise ValueError("require exact consecutive nonoverlapping source blocks")
        previous = right
        if row["role"] not in ("development", "evaluation"):
            raise ValueError("invalid era")
        returns = row["simple_return_bps"]
        if not isinstance(returns, list) or len(returns) != n:
            raise ValueError("incomplete block")
        values = [_bounded(v, -10000, 100000) for v in returns]
        moment = Fraction(sum(v * v for v in values), n)
        admitted.append((left, right, observed, row["role"], moment >= threshold))
    ev_start = next((i for i, row in enumerate(admitted) if row[3] == "evaluation"), len(admitted))
    if not 4 <= ev_start < len(admitted) - 1 or any(r[3] != "evaluation" for r in admitted[ev_start:]):
        raise ValueError("one chronological development/evaluation boundary required")
    cut = admitted[ev_start][0]
    # At each issue, next block's event is unknown; prior block must already be observed.
    groups = {False: [0, 0], True: [0, 0]}
    for prev, target in zip(admitted[: ev_start - 1], admitted[1:ev_start]):
        if prev[2] > target[0] or target[2] > cut:
            continue
        groups[prev[4]][0] += 1
        groups[prev[4]][1] += int(target[4])
    total = sum(v[0] for v in groups.values())
    events = sum(v[1] for v in groups.values())
    if total == 0:
        raise ValueError("no admissible development pairs")
    baseline = Fraction(events + 1, total + 2)
    probs = {k: Fraction(c[1] + 1, c[0] + 2) for k, c in groups.items() if c[0] >= minimum}
    # Explicit Laplace smoothing fixed before evaluation, no model fitting on later blocks.
    rows = []
    withheld = 0
    for prev, target in zip(admitted[ev_start - 1 : -1], admitted[ev_start:]):
        if prev[2] > target[0] or prev[4] not in probs:
            withheld += 1
            continue
        prediction = probs[prev[4]]
        rows.append((target[0], int(target[4]), prediction))
    buckets = {}
    for _, y, prob in rows:
        idx = min(int(prob * 5), 4)
        bucket = buckets.setdefault(idx, [0, 0, Fraction(0)])
        bucket[0] += 1
        bucket[1] += y
        bucket[2] += prob

    def scores(predictions):
        if not rows:
            return None
        brier = sum((pred - y) ** 2 for (_, y, _), pred in zip(rows, predictions)) / len(rows)
        ll = -sum(log(float(pred if y else 1 - pred)) for (_, y, _), pred in zip(rows, predictions)) / len(
            rows
        )
        return {"brier": str(brier), "log_loss": ll}

    return {
        "scope": p["scope"],
        "event": "next block mean squared return >= fixed threshold",
        "threshold_bps_squared": threshold,
        "frozen_development_cut": cut,
        "development_pairs": total,
        "development_groups": {
            str(k): {"count": v[0], "events": v[1], "probability": str(probs[k]) if k in probs else None}
            for k, v in groups.items()
        },
        "baseline_probability": str(baseline),
        "evaluation_support": len(rows),
        "evaluation_withheld": withheld,
        "conditional_scores": scores([row[2] for row in rows]),
        "prevalence_baseline_scores": scores([baseline for row in rows]),
        "reliability_bins": [
            {
                "bin": i,
                "count": v[0],
                "events": v[1],
                "mean_prediction": str(v[2] / v[0]),
                "frequency": str(Fraction(v[1], v[0])),
            }
            for i, v in sorted(buckets.items())
        ],
        "rows": [{"issue": t, "event": y, "probability": str(prob)} for t, y, prob in rows],
        "empirically_validated": False,
        "policy_signal": False,
    }
