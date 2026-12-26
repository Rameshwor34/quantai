"use client";
import {useState,useRef,type DragEvent} from "react";
import {Badge,Button,Panel} from "@/components/Ui";
import {BUYER_MAX_BYTES,READY_STATUS,reviewBuyerDemo,reviewBuyerReadiness,buyerSummary,buyerSummaryReceipt,type BuyerReview,type BuyerPin} from "@/lib/buyerReadinessReview";
import {readinessActions,nextReadinessIndex} from "@/lib/buyerReadinessActions";
const words=(s:string)=>s.replace(/_/g," ");
function download(t:string){const url=URL.createObjectURL(new Blob([t],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="quantai-buyer-readiness-private-summary.json";a.click();window.setTimeout(()=>URL.revokeObjectURL(url),1000);}
function ReadinessNavigator({result}:{result:BuyerReview}){
 const {engineering,external,queue}=readinessActions(result.rows);
 const [index,setIndex]=useState(0);
 const selected=queue[index];
 return <div className="print:hidden"><Panel title="Review outstanding evidence one action at a time" subtitle="Ordered as withheld engineering first, then the ten separate external gates. Position is navigation only, not a readiness percentage.">
  <div className="grid gap-2 sm:grid-cols-2"><p className="rounded border border-white/10 p-3 text-sm text-muted"><strong className="text-mist">{engineering.length}</strong> engineering checks withheld</p><p className="rounded border border-white/10 p-3 text-sm text-muted"><strong className="text-mist">{external.length}</strong> external evidence gates unresolved</p></div>
  {selected&&<><label className="mt-4 block text-sm text-muted" htmlFor="buyer-action">Jump to an outstanding criterion<select id="buyer-action" value={index} onChange={e=>setIndex(Number(e.target.value))} className="mt-1 block w-full min-w-0 rounded border border-white/10 bg-ink-900 p-2 text-mist">{queue.map((r,i)=><option value={i} key={r.criterion}>{i+1}. {r.label}</option>)}</select></label>
   <div className="mt-3 rounded border border-white/10 p-3" aria-live="polite" role="status">
    <p className="text-xs text-muted">Action {index+1} of {queue.length} (not completed-count)</p><h3 className="mt-1 font-semibold text-mist">{selected.label}</h3><p className="mt-1 text-sm text-amber-300">{READY_STATUS[selected.status]}</p>
    <p className="mt-2 text-sm text-muted">{selected.observed_evidence}</p><p className="mt-2 text-sm text-mist">Separate evidence required: {selected.separate_evidence_required}</p>
   </div>
   <div className="mt-3 flex flex-wrap gap-2"><Button variant="ghost" disabled={index===0} onClick={()=>setIndex(i=>nextReadinessIndex(i,-1,queue.length))}>Previous criterion</Button><Button variant="ghost" disabled={index===queue.length-1} onClick={()=>setIndex(i=>nextReadinessIndex(i,1,queue.length))}>Next criterion</Button><Button variant="ghost" onClick={()=>{const card=document.getElementById("buyer-criterion-"+selected.criterion);card?.focus();card?.scrollIntoView({block:"center"});}}>Locate full evidence card</Button></div>
  </>}
  <p className="mt-3 text-xs text-muted">No criterion can be marked cleared here. Reviewing the action does not obtain evidence, contact a buyer, authorize sharing, or change the report. Full cards and exported summary remain unchanged.</p>
 </Panel></div>;
}

export default function BuyerReadiness(){
 const [file,setFile]=useState<File|null>(null),[mode,setMode]=useState<""|"supplied"|"local_computed">(""),[pin,setPin]=useState(""),[result,setResult]=useState<BuyerReview|null>(null),[origin,setOrigin]=useState<"generated_demo"|"local_receipt">("local_receipt"),[busy,setBusy]=useState(false),[reset,setReset]=useState(0),[status,setStatus]=useState(""),[error,setError]=useState("");
 const generation=useRef(0),summary=result?buyerSummary(result,origin):null,ready=file&&mode&&(mode==="local_computed"||/^[0-9a-f]{64}$/.test(pin));
 function invalidate(cancel=true){if(cancel)generation.current++;setResult(null);setStatus("");setError("");}
 function clear(){generation.current++;setFile(null);setMode("");setPin("");setBusy(false);setReset(x=>x+1);invalidate();}
 function pick(files:FileList|null){if(busy)return;invalidate();if(!files||files.length!==1||!files[0].size||files[0].size>BUYER_MAX_BYTES){setFile(null);setError("Choose exactly one nonempty bounded native receipt.");return;}setFile(files[0]);}
 function drop(e:DragEvent<HTMLDivElement>){e.preventDefault();pick(e.dataTransfer.files);}
 async function run(demo:boolean){
  const job=++generation.current;setBusy(true);invalidate(false);setStatus("Checking canonical native receipt, exact fixed matrix and redacted HTML digest.");
  let bytes:Uint8Array|undefined;
  try{
   let r:BuyerReview;
   if(demo)r=await reviewBuyerDemo();else{if(!ready)throw Error("Native file and pin mode required.");bytes=new Uint8Array(await file!.slice(0,BUYER_MAX_BYTES+1).arrayBuffer());if(bytes.length!==file!.size)throw Error("File changed while reading.");const declaration:BuyerPin=mode==="supplied"?{mode:"supplied",sha:pin}:{mode:"local_computed"};r=await reviewBuyerReadiness(bytes,declaration);}
   if(generation.current===job){setResult(r);setOrigin(demo?"generated_demo":"local_receipt");setStatus("Native matrix reviewed locally. Underlying source arithmetic and archive were not reexecuted.");setFile(null);setMode("");setPin("");setReset(x=>x+1);}
  }catch(e){if(generation.current===job){setError(e instanceof Error?e.message:"Native review rejected.");setStatus("");}}
  finally{bytes?.fill(0);if(generation.current===job)setBusy(false);}
 }
 async function exportSummary(){if(!result)return;const job=generation.current;try{const receipt=await buyerSummaryReceipt(result,origin);if(generation.current===job)download(receipt);}catch{if(generation.current===job)setError("Redacted summary could not be generated.");}}
 const inputClass="mt-1 block w-full rounded border border-white/10 bg-ink-900 p-2 text-mist";
 return <main id="private-buyer-readiness" className="mx-auto max-w-6xl space-y-5 px-4 py-6 sm:px-6">
 <style jsx global>{`@media print {body:has(#private-buyer-readiness){background:white!important;color:#101820!important}body:has(#private-buyer-readiness) header.sticky,body:has(#private-buyer-readiness) footer{display:none!important}#private-buyer-readiness section,#private-buyer-readiness article,#private-buyer-readiness section div{color:#101820!important;background:white!important;box-shadow:none!important}#private-buyer-readiness h1,#private-buyer-readiness h2,#private-buyer-readiness h3,#private-buyer-readiness p,#private-buyer-readiness li,#private-buyer-readiness span,#private-buyer-readiness dt,#private-buyer-readiness dd{color:#101820!important}#private-buyer-readiness article{break-inside:avoid}}`}</style>
 <header className="space-y-2"><p className="text-xs uppercase tracking-[0.18em] text-risk">QuantAI / prospective buyer evaluation</p><h1 className="text-3xl font-semibold text-mist sm:text-4xl">Buyer Readiness Review</h1><p className="text-sm text-muted">Review a native readiness evidence matrix locally. Engineering arithmetic checks and generated rehearsal evidence are distinct from buyer adoption, rights and operational readiness. No score, price, numeric valuation or external release is inferred.</p><div className="flex flex-wrap gap-2"><Badge tone="teal">Fixed native matrix</Badge><Badge tone="muted">No source replay</Badge><Badge tone="amber">Buyer readiness not established</Badge></div></header>
 <div className="print:hidden"><Panel title="Choose a native readiness manifest" subtitle="Use the native buyer-readiness.json report only, not raw acceptance inputs, an archive, or private financial receipt.">
 <div className="grid gap-3 sm:grid-cols-2"><div className="min-w-0 rounded border border-dashed border-risk/40 p-3" onDragOver={e=>e.preventDefault()} onDrop={drop}><label htmlFor="buyer-file" className="block text-sm text-muted">Choose or drop native readiness JSON</label><input id="buyer-file" type="file" key={reset} accept=".json,application/json" disabled={busy} onChange={e=>pick(e.target.files)} className="mt-2 block w-full min-w-0 text-sm text-muted"/><p className="mt-2 text-xs text-muted">{file?"File selected":"No file selected"} · max 128 KiB</p></div>
 <div><label className="block text-sm text-muted">File identity mode<select aria-label="File identity mode" className={inputClass} disabled={busy} value={mode} onChange={e=>{invalidate();setMode(e.target.value as typeof mode);setPin("");}}><option value="">Choose pin mode</option><option value="supplied">Compare separately supplied SHA-256</option><option value="local_computed">Compute locally (not independent)</option></select></label>
 {mode==="supplied"&&<label className="mt-3 block text-sm text-muted">Expected file SHA-256<input aria-label="Expected file SHA-256" className={inputClass} disabled={busy} spellCheck={false} autoComplete="off" maxLength={64} value={pin} onChange={e=>{invalidate();setPin(e.target.value);}}/></label>}</div></div>
 <div className="mt-4 flex flex-wrap gap-2"><Button disabled={busy||!ready} onClick={()=>void run(false)}>Review native matrix</Button><Button variant="ghost" disabled={busy||!!file} onClick={()=>void run(true)}>Review generated native example</Button><Button variant="ghost" onClick={clear}>Clear / cancel</Button></div><p role="status" className="mt-3 text-sm text-muted">{status}</p>{error&&<p role="alert" className="mt-2 text-sm text-red-300">{error} No review retained.</p>}
 </Panel></div>
 <Panel title="Reported readiness categories" subtitle="7 engineering checks, 2 generated rehearsal criteria, 10 separate external gates. No pooled score.">
 {!summary||!result?<p className="text-sm text-muted">No admitted report. Load the synthetic example or choose a native manifest.</p>:<>
 <p className="text-sm text-money">{origin==="generated_demo"?"Generated native report; bundled pin matched.":result.pinStatus==="supplied_pin_matches"?"Supplied pin matches; independence not verified.":"File SHA-256 computed locally; not independent."}</p>
 <p className="mt-2 text-sm text-muted">Reported acceptance source mode: {words(summary.acceptance_source_mode)}. Technical status: {words(summary.technical_acceptance)}. Buyer readiness: not established.</p>
 <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">{Object.entries(summary.counts).map(([k,n])=><div className="rounded border border-white/10 p-3" key={k}><p className="text-xs text-muted">{words(k)}</p><p className="num text-xl text-mist">{n}</p></div>)}</div>
 <p className="mt-3 text-xs text-muted">The browser rechecked native file/frame and reconstructed the deterministic HTML commitment; it did not rerun original acceptance sources, reverify the kit archive or establish trust in historical execution.</p>
 <details className="mt-3 rounded border border-white/10 p-3 print:hidden"><summary className="cursor-pointer text-sm text-money">Inspect private native commitments</summary><dl className="mt-2 space-y-1 text-xs text-muted">{Object.entries({...result.commitments,file_sha256:result.fileSha,native_content_sha256:result.internal,html_sha256:result.htmlPin}).map(([k,v])=><div key={k}><dt>{words(k)}</dt><dd className="break-all text-mist">{v}</dd></div>)}</dl></details>
 </>}
 </Panel>
 {summary&&result&&<><ReadinessNavigator key={result.fileSha} result={result}/><Panel title="Missing evidence and next actions" subtitle="Withheld engineering checks (if any) appear before external gates. Every action requires separately authorized evidence.">
 <div className="grid gap-3 sm:grid-cols-2">{[...summary.criteria.filter(r=>r.status==="engineering_check_withheld"),...summary.criteria.filter(r=>r.status==="missing_external_evidence")].map(r=><article key={r.criterion} id={"buyer-criterion-"+r.criterion} tabIndex={-1} className="rounded border border-money/25 p-3 focus:outline focus:outline-2 focus:outline-risk"><h3 className="text-base font-semibold text-mist">{r.label}</h3><p className="mt-1 text-xs text-money">{READY_STATUS[r.status]}</p><p className="mt-2 text-sm text-muted">{r.observed_evidence}</p><p className="mt-2 text-sm text-mist">Next: {r.separate_evidence_required}</p></article>)}</div>
 </Panel><Panel title="Reported technical and generated evidence" subtitle="Claims in the native report are not independently rerun by this screen.">
 <div className="grid gap-3 sm:grid-cols-2">{summary.criteria.filter(r=>r.status!=="missing_external_evidence"&&r.status!=="engineering_check_withheld").map(r=><article key={r.criterion} className="rounded border border-white/10 p-3"><h3 className="font-semibold text-mist">{r.label}</h3><p className="text-xs text-risk">{READY_STATUS[r.status]}</p><p className="mt-2 text-sm text-muted">{r.observed_evidence}</p><p className="mt-2 text-sm text-mist">Separate evidence: {r.separate_evidence_required}</p></article>)}</div>
 </Panel><Panel title="Evidence boundaries and redacted export">
 <ul className="list-disc space-y-1 pl-5 text-sm text-muted">{summary.limitations.map(x=><li key={x}>{x}</li>)}</ul>
 <div className="mt-3 grid gap-2 sm:grid-cols-2">{Object.keys(summary.authorization).map(x=><p key={x} className="rounded border border-money/25 p-2 text-sm text-money">{words(x)}: not cleared</p>)}</div>
 <div className="mt-4 flex flex-wrap gap-2 print:hidden"><Button onClick={()=>void exportSummary()}>Download redacted JSON</Button><Button variant="ghost" onClick={()=>window.print()}>Print redacted review</Button></div>
 </Panel></>}
 <p className="text-xs text-muted">No external sharing, upload, persistence, real customer evidence, pricing, orders or deployment. Clear or leave the page to discard local state; browser memory is not securely erasable.</p></main>;
}
