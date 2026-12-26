# Redacted private portfolio stress review (M1305–M1312)

This is a stress-specific review of **two native aggregate receipts**, not the
general private project launcher or its validation manifest format. It pairs
the M1153–M1160 private portfolio valuation receipt with M1265–M1272's
hypothetical stress receipt for the exact same portfolio input. It does not
execute a forecast, model, portfolio transaction, liquidation, order,
real broker integration or market-data retrieval. No paid service is needed.

The default review has no original source-file access. It admits two
independently pinned local native receipts, validates canonical frames,
internal digests and reviewed summary identities, and produces a redacted
summary. A separate explicit mode recomputes both receipts using the owner's
original portfolio and scenario files. Neither mode authenticates market
marks, FX, owner authority, actual source rights, commercial use,
regulatory eligibility, or stress probability.

## 1. Prepare private receipts and independent pins

Use the existing [private portfolio intake](private_portfolio_intake_guide.md)
and [private stress intake](private_portfolio_stress_guide.md) to generate
native local outputs. The supplied scripts/fixtures inputs are generated
test data only. Do not commit or upload actual customer data.

Keep receipt files in a private directory and separately record their exact
SHA-256 digests. File digests accompanying unknown external content are not
independent attestation. Example using an existing private directory:

~~~powershell
python -I -S -B scripts/validate_private_portfolio.py create scripts/fixtures/private_portfolio_intake_demo.json --out artifacts/valuation-fresh.json
python -I -S -B scripts/validate_private_portfolio_stress.py create --portfolio scripts/fixtures/private_portfolio_intake_demo.json --scenarios scripts/fixtures/private_portfolio_stress_demo.json --out artifacts/stress-fresh.json
$v=(Get-FileHash artifacts/valuation-fresh.json -Algorithm SHA256).Hash.ToLower()
$s=(Get-FileHash artifacts/stress-fresh.json -Algorithm SHA256).Hash.ToLower()
~~~

Declare conservative source-class labels for each input role. Vocabulary:
synthetic-fixture, conditional-review, research-only, access-blocked,
customer-rights-required, unverified, unknown-source. These are self-reported
routing labels inherited from the existing policy vocabulary; no ownership,
commercial rights, license or actual source graph is verified.
Do not label actual customer data synthetic.

## 2. Redacted manifest or HTML, no source read

Choose one format and a fresh explicitly named output. Existing files
cannot be overwritten. This is a single-file write, not a multi-file
transaction; request the other format separately.

~~~powershell
python -I -S -B scripts/review_private_portfolio_stress.py create --portfolio-receipt artifacts/valuation-fresh.json --expected-portfolio-receipt-sha256 $v --stress-receipt artifacts/stress-fresh.json --expected-stress-receipt-sha256 $s --portfolio-source-class synthetic-fixture --scenario-source-class synthetic-fixture --format json --out artifacts/stress-review-fresh.json
python -I -S -B scripts/review_private_portfolio_stress.py create --portfolio-receipt artifacts/valuation-fresh.json --expected-portfolio-receipt-sha256 $v --stress-receipt artifacts/stress-fresh.json --expected-stress-receipt-sha256 $s --portfolio-source-class synthetic-fixture --scenario-source-class synthetic-fixture --format html --out artifacts/stress-review-fresh.html
~~~

JSON is a canonical evidence-review manifest with native receipt and
declared original-source digest commitments, bounded aggregate counts,
explicit source classes, scenario ordinal/status and directional attribution.
It contains no direct financial amounts, raw holdings, instrument or currency
identifiers, underlying timestamps, or local input paths.

HTML is a static redacted local risk-team/customer review. It omits even
digest commitments and contains no JavaScript, forms, analytics,
external stylesheet, image, font or network link. It displays coverage,
scenario statuses, shock counts, signs of aggregate components, declared
source classes and unresolved limitations. Amounts and symbols are omitted.
It can be opened or printed directly. Counts, directional effects and
digest commitments can still be commercially sensitive; neither output is
intended for automatic external sharing.

## 3. Optional original source recomputation

Only when the owner explicitly authorizes access to the original local
portfolio and scenario files, supply **all four** optional switches. This
changes the verification mode to original pinned sources recomputed and
invokes exact source calculation for both native receipts.

~~~powershell
$p=(Get-FileHash scripts/fixtures/private_portfolio_intake_demo.json -Algorithm SHA256).Hash.ToLower()
$q=(Get-FileHash scripts/fixtures/private_portfolio_stress_demo.json -Algorithm SHA256).Hash.ToLower()
python -I -S -B scripts/review_private_portfolio_stress.py create --portfolio-receipt artifacts/valuation-fresh.json --expected-portfolio-receipt-sha256 $v --stress-receipt artifacts/stress-fresh.json --expected-stress-receipt-sha256 $s --portfolio-source-class synthetic-fixture --scenario-source-class synthetic-fixture --format html --original-portfolio scripts/fixtures/private_portfolio_intake_demo.json --expected-original-portfolio-sha256 $p --original-scenarios scripts/fixtures/private_portfolio_stress_demo.json --expected-original-scenarios-sha256 $q --out artifacts/stress-original-review-fresh.html
~~~

Omit these switches entirely for aggregate-only review. Coherent but
different stress results can pass source-free arithmetic checks if supplied
with different receipt digests; they cannot verify against the prior
original scenario source. Exact source recomputation is not external proof
of the data's truthful provenance.

For either format, preserve the written review SHA-256 independently and
recompute using exactly the same receipt pins, classes, format, and
(if applicable) original-source options:

