# Private validation project runner (M1233–M1240)

Use this local workflow when you have your own authorized CSV returns,
CSV probability forecasts, or fixed-basket portfolio JSON. You may combine
one, two, or all three distinct kinds in one project. It evaluates the
same native validators as the individual CLIs, but binds explicit declarations,
source files, independent source pins, and a declared source-lineage graph
into a private, verifiable project run. It runs locally on Python 3.12,
without a subscription, broker connection, credentials, or external deployment.

This is **not** an operating trading service, investment recommendation,
proof of historical as-issued clocks, valuation certificate, source ownership
or commercial-rights clearance. Even an all-synthetic source declaration
does not establish actual provenance or approval.

## 1. Arrange local inputs

Choose a private directory, ideally outside synchronized or shared folders.
Keep the manifest and 1–3 source files as siblings. If the directory is inside
the checkout, put it under the ignored `artifacts/` or `data/` subtree.
Each source filename must be a unique ASCII basename with letters, digits,
hyphens or underscores, a single extension (`.csv` or `.txt` for strategy
and forecast; `.json` for portfolio). No traversal, absolute source paths,
double extensions or special device names. Do not copy confidential customer
inputs into a tracked directory, publicly share any source, or add credentials.

Use the exact source contracts already documented by the native workflows:

- Return CSV: `date,strategy_return,benchmark_return` with optional `turnover`.
  Explicit basis `gross|net` and clock `business_daily|calendar_daily`.
- Forecast CSV: `instrument,issue_utc,target_utc,label_available_utc,label,model_probability,baseline_probability`.
  Explicit integer horizon (1–10,080 minutes), exact UTC cutoff and block
  length (1–32). See [forecast validation](forecast_validation_browser_guide.md).
- Portfolio JSON: the exact fixed-long-only private intake shape described in
  [the portfolio intake guide](private_portfolio_intake_guide.md). Cash, units,
  marks, currencies, holding basis and timestamp are explicitly declared.
  The project manifest declares the same offline, fixed-long-only mode.

Independently record original file SHA-256 values. A digest calculated from a
file identifies those bytes; it does not establish that the source is accurate,
authorized, or genuinely as-issued. For a local file, PowerShell can display
the digest. Preserve the independently recorded original pin outside the
project output and compare it before entry.

~~~powershell
(Get-FileHash -LiteralPath "your-private-directory/returns.csv" -Algorithm SHA256).Hash.ToLower()
~~~

## 2. Write the private project manifest

Example shape for all three kinds (omit unneeded items and their lineage nodes).
Replace the placeholder SHA-256 values with independently recorded file pins.
This example's dates are purely illustrative; use the actual valid declarations.

~~~json
{
  "schema": "quantai-private-validation-project-v1",
  "items": [
    {
      "id": "my-strategy",
      "kind": "strategy",
      "file": "returns.csv",
      "sha256": "REPLACE_WITH_ORIGINAL_RETURNS_SHA256",
      "declarations": {"basis": "gross", "clock": "business_daily"}
    },
    {
      "id": "my-forecast",
      "kind": "forecast",
      "file": "forecast.csv",
      "sha256": "REPLACE_WITH_ORIGINAL_FORECAST_SHA256",
      "declarations": {
        "horizon_minutes": 60,
        "as_of_utc": "2024-01-17T02:00:00Z",
        "block_length_issue_clusters": 3
      }
    },
    {
      "id": "my-portfolio",
      "kind": "portfolio",
      "file": "positions.json",
      "sha256": "REPLACE_WITH_ORIGINAL_POSITIONS_SHA256",
      "declarations": {
        "mode": "offline-valuation",
        "holding_basis": "fixed_long_only_no_liabilities"
      }
    }
  ],
  "lineage": {
    "my-strategy": ["derived-returns"],
    "derived-returns": ["customer-authorized-data", "unknown-feed"],
    "unknown-feed": [],
    "my-forecast": ["customer-authorized-data"],
    "my-portfolio": ["customer-authorized-data"],
    "customer-authorized-data": []
  }
}
~~~

Each item ID, kind, input basename (including case-insensitive collisions), and
source SHA-256 must be distinct. Lineage IDs are lowercase ASCII letters/digits
and hyphens. Each receipt item has nonempty declared source parents; derived
nodes may be shared. Unknown leaves are explicitly classified as unknown-source.
Use the source IDs in `reports/commercial_source_policy.json` when they apply;
never invent a license or label proprietary/customer records as synthetic to
bypass review. The runner validates graph reachability, cycles and registered
leaf semantics against the pinned policy. It does not verify your declared
provenance or make commercial clearance decisions. Restricted, unknown and
conditionally reviewed lineage stays unresolved.

## 3. Run, inspect, verify the local output

From the checkout root, choose a **new private result directory**. Existing
directories never get overwritten. Run with the resulting private manifest and
its independently preserved digest:

~~~powershell
$manifest = 'C:/private/your-project/project.json'
$manifestPin = 'REPLACE_WITH_INDEPENDENT_MANIFEST_SHA256'
$output = 'C:/private/your-project/result-1'
python -I -S -B scripts/run_private_validation_project.py run --manifest $manifest --expected-manifest-sha256 $manifestPin --out $output
~~~

Inspect the selected native aggregate receipt files and `project-run.json`.
No raw inputs or customer filenames are copied into the result. The completion
manifest has per-kind counts, source and receipt digests, declaration
commitments, scope/withholding status and source-class counts. It does not
export your IDs, filenames, dates, portfolio values or financial metrics.
**The individual native receipts do have aggregate returns, scores or portfolio
values, which may themselves be sensitive.** Keep the entire result private
unless the data owner separately authorizes specific sharing. A digest of a
private file can also permit correlation. This is not a secure-erasure,
anonymous-reporting, confidentiality or hostile filesystem guarantee.

Record the completion SHA-256 printed by the first command independently.
Verification requires the same original inputs and declared manifest, their
original pins, and the separately recorded completion pin. A compatible local
numerical runtime is required for exact floating receipt bytes.

~~~powershell
$runPin = 'REPLACE_WITH_INDEPENDENT_PROJECT_RUN_SHA256'
python -I -S -B scripts/run_private_validation_project.py verify --manifest $manifest --expected-manifest-sha256 $manifestPin --directory $output --expected-project-run-sha256 $runPin
~~~

Verification reruns each native calculator and its exact source verifier in
process, rechecks pins, and compares all receipt bytes and the final manifest.
The directory inventory must be exactly the selected aggregate receipt files
and `project-run.json`. If a write is interrupted, any partial directory is
preserved and cannot be mistaken for a completed verified run. Use a fresh
directory on retry; do not automatically erase partial data. If the CLI returns
`private_project_rejected`, inspect the input pins, schemas, declarations and
output path privately; error responses intentionally omit private paths,
identifiers and native parser details.

## Generated acceptance witness

The included native example strategy (2 paired observations), forecast
(33 issued, 27 jointly scored, 17 issue groups), and portfolio (3 held positions,
5 declared currencies, 4 active) were composed in two separate generated
projects and independently reverified. The generated project deliberately
declared customer-rights-required, access-blocked, noncommercial, unknown and
synthetic leaves to prove conservative status routing; these are example
declarations, not actual customer provenance. All commercial, actual order,
portfolio certification, data redistribution, model performance, security and
revenue/savings flags remained false. No user dataset, customer acceptance,
cost savings or actual transactions were measured.
