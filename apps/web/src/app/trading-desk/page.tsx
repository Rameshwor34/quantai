"use client";

import {useEffect,useState} from "react";
import Link from "next/link";
import {Badge,Button,Panel,StatTile} from "@/components/Ui";
import {EMPTY_TICKET,EXAMPLE_TICKET,money,reviewTicket,type TicketInput} from "@/lib/tradeTicket";

import {simulateDisplayedMatch} from "@/lib/ticketMatch";
import TradeReceiptPanel from "@/components/TradeReceiptPanel";
import DepthSweepPanel from "@/components/DepthSweepPanel";
import {DepthReceiptVerifier} from "@/components/DepthReceiptControls";
import TradingQualificationPanel from "@/components/TradingQualificationPanel";
import FractionalSpotPanel from "@/components/FractionalSpotPanel";

type TextKey=Exclude<keyof TicketInput,"side"|"halted">;
const fields: {key:TextKey;label:string;hint:string;numeric?:boolean}[]=[
  {key:"symbol",label:"Instrument label",hint:"User-declared identifier, not a verified security master."},
  {key:"quantity",label:"Quantity (units)",hint:"Whole units only.",numeric:true},
  {key:"lot",label:"Lot size (units)",hint:"Declare the venue's whole-unit increment.",numeric:true},
  {key:"limit",label:"Limit price (USD)",hint:"Up to two decimal places.",numeric:true},
  {key:"tick",label:"Price tick (USD)",hint:"At least $0.01 in this prototype.",numeric:true},
  {key:"bid",label:"Observed bid (USD)",hint:"Enter a declared reference quote.",numeric:true},
  {key:"ask",label:"Observed ask (USD)",hint:"No automatic market search.",numeric:true},
  {key:"quotedAt",label:"Quote time (UTC)",hint:"YYYY-MM-DDTHH:MM:SSZ. No timestamp is inferred."},
  {key:"capturedAt",label:"Quote capture time (UTC, optional)",hint:"When you observed the quote, not when the venue generated it."},
  {key:"cash",label:"Settled available cash (USD)",hint:"Exclude reservations, restricted and unsettled cash.",numeric:true},
  {key:"availableUnits",label:"Available units",hint:"Exclude reserved and unsettled units.",numeric:true},
  {key:"feeBps",label:"Variable fee (basis points)",hint:"Modeled on the full limit notional; rounded upward to a cent.",numeric:true},
  {key:"fixedFee",label:"Fixed fee (USD)",hint:"Explicit assumption; zero is allowed.",numeric:true},
  {key:"maxNotional",label:"Maximum ticket notional (USD)",hint:"Your own limit, not a recommendation.",numeric:true},
  {key:"maxAgeSeconds",label:"Maximum quote age (seconds)",hint:"Choose 1–3600; evaluated against device time.",numeric:true},
  {key:"maxDeviationBps",label:"Maximum adverse limit deviation (bps)",hint:"Against ask for buy and bid for sell, 0–10,000.",numeric:true},
];
const fieldClass="mt-1 w-full min-w-0 rounded-md border border-white/20 bg-ink-900 px-3 py-2 text-sm text-mist focus-visible:outline focus-visible:outline-2 focus-visible:outline-money";
export default function TradingDesk(){
  const [ticket,setTicket]=useState<TicketInput>(EMPTY_TICKET);
  const [asOf,setAsOf]=useState<number|null>(null);
  const [fixture,setFixture]=useState(false);
  const [depth,setDepth]=useState("");
  const [reviewed,setReviewed]=useState(false);
  const [venue,setVenue]=useState("");
  const [sourceLabel,setSourceLabel]=useState("");
  const [receiptEpoch,setReceiptEpoch]=useState(0);
  useEffect(()=>{if(!reviewed)return;const id=window.setInterval(()=>setAsOf(Date.now()),1000);return()=>window.clearInterval(id);},[reviewed]);
  function edit<K extends keyof TicketInput>(key:K,value:TicketInput[K]){
    setTicket(t=>({...t,[key]:value}));setReviewed(false);setAsOf(null);
  }
  function clear(){setTicket(EMPTY_TICKET);setDepth("");setVenue("");setSourceLabel("");setReceiptEpoch(n=>n+1);setFixture(false);setReviewed(false);setAsOf(null);}
  function example(){
    const now=Date.now();
    const stamp=new Date(now).toISOString().replace(/\.\d{3}Z$/,"Z");
    setTicket({...EXAMPLE_TICKET,quotedAt:stamp,capturedAt:stamp});
    setDepth("8");setVenue("DEMO");setSourceLabel("Fictional local snapshot");setReceiptEpoch(n=>n+1);setFixture(true);setReviewed(false);setAsOf(null);
  }
  const review=reviewed&&asOf!==null?reviewTicket(ticket,asOf):null;
  const match=reviewed&&asOf!==null?simulateDisplayedMatch(ticket,depth,asOf):null;
  return <main className="mx-auto max-w-6xl space-y-6 px-4 py-6 sm:px-6">
    <header className="space-y-3">
      <p className="text-xs font-medium uppercase tracking-[0.15em] text-risk">QuantAI / trading research</p>
      <h1 className="text-3xl font-semibold text-mist sm:text-4xl">Trading Desk</h1>
      <p className="max-w-3xl text-sm leading-relaxed text-muted">Check a hypothetical USD cash-equity limit ticket before a separate broker review. This prototype performs local order arithmetic; it never connects to a broker, requests credentials, or places an order.</p>
      <div className="flex flex-wrap gap-2"><Badge tone="amber">Live execution unavailable</Badge><Badge tone="teal">Local hypothetical review</Badge><Badge tone="muted">Whole units / USD</Badge></div>
      <nav aria-label="Trading Desk sections" className="flex flex-wrap gap-x-4 gap-y-2 text-sm text-risk">
        <a className="underline underline-offset-4" href="#usd-ticket">USD ticket</a>
        {review&&<a className="underline underline-offset-4" href="#usd-depth">USD depth and paper rehearsal</a>}
        <a className="underline underline-offset-4" href="#review-receipts">Review receipts</a>
        <a className="underline underline-offset-4" href="#fractional-spot">Fractional spot and venue comparison</a>
        <a className="underline underline-offset-4" href="#execution-boundary">Execution boundary</a>
      </nav>
    </header>
    <Panel title="Private market-data and paper connection" right={<Badge tone="amber">Local opt-in</Badge>}
      subtitle="Free Alpaca Basic IEX reference quotes and paper-account sandbox, separate from this static research app. No real trading.">
      <p className="text-sm text-muted">Start the private loopback console on your own computer with paper-only credentials and confirmed personal-use rights. IEX is one US equity venue, not consolidated NBBO. No credentials or provider data enter this static page.</p>
      <code className="mt-3 block break-all rounded bg-ink-900 p-3 text-xs text-mist">python -m quantai.connected_paper.console --interactive-credentials</code>
      <div className="mt-3 flex flex-wrap gap-3 text-sm">
        <span className="text-muted">Open this local address in your browser after starting: <code className="select-all text-mist">http://127.0.0.1:8765/</code></span>
        <a className="text-risk underline underline-offset-4" href="https://github.com/Rameshwor34/quantai/blob/main/reports/connected_paper_frontier.md" target="_blank" rel="noopener noreferrer">Setup and evidence boundaries</a>
      </div>
      <p className="mt-3 text-xs text-muted">The quote connection is off until you supply local credentials; the paper submit switch is off by default. Never use live brokerage keys or expose the local server. Free personal access is not commercial redistribution permission.</p>
    </Panel>
    <div id="usd-ticket" className="scroll-mt-24">
    <Panel title="Limit ticket" subtitle="All values are declared by you. Use authorized, non-sensitive inputs; nothing is sent to a broker.">
      <div className="mb-4 flex flex-wrap gap-2"><Button onClick={example}>Load fictional demo</Button><Button variant="ghost" onClick={clear}>Clear ticket</Button></div>
      {fixture&&<p className="mb-3 rounded border border-money/30 bg-money/10 p-2 text-xs text-money">Fictional demo loaded. Even after editing, its source remains illustrative until you clear the ticket.</p>}
      <div role="group" aria-label="Hypothetical limit ticket inputs">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <label className="min-w-0 text-sm text-mist">Side
            <select className={fieldClass} value={ticket.side} onChange={e=>edit("side",e.target.value==="sell"?"sell":"buy")}><option value="buy">Buy</option><option value="sell">Sell</option></select>
            <span className="mt-1 block text-xs text-muted">Cash-funded purchases or available-unit sales only.</span>
          </label>
          {fields.map(f=><label key={f.key} className="min-w-0 text-sm text-mist">{f.label}
            <input className={fieldClass} value={ticket[f.key]} onChange={e=>edit(f.key,e.target.value)} inputMode={f.numeric?"decimal":"text"} maxLength={32} autoComplete="off" spellCheck={false}/>
            <span className="mt-1 block text-xs text-muted">{f.hint}</span>
          </label>)}
        </div>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <label className="min-w-0 text-sm text-mist">Declared venue label (optional)
            <input className={fieldClass} value={venue} maxLength={32} autoComplete="off" spellCheck={false} onChange={e=>{setVenue(e.target.value);setReviewed(false);setAsOf(null);}}/>
            <span className="block mt-1 text-xs text-muted">For provenance only, not verified exchange membership. No personal account IDs.</span>
          </label>
          <label className="min-w-0 text-sm text-mist">Declared quote source (optional)
            <input className={fieldClass} value={sourceLabel} maxLength={64} autoComplete="off" spellCheck={false} onChange={e=>{setSourceLabel(e.target.value);setReviewed(false);setAsOf(null);}}/>
            <span className="block mt-1 text-xs text-muted">An authorized source label, not a URL, token or credential.</span>
          </label>
        </div>
        <label className="mt-4 flex items-center gap-2 text-sm text-mist"><input type="checkbox" checked={ticket.halted} onChange={e=>edit("halted",e.target.checked)} />Declared market is halted</label>
        <button type="button" onClick={()=>{setAsOf(Date.now());setReviewed(true);}} className="mt-4 rounded-md bg-risk px-4 py-2 text-sm font-semibold text-ink-950 focus-visible:outline focus-visible:outline-2 focus-visible:outline-money">Review hypothetical ticket</button>
      </div>
    </Panel>
    </div>
    {review&&<Panel title="Conditional pre-trade review" right={<Badge tone={review.blockers.length?"red":"teal"}>{review.blockers.length?"Checks blocked":"Local checks passed"}</Badge>} subtitle="Passing checks never verifies account status, exchange rules or trade eligibility. No order exists.">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile label="Limit notional" value={money(review.notionalCents)}/>
        <StatTile label="Modeled fee" value={money(review.feeCents)}/>
        <StatTile label="Settled cash after model" value={money(review.cashAfterCents)} hint="No credit for unsettled sale proceeds."/>
        <StatTile label="Available units after model" value={review.unitsAfter?.toString()??"Unavailable"} hint="No credit for unsettled purchases."/>
        <StatTile label="Quote age" value={review.quoteAgeSeconds===null?"Unavailable":review.quoteAgeSeconds.toFixed(1)+" s"} hint="Local device clock, not synchronized venue time."/>
        <StatTile label="Event-to-capture lag" value={review.captureLagSeconds===null?"Unavailable":review.captureLagSeconds.toFixed(1)+" s"} hint="Declared clocks, not measured exchange latency."/>
        <StatTile label="At declared quote" value={review.marketable===null?"Unavailable":review.marketable?"Marketable limit":"Resting limit"} hint="No certainty of fill or queue position."/>
      </div>
      <div className="mt-4" role="status" aria-live="polite">
        {review.blockers.length>0?<><h3 className="font-semibold text-red-300">Blocking issues ({review.blockers.length})</h3><ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-mist">{review.blockers.map(b=><li key={b}>{b}</li>)}</ul></>:<p className="text-sm text-risk">No blocker under the declared local rules. This is not authorization or a broker acceptance.</p>}
      </div>
      <h3 className="mt-4 font-semibold text-mist">Unresolved context</h3>
      <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-muted">{review.cautions.map(c=><li key={c}>{c}</li>)}</ul>
    </Panel>}
    {review&&asOf!==null&&<Panel title="Immediate paper-match scenario" subtitle="Separate what-if calculation at one declared price; not a simulated order, a live order, or a prediction.">
      <label className="block max-w-sm text-sm text-mist">Opposing displayed depth (whole units)
        <input className={fieldClass} value={depth} onChange={e=>setDepth(e.target.value)} inputMode="numeric" maxLength={12} autoComplete="off"/>
        <span className="mt-1 block text-xs text-muted">Explicitly enter the quantity visible at the declared ask (buy) or bid (sell). Unknown depth is not zero.</span>
      </label>
      {match&&<div className="mt-4 space-y-3">
        <p className="text-sm text-mist"><Badge tone={match.state==="blocked"?"red":"amber"}>{match.state.replace("_"," ")}</Badge> {match.reason}</p>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <StatTile label="Modeled match units" value={match.state==="blocked"?"Unavailable":match.filledUnits.toString()}/>
          <StatTile label="Unmatched units" value={match.state==="blocked"?"Unavailable":match.remainingUnits?.toString()??"Unavailable"}/>
          <StatTile label="Modeled match price" value={money(match.modeledPriceCents)}/>
          <StatTile label="Modeled principal" value={money(match.modeledPrincipalCents)} hint="Before fees; not realized proceeds."/>
        </div>
        <p className="text-xs text-muted">Single snapshot only: no queue priority, competing orders, quote cancellation, time priority, hidden liquidity, fill latency, other price levels, or market impact. Does not update holdings or cash. Separate from the ticket's full-limit fee estimate.</p>
      </div>}
    </Panel>}
    {review&&asOf!==null&&<div id="usd-depth" className="scroll-mt-24"><DepthSweepPanel ticket={ticket} nowMs={asOf} source={{kind:fixture?"fictional_demo":"user_declared",venue,sourceLabel}}/></div>}
    <div id="review-receipts" className="scroll-mt-24"><TradeReceiptPanel key={receiptEpoch} input={reviewed&&asOf!==null?{ticket,depth,reviewedAtMs:asOf,source:{kind:fixture?"fictional_demo":"user_declared",venue,sourceLabel}}:null}/></div>
    {review&&asOf!==null&&<TradingQualificationPanel ticket={ticket} venue={venue} fictional={fixture} nowMs={asOf}/>}
    <DepthReceiptVerifier key={receiptEpoch}/>
    <div id="fractional-spot" className="scroll-mt-24"><FractionalSpotPanel/></div>
    <div id="execution-boundary" className="scroll-mt-24">
    <Panel title="Execution boundary" subtitle="Separate order preparation, simulated execution and actual execution.">
      <ol className="list-decimal space-y-2 pl-5 text-sm text-muted">
        <li>Local review: check the stipulated limit, costs and cash or unit constraints.</li>
        <li>Paper execution: <Link className="text-risk underline" href="/paper/">Paper Lab</Link> shows a separate pinned synthetic order lifecycle, not fills of this ticket.</li>
        <li>Live execution: unavailable here. A future integration requires authorized market and broker data, verified identity, permissions, risk controls, reconciliation and jurisdiction-specific eligibility. The user must review and personally submit any real order.</li>
      </ol>
      <h3 className="mt-5 font-semibold text-mist">Production admission gates</h3>
      <div className="mt-2 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {[
          ["Data entitlement","Private IEX reference adapter only; actual entitlement and connectivity unverified."],
          ["Broker access","Paper sandbox only. Personal brokerage and jurisdiction approval required."],
          ["Durable order state","Paper journal implemented; live recovery and cancel races unverified."],
          ["Account reconciliation","Paper observations only; independent settlement and fee evidence required."],
          ["Security and hosting","Educational static website; production authentication and threat review required."],
          ["Human submission","No real-order transport in QuantAI. An eligible user must submit personally at their broker."],
        ].map(([title,detail])=><article key={title} className="rounded border border-white/15 p-3"><Badge tone="amber">Not live-approved</Badge><h4 className="mt-2 text-sm font-semibold text-mist">{title}</h4><p className="mt-1 text-xs leading-relaxed text-muted">{detail}</p></article>)}
      </div>
      <a className="mt-3 inline-block text-sm text-risk underline underline-offset-4" href="https://github.com/Rameshwor34/quantai/blob/main/reports/deployment_and_live_execution_gates.md" target="_blank" rel="noopener noreferrer">Deployment and live-execution evidence gates</a>
      <p className="mt-4 text-xs text-muted">No recommendations, automatic signals, broker endpoints, account keys, network requests, order transmission or automatic ticket retention are provided. Explicit local receipt downloads are your responsibility.</p>
    </Panel>
    </div>
  </main>;
}
