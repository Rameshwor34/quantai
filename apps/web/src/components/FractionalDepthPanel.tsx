"use client";
import {useState} from "react";
import {spotDemoDepth} from "@/lib/tradingDemoPresets";
import {Badge,Button,StatTile} from "@/components/Ui";
import {MAX_SPOT_LEVELS,sweepFractionalSpot,type SpotLevel} from "@/lib/fractionalSpotDepth";
import type {SpotTicket} from "@/lib/fractionalSpotTicket";
import VenueComparisonPanel from "@/components/VenueComparisonPanel";
import {formatAtoms,precision} from "@/lib/spotPrecision";
const cls="mt-1 block w-full min-w-0 rounded border border-white/20 bg-ink-900 p-2 text-sm text-mist";
export default function FractionalDepthPanel({ticket,nowMs,fictional}:{ticket:SpotTicket;nowMs:number;fictional:boolean}){
 const [levels,setLevels]=useState<SpotLevel[]>([{price:ticket.side==="buy"?ticket.ask:ticket.bid,quantity:""}]);
 const demo=spotDemoDepth(ticket,fictional);
 const result=sweepFractionalSpot(ticket,levels,nowMs),bp=precision(ticket.basePlaces),pp=precision(ticket.pricePlaces),qp=precision(ticket.quotePlaces);
 const qty=(v:bigint|null)=>formatAtoms(v,bp),cash=(v:bigint|null)=>formatAtoms(v,qp);
 function edit(i:number,k:keyof SpotLevel,value:string){setLevels(rows=>rows.map((r,j)=>j===i?{...r,[k]:value}:r));}
 return <section className="mt-5 space-y-3 rounded border border-white/15 p-3" aria-label="Fractional spot depth comparison">
   <h3 className="font-semibold text-mist">Fractional declared depth and rounding sensitivity</h3>
   <p className="text-xs text-muted">Up to 20 explicit levels from best to worse. The first must equal the declared ask/bid. Blank depth is unknown. No live order book or execution is involved.</p>
   {demo&&<Button variant="ghost" onClick={()=>setLevels(demo)}>Load fictional A ladder (replaces levels)</Button>}
   {levels.map((l,i)=><div className="grid grid-cols-2 gap-2 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] sm:items-end" key={i}>
     <label className="text-xs text-muted">Level {i+1} price<input className={cls} value={l.price} maxLength={26} inputMode="decimal" autoComplete="off" onChange={e=>edit(i,"price",e.target.value)}/></label>
     <label className="text-xs text-muted">Level {i+1} visible base<input className={cls} value={l.quantity} maxLength={26} inputMode="decimal" autoComplete="off" onChange={e=>edit(i,"quantity",e.target.value)}/></label>
     {i>0&&<button type="button" className="rounded border border-white/20 px-2 py-2 text-xs text-mist" aria-label={"Remove level "+(i+1)} onClick={()=>setLevels(rows=>rows.filter((_,j)=>j!==i))}>Remove</button>}
   </div>)}
   {levels.length<MAX_SPOT_LEVELS&&<Button variant="ghost" onClick={()=>setLevels(rows=>rows.length<MAX_SPOT_LEVELS?[...rows,{price:"",quantity:""}]:rows)}>Add fractional level</Button>}
   <p role="status" className="text-sm text-mist"><Badge tone={result.state==="blocked"?"red":"amber"}>{result.state.replace(/_/g," ")}</Badge> {result.reason}</p>
   <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
     <StatTile label="Matched base" value={qty(result.filledBase)}/>
     <StatTile label="Unmatched base" value={qty(result.remainingBase)}/>
     <StatTile label="Aggregate gross floor (quote)" value={cash(result.grossFloor)}/>
     <StatTile label="Aggregate gross ceiling (quote)" value={cash(result.grossCeiling)}/>
     <StatTile label="Aggregate modeled fee" value={cash(result.fee)}/>
     <StatTile label="Per-level rounded gross" value={cash(result.perLevelGross)} hint="Ceiling for buys, floor for sells."/>
     <StatTile label="Per-level rounded fee" value={cash(result.perLevelFee)} hint="Variable fee rounded each level, one fixed fee total."/>
     <StatTile label="Additional cost from per-level rounding" value={cash(result.roundingCostDifference)} hint="Same matched quantity; not observed fee or slippage."/>
     <StatTile label="Aggregate available quote after" value={cash(result.quoteAfter)}/>
     <StatTile label="Alternative available quote after" value={cash(result.alternativeQuoteAfter)} hint="Negative means insufficient resources under alternative."/>
     <StatTile label="Modeled available base" value={qty(result.baseAfter)}/>
   </div>
   {result.belowOrderMinimum&&<p className="text-xs text-money">Matched gross is below the declared whole-order minimum. Partial-fill minimum treatment is unknown; this is not a venue acceptance.</p>}
   {result.fills.length>0&&<div className="overflow-x-auto rounded focus-visible:outline focus-visible:outline-2 focus-visible:outline-money" role="region" tabIndex={0} aria-label="Modeled fractional depth allocation"><table className="w-full text-left text-sm text-mist">
     <caption className="text-left text-xs text-muted mb-2">Allocation by declared opposing level</caption>
     <thead><tr><th className="p-2" scope="col">Price</th><th className="p-2" scope="col">Base</th><th className="p-2" scope="col">Gross floor</th><th className="p-2" scope="col">Gross ceiling</th></tr></thead>
     <tbody>{result.fills.map(f=><tr key={f.priceAtoms.toString()} className="border-t border-white/10"><td className="p-2">{formatAtoms(f.priceAtoms,pp)}</td><td className="p-2">{qty(f.baseAtoms)}</td><td className="p-2">{cash(f.grossFloor)}</td><td className="p-2">{cash(f.grossCeiling)}</td></tr>)}</tbody>
   </table></div>}
   <p className="text-xs text-muted">Exact gross is summed before aggregate settlement rounding. Alternative rounds at each modeled allocation, not at actual executions. No hidden liquidity, competing orders, market impact, transfer or actual settlement. No balances change.</p>
   <VenueComparisonPanel ticket={ticket} levels={levels} nowMs={nowMs} fictional={fictional}/>
 </section>;
}
