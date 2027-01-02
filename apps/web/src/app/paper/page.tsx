"use client";

import { useEffect, useRef, useState } from "react";
import { Badge, Button, Panel } from "@/components/Ui";
import {
  demoPaperBytes,PAPER_FIXTURE_BODY_PIN,PAPER_FIXTURE_FILE_PIN,PAPER_MAX_BYTES,PAPER_PIN,verifyPaperReceipt,
  type Snapshot,type VerifiedPaper
} from "@/lib/paperReceipt";

function usd(v:number|null):string{
  if(v===null)return "N/A (no fresh mark)";
  const n=BigInt(v);
  return "$"+new Intl.NumberFormat("en-US").format(n/100n)+"."+(n%100n).toString().padStart(2,"0");
}
function saveReceipt(text:string){
  const url=URL.createObjectURL(new Blob([text],{type:"application/json"}));
  const a=document.createElement("a");a.href=url;a.download="quantai-paper-m1080-receipt.json";a.click();
  window.setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function Metric({label,value,caption}:{label:string;value:string;caption?:string}){
  return <div className="min-w-0 rounded-lg border border-white/10 bg-ink-900/70 p-3">
    <dt className="text-xs text-muted">{label}</dt><dd className="mt-1"><span className="num block break-words text-xl font-semibold text-mist">{value}</span>
    {caption&&<span className="mt-1 block text-xs text-muted">{caption}</span>}</dd>
  </div>;
}
function LedgerChart({rows,selected}:{rows:Snapshot[];selected:number}){
  const limit=Math.max(1,...rows.flatMap(r=>[r.cash_cents,r.reserved_cash_cents,r.bid_nav_cents??0]));
  const x=(i:number)=>40+620*i/(rows.length-1),y=(v:number)=>214-184*v/limit;
  // One shared zero-based money axis; null quote marks break the NAV line rather than interpolate.
  const line=(k:"cash_cents"|"reserved_cash_cents"|"bid_nav_cents")=>{
    let d="",afterNull=true;
    rows.forEach((r,i)=>{const value=r[k];if(value===null){afterNull=true;return;}d+=(afterNull?"M":"L")+x(i)+" "+y(value)+" ";afterNull=false;});
    return d;
  };
  return <figure className="min-w-0" aria-label="Synthetic aggregate cash, reserved cash and observed bid-marked NAV by event ordinal">
    <svg viewBox="0 0 690 245" className="h-auto w-full" role="img" aria-label="Zero-based USD ledger chart; selected event indicated by dashed line">
      <title>Cash, reserved cash and conservative bid-marked NAV; all events from 1 to 18</title>
      {[0,.25,.5,.75,1].map(r=><g key={r}><line x1={40} y1={y(r*limit)} x2={660} y2={y(r*limit)} stroke="#8298a4" strokeOpacity=".22"/><text x={2} y={y(r*limit)+4} fontSize={10} fill="#8298a4">{Math.round(limit*r/100)}</text></g>)}
      <path d={line("cash_cents")} stroke="#2dd4bf" strokeWidth="3" fill="none"/>
      <path d={line("reserved_cash_cents")} stroke="#f5b642" strokeWidth="3" strokeDasharray="7 3" fill="none"/>
      <path d={line("bid_nav_cents")} stroke="#8fa7ff" strokeWidth="3" strokeDasharray="2 3" fill="none"/>
      <line x1={x(selected)} y1={30} x2={x(selected)} y2={214} stroke="#d9e4ea" strokeDasharray="3 4"/>
      {[0,3,7,11,15,17].map(i=><text key={i} x={x(i)} y={232} textAnchor="middle" fontSize={11} fill="#8298a4">{rows[i].event_ordinal}</text>)}
    </svg>
    <figcaption className="flex flex-wrap gap-3 text-xs text-muted">
      <span>● <span className="text-risk">Cash</span></span><span>– – <span className="text-money">Reserved cash</span></span><span>··· <span className="text-[#8fa7ff]">Bid-marked NAV</span></span>
      <span>Y: USD; X: event ordinal; exact numeric table below.</span>
    </figcaption>
  </figure>;
}

export default function PaperLabPage(){
  const [verified,setVerified]=useState<VerifiedPaper|null>(null);
  const [selected,setSelected]=useState(0);
  const [error,setError]=useState("");
  const [status,setStatus]=useState("Verifying bundled M1080 aggregate receipt…");
  const [busy,setBusy]=useState(true);
  const sequence=useRef(0),fileInput=useRef<HTMLInputElement>(null);
  function clear(){
    sequence.current++;setVerified(null);setSelected(0);setError("");setStatus("");setBusy(false);
    if(fileInput.current)fileInput.current.value="";
  }
  async function load(source:()=>Promise<Uint8Array>){
    const job=++sequence.current;
    setVerified(null);setSelected(0);setError("");setBusy(true);setStatus("Verifying pinned aggregate SHA-256…");
    try{
      const receipt=await verifyPaperReceipt(await source());
      if(sequence.current===job){setVerified(receipt);setStatus("Pinned synthetic receipt verified.");}
    }catch(e){
      if(sequence.current===job){setError(e instanceof Error?e.message:"Could not read local receipt.");setStatus("");}
    }finally{
      if(sequence.current===job){setBusy(false);if(fileInput.current)fileInput.current.value="";}
    }
  }
  useEffect(()=>{void load(async()=>demoPaperBytes());return()=>{sequence.current++;};},[]);
  function importFile(files:FileList|null){
    if(!files||files.length!==1){clear();setError("Choose exactly one aggregate receipt.");return;}
    const f=files[0];
    if(!f.size||f.size>PAPER_MAX_BYTES){clear();setError("Receipt must be nonempty and at most 128 KiB.");return;}
    void load(async()=>{
      const data=new Uint8Array(await f.slice(0,PAPER_MAX_BYTES+1).arrayBuffer());
      if(data.length!==f.size)throw Error("File changed while reading.");
      return data;
    });
  }
  const receipt=verified?.receipt,s=receipt?.summary,rows=receipt?.trajectory||[],current=rows[selected];
  const firstHalt=rows.find(t=>t.halted);
  return <main id="paper-lab" className="mx-auto max-w-5xl space-y-5 px-4 py-6 sm:px-6">
    <style jsx global>{`@media print {
  body:has(#paper-lab){background:white!important;color:#101820!important}
  body:has(#paper-lab) header.sticky, body:has(#paper-lab) footer {display:none!important}
  #paper-lab section,#paper-lab section div{box-shadow:none!important;color:#101820!important}
  #paper-lab section{background:white!important;border:1px solid #aaa!important}
  #paper-lab h1,#paper-lab h2,#paper-lab p,#paper-lab dd,#paper-lab dt,#paper-lab th,#paper-lab td,#paper-lab li,#paper-lab span{color:#101820!important}
  #paper-lab .overflow-x-auto{overflow:visible!important}
}`}</style>
    <header className="space-y-2">
      <p className="text-[11px] font-medium uppercase tracking-[0.18em] text-risk">QuantAI / offline replay evidence</p>
      <h1 className="text-3xl font-semibold tracking-tight text-mist sm:text-4xl">Paper Lab</h1>
      <p className="max-w-3xl text-sm leading-relaxed text-muted">Inspect the exact synthetic M1080 aggregate paper-simulation receipt. This is a read-only replay viewer, not a broker terminal: no orders, market connectivity, credentials, cash deposits or execution actions.</p>
      <div className="flex flex-wrap gap-2"><Badge tone="teal">Offline fixture only</Badge><Badge tone="muted">No broker or account</Badge><Badge tone="amber">Not market evidence</Badge></div>
    </header>
    <div className="print:hidden">
      <Panel title="Independent receipt pin" subtitle="Bundled aggregate, or choose an exact local copy of the same pinned M1080 receipt. Arbitrary receipt inputs are not accepted.">
        <p className="break-all num text-xs text-muted">{PAPER_PIN}</p>
        <label htmlFor="paper-receipt" className="mt-3 block text-sm font-medium text-mist">Verify a local aggregate receipt (JSON, ≤ 128 KiB)</label>
        <input id="paper-receipt" ref={fileInput} type="file" accept=".json,application/json" disabled={busy} onChange={e=>importFile(e.target.files)}
          className="mt-2 block w-full min-w-0 text-sm text-muted file:mr-2 file:rounded file:border-0 file:bg-risk/20 file:px-2 file:py-1 file:text-risk disabled:opacity-50"/>
        <div className="mt-3 flex flex-wrap gap-2">
          <Button onClick={()=>void load(async()=>demoPaperBytes())} disabled={busy}>Load pinned demo</Button>
          <Button variant="ghost" onClick={clear}>Clear / cancel</Button>
        </div>
        <p role="status" aria-live="polite" className="mt-3 text-sm text-risk">{status}</p>
        {error&&<p role="alert" className="mt-2 rounded border border-alert/50 bg-alert/10 p-3 text-sm text-red-300">{error} No result was retained.</p>}
      </Panel>
    </div>
    {verified&&receipt&&s&&current&&<div id="paper-report" className="space-y-5">
      <Panel title="Verified synthetic result" subtitle="Exact replay aggregate; source hashes bind bytes, not real-market truth." right={<Badge tone="amber">{s.halted?"Halted":"Not halted"}</Badge>}>
        <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3">
          <Metric label="Initial cash" value={usd(s.initial_cash_cents)}/>
          <Metric label="Ending cash" value={usd(s.ending_cash_cents)}/>
          <Metric label="Ending bid-marked NAV" value={usd(s.ending_bid_nav_cents)} caption={s.all_held_marks_fresh?"All held marks fresh in fixture":"Unavailable: stale/missing held marks"}/>
          <Metric label="Peak reserved cash" value={usd(s.max_reserved_cash_cents)}/>
          <Metric label="Fees" value={usd(s.fees_cents)}/>
          <Metric label="Fill events" value={String(s.fill_events)} caption={s.filled_lots+" lots filled"}/>
        </dl>
        <p className="mt-3 text-xs text-muted">Bid-marked NAV is cash plus holdings marked at observed bid prices if fresh; it is not guaranteed executable value. Cents are USD cents, quantities are integer lots, and all numbers here describe only the supplied synthetic fixture.</p>
      </Panel>
      <Panel title="Ledger timeline" subtitle="Scrub the 18 aggregate event snapshots. The control never changes the simulation or places orders.">
        <LedgerChart rows={rows} selected={selected}/>
        <div className="mt-4 rounded-lg border border-white/10 p-3 print:hidden">
          <label htmlFor="paper-event" className="block text-sm text-mist">Event snapshot <span className="num">{current.event_ordinal} / {rows.length}</span></label>
          <input id="paper-event" type="range" min={1} max={rows.length} step={1} value={current.event_ordinal} onChange={e=>setSelected(Number(e.target.value)-1)}
            aria-valuetext={"Event "+current.event_ordinal+" of "+rows.length} className="mt-4 w-full"/>
          <div className="mt-3 flex flex-wrap gap-2"><Button variant="ghost" disabled={selected===0} onClick={()=>setSelected(i=>i-1)}>Previous</Button><Button variant="ghost" disabled={selected===rows.length-1} onClick={()=>setSelected(i=>i+1)}>Next</Button></div>
        </div>
        <dl aria-live="polite" className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4 print:hidden">
          <Metric label="Event cash" value={usd(current.cash_cents)}/>
          <Metric label="Reserved" value={usd(current.reserved_cash_cents)}/>
          <Metric label="Unreserved cash" value={usd(current.cash_cents-current.reserved_cash_cents)}/>
          <Metric label="Bid-marked NAV" value={usd(current.bid_nav_cents)}/>
          <Metric label="Cumulative fills (lots)" value={String(current.filled_lots)}/>
          <Metric label="Cumulative fees" value={usd(current.fees_cents)}/>
          <Metric label="Open orders" value={String(current.open_orders)}/>
          <Metric label="Halt" value={current.halted?"Active":"Not active"}/>
        </dl>
        <div className="mt-4 overflow-x-auto" tabIndex={0} role="region" aria-label="Scrollable exact aggregate timeline">
          <table className="data" aria-label="Exact aggregate event snapshot table">
            <thead><tr><th>Event</th><th className="num">Cash</th><th className="num">Reserve</th><th className="num">Bid NAV</th><th className="num">Lots filled</th><th className="num">Fees</th><th className="num">Open</th><th>Halt</th></tr></thead>
            <tbody>{rows.map((t,i)=><tr key={t.event_ordinal} className={i===selected?"bg-white/[0.06]":""} aria-current={i===selected?"true":undefined}>
              <td>{t.event_ordinal}</td><td className="num">{usd(t.cash_cents)}</td><td className="num">{usd(t.reserved_cash_cents)}</td><td className="num">{usd(t.bid_nav_cents)}</td>
              <td className="num">{t.filled_lots}</td><td className="num">{usd(t.fees_cents)}</td><td className="num">{t.open_orders}</td><td>{t.halted?"Yes":"No"}</td>
            </tr>)}</tbody>
          </table>
        </div>
      </Panel>
      <Panel title="Order and safety reconciliation" subtitle="Aggregate states and quantities; not an order ledger or an execution quality assessment.">
        <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3">
          {Object.entries(s.states).map(([name,count])=><Metric key={name} label={name+" orders"} value={String(count)}/>)}
        </dl>
        <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3">
          <Metric label="Requested lots" value={String(s.requested_lots)}/>
          <Metric label="Rejected lots" value={String(s.rejected_lots)}/>
          <Metric label="Closed unfilled lots" value={String(s.closed_unfilled_lots)}/>
          <Metric label="Open unfilled lots" value={String(s.open_unfilled_lots)}/>
          <Metric label="Duplicate commands" value={String(s.duplicate_commands)}/>
          <Metric label="Stale quotes" value={String(s.stale_quotes)}/>
          <Metric label="Risk-blocked buy attempts" value={String(s.risk_blocked_buy_attempts)}/>
          <Metric label="Rejected cancellations" value={String(s.cancel_rejections)}/>
          <Metric label="Held instruments" value={String(s.held_instrument_count)}/>
        </dl>
        <dl className="mt-4 space-y-2 text-sm text-muted">
          <div><dt>Cash equation</dt><dd className="num break-words text-mist">{usd(s.initial_cash_cents)} − {usd(s.principal_buy_cents)} + {usd(s.principal_sell_cents)} − {usd(s.fees_cents)} = {usd(s.ending_cash_cents)}</dd></div>
          <div><dt>Lot partition</dt><dd className="num text-mist">{s.requested_lots} requested = {s.filled_lots} filled + {s.rejected_lots} rejected + {s.closed_unfilled_lots} closed unfilled + {s.open_unfilled_lots} open unfilled</dd></div>
          <div><dt>Engine-reported residuals</dt><dd className="num text-mist">{s.cash_residual_cents} cents cash; {s.max_position_residual_lots} lots maximum position residual</dd></div>
          <div><dt>Halt</dt><dd className="text-mist">{firstHalt?"First observed at event "+firstHalt.event_ordinal+". No open reservation or further fills after the halt.":"No observed halt."} No liquidation instruction.</dd></div>
        </dl>
      </Panel>
      <Panel title="Source commitments & scope" subtitle="Browser verification reconciles aggregate equations and pins; Python CLI can independently replay the separately pinned fixture.">
        <div className="space-y-3 text-xs text-muted">
          <p>Aggregate file SHA-256 <span className="num block break-all text-mist">{verified.file_sha256}</span></p>
          <p>Receipt body SHA-256 <span className="num block break-all text-mist">{receipt.receipt_sha256}</span></p>
          <p>Fixture body SHA-256 <span className="num block break-all text-mist">{PAPER_FIXTURE_BODY_PIN}</span></p>
          <p>Fixture file SHA-256 <span className="num block break-all text-mist">{PAPER_FIXTURE_FILE_PIN}</span></p>
          <p>{verified.byte_count} verified bytes. Digest is a byte-identity commitment, not authorization, authenticity or validation of real financial performance. No order IDs, symbols, prices, credentials or raw events are included.</p>
        </div>
        <p className="mt-3 text-sm text-muted">{receipt.scope}</p>
        <div className="mt-4 flex flex-wrap gap-2 print:hidden">
          <Button onClick={()=>saveReceipt(verified.text)}>Download verified aggregate JSON</Button>
          <Button variant="ghost" onClick={()=>window.print()}>Print report</Button>
        </div>
      </Panel>
    </div>}
  </main>;
}
