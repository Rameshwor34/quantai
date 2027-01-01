"use client";
import {useEffect,useState} from "react";
import {Badge,Button,Panel,StatTile} from "@/components/Ui";
import {DEMO_SPOT,EMPTY_SPOT,reviewSpot,type SpotTicket} from "@/lib/fractionalSpotTicket";
import {formatAtoms} from "@/lib/spotPrecision";
import FractionalDepthPanel from "@/components/FractionalDepthPanel";
type TextKey=Exclude<keyof SpotTicket,"side"|"halted">;
const fields:{key:TextKey;label:string;hint:string}[]=[
 {key:"base",label:"Base asset label",hint:"Declared instrument, not a verified token or security."},
 {key:"quote",label:"Quote asset label",hint:"No equivalence to USD or other currency is inferred."},
 {key:"basePlaces",label:"Base amount decimals",hint:"Explicit scale 0–12."},
 {key:"pricePlaces",label:"Price decimals",hint:"Explicit price precision 0–12."},
 {key:"quotePlaces",label:"Quote settlement decimals",hint:"Explicit cash/fee precision 0–12."},
 {key:"quantity",label:"Base quantity",hint:"Positive plain decimal."},
 {key:"step",label:"Base quantity step",hint:"Declared venue increment."},
 {key:"limit",label:"Limit (quote per base)",hint:"Price cannot exceed declared precision."},
 {key:"tick",label:"Price tick",hint:"Declared price increment."},
 {key:"bid",label:"Declared bid",hint:"Quote asset per base unit."},
 {key:"ask",label:"Declared ask",hint:"Quote asset per base unit."},
 {key:"minNotional",label:"Minimum notional",hint:"Exact, before rounding and fees."},
 {key:"maxNotional",label:"Maximum notional",hint:"Exact user-declared bound."},
 {key:"availableQuote",label:"Settled available quote balance",hint:"Exclude reserved or unsettled assets."},
 {key:"availableBase",label:"Settled available base balance",hint:"No borrowing or shorting."},
 {key:"feeBps",label:"Variable fee (whole bps)",hint:"0–10,000; fee rounded up in quote settlement atoms."},
 {key:"fixedFee",label:"Fixed quote fee",hint:"One stipulated fixed charge."},
 {key:"observedAt",label:"Quote observation UTC",hint:"YYYY-MM-DDTHH:MM:SSZ."},
 {key:"maxAgeSeconds",label:"Maximum quote age (seconds)",hint:"1–3,600 seconds; device clock."},
];
const cls="mt-1 block w-full min-w-0 rounded border border-white/20 bg-ink-900 px-3 py-2 text-sm text-mist";
export default function FractionalSpotPanel(){
 const [ticket,setTicket]=useState<SpotTicket>(EMPTY_SPOT);
 const [fixture,setFixture]=useState(false);
 const [now,setNow]=useState<number|null>(null);
 useEffect(()=>{
   if(now===null)return;
   const id=window.setInterval(()=>setNow(Date.now()),1000);
   return()=>window.clearInterval(id);
 },[now===null]);
 function edit<K extends keyof SpotTicket>(key:K,value:SpotTicket[K]){setTicket(t=>({...t,[key]:value}));setNow(null);}
 const result=now===null?null:reviewSpot(ticket,now);
 return <Panel title="Fractional spot precision review" right={<Badge tone="amber">No live execution</Badge>} subtitle="Separate hypothetical asset pair; no account, exchange, wallet, FX conversion or order capability.">
   <div className="mb-3 flex flex-wrap gap-2">
     <Button onClick={()=>{setTicket({...DEMO_SPOT,observedAt:new Date().toISOString().replace(/\.\d{3}Z$/,"Z")});setFixture(true);setNow(null);}}>Load fictional fractional example</Button>
     <Button variant="ghost" onClick={()=>{setTicket(EMPTY_SPOT);setFixture(false);setNow(null);}}>Clear fractional ticket</Button>
   </div>
   {fixture&&<p className="mb-3 text-xs text-money">The example and any edits remain fictional until cleared. It is not a current quote.</p>}
   <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
     <label className="text-sm text-muted">Side<select className={cls} value={ticket.side} onChange={e=>edit("side",e.target.value==="sell"?"sell":"buy")}><option value="buy">Buy base</option><option value="sell">Sell base</option></select></label>
     {fields.map(f=><label key={f.key} className="text-sm text-muted">{f.label}<input className={cls} value={ticket[f.key]} maxLength={32} autoComplete="off" spellCheck={false} onChange={e=>edit(f.key,e.target.value)}/><span className="mt-1 block text-xs text-muted">{f.hint}</span></label>)}
   </div>
   <label className="my-3 flex gap-2 text-sm text-mist"><input type="checkbox" checked={ticket.halted} onChange={e=>edit("halted",e.target.checked)}/> Declared market halt</label>
   <Button onClick={()=>setNow(Date.now())}>Review fractional limit scenario</Button>
   {result&&<div className="mt-4 space-y-3">
     <p className="text-sm text-mist"><Badge tone={result.blockers.length?"red":"amber"}>{result.blockers.length?"Withheld":"Local arithmetic checks passed"}</Badge> No verified exchange, asset identity or execution rights.</p>
     <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
       <StatTile label="Gross quote floor" value={formatAtoms(result.notionalFloor,result.quotePlaces)} hint="Sell proceeds modeled at floor, not settled."/>
       <StatTile label="Gross quote ceiling" value={formatAtoms(result.notionalCeiling,result.quotePlaces)} hint="Buy principal modeled at ceiling."/>
       <StatTile label="Modeled quote fee" value={formatAtoms(result.fee,result.quotePlaces)}/>
       <StatTile label="Modeled settled quote after" value={formatAtoms(result.modeledQuoteAfter,result.quotePlaces)} hint="Unsettled sale proceeds excluded."/>
       <StatTile label="Modeled available base after" value={formatAtoms(result.modeledBaseAfter,result.basePlaces)} hint="Unsettled purchases excluded."/>
       <StatTile label="At declared quote" value={result.marketable===null?"Unavailable":result.marketable?"Marketable limit":"Resting limit"} hint="No execution inferred."/>
       <StatTile label="Declared observation age" value={result.ageSeconds===null?"Unavailable":result.ageSeconds.toFixed(1)+" s"}/>
     </div>
     {result.blockers.length>0&&<ul className="list-disc pl-5 text-sm text-muted">{result.blockers.map(x=><li key={x}>{x}</li>)}</ul>}
     <p className="text-xs text-muted">All amounts stay in the named base or quote denomination. Exact limit notional is compared before rounding; fee is rounded up separately. Neither buy nor sell limit calculations model actual settlement, depth, per-fill fees, margin, tax, token transfer, exchange-specific fee currency or liquidity. This panel is not included in the USD ticket receipts and does not change balances.</p>
   </div>}
   {result&&now!==null&&<FractionalDepthPanel ticket={ticket} nowMs={now} fictional={fixture}/>}
 </Panel>;
}
