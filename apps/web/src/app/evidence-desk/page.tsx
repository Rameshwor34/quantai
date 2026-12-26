"use client";

import { useRef, useState, type DragEvent } from "react";
import { Badge, Button, Panel } from "@/components/Ui";
import {admitDeskReceipt,appendDeskReceipt,demoDeskReceipts,DESK_KINDS,DESK_MAX_BYTES,DESK_MAX_ITEMS,deskSummary,deskSummaryReceipt,
 type DeskEvidence,type DeskKind} from "@/lib/privateEvidenceDesk";

const NAMES:Record<DeskKind,string>={strategy:"Strategy returns",forecast:"Binary forecasts",portfolio:"Fixed-basket valuation",paper:"Pinned paper fixture"};
function words(v:string){return v.replace(/_/g," ");}
function save(text:string){
 const url=URL.createObjectURL(new Blob([text],{type:"application/json"})),a=document.createElement("a");
 a.href=url;a.download="quantai-private-evidence-desk-summary.json";a.click();window.setTimeout(()=>URL.revokeObjectURL(url),1000);
}
export default function EvidenceDeskPage(){
 const [items,setItems]=useState<DeskEvidence[]>([]),[kind,setKind]=useState<DeskKind|"">(""),[expected,setExpected]=useState("");
 const [busy,setBusy]=useState(false),[error,setError]=useState(""),[status,setStatus]=useState("");
 const generation=useRef(0),picker=useRef<HTMLInputElement>(null);
 const summary=deskSummary(items),eligible=kind!==""&&/^[0-9a-f]{64}$/.test(expected)&&expected.length===64&&items.length<DESK_MAX_ITEMS&&!busy;
 function resetInput(){setExpected("");if(picker.current)picker.current.value="";}
 function clear(){generation.current++;setItems([]);setKind("");setBusy(false);setError("");setStatus("");resetInput();}
 function remove(index:number){generation.current++;setItems(prev=>prev.filter((_,i)=>i!==index));setBusy(false);resetInput();setError("");setStatus("Receipt removed.");}
 async function importFile(file:File,k:DeskKind,expectedPin:string){
  const job=++generation.current;setBusy(true);setError("");setStatus("Checking declared family, file SHA-256, canonical body and bounded reconciliation…");
  let bytes:Uint8Array|undefined;
  try{
   const cap=k==="strategy"?64*1024:DESK_MAX_BYTES;
   if(!file.size||file.size>cap)throw Error("Receipt is empty or exceeds family byte bound.");
   bytes=new Uint8Array(await file.slice(0,cap+1).arrayBuffer());
   if(bytes.length!==file.size)throw Error("File changed while reading.");
   const row=await admitDeskReceipt(bytes,k,expectedPin);
   if(generation.current!==job)return;
   const next=appendDeskReceipt(items,row);setItems(next);setStatus("Aggregate receipt admitted. No source replay.");
  }catch(e){if(generation.current===job){setError(e instanceof Error?e.message:"Could not admit receipt.");setStatus("");}}
  finally{bytes?.fill(0);if(generation.current===job){setBusy(false);resetInput();}}
 }
 function choose(files:FileList|null){
  if(!eligible||!kind||!files||files.length!==1){setError("Select one family, supply the expected lowercase SHA-256, and choose exactly one aggregate receipt.");resetInput();return;}
  void importFile(files[0],kind,expected);
 }
 function drop(e:DragEvent<HTMLDivElement>){e.preventDefault();if(!busy)choose(e.dataTransfer.files);}
 async function demo(){
  if(items.length)return;
  const job=++generation.current;setBusy(true);setError("");setStatus("Generating four local synthetic aggregate examples…");resetInput();
  try{
   await new Promise(resolve=>window.setTimeout(resolve,0));const rows=await demoDeskReceipts();
   if(generation.current===job){setItems(rows);setStatus("Four generated examples admitted; local demo pins are not independent attestation.");}
  }catch(e){if(generation.current===job){setError(e instanceof Error?e.message:"Generated examples unavailable.");setStatus("");}}
  finally{if(generation.current===job)setBusy(false);}
 }
 async function exportSummary(){
  const job=++generation.current;setBusy(true);setError("");
  try{const output=await deskSummaryReceipt(items);if(generation.current===job)save(output);}
  catch(e){if(generation.current===job)setError(e instanceof Error?e.message:"Unable to create summary.");}
  finally{if(generation.current===job)setBusy(false);}
 }
 return <main id="private-evidence-desk" className="mx-auto max-w-5xl space-y-5 px-4 py-6 sm:px-6">
  <style jsx global>{`@media print {
 body:has(#private-evidence-desk){background:white!important;color:#101820!important}
 body:has(#private-evidence-desk) header.sticky,body:has(#private-evidence-desk) footer{display:none!important}
 #private-evidence-desk section,#private-evidence-desk section div,#private-evidence-desk article{box-shadow:none!important;color:#101820!important}
 #private-evidence-desk section{background:white!important;border:1px solid #aaa!important}
 #private-evidence-desk h1,#private-evidence-desk h2,#private-evidence-desk h3,#private-evidence-desk p,#private-evidence-desk li,#private-evidence-desk dt,#private-evidence-desk dd,#private-evidence-desk span{color:#101820!important}
 #private-evidence-desk article{break-inside:avoid}
}`}</style>
  <header className="space-y-2"><p className="text-[11px] font-medium uppercase tracking-[0.18em] text-risk">QuantAI / private aggregate receipt review</p>
   <h1 className="text-3xl font-semibold tracking-tight text-mist sm:text-4xl">Evidence Desk</h1>
   <p className="max-w-3xl text-sm leading-relaxed text-muted">Review bounded local browser receipts from strategy, forecast and portfolio validation plus the independently pinned offline paper fixture. Check file identity and limited internal aggregate consistency. This is not original-source recomputation, model certification or commercial clearance.</p>
   <div className="flex flex-wrap gap-2"><Badge tone="teal">Local aggregate checks</Badge><Badge tone="muted">No raw uploads</Badge><Badge tone="amber">No clearances</Badge></div>
  </header>
  <div className="print:hidden"><Panel title="Import one declared receipt" subtitle="Choose the family and supply a SHA-256 you obtained separately. A matching supplied pin alone is not proof of independent provenance.">
   <div className="grid gap-4 sm:grid-cols-2">
    <label className="block text-sm text-muted">Receipt family<select aria-label="Receipt family" value={kind} disabled={busy} onChange={e=>{setKind(e.target.value as DeskKind|"");setError("");setStatus("");resetInput();}}
     className="mt-1 block w-full rounded border border-white/10 bg-ink-900 p-2 text-mist"><option value="">Choose expected family…</option>{DESK_KINDS.map(k=><option key={k} value={k}>{NAMES[k]}</option>)}</select></label>
    <label className="block text-sm text-muted">Expected file SHA-256<input aria-label="Expected file SHA-256" type="text" autoComplete="off" spellCheck={false} maxLength={64} value={expected} disabled={busy}
     onChange={e=>{setExpected(e.target.value);setError("");setStatus("");}} className="num mt-1 block w-full rounded border border-white/10 bg-ink-900 p-2 text-mist" placeholder="64 lowercase hexadecimal characters"/></label>
   </div>
   <div className="mt-4 min-w-0 rounded-xl border border-dashed border-risk/40 bg-risk/5 p-4" onDragOver={e=>e.preventDefault()} onDrop={drop}>
    <label htmlFor="desk-receipt" className="block text-sm font-semibold text-mist">Choose or drop one aggregate receipt JSON</label>
    <input id="desk-receipt" ref={picker} type="file" accept=".json,application/json" disabled={!eligible} onChange={e=>choose(e.target.files)}
     className="mt-2 block w-full min-w-0 text-sm text-muted file:mr-2 file:rounded file:border-0 file:bg-risk/20 file:px-2 file:py-1 file:text-risk disabled:opacity-50"/>
    <p className="mt-2 text-xs text-muted">Up to five distinct receipts. Strategy ≤64 KiB; other families ≤128 KiB. Imported native strategy/forecast/portfolio receipts, raw input files, journals and arbitrary JSON are not browser envelopes. Paper requires the exact M1080 receipt pin. No network or persistent-storage writes. Keep private receipts local.</p>
   </div>
   <div className="mt-4 flex flex-wrap gap-2"><Button onClick={()=>void demo()} disabled={busy||items.length>0}>Load four generated examples</Button><Button variant="ghost" onClick={clear}>Clear all / cancel</Button></div>
   {items.length>0&&<p className="mt-2 text-xs text-muted">Clear the desk to load the four-example set; it does not replace existing items automatically.</p>}
   <p role="status" aria-live="polite" className="mt-3 min-h-5 text-sm text-muted">{status}</p>
   {error&&<p role="alert" className="mt-2 rounded border border-alert/50 bg-alert/10 p-3 text-sm text-red-300">{error} No new receipt retained.</p>}
  </Panel></div>
  <div id="desk-report" className="space-y-5">
   <Panel title="Receipt classes" subtitle="Counts are per-family only. Different observation units must not be added or ranked.">
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">{DESK_KINDS.map(k=><div key={k} className="rounded-lg border border-white/10 p-3"><p className="text-xs text-muted">{NAMES[k]}</p><p className="num mt-1 text-xl text-mist">{summary.receipt_counts[k]}</p></div>)}</div>
    <p className="mt-3 text-sm text-muted">Missing families: {summary.missing_kinds.length?summary.missing_kinds.map(k=>NAMES[k]).join(", "):"None (receipt presence only)."}</p>
    <p className="mt-1 text-xs text-muted">Sources recomputed: 0. A receipt being present does not establish its data provenance or legal rights.</p>
   </Panel>
   <Panel title="Per-receipt status" subtitle="Only observation-unit counts, support availability and declared check outcomes are retained.">
    {!summary.items.length?<p className="text-sm text-muted">No local receipts yet. Import a browser aggregate receipt or try the synthetic examples.</p>:
     <div className="grid gap-3 sm:grid-cols-2">
      {summary.items.map((r,index)=><article key={r.ordinal} className="min-w-0 rounded-lg border border-white/10 p-4">
       <p className="text-xs text-muted">Receipt {r.ordinal}</p><h3 className="mt-1 text-lg font-semibold text-mist">{NAMES[r.kind]}</h3>
       <p className="mt-2 break-words text-sm text-money">{words(r.status)}</p>
       <dl className="mt-3 space-y-2 text-sm">
        <div><dt className="text-muted">Reported unit (not pooled)</dt><dd className="num text-mist">{r.reported_units} {words(r.reported_unit)}</dd></div>
        <div><dt className="text-muted">Paired support</dt><dd className="num text-mist">{r.paired_support_count===null?"Not applicable":r.paired_support_count+" rows"}</dd></div>
        <div><dt className="text-muted">Pin status</dt><dd className="text-mist">{r.pin_status==="generated_demo_pin_matches"?"Generated demo pin matches; not independent": "User-supplied pin matches; independence not verified"}</dd></div>
        <div><dt className="text-muted">Body and frame</dt><dd className="text-mist">Limited checks passed; source not recomputed</dd></div>
       </dl>
       <Button variant="ghost" className="mt-3 print:hidden" disabled={busy} onClick={()=>remove(index)}>Remove receipt {r.ordinal}</Button>
      </article>)}
     </div>}
   </Panel>
   <Panel title="Unresolved evidence and clearances" subtitle="A self-consistent receipt is not proof about its original input.">
    <ul className="list-disc space-y-1 pl-5 text-sm text-muted">{summary.unknown.map(x=><li key={x}>{words(x)}</li>)}</ul>
    <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-muted">{summary.limitations.map(x=><li key={x}>{x}</li>)}</ul>
    <div className="mt-4 grid gap-2 sm:grid-cols-2">{Object.entries(summary.authorization).map(([k])=><p key={k} className="rounded border border-money/25 p-2 text-sm text-money">{words(k)}: not cleared</p>)}</div>
    <div className="mt-4 flex flex-wrap gap-2 print:hidden"><Button disabled={!items.length||busy} onClick={()=>void exportSummary()}>Download private summary JSON</Button><Button variant="ghost" disabled={!items.length||busy} onClick={()=>window.print()}>Print summary</Button></div>
    <p className="mt-3 text-xs text-muted">The exported summary excludes input digests, filenames, paths, sample timestamps, instrument identifiers, currencies, balances, forecasts, returns and financial metrics. Fixture counts and family presence can still reveal project information. Review before deliberate sharing. Clearing or leaving this page discards the local desk; JavaScript memory is not a secure erasure guarantee.</p>
   </Panel>
  </div>
 </main>;
}
