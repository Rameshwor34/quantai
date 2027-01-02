"use client";
import {useEffect,useRef,useState} from "react";
import {Badge,Button,Panel,StatTile} from "@/components/Ui";
import {formatNRBTicks,NRB_DOCS,NRB_MAX_BYTES,NRB_TABLE,NRB_UNITS,reviewNRB,type NRBReview} from "@/lib/nrbReferenceFx";

export default function NRBReferenceFx(){
 const [file,setFile]=useState<File|null>(null),[pin,setPin]=useState(""),[rights,setRights]=useState(false);
 const [view,setView]=useState<NRBReview|null>(null),[error,setError]=useState(""),[busy,setBusy]=useState(false);
 const [currency,setCurrency]=useState("USD"),[selected,setSelected]=useState(""),[key,setKey]=useState(0);
 const generation=useRef(0);
 useEffect(()=>()=>{generation.current++;},[]);
 function invalidate(){generation.current++;setView(null);setRights(false);setError("");setBusy(false);}
 function clear(){invalidate();setFile(null);setPin("");setSelected("");setKey(x=>x+1);}
 async function open(){
  if(!file||!rights||busy)return;
  const job=++generation.current;setView(null);setError("");setBusy(true);
  try{
   if(file.size<1||file.size>NRB_MAX_BYTES)throw Error("Choose a nonempty NRB JSON file at most 128 KiB.");
   const result=await reviewNRB(new Uint8Array(await file.arrayBuffer()),pin);
   if(job===generation.current){
    setView(result);setSelected(result.rows.at(-1)!.day);
    const available=Object.keys(NRB_UNITS).filter(c=>result.rows.some(r=>r.quotes[c]));
    setCurrency(available.includes("USD")?"USD":available[0]);
    setFile(null);setPin("");setKey(x=>x+1);
   }
  }catch(e){if(job===generation.current)setError(e instanceof Error?e.message:"NRB review failed.");}
  finally{if(job===generation.current)setBusy(false);}
 }
 const dates=view?[...view.rows.map(r=>r.day),...view.missing_days].sort():[];
 const row=view?.rows.find(r=>r.day===selected),quote=row?.quotes[currency];
 const actual=view?.rows.filter(r=>r.quotes[currency])??[];
 const values=actual.flatMap(r=>[r.quotes[currency].buy_ticks,r.quotes[currency].sell_ticks]);
 const low=Math.min(...values),range=Math.max(1,Math.max(...values)-low);
 const x=(d:string)=>24+312*dates.indexOf(d)/Math.max(dates.length-1,1);
 const y=(v:number)=>106-82*(v-low)/range;
 const inputClass="mt-1 block w-full min-w-0 rounded border border-white/15 bg-ink-900 p-2 text-mist";
 return <Panel title="Nepal Rastra Bank FX reference · private research" subtitle="Review dated NPR buying and selling references using the official JSON response format. Not NEPSE, not streaming or executable prices.">
  <Badge tone="amber">Local review only · no source authentication</Badge>
  <p className="mt-3 text-sm text-muted">Obtain the original JSON through the <a href={NRB_DOCS} className="underline" target="_blank" rel="noreferrer">NRB API documentation</a> or compare with its <a href={NRB_TABLE} className="underline" target="_blank" rel="noreferrer">daily reference table</a>. The app validates a single complete page of 1–31 calendar dates, exact file digest and quoted currency units (including INR per 100, JPY per 10, and KRW per 100). NRB's published rates are for its own purposes; individual bank transaction rates may differ.</p>
  <div className="mt-3 grid gap-3 sm:grid-cols-2 print:hidden">
   <label className="min-w-0 text-sm text-muted">NRB JSON file<input key={key} aria-label="NRB JSON file" type="file" accept=".json,application/json" disabled={busy} onChange={e=>{invalidate();setFile(e.target.files?.[0]??null);}} className="mt-1 block w-full min-w-0"/></label>
   <label className="min-w-0 text-sm text-muted">Independent SHA-256<input aria-label="Independent NRB JSON SHA-256" className={inputClass} disabled={busy} maxLength={64} value={pin} spellCheck={false} autoComplete="off" onChange={e=>{invalidate();setPin(e.target.value);}}/></label>
  </div>
  <label className="mt-3 block text-sm text-muted print:hidden"><input type="checkbox" checked={rights} disabled={busy} onChange={e=>{setRights(e.target.checked);if(!e.target.checked)setView(null);}}/> I have permission to review this NRB file privately. No redistribution or commercial use is implied.</label>
  <div className="mt-3 flex flex-wrap gap-2 print:hidden"><Button disabled={!file||!rights||busy||! /^[a-f0-9]{64}$/.test(pin)} onClick={()=>void open()}>{busy?"Checking NRB JSON…":"Review pinned NRB JSON"}</Button><Button variant="ghost" onClick={clear}>Clear NRB review</Button></div>
  <p role="status" className="mt-3 text-sm text-muted">{view?"NRB format and digest checked; source origin unverified.":busy?"Validating private local reference file.":"No NRB file reviewed."}</p>
  {error&&<p role="alert" className="mt-2 text-sm text-red-300">{error} No result retained.</p>}
  {view&&<div className="print:hidden">
   <p className="mt-3 text-sm text-muted">{view.rows.length} observed dates · {view.quote_count} currency-date quotes · {view.missing_days.length} calendar date labels absent. Requested {view.from} to {view.to}. Absence is not a holiday or zero return; no value is carried forward.</p>
   <div className="mt-3 grid gap-3 sm:grid-cols-2">
    <label className="text-sm text-muted">Currency<select aria-label="NRB reference currency" className={inputClass} value={currency} onChange={e=>setCurrency(e.target.value)}>{Object.keys(NRB_UNITS).map(c=><option key={c}>{c}</option>)}</select></label>
    <label className="text-sm text-muted">Date label<select aria-label="NRB reference date" className={inputClass} value={selected} onChange={e=>setSelected(e.target.value)}>{dates.map(d=><option key={d} value={d}>{d}{view.missing_days.includes(d)?" (absent)":""}</option>)}</select></label>
   </div>
   <div className="mt-3 grid gap-2 sm:grid-cols-3" aria-label="NRB selected reference values">
    <StatTile label="Buying reference" value={quote?formatNRBTicks(quote.buy_ticks):"Missing"} hint={"NPR per 1 "+currency}/>
    <StatTile label="Selling reference" value={quote?formatNRBTicks(quote.sell_ticks):"Missing"} hint={"NPR per 1 "+currency}/>
    <StatTile label="Reference spread" value={quote?formatNRBTicks(quote.sell_ticks-quote.buy_ticks):"Missing"} hint="NPR per one unit, not transaction cost."/>
   </div>
   <div className="mt-3 rounded border border-white/10 p-3 text-sm text-muted">
    <p>{quote?<>Source quote for <strong className="text-mist">{quote.unit} {currency}</strong>: buy {quote.buy} NPR; sell {quote.sell} NPR.</>:"No source quote for this date and currency."}</p>
    <p className="mt-2 text-xs">{row?<>Source published label: {row.published}. Modified label: {row.modified}. The API documentation does not establish their timezone or first availability; no as-of replay is inferred.</>:"No date record in the response."}</p>
    {actual.length>0?<><svg viewBox="0 0 360 136" role="img" aria-label={"Dated NRB buying and selling reference points for "+currency} className="mt-3 w-full max-h-64">
     {[24,65,106].map(n=><line key={n} x1="24" x2="336" y1={n} y2={n} stroke="#354b57" strokeDasharray="3 5"/>)}
     {actual.map(r=><g key={r.day}><circle cx={x(r.day)} cy={y(r.quotes[currency].buy_ticks)} r="3" fill="#2dd4bf"/><circle cx={x(r.day)} cy={y(r.quotes[currency].sell_ticks)} r="3" fill="#f5b642"/></g>)}
     <text x="24" y="130" fontSize="9" fill="#a9bbca">{dates[0]}</text><text x="336" y="130" textAnchor="end" fontSize="9" fill="#a9bbca">{dates.at(-1)}</text>
    </svg><p className="text-xs">Teal: buying; gold: selling. Calendar-spaced points only; no interpolation. Exact normalized values below.</p></>:<p className="mt-2">No observations for the selected currency.</p>}
   </div>
   <div className="mt-3 overflow-x-auto" role="region" tabIndex={0} aria-label="NRB daily reference table">
    <table className="w-full text-left text-sm text-muted"><caption className="mb-2 text-left">NPR per one {currency} · exact four-decimal normalization</caption><thead><tr><th scope="col" className="p-2">Date</th><th scope="col" className="p-2">Buy</th><th scope="col" className="p-2">Sell</th><th scope="col" className="p-2">Spread</th></tr></thead><tbody>{dates.map(d=>{const q=view.rows.find(r=>r.day===d)?.quotes[currency];return <tr key={d} className="border-t border-white/10"><th scope="row" className="p-2">{d}</th>{[q?.buy_ticks,q?.sell_ticks,q? q.sell_ticks-q.buy_ticks:undefined].map((v,i)=><td key={i} className="p-2 num">{v===undefined?"Missing":formatNRBTicks(v)}</td>)}</tr>;})}</tbody></table>
   </div>
   <p className="mt-3 break-all text-xs text-muted">Supplied file SHA-256: {view.sha256} · {view.bytes} bytes. No automatic network, caching, export, or upload. Clearing or leaving removes view state, not secure erasure.</p>
  </div>}
  <p className="mt-3 text-xs text-muted">Official source format: Nepal Rastra Bank. Local file origin, historical availability, source license and permission for paid redistribution are not independently verified.</p>
 </Panel>;
}
