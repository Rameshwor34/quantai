# Financial audit B13 — listing evidence and explicit momentum seasoning

Q014 (IPO admission/warmup); Q009 and Q110 independent security
identity and listing timestamps remain outstanding. The existing
historical membership-only model path stays unchanged. This new
strict path makes listing age and source observation support
separate from membership, and prevents unsupported rows from
influencing a volume/price learner's cross-section.

The existing equity supervised-cohort module now provides
listing_seasoning_support. It accepts an explicit chronological UTC
session-decision calendar with complete boolean externally admitted
price-observation support, and a per-asset effective listing timestamp,
observed listing timestamp, and source-receipt SHA-256 claim. It never
treats first visible price or index entry as listing. A known future
listing remains ineligible before its effective time; a late source
claim cannot establish past eligibility before observation. A listing
before the calendar does not fabricate earlier sessions or history.

The default 252-return momentum warmup requires 253 consecutive
admitted expected observations from within the listed lifecycle.
Gaps withhold the affected complete window without forward/backfill.
The reasons partition holds missing listing evidence, not observed
by decision, not yet listed, insufficient calendar warmup, incomplete
price window and eligible distinct. Other explicitly stipulated
lookbacks can be used for an independently specified new study;
the 252-return momentum convention is the default. Input price flags
must be supported by a separately reviewed source; the function
does not verify corporate-action adjustments, issuer identity, market
hours or data rights by itself.

The existing make_long_frame accepts a strict seasoning mask in
addition to the existing membership mask. It preserves explicit UTC
decision timestamps in the strict frame; the decision eligibility is
intersection of membership and seasoning. The strict cross-sectional
mean/SD uses that actual decision universe, not ineligible outsiders.
Tabular OOF requires the explicit boolean support even if an invalid
feature value were filled. The LSTM sequence path rejects strict
seasoning until its separate sequence support is implemented.
No new historical model campaign or holdout is reopened.

Synthetic tests: newly listed security must wait full lookback,
late listing observation withholds earlier periods, unsupported
bar resets seasoning, unknown listing is never promoted by a price
series, 252 returns need 253 observations, unsupported/unseasoned
outsiders do not influence the admitted cross-section or predictions,
and future truncation preserves earlier decisions.

The previously inspected existing historical panel and primary
cache schemas provide price/volume, not independently verified
security listing dates, identity or first publication; membership
intervals are not IPO dates. We have not asserted any real IPO
seasoning coverage or inferred such a date from old inputs.

44 distinct focused tests passed across strict seasoning and liquidity,
existing supervisor cohort coverage and all six leakage test files
(the additional 252-session default test was run with the cohort
suite). Independent baseline-code comparisons reproduced exact
legacy long frames with/without membership. This is scoped code,
not a historical correction, market validation, or rights clearance.
