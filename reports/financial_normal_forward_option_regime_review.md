# B70 — Actual normal-model regime switch and signed European option lane

**Q068–073/Q077/Q078/Q101/Q103/Q115/Q118.** A bounded documentary
record of CME's 2020 clearing valuation regime changes and a new
conditional signed-forward European model. No actual option chain,
market implied volatility, exercise, assignment, margin, fill, strategy,
licensed exchange series or investment recommendation is claimed.

## What the venue actually documented

The official historical advisories describe a planned transition,
testing support, an effective valuation cycle, and a later reversal:

| Advisory | Document date | Documentary effective boundary |
|---|---|---|
| [20-152](https://www.cmegroup.com/notices/clearing/2020/04/Chadv20-152.html) | April 8, 2020 | Conditional plan for nonpositive energy underlyings, not a blanket completed switch |
| [20-160](https://www.cmegroup.com/notices/clearing/2020/04/Chadv20-160.html) | April 15 | Signed energy prices/strikes supported in testing environments |
| [20-171](https://www.cmegroup.com/notices/clearing/2020/04/Chadv20-171.html) | April 21 | Bachelier valuation from the April 22 end-of-trading margin cycle for listed products |
| [20-320](https://www.cmegroup.com/notices/clearing/2020/08/Chadv20-320.html) | August 13 | Revert to the prior Whaley or Black 76 methodology by product for August 31 trade date |

The [April notice PDF](https://www.cmegroup.com/notices/clearing/2020/04/Chadv20-171.pdf)
and [August notice PDF](https://www.cmegroup.com/notices/clearing/2020/08/Chadv20-320.pdf)
identify the LC European financial option and LO crude oil option among
the impacted clearing codes. The CL futures reference is distinct from
an option type. Only LC and LO are recognized in the bounded documentary
lookup; the respective prior/returned model identities are not inferred
from the general reversion announcement. This is not a complete venue
product list or current policy statement.

The negative May WTI settlement documented in B68 was on April 20; the
May future expired April 21. It predates the stated April 22 clearing
cycle; we do not retroactively apply an April 22 model to the expired
future or any actual earlier option quote. The April 22 same-day clock
is explicitly unresolved if the margin-cycle phase is unknown. The
August 31 notice gives an effective trade-date label, not a universal
intraday receipt or historical strategy-availability timestamp.
No actual market quotes, strikes, clearing models or account inputs
have been acquired or redistributed; public factual notices do not
grant proprietary exchange data rights.

## Explicit independent pricing model

The earlier normalized positive-forward call model and positive-spot
Black-Scholes/CRR model are untouched. They are not silently coerced
onto signed forwards or strikes. The separate
`normal_forward_option.py` takes explicit
`USD_per_barrel_per_sqrt_year` **absolute** normal volatility, not
an annual percentage. Let F, K be stipulated signed USD/barrel forward
and strike, T positive remaining years, D>0 deterministic discount,
sigma absolute annualized normal vol, s=sigma*sqrt(T), d=(F-K)/s.

For positive s, the discounted normal European call and put are
C=D[(F-K) Phi(d)+s phi(d)] and
P=D[(K-F) Phi(-d)+s phi(d)]. The equivalent implementation uses a common
nonnegative extrinsic value rather than subtracting large in-the-money
components. Put-call parity is C-P=D(F-K). At zero volatility the
deterministic payoff is returned; Greeks are withheld at this degenerate
boundary. Forward delta, gamma and absolute-vol-unit vega are reported
with units; there is no claim to spot delta, Black percentage-point
vega, American early exercise or an exact clearing-house method.
Indeed LC is identified in the notices as European financial, while
no LO exercise style is inferred from the regime lookup. The separate
European calculation cannot reproduce all CME margining or settlement
treatments.

Signed F/K invalidate the familiar normalized K/F, C/(DF), implied
log-vol scaling and call upper bound DF based on a positive underlying.
Only intrinsic lower bound and appropriate slope/convexity apply here;
normal prices can be positive even with a zero/negative forward.
Bounded implied normal vol inversion admits a target above intrinsic
inside the stated search bracket, rejects invalid/boundary/thin
unidentifiable premium and never emits a lognormal vol conversion.
Numerical values are hypothetical, not market calibration.

The one-expiry signed-call finite-grid LP uses native price bid/ask
intervals and intrinsic lower bounds; source/observed/evaluation
clocks are stipulated with exact age checks, no forward-looking quotes.
For neighboring signed strikes, require slopes between -D and zero and
nondecreasing slopes. Do not normalize by F or impose a zero-strike
unit anchor or a positive-F upper bound. Independently recompute the
bounds/slopes/convexity residual after solving, withhold stale,
disjoint or infeasible grids and report individual bounded absolute
vol inversions separately. No interpolation, matching across expiry,
calendar-arbitrage or continuous fitted surface claim.

## Independent generated verification

Five fictional F/K scenarios, not tied to any actual date or contract,
each with independently integrated standard-normal terminal payoffs
and parity/matched call inversion:

| F | K | Stipulated annual normal vol | Call USD/bbl | Put USD/bbl |
|--:|--:|--:|--:|--:|
| -5 | -10 | 12 | 5.566233 | 0.666233 |
| -5 | 0 | 20 | 1.938406 | 6.838406 |
| 0 | 0 | 9 | 2.513465 | 2.513465 |
| 5 | -3 | 7 | 8.018965 | 0.418965 |
| 6 | 12 | 15 | 0.680621 | 6.680621 |

The first two use T=.25/D=.98; the others .5/.99, 1/.95, .2/1
respectively. Ten independent integration checks, five parity checks
and five implied-vol recovery checks pass. An entirely fictional
five-strike signed slice (-15,-10,-5,0,5, F=-5) admits with zero maximum
reported constraint residual, while an uncrossed but increasing call
price grid is infeasible and withheld. Permanent tests verify finite
differences of forward Greeks, signed/zero cases, degenerate premium,
strict quote age/chronology/strike/price guards and independent
documentary switch boundaries.

`python scripts/audit_normal_forward_option.py` repeated byte-identically:
SHA-256 `fdfa0d4d61c27cd4d115b130a155e25be1c4028e687040a40bf4692dd210403c`.
Full Ruff, 94 focused tests passed (55 new normal/signed-grid and old
numeric-witness tests, 27 pre-trade margin, 12 paper option expiry).
No failure, skip or deselection; JUnit
`b880261c82515af2a0fb16b68e2d24f920b109e7325199eb7861b3e1d91f79ee`.

The unchanged older positive-grid CLI was also executed in the present
cloud runtime: six premiums 21,9,2,23,9,4; 27 inequalities, residual
zero and total normalized midpoint adjustment .01, all matching its
documented numeric witness. Its present stdout is 4,234 bytes SHA
`e614d9a77c59a2ea36a27165bcc60e1c98a0aa4571b0b53fdcf03025c1c4366b`,
not the original runtime's 4,357-byte receipt. Both receipts' scope
remains distinct; existing script/fixture untouched, no historical
receipt rewrite or cross-platform bitwise claim.

Q068/Q070/Q071/Q078 retain scoped model-only implementation; the
normal signed lane is separate and source applicability remains
conditional. Q069/Q072/Q077 now have a signed finite slice and explicit
bounded normal inversion, but real option quotes, volatility surface,
exact market clocks/liquidity, and calendar calibration are external.
Q073 obtains documented European LC identity, not actual exercise or
assignment. Q101/Q103 gain independently formatted dated clearing
notices, not historical receipt. Q115/Q118 gain distinct absolute vol
pricing semantics and zero/negative option inputs without weakening
prior positive equity domains. No change to benchmark campaign,
historical file, or product deployment.
