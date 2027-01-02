"use client";
import {useEffect,useRef,useState} from "react";
import {Badge,Button,Panel} from "@/components/Ui";
import {MAX_DEPTH_RECEIPT_BYTES,makeDepthReceipt,verifyDepthReceipt,type DepthReceiptInput} from "@/lib/depthReviewReceipt";

export function DepthReceiptDownload({input}:{input:DepthReceiptInput}){
  const [notice,setNotice]=useState("");
  const [busy,setBusy]=useState(false);
  const generation=useRef(0);
  useEffect(()=>()=>{generation.current++;},[]);
  async function download(){
    const job=++generation.current;
    const snapshot=input;
    setBusy(true);setNotice("");
    try{
      const text=await makeDepthReceipt(snapshot);
      if(job!==generation.current)return;
      const url=URL.createObjectURL(new Blob([text],{type:"application/json"}));
      const a=document.createElement("a");a.href=url;a.download="quantai-local-depth-comparison.json";a.click();
      window.setTimeout(()=>URL.revokeObjectURL(url),1000);
      setNotice("Downloaded declared comparison at "+new Date(snapshot.review.reviewedAtMs).toISOString()+".");
    }catch(e){if(job===generation.current)setNotice(e instanceof Error?e.message:"Depth receipt export failed.");}
    finally{if(job===generation.current)setBusy(false);}
  }
  return <div className="mt-4 rounded border border-white/10 p-3">
    <p className="text-xs text-muted">Export both modeled outcomes and the exact declared ladder with your ticket, source labels and device review time. This contains financial inputs; retain or share only with authorized reviewers.</p>
    <div className="mt-2 flex flex-wrap gap-2"><Button disabled={busy} onClick={()=>void download()}>Download depth comparison JSON</Button>
      <Button variant="ghost" onClick={()=>{generation.current++;setNotice("");setBusy(false);}}>Clear status / cancel</Button></div>
    <p className="mt-2 break-words text-xs text-muted" role="status">{notice}</p>
  </div>;
}
export function DepthReceiptVerifier(){
  const [notice,setNotice]=useState("");
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const file=useRef<HTMLInputElement>(null);
  const generation=useRef(0);
  useEffect(()=>()=>{generation.current++;},[]);
  async function check(files:FileList|null){
    const job=++generation.current;
    setBusy(true);setNotice("");setError("");
    try{
      if(!files||files.length!==1)throw Error("Select exactly one depth receipt.");
      const f=files[0];
      if(!f.size||f.size>MAX_DEPTH_RECEIPT_BYTES)throw Error("Depth receipt must be nonempty and at most 32 KiB.");
      const bytes=new Uint8Array(await f.arrayBuffer());
      if(bytes.length!==f.size)throw Error("File length changed.");
      const checked=await verifyDepthReceipt(new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(bytes));
      if(job!==generation.current)return;
      const {body,sha256,review}=checked;
      setNotice("Canonical bytes and historical comparison match. Review: "+new Date(review.reviewedAtMs).toISOString()+"; source: "+(review.source.kind==="fictional_demo"?"fictional demo":"user-declared")+"; levels: "+body.levels.length+"; state: "+body.outcome.state+
        "; additional modeled units: "+(body.outcome.additionalUnits??"Unavailable")+"; SHA-256: "+sha256+".");
    }catch(e){if(job===generation.current)setError(e instanceof Error?e.message:"Depth receipt verification failed.");}
    finally{if(job===generation.current){setBusy(false);if(file.current)file.current.value="";}}
  }
  return <Panel title="Verify a depth comparison" right={<Badge tone="muted">Historical replay only</Badge>} subtitle="No ticket needs to be open. The file stays in your browser and cannot change account state.">
    <label className="block max-w-md text-sm text-mist">Open a depth comparison JSON (max 32 KiB)
      <input ref={file} type="file" accept=".json,application/json" disabled={busy} onChange={e=>void check(e.target.files)} className="mt-2 block w-full min-w-0 text-sm text-muted file:mr-2 file:rounded file:border-0 file:bg-risk/20 file:px-2 file:py-1 file:text-risk"/>
    </label>
    <Button variant="ghost" onClick={()=>{generation.current++;setBusy(false);setNotice("");setError("");if(file.current)file.current.value="";}}>Clear status / cancel</Button>
    <p className="mt-2 break-words text-sm text-risk" role="status">{notice}</p>
    {error&&<p role="alert" className="mt-2 text-sm text-red-300">{error}</p>}
    <p className="mt-3 text-xs text-muted">A valid digest proves this replay is internally consistent, not that the quotes, account, timestamp or fills are genuine. No receipt is automatically retained or used as an instruction.</p>
  </Panel>;
}
