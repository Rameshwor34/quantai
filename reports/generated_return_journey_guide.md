# Five-minute walkthrough: independent return validation (generated only)

A prospective evaluator can exercise a complete local workflow without a vendor feed,
an account, a connection, or private data. This is a **synthetic software trial**, not
evidence of buyer demand, independent investment performance, source rights, or commercial
release. The command does not accept any actual source inputs. Run from the repository
with a supported Python installation, in a fresh output directory:

```bash
python scripts/demo_generated_return_journey.py --output-dir artifacts/generated-return-journey
```

Save the printed `completion_sha256` separately (private). The directory remains local.
Open its `journey.html` using a browser, then review the following eight steps. Five minutes
is a suggested reading walkthrough, not a measured speed or claimed customer saving.

| Step | Objective result / what to inspect |
|---|---|
| 1 | `inputs/`: independently supplied *generated* strategy and benchmark returns, and explicit expected-date ledger. Decisions declare gross simple fractions, common USD, UTC labels, no external flows, and measured one-way turnover. The omission is explicit and not a verified holiday. |
| 2 | `direct/PRIVATE-native-aggregate.html`: native descriptive return, benchmark, drawdown, paired comparison, and five illustrative cost sensitivities. Exact original source/receipt recomputation is checked. |
| 3 | `parity/workflow-parity.html`: both shared-intersection parsers and all native descriptive fields agree; separate receipt and paired-byte identity verified on this canonical fixture. Broader percent/exponent syntax remains different. |
| 4 | `prepared/`: calendar-ledger onboarding, preflight and a redacted-only native job specification. Preparation by itself never invokes scoring. |
| 5 | `job/`: explicit second operation dispatches native scoring and verifies exact receipt identity with the direct bridge; private aggregate values are not duplicated into the job. |
| 6 | `status/`: categorical private exchange of one job status with its schema/contract, independently recomposed from the completion. The exchange by itself verifies neither source nor artifact bytes. |
| 7 | `backup.zip` and `restored/`: pack, inspect and restore the redacted job inventory, then independently recompute from the original generated prepared job source. The archive does not include original inputs or the entire journey. |
| 8 | Save the completion pin; verify the entire local journey separately with exact same-runtime generated recomposition. |

```bash
python scripts/demo_generated_return_journey.py --output-dir artifacts/generated-return-journey --verify-completion-sha256 YOUR_SAVED_PIN
```

The independent verification uses a fresh temporary directory, not a trust-on-first-use
re-hash of the supplied output. Do not edit the generated folder. Existing destination,
wrong pin, unexpected file, changed return/status/backup/restore or partial run must not
produce a successful verified outcome. Failure may leave a partial output without a
completion marker; use a fresh destination rather than overwriting.

The four generated strategy observations produce an exact arithmetic compounded result
of 0.019494 and 0.02 maximum drawdown; benchmark compounding gives 0.0079668599.
These are synthetic hand checks only, not investment claims. Native annualization of four
observations is descriptive and unsuitable for reliable performance inference. Reports,
including categorical status, remain private. No live trading, approval, rights or actual
customer acceptance is established. The exact marker is runtime-specific; no cross-platform
floating-point byte equality is promised.
