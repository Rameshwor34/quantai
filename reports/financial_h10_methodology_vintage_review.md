# Q037/Q059/Q103/Q109/Q117/Q119 — actual H.10 index methodology vintages and source incidents

This review advances the audit's index-rule-vintage, publication/correction, source-version and coverage requirements. The existing [latest-capture H.10 source](fed_h10_broad_reference_guide.md) warned not to splice historical versions; this new lane tests the actual documentary breaks against archived weekly releases. It is not an equity constituent reconstruction, actual tradeable FX portfolio, total-return benchmark, provider-quality certification, market forecast, or genuine as-known historical replay.

## Official documentary change register

Source: Board of Governors of the Federal Reserve System, [technical Q&A](https://www.federalreserve.gov/releases/h10/h10_technical_qa.htm), [January 15, 2019 methodology note](https://www.federalreserve.gov/econres/notes/feds-notes/revisions-to-the-federal-reserve-dollar-indexes-20190115.html), [H.10/G.5 announcements](https://www.federalreserve.gov/feeds/h10.html), and [disclaimer](https://www.federalreserve.gov/disclaimer.htm). The dates and technical metadata are official Board statements. The Board generally permits copying public-domain information but identifies potential non-Board materials, and the H.10 archive notes Bloomberg as an input to some constituent exchange rates. Keep all actual native index levels and precise derived movement estimates in private transient local receipts; no market data or source-derived movement values published here. No legal or commercial clearance, endorsement, source bytes, or underlying currency quote redistribution asserted. The S&P equity methodology rights boundary remains external: its [terms](https://www.spglobal.com/en/terms-of-use) do not establish permission for incorporation into this project; no S&P material or data was imported.

- Announced January 15; effective February 4, 2019. The broad-dollar index definition changed from goods-based weights to goods-and-services weights, with changed composition and a simpler weighting calculation. The existing mnemonic acquired a new semantic meaning. The new official history was recalculated back to January 2006; that does not make its older observation dates contemporaneously available before the change. The old version continued separately with its historic weights through December 31, 2019.
- Announced May 28; effective June 24, 2019. The modern daily broad-dollar index base changed from January 2, 2006 = 100 to the January 2006 monthly average = 100; the announced modern-series scale factor is 1.014163. This is a unit/base change, distinct from the February definition change. The same displayed JAN06=100 caption is insufficient to distinguish them.
- December 16, 2019 weight-table update is recorded separately. This study does not estimate the impact of that update, reconstruct composition weights, or impute an index trade return.

Eight fixed archive week keys, exactly five native weekday labels per table. All eight archive tables and date/footer metadata were checked using the official pages on December 27, 2026 UTC. The actual columns used are the legacy broad index and modern broad index when separately reported. No other exchange rate, market data, text, graphics or unreported values copied into the repository.

| Archive | Native dates | Scope |
|---|---|---|
| [2019-01-28](https://www.federalreserve.gov/releases/h10/20190128/) | Jan 21–25 | Before definition switch; legacy only; native ND |
| [2019-02-05](https://www.federalreserve.gov/releases/h10/20190205/) | Jan 28–Feb 1 | New and old versions reported; pre-switch observation labels, after-switch document |
| [2019-02-11](https://www.federalreserve.gov/releases/h10/20190211/) | Feb 4–8 | Parallel versions; later footer and correction notice |
| [2019-06-17](https://www.federalreserve.gov/releases/h10/20190617/) | Jun 10–14 | Modern first-day base, legacy parallel |
| [2019-06-24](https://www.federalreserve.gov/releases/h10/20190624/) | Jun 17–21 | Modern monthly-mean base as released, legacy parallel |
| [2019-07-01](https://www.federalreserve.gov/releases/h10/20190701/) | Jun 24–28 | Modern monthly-mean base, legacy parallel |
| [2019-12-30](https://www.federalreserve.gov/releases/h10/20191230/) | Dec 23–27 | Parallel versions, native ND; after documented annual weight update |
| [2020-01-06 key](https://www.federalreserve.gov/releases/h10/20200106/) | Dec 30–Jan 3 | Modern only; displayed release and footer are Jan 30, later correction to Jan 2–3; native ND |

The archive path is not the displayed publication date. The February 11 page has a March 21 footer; the announcement dated March 21 refers to correction on March 25. Preserve both dates (conservative documentary floor March 25), not a guessed timestamp. The January 6 archive key explicitly displays January 30 as the release day and notes correction to January 2–3 Broad/EME values. The earlier version is not authenticated or recovered. No original publication, receipt, capture or revision UTC timestamp is invented. Neither the maximum documentary date nor the archive path proves the currently displayed values were known then.

## Local retrospective comparison

Use exactly consecutive displayed weekdays (Friday–Monday accepted, never bridge ND or unsampled weeks). Compute each version's same-method index change in bp from its own two positive four-decimal reported levels. Retain separate units; no legacy/modern splice. For a crossing between pre/post June release-defined modern bases, express the older modern index level in the newly declared scale by multiplying by 1.014163, then calculate an illustrative compatible-base ratio. This is an exact transformation using the announced rounded factor, **not** proof of identical underlying observations or absence of other vintage changes. For common endpoint support, compare compatible-base modern change minus legacy change. It measures combined version sensitivity, not causal attribution of weighting, membership or rebase effects individually; the underlying weights/FX and vintage truth are absent. The arithmetic naive raw-ratio contrast for February and June is explicitly inadmissible and kept private. Never pass it to any trading or historical decision gate. No missingness imputation or new prospective evaluation. Aside from the one documented rebase bridge, never combine incompatible series identities or bases.

Actual private replay counts (no numeric index levels or derived changes):

| Evidence | Count |
|---|---:|
| Archive documents / native labels | 8 / 40 |
| Legacy / modern numeric levels | 33 / 33 |
| Common numeric labels | 29 |
| Modern backcast labels before Feb 4 | 5 |
| Consecutive displayed weekday pairs / sampled-week gaps | 37 / 2 |
| Legacy / modern compatible-base supported pairs | 29 / 28 |
| Matched method comparisons | 25 |
| Missing native pair support in both methods | 5 |
| Explicit identity splice rejection / declared base bridge / legacy row absent in final archive | 1 / 1 / 1 |
| Documents with later-update evidence / displayed-date mismatch | 2 / 1 |
| Authenticated original historical availability | 0 |

The 39 adjacent sampled-label comparisons are completely reconciled across exclusive statuses: 24 parallel same-base, 5 single-method, 5 no numeric support, 2 long gaps, one identity rejection, one declared rebase bridge and one final archive legacy-row absence. The rebase bridge is also among the 25 supported matched method comparisons; the final archive not displaying legacy levels is not evidence that its December 30–31 legacy observations did not exist elsewhere.

## Actual source operational incidents (documentary, not uptime)

The official announcements give five selected operational events: February 4 weekly HTML release delay, with a February 5 archive; March 21 historical H.10/G.5 correction notice referring to March 25; June 3 DDP delay with June 4 posted-availability follow-up (HTML source separately reported available); December 2 DDP monthly missing-date issue with December 3 correction; and January 30, 2020 corrected Broad/EME H.10/DDP observations. These are date-level provider records, not an independently measured time series of interruptions or recoveries; the calendar-day differences are not duration estimates. Separate channels and never substitute one without checking identity, revision and rights. A complete incident inventory and true original bytes/availability remain missing.

## Verification and private replay

```text
python -I -B scripts/audit_h10_methodology_vintages.py --transcription <private-reviewed-json> --expected-sha256 <independent-local-pin> --local-research-rights-declared
```

Exact bounded JSON schema: the eight fixed date/source/clock/label/base records plus nullable modern and legacy values (five four-decimal strings or nulls when a column exists; a missing column is null, not five filled observations). Pin checks identity, not authenticity or permission. Explicit generated-only input mode, no default real-source admission; no network or automatic sharing. Counts and hash commitments only on stdout; optional new private receipt requires explicit local path and refuses overwrite. An actual private manual transcription was checked against the official archive table values and all 84 supported numeric diagnostics independently recomputed with a separate Decimal oracle (29 legacy, 28 modern, 25 matched deltas, 2 invalid raw-ratio witnesses). The source pin `8e3ee166c9bbe55e17e11bcdffeabe56d1b3b064d4eac53add8c399d3508c48c`; final canonical private body `eca57fd0de67b6df0cd07d8d02afa8ebdf5a80ee34a0f903a44b074488c66c5e`; private receipt `b72b4b58278c815929a7e1373615b234a847227e47dc2971b47971fa0914b571`. Two fresh CLI runs produced identical redacted stdout `0ba875f9a813177111e79a4780705c333cd061e97aa529368830619952d3005f`. These commitments do not make the transient private data public or independently attest the historical source receipt. All test input levels are invented, separate from source-derived levels.

Q037 advances a non-tradeable reference index methodology example, not historical equity index constituent eligibility or actual return attribution. Q059/Q103 retain separate dates and decline historical availability. Q109/Q117/Q119 gain observed documentary change/incident types, exact semantic/base boundaries and coverage denominators, not independent outage measurements, per-source universal migration integration, rights or truth. Original historical study results remain unchanged.

Verification at B48 base fe00cd24fa512e3deb7272e98c6d71e28743487a: 18 focused generated cases (including parameterized rejection checks), 92 total passing tests across H.10, CPI archive/prospective/precision and equivalence calibration; Ruff clean for new files. One existing AnyIO pytest deprecation warning. No full hosted CI for this review push.
