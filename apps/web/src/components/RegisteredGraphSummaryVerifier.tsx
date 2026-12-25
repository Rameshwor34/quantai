"use client";
import {useRef,useState} from "react";
import {Badge,Button,Select} from "@/components/Ui";
import {SUMMARY_REVISION,SUMMARY_URL,SUMMARY_RAW_URL,SUMMARY_SHA256,SUMMARY_BYTES,SUMMARY_MAX_BYTES,admitSummaryBytes,graphVerificationText,type VerifiedGraphSummary,type SummaryWindow} from "@/lib/registeredGraphSummary";

export default function RegisteredGraphSummaryVerifier(){
 const [result,setResult]=useState<VerifiedGraphSummary|null>(null);
 const [window,setWindow]=useState<SummaryWindow>("pooled");
 const [status,setStatus]=useState("No summary selected; the report excerpt above remains source-transcribed only.");
 const [pending,setPending]=useState(false);
 const generation=useRef(0);
 async function read(file:File|undefined){
  if(!file)return;
  const ticket=++generation.current;
  setResult(null);setPending(true);setStatus("Checking exact published bytes, registered grid and arithmetic.");
  try{
   if(file.size>SUMMARY_MAX_BYTES||file.size!==SUMMARY_BYTES)throw new Error("Published summary byte length mismatch (expected 5,790 bytes).");
   const verified=await admitSummaryBytes(new Uint8Array(await file.arrayBuffer()));
   if(ticket!==generation.current)return;
   setResult(verified);setStatus("Exact published summary matched; independent registered arithmetic verified.");
  }catch(e){if(ticket===generation.current)setStatus(e instanceof Error?e.message:"Summary verification failed.");}
  finally{if(ticket===generation.current)setPending(false);}
 }
 function clear(){generation.current++;setResult(null);setPending(false);setWindow("pooled");setStatus("Local summary cleared; no verification result available.");}
 function download(){if(!result||pending)return;const url=URL.createObjectURL(new Blob([graphVerificationText(result)],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="quantai-registered-graph-verification.json";a.click();globalThis.setTimeout(()=>URL.revokeObjectURL(url),1000);}
 const selected=result?.h3[window];
 return <section id="registered-graph-summary-verifier" className="mt-4 rounded-lg border border-white/10 p-3" aria-label="Verify complete registered graph summary locally">
  <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="text-sm font-medium text-mist">Independently reconstruct the published seed-paired arithmetic</h3><Badge tone={result?"teal":"muted"}>{result?"verified exact summary":"local verification only"}</Badge></div>
  <p className="mt-2 text-xs text-muted">Original report excerpt above has only two reported post-drift values. The separate M560 published aggregate contains all six model means and five seeds per window. Select its exact local copy for independent browser arithmetic; nothing is uploaded, fetched automatically, or trained.</p>
  <p className="mt-2 text-xs text-muted">Pinned revision <span className="num break-all">{SUMMARY_REVISION}</span> | 5,790 bytes | SHA-256 <span className="num break-all">{SUMMARY_SHA256}</span>. <a href={SUMMARY_URL} target="_blank" rel="noopener noreferrer" className="text-money underline">Pinned summary source</a> | <a href={SUMMARY_RAW_URL} target="_blank" rel="noopener noreferrer" className="text-money underline">Open exact raw summary (save locally)</a>.</p>
  <label className="mt-3 block text-xs text-muted">Select published graph summary JSON<input type="file" accept=".json,application/json" onChange={e=>{const file=e.target.files?.[0];e.target.value="";void read(file);}} className="mt-1 block w-full min-w-0 rounded border border-white/10 bg-ink-900 p-2 text-xs text-mist"/></label>
  <div className="mt-3 flex flex-wrap gap-2"><Button variant="ghost" onClick={clear}>Clear graph summary</Button><Button disabled={!result||pending} onClick={download}>Download reconstructed graph verification</Button></div>
  <p role="status" aria-live="polite" className="mt-2 text-xs text-muted">{status}</p>
  {result&&selected?<div data-verified-summary="true" className="mt-3 space-y-3">
   <div className="grid gap-2 sm:grid-cols-2">{(["pooled","post_drift"] as const).map(w=><div key={w} className="rounded border border-white/10 p-2 text-xs text-muted"><h4 className="font-medium text-mist">{w==="pooled"?"Pooled steps 35–49":"Post-drift steps 43–49"}</h4><p className="num mt-1">{result.h3[w].gap_mean.toFixed(9)} [{result.h3[w].ci_low.toFixed(9)}, {result.h3[w].ci_high.toFixed(9)}]</p><p className="mt-1">{result.h3[w].rejected_h3?"Rejected":"Not rejected"}</p></div>)}</div>
   <p className="text-xs text-muted">30 registered pairs, six models × five seeds. Known support: {result.known_support.pooled.n.toLocaleString("en-US")} / {result.known_support.pooled.n_illicit.toLocaleString("en-US")} illicit; post-drift {result.known_support.post_drift.n.toLocaleString("en-US")} / {result.known_support.post_drift.n_illicit} illicit. Maximum aggregate arithmetic residual: <span className="num">{result.max_residual.toExponential(3)}</span>.</p>
   <Select label="Verified graph arithmetic window" value={window} options={[{value:"pooled",label:"Pooled steps 35–49"},{value:"post_drift",label:"Post-drift steps 43–49"}]} onChange={setWindow}/>
   <p className="text-xs text-muted">Paired five-seed arithmetic: three GNN means minus two tree means; logistic excluded. Sample SD {selected.sample_sd.toFixed(9)}, fixed df=4 two-sided 95% t critical {selected.t_critical.toFixed(9)}.</p>
   <div className="overflow-x-auto" role="region" tabIndex={0} aria-label="Independently reconstructed paired seed gaps"><table className="data"><caption className="sr-only">Five paired seed F1 gaps for the selected window</caption><thead><tr>{["Seed","GNN mean F1","Tree mean F1","Gap"].map(x=><th scope="col" key={x}>{x}</th>)}</tr></thead><tbody>{selected.gaps.map(r=><tr key={r.seed}><th scope="row">{r.seed}</th><td className="num">{r.gnn_mean_f1.toFixed(9)}</td><td className="num">{r.tree_mean_f1.toFixed(9)}</td><td className="num">{r.gap.toFixed(9)}</td></tr>)}</tbody></table></div>
   <div className="overflow-x-auto" role="region" tabIndex={0} aria-label="Independently reconstructed six model means"><table className="data"><caption className="sr-only">All six model F1 means in pooled rank order</caption><thead><tr><th scope="col">Pooled rank</th><th scope="col">Model</th><th scope="col">Family</th><th scope="col">Selected F1 mean</th></tr></thead><tbody>{result.ranked_pooled_means.map((r,i)=><tr key={r.model}><td>{i+1}</td><th scope="row">{r.model}</th><td>{r.family}</td><td className="num">{(window==="pooled"?r.pooled_mean_f1:r.post_drift_mean_f1).toFixed(9)}</td></tr>)}</tbody></table></div>
   <p className="text-xs text-muted">Rank is always pooled, even when post-drift F1 is selected. No alternative post-hoc family decision.</p>
  </div>:null}
  <p className="mt-3 text-xs text-muted">Exact published file SHA and expected embedded content digest field are checked; the Python canonical content hash is not independently regenerated here. Rank/mean/interval calculations are independently reconstructed from disclosed F1 aggregates, not raw scores. Seed intervals measure conditional training variability, not temporal/population uncertainty. No operational AML or equivalence claim. Export contains only public computed summary metadata and aggregate gaps/means; no filename or raw inputs.</p>
 </section>;
}
