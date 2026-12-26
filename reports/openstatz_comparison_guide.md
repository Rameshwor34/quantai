# A bounded free comparison with OpenStatz (generated data only)

Official sources were reviewed at exact commit
[b8b0459a8ee55f124112b5e83598d669c8c63409](https://github.com/marketcalls/openstatz/tree/b8b0459a8ee55f124112b5e83598d669c8c63409)
on 2026-12-26. OpenStatz is a credible overlapping product: its
[README](https://github.com/marketcalls/openstatz/blob/b8b0459a8ee55f124112b5e83598d669c8c63409/README.md)
describes user-supplied return/benchmark inputs, interactive offline tear sheets, comparison,
risk/seasonality/distribution displays and PDF export. It has
[Apache-2.0 license](https://github.com/marketcalls/openstatz/blob/b8b0459a8ee55f124112b5e83598d669c8c63409/LICENSE.txt)
and its [NOTICE](https://github.com/marketcalls/openstatz/blob/b8b0459a8ee55f124112b5e83598d669c8c63409/NOTICE)
credits QuantStats. The [parity document](https://github.com/marketcalls/openstatz/blob/b8b0459a8ee55f124112b5e83598d669c8c63409/docs/parity.md)
describes upstream numeric, table and failure-mode tests; these are not independently rerun here.

## Exact local measurement and limitations

No package was installed or imported. The laptop's already-installed pandas 3.1.2 is
outside the [declared dependency range](https://github.com/marketcalls/openstatz/blob/b8b0459a8ee55f124112b5e83598d669c8c63409/pyproject.toml),
which explicitly excludes pandas 3.x and notes an incompatibility in the full metrics path.
Consequently a supported full product run, dashboard, CSV ingestion, API, comparison and
broader metric parity were not attempted. Only two strictly inspected exact return-expression
ASTs, `comp` and `compsum`, from
[stats.py](https://github.com/marketcalls/openstatz/blob/b8b0459a8ee55f124112b5e83598d669c8c63409/openstatz/stats.py)
were admitted to a restricted evaluation namespace containing a fresh four-element synthetic
Series and no builtins. No module initialization, imports, decorators, annotations, other
function bodies or external source code were executed. The CLI process enables a Python
socket audit guard and is run with `python -I -B`; this is a narrow arithmetic probe, not
an OS sandbox for arbitrary third-party code or security certification.

Both extracted expressions match native QuantAI and exact rational cumulative arithmetic
on the same four generated strategy and benchmark fractions. Source review notes that
OpenStatz's drawdown convention is negative and includes a phantom initial baseline; the
full drawdown function was not executed. QuantAI uses a positive loss magnitude (0.02
for this fixture). Both reported return totals are synthetic only, not evidence of alpha.

The reviewed OpenStatz
[request schema](https://github.com/marketcalls/openstatz/blob/b8b0459a8ee55f124112b5e83598d669c8c63409/openstatz/app/schemas.py)
takes a shared date axis and optional aligned benchmark; the
[server](https://github.com/marketcalls/openstatz/blob/b8b0459a8ee55f124112b5e83598d669c8c63409/openstatz/app/server.py)
checks length equality. The reviewed
[benchmark helper](https://github.com/marketcalls/openstatz/blob/b8b0459a8ee55f124112b5e83598d669c8c63409/openstatz/utils.py)
can align different schedules via backfill of benchmark prices; it was not executed and
the review does not prove absence of a separate expected-date ledger feature elsewhere.
The [offline report builder](https://github.com/marketcalls/openstatz/blob/b8b0459a8ee55f124112b5e83598d669c8c63409/openstatz/app/static_report.py)
inlines local assets and embeds analysis data; no leakage/security claim is made.
QuantAI's generated native replay explicitly reports one omitted nominal weekday, exact
ledger match, five start-NAV additive turnover cost scenarios matched to fraction oracle,
redacted categorical status and independently verified native replay after redacted archive
restoration. Comparable OpenStatz cost, categorical exchange and archive workflows
were not established by this review. That means **not tested**, not absent.

## Reproduce

Retain official raw files separately in an ignored local directory, not in this repository.
The comparison module lists all 13 exact SHA-256 pins. File naming is the upstream path
with slashes replaced by hyphens and a trailing `.txt`; e.g. `openstatz/stats.py` becomes
`openstatz-stats.py.txt`, and README.md becomes README.md.txt, NOTICE becomes NOTICE.txt.
The source base is
[official pinned GitHub raw repository](https://github.com/marketcalls/openstatz/tree/b8b0459a8ee55f124112b5e83598d669c8c63409).
The tool never downloads, and rejects unknown, missing or modified source bytes. Generate
the existing local synthetic journey and retain its independently recorded completion pin.

```bash
python -I -B scripts/compare_openstatz_generated.py --public-source-dir artifacts/review-source --journey-dir artifacts/generated-return-journey --journey-sha256 JOURNEY_PIN --output-dir artifacts/openstatz-comparison
```

Repeat in a fresh directory, or supply the original output and add
`--verify-comparison-sha256 COMPARISON_PIN` to independently re-render and check exact local
evidence. These generated outcomes support a narrower hypothesis for founder validation:
compete on auditable input admission and reproducible workflow evidence, not generic
analytics alone. No buyer demand, uniqueness, superiority, valuation, real performance,
rights clearance, release approval or live trade is established. Keep output local and private.
