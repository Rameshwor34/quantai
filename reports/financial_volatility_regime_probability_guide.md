# Q139: Prior-only volatility-regime probability calibration

    python scripts/audit_volatility_regime_probability.py --input scripts/fixtures/volatility_regime_probability.synthetic.json

The input has exact consecutive nonoverlapping abstract blocks of simple returns in basis points, each with a separate observed clock. The fixed event is the next block mean squared return (around zero, not sample variance or annualized volatility) at least the stipulated threshold. There is one contiguous development/evaluation split. A prior block unavailable at issue time is withheld. Development pairs require both causal prior availability and the target observed by the freeze cut.

The example freezes two conditional event-frequency estimates (the previous completed block is above or below threshold), smoothed with a stipulated Beta(1,1) prior, and a pooled development prevalence baseline with the same smoothing. Insufficient group counts abstain. The future evaluation cannot alter the frozen estimates or threshold. Exact Brier scores, natural-log loss and fixed equal-width probability reliability bins use the same retained rows as the baseline. Counts and abstentions are separate.

Nine development pairs gave conditional probabilities 1/2 and 4/7 and pooled 6/11. Five of six later fictional blocks were supported. Conditional Brier 131/490 vs pooled 158/605, with log loss approximately .7281 vs .7155: the conditional method is worse on this toy comparison. Reliability support is just five observations, not a statistically informative estimate.

No actual macro regimes, meaningful market sample, predictive performance, economic conclusions or trading-policy recommendation are implied. A real preregistered calibration study must select independently justified event, observation clocks, threshold and future data rights, evaluate confidence/uncertainty accounting for temporal dependence, and distinguish predictive validity from actionable economics.
