"""BTC-X: illicit-transaction graph models on the Elliptic-style protocol.

Train t 1-34, test t 35-49, drift marker at t = 43. Analysis only; no claims about
individuals. Synthetic demo graph is licence-safe and contains no Elliptic rows.
"""

from quantai.btcx.data import BtcxGraph, load_btcx, load_btcx_from_frames, oriented_edges
from quantai.btcx.protocol import (
    PROTOCOL,
    binary_metrics,
    evaluate_test_predictions,
    run_btcx_benchmark,
    train_and_score,
)

__all__ = [
    "PROTOCOL",
    "BtcxGraph",
    "binary_metrics",
    "evaluate_test_predictions",
    "load_btcx",
    "load_btcx_from_frames",
    "oriented_edges",
    "run_btcx_benchmark",
    "train_and_score",
]
