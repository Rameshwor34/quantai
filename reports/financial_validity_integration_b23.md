# Financial audit — reconcile the independently advanced finance branch after B23

The dedicated review branch had just verified B23 at
`47d7044875fdafecd22c2099b48f4c34153c1a01` (tree
`63840b3ff52cd46c76bfcc44b10cab1b566ec3d1`). Independently, main
advanced from `0eb20e48eeaaec9f0588f67633102ce5d1a30a21` to
`ba183e714e2923fad479b7412aac23cae908c039` (tree
`753703b09bab2ed37bb0a9cfee86f330e696834e`).
The former main is the common merge base. Both histories are retained.
This merge is into the **review branch only**, not a change to main or
a deployment.

Main changed 65 files since the common base, including the constituent
replay, normalized account reconciliation, generated issue-clock
feature families, archived BLS headline revision review, risk UI
fit-versus-prior distinction, dated mandate and classification review,
single-security charge sensitivity, signed discontinuous liquidation
review, intraday benchmarks, volatility regime probability and global
turnover support. The 62 files other than the merged README,
attribute policy and audit index are retained byte-for-byte against
main's tree. Both line-ending policy additions are retained; exact
fixture content is unchanged. The review's B19–B23 scopes and tests
are retained. The independently authored CI pinning and precise
generated-fixture scanner allowlist are unchanged; neither deployment
nor a new dependency install was performed.

## Evidence register

Main's source-linked dispositions cover all 320 original audit IDs.
The integration preserves 310 entries exactly as on main, adds the
review's scope on Q189–Q192, Q193–Q195, Q199–Q200 and Q214, and
retains *both* pieces of evidence and their external limitations for
the five overlapping entries Q193–Q195 and Q199–Q200. In particular:
main's retrospective target mandate transition and B23's known-at-
decision exact predecessor replay have different declared clocks
and different purposes. Its fictional single-security lot charge
comparison and B22's exact fixed-vector cash/weight/tax overlay are
complementary. They are not actual tax, funding, or mandate evidence.

Combined register: **80 scoped implementations verified, 186 partial
evidence gates, 36 external-evidence blockers, 12 reviewed engineering
implementations pending, 4 nonengineering boundaries, 2 preserved
negative results; zero unreviewed**. Every item is now traceable to a
disposition; that is emphatically not 320 resolved limitations or
independent validation on real markets.

## Local integration verification

225 distinct Python tests passed, including B19–B23, the benchmark
mandate and regime suites and all six leakage files. The generated
main mandate, tax-lot, joint-liquidation, cross-currency turnover,
dated classification, regime probability and intraday benchmark
CLI paths all ran successfully on their fictional fixtures. The
benchmark constituent and account reconciliation local fixtures also
ran; the normalized account scope reported matched declared complete
sources with zero exceptions (not an authenticated real account).
The generated issue-clock feature panel reproduced its documented
development commitment
`b332389b124783a5a685974725df027c71b8c739b0bbfc6d8a69c65288ac4158`;
no training, actual holdout, rights, or performance claim.
Main single-security tax CLI JSON repeated its reported exact
SHA-256 `3653073566e3c9e62f970fa601b1180bb898a5575e20a98dc21e98c077b0233d`.

B19, B22 and B23 canonical receipts matched exactly:
- B19 replay `4436c4c369d45b4e2c064a7f4b3a254aaa1519c1f44c4a4ce754da4e5c7dc5e9`
- B22 `bb7fe19e104b6c0bcc0082e78a8ba57067468b729271feaad01c512b6a3f9c26`
- B23 `6bacbea923eac9c30a50715e02b2923bb2159aba629530668804c339c31c9f0c`

TypeScript typecheck and the existing v77 runtime test (including
15 hostile controls) passed. All 323 existing committed public
artifact hashes matched the original repository receipt:
`ca394278b44105a1eedb839d0cbef6f64d702713a9831a4de28c9b13f5beb418`
(288 historical run files, 24 risk results and supporting data).
No historical results, holdouts, orders or actual investor accounts
were rerun or accessed. No generated report output or raw data was
included in this merge.
