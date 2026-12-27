# Financial audit B7 — raw close/share-volume compatibility and missing liquidity

Q112 and Q122; Q006 total-return source lineage and all real campaign
outcomes remain blocked. The original legacy mode remains exactly
the historical path, including any original missing-volume assumption.
It is not the strict research mode.

## Actual change in the model and cost builders

The existing compute_features, cost_inputs, and make_long_frame
take an explicit optional nonlegacy liquidity basis:

- liquidity_basis="raw_close_share_volume",
  raw_liquidity_close=<separate contemporaneous unadjusted close frame>,
  liquidity_currency="USD" (or the declared common currency) and
  volume=<actual reported share volume frame>. Both axes must exactly
  match the feature close frame. Reject nonfinite/negative/fractional
  observed share volume and invalid price. Multiply only the separately
  supplied raw close by reported share units; changing the adjusted
  close frame alone cannot change the proxy.
- liquidity_basis="unavailable": no raw operands or declared currency.
  Missing liquidity stays missing, not zero; both ADV and the
  liquidity-dependent feature are unknown.

This is a **close-price × share-volume notional proxy**, not actual
aggregate traded notional, depth or executable capacity. The supplied
raw prices are declared in one common currency; no inferred cross-currency
conversion, issuer mapping or vendor adjustment truth. The existing source
admission and date/FX requirements remain necessary. Positive volume does
not imply tradability. A reported zero and missing support are distinct,
and neither supplies positive liquidity for a strict volume-dependent
signal or cost input.

The new ADV-z (the existing named centered log-notional feature) requires
all 63 expected current/trailing observations positive; strict ADV for
execution-bar t requires 21 positive observations through t-1. No future,
skip-gap, imputation or adjusted-close-times-raw-volume substitution.
The nonlegacy long frame carries explicit observed/positive/proxy
feature/prior ADV support flags and declared basis/currency. The existing
tabular OOF learner enforces liquidity support if ADV-z is a selected
feature, even if an unsupported feature were accidentally filled with
zero. An explicitly price-only model is a different design; it does not
magically acquire executable volume. The LSTM sequence path deliberately
rejects a strict long frame rather than recomputing legacy features or
silently treating missing sequence history as zero.

## Reproduction and limits

Synthetic hand oracle: sum(raw_close[t-21:t] * share_volume[t-21:t])/21
equals the strict execution ADV at t; the output is invariant to a
separate adjusted feature close rescale. An observed zero at day 70 and
missing volume at day 71 cause the full strict trailing windows to
withhold; prefix truncation gives exactly identical prior features.
A tabular ridge OOF witness scores only strict supported rows and
abstains until a missing value has exited its full feature window.

A fresh read-only check of the desktop historical panel confirmed only
date, ticker, close and volume columns; a read-only inventory of all
existing primary price-cache parquet headers likewise found no separate
raw close field, nor contemporaneous raw volume lineage. The licensed historical
source cannot be reclassified as raw, tradeable or causal. No real
model campaign was rerun and no raw or derived private results were
uploaded. The existing
[matched notional compatibility investigation](../src/quantai/data/equity_vendor_notional_compatibility.py)
does not replace independently admitted raw price/volume and FX evidence.

All 32 focused tests passed, including the six existing leakage test files
in a CPU-only restored environment with bounded thread counts. A separate
baseline-code comparison reproduced the exact legacy features,
cost inputs and long frames for both present and absent volume, including
missing price/volume observations. The strict research mode is a new
experimental lane; actual dated raw/compatible source operands and
independent rights and execution evidence remain required.
