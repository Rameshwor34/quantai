# Prior funding-basis location/scale sensitivity (M2681–2688)

Existing real New York Fed SOFR and OBFR effective-date data: local descriptive funding-reference benchmark, not a trading signal, operational market-stress alert, calibrated risk metric or price forecast. Distinct from source coverage study and prior cross-asset returns work. Practical question: does a fixed absolute deviation threshold behave similarly to an adaptive robust threshold when the historical basis is locally near-constant or changes scale?

## Eight acceptance gates

| Milestone | Evidence/value |
|---|---|
| M2681 | Re-admit exact private NY Fed two-source receipts and rate rows, preserve official terms/notice and upstream rights; no network or fees. |
| M2682 | Native union of effective date labels; pair same-date secured/unsecured rates only; exclude flagged/revised/percentile-missing or unmatched, no business-calendar reconstruction. |
| M2683 | Fixed 40 consecutive native union labels ending lag2 or lag5 before target; reject any incomplete prior support rather than compressing known gaps; no target/intervening labels in fit. |
| M2684 | Exact rational prior median and MAD of signed annual-bp basis (SOFR−OBFR); current absolute deviation. Zero MAD handled explicitly, no division by zero. |
| M2685 | Fixed >5bp threshold versus strict >3×max(MAD,floor0/1/2bp), primary floor1. Comparison only, no tuned scale, standard-deviation conversion or calibrated event/recommendation. |
| M2686 | Component SOFR and OBFR separate prior median/MAD floor1 flags, exact 2×2×2 basis/component joint partition; distinguish common level vs basis deviation without assuming causal event. |
| M2687 | Fixed windows and exact common target support across lags/all rules; calendar-year delete minimum100 retained, no inference; negative floor, lag and regime instability retained. |
| M2688 | Two actual byte-identical private receipts and existing-file verification; 23 tests and lint passed; no raw records or financial values published. |

## Source and scope

Source: Federal Reserve Bank of New York [SOFR](https://www.newyorkfed.org/markets/reference-rates/sofr/), [OBFR](https://www.newyorkfed.org/markets/reference-rates/obfr), [reference methodology](https://www.newyorkfed.org/markets/reference-rates/additional-information-about-reference-rates), [API](https://markets.newyorkfed.org/static/docs/markets-api.html), [terms](https://www.newyorkfed.org/privacy/termsofuse). SOFR secured Treasury repo overnight reference, OBFR unsecured overnight funding composite; annual percentage units represented exact bp. Basis is descriptive difference across distinct funding markets, not executable spread, asset return, implied liquidity stress or forecast. Next-business-day publication times differ between series; revisions possible. Current historical data capture made Dec26 2026. User source data rights include third-party restrictions (including upstream DTCC concerns). All actual derived financial values/receipts remain private; no raw redistribution or commercial clearance.

SOFR and OBFR data are subject to the Terms of Use at newyorkfed.org. The New York Fed bears no responsibility for QuantAI's publication of these data, does not sanction or endorse republication, and assumes no liability for your use.

Existing receipt SHA a48999afc9df269fde3f04a3fe1c3040ec1bd4fd4d6f4feacb5cf4eb06aeee70; SOFR raw SHA 8e87c37cb9cfb8fb119baa3c8ca9dae5d473102a7d7b4b29f3b98c2222eaeb6f; OBFR raw SHA 01b82061470e0d53db30d5a6a6a4d28afc055e3bc068e71b9067ace2c4472341. No new fetch, no commercial endorsement. Native finalized current snapshot is not first-issue historic data, capture-only as-issued support zero.

## Fixed method

Union of existing native effective-date labels, require same-date rates and clean flags. No filling unmatched observations or claiming all official business days are represented. If both sources omit a date, it is not a union label; thus completeness is of captured native union only. For target union position i, prior 40 consecutive union labels ending i−L, L=2 primary and L=5 sensitivity. Every point and target must be clean; never compress known unmatched/flagged labels. This lag is observation label only and not verified historical publication clock. Use exact signed annual bp basis and robust median/MAD. Current absolute deviation from prior median; flags are strict greater than fixed5bp or 3×max(MAD,floor), floor0/1/2bp; equality not flagged. Floor0 can yield threshold zero when historical basis is exactly constant, then any nonzero deviation flags; not a model of probability. No 1.4826 normal conversion or Gaussian interpretation. Floor1 primary is a fixed arbitrary diagnostic choice, not optimized or certified. Separately compute component rate median/MAD and same floor1 threshold flags; full joint partition basis/SOFR/OBFR. Basis can differ when neither component flags and both component rates can move together without unusual basis. No causality or financial alert.

Fixed chronological windows 2019–21, 2022–24, 2025–23Dec2026. Compare lag2/lag5 on same overlapping target support. Delete each native calendar year from paired summary, minimum100 retained; not a confidence interval. Current observed deviations used ex-post only. Earlier data already examined in source work, no independent holdout.

## Actual coverage and qualitative outcome

2,003 native union labels and 1,988 clean paired observations, 11 unmatched labels and four flagged/missing-percentile states. Fixed windows union 756/751/496; clean paired748/747/493. Prior strict windows own support lag2 443/551/373, lag5 443/548/373, common 425/536/364. This sizable exclusion size is not a market-data error rate: each native unmatched/flagged label can invalidate multiple overlapping prior windows. Do not treat captured union as exchange holiday calendar.

Historical near-constant basis occurs more frequently in earlier and middle periods than later. Unfloored robust MAD rule flags substantially more deviations in some periods, while the floor makes a material change. Fixed5bp vs primary adaptive threshold rule ordering reverses across periods; later the fixed threshold can flag more than adaptive. Component joint partitions include both basis-only and component-only cases, so basis alerts cannot be equated with general rate-level instability. Lag5 changes some classifications even with same target support. Year-deletion ranges can span both directions, indicating finite-support sensitivity; no threshold or lag promoted as better, and no calibrated stress alert. Exact private receipt preserves threshold counts, zero-MAD counts, component partitions and negative results, not publicly shared financial metrics.

## Private offline replay

Use project Python environment and original private folder containing exact NY Fed two JSON payloads and capture receipt. Command:

    python -I -B scripts/audit_funding_basis_scale.py --nyfed-source-dir PRIVATE_NYFED --receipt NEW_RECEIPT.json

Repeat in distinct fresh private output; verify existing receipt with --verify-sha256 0e4cd3ad58fe50fea1bb556806502f572948b5be2a75ca09f38bc91dd9104af5. Two actual receipts byte-identical with that SHA; canonical interior 7af73580fa4fa61015cfdaf915ad3fe2e734a0213bd9f945a69f6d8dc86e49aa. 23 generated tests pass and Ruff clean. Not a new source, actual prices/returns, historical as-issued evidence, statistical finding, financial recommendation or live-order capability.
