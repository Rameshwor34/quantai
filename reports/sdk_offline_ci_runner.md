# Offline fixed-generated SDK CI orchestration (M2417–2424)

This single-command local CI workflow packages the previously reviewed generated-only SDK acceptance procedure. It uses the interpreter invoking the command and its already installed dependencies, no package installation, remote service, public deployment, or real customer input. It does not establish an OS network sandbox, cross-platform compatibility or actual model performance.

## Eight acceptance gates

| Milestone | Operational benefit |
|---|---|
| M2417 | Pin exact previously frozen recipe, suite, dry-plan and passing suite report independently; refuse recipe change before child launch. Never refresh baseline automatically. |
| M2418 | Materialize via fixed local child command, independently verify all 19 generated input files and exact fixture identity. No arbitrary script selection or shell in CLI. |
| M2419 | Separate exact dry acceptance subprocess gate before any generated native scoring; reject mismatch and stop subsequent execution. |
| M2420 | Per-child and total monotonic deadline budgets with bounded stdout/stderr buffers, no input pipe or shell, direct-child termination and bounded cleanup. |
| M2421 | Execute only explicitly requested fixed-generated suite in a fresh local workdir, check exact expected report and preserve fail-stop semantics/no overwrite. |
| M2422 | Independently inspect all native artifacts, expected per-case completion hashes, dispatch count and inventory without rerunning scoring; negative output directories forbidden. |
| M2423 | Write deterministic CI receipt last, exit nonzero on refusal/failure/expected pin mismatch, and support independently pinned read-only verification of complete receipts/artifacts. |
| M2424 | Rehearse two actual local subprocess command runs and independent artifact verification; actual timeout/output-overflow/nonzero-exit controls plus dry mismatch, pin and artifact tamper rejection. |

## One-command local developer workflow

From the repository source checkout with its compatible local Python environment already available:

```powershell
python scripts/run_sdk_acceptance_ci.py --execute-generated-ci --workdir <fresh-local-ci-directory> --expected-ci-sha256 58593d0b0c3f933e835b3e91aae7fedebe34d6323761bcdd30343ead79e41138
```

The optional expected CI pin above corresponds to the default 30-second child and 120-second aggregate deadline policy and the exact witnessed Windows run. Different explicitly selected deadline values change the final deterministic receipt. Options --stage-timeout-seconds (1–120) and --total-timeout-seconds (at least stage timeout, up to 360) set those bounds. Run a read-only verification without native scoring using:

```powershell
python scripts/run_sdk_acceptance_ci.py --workdir <completed-local-ci-directory> --verify-ci-sha256 58593d0b0c3f933e835b3e91aae7fedebe34d6323761bcdd30343ead79e41138
```

CLI exit 0 means exact requested execution or readback accepted, 2 means precondition/read-only verification refusal, and 3 means failed executed workflow or expected CI receipt mismatch. The workdir must be fresh for execution. It contains fixed generated inputs, standard suite output and final ci-review.json. Partial outputs on refusal are left for local diagnosis; only the exact passing receipt counts as completion. Linux/other-runtime parity was not established by this rehearsal; do not make a new runtime automatically pass by changing expected pins. In an existing CI job, use the command as an offline post-dependency-install validation step in a fresh ignored artifacts directory. This workflow does not install packages or fetch CI runners.

The runner starts only two fixed source-checkout scripts in separate child processes, using the current Python with isolated mode and bytecode writes disabled. It does not inherit arbitrary environment keys such as API credentials, Python injection paths or proxy variables; existing basic OS/path/temp/locale/home variables remain. Output is capped at 32 KiB stdout and 16 KiB stderr and not echoed on failure. No shell or stdin is used. Child processes are checked against the smaller remaining aggregate/child deadline and directly terminated on timeout or output overflow with bounded waits. Ordinary process startup, OS IO, in-process readback, and bounded cleanup may add time; this is not a hard real-time deadline, OS process-tree containment or network-isolation guarantee. The local generated scripts do not require subprocess descendants or network access. Artifact verification checks only byte identity, declared scope and known inventory, not authenticity of prior process history or hostile filesystem safety.

## Actual local full generated rehearsals

Fixed recipe pin fb4c3b957c66d06db331ea948d5dfe8f70e1e1d38b68bd402a2f12d612d8fdd3; fixed suite pin 4011d3eacf004f2559a6ec4a4fdda45f5eaff0742ef801d1a6b05bbfad3c4496; exact independent dry gate 0e9b542949536c8c982aaba3840535d8a4ba183c4734d8121e79bdcc4f215a72; exact passing generated suite 354ee3b850025b9b6717be9ec28d60941fb9888f0439ecf3ff04c2eef17361e2.

Two actual end-to-end local CLI orchestrations in separate fresh staging workdirs returned identical 1389-byte CI receipts at SHA-256 58593d0b0c3f933e835b3e91aae7fedebe34d6323761bcdd30343ead79e41138 (second also demanded independent expected pin). Both actual independent CLI read-only artifact verifications returned true. Four stage gates passed; two positive cases, two exactly expected resource-withheld cases, 19 native files, 28,519 native logical artifact bytes, seven attempted generated native dispatches. These are fixed generated process counts, not customer data, actual investment returns, timings or physical storage measurements. No paid services, external connectivity or deployment were needed.

18 focused tests passed, covering complete actual subprocess rehearsal/repeat, independent readback without child invocation, changed recipe, wrong expected pin, altered native artifacts/suite receipt/materialized input/CI receipt and extra files, actual child timeout and separate stdout/stderr overflow, actual nonzero child exit, explicit execution refusal, invalid timeout policy and dry mismatch fail-stop. Source checkout code was reused through an isolated staging harness. No clean package install or different operating-system run was claimed.
