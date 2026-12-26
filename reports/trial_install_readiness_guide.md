# First-run generated-trial installation readiness (offline)

Use this before a trusted local evaluator runs the existing generated-only
trial handoff. It is a preflight, not a new installer, package resolver,
system cleanup, performance test, deployment, customer success measure,
or proof of commercial or security readiness. It never installs or
downloads anything, starts the trial, launches a browser, or buys services.

## Eight concrete first-run checks

1. **Trust the package before execution.** Use an independently pinned
   archive and full trusted committed Git revision from the existing
   generated trial bundle. Require its exact canonical envelope and fixed
   archive member list, compare admitted source bytes with Git, and
   do not assume archive hash alone establishes independent trust.
   Historical static and generated receipts within the package retain
   their original limited scope; this preflight does not recalculate
   them or re-run the static application.
2. **Fresh local extraction.** Require exactly the manifest/member files
   and directories, with their exact expected bytes. Missing, changed,
   unexpected, inaccessible or unsafe files block the first run. An
   existing artifacts folder means use a fresh extraction; its contents
   are never traversed or copied. No overwrite, system deletion or
   workspace repair.
3. **Python version gate.** Generated trial declares Python 3.12 or
   newer, final release. Observe the actual invoking interpreter version.
   A later version satisfying this simple declared minimum is not a
   compatibility certification; only the actual fresh local trial can
   validate its workflow. Do not conflate an already installed full-project
   environment with the narrower generated path.
4. **Isolated standard library startup.** Run only the existing Python
   interpreter with -I -S -B and a fixed import list (csv, decimal,
   fractions, hashlib, json, math, pathlib, statistics, tempfile, zipfile).
   No project or arbitrary third-party import in this subprocess; this
   does not exercise every possible standard library module or run the
   generated trial. Missing/unavailable imports block first-run readiness.
5. **Conservative headroom.** The declared preflight floors are 256 MiB
   free on the extraction's filesystem and 512 MiB currently available
   host memory, deliberately modest heuristic buffers, not actual
   required or measured peak usage. Memory is only available on Windows
   via the system memory-status call or on Linux via MemAvailable.
   Unsupported or unavailable measurements remain unknown; no total RAM,
   process, exact disk/free capacity, path or host/device identifier is
   recorded. Threshold failures block readiness, not justify automated
   file deletion, closing other applications or altering the OS.
6. **Optional full-stack readiness.** Explicitly opt in to observe Node
   version using an already available local node --version invocation,
   with no shell or installation. Read the exact committed Next package
   engine bound (at the archive source revision, >=18.17.0), report only
   whether it meets the declared minimum. Inspect existing direct Python
   runtime package metadata against pyproject requirements and direct
   npm installed package metadata against the exact lock's package
   versions. Missing, version drift or unverified metadata remains
   explicit; no recursive host package enumeration, installs, or package
   imports. The existing bounded local reader refuses symlink/reparse paths;
   installed npm metadata behind such a path is unverified, not missing.
   Use the existing complete dependency/lock audit for actual
   transitive, platform and environment resolution; these direct checks
   exclude dev dependencies and do not prove ABI/runtime/security.
7. **Separate optional from essential.** Node/npm and ML/quant
   third-party packages are not required for the standard-library-only
   generated trial itself. Insufficient optional full stack metadata
   must not block the narrower generated trial. Do not recommend buying
   feeds, GPUs or installing dependencies unnecessarily. If essentials
   pass, the summary gives the one fixed start command:
   python -I -S -B START_TRIAL.py. It is a user-executed command, not an
   automatic action, and not a readiness guarantee. Blockers have specific
   safe remedies; no start command when any essential gate is unknown
   or fails. Keep the preflight tool in the trusted invoking project:
   it uses the project's existing packaging library for optional direct
   requirements, while the extracted generated trial needs no package
   downloads or installed third-party dependencies.
8. **Preserve recorded evidence.** Capture only categorical headroom and
   package/runtime statuses, exact archive/revision commitments and
   canonical observation/HTML/JSON report. The private observations
   file retains archive/revision pins; share-preview omits them, absolute
   locations, machine identifiers and raw capacity values. Recompute
   deterministic report from independently pinned observation bytes,
   without claiming re-observation of the host. For current state run a
   new probe into a new directory. Do not share externally without
   separate rights and user approval.

## Local usage

Start with the existing trusted archive built and independently verified
as described in [generated trial guide](generated_trial_bundle_guide.md),
and a fresh verified extraction. Run the diagnostic from the trusted
invoking project, not by copying code into an untrusted extraction:

    python scripts/diagnose_trial_installation.py probe --repo <trusted-local-repo> --revision <archive-exact-commit> --archive <archive.zip> --archive-sha256 <independent-archive-pin> --extraction <fresh-exact-extraction> --directory <fresh-diagnostic-output>

Add --include-full-stack only when evaluating the broader project as well.
It reports exact declared dependency labels and missing/mismatch states
rather than reading unrelated files or auto-installing software.

Record the returned observation and readiness SHA-256. To reverify the
recorded snapshot, not the current machine:

    python scripts/diagnose_trial_installation.py verify-recorded --directory <existing-output> --observation-sha256 <recorded-observation-pin> --readiness-sha256 <recorded-readiness-pin>

A new probe is required after changing or moving any input, runtime or
system state. The report is deterministic over recorded categories; memory
and disk conditions can change between observations. No actual human
acceptance, security, contractual, production or external-release claim.

The output folder holds installation-observations.json,
installation-readiness.json and installation-readiness.html. It is local,
fresh-only and verified against exact canonical recomposition. Do not
start a trial unless the relevant source and permissions are independently
established, the extraction is fresh, and the intended generated-only
scope is appropriate.
