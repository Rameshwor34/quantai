# Prospective CFTC open-interest registry contract (generated validation only)

## Purpose

The previous fixed original OI ridge and one-feature Treasury extension were retrospective, and the macro extension showed negligible/negative incremental benefit. This new contract creates a clean separation between a future registered issue-time baseline and its later evaluation. It does not retroactively label earlier observations prospective, issue a live forecast now, predict financial prices, recommend trading or submit an order. All demonstration data below are explicitly generated future-date fixtures, not future facts.

Freeze zero and persistence only, with no fitting, parameter selection, post-release edits or macro feature. The historical development commitments are recorded in each packet: CFTC bridge SHA 6d26279ad7e2857cc6f0fd1461423800294b8077d452c32669d8a26ae60bf81d; revised prior OI benchmark receipt SHA 3fa6e17405453abd9e6868a8f8fe8303cbf461d326b9d5267ff76157142e5075; negative Treasury extension receipt SHA b380ef354e901e2bb46214f0d24a8545c39f191764054b9ae2ca673cafd7ba52. These specify the development decision and previously examined 2019–22 training cohort; this rule itself has no trainable coefficients or refitting. The earlier historical receipt pins represent development lineage, not a claim that a prospective packet was actually timestamped. Packet additionally contains LF-normalized SHA-256 pins for the exact registry source and four native CFTC parser/source/comparability/persistence modules; independent re-evaluation blocks changed implementation contents.

## Weekly registration and native admission

