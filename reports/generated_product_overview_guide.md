# Private generated QuantAI product overview

This is a locally rendered, self-contained evaluation presentation, not a landing page or
marketed release. It complements the existing guided return journey: a reader can understand
the actual generated arithmetic, cost example, workflow, suggested acceptance exercise and
limitations without opening raw files, private receipts, source digests or external sites.
The source journey is independently regenerated and its entire inventory checked before
rendering. Only generated aggregate metrics and bounded categorical details appear.

From the repository, run the generated journey once using a fresh local directory:

```bash
python scripts/demo_generated_return_journey.py --output-dir artifacts/generated-return-journey
```

Separately retain its printed SHA-256 and generate the standalone report:

```bash
python scripts/present_generated_product_overview.py --journey-dir artifacts/generated-return-journey --journey-sha256 YOUR_SAVED_JOURNEY_PIN --output artifacts/generated-overview.html
```

Open the resulting local HTML in any modern browser. There are no scripts, fonts, network
assets, third-party links, forms or tracking. Native disclosure widgets support keyboard
navigation; the report has a skip link, named section navigation, semantic headings and
cost table, responsive panels, focus styling, and print CSS. These are concrete design and
structure checks, not complete WCAG certification. Copy-none-by-default output contains no
original return rows, date labels, private file paths or source/receipt digests. The local
report itself is not cleared for sharing.

Save the returned report pin; verify against independently regenerated source:

```bash
python scripts/present_generated_product_overview.py --journey-dir artifacts/generated-return-journey --journey-sha256 YOUR_SAVED_JOURNEY_PIN --output artifacts/generated-overview.html --verify-report-sha256 YOUR_SAVED_REPORT_PIN
```

Existing outputs are never overwritten. Tampered or incomplete source, wrong source pin,
changed report, or attempts to place a new report inside the verified journey are rejected.
Scope is exactly same-runtime generated exercise, not actual buyer observation, production
approval, commercial rights, valuation, revenue, time savings or trading authority.
No actual outreach, spending, source transmission, or deployment is required.
