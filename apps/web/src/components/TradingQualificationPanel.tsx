"use client";
import {useState} from "react";
import {Badge,Button,Panel,StatTile} from "@/components/Ui";
import {money,reviewTicket,type TicketInput} from "@/lib/tradeTicket";
import {EMPTY_CONTEXT,MARKET_STATES,QUOTE_KINDS,RIGHTS_STATES,reviewMarketContext,type MarketContext} from "@/lib/tradingMarketContext";
import {EMPTY_ACCOUNT,reviewAccountObservation,type AccountObservation} from "@/lib/tradingAccountObservation";
const cls="mt-1 block w-full min-w-0 rounded border border-white/20 bg-ink-900 p-2 text-sm text-mist";
const contextFields=[["symbol","Instrument label"],["venue","Venue label"],["observedAt","Context observation UTC"],["maxAgeSeconds","Max observation age (seconds)"]] as const;
const accountFields=[["symbol","Position instrument label"],["observedAt","Account observation UTC"],["maxAgeSeconds","Max account age (seconds)"],["settledCash","Settled cash total (USD)"],["reservedCash","Reserved settled cash (USD)"],["restrictedCash","Restricted settled cash (USD)"],["unsettledCash","Unsettled incoming cash (USD, excluded)"],["settledUnits","Settled units total"],["reservedUnits","Reserved settled units"],["restrictedUnits","Restricted settled units"],["unsettledUnits","Unsettled incoming units (excluded)"]] as const;
const label=(x:string)=>x.replaceAll("_"," ");
export default function TradingQualificationPanel({ticket,venue,fictional,nowMs}:{ticket:TicketInput;venue:string;fictional:boolean;nowMs:number}){
  const [context,setContext]=useState<MarketContext>(EMPTY_CONTEXT);
  const [account,setAccount]=useState<AccountObservation>(EMPTY_ACCOUNT);
  const market=reviewMarketContext(ticket,venue,fictional,context,nowMs);
  const balances=reviewAccountObservation(ticket,account,fictional,nowMs);
  const eligibleLocal=market.state==="self_declared_consistent"&&balances.state==="self_declared_consistent"&&!reviewTicket(ticket,nowMs).blockers.length;
  return <Panel title="Market and account observations" right={<Badge tone="amber">No execution authorization</Badge>} subtitle="Independent local declarations. These are not broker or exchange observations, and unknown values must not be guessed.">
    <p className="text-sm text-muted">For a future read-only bridge, first reconcile session, data-use permission and settled resources. Enter only non-sensitive, authorized aggregates; no account ID, access token or credentials.</p>
    <Button variant="ghost" onClick={()=>{setContext(EMPTY_CONTEXT);setAccount(EMPTY_ACCOUNT);}}>Clear observation inputs</Button>
    <h3 className="mt-4 font-semibold text-mist">Market context</h3>
    <div className="mt-2 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {contextFields.map(([k,l])=><label key={k} className="text-xs text-muted">{l}<input className={cls} maxLength={32} autoComplete="off" value={context[k]} onChange={e=>setContext(x=>({...x,[k]:e.target.value}))}/></label>)}
      <label className="text-xs text-muted">Declared session<select className={cls} value={context.session} onChange={e=>setContext(x=>({...x,session:e.target.value as MarketContext["session"]}))}>{MARKET_STATES.map(x=><option key={x} value={x}>{label(x)}</option>)}</select></label>
      <label className="text-xs text-muted">Quote classification<select className={cls} value={context.quoteKind} onChange={e=>setContext(x=>({...x,quoteKind:e.target.value as MarketContext["quoteKind"]}))}>{QUOTE_KINDS.map(x=><option key={x} value={x}>{label(x)}</option>)}</select></label>
      <label className="text-xs text-muted">Declared review-use rights<select className={cls} value={context.rights} onChange={e=>setContext(x=>({...x,rights:e.target.value as MarketContext["rights"]}))}>{RIGHTS_STATES.map(x=><option key={x} value={x}>{label(x)}</option>)}</select></label>
    </div>
    <p className="mt-2 text-xs text-muted">UTC format: YYYY-MM-DDTHH:MM:SSZ. Instrument and venue labels must match the ticket exactly. No rights clearance or market calendar is inferred.</p>
    <p className="mt-3 text-sm text-mist"><Badge tone={market.gaps.length?"red":"amber"}>{label(market.state)}</Badge> Observation age: {market.ageSeconds===null?"Unavailable":market.ageSeconds.toFixed(1)+" s"}</p>
    {market.gaps.length>0&&<ul className="mt-2 list-disc pl-5 text-sm text-muted">{market.gaps.map(g=><li key={g}>{g}</li>)}</ul>}
    <h3 className="mt-5 font-semibold text-mist">Aggregate account observation</h3>
    <div className="mt-2 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {accountFields.map(([k,l])=><label key={k} className="text-xs text-muted">{l}<input className={cls} maxLength={32} autoComplete="off" value={account[k]} onChange={e=>setAccount(x=>({...x,[k]:e.target.value}))}/></label>)}
    </div>
    <label className="mt-3 flex items-start gap-2 text-sm text-mist"><input type="checkbox" checked={account.disjointReservations} onChange={e=>setAccount(x=>({...x,disjointReservations:e.target.checked}))}/> Reserved and restricted buckets are disjoint subsets of the settled totals. Unsettled incoming amounts are separate, not available.</label>
    <p className="mt-3 text-sm text-mist"><Badge tone={balances.gaps.length?"red":"amber"}>{label(balances.state)}</Badge> Observation age: {balances.ageSeconds===null?"Unavailable":balances.ageSeconds.toFixed(1)+" s"}</p>
    <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      <StatTile label="Derived available cash" value={money(balances.availableCash)}/>
      <StatTile label="Derived available units" value={balances.availableUnits?.toString()??"Unavailable"}/>
      <StatTile label="Cash difference vs ticket" value={money(balances.cashDifference)}/>
      <StatTile label="Unit difference vs ticket" value={balances.unitDifference?.toString()??"Unavailable"}/>
    </div>
    {balances.gaps.length>0&&<ul className="mt-2 list-disc pl-5 text-sm text-muted">{balances.gaps.map(g=><li key={g}>{g}</li>)}</ul>}
    <p className="mt-4 rounded border border-white/15 p-3 text-sm text-muted" role="status">{eligibleLocal?"All declared local inputs agree; independent source, rights, identity and broker permission remain unverified.":"One or more local declarations or ticket checks are withheld."} Live execution remains unavailable. No balances or orders are changed. This context is not included in ticket or ladder receipts.</p>
  </Panel>;
}
