"""Demonstrate the dated mandate transition using explicitly fictional data."""

import json
from dataclasses import replace

import numpy as np
import pandas as pd

from quantai.portfolio.benchmark_mandate import MandateLimits, MandateSnapshot, exposure_matrix
from quantai.portfolio.dated_mandate_review import MandateVersion, dated_mandate_review


def main():
    rng = np.random.default_rng(915)
    idx = pd.date_range("2020-01-01", periods=16, tz="UTC")
    cols = list("ABCD")
    returns = pd.DataFrame(
        rng.normal(size=(len(idx), 4)) * [0.003, 0.02, 0.012, 0.035], index=idx, columns=cols
    )
    obs = pd.Series(idx + pd.Timedelta(hours=12), index=idx)
    classes = pd.DataFrame(
        {
            "sector": ["s1", "s1", "s2", "s2"],
            "country": ["x", "y", "x", "y"],
            "currency": ["u", "v", "u", "v"],
        },
        index=cols,
    )
    groups = exposure_matrix(classes, returns.columns).index
    a = MandateLimits(
        (0, 0.8),
        0.20,
        0.035,
        252,
        "USD",
        pd.Series(0.0, index=groups),
        pd.Series(0.8, index=groups),
        pd.Series(0.12, index=groups),
    )
    b = replace(
        a, max_name_active=0.03, max_tracking_error=0.015, group_max_active=pd.Series(0.04, index=groups)
    )
    c = replace(b, max_name_active=0.015)
    versions = [
        MandateVersion("M1", None, idx[0], idx[0] - pd.Timedelta(hours=1), a),
        MandateVersion("M2", "M1", idx[10], idx[10] - pd.Timedelta(hours=1), b),
        MandateVersion("M3", "M2", idx[12], idx[12], c),
    ]
    snapshots = [
        MandateSnapshot(
            issue,
            pd.Series(0.25, index=cols),
            issue,
            issue - pd.Timedelta(hours=1),
            "1" * 64,
            classes,
            idx[0],
            idx[0] - pd.Timedelta(hours=1),
            "2" * 64,
        )
        for issue in idx[[8, 10, 12, 14]]
    ]
    r = dated_mandate_review(
        returns,
        return_observed_at=obs,
        expected_return_labels=idx,
        snapshots=snapshots,
        versions=versions,
        lookback=6,
    )
    print(json.dumps(r, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
