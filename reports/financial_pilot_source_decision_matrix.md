# First finance pilot: source-specific permitted-use decision matrix

**Review date 27 December 2026 UTC.** This is engineering/negotiation
triage for the existing [source policy](commercial_source_policy.json),
not a replacement, legal advice, license grant or authorization. Primary
terms and source pages were checked read-only. No market payload was
downloaded, no redistributions or contacts were made, and no dataset is
declared commercially cleared. The existing [owner rights decision](rights_decision_kit_guide.md)
and [source rights review](source_rights_review_guide.md) remain separate
code/package obligations. Corporate ownership, applicable jurisdiction,
source contract/version and derivative rights require explicit approval.

## Engineering routing and evidence requirement by source

| Source / primary terms | Access and research scope | Commercial, raw and derived decision |
|---|---|---|
| [SEC EDGAR FAQ](https://www.sec.gov/about/webmaster-frequently-asked-questions), [APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) | SEC describes government-created material and public filing content as available for reuse; note third-party exceptions and fair-access policy. Earlier project bulk/companyfacts returned HTTP 403; no presumed new access. | Candidate for scoped filings fundamentals, not prices or index-membership rights. Identify filing accession/acceptance timestamp and exceptions before use; no bypass or claim of accepted data. |
| [FRED/ALFRED legal terms](https://fred.stlouisfed.org/legal/terms/), [API terms](https://fred.stlouisfed.org/docs/api/terms_of_use.html) | Ordinary site download license is limited to personal noncommercial scope; series may be third-party owned. ALFRED vintages are period labels not exact release instant. | Do not bundle series or derived commercially distributed datasets without applicable term/series-level review and permission where needed. |
| [BIS statistical permitted use](https://www.bis.org/about/legal/permitted-use-statistics) | Public statistical reuse is conditional; retain source, methodology and revision metadata. | Additional price to a subscriber for incorporation of BIS stats is restricted. Separately review each underlying source and product packaging; no pricing or clearance inference. |
| [ECB copyright/disclaimer](https://www.ecb.europa.eu/services/using-our-site/disclaimer/html/index.en.html), [FX references](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html) | Reference rate, attribution and modification restrictions/conditions apply, including external sources. Not executable quote. | Review actual table, transformations and conditions of re-use and public availability disclosures; no bundling pending review. |
| [Treasury site policy](https://home.treasury.gov/subfooter/site-policies-and-notices), [archive](https://home.treasury.gov/interest-rates-data-csv-archive/) | Public official yield reference, not bond execution. Site policy alone does not establish a market-data redistribution license; third-party rights may exist. | Review exact archive origins/rights/source conditions before any external derivative chart or service; do not treat public access as a commercial grant. |
| [NY Fed terms](https://www.newyorkfed.org/privacy/termsofuse), [reference rates](https://www.newyorkfed.org/markets/reference-rates) | SOFR/BGCR depend on licensed third-party inputs; reference-rate disclosures and use terms are distinct. OBFR is unsecured, not executable financing. | Product-specific notices/limitations apply; confirm relevant use, required disclaimer, upstream rights and redistribution for intended scope. |
| [World Bank dataset terms](https://www.worldbank.org/ext/en/legal/terms-conditions/datasets), [commodity market page](https://www.worldbank.org/en/research/commodity-markets) | Default CC BY 4.0 framework with additional conditions, except specified/third-party data. Pink Sheet reference commodity series are not executable futures. | Verify exact workbook and underlying series terms, attribution chain and exceptions, including transformed tables/charts. Unknown sources stay out of paid service. |
| [Coin Metrics community license](https://github.com/coinmetrics/data/blob/master/LICENSE) | CC BY-NC 4.0; research-only routing within applicable terms. Do not publish raw records. | Noncommercial permission cannot support paid analytics or sale. Seek separate source review/license or exclude. |
| [Binance Vision dataset terms](https://github.com/binance/binance-public-data/blob/master/TERMS_AND_CONDITIONS.md), [FAQ](https://github.com/binance/binance-public-data/blob/master/FAQ.md) | Archive terms distinguish noncommercial research from other uses; jurisdictional access separate. | Dataset and derived commercial models/analytics require written commercial agreement. No paid pilot inputs, raw/derived redistribution or trades; bring-your-own-data does not override source terms. |
| [GDELT about/terms](https://gdeltproject.org/about.html), [data](https://gdeltproject.org/data.html) | Publisher allows GDELT datasets broadly with attribution/link. Distinguish metadata from copyrighted original news/article content. | Conditional candidate for limited event metadata only; document attribution, source/article boundaries and privacy. No scraped story-body export, asset prediction or feed entitlement inferred. |
| [Yahoo terms](https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html) | Existing local research cache only; underlying licensed provider rights not resolved. | No product raw files, derived reports or resale without source-specific legal review. |
| [Alpaca market data documentation](https://docs.alpaca.markets/us/docs/about-market-data-api), [FAQ](https://docs.alpaca.markets/us/docs/market-data-faq) | Subscription/feed permissions, IEX vs consolidated market coverage differ. No account access or new calls. | No assumed aggregation or redistribution; contract-level provider and jurisdiction eligibility necessary. |
| [LOBSTER public sample listing](https://php.lobsterdata.com/info/DataSamples.php), [terms page](https://php.lobsterdata.com/termsAndConditions.php) | AAPL five-level sample is listed; source says academic terms are contractual. Sample bytes and applicable reuse terms unverified. | No sample acquisition or commercial incorporation on listing alone. No extrapolation to realized execution or present-day market quality. |
| [Elliptic dataset listing](https://www.kaggle.com/datasets/ellipticco/elliptic-data-set), [Kaggle terms](https://www.kaggle.com/terms) | Existing project notes record non-commercial restrictions; present listing/license and upstream graph-label provenance not independently established in this review. | Keep research archive and graphs out of paid pilots, including model derivatives; negotiate or replace only when authorized. No raw publication. |
| [Fama-French library](https://mba.tuck.dartmouth.edu/pages/faculty/Ken.French/data_library.html) | Research inputs existing, no commercial grant captured. Aggregate rounding sensitivity is not a provider defect. | Require source-specific permission/allowed attribution and model output review; no bundling. |
| [CRSP access via WRDS](https://wrds-www.wharton.upenn.edu/) | No authorized institutional account or dataset rights established. | Do not obtain or price unless legitimate access and contract terms documented. |
| [Other Kaggle datasets](https://www.kaggle.com/datasets) | Each individual license and underlying asset rights need independent verification. | Do not infer market-data rights from platform access. |
| Customer-owned authorized input | Exact private file, independent source license and explicit permission for local processing; no credentials or live account. | Private report only if allowed. Need explicit rights for derivatives, onward transfer, storage, retention and deletion, and permitted purpose. Possession/conducting a pilot never clears production. |
| Generated fixture | Locally generated arithmetic only, no real market feed. | Demo only; code ownership/license and external release separate; never evidence of model efficacy or customer acceptance. |

For each proposed pilot source, the reviewer privately records provider and
dataset version, acquisition path, acquisition and as-known time, exact
source pin, permission document pin and actual applicable clauses; classify
research-only, commercial internal computation, private customer report,
raw redistribution, derivative model/output and onward transfer separately,
with expiration and allowed recipients. Unknown or ambiguous stays blocked.
Record any applicable data-residency, geographic, processor and deletion
conditions. Legal advice from appropriately qualified counsel may be needed.
No external sharing, model training from disallowed sources, implied
endorsement, or paid plan is approved by this matrix.
