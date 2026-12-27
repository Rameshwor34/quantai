# Q055/Q156 — frozen December 2026 CPI release proxy, genuinely future outcome

This is a deliberately narrow prospective follow-through to the [actual retrospective 2024–2025 release-gap diagnostic](financial_bls_2025_release_gap_surprise.md), not a strategy trial, market-consensus forecast or investment recommendation. One future observation will not establish accuracy, significance, equivalence, risk-adjusted return or statistical superiority. The two simple proxy rules are fixed now and both will be scored against the same first encountered eligible document; no favorable option selection or retuning after observation.

## Frozen public inputs and decision clock

BLS's [January 2027 official schedule](https://www.bls.gov/schedule/2027/01_sched_list.htm) and [CPI release schedule](https://www.bls.gov/schedule/news_release/cpi.htm), checked 27 December 2026, list December 2026 CPI for Wednesday **13 January 2027 08:30 ET** (13:30 UTC, 19:15 Nepal). This is a scheduled time subject to revision, not proof of a future release. The latest currently observed CPI document before the freeze is **November 2026**, not the target. Target outcome in the plan is null and access false.

Three earlier consecutive native month headline facts were checked in official BLS PDF and HTML forms at declared review UTC 2026-12-27T17:53:46+00:00:

| Earlier month | Document ID | Documented embargo ET | CPI-U seasonally adjusted one-month change |
|---|---|---|---:|
| September 2026 | USDL-26-1574 | Oct 14, 08:30 EDT | +60 bp ([PDF](https://www.bls.gov/news.release/archives/cpi_10142026.pdf#page=1), [HTML](https://www.bls.gov/news.release/archives/cpi_10142026.htm)) |
| October 2026 | USDL-26-1685 | Nov 10, 08:30 EST | +40 bp ([PDF](https://www.bls.gov/news.release/archives/cpi_11102026.pdf#page=1), [HTML](https://www.bls.gov/news.release/archives/cpi_11102026.htm)) |
| November 2026 | USDL-26-1764 | Dec 10, 08:30 EST | −10 bp ([current PDF at review](https://www.bls.gov/news.release/pdf/cpi.pdf), [current HTML at review](https://www.bls.gov/news.release/cpi.nr0.htm)) |

The two archived PDFs' current reported values match the respective HTML and are also reflected as prior-month values in the current November HTML/PDF. The November URL is mutable; the factual transcribed value, release ID, horizon, scope and document clock are fixed in the plan, not original historical raw bytes. BLS [public-domain source attribution](https://www.bls.gov/opub/copyright-information.htm) applies to these factual numeric government records; no copyrighted graphics or copied release bodies are bundled. No later revised CPI, licensed market consensus or third-party data are substituted.

The exact frozen plan is [bls_cpi_dec2026_proxy_frozen.public.json](../scripts/fixtures/bls_cpi_dec2026_proxy_frozen.public.json). SHA-256:

`67d55be4e5e2f80fcf6fbc95f7a0a9ea461dfa945f7eb99a29a5cc5ecaee256b`

Two prespecified simple expectations in rounded headline basis points (not probabilities, not market consensus):

- Persistence: **−10 bp** (−0.1% monthly).
- Mean of September, October, November: **+30 bp** (+0.3% monthly).

Explicit arithmetic verification computes these from the fixed three facts. The declaration was prepared before the scheduled target release and is published in this separate review commit. The immutable content digest and externally hosted Git commit identity are independently checkable anchors when observed before the release; the plan itself does not authenticate a timestamp, notary, external reviewer, first-availability evidence or independent outcome custody. Do not claim a public registration service or statistical skill. The true target is bounded to one native seasonally adjusted CPI-U all-items monthly change rounded to 0.1 percentage point.

## Separate future outcome protocol

On or after the actual official embargo (scheduled January 13), check official BLS current release PDF and HTML or matching archived copies. Require exact title/target month, document ID, embargo UTC/ET and same one-month headline in both official forms. Record the first encountered matching document, review UTC clock, source URLs, declared content cross-check and separate outcome digest. Neither a document embargo nor the first encountered copy proves actual first publication/receipt or nonrevision. Do not scrape an unpublished result, infer from interim forecasts, select a favorable later revision, or obtain a licensed consensus. If the release is delayed, hold the plan unchanged and record actual documented schedule difference; if not available, retry; an officially absent or two-month-only target is withheld, not filled or scored.

Write a **separate** outcome observation artifact after the source is public; never edit the frozen plan or substitute another target. Outcome schema `quantai.bls-cpi-proxy-outcome-observation-v1` binds the original plan digest and study ID, target month, official-public-observation declaration, status, documented embargo, release ID, exact PDF & HTML URLs, edition, observed_at_utc and one-month headline (or explicit null). Missing/incompatible target status withholds both scores. Calculations for each fixed proxy: signed actual minus forecast, absolute error and squared error in bp/bp². Report both, regardless of sign, and preserve the source observation and exact outcome digest. No tuning or benchmark change, no forecast accuracy inference from one result. The scoring function structurally validates the declaration; it does not itself acquire documents or authenticate their source/receipt, so independently verify official pages before entering actual facts.

Local inspection of the fixed plan:

```text
python -I -B scripts/review_bls_prospective_proxy.py --plan scripts/fixtures/bls_cpi_dec2026_proxy_frozen.public.json
```

Eventual evaluation with separately pinned observed outcome:

```text
python -I -B scripts/review_bls_prospective_proxy.py --plan scripts/fixtures/bls_cpi_dec2026_proxy_frozen.public.json --outcome <new-official-observation.json> --outcome-sha256 <independent-observation-pin>
```

Generated tests exercise a clearly fictional target, wrong target/pin/URL, premature source review, horizon change and altered schedule; synthetic outcomes require explicit test-only API opt-in and are refused by the actual CLI. No actual target value is in the test or plan. At this milestone no target outcome has been obtained or scored; no future result is claimed.

Q055/Q156 remain partial: the two proxy rules and exact public fact inputs are now genuinely frozen in advance of the scheduled future target, but result acquisition, independent timestamp/custody verification, actual observation timing, a large prospective study and any market-consensus/economic benefit remain unresolved. No paid resources or trading.

Verification at B44 base dbb939b95af69d0ba777562eef9b2f87d1d33f7c: 10 focused frozen-plan/fictional-outcome tests, 44 total passing including existing BLS source and release-gap controls; Ruff clean. One prior plan-pin transcription typo was caught before publication and corrected to the actual unchanged source-plan hash. No outcome accessed or scored. Full hosted CI not triggered.
