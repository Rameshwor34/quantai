# Local generated-trial evaluator summary

This small owner-facing report combines a completed generated-only technical
trial and a separately recorded local installation probe for the **same
exact archive**, not a buyer evaluation, customer authorization, performance
claim, legal decision, installation service or external distribution.
It is not a replacement for the underlying trust, native trial or readiness
verification. It deliberately preserves different evidence scopes.

## Eight acceptance criteria

1. Re-admit the previously trusted generated-only archive using its
   independent SHA-256, fixed canonical inventory, full Git commit,
   and exact committed source parity. Do not infer trust or rights
   from an archive hash alone.
2. Require an independent exact retained trial-completion digest at the
   supplied generated extraction. The original extraction must include all
   expected 45 archive files and all 18 generated trial artifacts, no
   missing/extra directories or files, no unexpected customer data. A
   partial run, tampered marker, changed source or extra artifact fails
   closed; do not execute retained code or repair the original.
3. Recompute the trusted native acceptance reference in an independent
   scratch tree and its existing exact fixture hand oracles for paired
   NAV, reported fill ledger, portfolio valuation and stress. Native
   same-runtime generated output is not proof of the identity or
   authority of a historical actor.
4. In another trusted scratch tree, run the fixed generated-only launcher
   with Python -I -S -B. Check its exact completion marker, compare all
   seven native acceptance files with the independent source reference,
   and enforce the scorecard's three generated technical gates, one missing
   time and two assigned times. Compare the entire 18-file generated result
   with the retained extraction. No real trades, observations, customer
   savings or positive investment results follow from this.
5. Independently verify the recorded installation diagnostic using
   its observation and readiness pins and exact replay; require
   its archive/revision match. Preserve all recorded readiness blockers
   and optional Node/Python/npm metadata status counts. A blocked host
   probe and a verified generated trial may coexist: different times
   and paths are possible. The probe is not organically tied to the
   execution, does not establish a current host or authenticate timing,
   and is not repeated by this review.
6. Render a concise deterministic redacted JSON and HTML owner summary,
   clearly separating generated technical demonstration, recorded
   installation readiness, optional full-stack metadata and limitations.
   Record a separate private proof binding the original archive, exact
   revision and the three original receipt identities. No private
   source paths, exact financial amounts, customer details, or raw host
   capacity in the redacted preview. Keep everything local.
7. On each compatible runtime, independently verify the retained run
   against a fresh trusted same-runtime replay using this review, not
   against the archive's historical Windows/libm digest. Compare two
   already independently verified recorded packets with their separate
   pins to check same archive and same generated semantic outcomes.
   Equal or different native/scorecard digests are observations, not a
   parity requirement. Recorded comparison does not rerun either
   underlying runtime, authenticate distinct execution count or prove
   two distinct hosts. Recompute each packet on its compatible runtime
   before treating its technical review as independently established.
8. Require fresh output, exact inventory and independently pinned
   recomposition; reject mismatched archive/probe/marker or altered
   package/review outputs. No authorization in the summary for
   commercial release, trading, actual customers, external sharing or
   deployment, even when technical criteria and host heuristics pass.

## Run locally

Start with the [generated-trial bundle](generated_trial_bundle_guide.md)
and a completed verified generated trial extraction, plus the recorded
[installation preflight](trial_install_readiness_guide.md) for the same
archive. Separate independently retained pins are necessary. Use the
trusted invoking project with the same compatible numerical runtime as
the retained trial. Do not silently reseal a historical output on a
different platform if bytes differ.

    python scripts/review_trial_evaluation.py create --directory <fresh-review> --repo <trusted-local-repo> --revision <archive-exact-commit> --archive <archive.zip> --archive-sha256 <archive-pin> --trial-root <completed-extracted-trial-root> --trial-sha256 <trial-complete-pin> --readiness-root <existing-probe> --observation-sha256 <observation-pin> --readiness-sha256 <readiness-pin>

Keep the returned private proof SHA-256 independently; verify using the
same parameters with verify and --expected-private-proof-sha256 <pin>.

For portable semantic comparison, after separately recomputing each
review on its own compatible runtime:

    python scripts/review_trial_evaluation.py compare-recorded --first <review-a> --first-proof-sha256 <proof-a-pin> --second <review-b> --second-proof-sha256 <proof-b-pin>

Native/scorecard digest differences are allowed in this recorded
comparison, with actual same-runtime verification required separately.
Passing a manufactured or merely declared packet does not prove actual
execution: do not treat recorded comparison as provenance or independent
cross-host replay. If source, archive or semantic criteria differ, refuse
comparison. No external sharing or new rights is inferred from a
technical demo.

The output folder retains trial-evaluation-summary.json,
trial-evaluation-summary.html, and PRIVATE-evaluation-proof.json. The
private proof binds original source and receipts; do not send it
externally. If prerequisites fail, preserve original artifacts, use a fresh
review path, and resolve the missing condition. An output marker alone is
not verification. Actual buyer discovery, permission, rights, legal and
operational gates remain out of scope.
