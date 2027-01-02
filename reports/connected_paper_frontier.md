# Connected-paper frontier: private free-data integration

Status: January 2, 2027. Implemented locally, not yet independently verified with
a real provider account. This is not a public brokerage service or live execution.

## 1. Source entitlement and feed semantics

| Source | Cost under documented plan | Semantic scope | Admission |
| --- | --- | --- | --- |
| [Alpaca Basic market data](https://docs.alpaca.markets/us/v1.1/docs/about-market-data-api) | USD 0 | Real-time IEX US-listed stocks/ETFs, not consolidated NBBO; 200 historical/API requests per minute per documented basic table, 30 websocket symbols | Private operator account only, explicit opt-in; no paid fallback |
| [Alpaca paper trading](https://docs.alpaca.markets/us/docs/paper-trading) | USD 0 paper environment | Simulated broker orders, not exchange orders; paper model does not reproduce actual queue position, execution economics or settlement | Separate paper credentials and fixed paper domain; locally confirmed simulated buy only |
| Delayed SIP / indicative options | Some free-plan access | Different clock/coverage semantics, not fresh executable quotes | Not connected; no silent feed substitution |
| Commercial multi-user data, consolidated US tape, global markets, derivatives and crypto | Separate entitlement and eligibility | Cannot infer source-specific rights, coverage or legal permission from free public access | Withheld until a genuinely free and suitable authorization exists |

Official reference: [single-stock latest quote](https://docs.alpaca.markets/us/reference/stocklatestquotesingle-1),
[feed FAQ](https://docs.alpaca.markets/us/docs/market-data-faq), [disclosure library](https://alpaca.markets/disclosures),
[terms PDF](https://files.alpaca.markets/disclosures/library/TermsAndConditions.pdf).
Personal-use data access does not authorize commercial display, redistribution,
shared accounts, or product commercialization; review the terms and the
account-specific agreement before activation. This code cannot grant them.
The project remains globally oriented; this specific connector is intentionally
US equity only. No crypto transaction integration is enabled.

## 2. Run on your own computer

1. Create or sign into a free **paper-only** account at
   [Alpaca](https://app.alpaca.markets/). Read and accept applicable terms
   yourself. Confirm personal noncommercial data access. Do not fund an account
   or subscribe to paid data for this prototype.
2. From the repository root with the existing Python environment activated,
   run:

   ```powershell
   python -m pip install -e . --no-deps
   python -m quantai.connected_paper.console --interactive-credentials
   ```

   Enter the paper key and secret only in your local terminal; the prompts do
   not echo them. Do not paste them into chats, GitHub, source files, or the browser.
   Use the printed one-time local access code at http://127.0.0.1:8765/.
   The Trading Desk shows the local address, without navigating or making any background requests.
3. Fetch a single authorized quote, e.g. SPY, and examine event/receive clocks,
   source identifier, bid/ask, displayed sizes and freshness. A closed market
   may return a stale quote; do not relabel it as live. The IEX quote is a
   reference only. It cannot establish the price or fill of an actual trade.
4. Read the paper account and compare the account, positions, and recent
   order list. Account cash is reported, not proven settled cash.
5. **Optional paper-only simulation:** restart the console (Ctrl+C then run):

   ```powershell
   python -m quantai.connected_paper.console --interactive-credentials --enable-paper-dispatch
   ```

   Stage a bounded long-only whole-share limit buy, review the ticket, then
   type the explicitly requested confirmation and press the PAPER sandbox
   button yourself. This can only go to the paper host. No actual security
   order can be placed. No model emits a recommendation or submits automatically.
   A lost acknowledgement leaves a durable uncertain attempt. Reconcile
   by client ID; an absent response is never permission to retry. A separately confirmed paper cancellation records its own durable fence. An acknowledgement does not prove cancellation or erase a prior partial fill.
6. Stop the local server with Ctrl+C. The private SQLite journal persists
   in the ignored `artifacts/connected-paper.sqlite3` file. Do not publish it.

## 3. Evidence and controls

- Decimal-price parsing, nanosecond event timestamps, receipt clock, two-sided
  reference quality and freshness. Fixed IEX feed, USD only, no paid fallback.
- Fixed paper domain, validated symbol and client identity, no arbitrary provider
  URL, disabled environment proxies and redirects, bounded responses and pacing.
- Durable SQLite transactions and append-only digest chain, exact frozen intent,
  account-scope binding, local aggregate USD 1,000 outstanding cap, one recorded
  dispatch fence per client ID before the external request. A crash does not
  permit an automatic resend. This conservative cap is a software bound, not
  investment advice or proof of settled funds.
- Account and order reads are independently timestamped. Order observation
  checks immutable fields, cumulative quantities, terminal conflicts and
  provider identities. [Account activity](https://docs.alpaca.markets/us/docs/account-activities)
  comparison uses identifiable fills, not manufactured fills from status deltas.
  Bounded pages, unmatched rows, asynchronous cuts and settlement remain explicit.
- Loopback-only single-user browser service with exact Host/Origin checks,
  one-time access code, HttpOnly SameSite cookie, CSRF token, fixed local
  expiry, no-store, CSP, HTML escaping, body/request bounds and no request logs.
  The console is not a production multi-tenant auth server; local malware or
  malicious OS users are outside this prototype's protection. Protect the
  journal with your OS account and independently retain its digest if needed.
- Targeted mock checks cover decimal/timestamp intake, stale rejection,
  journal restart, cap/idempotency, ambiguous acknowledgment reconciliation,
  fill-activity comparisons, cancellation acknowledgement and partial-fill preservation, loopback sign-in and origin rejection, exact
  explicit paper confirmation and duplicate-dispatch refusal. No real broker
  responses, authorization or actual market quotes were tested.

## 4. Unfinished prerequisites for real execution and commercialization

- User's entitled paper keys, successful real quote/account read and paper
  simulation through the actual provider must be independently observed.
- Full data coverage and express commercial rights; use no paid resources
  unless separately approved. Do not advertise the free IEX feed as a complete
  live market or publish provider data from personal accounts.
- Full order lifecycle (replace and cancel-race handling beyond a single fenced attempt, settlement, corporate actions,
  reservations verified against a broker, clock synchronization, loss recovery,
  independently pinned journal checkpoints and account/statement reconciliation).
- Secure production hosting, authenticated tenant separation, scoped secrets,
  independent threat and security review, monitoring and emergency controls.
- Jurisdiction and broker eligibility, including local foreign-investment,
  remittance, and asset-class rules; separate business/market-data authorization.
  User personally submits any eventual real securities order. No live trading
  URL, automatic real orders, deposits, withdrawal, API keys or deployment
  are included in this branch.

Source links above are provider documentation checked on January 2, 2027.
No account was created, no credentials were accessed, no costs incurred.
