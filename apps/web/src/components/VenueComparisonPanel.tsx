"use client";
import {useState} from "react";
import {spotDemoVenueB} from "@/lib/tradingDemoPresets";
import {Badge,Button,StatTile} from "@/components/Ui";
import {compareVenueScenarios} from "@/lib/fractionalVenueComparison";
import type {SpotTicket} from "@/lib/fractionalSpotTicket";
import {MAX_SPOT_LEVELS,type SpotLevel} from "@/lib/fractionalSpotDepth";
import {formatAtoms,precision} from "@/lib/spotPrecision";
const cls="mt-1 block w-full min-w-0 rounded border border-white/20 bg-ink-900 p-2 text-sm text-mist";
const fields=[["step","Base increment"],["tick","Price tick"],["bid","Bid"],["ask","Ask"],["minNotional","Order minimum"],["maxNotional","Order maximum"],
 ["availableQuote","Available quote balance"],["availableBase","Available base balance"],["feeBps","Fee bps"],["fixedFee","Fixed quote fee"],["observedAt","Observation UTC"],["maxAgeSeconds","Max observation age (seconds)"]] as const;
type VenueFields=Record<typeof fields[number][0],string>;
const EMPTY:VenueFields={step:"",tick:"",bid:"",ask:"",minNotional:"",maxNotional:"",availableQuote:"",availableBase:"",feeBps:"",fixedFee:"",observedAt:"",maxAgeSeconds:""};
export default function VenueComparisonPanel({ticket,levels,nowMs,fictional}:{ticket:SpotTicket;levels:readonly SpotLevel[];nowMs:number;fictional:boolean}){
 const [aLabel,setA]=useState(""),[bLabel,setB]=useState(""),[identity,setIdentity]=useState(false);
 const [aRights,setARights]=useState(false),[bRights,setBRights]=useState(false),[maxSkew,setSkew]=useState("");
 const [bFields,setBFields]=useState<VenueFields>(EMPTY),[bHalted,setBHalted]=useState(false);
 const [bLevels,setBLevels]=useState<SpotLevel[]>([{price:"",quantity:""}]);
 const demo=spotDemoVenueB(ticket,levels,fictional);
 const bTicket:SpotTicket={...ticket,...bFields,halted:bHalted};
 const result=compareVenueScenarios({label:aLabel,ticket,levels,reviewRightsDeclared:aRights},{label:bLabel,ticket:bTicket,levels:bLevels,reviewRightsDeclared:bRights},nowMs,maxSkew,identity,fictional);
 const quote=(v:bigint|null)=>formatAtoms(v,precision(ticket.quotePlaces)),base=(v:bigint|null)=>formatAtoms(v,precision(ticket.basePlaces));
 function editLevel(i:number,k:keyof SpotLevel,value:string){setBLevels(rows=>rows.map((r,j)=>i===j?{...r,[k]:value}:r));}
 return <section className="mt-5 space-y-3 rounded border border-white/15 p-3" aria-label="Declared two-venue comparison">
   <h3 className="font-semibold text-mist">Matched two-venue comparison</h3>
   <p className="text-xs text-muted">Venue A uses your existing fractional ticket and ladder. Venue B must independently declare price, depth, balances and fee inputs for the same intent. Do not assume assets with identical labels are fungible; no routing or venue recommendation.</p>
   {demo&&<Button variant="ghost" onClick={()=>{setA(demo.labelA);setB(demo.labelB);setSkew(demo.maxSkew);setIdentity(true);setARights(false);setBRights(false);setBFields(demo.fields);setBHalted(false);setBLevels(demo.levels);}}>Load fictional B scenario (replaces comparison inputs)</Button>}
   <div className="grid gap-3 sm:grid-cols-3">
     <label className="text-xs text-muted">Venue A label<input className={cls} maxLength={32} autoComplete="off" value={aLabel} onChange={e=>setA(e.target.value)}/></label>
     <label className="text-xs text-muted">Venue B label<input className={cls} maxLength={32} autoComplete="off" value={bLabel} onChange={e=>setB(e.target.value)}/></label>
     <label className="text-xs text-muted">Max observation skew (seconds)<input className={cls} maxLength={3} inputMode="numeric" value={maxSkew} onChange={e=>setSkew(e.target.value)}/></label>
   </div>
   <label className="flex items-start gap-2 text-xs text-muted"><input type="checkbox" checked={identity} onChange={e=>setIdentity(e.target.checked)}/> Same economic instrument and settlement denomination convention explicitly stipulated, not independently verified.</label>
   {!fictional&&<div className="grid gap-2 sm:grid-cols-2">
     <label className="flex gap-2 text-xs text-muted"><input type="checkbox" checked={aRights} onChange={e=>setARights(e.target.checked)}/> Venue A review-use rights declared</label>
     <label className="flex gap-2 text-xs text-muted"><input type="checkbox" checked={bRights} onChange={e=>setBRights(e.target.checked)}/> Venue B review-use rights declared</label>
   </div>}
   <h4 className="text-sm font-semibold text-mist">Venue B independent inputs</h4>
   <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
     {fields.map(([k,l])=><label key={k} className="text-xs text-muted">{l}<input className={cls} value={bFields[k]} maxLength={32} autoComplete="off" onChange={e=>setBFields(x=>({...x,[k]:e.target.value}))}/></label>)}
   </div>
   <label className="flex gap-2 text-xs text-muted"><input type="checkbox" checked={bHalted} onChange={e=>setBHalted(e.target.checked)}/> Venue B declared halt</label>
   {bLevels.map((l,i)=><div key={i} className="grid grid-cols-2 gap-2 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] sm:items-end">
     <label className="text-xs text-muted">B level {i+1} price<input className={cls} value={l.price} maxLength={26} inputMode="decimal" onChange={e=>editLevel(i,"price",e.target.value)}/></label>
     <label className="text-xs text-muted">B level {i+1} base quantity<input className={cls} value={l.quantity} maxLength={26} inputMode="decimal" onChange={e=>editLevel(i,"quantity",e.target.value)}/></label>
     {i>0&&<button type="button" aria-label={"Remove B level "+(i+1)} className="rounded border border-white/20 px-2 py-2 text-xs text-mist" onClick={()=>setBLevels(rows=>rows.filter((_,j)=>j!==i))}>Remove</button>}
   </div>)}
   {bLevels.length<MAX_SPOT_LEVELS&&<Button variant="ghost" onClick={()=>setBLevels(rows=>rows.length<MAX_SPOT_LEVELS?[...rows,{price:"",quantity:""}]:rows)}>Add B level</Button>}
   <p className="text-sm text-mist" role="status"><Badge tone={result.state==="withheld"?"red":"amber"}>{result.state}</Badge> {fictional?"Fictional scenario only.":"User-declared observations only."}</p>
   <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
     <StatTile label="A modeled matched base" value={base(result.a.filledBase)} hint={result.a.state}/>
     <StatTile label="B modeled matched base" value={base(result.b.filledBase)} hint={result.b.state}/>
     <StatTile label="Observation skew" value={result.skewSeconds===null?"Unavailable":result.skewSeconds.toFixed(1)+" s"}/>
     <StatTile label={ticket.side==="buy"?"A modeled all-in cost":"A modeled net gross"} value={quote(result.netA)}/>
     <StatTile label={ticket.side==="buy"?"B modeled all-in cost":"B modeled net gross"} value={quote(result.netB)}/>
     <StatTile label="Signed A minus B (quote)" value={quote(result.differenceAminusB)} hint="Same full quantity; not a recommendation."/>
   </div>
   {result.reasons.length>0&&<ul className="list-disc pl-5 text-xs text-muted">{result.reasons.map(r=><li key={r}>{r}</li>)}</ul>}
   <p className="text-xs text-muted">No comparative cost is shown for unequal/partial fills, uncertain identity convention, excess clock skew, missing rights declaration or blocked resources. No transfers, exchange access, actual execution, or best-execution claim.</p>
 </section>;
}
