"use client";
import {useEffect,useRef,useState} from "react";
import {Badge,Button,Panel} from "@/components/Ui";
import {formatYield,reviewTreasuryCurve,tenYearTwoYear,TENORS,TREASURY_DOCS,TREASURY_MAX_BYTES,TREASURY_POLICY,TREASURY_TABLE,treasuryYearUrl,type CurveReview} from "@/lib/treasuryCurveLocal";
const bp=(n:number|null)=>n===null?"Missing":(n>0?"+":"")+n+" bp";
export default function TreasuryCurveLocal(){
 const [file,setFile]=useState<File|null>(null),[pin,setPin]=useState(""),[year,setYear]=useState(2026),[rights,setRights]=useState(false),[busy,setBusy]=useState(false),[review,setReview]=useState<CurveReview|null>(null),[error,setError]=useState(""),[selected,setSelected]=useState(0),[comparison,setComparison]=useState(0);
 const [key,setKey]=useState(0),generation=useRef(0);
 useEffect(()=>{setYear(Number(new Intl.DateTimeFormat("en",{year:"numeric",timeZone:"America/New_York"}).format(new Date())));return()=>{generation.current++;};},[]);
 function clear(){generation.current++;setFile(null);setPin("");setRights(false);setReview(null);setError("");setBusy(false);setKey(k=>k+1);}
 function invalidate(){generation.current++;setReview(null);setError("");setBusy(false);setRights(false);}
 async function open(){if(!file||!rights||busy)return;const n=++generation.current;setBusy(true);setReview(null);setError("");
  try{if(file.size<1||file.size>TREASURY_MAX_BYTES)throw Error("Choose a nonempty annual XML file at most 512 KiB.");
   const r=await reviewTreasuryCurve(new Uint8Array(await file.arrayBuffer()),pin,year);
   if(n===generation.current){setReview(r);setSelected(r.rows.length-1);setComparison(Math.max(0,r.rows.length-2));}
  }catch(e){if(n===generation.current)setError(e instanceof Error?e.message:"Treasury review failed.");}
  finally{if(n===generation.current)setBusy(false);}
 }
 const row=review?.rows[selected],prior=review?.rows[comparison];
 const values=row&&prior?[...Object.values(row.ticks),...Object.values(prior.ticks)].filter((v):v is number=>v!==null):[];
 const min=Math.min(...values),span=Math.max(1,Math.max(...values)-min);
 function x(m:number){return 24+Math.log(m)/Math.log(360)*312;}
 function y(v:number){return 108-(v-min)/span*84;}
 return <Panel title="US Treasury curve · private research" subtitle="Review official-format daily nominal par yields from your independently obtained and pinned annual XML file.">
  <Badge tone="amber">Local dated reference · not live</Badge>
  <p className="mt-3 text-sm text-muted">Treasury estimates these annual percentage yields from indicative secondary-market bids. They are not trades, bond prices, holding returns or executable rates. The app makes no source request, authenticates no publisher and retains no file beyond this view. Commercial rights remain unverified.</p>
  <div className="mt-3 grid gap-3 sm:grid-cols-2 print:hidden">
   <label className="text-sm text-muted">Treasury source year<input aria-label="Treasury source year" type="number" min={2025} max={2100} value={year} disabled={busy} onChange={e=>{invalidate();setYear(Number(e.target.value));}} className="mt-1 block w-full rounded border border-white/15 bg-ink-900 p-2 text-mist"/></label>
   <div className="self-end text-sm"><a className="underline text-mist" href={treasuryYearUrl(year)} target="_blank" rel="noreferrer">Open official annual XML</a> · <a className="underline text-muted" href={TREASURY_TABLE} target="_blank" rel="noreferrer">Official table</a></div>
   <label className="min-w-0 text-sm text-muted">Treasury XML file<input key={key} aria-label="Treasury XML file" type="file" accept=".xml,application/xml,text/xml" disabled={busy} onChange={e=>{invalidate();setFile(e.target.files?.[0]??null);}} className="mt-1 block w-full min-w-0"/></label>
   <label className="text-sm text-muted">Independent SHA-256<input aria-label="Independent Treasury XML SHA-256" value={pin} maxLength={64} disabled={busy} spellCheck={false} autoComplete="off" onChange={e=>{invalidate();setPin(e.target.value);}} className="mt-1 block w-full rounded border border-white/15 bg-ink-900 p-2 text-mist"/></label>
  </div>
  <label className="mt-3 block text-sm text-muted print:hidden"><input type="checkbox" checked={rights} disabled={busy} onChange={e=>{setRights(e.target.checked);if(!e.target.checked)setReview(null);}}/> I am authorized to review this file privately; no commercial redistribution is implied.</label>
  <div className="mt-3 flex flex-wrap gap-2 print:hidden"><Button disabled={!file||!rights||busy||!/^[a-f0-9]{64}$/.test(pin)} onClick={()=>void open()}>{busy?"Checking XML…":"Review pinned Treasury XML"}</Button><Button variant="ghost" onClick={clear}>Clear Treasury review</Button></div>
  <p className="mt-3 text-sm text-muted" role="status">{review?"Treasury format and file digest checked; origin unverified.":busy?"Validating local XML.":"No Treasury file reviewed."}</p>
  {error&&<p className="mt-2 text-sm text-red-300" role="alert">{error} No result retained.</p>}
  {review&&row&&prior&&<>
   <p className="mt-3 text-sm text-muted">{review.rows.length} observed date labels, {review.rows[0].day} to {review.rows.at(-1)?.day}. Not proof of historical availability or complete calendar coverage. Missing maturities remain missing.</p>
   <div className="mt-3 grid gap-3 sm:grid-cols-2">
    <label className="text-sm text-muted">Curve date<select aria-label="Treasury curve date" className="mt-1 w-full rounded border border-white/15 bg-ink-900 p-2 text-mist" value={selected} onChange={e=>setSelected(Number(e.target.value))}>{review.rows.map((r,i)=><option key={r.day} value={i}>{r.day}</option>)}</select></label>
    <label className="text-sm text-muted">Comparison date<select aria-label="Treasury comparison date" className="mt-1 w-full rounded border border-white/15 bg-ink-900 p-2 text-mist" value={comparison} onChange={e=>setComparison(Number(e.target.value))}>{review.rows.map((r,i)=><option key={r.day} value={i}>{r.day}</option>)}</select></label>
   </div>
   <div className="mt-3 rounded border border-white/10 p-3">
    <p className="text-sm text-mist">10-year minus 2-year: <strong className="num">{bp(tenYearTwoYear(row))}</strong> <span className="text-muted">({row.day})</span></p>
    <p className="text-xs text-muted">Teal: selected · Gold: comparison. Points use logarithmic maturity spacing; missing points are not connected. Exact values are in the table.</p>
    <svg viewBox="0 0 360 140" role="img" aria-label="Selected and comparison nominal Treasury yield points" className="w-full max-h-72">
     {[0,1,2].map(i=><line key={i} x1="24" x2="336" y1={24+42*i} y2={24+42*i} stroke="#354b57" strokeDasharray="3 5"/>)}
     {[prior,row].map((r,i)=>TENORS.map(([k,,m])=>r.ticks[k]===null?null:<circle key={i+k} cx={x(m)} cy={y(r.ticks[k]!)} r={i===0?4:2.75} fill={i===0?"#f5b642":"#2dd4bf"}/>))}
     {[[1,"1m"],[12,"1y"],[120,"10y"],[360,"30y"]].map(([m,label])=><text key={m} x={x(Number(m))} y="132" textAnchor="middle" fontSize="10" fill="#a9bbca">{label}</text>)}
    </svg>
   </div>
   <div className="mt-3 overflow-x-auto" tabIndex={0} aria-label="Treasury yield comparison table">
    <table className="w-full text-left text-sm text-muted"><caption className="mb-2 text-left">Annual nominal par yields and selected minus comparison, in basis points.</caption><thead><tr><th scope="col" className="p-2">Tenor</th><th scope="col" className="p-2">{row.day}</th><th scope="col" className="p-2">{prior.day}</th><th scope="col" className="p-2">Change</th></tr></thead><tbody>{TENORS.map(([k,label])=>{const a=row.ticks[k],b=prior.ticks[k];return <tr key={k} className="border-t border-white/10"><th scope="row" className="p-2">{label}</th><td className="p-2 num">{formatYield(a)}</td><td className="p-2 num">{formatYield(b)}</td><td className="p-2 num">{bp(a===null||b===null?null:a-b)}</td></tr>;})}</tbody></table>
   </div>
   <p className="mt-2 break-all text-xs text-muted">Supplied file SHA-256: {review.sha256} · {review.bytes} bytes. No raw-data export or redistribution by this panel.</p>
  </>}
  <p className="mt-3 text-xs text-muted">Source format: US Department of the Treasury. <a className="underline" target="_blank" rel="noreferrer" href={TREASURY_DOCS}>XML documentation</a> · <a className="underline" target="_blank" rel="noreferrer" href={TREASURY_POLICY}>Site policies</a>. This dated research view is separate from the simulated market tape.</p>
 </Panel>;
}