A registration spec must specify mode, one of the previously registered contract codes, exact Tuesday target d from 2027 onward, issue d at 00:00 UTC, explicit expected scheduled outcome release after issue (within 14 calendar days), schedule-source declaration, and when that schedule was checked. All four registered Tuesday labels d−21, d−14, d−7 and d must be within the same calendar year. This narrowly scoped contract does not assume that future weekly publication is still in effect: the [official CFTC release schedule](https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm) and [2026 schedule-change notice](https://www.cftc.gov/PressRoom/PressReleases/9336-26) explain why report-label verification is needed. Any intervening report label (for example semiweekly reports), absent exact weekly date, changed contract identity, changed units or unreconciled rows blocks the affected packet/evaluation. Cross-year targets and new schemas require a new reviewed contract instead of processing ambiguously.

The prior snapshot must have been captured before registration, with registration prior to issue and the schedule check no later than registration. The entire prior snapshot must contain no report after d−14. Frozen predictors are zero and exact native persistence from d−21 to d−14 (fixed 8-day label lag), in original OI percentage change units of 10,000 ticks per percentage point. No reading of target d or denominator d−7 as a predictor. The target is exact later d−7→d OI percent change, not a return. There is no actual first-release or quote verification.

The production-capable local mode admits a user-authorized exact ZIP payload and a separately independently pinned capture receipt: official [CFTC financial futures-only history](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalCompressed/index.htm), declared exact annual URL https://www.cftc.gov/files/dea/history/fut_fin_txt_YYYY.zip, one FinFutYY.txt member, capped 4 MB ZIP/8 MB expanded, 20,000 rows max, no duplicate keys, expected exact 87-column native TFF schema. Native parser validates date identity, report scope FutOnly, contract identity, units, OI/category counts and accounting reconciliation, and no report date later than declared capture. The local mode is not exercised in the generated demonstration and no network requests occur. Future official schema changes are fail-closed. Private capture receipt must record mode, source URL, report year, exact bytes and SHA-256, capture completion UTC and status 200. This is operator-declared provenance; a digest alone cannot authenticate the operator or actual source retrieval, and the schedule declaration is not signed publication evidence. [CFTC terms](https://www.cftc.gov/WebPolicy/index.htm) remain subject to review before commercial use; no raw redistribution or commercial clearance.

## Freeze and independently evaluate

The register command requires independent SHA-256 pins for the registration spec and prior capture receipt; receipt binds payload exact bytes and SHA. The atomic hard-link no-overwrite writer emits a private canonical packet with inner SHA and outer printed SHA. Keep the exact packet, hashes, source snapshot and receipts immutable. An independently stored trusted timestamp (or institutional registration procedure) before issue would be needed for prospective proof; the program itself does not supply that external timestamp. Local authorized mode requires explicit --authorized-local and real current UTC, never an injected fixture clock. Do not equate the runtime or declared capture/date controls with trusted external timestamp proof.

The separate evaluate operation requires an independently pinned original packet, original spec and original capture receipt/blob for exact independent re-creation with the frozen registration time, and independently pinned later outcome capture receipt/blob. It refuses modified packet prediction even if attacker recomputes the inner digest; original byte pin, source admission and deterministic recomposition still have to match. It checks implementation pins, expected later capture at/after declared expected release and before evaluation, different payload, required exact four report labels, identical identity fingerprint and reconciliation. It reports paired absolute OI errors, plus count of OI revisions of prior feature rows if later archive differs. No post-hoc recomputation of the original predictor from the later capture; no raw actual OI rows or per-report underlying values are exported. Evaluation is another independent atomic no-overwrite output. Actual historical/as-issued, external timestamp, financial recommendation, orders and commercial clearance remain false.

## Generated fixture witness

A synthetic TFF header and fixture:// source IDs can never enter the native mode. Generated inputs use a hypothetical Tuesday 2030-02-05, earlier feature dates 2030-01-15 and 2030-01-22, prior source capture 2030-01-31, registered 2030-02-01, artificial schedule 2030-02-08 20:30 UTC, outcome fixture captured one hour later and evaluated 22:30 UTC. Neither actual future dates nor release timing is asserted. Generated persistence predicts ten percentage points (100,000 ticks), zero predicts zero, later synthetic target change five percentage points; each absolute error = 50,000 ticks, one prior feature OI revision detected. No real market fact or model skill claim.

Exact synthetic source witnesses (reproducible through fixture builder in tests):
- spec.json 281B SHA b6ab46021a064cd1007e10ce3f884f3b3adf1656339f026946cf7680b9393638
- prior.zip 436B SHA fefac71d5f8d24e9c832cad2bdb57174a35b6e56a5779399f3f2874790bfd993
- prior-receipt.json 240B SHA a99a7afc9e5f4590cdbaa3d38b8a2953f8de919fe8efa3734fe49d46e3466e19
- outcome.zip 471B SHA b9c19619d84bf35531d6ab43f817d80360fe1684fecd49c61fcecc626481282a
- outcome-receipt.json 240B SHA 0ed28287515363fba6d3c964de7dbf0acd5835da3fa89345cc821c3dbe660fd0

Two final generated packet runs identical 2084B SHA d8f0fddff12d20e035a9793990db8047f684dd1bf8f64c61131604fdb5150515; two independently recomposed evaluations identical 1082B SHA 3ff2a6aaffa7ff2d6a539ec11a29ae6e1a7dbdf339cf8ac63cc5f7158be99bdf. Exact code commits mean a future changed implementation correctly changes packet digest; this is intended. Twenty focused tests plus repo-config Ruff passed.

## Reproduce generated mode only

Use existing project environment (native imports, no additional dependency). In a fresh private directory generate the test inputs from the test fixture helper (runpy.run_path on tests/test_cftc_prospective_registry.py, invoke spec(), prior(), outcome() and save returned bytes under the filenames listed above). Substitute trusted source pins above and explicit private paths; destination parent must exist.

    python -I -B scripts/cftc_prospective_registry.py register --spec spec.json --spec-sha256 <spec-sha> --prior-source prior.zip --prior-receipt prior-receipt.json --prior-receipt-sha256 <prior-receipt-sha> --fixture-clock 2030-02-01T00:00:00+00:00 --output packet.json

    python -I -B scripts/cftc_prospective_registry.py evaluate --spec spec.json --spec-sha256 <spec-sha> --prior-source prior.zip --prior-receipt prior-receipt.json --prior-receipt-sha256 <prior-receipt-sha> --packet packet.json --packet-sha256 <packet-sha> --outcome-source outcome.zip --outcome-receipt outcome-receipt.json --outcome-receipt-sha256 <outcome-receipt-sha> --fixture-clock 2030-02-08T22:30:00+00:00 --output evaluation.json

Use fresh output filenames for independent runs. In future authorized local research only, replace fixture inputs/receipt with independently verified official native schema files and mode authorized_local_operator_declared and replace fixture-clock with --authorized-local. Confirm actual schedule and release documentation independently; do not use this fixture as research evidence, infer future report schedule or invoke a registration now.

## Eight completed criteria

1. M1881: Frozen no-fitting policy and exact historical decision/source commitments, separate generated versus future authorized local data modes.
2. M1882: Strict registration spec and exact date/issue/release chronology; explicit weekly only and failure on semiweekly intermediate dates.
3. M1883: Bounded source and capture receipt SHA admission with native header/scope, reconciled accounting and identity.
4. M1884: Lag8 strict prior feature capture, no future or target/denominator leakage, before-issue creation.
5. M1885: Canonical packet with exact source/implementation commitments, independent byte pin, atomic no-overwrite output.
6. M1886: Later independent evaluator with source re-admission, exact reconstruction and changed implementation/forged packet rejection, no fitting.
7. M1887: Outcome chain and revision sensitivity, explicit declared versus authenticated availability, no report/market/eligibility overclaim.
8. M1888: Generated future fixture CLI repeated exactly, twenty focused tests, guide and exact evidence.

No actual future forecast, spending, source download, checkout write, trading, deployment or raw source export occurred.

Integrated local witness: source file whitespace/end-of-file normalization changed only the registry's LF-normalized implementation hash, from 3b34d10f3217edcfbb70aa7a4c08ec63b80d4a70e9038f08bdc649363c37034f in the staged fixture to fe71295cb93ffe33c84ea1b59978212eed121d7e539676492175cc3c00979e08 in the integrated fixture. The other four implementation hashes and all frozen predictions, input commitments and clocks match. The integrated packet was newly registered **from the generated fixture only**, then independently evaluated twice rather than editing or resealing an existing packet: exact2084B c9ae22f999bf9aed92a4964c0dcaf34707c24c7a6ac00bb0475d1ee3ac43d0ad and1082B 3109a0612ffb6d3b513f096bd1f94e58a35160511fe675d2f17e6b39517d36f6. This difference confirms why the registry pins the implementation. No actual future forecast or historical availability assertion is made.
