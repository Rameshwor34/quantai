"use client";
import {useState,useRef,type DragEvent} from "react";
import {Badge,Button,Panel} from "@/components/Ui";
import {REVIEW_PORTFOLIO_CAP,REVIEW_STRESS_CAP,SOURCE_CLASSES,DIRECTION_FIELDS,demoReview,reviewPinnedStress,nativeReviewJson,type SourceClass,type ReviewResult} from "@/lib/privateStressReview";
type Kind="portfolio"|"stress";
const labels={portfolio:"Native valuation receipt",stress:"Native stress receipt"},caps={portfolio:REVIEW_PORTFOLIO_CAP,stress:REVIEW_STRESS_CAP};
const directionLabels=["Currency price","Instrument overlay","Cash FX","Opening position FX","Price × FX interaction","Total change"];
const word=(s:string)=>s.replace(/_/g," ");
function download(text:string){const url=URL.createObjectURL(new Blob([text],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="quantai-private-stress-review.json";a.click();window.setTimeout(()=>URL.revokeObjectURL(url),1000);}
export default function ReviewPage(){
 const [files,setFiles]=useState<Record<Kind,File|null>>({portfolio:null,stress:null}),[pins,setPins]=useState({portfolio:"",stress:""}),[classes,setClasses]=useState<Record<Kind,SourceClass|"">>({portfolio:"",stress:""}),[result,setResult]=useState<ReviewResult|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState(""),[status,setStatus]=useState(""),[reset,setReset]=useState(0),[demo,setDemo]=useState(false);
 const generation=useRef(0),ready=files.portfolio&&files.stress&&Object.values(pins).every(x=>/^[0-9a-f]{64}$/.test(x))&&classes.portfolio&&classes.stress;
 function invalidate(){setResult(null);setError("");setStatus("");}
 function clear(){generation.current++;setFiles({portfolio:null,stress:null});setPins({portfolio:"",stress:""});setClasses({portfolio:"",stress:""});setReset(x=>x+1);setBusy(false);invalidate();}
 function pick(k:Kind,list:FileList|null){if(busy)return;invalidate();if(!list||list.length!==1||!list[0].size||list[0].size>caps[k]){setFiles(p=>({...p,[k]:null}));setError("Choose exactly one nonempty native receipt within browser bounds.");return;}setFiles(p=>({...p,[k]:list[0]}));}
 function drop(k:Kind,e:DragEvent<HTMLDivElement>){e.preventDefault();pick(k,e.dataTransfer.files);}
 async function run(generated:boolean){
  const job=++generation.current;setBusy(true);invalidate();setStatus("Checking pinned native receipt identities and visible aggregate arithmetic.");
  const sources:Uint8Array[]=[];
  try{
   let r:ReviewResult;
   if(generated)r=await demoReview();else{
    if(!ready)throw Error("Both files, separately supplied pins and source classes are required.");
    for(const k of ["portfolio","stress"] as const){const f=files[k]!,bytes=new Uint8Array(await f.slice(0,caps[k]+1).arrayBuffer());sources.push(bytes);if(bytes.length!==f.size)throw Error("Receipt changed while reading.");}
    r=await reviewPinnedStress(sources[0],sources[1],{portfolioPin:pins.portfolio,stressPin:pins.stress,portfolioClass:classes.portfolio as SourceClass,scenarioClass:classes.stress as SourceClass});
   }
   if(generation.current===job){setResult(r);setDemo(generated);setStatus("Source-free paired aggregate review complete. No original inputs recomputed.");setFiles({portfolio:null,stress:null});setPins({portfolio:"",stress:""});setClasses({portfolio:"",stress:""});setReset(x=>x+1);}
  }catch(e){if(generation.current===job){setError(e instanceof Error?e.message:"Review rejected.");setStatus("");}}
  finally{sources.forEach(b=>b.fill(0));if(generation.current===job)setBusy(false);}
 }
 const inputClass="mt-1 block w-full min-w-0 rounded border border-white/10 bg-ink-900 p-2 text-mist";
 return <main id="private-stress-review" className="mx-auto max-w-5xl space-y-5 px-4 py-6 sm:px-6">
 <style jsx global>{`@media print {body:has(#private-stress-review){background:white!important;color:#101820!important}body:has(#private-stress-review) header.sticky,body:has(#private-stress-review) footer{display:none!important}#private-stress-review section,#private-stress-review article,#private-stress-review section div{color:#101820!important;background:white!important;box-shadow:none!important}#private-stress-review h1,#private-stress-review h2,#private-stress-review h3,#private-stress-review p,#private-stress-review li,#private-stress-review span,#private-stress-review td,#private-stress-review th{color:#101820!important}#private-stress-review table{min-width:0!important;width:100%!important;font-size:9pt!important}#private-stress-review div[tabindex]{overflow:visible!important}#private-stress-review tr{break-inside:avoid}}`}</style>
 <header className="space-y-2"><p className="text-xs uppercase tracking-[0.18em] text-risk">QuantAI / private source-free review</p><h1 className="text-3xl font-semibold text-mist sm:text-4xl">Stress Evidence Review</h1><p className="text-sm text-muted">Pair native valuation and stress aggregate receipts. Check source identity commitments and visible rational arithmetic, not original holdings, marks, quotes or instrument shocks. This is separate from the stress calculator.</p><div className="flex flex-wrap gap-2"><Badge tone="teal">Pinned aggregate checks</Badge><Badge tone="muted">No source replay</Badge><Badge tone="amber">No clearances</Badge></div></header>
 <div className="print:hidden"><Panel title="Import separately pinned native receipts" subtitle="Only native canonical receipt JSON is admitted. Supply SHA-256 pins obtained separately, not raw portfolio or scenario files. Browser valuation cap is conservatively below 128 KiB; stress cap 1 MiB.">
 <div className="grid gap-3 sm:grid-cols-2">{(["portfolio","stress"] as const).map(k=><div key={k} className="min-w-0 space-y-3 rounded border border-white/10 p-3">
 <div className="rounded border border-dashed border-risk/40 p-3" onDragOver={e=>e.preventDefault()} onDrop={e=>drop(k,e)}><label className="block text-sm text-muted" htmlFor={"review-"+k}>Choose or drop {labels[k]}</label><input id={"review-"+k} key={reset} disabled={busy} type="file" accept=".json,application/json" onChange={e=>pick(k,e.target.files)} className="mt-2 block w-full min-w-0 text-sm text-muted"/><p className="mt-2 text-xs text-muted">{files[k]?"Receipt selected":"No receipt selected"}</p></div>
 <label className="block text-sm text-muted">{labels[k]} expected SHA-256<input aria-label={k+" expected SHA-256"} className={inputClass} maxLength={64} autoComplete="off" spellCheck={false} disabled={busy} value={pins[k]} onChange={e=>{invalidate();setPins(p=>({...p,[k]:e.target.value}));}}/></label>
 <label className="block text-sm text-muted">{k==="portfolio"?"Portfolio source class":"Scenario source class"}<select aria-label={k+" source class"} className={inputClass} disabled={busy} value={classes[k]} onChange={e=>{invalidate();setClasses(p=>({...p,[k]:e.target.value as SourceClass|""}));}}><option value="">Choose declared class</option>{SOURCE_CLASSES.map(x=><option key={x} value={x}>{x}</option>)}</select></label>
 </div>)}</div>
 <p className="mt-3 text-sm text-muted">Source classes are self-reported routing labels. A matching pin does not establish independence, data authenticity, rights or authority to share. Consistently forged and re-sealed receipts with new pins may pass.</p>
 <div className="mt-4 flex flex-wrap gap-2"><Button disabled={busy||!ready} onClick={()=>void run(false)}>Review paired receipts</Button><Button variant="ghost" disabled={busy||!!files.portfolio||!!files.stress} onClick={()=>void run(true)}>Review generated pair</Button><Button variant="ghost" onClick={clear}>Clear / cancel</Button></div>
 <p role="status" className="mt-3 text-sm text-muted">{status}</p>{error&&<p role="alert" className="mt-2 text-sm text-red-300">{error} No review retained.</p>}
 </Panel></div>
 <Panel title="Redacted aggregate-only review" subtitle="Display and print omit input dates, holdings, currencies, private monetary values and digest commitments.">
 {!result?<p className="text-sm text-muted">No admitted paired review.</p>:<>
 <p className="text-sm text-money">{demo?"Synthetic generated receipt pair matched independently computed native fixture pins.":"Both supplied receipt pins match; independence not verified."}</p><p className="mt-2 text-sm text-muted">Original sources recomputed: no. Visible aggregate checks only. Baseline: {word(result.baseline.status)}.</p>
 <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3">{Object.entries(result.baseline).filter(([k])=>k!=="status").map(([k,n])=><div key={k} className="rounded border border-white/10 p-2"><p className="text-xs text-muted">{word(k)}</p><p className="num text-lg text-mist">{n}</p></div>)}</div>
 <div className="mt-4 overflow-x-auto" tabIndex={0} aria-label="Scrollable redacted scenario attribution">
 <table className="min-w-[960px] w-full text-left text-xs text-muted"><caption className="mb-2 text-left text-sm font-semibold text-mist">Scenario directions (not amounts or forecasts)</caption><thead><tr>{["Case","Status","Currency shocks","Overlays","FX shocks",...directionLabels].map(x=><th key={x} scope="col" className="p-2">{x}</th>)}</tr></thead><tbody>{result.scenario_reviews.map(r=><tr key={r.ordinal} className="border-t border-white/10"><th scope="row" className="p-2">{r.ordinal}</th><td className="p-2">{word(r.status)}</td><td className="p-2">{r.currency_price_shock_count}</td><td className="p-2">{r.instrument_price_overlay_count}</td><td className="p-2">{r.fx_shock_count}</td>{DIRECTION_FIELDS.map(k=><td className="p-2" key={k}>{r.attribution_directions[k]}</td>)}</tr>)}</tbody></table></div>
 <p className="mt-3 text-sm text-muted">Declared portfolio: {result.declared_lineage.portfolio.declared_source_class}; scenarios: {result.declared_lineage.scenarios.declared_source_class}. Actual source rights unverified.</p>
 <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-muted">{result.limitations.map(x=><li key={x}>{x}</li>)}</ul>
 <div className="mt-3 grid gap-2 sm:grid-cols-2">{Object.keys(result.authorization).map(x=><p key={x} className="rounded border border-money/25 p-2 text-sm text-money">{word(x)}: not cleared</p>)}</div>
 <div className="mt-4 flex flex-wrap gap-2 print:hidden"><Button onClick={()=>download(nativeReviewJson(result))}>Download native-compatible review JSON</Button><Button variant="ghost" onClick={()=>window.print()}>Print redacted review</Button></div>
 <p className="mt-2 text-xs text-muted">JSON retains receipt/source byte identities, digest commitments, declared classes and counts for deterministic native compatibility. Print excludes those commitments. Keep the JSON private unless sharing deliberately.</p>
 </>}
 </Panel><p className="text-xs text-muted">Clearing or leaving discards state; browser memory is not securely erasable. No uploads or persistent storage writes by this review workflow. No actual orders or financial recommendations.</p></main>;
}
