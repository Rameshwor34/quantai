"use client";
import {useRef,useState,type DragEvent} from "react";
import {Badge,Button,Panel} from "@/components/Ui";
import {PORTFOLIO_MAX_BYTES,decimalDisplay,type Rational} from "@/lib/privatePortfolioIntake";
import {STRESS_MAX_BYTES,runStressDemo,validatePrivateStress,redactedStressSummary,redactedStressReceipt,type StressResult,type StressPin} from "@/lib/privatePortfolioStress";
const labels={portfolio:"Portfolio snapshot",scenario:"Scenario declarations"};
const caps={portfolio:PORTFOLIO_MAX_BYTES,scenario:STRESS_MAX_BYTES};
type Kind=keyof typeof labels;
function download(t:string){const url=URL.createObjectURL(new Blob([t],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="quantai-portfolio-stress-private-summary.json";a.click();window.setTimeout(()=>URL.revokeObjectURL(url),1000);}
const words=(s:string)=>s.replace(/_/g," ");
const display=(r:Rational|null,digits:number)=>r===null?"Not available":(r.numerator.startsWith("-")?"-":"")+decimalDisplay({...r,numerator:r.numerator.replace(/^-/,"")},digits,4)+" (exact "+r.numerator+"/"+r.denominator+" minor units)";
const effects=["currency_price_effect_base_minor","instrument_price_overlay_effect_base_minor","cash_fx_effect_base_minor","opening_position_fx_effect_base_minor","price_fx_interaction_base_minor","total_change_base_minor"] as const;
const effectNames=["Currency price","Instrument overlay","Cash FX","Opening position FX","Price × FX interaction","Total change"];
export default function PortfolioStress(){
 const [files,setFiles]=useState<Record<Kind,File|null>>({portfolio:null,scenario:null}),[pinMode,setPinMode]=useState<""|"local_computed"|"supplied">(""),[pins,setPins]=useState({portfolio:"",scenario:""}),[declaration,setDeclaration]=useState(false);
 const [result,setResult]=useState<StressResult|null>(null),[origin,setOrigin]=useState<"generated_demo"|"local_files">("local_files"),[busy,setBusy]=useState(false),[error,setError]=useState(""),[status,setStatus]=useState(""),[reset,setReset]=useState(0),[view,setView]=useState(1);
 const generation=useRef(0);
 const ready=files.portfolio&&files.scenario&&declaration&&pinMode&&(pinMode==="local_computed"||Object.values(pins).every(x=>/^[0-9a-f]{64}$/.test(x)));
 const summary=result?redactedStressSummary(result,origin):null,selected=result?.receipt.scenarios.find(x=>x.scenario_id===view);
 const digits=result?.receipt.baseline.base_minor_digits??0;
 function invalidate(){setResult(null);setError("");setStatus("");setView(1);}
 function clear(){generation.current++;setFiles({portfolio:null,scenario:null});setPins({portfolio:"",scenario:""});setPinMode("");setDeclaration(false);setReset(x=>x+1);setBusy(false);invalidate();}
 function pick(k:Kind,list:FileList|null){if(busy)return;invalidate();if(!list||list.length!==1||!list[0].size||list[0].size>caps[k]){setFiles(prev=>({...prev,[k]:null}));setError("Choose exactly one nonempty bounded JSON file.");return;}setFiles(prev=>({...prev,[k]:list[0]}));}
 function drop(k:Kind,e:DragEvent<HTMLDivElement>){e.preventDefault();pick(k,e.dataTransfer.files);}
 async function run(demo:boolean){
  const job=++generation.current;setBusy(true);invalidate();setStatus("Checking both sources and exact hypothetical arithmetic locally.");
  const bytes:Uint8Array[]=[];
  try{
   let r:StressResult;
   if(demo)r=await runStressDemo();
   else{
    if(!ready)throw Error("Both files, pin mode and explicit declarations required.");
    for(const k of ["portfolio","scenario"] as const){const f=files[k]!,b=new Uint8Array(await f.slice(0,caps[k]+1).arrayBuffer());bytes.push(b);if(b.length!==f.size)throw Error("File changed while reading.");}
    const pin:StressPin=pinMode==="supplied"?{mode:"supplied",...pins}:{mode:"local_computed"};
    r=await validatePrivateStress(bytes[0],bytes[1],pin);
   }
   if(generation.current===job){setResult(r);setOrigin(demo?"generated_demo":"local_files");setView(1);setStatus("Local sensitivity calculation complete. Incomplete baselines withhold all monetary scenarios.");setFiles({portfolio:null,scenario:null});setPins({portfolio:"",scenario:""});setPinMode("");setDeclaration(false);setReset(x=>x+1);}
  }catch(e){if(generation.current===job){setError(e instanceof Error?e.message:"Stress calculation rejected.");setStatus("");}}
  finally{bytes.forEach(b=>b.fill(0));if(generation.current===job)setBusy(false);}
 }
 async function exportSummary(){if(!result)return;const job=generation.current;try{const t=await redactedStressReceipt(result,origin);if(job===generation.current)download(t);}catch{setError("Redacted summary could not be generated.");}}
 const inputClass="mt-1 block w-full min-w-0 rounded border border-white/10 bg-ink-900 p-2 text-mist";
 return <main id="private-portfolio-stress" className="mx-auto max-w-5xl space-y-5 px-4 py-6 sm:px-6">
 <style jsx global>{`@media print {body:has(#private-portfolio-stress){background:white!important;color:#101820!important}body:has(#private-portfolio-stress) header.sticky,body:has(#private-portfolio-stress) footer{display:none!important}#private-portfolio-stress section,#private-portfolio-stress article,#private-portfolio-stress section div{color:#101820!important;background:white!important;box-shadow:none!important}#private-portfolio-stress h1,#private-portfolio-stress h2,#private-portfolio-stress h3,#private-portfolio-stress p,#private-portfolio-stress li,#private-portfolio-stress span,#private-portfolio-stress dd,#private-portfolio-stress dt{color:#101820!important}#private-portfolio-stress article{break-inside:avoid}}`}</style>
 <header className="space-y-2"><p className="text-xs uppercase tracking-[0.18em] text-risk">QuantAI / private sensitivity</p><h1 className="text-3xl font-semibold text-mist sm:text-4xl">Portfolio Stress Lab</h1><p className="text-sm text-muted">Hypothetical local price and FX sensitivity on a fixed, long-only basket. No forecast, liquidity model, probability, realized P&L or market execution.</p><div className="flex flex-wrap gap-2"><Badge tone="teal">Exact rational arithmetic</Badge><Badge tone="muted">Offline files</Badge><Badge tone="amber">Not financial advice</Badge></div></header>
 <div className="print:hidden"><Panel title="1. Choose both private inputs" subtitle="Required: portfolio snapshot and matching scenario schema. No inputs are sent or stored by this page.">
 <div className="grid gap-3 sm:grid-cols-2">{(["portfolio","scenario"] as const).map(k=><div key={k} className="min-w-0 rounded border border-dashed border-risk/40 p-3" onDragOver={e=>e.preventDefault()} onDrop={e=>drop(k,e)}>
 <label className="text-sm text-muted" htmlFor={"stress-"+k}>Choose or drop {labels[k]} JSON</label><input id={"stress-"+k} key={reset} type="file" accept=".json,application/json" disabled={busy} onChange={e=>pick(k,e.target.files)} className="mt-2 block w-full min-w-0 text-sm text-muted"/><p className="mt-2 text-xs text-muted">{files[k]?"File selected":"No file selected"} · max {caps[k]/1024} KiB</p></div>)}</div>
 <label className="mt-4 block text-sm text-muted">File identity mode<select aria-label="File identity mode" className={inputClass} value={pinMode} disabled={busy} onChange={e=>{invalidate();setPinMode(e.target.value as typeof pinMode);setPins({portfolio:"",scenario:""});}}><option value="">Choose pin mode</option><option value="local_computed">Compute both SHA-256 locally (not independent)</option><option value="supplied">Compare both separately obtained SHA-256 pins</option></select></label>
 {pinMode==="supplied"&&<div className="mt-3 grid gap-3 sm:grid-cols-2">{(["portfolio","scenario"] as const).map(k=><label key={k} className="text-sm text-muted">{labels[k]} SHA-256<input aria-label={k+" expected SHA-256"} disabled={busy} className={inputClass} maxLength={64} spellCheck={false} autoComplete="off" value={pins[k]} onChange={e=>{invalidate();setPins(p=>({...p,[k]:e.target.value}));}}/></label>)}</div>}
 <label className="mt-4 block text-sm text-muted"><input type="checkbox" checked={declaration} disabled={busy} onChange={e=>{invalidate();setDeclaration(e.target.checked);}}/> I declare a fixed long-only basket with no liabilities. Shock percentages apply to local prices, currency multiplier then instrument overlay; FX is base-major per local-major, unlisted shocks zero; no route reselection.</label>
 <p className="mt-2 text-xs text-muted">Scenario IDs 1–16, consecutive. Each explicit shock is a string in (-100%, +500%]; only held instruments, positioned currencies and active nonbase FX are admitted.</p>
 <div className="mt-4 flex flex-wrap gap-2"><Button disabled={busy||!ready} onClick={()=>void run(false)}>Run hypothetical stress</Button><Button variant="ghost" disabled={busy||!!files.portfolio||!!files.scenario} onClick={()=>void run(true)}>Run generated example</Button><Button variant="ghost" onClick={clear}>Clear / cancel</Button></div><p role="status" className="mt-3 text-sm text-muted">{status}</p>{error&&<p role="alert" className="mt-2 text-sm text-red-300">{error} No result retained.</p>}
 </Panel></div>
 <Panel title="2. Privacy-reduced stress summary" subtitle="The printable/exported summary omits private financial amounts, currency codes, input hashes and instrument identifiers.">
 {!summary?<p className="text-sm text-muted">No completed stress calculation.</p>:<>
 <p className="text-sm text-money">{origin==="generated_demo"?"Generated example only; fixture pins are bundled.":summary.pin_status==="supplied_pins_match"?"Both declared SHA-256 pins match; independence unverified.":"Pins computed locally; not independent attestation."}</p>
 <p className="mt-2 text-sm text-muted">Baseline: {summary.baseline.nav_complete?"complete as-of arithmetic":"unavailable — all monetary results withheld"}. Positions: {summary.baseline.position_count}; active currencies: {summary.baseline.active_currency_count}; missing marks: {summary.baseline.absent_mark_count}; stale marks: {summary.baseline.stale_mark_count}; missing FX paths: {summary.baseline.active_missing_fx_currency_count}.</p>
 <div className="mt-3 grid gap-3 sm:grid-cols-3">{summary.scenarios.map(r=><article key={r.ordinal} className="rounded border border-white/10 p-3"><h3 className="font-semibold text-mist">Scenario {r.ordinal}</h3><p className="mt-1 text-sm text-money">{words(r.status)}</p><p className="text-sm text-muted">Currency / instrument / FX shock counts: {r.currency_price_shock_count} / {r.instrument_price_shock_count} / {r.fx_shock_count}</p></article>)}</div>
 <ul className="mt-3 list-disc pl-5 text-sm text-muted">{summary.limitations.map(x=><li key={x}>{x}</li>)}</ul>
 <p className="mt-2 text-sm text-money">No market forecast, trading, valuation certification, financial recommendation, redistribution or release clearance.</p>
 <div className="mt-4 flex flex-wrap gap-2 print:hidden"><Button onClick={()=>void exportSummary()}>Download redacted JSON</Button><Button variant="ghost" onClick={()=>window.print()}>Print redacted summary</Button></div></>}
 </Panel>
 {result&&selected&&<div className="print:hidden"><Panel title="3. Private exact scenario attribution" subtitle="This detailed local view is not included in the redacted print or JSON. Figures are in the declared base currency, with exact rational minor-unit amounts.">
 <label className="block text-sm text-muted">Selected scenario<select aria-label="Selected scenario" className={inputClass} value={view} onChange={e=>setView(Number(e.target.value))}>{result.receipt.scenarios.map(x=><option value={x.scenario_id} key={x.scenario_id}>Scenario {x.scenario_id}</option>)}</select></label>
 <div className="mt-3 grid gap-3 sm:grid-cols-3">{[["Baseline NAV",selected.baseline_nav_base_minor],["Stressed NAV",selected.stressed_nav_base_minor],["Total change",selected.total_change_base_minor]].map(([name,value])=><div key={name as string} className="min-w-0 rounded border border-white/10 p-3"><p className="text-xs text-muted">{name as string}</p><p className="break-all text-sm text-mist">{display(value as Rational|null,digits)}</p></div>)}</div>
 <p className="mt-2 text-sm text-muted">Base denomination: {result.receipt.baseline.base_currency}. Currency-only predecessor and overlay reconcile exactly in browser when complete; native execution is separate.</p>
 <div className="mt-3 overflow-x-auto" tabIndex={0} aria-label="Scrollable exact currency attribution table">
 <table className="w-full min-w-[960px] text-left text-xs text-muted"><caption className="mb-2 text-left text-sm text-mist">Exact currency contribution by scenario</caption><thead><tr><th scope="col">Currency</th>{effectNames.map(x=><th className="p-2" scope="col" key={x}>{x}</th>)}</tr></thead><tbody>{selected.currency_contributions.map(r=><tr key={r.currency} className="border-t border-white/10"><th scope="row" className="p-2">{r.currency}</th>{effects.map(k=><td className="break-all p-2" key={k}>{display(r[k],digits)}</td>)}</tr>)}</tbody></table></div>
 </Panel></div>}
 <p className="text-xs text-muted">Clear or leave the page to discard private local state. Browser memory is not a secure erasure guarantee. Even redacted scenario counts may disclose project information.</p></main>;
}
