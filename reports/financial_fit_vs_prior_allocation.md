# Risk Studio fit-sample versus prior-only allocation

Audit Q181: the full-sample selected portfolio and displayed frontier
are historical fit diagnostics, not realized or forward-tested
performance. The main Risk Studio payload remains backward compatible;
its visible labels now say fitted sample mean, risk and Sharpe, and
explain that the rolling risk/stress windows also use full-sample fitted
weights. The prior-only risk forecast widget is separate and uses
fixed equal weights, not the fitted allocation.

A distinct local research entrypoint compares three explicitly fixed
allocation methods (equal weight, HRP, min variance), a 120-observation
strict prior training window, 20-observation target cadence, final 252
observations of previously examined **synthetic** panels and 0/10 bp
same-cap proportional friction. The native allocation module checks
each training window and uses self-financing opening trades with
market drift. It does not model actual bid/ask, borrowing, slippage,
taxes, capacity, financing or integer lots. Full-sample fitted metrics
and prior-only replay results have different support and economic
estimands; no fit-vs-replay effect size or strategy promotion follows.

    python scripts/audit_fit_vs_prior_allocation.py --input apps/web/public/data/returns/equity_sectors.json --expected-input-sha256 94700a9478c21ccc959544774de32b658dff8b920cbdad38b258033b4d03ff6c
    python scripts/audit_fit_vs_prior_allocation.py --input apps/web/public/data/returns/crypto_majors.json --expected-input-sha256 f3864f7d95d1e4d0217dbb9e64f32830d7c2fb0c412be35b2bf3732cd44800e9

Actual native replay witness on the exact public inputs, at 10 bp:
| Panel | Equal weights | HRP | Min variance |
|---|---:|---:|---:|
| Synthetic equity sectors terminal unit NAV |0.999303|0.999374|0.986848|
| Synthetic crypto majors terminal unit NAV |0.149406|0.173088|0.230667|

Each uses 252 matched replay observations and explicitly prior-only
estimation; these are **not** real-market results, nor untouched synthetic
holdouts. Zero-cost and cost-bearing results are both retained in the local
JSON. Two repeats each were exact (Windows stdout):
equity 7,097 bytes sha e29e6d9ae4243b9f39c35ef57d8ddc73444ce3cf2978af1b534b9cc7f90c7183;
crypto 7,066 bytes sha 368cc122ed2b5f6c83394ce91dc2787a45c0cac290f1e4a45db7b3de5a8f2413.
The committed public data snapshots and historical performance tables
are not regenerated or overwritten. Real authorized holdings, returns,
cost calibration, untouched validation and domain review remain required.
