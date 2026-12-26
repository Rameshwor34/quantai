"use client";
import {useRef,useState,type DragEvent} from "react";
import {Badge,Button,Panel} from "@/components/Ui";
import {FILL_MAX_BYTES,runFillDemo,validatePrivateFills,redactedFillSummary,redactedFillReceipt,type FillResult,type FillOrigin} from "@/lib/privateExecutedFills";
const inputClass="mt-1 block w-full min-w-0 rounded border border-white/10 bg-ink-900 p-2 text-mist";
function download(text:string){const url=URL.createObjectURL(new Blob([text],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="quantai-executed-fill-redacted-summary.json";a.click();window.setTimeout(()=>URL.revokeObjectURL(url),1000);}
export default function Ledger(){
 const [file,setFile]=useState<File|null>(null),[pinMode,setPinMode]=useState<""|"local_computed"|"supplied">(""),[pin,setPin]=useState(""),[declared,setDeclared]=useState(false),[result,setResult]=useState<FillResult|null>(null),[origin,setOrigin]=useState<FillOrigin>("local_file");
 const [busy,setBusy]=useState(false),[error,setError]=useState(""),[status,setStatus]=useState(""),[reset,setReset]=useState(0);
 const generation=useRef(0);
 const ready=file&&declared&&pinMode&&(pinMode==="local_computed"||/^[0-9a-f]{64}$/.exec(pin)?.[0]===pin);
 const summary=result?redactedFillSummary(result,origin):null;
 function invalidate(){generation.current++;setResult(null);setError("");setStatus("");}
 function clear(){invalidate();setFile(null);setPinMode("");setPin("");setDeclared(false);setBusy(false);setReset(n=>n+1);}
 function pick(list:FileList|null){if(busy)return;invalidate();if(!list||list.length!==1||!list[0].size||list[0].size>FILL_MAX_BYTES){setFile(null);setError("Choose exactly one nonempty JSON file up to 1 MiB.");return;}setFile(list[0]);}
 function drop(e:DragEvent<HTMLDivElement>){e.preventDefault();pick(e.dataTransfer.files);}
 async function run(demo:boolean){
  if(busy)return;invalidate();const job=generation.current;setBusy(true);setStatus("Checking source identity and exact local arithmetic.");let bytes:Uint8Array|undefined;
  try{
   let res:FillResult;if(demo)res=await runFillDemo();else{
    if(!ready||!file)throw Error("File, explicit pin mode and declaration required.");
    bytes=new Uint8Array(await file.slice(0,FILL_MAX_BYTES+1).arrayBuffer());if(bytes.length!==file.size)throw Error("File changed while reading.");
    res=await validatePrivateFills(bytes,pinMode==="supplied"?{mode:"supplied",sha:pin}:{mode:"local_computed"});
   }
   if(generation.current===job){setResult(res);setOrigin(demo?"generated_demo":"local_file");setStatus("Local reconciliation complete. A mismatch is not repaired.");setFile(null);setPinMode("");setPin("");setDeclared(false);setReset(n=>n+1);}
  }catch(e){if(generation.current===job){setError(e instanceof Error?e.message:"Reconciliation blocked.");setStatus("");}}
  finally{bytes?.fill(0);if(generation.current===job)setBusy(false);}
 }
 async function exportSummary(){if(!result)return;const job=generation.current;try{const t=await redactedFillReceipt(result,origin);if(job===generation.current)download(t);}catch{if(job===generation.current)setError("Redacted summary could not be generated.");}}
 return <main id="private-executed-fills" className="mx-auto max-w-5xl space-y-5 px-4 py-6 sm:px-6">
 <style jsx global>{"@media print {body:has(#private-executed-fills){background:white!important;color:#101820!important}body:has(#private-executed-fills) header.sticky,body:has(#private-executed-fills) footer{display:none!important}#private-executed-fills section,#private-executed-fills article,#private-executed-fills section div{background:white!important;color:#101820!important;box-shadow:none!important}#private-executed-fills h1,#private-executed-fills h2,#private-executed-fills h3,#private-executed-fills p,#private-executed-fills li,#private-executed-fills span,#private-executed-fills dd,#private-executed-fills dt{color:#101820!important}}"}</style>
 <header className="space-y-2"><p className="text-xs uppercase tracking-[0.18em] text-risk">QuantAI / private reconciliation</p><h1 className="text-3xl font-semibold text-mist sm:text-4xl">Executed Fill Ledger</h1><p className="text-sm text-muted">Reconcile declared spot executions against opening and closing cash and unit balances. No brokerage connection, orders, inferred fills, FX, valuation or P&amp;L.</p><div className="flex flex-wrap gap-2"><Badge tone="teal">Exact arithmetic</Badge><Badge tone="muted">Offline files</Badge><Badge tone="amber">Not broker verified</Badge></div></header>
 <div className="print:hidden"><Panel title="1. Choose private ledger" subtitle="Neutral declared executed-fill JSON only, not raw broker exports. No inputs are sent or stored by this page.">
 <div className="min-w-0 rounded border border-dashed border-risk/40 p-3" onDragOver={e=>e.preventDefault()} onDrop={drop}>
 <label htmlFor="fill-ledger" className="text-sm text-muted">Choose or drop executed-fill JSON</label><input id="fill-ledger" key={reset} type="file" accept=".json,application/json" disabled={busy} onChange={e=>pick(e.target.files)} className="mt-2 block w-full min-w-0 text-sm text-muted"/><p className="mt-2 text-xs text-muted">{file?"File selected":"No file selected"}; max 1 MiB, 4096 fills, 256 instruments.</p></div>
 <label className="mt-4 block text-sm text-muted">File identity mode<select aria-label="File identity mode" className={inputClass} disabled={busy} value={pinMode} onChange={e=>{invalidate();setPinMode(e.target.value as typeof pinMode);setPin("");}}><option value="">Choose pin mode</option><option value="local_computed">Compute SHA-256 locally (not independent)</option><option value="supplied">Compare separately obtained SHA-256 pin</option></select></label>
 {pinMode==="supplied"&&<label className="mt-3 block text-sm text-muted">Expected SHA-256<input aria-label="Expected SHA-256" className={inputClass} value={pin} maxLength={64} spellCheck={false} autoComplete="off" disabled={busy} onChange={e=>{invalidate();setPin(e.target.value);}}/></label>}
 <label className="mt-4 block text-sm text-muted"><input type="checkbox" checked={declared} disabled={busy} onChange={e=>{invalidate();setDeclared(e.target.checked);}}/> I own or am authorized to use this ledger. It contains declared actual executed spot fills and explicit before/after snapshots in one account currency, with no outside movements, transfers, corporate actions or borrowing.</label>
 <p className="mt-2 text-xs text-muted">Signed quantity: positive buys, negative sells. Price is account currency per unit; fees are nonnegative in the same currency. Explicit UTC timestamps and contiguous source sequences are required. No repair is attempted.</p>
 <div className="mt-4 flex flex-wrap gap-2"><Button disabled={busy||!ready} onClick={()=>void run(false)}>Reconcile ledger</Button><Button variant="ghost" disabled={busy||!!file} onClick={()=>void run(true)}>Run generated example</Button><Button variant="ghost" onClick={clear}>Clear / cancel</Button></div>
 <p role="status" className="mt-3 text-sm text-muted">{status}</p>{error&&<p role="alert" className="mt-2 text-sm text-red-300">{error} No result retained.</p>}
 </Panel></div>
 <Panel title="2. Redacted reconciliation summary" subtitle="Print and JSON omit financial amounts, currency, source hashes, timestamps and execution/instrument identities.">
 {!summary?<p className="text-sm text-muted">No completed reconciliation. Financial amounts withheld.</p>:<>
 <article className="rounded border border-white/10 p-4"><h3 className="font-semibold text-mist">{summary.status==="matched_declared_snapshots"?"Matched declared snapshots":"Snapshot mismatch"}</h3>
 <p className="mt-1 text-sm text-money">{origin==="generated_demo"?"Generated example only; bundled fixture pin.":summary.pin_status==="supplied_pin_matches"?"Supplied pin matches; independence unverified.":"Locally computed pin, not independent attestation."}</p>
 <dl className="mt-3 grid gap-2 text-sm sm:grid-cols-2">{[["Executed fills",summary.coverage.fill_count],["Buys / sells",summary.coverage.buy_count+" / "+summary.coverage.sell_count],["Instruments / touched",summary.coverage.instrument_count+" / "+summary.coverage.touched_instrument_count],["Same timestamp followers",summary.coverage.same_timestamp_following_count],["Matching / mismatched inventory",summary.inventory.matching_count+" / "+summary.inventory.mismatch_count],["Cash snapshot",summary.cash_snapshot_matches?"Matches":"Mismatch"],["Exact conservation",summary.cash_conservation&&summary.inventory.conservation?"Verified arithmetic":"Unavailable"]].map(([k,v])=><div key={k}><dt className="text-muted">{k}</dt><dd className="text-mist">{v}</dd></div>)}</dl></article>
 <ul className="mt-3 list-disc pl-5 text-sm text-muted">{summary.limitations.map(x=><li key={x}>{x}</li>)}</ul>
 <div className="mt-4 flex flex-wrap gap-2 print:hidden"><Button onClick={()=>void exportSummary()}>Download redacted JSON</Button><Button variant="ghost" onClick={()=>window.print()}>Print redacted summary</Button></div></>}
 </Panel>
 {result&&<div className="print:hidden" id="private-cash-detail"><Panel title="3. Private exact cash replay" subtitle="Declared account currency, exact rational values. Not included in print or redacted JSON.">
 <p className="text-sm text-muted">Account currency: {result.receipt.account_currency}. {result.receipt.status==="snapshot_mismatch"?"Discrepancy retained as reported; do not treat the replay as verified account balance.":"Declared balances match arithmetic, not independent broker confirmation."}</p>
 <dl className="mt-3 grid gap-3 sm:grid-cols-3">{Object.entries(result.receipt.cash).map(([k,v])=><div className="min-w-0 rounded border border-white/10 p-3" key={k}><dt className="text-xs text-muted">{k.replace(/_/g," ")}</dt><dd className="break-all text-sm text-mist">{v}</dd></div>)}</dl>
 <p className="mt-2 text-xs text-muted">Reconciled exact cash and inventory only. No marked assets, profit, risk signal, or trade instruction.</p>
 </Panel></div>}
 <p className="text-xs text-muted">Clear or leave the page to discard local state. Browser memory is not a secure erasure guarantee. Redacted counts may still be sensitive.</p>
 </main>;
}
