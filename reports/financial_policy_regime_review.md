# B55 — Q053: distinguish quoted policy instruments and operating regimes

**Status: partial evidence gate, not completion.** Audit PDF p. 13, Q053 (D/P1) calls for preserving BIS metadata and comparing only comparable policy regimes. The earlier national BIS audit correctly preserves definitions but computes mechanical differentials, which cannot be interpreted as instrument-equivalent policy rates. This addition is a separate strict, opt-in review lane; the earlier audit and its pinned receipts remain unchanged.

## Actual primary-document witnesses

Six US and euro area settings, selected specifically to illustrate two known non-equivalences, not an exhaustive or held-out sample. Percentages are quoted annual rates; the Fed midpoint is derived from the range, not the effective federal funds rate (EFFR). IORR/IOER, IORB and the ON RRP offering rate are distinct administered instruments. Announcement and effective dates are separate; neither certifies an original data receipt timestamp.

| Authority | Announcement → effective | Official settings (annual %) |
| --- | --- | --- |
| Federal Reserve | [15 → 16 Mar 2020](https://www.federalreserve.gov/newsevents/pressreleases/monetary20200315a1.htm) | Target 0–0.25; IORR and IOER 0.10; ON RRP 0 |
| Federal Reserve | [16 → 17 Jun 2021](https://www.federalreserve.gov/newsevents/pressreleases/monetary20210616a1.htm) | Target 0–0.25; IORR and IOER 0.15; ON RRP 0.05 |
| Federal Reserve | [28 → 29 Jul 2021](https://www.federalreserve.gov/newsevents/pressreleases/monetary20210728a1.htm) | Target 0–0.25; single IORB 0.15; ON RRP 0.05 |
| ECB | [6 → 12 Jun 2024](https://www.ecb.europa.eu/press/pr/date/2024/html/ecb.mp240606~2148ecdb3c.en.html) | Deposit 3.75, main refinancing 4.25, marginal lending 4.50 |
| ECB | [12 → 18 Sep 2024](https://www.ecb.europa.eu/press/pr/date/2024/html/ecb.mp240912~67cb23badb.en.html) | Deposit 3.50, main refinancing 3.65, marginal lending 3.90 |
| ECB | [17 → 23 Oct 2024](https://www.ecb.europa.eu/press/pr/date/2024/html/ecb.mp241017~aa366eaf20.en.html) | Deposit 3.25, main refinancing 3.40, marginal lending 3.65 |

Crosschecks: Fed June and July [implementation-note PDFs, June](https://www.federalreserve.gov/monetarypolicy/files/monetary20210616a1.pdf) and [July](https://www.federalreserve.gov/monetarypolicy/files/monetary20210728a1.pdf), [2021 Board policy actions](https://www.federalreserve.gov/publications/2021-ar-record-of-policy-actions-of-the-board-of-governors.htm); ECB [official interest-rate history](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/key_ecb_interest_rates/html/index.en.html), [March 2024 framework decision](https://www.ecb.europa.eu/press/pr/date/2024/html/ecb.pr240313~807e240020.en.html), [July unchanged settings](https://www.ecb.europa.eu/press/pr/date/2024/html/ecb.mp240718~b9e0ddd9d5.en.html). Numeric facts only, source acknowledged; no third-party market series. ECB policy releases explicitly allow reproduction with attribution. US framework context: [Federal Reserve official account](https://www.federalreserve.gov/monetarypolicy/policy-normalization-discussions-communications-history.htm).

**Euro area arithmetic:** the earlier BIS report documented the provider's September 2024 MRO→DFR splice at −75 bp. Independently, the ECB's published DFR declined 25 bp, MRO declined 60 bp, and the MRO-minus-DFR spread narrowed from 50 to 15 bp (−35 bp). The cross-instrument level difference is therefore −25−50 = −75 bp, not a −75 bp same-instrument rate cut. The MRO change is −25−35 = −60 bp. This is a documentary reconciliation, not a causal decomposition of market returns. The conservative comparative gate withholds all comparisons crossing the operational framework transition, even the same instrument; the above arithmetic is separately labeled as a diagnostic only.

**US:** between the selected March 2020 and June 2021 official settings, the midpoint stayed at 12.5 bp and the IOER quotation rose 5 bp. July 2021 consolidated IORR/IOER into IORB while the selected target range was unchanged. Numerically equal levels do not prove the rates are equivalent instruments. The gate withholds even the target midpoint comparison across the regulatory framework change. Positive control: same post-switch ECB DFR quotation, September→October, −25 bp.

## Reproduce and verify

```bash
python -I -B scripts/audit_policy_regime_review.py
# Optional, only where the exact privately held native capture already exists:
python -I -B scripts/audit_policy_regime_review.py --source-dir <explicit-local-pilot-folder>
```

The default report admits 3 of 8 prespecified endpoint comparisons; 5 withheld, with reasons. It distinguishes source, official dates, authority, instrument and framework, with exact integer 0.01bp ticks. Same-authority/regime endpoint comparison is not continuous history, economic stance equivalence, investment return or a new committee decision.

The optional private path reuses the existing exact BIS archive/receipt verification, references ten explicitly selected daily/monthly labels, preserves each native metadata digest, and compares native quoted values with independently cited official settings. It rejects missing or unreviewed labels, mismatches, different metadata identities, mixed frequencies, distinct authorities/instruments and framework changes. It does not forward fill or guess the source's clock. The only values in comparison results are separately reproducible from the official settings. The historical mechanical BIS report remains a diagnostic, not an admitted comparable-policy-change series.

BIS attribution: Bank for International Settlements (2026), Central bank policy rates, BIS WS_CBPOL 1.0, [metadata](https://data.bis.org/topics/CBPOL), [terms](https://data.bis.org/help/legal). Native bytes/receipt not downloaded anew, not published, and not available on the cloud computer for this run. Generated cases exercise all 10 expected labels and the seven pairwise paths (4 admit, 3 withhold); these are **not empirical native checks**. Laptop connection remains unavailable. Further national instrument episodes and actual native crosschecks, historical source-clock evidence, and downstream integration remain. No foreign-rate equivalence, investment, live trading or as-issued vintage claim.

Actual official CLI canonical body SHA-256: `45387041913278845578577a4122e20299eef1bb1616f8ec5ed5ec48b6c35d14`. Stdout including newline: `b559d65dcd212bf7fa7e2e43e6a8b531a32f38fd6ef35861ab9678694698776e`. Repeated isolated CLI outputs identical. Decimal oracle independently checks all 26 quoted/derived values and the four switch arithmetic identities. Combined legacy BIS and new review tests: 33 passed, including 17 new cases. No modifications to original native BIS code/receipts, historical or prospective CPI holds, or evaluation results.
