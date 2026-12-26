"use client";
import Link from "next/link";
import {useEffect,useRef,useState} from "react";
import {Badge,Button,Panel} from "@/components/Ui";
import {TOUR_STEPS,advanceTour,tourSummary,tourReceipt,type TourRow} from "@/lib/guidedRehearsal";
const words=(x:string)=>x.replace(/_/g," ");
function download(text:string){const url=URL.createObjectURL(new Blob([text],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="quantai-guided-synthetic-rehearsal.json";a.click();window.setTimeout(()=>URL.revokeObjectURL(url),1000);}
export default function DemoTour(){
 const [rows,setRows]=useState<TourRow[]>([]),[busy,setBusy]=useState(false),[error,setError]=useState(""),[status,setStatus]=useState(""),[exporting,setExporting]=useState(false);
 const generation=useRef(0),activeRun=useRef<number|null>(null),activeExport=useRef<number|null>(null),summary=tourSummary(rows),complete=rows.length===TOUR_STEPS.length;
 function invalidateJobs(){generation.current++;activeRun.current=null;activeExport.current=null;}
 function clear(){invalidateJobs();setRows([]);setBusy(false);setExporting(false);setError("");setStatus("");}
 useEffect(()=>{function hide(){invalidateJobs();}function show(e:PageTransitionEvent){if(e.persisted)clear();}window.addEventListener("pagehide",hide);window.addEventListener("pageshow",show);return()=>{window.removeEventListener("pagehide",hide);window.removeEventListener("pageshow",show);invalidateJobs();};},[]);
 async function advance(all:boolean){
  if(busy||complete||activeRun.current!==null)return;
  const job=++generation.current;activeRun.current=job;activeExport.current=null;setExporting(false);setBusy(true);setError("");let next=rows;
  try{
   do{
    if(generation.current!==job)return;
    setStatus("Running "+TOUR_STEPS[next.length].title+" using bundled synthetic evidence.");
    await new Promise(r=>window.setTimeout(r,0));
    if(generation.current!==job)return;
    const result=await advanceTour(next);
    if(generation.current!==job)return;
    next=result;setRows(next);
   }while(all&&next.length<TOUR_STEPS.length);
   setStatus(next.length===TOUR_STEPS.length?"Synthetic rehearsal complete. No customer or commercial evidence clearance.":"Step executed locally. Remaining stages are incomplete.");
  }catch{if(generation.current===job){setError("Synthetic step failed or changed. Prior successful steps remain; the rehearsal is incomplete.");setStatus("");}}
  finally{if(generation.current===job&&activeRun.current===job){activeRun.current=null;setBusy(false);}}
 }
 async function exportReceipt(){if(activeRun.current!==null||activeExport.current!==null)return;const job=generation.current;activeExport.current=job;setExporting(true);setError("");try{const text=await tourReceipt(rows);if(job===generation.current&&activeExport.current===job)download(text);}catch{if(job===generation.current&&activeExport.current===job)setError("Redacted rehearsal export failed.");}finally{if(job===generation.current&&activeExport.current===job){activeExport.current=null;setExporting(false);}}}
 return <main id="guided-rehearsal" className="mx-auto max-w-6xl space-y-5 px-4 py-6 sm:px-6">
 <style jsx global>{`@media print {body:has(#guided-rehearsal){background:white!important;color:#101820!important}body:has(#guided-rehearsal) header.sticky,body:has(#guided-rehearsal) footer{display:none!important}#guided-rehearsal section,#guided-rehearsal article,#guided-rehearsal section div{color:#101820!important;background:white!important;box-shadow:none!important}#guided-rehearsal h1,#guided-rehearsal h2,#guided-rehearsal h3,#guided-rehearsal p,#guided-rehearsal li,#guided-rehearsal span,#guided-rehearsal dt,#guided-rehearsal dd{color:#101820!important}#guided-rehearsal article{break-inside:avoid}}`}</style>
 <header className="space-y-3"><p className="text-xs uppercase tracking-[0.18em] text-risk">QuantAI / global design partner walkthrough</p><h1 className="text-3xl font-semibold text-mist sm:text-4xl">Guided Rehearsal</h1><p className="max-w-3xl text-sm text-muted">Try the product workflows using only bundled generated examples. Each completed step runs a local validation, checks a pinned aggregate receipt or exercises a deliberate negative control. Visiting a route alone does not complete a step.</p><div className="flex flex-wrap gap-2"><Badge tone="teal">Synthetic only</Badge><Badge tone="muted">Offline rehearsal</Badge><Badge tone="amber">Not a customer pilot</Badge></div></header>
 <Panel title="Choose the evidence mode" subtitle="The rehearsal never imports customer or real market data.">
 <div className="grid gap-3 sm:grid-cols-2"><div className="rounded border border-risk/40 p-3"><h3 className="font-semibold text-mist">Generated demo (active)</h3><p className="mt-1 text-sm text-muted">Local synthetic module execution and aggregate review only. The guided path is fixed, not a user file uploader.</p></div><div className="rounded border border-white/10 p-3"><h3 className="font-semibold text-mist">Private source mode (separate tools)</h3><p className="mt-1 text-sm text-muted">Use the route cards to open individual tools deliberately. Only use records you have rights to process. No source access, rights, or deployment is authorized by this rehearsal.</p></div></div>
 <div className="mt-4 flex flex-wrap gap-2 print:hidden"><Button disabled={busy||complete} onClick={()=>void advance(false)}>Run next step</Button><Button disabled={busy||complete} variant="ghost" onClick={()=>void advance(true)}>Run remaining steps</Button><Button variant="ghost" onClick={clear}>Clear / cancel rehearsal</Button></div>
 <div className="mt-4"><label htmlFor="tour-progress" className="text-sm text-muted">{rows.length} of {TOUR_STEPS.length} steps executed · {complete?"synthetic rehearsal complete":"rehearsal incomplete"}</label><progress id="tour-progress" value={rows.length} max={TOUR_STEPS.length} className="mt-2 block h-3 w-full accent-money"/></div>
 <p role="status" aria-live="polite" className="mt-3 text-sm text-muted">{status}</p>{error&&<p role="alert" className="mt-2 text-sm text-red-300">{error}</p>}
 </Panel>
 <Panel title="Route cards and local step outcomes" subtitle="Units are intentionally separate. Reused synthetic fixtures are not independent observations.">
 <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{TOUR_STEPS.map((step,index)=>{const r=rows[index];return <article key={step.id} className="min-w-0 rounded-lg border border-white/10 p-4"><p className="text-xs uppercase tracking-wide text-muted">Step {index+1} · {r?"Executed":index===rows.length?"Next":"Not executed"}</p><h3 className="mt-1 text-lg font-semibold text-mist">{step.title}</h3><p className="mt-2 text-sm text-muted">{step.scope}</p>
 {r?<div className="mt-3 rounded border border-risk/25 p-2"><p className="text-sm text-money">{words(r.outcome)}</p><p className="text-xs text-muted">{words(r.evidence_mode)}</p><p className="mt-2 text-sm text-mist">{r.count} {words(r.unit)}</p>{r.paired!==null&&<p className="text-xs text-muted">Paired support: {r.paired}</p>}</div>:<p className="mt-3 text-xs text-muted">No result yet.</p>}
 <Link href={step.route} prefetch={false} className="mt-3 inline-block rounded border border-white/10 px-3 py-2 text-sm text-money print:hidden">Open {step.title} tool</Link></article>;})}</div>
 </Panel>
 <Panel title="Rehearsal report" subtitle="The JSON and printed summaries retain only statuses and disconnected per-step counts, with no financial metrics or source digests.">
 <p className="text-sm text-money">{words(summary.status)}. {summary.remaining_steps.length?summary.remaining_steps.length+" steps are not executed.":"All registered synthetic checks executed."}</p>
 <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-muted">{summary.limitations.map(x=><li key={x}>{x}</li>)}</ul>
 <div className="mt-3 grid gap-2 sm:grid-cols-2">{Object.keys(summary.authorization).map(x=><p key={x} className="rounded border border-money/25 p-2 text-sm text-money">{words(x)}: not cleared</p>)}</div>
 <div className="mt-4 flex flex-wrap gap-2 print:hidden"><Button disabled={busy||exporting} onClick={()=>void exportReceipt()}>Download redacted rehearsal JSON</Button>{exporting&&<span role="status" className="text-xs text-muted">Preparing local report. Clear or run another step to cancel this pending download.</span>}<Button variant="ghost" disabled={busy} onClick={()=>window.print()}>Print rehearsal summary</Button></div>
 <p className="mt-3 text-xs text-muted">The rehearsal does not fetch resources, upload, persist records, initiate orders, or measure customer value. Selecting a route deliberately navigates to another page and may load its resources. Remaining steps are incomplete after a clear, cancel or navigation. Browser memory is not securely erasable.</p>
 </Panel></main>;
}
