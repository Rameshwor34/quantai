"use client";
import {useEffect,useRef,useState} from "react";
import {Badge,Button,Panel} from "@/components/Ui";
import {MAX_TICKET_RECEIPT_BYTES,makeTicketReceipt,verifyTicketReceipt,type ReceiptInput} from "@/lib/tradeReviewReceipt";

export default function TradeReceiptPanel({input}:{input:ReceiptInput|null}){
  const [notice,setNotice]=useState("");
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const generation=useRef(0);
  const file=useRef<HTMLInputElement>(null);
  useEffect(()=>()=>{generation.current++;},[]);
  async function download(){
    if(!input)return;
    const selected=input,job=++generation.current;
    setBusy(true);setNotice("");setError("");
    try{
      const text=await makeTicketReceipt(selected);
      if(generation.current!==job)return;
      const url=URL.createObjectURL(new Blob([text],{type:"application/json"}));
      const a=document.createElement("a");a.href=url;a.download="quantai-local-ticket-review.json";a.click();
      window.setTimeout(()=>URL.revokeObjectURL(url),1000);
      setNotice("Downloaded the review snapshot at "+new Date(selected.reviewedAtMs).toISOString()+".");
    }catch(e){if(generation.current===job)setError(e instanceof Error?e.message:"Receipt export failed.");}
    finally{if(generation.current===job)setBusy(false);}
  }
  async function check(files:FileList|null){
    const job=++generation.current;setNotice("");setError("");setBusy(true);
    try{
      if(!files||files.length!==1)throw Error("Select exactly one receipt.");
      const f=files[0];if(!f.size||f.size>MAX_TICKET_RECEIPT_BYTES)throw Error("Receipt must be nonempty and at most 16 KiB.");
      const bytes=new Uint8Array(await f.arrayBuffer());
      if(bytes.length!==f.size)throw Error("File length changed.");
      const text=new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(bytes);
      const verified=await verifyTicketReceipt(text);
      if(generation.current!==job)return;
      const b=verified.body;
      setNotice("Local arithmetic and canonical bytes match. Review: "+new Date(b.input.reviewedAtMs).toISOString()+
        "; source: "+(b.input.source.kind==="fictional_demo"?"fictional demo":"user-declared")+
        "; blockers: "+b.outcome.blockers.length+"; historical match: "+b.match.state+
        "; SHA-256: "+verified.digest+". No current eligibility or authentication is established.");
    }catch(e){if(generation.current===job)setError(e instanceof Error?e.message:"Receipt verification failed.");}
    finally{if(generation.current===job){setBusy(false);if(file.current)file.current.value="";}}
  }
  function cancel(){generation.current++;setNotice("");setError("");setBusy(false);if(file.current)file.current.value="";}
  return <Panel title="Local decision evidence" right={<Badge tone="muted">Not an order record</Badge>} subtitle="Export the exact review and verify it later. No broker connection or stored ticket history.">
    <p className="text-sm text-muted">The file includes your declared symbol, quote, limit, cash, available units, source labels and modeled outcomes. Download only when you intend to retain those values. Do not include account identifiers, keys or personal details.</p>
    <div className="mt-3 flex flex-wrap gap-2"><Button disabled={!input||busy} onClick={()=>void download()}>Download current review JSON</Button><Button variant="ghost" onClick={cancel}>Clear receipt status / cancel</Button></div>
    <label className="mt-4 block max-w-md text-sm text-mist">Verify a previously exported receipt (JSON, max 16 KiB)
      <input ref={file} type="file" accept=".json,application/json" disabled={busy} onChange={e=>void check(e.target.files)} className="mt-2 block w-full min-w-0 text-sm text-muted file:mr-2 file:rounded file:border-0 file:bg-risk/20 file:px-2 file:py-1 file:text-risk"/>
    </label>
    <p className="mt-3 break-words text-sm text-risk" role="status" aria-live="polite">{notice}</p>
    {error&&<p role="alert" className="mt-3 rounded border border-alert/50 p-2 text-sm text-red-300">{error}</p>}
    <p className="mt-3 text-xs text-muted">SHA-256 checks byte integrity and replay consistency under this version, not identity, quote authenticity, authorization, or present-day freshness. Imported receipts never populate or submit a ticket.</p>
  </Panel>;
}
