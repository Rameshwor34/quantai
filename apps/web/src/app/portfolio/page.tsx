"use client";

import { useRef, useState, type DragEvent } from "react";
import { Badge, Button, Panel } from "@/components/Ui";
import {
 decimalDisplay,demoPortfolioBytes,PORTFOLIO_DEMO_PIN,PORTFOLIO_MAX_BYTES,portfolioBrowserReceipt,validatePortfolioJson,weightBar,
 type PortfolioBody,type Rational
} from "@/lib/privatePortfolioIntake";

function exact(v:Rational|null):string {return v===null?"N/A":v.denominator==="1"?v.numerator:v.numerator+"/"+v.denominator;}
function pct(v:Rational|null):string {
 if(v===null)return "N/A";
 return decimalDisplay({numerator:(BigInt(v.numerator)*100n).toString(),denominator:v.denominator},0,2)+"%";
}
function display(v:Rational|null,code:string,digits:number):string{
 return v===null?"N/A":code+" "+decimalDisplay(v,digits,Math.max(digits,2));
}
function download(text:string) {
 const url=URL.createObjectURL(new Blob([text],{type:"application/json"})),a=document.createElement("a");
 a.href=url;a.download="quantai-private-portfolio-browser.json";a.click();window.setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function Money({label,value,base,digits}:{label:string;value:Rational|null;base:string;digits:number}){
 return <div className="min-w-0 rounded-lg border border-white/10 bg-ink-900/70 p-3"><p className="text-xs text-muted">{label}</p>
  <p className="num mt-1 break-all text-lg font-semibold text-mist">{display(value,base,digits)}</p>
  <p className="num mt-1 break-all text-xs text-muted">Exact {exact(value)} {base} minor units{value&&value.denominator!=="1"?" (fractional)":""}</p>
 </div>;
}
function Report({body,receipt,demo}:{body:PortfolioBody;receipt:string;demo:boolean}){
 const {coverage:c,complete_portfolio:p,declarations:d,currency_exposures:rows}=body;
 const baseDigits=rows.find(x=>x.currency===d.base_currency)!.minor_digits;
 return <div id="portfolio-report" className="space-y-5">
  <Panel title="Declared fixed-basket snapshot" subtitle={demo?"Generated portfolio only; not actual customer or market data.":"User-declared balances, prices, currency metadata and clocks; not independently verified."}
   right={<Badge tone={p.nav_complete?"teal":"amber"}>{p.nav_complete?"Complete arithmetic":"Incomplete NAV"}</Badge>}>
   <dl className="grid gap-3 sm:grid-cols-2 text-sm text-muted">
    <div><dt>Valuation and holdings UTC</dt><dd className="num break-all text-mist">{d.valuation_at}</dd></div>
    <div><dt>Base and fixed anchor</dt><dd className="text-mist">{d.base_currency} / {d.anchor_currency}</dd></div>
    <div><dt>Maximum mark age</dt><dd className="num text-mist">{d.max_mark_age_seconds} seconds</dd></div>
    <div><dt>Maximum FX age</dt><dd className="num text-mist">{d.max_fx_age_seconds} seconds</dd></div>
   </dl>
   <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
    {[
     ["Declared currencies",c.currency_count],["Active currencies",c.active_currency_count],["Positions",c.position_count],["Fresh marks",c.fresh_mark_count],
     ["Absent marks",c.absent_mark_count],["Stale marks",c.stale_mark_count],["FX quotes",c.fx_quote_count],["Stale FX",c.stale_fx_quote_count],
     ["Active missing FX",c.active_missing_fx_currency_count]
    ].map(([label,value])=><div key={String(label)} className="rounded-lg border border-white/10 p-3"><p className="text-xs text-muted">{label}</p><p className="num mt-1 text-lg text-mist">{value}</p></div>)}
   </div>
   <p className="mt-3 text-xs text-muted">Fixed long-only holdings with no liabilities. Declared currency minor digits are not independently ISO-verified; no updates or live market data are fetched.</p>
  </Panel>
  <Panel title="Whole-portfolio valuation" subtitle="Exact base minor units; major-unit display is rounded for readability.">
   {!p.nav_complete&&<p role="status" className="mb-3 rounded-lg border border-money/40 bg-money/10 p-3 text-sm text-money">Whole-portfolio NAV withheld. Missing or stale active marks or FX prevent a complete valuation. All portfolio weights, cash/position split and concentration are undefined; complete unaffected currencies are not promoted to total NAV.</p>}
   <div className="grid gap-3 sm:grid-cols-3"><Money label="Whole NAV" value={p.nav_base_minor} base={d.base_currency} digits={baseDigits}/><Money label="Cash value" value={p.cash_base_minor} base={d.base_currency} digits={baseDigits}/><Money label="Position value" value={p.position_base_minor} base={d.base_currency} digits={baseDigits}/></div>
   <div className="mt-3 grid gap-3 sm:grid-cols-2">
    <div className="min-w-0 rounded border border-white/10 p-3"><p className="text-xs text-muted">Nonbase currency denomination</p><p className="num text-lg text-mist">{pct(p.nonbase_currency_value_fraction)}</p><p className="num break-all text-xs text-muted">Exact {exact(p.nonbase_currency_value_fraction)}</p></div>
    <div className="min-w-0 rounded border border-white/10 p-3"><p className="text-xs text-muted">Currency denomination HHI</p><p className="num text-lg text-mist">{decimalDisplay(p.currency_value_hhi,0,5)}</p><p className="num break-all text-xs text-muted">Exact {exact(p.currency_value_hhi)}</p></div>
   </div>
   {p.nav_complete&&<div className="mt-4 space-y-3" role="img" aria-label="Currency denomination value shares on complete snapshot; exact weights listed in the table">
    {rows.map(r=><div key={r.currency} className="grid grid-cols-[3rem_minmax(0,1fr)_5rem] items-center gap-2 text-sm"><span>{r.currency}</span><div className="h-4 rounded bg-white/[0.06]"><div className="h-full rounded bg-risk" style={{width:weightBar(r.complete_portfolio_weight)+"%"}}/></div><span className="num text-right">{pct(r.complete_portfolio_weight)}</span></div>)}
   </div>}
   <p className="mt-3 text-xs text-muted">Denomination weights and concentration are not economic FX exposure, VaR, liquidity, expected future return or a recommendation. Chart bars truncate to basis points; exact rational weights are authoritative.</p>
  </Panel>
  <Panel title="Per-currency evidence table" subtitle="Unrounded exact local and base minor units; missing values are explicit rather than zero.">
   <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Scrollable currency valuation table">
    <table className="data" aria-label="Exact currency exposures"><thead><tr><th>Currency / precision</th><th>State</th><th className="num">Positions</th><th className="num">Absent / stale marks</th><th className="num">Cash local</th><th className="num">Positions local</th><th className="num">Value base</th><th className="num">Weight exact</th><th>FX route</th><th>Reciprocal</th><th>Anchor disagrees</th></tr></thead>
     <tbody>{rows.map(r=><tr key={r.currency}><td>{r.currency} / {r.minor_digits}</td><td>{r.active?"Active":"Inactive"}</td><td className="num">{r.position_count}</td><td className="num">{r.absent_mark_count} / {r.stale_mark_count}</td>
      <td className="num">{exact(r.cash_local_minor)}</td><td className="num">{exact(r.position_local_minor)}</td><td className="num">{exact(r.native_currency_nav_base_minor)}</td><td className="num">{exact(r.complete_portfolio_weight)}</td><td>{r.fx_route}</td><td>{r.fx_uses_reciprocal?"Yes":"No"}</td><td>{r.fx_anchor_alternate_disagrees===null?"N/A":r.fx_anchor_alternate_disagrees?"Yes":"No"}</td></tr>)}</tbody>
    </table>
   </div>
   <p className="mt-2 text-xs text-muted">Fresh direct (or its reciprocal) preferred; only the declared two-edge anchor may be used otherwise. Direct/anchor disagreement is documented; it is not evidence of arbitrage. A missing FX path or stale mark does not imply a zero-valued holding.</p>
  </Panel>
  <Panel title="Limitations and private aggregate receipt" subtitle="Digest binds supplied bytes, not authenticity, rights, ownership or accurate valuation.">
   <p className="num break-all text-xs text-muted">Input SHA-256: {body.input.sha256}</p>
   <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-muted">{Object.values(body.limitations).map(v=><li key={v}>{v}</li>)}</ul>
   <div className="mt-3 flex flex-wrap gap-2 print:hidden"><Button onClick={()=>download(receipt)}>Download private aggregate JSON</Button><Button variant="ghost" onClick={()=>window.print()}>Print report</Button></div>
   <p className="mt-3 text-xs text-muted">No raw instruments, quantities, prices, FX quote factors or filenames are exported. Exact aggregate balances and values may themselves be financially sensitive; review before sharing. Browser envelope is distinct from the native CLI receipt.</p>
  </Panel>
 </div>;
}
export default function PortfolioIntakePage(){
 const [result,setResult]=useState<{body:PortfolioBody;receipt:string;demo:boolean}|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState(""),[status,setStatus]=useState("");
 const generation=useRef(0),picker=useRef<HTMLInputElement>(null);
 function clear(){generation.current++;setResult(null);setBusy(false);setError("");setStatus("");if(picker.current)picker.current.value="";}
 async function calculate(source:()=>Promise<Uint8Array>,demo:boolean){
  const job=++generation.current;setResult(null);setBusy(true);setError("");setStatus("Reading and reconciling exact local amounts…");
  let bytes:Uint8Array|undefined;
  try{
   await new Promise(resolve=>window.setTimeout(resolve,0));bytes=await source();if(generation.current!==job)return;
   const body=await validatePortfolioJson(bytes);
   if(demo&&body.input.sha256!==PORTFOLIO_DEMO_PIN)throw Error("Generated fixture digest mismatch.");
   const receipt=await portfolioBrowserReceipt(body);
   if(generation.current===job){setResult({body,receipt,demo});setStatus("Local descriptive snapshot ready.");}
  }catch(e){if(generation.current===job){setError(e instanceof Error?e.message:"Unable to read local JSON.");setStatus("");}}
  finally{bytes?.fill(0);if(generation.current===job){setBusy(false);if(picker.current)picker.current.value="";}}
 }
 function choose(files:FileList|null){
  if(!files||files.length!==1){clear();setError("Select exactly one local portfolio JSON.");return;}
  const f=files[0];if(!f.size||f.size>PORTFOLIO_MAX_BYTES){clear();setError("JSON must be nonempty and at most 512 KiB.");return;}
  void calculate(async()=>{const data=new Uint8Array(await f.slice(0,PORTFOLIO_MAX_BYTES+1).arrayBuffer());if(data.length!==f.size)throw Error("File changed while reading.");return data;},false);
 }
 function drop(e:DragEvent<HTMLDivElement>){e.preventDefault();if(!busy)choose(e.dataTransfer.files);}
 return <main id="portfolio-intake" className="mx-auto max-w-5xl space-y-5 px-4 py-6 sm:px-6">
  <style jsx global>{`@media print {
 body:has(#portfolio-intake){background:white!important;color:#101820!important}
 body:has(#portfolio-intake) header.sticky,body:has(#portfolio-intake) footer{display:none!important}
 #portfolio-intake section,#portfolio-intake section div{box-shadow:none!important;color:#101820!important}
 #portfolio-intake section{background:white!important;border:1px solid #aaa!important}
 #portfolio-intake h1,#portfolio-intake h2,#portfolio-intake p,#portfolio-intake td,#portfolio-intake th,#portfolio-intake li,#portfolio-intake span,#portfolio-intake dt,#portfolio-intake dd{color:#101820!important}
 #portfolio-intake .overflow-x-auto{overflow:visible!important}
 #portfolio-intake table.data td,#portfolio-intake table.data th{white-space:normal;overflow-wrap:anywhere;font-size:8px}
}`}</style>
  <header className="space-y-2"><p className="text-[11px] font-medium uppercase tracking-[0.18em] text-risk">QuantAI / private multicurrency snapshot</p><h1 className="text-3xl font-semibold tracking-tight text-mist sm:text-4xl">Validate portfolio</h1>
   <p className="max-w-3xl text-sm leading-relaxed text-muted">Bring a fixed, long-only holdings snapshot with declared local currency precision, lot sizes and timestamped marks/FX. Reconcile exact amounts in your browser without accounts or market access.</p>
   <div className="flex flex-wrap gap-2"><Badge tone="teal">Exact rational arithmetic</Badge><Badge tone="muted">Local-only input</Badge><Badge tone="amber">No financial advice</Badge></div>
  </header>
  <div className="print:hidden"><Panel title="Bring a local fixed-basket JSON" subtitle="Required schema and declared clocks live inside the file. Do not include account numbers, passwords, customer identifiers or secrets.">
   <div className="min-w-0 rounded-xl border border-dashed border-risk/40 bg-risk/5 p-4" onDragOver={e=>e.preventDefault()} onDrop={drop}>
    <label htmlFor="portfolio-json" className="block text-sm font-semibold text-mist">Choose or drop one local JSON file</label>
    <input id="portfolio-json" ref={picker} type="file" accept=".json,application/json" disabled={busy} onChange={e=>choose(e.target.files)}
     className="mt-2 block w-full min-w-0 text-sm text-muted file:mr-2 file:rounded file:border-0 file:bg-risk/20 file:px-2 file:py-1 file:text-risk disabled:opacity-50"/>
    <p className="mt-2 text-xs text-muted">512 KiB maximum; 2–16 declared currencies, up to 64 positions and 120 distinct FX pairs. No upload or persistent storage. Clearing or leaving this page discards the report; JavaScript memory is not a secure erasure guarantee.</p>
   </div>
   <div className="mt-4 flex flex-wrap gap-2"><Button onClick={()=>void calculate(async()=>demoPortfolioBytes(),true)} disabled={busy}>Try generated demo</Button><Button variant="ghost" onClick={clear}>Clear / cancel</Button></div>
   <details className="mt-4 rounded-lg border border-white/10 p-3"><summary className="cursor-pointer text-sm text-mist">Required schema and unit conventions</summary>
    <p className="mt-2 text-sm text-muted">Schema quantai-private-portfolio-intake-v1; mode offline-valuation; holding_basis fixed_long_only_no_liabilities. Required root fields: base_currency, anchor_currency, valuation_at, holdings_at, max_mark_age_seconds, max_fx_age_seconds, currencies, cash, positions, fx_quotes. Both timestamps must match exactly (UTC seconds). Each cash amount, quantity, lot size, price and FX rate is a bounded plain decimal string, not a JSON number. Exact required fields and currencies only; duplicate keys or balances/positions/FX pairs rejected.</p>
    <p className="mt-2 text-sm text-muted">Currency declarations: code and minor_digits. Cash: currency, amount_major. Positions: instrument, currency, quantity_units, units_per_lot, quote_basis (major_per_unit or major_per_lot), mark. Mark is null if absent; otherwise currency, price_major, price_basis, event_at, observed_at. FX: from_currency, to_currency, to_major_per_from_major, event_at, observed_at. Event ≤ observed ≤ valuation. Freshness bound uses event age. Every position quantity must form an exact integer number of lots; per-lot price and cash must map exactly to declared minor units.</p>
   </details>
   <p role="status" aria-live="polite" className="mt-3 min-h-5 text-sm text-muted">{status}</p>
   {error&&<p role="alert" className="mt-2 rounded border border-alert/50 bg-alert/10 p-3 text-sm text-red-300">{error} No report retained.</p>}
  </Panel></div>
  {result&&<Report {...result}/>}
 </main>;
}
