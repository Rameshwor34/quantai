# Forecast log-loss cross-platform portability correction

Hosted CI run [51940460477](https://github.com/Rameshwor34/quantai/actions/runs/51940460477) failed the exact frozen generated SDK acceptance suite. We reproduced the same failed suite digest 37a567bdc0b286251481e5a28b8e31a3cd82915b0bf5be4959a3c0db4904e117 in an existing local Python 3.12-slim Linux image (CPython 3.12.16, GCC 14.2.0) with a read-only checkout, no pull/no network, separate temporary generated output, and existing Docker containers untouched. The Windows CI baseline used CPython 3.12.10 (MSC).

## Exact cause and narrow fix

The first positive suite case had identical 13 file names/counts, identical logical output bytes (20,405), and identical strategy, portfolio, fill and all preflight receipts. Only the forecast native receipt and its downstream summary/completion commitments differed. A native JSON recursive comparison identified **one numerical leaf**: baseline.clipped_log_loss = 0.7167529684368953 on Windows vs 0.7167529684368952 on Linux (one binary64 ULP, difference 1.1102230246251565e-16). Content digest propagated the difference. Specifically Linux libm math.log1p(-0.45), negated, returned 0x1.3217b0fd2b116p-1; the exact correctly rounded reference is 0x1.3217b0fd2b117p-1.

The corrected implementation keeps the same Bernoulli score, exact existing clipped binary64 input, label semantics, clip bounds, Brier score, pairing, issue-cluster sampling, and all output schema fields. It evaluates -ln(q) or -ln(1-q) from Decimal.from_float(q) in a fixed 80-digit, ROUND_HALF_EVEN context independent of caller Decimal settings, converting once to binary64. This avoids platform-dependent libm log/log1p results and float complement cancellation. This is a high-precision deterministic implementation; no universal correctly-rounded transcendental claim is made for every possible input. The independent regression calculates exact rational lower/upper log bounds using a range-reduced atanh series and a rigorous geometric remainder. The identical binary64 rounding of both bounds establishes correctly rounded results for the 32 selected extreme/interior probability and 0/1 label controls, including adjacent floats around the clipping boundaries; an ambient low-precision Decimal context does not affect output.

The one producer-source pin in the current local evidence dossier v2 must be explicitly reviewed when source bytes change. Old source SHA 4f4cf740423897f51bc867281191a509300d0acac7b1608cf58417f5ffa4fcf7 remains historical in the old commit. The new exact source SHA c47b70f160281659b006078225f3bb3de676a0d0c3f1497b34e149320815662b is admitted by the current source gate. No historical dossier files, signatures, source archives, receipt bundles, or expected generated native/report digests are re-sealed or edited. New dossier receipts record the current producer pin, so their bytes need not equal historical dossier receipts. Prior source revision must be used to reproduce an old source-bound dossier. Other arbitrary prior forecast receipts may contain platform rounding differences and therefore fail an exact byte replay; preserve those historical bytes rather than silently updating them.

## Actual corrected replay

The same actual Linux image, using a single read-only staged source file overlay, produced **the original reviewed suite digest** 354ee3b850025b9b6717be9ec28d60941fb9888f0439ecf3ff04c2eef17361e2, CLI exit 0. An actual full offline CI process execution then reproduced the unchanged original receipt 58593d0b0c3f933e835b3e91aae7fedebe34d6323761bcdd30343ead79e41138, CLI exit 0. Both corrected platforms retain the original exact native forecast receipt a6d208edee8b659742ce674f1348798cc49744502dc16f7bf35da724b59444a6. Independent historical Windows (exact old source extraction), corrected Windows, and corrected Linux replay generated the same five fixture block-length receipts:

| Block length | Exact SHA-256 |
|---:|---|
| 1 | ddf97652a7ad773a078cf8e30ff77a548c982c3f53bf950b4904b26834604ce9 |
| 2 | a6d208edee8b659742ce674f1348798cc49744502dc16f7bf35da724b59444a6 |
| 3 | 08a9da6b79dd7f9ccc1f768505c0115a2daf3fe2f1430780775e9f31e536ba6c |
| 4 | 6bdf019b94a4d41015bff660e4a34cca9c6b77c70ec8210ee516e3f54fdddd07 |
| 5 | b7a8122c4f0d23be9a4f8884e018460ac48eb1149396cbbaeaae2d75c821aec7 |

Block 3 is the original published native forecast validation witness; block 2 is the later generated SDK/API/CI witness. The original verified source archive from historical Git revision d9266192e87a26edd6c6c1d994b316c5222efa2a still contains exact old producer source and exact frozen recipe SHA fb4c3b957c66d06db331ea948d5dfe8f70e1e1d38b68bd402a2f12d612d8fdd3. No Git history or fixture was modified.

33 new independent rational/ambient-context tests and related native/SDK/API/wire/dossier/CI controls passed; 354 relevant Windows tests across isolated staged runs, with two initially missing harness-only helper files restored and those two tests then passed. Separate focused browser decoded parity control passed (approximate numeric comparison, not exact JavaScript arithmetic equivalence). The rational check was also actually executed on Linux, all 32 probability/label controls and ambient-context regression passed. Ruff passed. No new dependencies, downloads, remote modifications, actual customer data or financial execution.
