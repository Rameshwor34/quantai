# Financial audit B29 — fictional accrued lending claims, collateral and impairment

Q098 requests a research-only DeFi lending/borrowing rate scenario using
authorized historical observations. The existing separately supplied
perpetual-funding, signed financing, and token-entitlement lanes remain
unchanged. The audit's historical rate requirement is **not satisfied**:
no authorized independently pinned historical protocol rate panel or
contract/settlement evidence is present in the reviewed inputs. This
generated-only narrow accounting witness is preparatory arithmetic, not an
actual protocol integration, historical rate observation or investment
analysis. No network, wallet, order, lending, transfer or contract execution.

## Fixed book, rate availability and accrual

Three distinct symbolic units represent pledged collateral, an independent
unpledged accrued supply claim, and debt. No double count of the supply
claim as pledged collateral, implicit peg, or debt financing as free cash.
The opening ledger and terms have explicit publication/observation clocks
strictly before opening. Every contiguous whole-day interval requires its
own separately stated nonnegative annual supply/debt rate (APR, not APY),
effective throughout the period and published and observed strictly before
that interval's start. Revisions known only afterwards cannot backfill.
Exact day-count conventions ACT/360 and ACT/365F are explicit. Simple
accrual uses the opening principal; interval-compounding uses the last
known supported outstanding claim/debt balance. There are no new advances
or withdrawals, no reinvestment across positions, and counted interest is
an accrued claim/liability rather than spendable supply withdrawal.

Given rate (r) in bp and interval days (n), interest units are
`base_units * r * n / (10000 * basis)`, with the appropriate fixed principal
or outstanding balance. Values use exact fractions; no hidden rounding.
The separate invented fee is stated units times unit reference cost, paid
only from stipulated free reference cash. It is not a real gas estimate,
block fee or observed transaction. A fee observation must not predate
the interval end and must be known before report. Insufficient free cash
withholds the affected and subsequent state; debt is not implicitly added.

Opening and ending marks for pledged collateral, claim units and liability
units are separately supplied exact endpoint references observed by the
later report, not contemporaneous executable quotes or strategy information.
No assumed equal denomination or stablecoin peg. Each interval reconciles
the exact change in equity to opening-unit mark changes (debt signed
negative), interest at closing references (new supply positive; debt
negative), and the separate stipulated fee. Equity equals fair pledged
collateral plus supply claim and free reference cash minus full debt.
Collateral haircut affects eligibility, **not** fair equity; unpledged
claims/free cash never enter eligible pledged collateral. Required
collateral equals full marked debt times the separately stated ratio.
This is a diagnostic threshold, not an actual liquidation price or a
protocol rule. A missing rate or endpoint, late observation, unsupported
opening or conditional breach stops downstream balances rather than
simulating repayment, sale or recovery. Retain the last supported row
and, if its threshold is breached, the exact pre-resolution conditional
equity and collateral gap. No actual intraperiod path or solvency inference.

## Fictional exact example

The stipulated opening book has 10 collateral units at 100, 100 supply
units at 1.2, 400 debt units at 1, and 20 separate free cash. Opening
fair equity 740, eligible collateral 800 (20% haircut), required 600
(1.5 times debt). Three consecutive 10-day ACT/360 intervals use fixed,
generated APR pairs (360/720, 720/1440 and 360/1080 bp). Each pays a
fictional fee of three reference units. With interval-boundary compounding:

| Period | Supply claim units | Debt units | Conditional marked equity |
|---|---:|---:|---:|
| P1 | 100.1 | 400.8 | 726.32 |
| P2 | 100.3002 | 402.4032 | 693.878956 |
| P3 | 100.4005002 | 403.6104096 | 727.87019064 |

Separate simple accrual test yields terminal supply 100.4 and debt 403.6;
free reference cash is 11 under both. This describes different algebraic
conventions, not actual lending performance or returns.

At the same final supported fixed book, three deterministic stresses show
different exposure channels. Supply impairment is stipulated only, and
does not reduce debt or improve eligible pledged collateral. A joint
collateral impairment/mark, supply impairment/mark and debt-mark stress
keeps the same issued balances; it withholds any actual recovery after
threshold breach.

| Stipulated stress | Conditional equity | Collateral shortfall |
|---|---:|---:|
| Collateral mark ×0.7 | 427.87019064 | 45.4156144 |
| Independent supply claim recovery fraction 0.25 | 637.50974046 | 0 |
| Joint mark/claim impairment | 261.244819548 | 153.95717584 |

All values are deliberately generated and no recovery rate is empirical.
Even a no-shortfall scenario can lose substantial fair equity. Actual
contract risk includes oracle failure, contract vulnerabilities,
governance, chain/finality, custody/claim enforceability, available
liquidity, insolvency and legal/operational issues, none quantified here.

## Reproduction

```sh
python -B scripts/audit_fictional_lending_economics.py --input scripts/fixtures/financial_fictional_lending.json
```

Input SHA-256 `57c2158186e81885a0da843169c1e307d9915abfa1c3a6ea953b3835a7f0d254`;
canonical receipt `f54286708652a651554b508d93e31aaf0e096b3e377ab01a574648f736815b66`;
two byte-identical JSON outputs SHA-256
`0926c4168adad066643fa15059f5f719ec03c65ece1ebc354232f80a13b89efd`.

182 distinct focused and regression checks passed, including 27 new
fictional-lending tests, the signed financing, signed target, token
entitlement, cash-funding paths and the mandatory leakage suite. Scoped
Ruff passed.

Q098 remains **partial evidence gate**: historical authorized lending
observations and provenance/rights; actual contract/time-varying supply and
borrow rate definitions, interest index conventions, debt/pledge terms,
market marks and fee observations; validated liquidation/settlement and
recovery evidence; scenario calibration. No actual platform access or
claim of legal permissibility. The existing real research/holdout is
untouched. This does not facilitate actual crypto lending/borrowing,
trading, mining, transfers or financial recommendations.
