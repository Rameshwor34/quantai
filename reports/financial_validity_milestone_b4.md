# Financial validity audit B4 — conditional free-cash interest

Audit Q044, Q052, Q192 and Q248. This extends the existing cash-funded
execution ledger and does not change the older zero-interest replay or its
historical evidence. It is not a financing quote, borrowing/deposit
arrangement, a risk-free market return, or a broker statement.

## Explicit convention and ledger

For the cash-funded financial-audit CLI only, supply both optional fields:

    "cash_accrual_policy": {
      "currency": "USD",
      "day_count": "ACT/360",
      "quote_basis": "stipulated_free_cash_simple_annual_bp",
      "source": "synthetic stipulated cash-rate assumptions"
    },
    "cash_annual_bps": [360, 360, 360]

The source string must be explicit and the cash currency must match the
common portfolio currency. Each period's stipulated annual basis-point
quote applies over the exact positive whole-day interval from the
initial valuation or prior endpoint to the current endpoint; only
ACT/360 and ACT/365F are supported. Intraday/non-whole-day and ambiguous
timezone boundaries are rejected, not approximated. These are simple
accrual conventions with interest capitalized into modeled free cash
at the end of each period. A rate of 360 annual bp over three days yields
0.0003 period return at ACT/360 (0.00029589 at ACT/365F). Negative stipulated
deposit rates are supported above -100% per accrual period; missing or
nonfinite quotes fail without filling. No implicit conversion from
Treasury yield levels, SOFR/OBFR or a discount curve.

The existing cash ledger applies interest only to free cash remaining
after modeled fills and expenses, immediately settled by this narrow
simulator. No interest on invested risky positions, collateral, reserved
or unsettled amounts is invented. This is distinct from the benchmark's
explicit risk-free period return, which stays a separate input. No
borrowing, real settlement/collateral or multi-currency funding source
is asserted. Source knowledge is checked by the A3 gate: the independently
declared annual quote's event and availability must be at or before the
opening valuation cutoff; its row receipt binds the cash convention and
currency. Those checks do not independently verify a lender or data
provider.

The added ledger identity is terminal NAV = initial cash + marked-market
P&L + free-cash interest - modeled transaction cost. The paired
frictionless strategy uses the identical declared annual quote schedule;
its cash balance can differ endogenously. Its bridge now explicitly
includes the difference in cash interest. Without the optional fields
the legacy output and zero-interest behavior are preserved.

## Verification and limits

Synthetic hand witness: 100 units initially idle for one day at 360 annual
bp, then buy with a 1% fee, earning 10% on the invested amount before
sale with a 1% fee, then hold proceeds idle for three days. End
NAV is (100 × 1.0001 / 1.01) × 1.10 × .99 × 1.0003.
All-cash reference, positive/negative day count, missing rate and
opening-availability rejection have separate tests. 34 focused tests
passed, including the legacy 18-run execution study matrix and source/
currency gates; all five additional multibar portfolio tests passed after
restoring the existing cvxpy dependency. An independent baseline checkout
and the changed code reproduced the exact same legacy execution study
receipt SHA-256: 701acd49f45e6577e04ae9869f3dcd79bac4269c096d964b7c99b30497814c38.

Existing [cash-loan evidence review](paper_cash_loan_accrual_guide.md)
is an independent conditional ACT/365 cash-loan accounting lane.
Existing [NY Fed source audit](nyfed_funding_reference_guide.md) pins
secured and unsecured overnight quote archives. They are not actual
account rates, available historical quotes, or a realized risk-free
series; no source values are automatically inserted here.

Q044 has a verified, limited whole-day convention implementation;
other instruments, day-count conventions and daylight-saving/settlement
sessions remain. Q052 still requires separately evidenced secured/
unsecured, entity-specific funding and discount curves. Q192 still
requires actual free, reserved, unsettled and collateral balances with
independently specified accrual; Q248 needs separate currency deposit
and debit schedules and a multi-currency cash ledger. No authorized
non-US equity cohort or real financing evidence was newly admitted.