~~~powershell
$r=(Get-FileHash artifacts/stress-review-fresh.html -Algorithm SHA256).Hash.ToLower()
python -I -S -B scripts/review_private_portfolio_stress.py verify --portfolio-receipt artifacts/valuation-fresh.json --expected-portfolio-receipt-sha256 $v --stress-receipt artifacts/stress-fresh.json --expected-stress-receipt-sha256 $s --portfolio-source-class synthetic-fixture --scenario-source-class synthetic-fixture --format html --review artifacts/stress-review-fresh.html --expected-review-sha256 $r
~~~

## Semantic review contract

Reuse the existing M1273–M1280 private portfolio semantic validator, then
separately reconstruct complete currency-level baseline cash and position
values from local cash/position totals and the implied base conversion.
For active complete currency, factor = reported currency base NAV divided
by reported local total. Base-currency identity must equal 1; complete cash
and position split must reconcile. This does not authenticate an FX quote.

The stress baseline must have identical original portfolio bytes/digest
commitment, valuation clock, base currency/minor precision, coverage
counts, NAV completeness and value. Each scenario's ordinal, status,
declared axis counts, exact rational multipliers and currency ordering are
checked. Nonidentity currency multipliers cannot apply to ineligible axes.
Nonidentity currency shock counts are bounded rather than reconstructed:
explicit 0% shocks are indistinguishable from omission in the aggregate
multiplier. Instrument overlay counts are exact across currencies and
cannot exceed held-position counts.

For each complete currency cash C and positions P already expressed in base
minor units, local price factor g, FX factor f and supplied aggregate
instrument overlay effect E at baseline FX, verify:

~~~text
Currency-price effect = P*(g - 1)
Post-overlay positions at baseline FX = P*g + E
Cash FX = C*(f - 1)
Opening-position FX = P*(f - 1)
Price × FX interaction = (P*(g - 1) + E)*(f - 1)
Stressed cash = C*f
Stressed positions = (P*g + E)*f
Total change = stressed cash + stressed positions - C - P
Residual = total change - all five attribution effects = 0
~~~

When overlay count is zero, E must be zero. With positions, aggregate
post-overlay price must be between original currency-only value times
1e-8 and times 6, the native shock-factor bounds. This only checks aggregate
feasibility; instrument prices and individual shocks are not recovered.
Exact original recomputation is required to verify instrument identities.
All monetary fields sum exactly across currencies, and total change fraction
equals change divided by positive baseline NAV. An incomplete baseline
requires null monetary fields everywhere, including unaffected currencies,
and all reported directions withheld. The native currency-only
reconciliation claim is checked for logical consistency without claiming
source execution was authenticated.

## Generated evidence and limits

The three supplied scenario direction outcomes are zero (no shock),
decrease (combined price/FX case including decreasing interaction), and
increase (currency-only case). This is a generated illustration, not a
ranking, forecast, recommendation or risk certification. Every authorization
flag remains false.

Native receipt pins: valuation
7d094b7576590983b9bb37201a18d7506d8ffe602476254b2ee6a641a724a942;
stress 01ac6ca9f6e6026f58280805c2bc543954878646455474625c4b51ffc585c02f.
Original portfolio
1675960737a2cc37f5d5556fdd892c676381e7e8c9d78bffc23495c35eea00d7;
scenarios 61d003f4ee3c35a261361835149d4a1c444dd93beaf3d49dd4c01b2212a7175e.

Two independently produced local copies of each output were byte-identical;
all eight outputs independently reverified:

| Mode/format | Bytes | SHA-256 file |
|---|---:|---|
| Aggregate JSON | 3946 | 003a84ae252509911b1997bda5ead87e1ed6a73a45d04a3cdfea6cb7f500d1d3 |
| Aggregate HTML | 3627 | 354d84c40f987c396c053d57615764968392349c56085f911c723ce0fb1c51a9 |
| Original JSON | 3951 | 7a5621ec0c5e13e5bda550f43e6b3e24e5860f07609fb6302245e2b9b373e186 |
| Original HTML | 3632 | ef9247db02727fb1f823e86c388ea26e16a15f1660ebc2f682fc06e1ee0509be |

Aggregate canonical review body SHA
19bda22ee230547e4aed9dc4f14c970ad6d22378300249c767a3a68a1463718d;
original canonical body SHA
fae9c8561b935fdaab61a2097f0f7b4c909e6a3336e30725b42fc543d47b6d4d.
53 focused tests passed, repo-configured Ruff clean, dependency-free isolated
CLI verified. Tests include rehashed but inconsistent native summaries,
baseline cash split, cross term and shock grid, infeasible overlays, count
and status forgery, stale/missing null gates, coherent alternate-source
limitations, original-source verification, no overwrite, maximum
16-currency × 16-scenario admission and output redaction.

| Milestone | Deliverable and value |
|---|---|
| M1305 | Exact independently pinned native receipt pairing and source identity linkage |
| M1306 | Existing summary verification plus baseline cash/position and unit consistency |
| M1307 | Strict scenario multiplier grid, counts, status and currency coverage gates |
| M1308 | Exact visible price/FX/cross/aggregate arithmetic and overlay feasibility limits |
| M1309 | Incomplete whole-stress withholding and explicit aggregate vs original verification |
| M1310 | Redacted manifest/HTML with source declarations and no clearance |
| M1311 | Local fresh output CLI, exact recomposition and repeated generated outputs |
| M1312 | 53 focused adversarial tests and risk-team onboarding guide |
