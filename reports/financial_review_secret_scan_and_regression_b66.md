# B66 — Correct public-response digest secret-scan findings and reverify integration

## Real CI blocker, not a leaked credential

For the review branch head `23229f97bb0028f7d20a56b78966b94be2b37e1e`, GitHub
reported [CI run 52198109396](https://github.com/Rameshwor34/quantai/actions/runs/52198109396).
Web build passed; lint/test was still running when inspected. The independent
secret-scan job failed in the generic-api-key rule at `API_SHA` in the
B58/B59 private-source Treasury audit scripts. It scanned a reported
30-commit range ending at B59. Do not confuse the earlier hosted scan range
with the current complete review branch. No secret text is needed or copied
from the scan log.

Using the exact scanner version pinned by CI, Gitleaks 8.24.3 (official
release tarball SHA-256
`9991e0b2903da4c8f6122b5c3186448b927a5da4deef1fe45271c3793f4ee29c`,
verified against the release checksum), repeated the history scan across the
complete corresponding review range:

```
gitleaks git --redact=100 --exit-code=2 --config=.gitleaks.toml \
  --log-opts='--no-merges --first-parent 89f87a4b9619d59c4ced9307c417d589c5f7c2c6^..23229f97bb0028f7d20a56b78966b94be2b37e1e'
```

The complete range has 36 commits and four findings, the original two plus
the same detector on B60 and B61. Before changing the policy, fetched the
four exact unauthenticated US Treasury Fiscal Data URLs documented in
the corresponding reports and independently SHA-256-hashed the returned
bytes. All four returned a JSON data array of the expected length and
matched the previously pinned source bytes **exactly**:

| Report / path (under scripts/) | Bytes | Data rows |
|---|---:|---:|
| [B58](financial_treasury_coupon_auction_review.md), audit_treasury_coupon_auctions.py | 5420 | 6 |
| [B59](financial_treasury_delayed_issue_review.md), audit_treasury_delayed_issue.py | 8231 | 11 |
| [B60](financial_treasury_tips_auction_review.md), audit_treasury_tips_auctions.py | 9248 | 8 |
| [B61](financial_treasury_auction_curve_context.md), audit_treasury_auction_curve_context.py | 5966 | 8 |

The corresponding four hash constants are used as exact byte integrity
pins, not keys, passphrases, bearer tokens, API parameters, or credentials.
Their public source retrieval requires no credential. Raw captures were
not added to the repository. Treasury's [public-data terms](https://fiscaldata.treasury.gov/about-us/)
are distinct from rights for commercial upstream market data.

## Minimal correction and hostile controls

Retain all default Gitleaks rules and the existing generated fixture
allowlist. Add four separate allowlists only within the existing
`generic-api-key` rule, each requiring both its exact anchored source path
and exact full public-response digest. The digest from any of the four other
paths is not allowed at the wrong path. No rule, workflow step, detector,
entropy threshold, file, directory, or general SHA-256 pattern is disabled.
No history rewrite.

The same scanner and same 36-commit range after configuration change
returned exit code 0 and zero findings; before, exit code 2 and four
findings. Also directly exercised the scanner on a temporary artificial
fixture outside the repository: four exact allowed path/digest pairs,
four cross-paired real public digests in other allowlisted paths, four
newly generated fictional high-entropy tokens in the allowed paths, and
four original digests in an unrelated path. It reported all 12 deliberately
unallowed controls and none of the four exact allowed controls (exit code 2
as expected). The fixture contains no real credential or customer data.
Five permanent regression tests separately check the policy structure,
exact declared pins and wrong path/value controls.

This resolves verified false positives only. It does not establish that
the project has never held credentials, that all secret formats are
detected, or that production protection has been independently verified.
The hosted run for the exact new revision must still be observed; the
failed prior run is not rewritten.

## CPU test integration

The cloud workspace did not retain the B53 runtime installation across
restores. Reinstalled the four existing pinned CPU/runtime packages from
the official CPU PyTorch index and PyPI, using no dependency upgrades or
lock changes. The torch, filelock and fsspec wheel hashes exactly match
[the prior B53 receipt](financial_review_runtime_verification_b53.md);
the NetworkX 3.7 wheel hashes to
`e3fd2c13a7814cee3746340d8d7f8598a67f16a58bf47fb7f8793fab6efca1b0`.
Local Python 3.12.16, torch 2.16.0+cpu, NetworkX 3.7, Polars 2.2.0,
requests 2.34.2, NumPy 2.3.5, scipy 1.17.0, pandas 2.2.3, PyArrow 25.0.1,
scikit-learn 1.8.0; CUDA unavailable; bounded OMP/MKL thread counts of one.
Not a fully lock-equivalent runtime or a benchmark of the user's laptop.

First actual scope: every added/changed top-level test module relative to
main `4815a803f655e1b7cfab3efed100d0e04d036694` at B65, plus the complete
mandatory leakage suite; 644 tests (618 tests across 34 review modules and
all 26 mandatory leakage). Zero failures, skips or deselections, including
the previously blocked LSTM case. JUnit duration 105.560 seconds, JUnit
SHA-256 `dfe9c1feacc6ff1726e9ff11f2fc4aaa3ac943275f7341d130c73f1adc3d9b24`,
selected test paths SHA-256
`14d6eec09993733c823796f7dcbb76381ea7a3b81245a789827a0a62bd5d634a`.

Final actual run with the new five-test configuration regression module
included in the same selection: **649/649 passing**, 623 changed-module
cases across 35 modules plus all 26 mandatory leakage cases. Zero failures,
errors, skips or deselections; no overlapping previous counts added.
JUnit duration 101.751 s, SHA-256
`d5fb2fa00a515855f7048f9c1e7ee0d92b4cd9ed5c6c2be8bb019d610dc23a85`;
35 ordered test paths SHA-256
`02fbeddb193908b0f211a11fe992eedbb4ad12c2be578e6b46a3be8bfe9f3637`.
Full repository Ruff passed; existing AnyIO deprecation warning retained.

The 323 existing public JSON artifacts are byte-identical between main
and B65 (`git diff --exit-code origin/main HEAD -- apps/web/public/data`).
No historical campaign or data download/replay was run to produce a new
financial headline. No credentials, historical holdings, test artifacts,
binary wheels, raw response data or new deployment were committed.

Q101/Q292/Q293 and Q014 remain their prior dispositions: actual public
content pins independently verified, narrowed secret-scan policy tested,
and local integrated verification, but no real provider authentication,
secret custody, independent deployment or actual historical membership
evidence is established.
