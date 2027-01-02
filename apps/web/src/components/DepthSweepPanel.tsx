"use client";
import {useState} from "react";
import {usdDemoDepth} from "@/lib/tradingDemoPresets";
import {DepthReceiptDownload} from "@/components/DepthReceiptControls";
import LocalPaperRehearsal from "@/components/LocalPaperRehearsal";
import type {ReceiptInput} from "@/lib/tradeReviewReceipt";
import {Badge,Button,Panel,StatTile} from "@/components/Ui";
import {money,type TicketInput} from "@/lib/tradeTicket";
import {simulateDisplayedMatch} from "@/lib/ticketMatch";
import {MAX_DEPTH_LEVELS,sweepDeclaredDepth,type DepthLevel} from "@/lib/depthSweep";

const inputClass="w-full min-w-0 rounded-md border border-white/20 bg-ink-900 px-3 py-2 text-sm text-mist focus-visible:outline focus-visible:outline-2 focus-visible:outline-money";
export default function DepthSweepPanel({ticket,nowMs,source}:{ticket:TicketInput;nowMs:number;source:ReceiptInput["source"]}){
  const [levels,setLevels]=useState<DepthLevel[]>([{price:ticket.side==="buy"?ticket.ask:ticket.bid,units:""}]);
  const demo=usdDemoDepth(ticket,source.kind==="fictional_demo");
  const result=sweepDeclaredDepth(ticket,levels,nowMs);
  const top=simulateDisplayedMatch(ticket,levels[0].units,nowMs);
  const comparable=result.state!=="blocked"&&top.state!=="blocked";
  const added=comparable?result.filledUnits-top.filledUnits:null;
  function edit(i:number,key:keyof DepthLevel,value:string){
    setLevels(rows=>rows.map((r,j)=>j===i?{...r,[key]:value}:r));
  }
  return <Panel title="Declared depth ladder" subtitle="Independent, local what-if comparison across visible prices. No live market book or order is connected.">
    <p className="mb-3 text-sm text-muted">Enter up to 20 opposing levels from best to worse. The first price must match your {ticket.side==="buy"?"ask":"bid"}; depth is unknown until you enter it. Prices outside the limit cannot match.</p>
    {demo&&<Button variant="ghost" className="mb-3" onClick={()=>setLevels(demo)}>Load fictional USD ladder (replaces levels)</Button>}
    <div role="group" aria-label="Declared opposing depth levels" className="space-y-2">
      {levels.map((level,i)=><div key={i} className="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)] items-end gap-2 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto]">
        <label className="text-xs text-muted">Level {i+1} price (USD)<input className={inputClass} inputMode="decimal" maxLength={13} autoComplete="off" value={level.price} onChange={e=>edit(i,"price",e.target.value)}/></label>
        <label className="text-xs text-muted">Level {i+1} visible units<input className={inputClass} inputMode="numeric" maxLength={12} autoComplete="off" value={level.units} onChange={e=>edit(i,"units",e.target.value)}/></label>
        {i>0&&<button type="button" className="rounded border border-white/20 px-3 py-2 text-xs text-mist" onClick={()=>setLevels(rows=>rows.filter((_,j)=>j!==i))} aria-label={"Remove level "+(i+1)}>Remove</button>}
      </div>)}
      {levels.length<MAX_DEPTH_LEVELS&&<Button variant="ghost" onClick={()=>setLevels(rows=>rows.length<MAX_DEPTH_LEVELS?[...rows,{price:"",units:""}]:rows)}>Add price level</Button>}
    </div>
    <div className="mt-4 space-y-3">
      <p className="text-sm text-mist" role="status"><Badge tone={result.state==="blocked"?"red":"amber"}>{result.state.replace("_"," ")}</Badge> {result.reason}</p>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile label="Modeled matched units" value={result.state==="blocked"?"Unavailable":result.filledUnits.toString()}/>
        <StatTile label="Unmatched units" value={result.state==="blocked"?"Unavailable":result.remainingUnits?.toString()??"Unavailable"}/>
        <StatTile label="Top-price-only modeled units" value={comparable?top.filledUnits.toString():"Unavailable"} hint="Matched intent and first declared level."/>
        <StatTile label="Additional modeled units" value={added?.toString()??"Unavailable"} hint="Ladder minus top-price-only, not an empirical fill improvement."/>
        <StatTile label="Matched principal" value={money(result.principalCents)}/>
        <StatTile label="Aggregate modeled fee" value={money(result.feeCents)} hint="One fixed charge if matched, percentage rounded up once."/>
        <StatTile label="Price improvement vs limit" value={money(result.improvementCents)} hint="Matched units only, before fees; not a measured saving."/>
        <StatTile label="Modeled settled cash" value={money(result.settledCashAfterCents)} hint="Sale proceeds excluded."/>
        <StatTile label="Modeled available units" value={result.availableUnitsAfter?.toString()??"Unavailable"} hint="Purchased units remain unsettled."/>
      </div>
      {result.fills.length>0&&<div className="overflow-x-auto rounded focus-visible:outline focus-visible:outline-2 focus-visible:outline-money" role="region" tabIndex={0} aria-label="Modeled whole-unit depth allocation"><table className="w-full text-left text-sm text-mist">
        <caption className="py-2 text-left text-xs text-muted">Modeled price-level allocation</caption>
        <thead><tr className="border-b border-white/20"><th scope="col" className="p-2">Price</th><th scope="col" className="p-2">Units</th><th scope="col" className="p-2">Principal</th></tr></thead>
        <tbody>{result.fills.map(f=><tr key={f.priceCents.toString()} className="border-b border-white/10"><td className="p-2">{money(f.priceCents)}</td><td className="p-2">{f.units.toString()}</td><td className="p-2">{money(f.principalCents)}</td></tr>)}</tbody>
      </table></div>}
      <p className="text-xs text-muted">Only explicitly declared levels are used, with whole lots rounded down at each price. No queue, hidden liquidity, competing demand or cancellation is modeled. A sell fee may rise at better prices; the full-limit estimate is not a sell-side upper bound. Fee assumptions and displayed prices are unverified; no holdings are changed. This ladder is not included in the separate v1 ticket receipt.</p>
    </div>
    <LocalPaperRehearsal ticket={ticket} levels={levels} fixture={source.kind==="fictional_demo"} nowMs={nowMs}/>
    <DepthReceiptDownload input={{review:{ticket,depth:levels[0].units,reviewedAtMs:nowMs,source},levels}}/>
  </Panel>;
}
