# Financial validity audit — reconcile the independently advanced main

At the B19 remote verification, main had independently advanced from
`3ca2a2c` to `0eb20e48eeaaec9f0588f67633102ce5d1a30a21`
(tree `51ffd12b24b12b41503395a270c4af80d9baa44e`). Main includes
audit work through B18 and additional independent finance-first
implementations and source repairs. The B19 review head
`7c24f62478335b281182fd5e57e2a2262edee34f`
(tree `b50fe2543144c6d26735fd04512b2d33586cb6b7`) shares
B18 `9c5eba4f594b3d1a722efb5f1fd9a1a970794986` as its merge
base with that main head. Main's changes relative to B18 touched
109 files; they are preserved byte-for-byte except the README and
320-item index where B19's scope is integrated.

The independent main already contains DOT-F19 bounded exact discrete
tracking/constraint enumeration and DOT-F15 funded capital/turnover
sensitivity. B19 complements these with explicit integer MILP
robust-wealth/target-tracking objectives, exact prior simulated
holdings/settlement chain, odd-lot residue and no-trade/fixed-fill
cost comparators, not a duplicate claim of financial closure.
The combined index retains main's entries and notes. Q189–Q191
merge the modeled implementation evidence, Q192 keeps both partial
cash and liability gates; all other 316 entries remain exactly
as recorded on main. Combined state counts: 67 scoped implementation
verified, 117 partial evidence gates, 21 blocked external evidence,
4 nonengineering boundaries, 1 existing negative result preserved,
110 not yet independently reviewed. These are roadmap statuses,
not a claim that those limitations are closed in real markets.

Targeted integrated regression: 112 tests passed, covering the new
B19 lot model, independent source-policy, ECB archive, paper clock
and pilot interpretation repairs, local compatibility, existing
cash-funded financial/allocator execution and all six leakage files.
The main's new v77 browser-runtime contract passed including its
15 hostile controls. The 323 existing public artifact hashes
remain identical (288 historical run and 24 risk results).
No historical result or holdout was rerun. No independent merge
into main, deployment or modification of main was performed.
The reconciliation merges these two existing histories only into
the dedicated review branch.
