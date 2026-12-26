# Fixed-generated SDK CI acceptance suite (M2385–2392)

An offline developer regression gate over the generated-only guarded SDK. It does not deploy, contact a server, accept arbitrary customer sources, or measure business results or financial performance. The suite expects exact conventional native job completion commitments and explicitly expected resource-negative cases. It is separate from ordinary SDK job execution, SDK status snapshots, and timing benchmarks.

| Milestone | Acceptance capability |
|---|---|
| M2385 | Independently pinned, bounded versioned suite recipe with explicit positive native completion, dispatch count and artifact count expectations, plus known negative reason. |
| M2386 | Verify every exact manifest/resource policy/review and fixed synthetic identity before first native job; a changed or unknown input is not accepted as a negative pass. |
| M2387 | Aggregate logical payload, referenced jobs and output reservation ceilings across scenarios, including repeated referenced inputs and suite receipt allowance; refuse over-budget suites before native dispatch. |
| M2388 | Recompute exact negative resource withholding and exercise actual guard dry refusal; accept only the predeclared known reason, not arbitrary exceptions. Negative cases create no native output directories. |
| M2389 | Explicit generated-suite execution opt-in, fresh local output, exact existing guarded native composition and independent artifact inventory/readback against expected completion pin. |
| M2390 | Fail-stop on first unexpected native mismatch or refusal; subsequent cases marked not run. Separate suite review written last, passed status is mandatory for success; no pooled performance score. |
| M2391 | Frozen previously witnessed recipe bundle and no-scoring materializer with fixed baseline pins; do not automatically regenerate expected native hashes from the current implementation. |
| M2392 | Two independent generated suite constructions, actual frozen recipe CLI replay, hostile expectation/identity/capacity/dispatch controls, deterministic redacted result. |

## Local developer usage

Use the checked-in previously frozen fixture recipe to assemble an isolated generated acceptance suite:

```powershell
python scripts/prepare_sdk_generated_acceptance.py --output <fresh-generated-fixture-directory>
python scripts/run_sdk_generated_acceptance.py --suite <fixture-directory>/suite.json --suite-sha256 4011d3eacf004f2559a6ec4a4fdda45f5eaff0742ef801d1a6b05bbfad3c4496
```

The default reports a checked plan without native scoring. To execute the fixed generated suite, add --execute-generated-suite --output <fresh-generated-suite-output> --expected-report-sha256 354ee3b850025b9b6717be9ec28d60941fb9888f0439ecf3ff04c2eef17361e2. The optional report pin enforces exact reviewed baseline regression. The CLI returns 2 on precondition refusal and 3 on native acceptance failure or expected report mismatch. A 0 dry-plan exit is not a completed acceptance run. Suite output consists of ordinary native output directories under fixed case ordinals and the final suite-review.json; native artifacts remain independently reviewable with existing SDK tooling. A failed receipt denotes failure, even if earlier case artifacts remain. The output path must not already exist.

Recipe materializer copies the eight existing exact reviewed generated source+metadata files from tests/fixtures after digest checks, writes eleven already frozen synthetic recipe/policy/admission files, checks readback, and never runs native scoring. The recipe file itself is fixed exact SHA-256 fb4c3b957c66d06db331ea948d5dfe8f70e1e1d38b68bd402a2f12d612d8fdd3 (22,456 bytes). It intentionally contains no raw source data. Exact expected native commitments originate from the previously witnessed generated runs on the compatible local runtime, not an independent mathematical oracle; a runtime/library change may require explicit reviewed baseline revision. No cross-runtime equivalence or automatic baseline refresh is claimed.

The bounded suite requires at least one positive and one negative scenario, at most six, all with separately pinned references and safe sibling filenames. Only the four fixed generated pairs in the existing guard are allowed. Aggregate reservation includes the sum of positive-case logical output maxima and the 32 KiB suite report cap. Referenced payload counts include all scenarios, even negative controls, but are logical sums by scheduled reference, not actual bytes read over repeated prechecks; per-case resource policies still independently constrain payload admission. Aggregate limits are checked before native dispatch, not before parser-only review. Negative withhold reasons are fixed: aggregate referenced-byte cap, aggregate primary-row cap or output-reservation cap. For static cap failure, bytes are inventoried but payload is not read, so source-byte integrity is not certified in those withheld cases. The same declared generated identities and exact prior known negative review are required; arbitrary failures never pass. Negative controls invoke the guard's default dry refusal, not native execution.

Passing reflects exact fixed synthetic regression behavior only. No memory or runtime measurement, disk reserve, commercial clearance, customer traction, independent model validation, operational or trading authority. Original local sources can still change between reviews; positive runs re-replay and consume the guarded bounded immutable capture. No hostile concurrent filesystem guarantee. Report state is ordinal-only with suite digest, selected native commitment/aggregate counts and categorical reasons; it excludes job labels, raw source values, source paths, and private native numeric metrics.

## Actual generated acceptance witness

Two independently assembled four-case suites (same fixed generated recipe) gave identical suite digest 4011d3eacf004f2559a6ec4a4fdda45f5eaff0742ef801d1a6b05bbfad3c4496. Two independent runs, a third direct actual CLI execution, and a separate actual frozen-recipe materialization plus CLI execution produced exact review:

| Evidence | SHA-256 | Bytes |
|---|---|---:|
| Dry suite plan | 0e9b542949536c8c982aaba3840535d8a4ba183c4734d8121e79bdcc4f215a72 | 1630 |
| Passing suite | 354ee3b850025b9b6717be9ec28d60941fb9888f0439ecf3ff04c2eef17361e2 | 2183 |

18 referenced jobs across four scenarios; 39,582 referenced payload bytes; 5,013,504 logical reservation bytes including suite receipt cap. Actual positive native output files totaled 28,519 logical bytes (suite report separate), 19 files combined and seven native dispatch attempts. Case outcomes:

1. Six-job positive: native completion 935b9621955c423285658b4365c904ed7cffd7c23295ec040167aa3b0ed02a73, 13 files/20,405 bytes/five dispatch attempts.
2. One-byte aggregate limit: exact expected resource withholding, actual dry guard rejection, no native dispatch or native output.
3. Three-job positive: completion f9e2987ca19be8e80cde1451a4a7cb50a4eb736467f35ff052fec13d4ba8514c, six files/8,114 bytes/two dispatch attempts.
4. One-primary-row aggregate limit: exact expected resource withholding, actual dry guard rejection, no native dispatch or native output.

18 focused tests include independent frozen recipe replay, redaction, exact native inventories, static aggregate rejection before native dispatch, bad pins, changed expectations/identity, bad negative reason, hypothetical incorrect negative guard acceptance, unsafe paths, native pin mismatch with fail-stop and no-overwrite. No external services, costs, actual user data, or financial execution occurred.
