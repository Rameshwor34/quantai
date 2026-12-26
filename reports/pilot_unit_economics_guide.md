# Local hypothetical pilot unit economics

This exact arithmetic scenario calculator is not a price recommendation,
financial guarantee, investment advice, valuation appraisal, actual demand
forecast, commercial clearance or customer contract. No external price
lookup, purchase, paid infrastructure deployment, customer data or real
orders are involved. All inputs must be explicitly declared hypothetical.

## Prepare a scenario

Two clearly generated example JSON inputs are supplied under
scripts/fixtures/pilot_unit_economics_demo.json and
scripts/fixtures/pilot_unit_economics_unknown_rights_demo.json. These
arbitrary numbers test arithmetic only; they are not current market
prices, Nepal-specific recommendations or suggested customer fees.
Copy the examples to an ignored artifacts/data directory or a separate
local directory before editing. Use generated_hypothetical_example for
the synthetic witness and user_declared_hypothetical for your own
scenario. The input schema has exactly these sections:

- currency: a supported code (NPR, USD, EUR, GBP with minor_digits 2,
  JPY with minor_digits 0), plus fx_policy none_single_currency.
  Every monetary amount uses the same integer minor units, e.g.
  100 NPR minor units = 1 NPR. There is no conversion or rate lookup.
- accounts: existing_paid, current_trial and next_month_trial counts
  (0-1,000,000); explicit paid_retention_bps and trial_conversion_bps
  integers 0-10,000. A basis point here is 1/10,000 of a fraction.
- monthly_fee_minor: assumed recurring fee per paid account for one
  complete month; free trial accounts have no fee. It is a hypothetical
  input, not a recommended price.
- cash: hypothetical fixed_monthly_minor, paid_infrastructure_minor
  per paid account and trial_infrastructure_minor per trial account.
  Fixed overhead can explicitly include assumed other recurring cash
  costs; the model does not infer taxes, payment fees, one-time setup
  or additional costs. All monetary integers are bounded, nonnegative.
- support: fixed_hours, paid_hours_per_account and trial_hours_per_account
  as exact nonnegative decimal strings (at most four decimal places),
  plus integer hourly_opportunity_cost_minor. Opportunity value is
  not automatically a cash payment; if actual hypothetical support
  wages are paid, include the relevant assumed cash cost explicitly in
  cash assumptions rather than conflating or double-counting.
- rights: fixed_monthly_minor, paid_per_account_minor and
  trial_per_account_minor each explicitly integer or null. Null is
  unknown, never a zero assumption. An explicit zero cost is only a
  hypothetical scenario and never proves permission. rights_clearance
  must be not_established; a calculator cannot grant licenses.

No other fields, currency conversion, infinite, negative or ambiguous
numeric inputs are accepted. If any rights cost is null, the tool shows
known cash subtotal and support opportunity cost, but withholds total
cash/economic cost, surplus, full margins, per-paid contribution and
break-even rather than pretending the unknown terms are zero.

Record the exact scenario SHA-256 independently and run:

    python -I -S -B scripts/calculate_pilot_unit_economics.py create --directory <fresh-local-directory> --scenario <local-scenario.json> --scenario-sha256 <recorded-scenario-pin>

Record the resulting receipt SHA-256 separately. Verify with:

    python -I -S -B scripts/calculate_pilot_unit_economics.py verify --directory <existing-local-directory> --scenario <local-scenario.json> --scenario-sha256 <recorded-scenario-pin> --expected-receipt-sha256 <recorded-receipt-pin>

Output consists of two local files, a self-contained HTML report
and machine-readable JSON receipt, which contains the source pin.
No source filenames, account identities, external links or assets
are included. Monetary amounts are exact rational strings in declared
minor units; the HTML omits the source pin. The output still contains
hypothetical financial assumptions/results and is not cleared for
external sharing. The input is reread and pinned, a new output directory
is required and the receipt is written last. Verify exact file inventory,
source recomputation and HTML bytes. Preserve partial output for
diagnosis and retry into a fresh directory; no overwrite or auto-repair.

## Arithmetic contract

Let paid P and trial T be account counts, and F the hypothetical fee.
Current-month revenue = P times F. Next-month expected paid account
count = existing paid times retention fraction + current trial times
conversion fraction. The next-month trial count is separately declared.
These fractional expected counts are expectations from assumptions,
not actual, guaranteed or rounded contracted customers; no uncertainty
model, cohort churn beyond explicit retention, or predicted conversion
rate is supplied.

Known recurring cash subtotal = fixed cash overhead + paid/trial
infrastructure + known rights components. Complete recurring cash cost
requires all three rights terms. Opportunity cost = (fixed support
hours + paid/trial support hours) times explicit hourly opportunity value.
Economic surplus = recurring revenue minus full cash cost minus
opportunity cost; cash surplus excludes opportunity cost. Margin fraction
is surplus divided by recurring revenue only when positive revenue and
known costs; zero revenue means undefined margin, not 0%. Negative and
zero surplus/margin with positive revenue remain exact.

For each period separately, cash per-paid contribution = fee minus
per-paid infrastructure and rights. Economic per-paid contribution also
subtracts paid support opportunity cost. Fixed burden includes fixed cash
and rights plus that period's assumed trial costs; economic burden
also includes fixed and trial support opportunity cost. When contribution
is positive, integer minimum paid accounts for nonnegative surplus is
ceil(fixed burden / per-paid contribution). This assumes constant cost
and fixed trial burden, without demand/capacity feedback. When burden
is positive and contribution nonpositive, no finite threshold exists.
When burden is zero and contribution nonpositive, zero accounts achieves
nonnegative surplus, but no positive contribution is established. Unknown
rights costs withhold break-even entirely. A mathematical threshold
does not tell you how to acquire customers, or whether a fee is viable.

## Synthetic independent hand witness

Assume 4 hypothetical paid and 3 hypothetical trial accounts; 100000
minor-unit monthly fee; infrastructure 10000/5000 per paid/trial; fixed
cash 20000; rights 10000 fixed plus 1000/500 per paid/trial; support 1.5
fixed hours plus 0.5/0.25 hours per paid/trial at 20000 minor units/hour.
Current revenue 400000; cash cost 90500; opportunity 85000; cash surplus
309500, economic surplus 224500 and respective margin fractions 619/800
and 449/800. Per-paid cash/economic contribution 89000/79000; cash
break-even 1 paid account vs economic break-even 2 (conditional on
the illustrative trial burden and fixed inputs).

Assumed 75% existing paid retention and 25% trial conversion yield
3 retained + 3/4 converted = 15/4 expected paid next month. Next month
has 2 stipulated trials; arithmetic revenue 375000, cash cost 82250,
opportunity 77500, cash surplus 292750, economic surplus 215250.
Unknown-rights example changes fixed rights to null and withholds full
cost/margins/break-even, rather than silently assuming zero. No value
in these examples is observed customer pricing, financial advice or a
recommendation to set these fees.
