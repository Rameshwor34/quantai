# Local trial activation routing: dependency evidence and product scope

This is an offline decision aid for the owner evaluating which bounded
QuantAI workflow can be considered next. It is deliberately not a new
installer, deployment switch, legal or security clearance, or a substitute
for the existing technical trial verification, advisory review or dependency
candidate review. No network, real participant data, customer communication,
orders, package installation, licensing action or release.

## Eight acceptance criteria and genuinely distinct decisions

1. **Freeze what is being considered.** Build the exact current committed
   declared dependency inventory and root legal-filename observations from
   a separately trusted full Git revision. Pin the private activation input
   manifest. Never infer current source from a mutable branch or working
   directory. Root file presence or metadata is not legal title or grant.
2. **Reuse only independently pinned historic evidence.** Re-verify the
   exact earlier native advisory report from its original inventory, Git
   revision, capture/detail and recorded as-of time. Then evaluate the
   earlier capture at this activation decision's explicit time. Outside its
   declared freshness window, no current query coverage is reused. Generated
   evidence or malformed/incomplete responses don't prove current review.
3. **Project to the current exact dependency universe.** Match historical
   query evidence by ecosystem, package name and exact version, not merely
   package name or a revision label. A different version is unknown unless
   separately reviewed. A prior positive observation at the same version
   is not erased by a later empty/incomplete result without separate
   resolution. This is declared dependency review, not installed runtime
   validation or an assertion that an advisory is unreachable.
4. **Separate pending web candidate from current integrated source.** Read
   exact candidate package and lock bytes, their native lock metadata
   receipt and exact query plan/capture. Reconstruct candidate plan from
   the native graph and require all independent pins. Candidate query
   evidence applies to the current npm inventory only when current
   committed package and lock parse exactly equal the candidate and the
   capture is fresh. CRLF-normalized integration is accepted as exact
   parsed equality; a merely tested but not integrated lock cannot
   improve the current route. A no-match result is at most eligibility for
   a separately authorized local web QA, never deployment or security.
5. **Retain Python patch ambiguity.** Reproduce the existing pinned Python
   candidate review using its original independently committed metadata and
   source file byte hashes. Explicitly compare those source files to
   current committed Python project and lock, allowing only newline
   normalization; perform the existing verifier in a fresh scratch
   directory using exact captured bytes. Changed Python declarations
   invalidate reuse, and stale observations remain historical. An
   unavailable/unreleased fixed candidate or unestablished vendor patch
   stays unresolved; baseline compatibility and a narrow training-only
   boundary do not fix an advisory. No upgrade authorized.
6. **Recognize a different product route.** Verify identity and internal
   framing of the recorded generated-only trial review packet; it is
   separately pinned historical same-runtime replay evidence, not a new
   execution or authenticated current host. Recorded successful preflight
   can justify considering the *exact archived* fixed standard-library
   trial after a fresh local probe; optional web/ML dependency matches
   do not determine the eligibility of this narrower archived exercise.
   Missing or blocked trial evidence withholds this route. Do not
   substitute an arbitrary current checkout or pass actual customer data.
7. **Separate actual private processing and external release.** Actual
   customer input requires separate source/data permissions, consent,
   exact processing scope and compatible runtime review. External
   deployment, commercial release, license or customer acceptance require
   separately verified owner/legal/security/operational evidence; this
   workflow never grants any of them. Provide concrete next actions
   on affected optional scopes, not an overall misleading "ready" score.
8. **Preserve the decision boundary.** Create exact deterministic local
   JSON/HTML with no raw source paths, names of prospective customers,
   private evidence bytes, package-level advisory identifiers or raw
   financial data. Retain a separate private proof with input commitments
   and exact current inventory digest. Recompute and verify using pinned
   originals, no overwrite, independent as-of time. A changed or malformed
   supplied commitment rejects the review; optional absent evidence is
   explicitly null and withheld, never silently passed.

## Private activation input

Use a local UTF-8 JSON file with exactly these top-level keys:
schema (quantai-local-trial-activation-input-v1), current_revision (full
trusted Git commit), as_of_utc (explicit UTC ending Z), trial, advisory,
python_candidate, web_candidate. Each of the four evidence objects may be
null; when supplied it must have all its exact keys.

Paths are absolute, local references and all SHA-256 pins are lowercase.
No private input or output should be committed or shipped. They refer to
the existing local review artifacts described by the previous guides:

    trial: directory, proof_sha256
      Existing trial-evaluation-summary directory and independent PRIVATE proof pin.
    advisory: revision, bom, bom_sha256, capture, capture_sha256,
      detail, detail_sha256, report, report_sha256, review_as_of_utc
      Prior full source inventory, public query+detail captures and report
      directory; review_as_of_utc is the original report's declared time.
    python_candidate: review, review_sha256, capture, capture_sha256,
      project, project_sha256, lock, lock_sha256
      Prior exact candidate review receipt, private registry capture file
      and original exact pinned Python project/lock bytes. The corresponding
      raw registry payloads remain alongside capture, as its native verifier
      requires. No download or install.
    web_candidate: project, project_sha256, lock, lock_sha256,
      metadata, metadata_sha256, plan, plan_sha256, capture, capture_sha256
      Exact isolated candidate package/lock bytes, native npm metadata
      receipt, query plan and capture. Metadata includes base_revision,
      label candidate, source scope, package/lock SHA, declared unique
      versions, positions and edge counts; query plan is reconstructed
      from exact native candidate lock audit.

The independently reviewed trial packet is described in
[trial evaluation summary](trial_evaluation_summary_guide.md); its full
native same-runtime replay remains available there. The existing
[advisory guide](dependency_advisory_review_guide.md),
[Python dependency candidate](dependency_candidate_review.md), and
[web dependency remediation](web_dependency_advisory_remediation.md)
explain the evidence sources.

    python scripts/review_trial_activation.py create --repo <trusted-repo> --manifest <private-activation.json> --manifest-sha256 <recorded-manifest-pin> --directory <fresh-output>

Then verify with the same inputs, verify command and
--expected-private-proof-sha256 <recorded-proof-pin>. All inputs and source
captures remain local. A new as-of observation requires a new manifest and
fresh output; do not alter historical pins.

## Verified example, not a current assertion

The actual recorded exercise compared exact pre-web-migration and
post-migration source revisions at one fixed activation time. The
tested candidate's 146 no-returned-ID npm observations could not clear
the pre-migration committed lock; after exact candidate/committed lock
equality those declared identities supported only the separate local QA
route. The prior Python matches and unresolved candidate review did not
change. The historical generated-only core remained distinct; actual
customer input, rights and external release remained withheld. This is
the intended behavior when an isolated patch candidate and the committed
source differ, and no password, account, paid service or external
action is required to reach the local decision.
