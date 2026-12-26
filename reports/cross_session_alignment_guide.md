# Four-family calendar endpoint falsification (M2721–2728)

Actual-source, private retrospective data-quality control. Four official market reference families have different observation calendars; a table can look complete because stale quotes were carried forward and can produce artificial zero changes. Even exact current labels are insufficient when earlier endpoints differ. Not a co-trading, return, causal or historical availability model.

## Gates
| Milestone | Outcome/value |
|---|---|
| M2721 | Re-admit existing exact official H10, ECB, Treasury archival/current and NY Fed pins; preserve source-specific rights/notice, no new network. |
| M2722 | Four distinct native daily reference metrics exact rational units: H10 nominal broad index, ECB USD/EUR, Treasury 10y−2y annual bp and clean SOFR−OBFR annual bp. No pooling or return claim. |
| M2723 | Fixed windows of union native date labels, including explicit nondisplayed observations; no reconstruction of exchange/session closure calendar or common close time. |
| M2724 | Hypothetical as-of label carry max1/3/5 calendar days versus exact four-family same-date presence; count falsely fresh complete rows and stale fields. No release-clock/actual forward-fill capability. |
| M2725 | Count synthetic zero changes from identical repeatedly carried endpoint separately from equal values on distinct observed endpoints, calendar previous day with complete hypothetical panels. |
| M2726 | Same current exact joint date; compare each family's own nearest preceding valid date vs joint common previous date up to 5 calendar days, endpoint mismatches and exact direction flips. Adjacent union predecessor separately counted. |
| M2727 | Fixed same-window support and span counts, no variable-horizon equivalence or causal return inference; negative findings retained. |
| M2728 | Two exact final actual private receipts and existing-file verification; 16 generated tests passed and lint; no raw data, financial values or commercial certification. |

## Sources and timing

- [Federal Reserve Board H10 nominal broad dollar index](https://www.federalreserve.gov/releases/h10/summary/jrxwtfb_nb.htm), [technical Q&A](https://www.federalreserve.gov/releases/h10/h10_technical_qa.htm), [disclaimer](https://www.federalreserve.gov/disclaimer.htm). Source Board of Governors of the Federal Reserve System. H10 is a weighted nominal dollar index, not the ECB USD bilateral exchange rate; observation labels with ND and historical revisions. Existing capture receipt SHA 04f93700f0b2334640ca0e6e2435c83946fe5dbf4bd24133eac62c143335c5ba.
- [ECB euro reference exchange rates](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html): USD per EUR reference, not executable price; distinct local observation calendar and publication times. ECB receipt 9a3773504b8fa2394e4529e16ee9ad1514023c0aa2b85a7d21d82c6b22b9cbe8.
- [US Treasury daily nominal par yield curves](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve): same-day 10y−2y nominal annual percentage spread in bp, not asset price/holding return. Existing archival and 2025/26 current exact native capture receipts.
- [NY Fed SOFR](https://www.newyorkfed.org/markets/reference-rates/sofr/), [OBFR](https://www.newyorkfed.org/markets/reference-rates/obfr), [terms](https://www.newyorkfed.org/privacy/termsofuse). Secured and unsecured overnight reference rates, clean joint effective-date spread only. Receipt a48999afc9df269fde3f04a3fe1c3040ec1bd4fd4d6f4feacb5cf4eb06aeee70. SOFR and OBFR data are subject to the Terms of Use at newyorkfed.org. The New York Fed bears no responsibility for QuantAI's publication of these data, does not sanction or endorse republication, and assumes no liability for your use.

All sources were retrieved in previously verified captures with source-specific usage and attribution requirements. NYFed upstream third-party terms remain unresolved; Treasury/ECB/H10 terms distinct; no commercial clearance, raw distribution or actual financial values in guide. Actual aggregate receipts local/private. Source date != time known to user, latest revised snapshots != original as-issued vintages. No closure-date calendar verified.

Native date union fixed 2019–21, 2022–24, 2025–Dec18 2026, and only within-window values available. Four positive/negative metric directions have distinct meanings and units. Carry control latest valid label no later than target with max age 1/3/5 calendar days; hypothetical retrospectively label-based, not application feature. Naive completeness all four fields present even if stale; exact date criterion all four source labels equal target. Synthetic zero = same native source endpoint at target and preceding calendar day; separately count equal numeric value on distinct endpoints. Calendar previous date may be weekend; synthetic carried observations not actual transactions or observed zero changes. Both date panels hypothetically complete for zero control.

Exact-current comparison restricts all four same observation date. Common previous date = preceding exact common date within five calendar days and same window, not necessarily adjacent union label. Own preceding date = each series' preceding numeric clean observation. Same target but potentially different earlier effective dates; compare signs of differences only (no unit pooling, no magnitude correlations, no returns interpretation). A sign flip includes zero versus nonzero; not necessarily opposite signs. Record consecutive calendar span of joint pair and whether previous joint equals immediately previous union label; no assumption daily calendar or simultaneous source closing times. No historical availability or causal claim.

## Actual aggregate control findings

Fixed union targets 784/782/513; exact four-family same-date 735/739/485. With max5 calendar-day carry, naive complete783/782/512, falsely fresh48/43/27 (118 total) despite appearing complete. Even max1 carry gives false freshness23/14/14. Max5 fills can create synthetic zero changes across each family (not evidence of stable reference). Same current exact pair support 734/738/484, all joint previous gaps <=5. Prior joint date adjacent native union 694/700/460. Own vs joint earlier endpoint differs for at least one family on 38/36/23 exact-current pairs (97 total), with sign differences on 14/14/7 (35 total); ECB own date mismatch most common. Even though current dates match, changing previous endpoint semantics is enough to change measured directions. Same-target pair horizon includes 1–5 calendar days, do not call every change a one-day move. This is practical falsification of naive row-date alignment and demonstrates why source-date lineage should accompany each field. It does not show all asynchronous models are wrong, which calendar is best or any financial effect. Actual aggregate financial/source-dependent metric values remain private.

## Offline replay

Already captured private source roots H10, ECB, Treasury original/current and NYFed; no download. Project environment:

    python -I -B scripts/audit_cross_session_alignment.py --h10-source-dir PRIVATE_H10 --ecb-source-dir PRIVATE_ECB --archival-source-dir PRIVATE_TREASURY_ARCHIVE --current-source-dir PRIVATE_TREASURY_CURRENT --nyfed-source-dir PRIVATE_NYFED --receipt NEW_RECEIPT.json

Repeat new local receipt, verify existing using --verify-sha256 b2bffb2fa98bbc14a706449eb4486dc4a8805c805b20400b303f218fe454653e. Two final actual receipts byte-identical, canonical interior 9840150f9373a64b1e4a51e3a5565ff4747ea127c32734016d74cfd791d5080a. Focused generated tests 16 passed and Ruff clean. No trading action, forecast, historical as-issued evidence, independent execution price or commercial certification.
