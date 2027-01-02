"use client";
import {useMemo,useState} from "react";
import {Badge} from "@/components/Ui";
import {formatTicks,type TapeView} from "@/lib/marketTape";
import {BAR_INTERVALS,observedBars,type BarInterval} from "@/lib/marketObservedBars";
const intervalLabel={15:"15 sec",30:"30 sec",60:"1 min",300:"5 min",3600:"1 hour"} as const;
export default function MarketObservedBars({view,cutoffUtc}:{view:TapeView;cutoffUtc:string}){
 const [interval,setInterval]=useState<BarInterval>(30);
 const window=useMemo(()=>observedBars(view,cutoffUtc,interval),[view,cutoffUtc,interval]);
 const rows=window.bars,visible=rows.filter(b=>b.count>0),n=visible.reduce((a,b)=>a+b.count,0),index=view.instrument.kind==="index_value";
 const values=visible.flatMap(b=>[Number(b.high),Number(b.low)]);
 const min=Math.min(...values),span=Math.max(1,Math.max(...values)-min);
 const height=(v:string)=>104-(Number(v)-min)/span*80;
 const fmt=(v:string|null)=>v===null?"—":formatTicks(v,view.instrument.decimals);
 const day=(ms:number)=>new Date(ms).toISOString().replace(".000Z","Z").replace("T"," ").replace("Z"," UTC");
 return <section aria-label="Observed interval chart" className="mt-3 rounded-lg border border-white/10 bg-ink-900/70 p-3 min-w-0">
  <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="text-sm font-semibold text-mist">{index?"Observed index intervals":"Observed price intervals"}</h3><Badge tone="amber">Historical prefix only</Badge></div>
  <label className="mt-2 block text-xs text-muted">UTC interval<select aria-label="Observed bar interval" className="mt-1 block w-full min-h-11 rounded border border-white/15 bg-ink-900 p-2 text-sm text-mist" value={interval} onChange={e=>setInterval(Number(e.target.value) as BarInterval)}>{BAR_INTERVALS.map(i=><option key={i} value={i}>{intervalLabel[i]}</option>)}</select></label>
  <p className="mt-2 text-xs text-muted">24 fixed UTC bins ending in the interval containing the replay cutoff. Only accepted, already-received {index?"index observations":"price observations"} contribute. Open/close are first/last observed, not official exchange values. No volume, session completeness, interpolation or prior-close fill.</p>
  <p className="mt-2 text-xs text-mist" role="status">{n} accepted observations in window · {visible.length} observed intervals · {rows.length-visible.length} unobserved intervals{window.olderAccepted>0?" · "+window.olderAccepted+" older accepted observations outside window":""}.</p>
  {(view.status==="sequence_gap"||view.status==="conflicting_duplicate"||view.status==="out_of_order")&&<p className="mt-2 text-xs text-risk">Data anomaly: later observations are quarantined. These bars describe the accepted historical prefix only.</p>}
  {view.status==="stale"&&<p className="mt-2 text-xs text-risk">Stale observations: no current price inferred from these bars.</p>}
  {visible.length?<><svg className="w-full mt-2" viewBox="0 0 360 136" role="img" aria-label={index?"Observed index-point high-low intervals, not official index candles":"Observed price open-high-low-close intervals, not official exchange candles"}>
    {[24,64,104].map(y=><line key={y} x1="12" x2="348" y1={y} y2={y} stroke="#354b57" strokeDasharray="3 5"/>)}
    {rows.map((b,i)=>{const x=19+i*14;
      if(!b.count)return <line key={b.startMillis} x1={x-2} x2={x+2} y1="115" y2="115" stroke="#a9bbca" strokeWidth="1.5"/>;
      const hi=height(b.high!),lo=height(b.low!),o=height(b.open!),c=height(b.close!);
      const color=index?"#a9bbca":Number(b.close)>=Number(b.open)?"#2dd4bf":"#f5b642";
      return <g key={b.startMillis}><line x1={x} x2={x} y1={hi} y2={lo} stroke={color} strokeWidth="1.7"/><rect x={x-4} y={Math.min(o,c)} width="8" height={Math.max(2,Math.abs(o-c))} fill={color}/>{b.cutoffInside&&<circle cx={x} cy="115" r="2.5" fill="#f5b642"/>}</g>;})}
   </svg><div className="flex flex-wrap justify-between gap-2 text-xs text-muted"><span>Low {fmt(String(min))}</span><span>High {fmt(String(Math.max(...values)))} {view.instrument.unit}</span></div>
   <p className="mt-2 text-xs text-muted">Short grey marks: no observation. Gold dot: cutoff inside last bin (not a closed or complete interval). {index?"Index points; not trades.":"Teal: nondecreasing observed close; gold: lower observed close."}</p></>:<p className="mt-2 text-sm text-muted">No accepted observation falls inside the selected UTC window.</p>}
  <details className="mt-3"><summary className="cursor-pointer text-sm font-semibold text-mist">Inspect exact observed intervals</summary>
   <div className="mt-2 overflow-x-auto" tabIndex={0} aria-label="Observed interval table">
    <table className="w-full text-left text-xs text-muted"><caption className="mb-2 text-left">Observed {view.instrument.unit} values; count is observations, not traded volume. Every bin is half-open [start, end).</caption><thead><tr>{["Start UTC","End UTC","Count","First","High","Low","Last","Clock"].map(x=><th scope="col" key={x} className="p-2 whitespace-nowrap">{x}</th>)}</tr></thead><tbody>{rows.map(b=><tr key={b.startMillis} className="border-t border-white/10"><th scope="row" className="p-2 whitespace-nowrap font-normal">{day(b.startMillis)}</th><td className="p-2 whitespace-nowrap">{day(b.endMillis)}</td><td className="p-2 num">{b.count}</td>{[b.open,b.high,b.low,b.close].map((v,i)=><td key={i} className="p-2 num">{fmt(v)}</td>)}<td className="p-2 whitespace-nowrap">{b.cutoffInside?"Cutoff inside":"Elapsed; unknown coverage"}</td></tr>)}</tbody></table>
   </div>
  </details>
 </section>;
}
