# ECB daily reference publication calendar gate

**December 31, 2026; review-only; not executable FX, synchronized market data, or a guarantee of publication.**

## Defect and sources

The previously verified official FX panel withheld its headline if the UTC-date age exceeded three calendar days. With a newly captured December 31, 2026 observation, Monday January 4, 2027 at 14:59 UTC incorrectly fails this check (four calendar days), despite Friday January 1 being a TARGET closure followed by the weekend. This is a reproducible clock/holiday case, not a physical-device finding.

- [ECB reference rate methodology](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html): reference rates are normally updated at about 16:00 CET on TARGET working days; the rate is informational rather than a transaction price.
- [ECB published holiday calendar](https://www.ecb.europa.eu/ecb/contacts/working-hours/html/index.en.html), checked December 31, 2026: the starred dates distinguish TARGET closures from other ECB public holidays. Pin only the published 2026–2028 schedules, plus Saturdays/Sundays. Do not infer future-year coverage.
- [TARGET Services operating hours](https://www.ecb.europa.eu/paym/target/t2/html/index.en.html) corroborate weekday operating calendar and closure categories.

## Revised decision

Use the Europe/Berlin civil clock (including local DST) for the approximate 16:00 release window. The app defines a 30-minute grace period; it is not an ECB guarantee or SLA. An actual captured current-working-day row can be labeled a dated reference. On a closed date or before the next normal release, accept only the immediately preceding verified TARGET working date, explicitly labeled `Next normal release not due`. During the usual publication window and grace, label prior observation as `Publication window · newer not observed`. After grace, if today's expected row is absent, withhold the headline, rather than forward-fill or imply a new market quote. Unknown calendar years, inconsistent/closed/future observation dates, expired (over 15 minutes) or backward clock captures fail closed. Local pinned files remain historical, not current or origin-authenticated. The raw observation date, receipt clock and original-byte exports remain unchanged; publication timestamps, source transport and clock accuracy are not independently authenticated by this policy.

The JS deterministic regression suite covers 23 cases: New Year, release/grace boundaries, missing previous date, actual current-date fixture, weekends, invalid and future observation labels, summer offset over Easter, ECB holidays that are not TARGET closures, out-of-range calendar, exact capture expiry and backward clock, and pinned historical mode. The intercepted browser regression freezes time before and after the January 4 publication window, tests withheld and new observation states; the fixture is generated and no actual provider or device availability is claimed.

Q106 remains a partial evidence gate; see [the preceding FX integration](product_official_fx_refresh.md). No finding is closed by this change. No new data rights, real trading execution, provider account, signed application, physical-device, actual live transport or benchmark improvement claims. Prior public research artifacts are unchanged.

Local verification: production root and scoped static exports passed, TypeScript checking passed, 23 deterministic publication-calendar and capture guards passed plus the existing strict CSV/source/export controls. Actual Chromium 152 generated-boundary journeys passed all three viewports at both bases, with four explicit requests per journey (holiday result, failed response, overdue result, current-date result); no unrequested network, exact original export and pinned fallback checks remained. Both exports matched all 323 pinned public artifacts (SHA-256 ca394278b44105a1eedb839d0cbef6f64d702713a9831a4de28c9b13f5beb418). Hosted integrated/native CI is the remaining same-commit gate.
