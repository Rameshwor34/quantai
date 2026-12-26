# Private founder onboarding dossier: from generated trial to an authorized evaluation

This is an actionable local onboarding review, not a new product release or an invented
customer pilot. It combines existing exact current portable-trial acceptance, current
support diagnosis and independently replayed same-commit rights decision evidence. The
owner gets one ordered checklist rather than collecting disconnected receipts.

Prepare privately using the existing native tools:

1. Build/verify the current generated portable return trial against its exact trusted
   Git commit and retained archive hash.
2. Extract/run the fixed isolated trial and retain its completion SHA-256.
3. Run the current support diagnostic with the original archive/completion pins and
   retain the support summary SHA-256 (either default or explicit private-proof mode).
4. Use the existing rights-decision checklist and tool to create a decision packet for
   **the exact same full Git commit as the archive**, not an earlier generated example.
   For a generated demonstration, use generated/unknown declarations and no private
   supporting documents. Retain checklist pin and private rights proof pin.

Build the dossier with those local artifacts and independent pins:

```bash
python scripts/build_return_trial_onboarding_dossier.py \
  --repo . --revision EXACT_ARCHIVE_COMMIT \
  --archive artifacts/current-return-trial.zip --archive-sha256 ARCHIVE_PIN \
  --extraction artifacts/current-return-extraction --completion-sha256 TRIAL_PIN \
  --support-dir artifacts/current-return-support --support-sha256 SUPPORT_PIN \
  --rights-checklist artifacts/rights-checklist.json --rights-checklist-sha256 CHECKLIST_PIN \
  --rights-dir artifacts/rights-decision --rights-proof-sha256 RIGHTS_PROOF_PIN \
  --output-dir artifacts/return-onboarding
```

The command uses independent native support verification. That reproduces the whole
retained generated trial from trusted scratch, not retained code execution. The dossier
then checks the exact completion's child eight-challenge commitment and verified
generated scope. It independently recomputes the existing rights packet against the
same Git commit and original checklist. All affirmative owner or review declarations
would still be declarations, not independent legal clearance. The current archive
was admitted with missing root license material; if that posture changes, this fixed
dossier refuses and requests separate review rather than guessing.

## One practical onboarding checklist

Open the local HTML or read its JSON. The 15 actionable rows distinguish three generated
technical/host checks from nine separately required rights-review actions, plus three
future actual evaluation/release decisions. No completed human or buyer is counted.
If retained support is not complete, the internal technical verdict is withheld and its
safe next action is displayed; no eight-control success is inferred. Even if all eight
generated controls pass, external onboarding remains withheld.

For a future separately authorized evaluator, propose one customer-local bounded task:
validate independently supplied strategy/benchmark returns against an explicit date
ledger, inspect cost assumptions, and independently reproduce the report. Decide
objective support/error outcomes and actual consented observation before collecting
anything. Keep those actual observations separate from generated native tests. The
tool itself gathers no customer data, names, timings, or legal documents, and never
sends or contacts anyone.

Default output has two categorical files (JSON and self-contained HTML), no original
source paths, private digests, financial results, raw dates or customer details.
Optional `--private-proof` writes only explicitly supplied source/receipt commitments
and the linked child challenge digest separately. This is redaction for local use,
not authorization to share. Use `--support-private-proof` only if the input support
packet was created in that mode.

Retain the dossier SHA-256 and append `--verify-onboarding-sha256 DOSSIER_PIN` to the
same command and original evidence (same private proof options). Verification recomputes
both support and rights evidence; changed state, mismatched rights revision, forged
outputs, wrong pin or extra inventory fails closed. Use a new directory for a changed
diagnosis—do not overwrite old evidence.

No software license grant, external pilot permission, buyer adoption, market
performance, cost savings, commercial valuation, production approval or actual trade
is established. Keep this packet private.
