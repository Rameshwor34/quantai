# Buyer readiness review: evidence checklist

This is an internal, local decision aid for a prospective design-partner
evaluation. It is neither a sales readiness score nor a commercial license,
security certification, pricing model, valuation, actual market performance
claim or proof that a buyer has accepted the product.

The review requires two independent evidence chains:

1. A complete seven-file native acceptance directory with its separately
   recorded completion SHA-256. Native acceptance is re-run from the
   checked-in generated inputs or explicitly supplied original pinned local
   source manifest; it is not merely a receipt parser.
2. A separately recorded buyer evaluation archive hash, trusted local exact
   Git commit, extracted buyer kit rehearsal directory and rehearsal receipt
   hash. The native package verifier rechecks all exact archive/tree/receipt
   bytes and the trusted source parity, then derives an independent same-runtime
   reference using trusted Git blobs in a fresh scratch directory. It never
   executes the extracted archive tree.
   This is generated fixture evidence, even if the acceptance directory
   comes from a separate local asserted source. Historical execution itself
   is not newly observed by this review.

Make the output a new local directory, outside the checkout or under ignored
artifacts. The two files are a static readable HTML checklist and a JSON
manifest with evidence commitments, categories and HTML digest. The latter
is written last. Record both returned hashes separately.

## Create

With independently recorded pins from the actual acceptance and kit
workflow, use the trusted checkout (shown as one command per operation):

    python -I -S -B scripts/review_buyer_readiness.py create --directory <fresh-review-dir> --acceptance-dir <acceptance-dir> --acceptance-sha256 <acceptance-pin> --archive <evaluation.zip> --archive-sha256 <archive-pin> --repo <trusted-local-repo> --revision <trusted-commit> --rehearsal-dir <extraction-dir> --rehearsal-sha256 <rehearsal-pin>

For local asserted acceptance inputs add paired options:

    --original-manifest <original-local-input-manifest> --expected-original-manifest-sha256 <independent-original-pin>

If omitted, only the fixed generated acceptance reference qualifies.
Manifest and pin must either both be present or both omitted. The reviewer
does not copy the original private inputs, native receipts, raw financial
metrics, account identifiers, filenames, dates or monetary values.

## Verify

Re-run the same input arguments with the verify command and independent review
manifest hash:

    python -I -S -B scripts/review_buyer_readiness.py verify --directory <review-dir> --expected-review-sha256 <recorded-review-pin> --acceptance-dir <acceptance-dir> --acceptance-sha256 <acceptance-pin> --archive <evaluation.zip> --archive-sha256 <archive-pin> --repo <trusted-local-repo> --revision <trusted-commit> --rehearsal-dir <extraction-dir> --rehearsal-sha256 <rehearsal-pin>

Repeat the optional original local manifest pair when applicable. A
successful exact verification checks both evidence chains again and
reconstructs both output files byte for byte. It does not execute the
buyer archive. Any missing, extra, altered or incomplete receipt or output
causes failure. A partial output from an I/O failure is not verified:
preserve it for local diagnosis and retry in a fresh directory. Nothing
is overwritten or automatically repaired.

## Interpret the matrix

Engineering check passed means the specific supported local arithmetic
workflow or source-byte identity check met its current contract.
Withheld / mismatch is not a passing workflow: resolve the specific nominal
NAV gap, declared execution reconciliation mismatch, or incomplete portfolio
valuation/stress. A verified review can validly report this condition.
Generated rehearsal evidenced means the checked-in synthetic output
commitments and trusted extracted source parity are verified; it cannot
upgrade a missing or mismatched local acceptance result.

The remaining line-item gates are explicitly missing separate evidence:
cross-workflow account linkage, source/data rights, software rights, actual
buyer fit, independent domain verification, security and privacy, deployment,
reliability, commercial fit, and external distribution permission. The
matrix describes separately required evidence for each without assigning a
score or pricing. Do not infer readiness from the count of checked lines.

External sharing is not cleared even for the privacy-reduced HTML. The JSON
contains digest commitments that can remain sensitive, while the HTML omits
these. Keep both local until the actual audience, intellectual property,
data rights, source consent and confidentiality are reviewed and approved.
Native financial receipts remain in their original local directory. There
are no external links, assets, JavaScript, analytics, network calls,
credentials, actual trades or purchased services in this workflow.
