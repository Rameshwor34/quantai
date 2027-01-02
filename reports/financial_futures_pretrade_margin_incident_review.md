# B69 — Actual pre-trade margin supervisory incident and local funding gate repair

**Q065/Q066/Q067/Q074/Q101/Q103/Q214/Q118.** Retrospective public
regulatory facts and generated offline test scenarios; no actual
customer, broker account, transaction, liquidation, exchange access,
current margin schedule, or investment recommendation. This is a
bounded implementation improvement, not compliance certification.

## Documentary evidence, with instrument and clock boundaries

The CFTC's [September 28, 2021 settled order](https://www.cftc.gov/media/6421/enfinteractivebrokersorder092821/download),
sections II.B.1(a)/(b), II.B.2, and its [parallel release](https://www.cftc.gov/PressRoom/PressReleases/8432-21)
describe two electronic system failings at Interactive Brokers on April
20, 2020: inability to handle negative oil futures price messages
properly and ineffective pre-trade initial margin enforcement.

The instrument nomenclature matters. The order distinguishes the
NYMEX CL physical futures May 2020 reference, smaller QM contracts
and ICE Futures Europe WTI cash-settled futures. The specific margin
failure under II.B.1(b) refers to **long ICE WTI**, not a general CL,
QM, short-side or clearinghouse margin schedule. The order records an
April 20 long-side house initial margin of **$8,462.50 per contract**.
The broker's reported implementation had limited the required capital
to the smaller of the contract's notional amount and the house
requirement. At sufficiently low positive prices, the CFTC observed
the resulting customer contract capacity was more than triple the
normal pre-trade requirement. This is a report of the specific
incident, not a general assertion about other accounts or current
broker policies. The broker reported a correction deployed April 21
for April 22 business date.

The public [ICE contract specification](https://www.ice.com/products/213/WTI-Crude-Futures/)
distinguishes cash settlement for its WTI instrument based on the
penultimate NYMEX settlement, and gives a 1,000-barrel unit. It is the
currently published description, not an archived complete 2020
margin or multiproduct rulebook. The order separately records the
NYMEX negative settlement of -$37.63 and the cash contract link.
For the arithmetic witnesses we explicitly stipulate a 1,000-barrel
multiplier consistent with that description. No undocumented exact
historical broker notional formula, short-side margin, clearinghouse
tier, maintenance margin, portfolio offset, actual customer funding,
or fill has been inferred.

Two independently dated prior venue documents are useful for failure
prevention: [CME 20-152, April 8, 2020](https://www.cmegroup.com/notices/clearing/2020/04/Chadv20-152.html)
described arrangements for nonpositive energy option underlyings, and
[CME 20-160, April 15, 2020](https://www.cmegroup.com/notices/clearing/2020/04/Chadv20-160.html)
made signed futures and strike testing environments available for
energy products. The latter predates the April 20 incident by five
calendar days. These dated notices and the later CFTC order do not
establish an individual's receipt, handling, exact intraday
publication or account-specific permission. Current product
documentation is not proof of historical ingestion. The regulatory
finding is distinct from any claim that QuantAI exhibits that same
broker flaw or that this project meets regulatory standards.

No customer-level data, venue message files, proprietary margin
tables or historical orders were accessed or committed. All retained
numbers are isolated public documentary facts or calculations from
explicit hypothetical assumptions.

## Hypothetical cap regression, not an execution strategy

For illustration, set independently stipulated excess collateral to
$25,000 and size the generated cash-settled contract to 1,000 barrels.
The correct simplified full-house-margin screen admits a funding count
of floor(25,000 / 8,462.50) = 2, independently of quote sign.
Eligibility/access, other risk factors and actual order authorization
are not evaluated by this arithmetic. For **positive** fictional
prices only, recreate the documented cap as a diagnostic counterfactual.
At $2.50 per barrel the positive notional is $2,500, so the erroneous
arithmetic would report capacity for 10 contracts rather than 2.
At $0.01 it would report 2,500 instead of 2. These are imagined capacity
comparisons, not actual account orders, not evidence that the broker
used these particular prices, and not advice about taking leveraged
positions. At zero or negative prices the erroneous-cap division is
withheld rather than inventing a historical signed-notional policy or
claiming infinite/negative capacity.

The existing local model already used a declared absolute gross
initial requirement rather than capping it at notional. However,
inspection found a **different real local implementation defect**:
increased exposure was checked against post-trade equity only, including
a favorable modeled incoming execution-to-settlement gain. Such a gain
is not already-posted initial collateral.

Reproduced the exact defect by executing the pre-edit module at review
parent `ea4bad0de4c387be38eeada9b444dac5f7a3c4be` in isolation.
With $5,000 already marked fictional collateral and the documented
$8,462.50 initial requirement stipulated, a generated buy at $1 where
the given mark is $5 implies $4,000 favorable mark gain. The old model
accepted one contract, reporting $9,000 collateral after accounting.
This is a synthetic logic witness, not a claim of an actual broker
fill or authorized trade. The fixed model rejects the batch before
crediting that $4,000, retains zero contracts and $5,000 collateral,
and identifies insufficient pre-trade capital. The original
`futures_report` entry point is repaired rather than designing a
duplicate execution path.

The model now requires *both*:

1. Already-marked opening ledger equity less stipulated batch fees
   covers the proposed gross initial margin before adding/reversing
   exposure, without favorable trade-to-settlement P&L financing the
   opening or another leg in the same atomic batch.
2. The independent post-batch marked equity also meets initial margin.

No price-notional cap, cross-contract margin offsets or fictional
partial execution. The legacy diagnostic reason is preserved for
a batch failing the prior post-batch check; a new pre-trade reason
distinguishes the sole newly caught shortfall. Genuine modeled closing-only
reductions with nonnegative resulting equity are not newly forbidden,
and a locked/halted/unknown status still withholds even when signed
marks and collateral are present. A model's carried-position mark
is assumed already posted at the stipulated ledger boundary; real
temporal cash receipt, execution, legal netting, liquidation and
account restrictions remain unproved.

The old generated derivative scenario remains byte-identical under
the corrected code, SHA-256
`bedd326a1ea86752ae797b98017fd12f6f56bd656986842de312bc6f44a2f35b`.
No historical receipt changed.

## Verification and open scope

The documented amount and entirely hypothetical witnesses are in
`scripts/audit_futures_margin_incident.py`, which exercises the
existing core futures model. Seven exact quote cap witnesses (five
positive, two nonpositive withheld) and six generated model checks,
repeat stdout SHA-256
`65d9a4244ee2e204bbfeda7fe958a6463dd1d5af972f32edf4589afbf93909f6`.
Full Ruff and 93 focused tests passed (27 new pre-trade tests, 54 earlier
signed quote cases and 12 existing variation cash tests); no failures
or skips, JUnit hash
`53530d43279d20464e2b7c4827e521d7bed34bf6b39e9e6ad01f1e0f57014c8c`.
New tests cover long/short hypothetical funding, low/zero/negative
marks, fees, independent post-batch failure, closing reduction,
atomic roll, locked/unknown/halted market and old fixture exactness.

Q065/Q066/Q067 scoped implementation and this independent evidence
do not imply real house or clearing margin agreement or execution
integration. Q074/Q214 remain partial for actual funded account,
cash/collateral timing and broker statements. Q101/Q103 remain
partial: dated official advisories and a settled order, not
actual receipt or full market data. Q118 gets further signed-price
and margin-independence evidence, not an account access or price
forecast. No live trade or financial claim.
