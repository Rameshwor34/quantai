# Q231: Intraday execution benchmark review

Run the fictional local fixture:

    python scripts/audit_intraday_benchmark.py --input scripts/fixtures/intraday_benchmark.synthetic.json

Each event has a unique identity and a fixture-relative millisecond timestamp, observed clock, common instrument, currency and venue. The declared half-open review window must have closed by the evidence cut. Explicit completeness and auction-exclusion stipulations are required; these are *not* proof of real source completeness or actual session eligibility.

Market VWAP = sum(eligible observed trade price x trade lots) / total eligible trade lots. Midquote TWAP = sum(midpoint x covered milliseconds) / covered milliseconds, where midpoint = (bid + ask)/2. TWAP requires exact nonoverlapping coverage without gaps. Late observations withhold the relevant comparator. This differs from execution-price VWAP and unweighted sampled quote average.

The fixture yields VWAP 108 minor units, quote TWAP 106, fill average 107 (six observed of ten intended lots), and three minor units fees. For a buy, relative filled-only cost is fill gross minus comparator times filled lots plus fees; a sell reverses the price difference but still adds fees. The fixture therefore has -3 minor units vs VWAP and +9 minor units vs TWAP. This opposite result is not evidence of execution skill. Four residual lots are unpriced: whole-intent cost is explicitly unavailable.

To use real market observations would require separately approved rights-cleared timestamped trade and quote coverage, dated auction/session rules, independent fill reconciliation and evidence of actual availability. No such data, account access, market connectivity, execution or real-world benchmark result is provided.
