"use client";
import {useEffect,useRef,useState} from "react";
import {Badge,Button,Panel} from "@/components/Ui";
import {CURRENCIES,ECB_CALENDAR,ECB_POLICY,ECB_REFERENCE,ECB_URL,ecbHeadlineState,fetchECB,referenceAge,reviewECBFile,MAX_BYTES,type ECBSnapshot} from "@/lib/ecbCurrent";

const HEADLINE_LABELS = {dated_reference:"Dated reference",next_release_not_due:"Next normal release not due",publication_window:"Publication window · newer not observed",scheduled_update_not_observed:"Scheduled update not observed",calendar_unverified:"Publication calendar unverified",invalid_observation:"Observation date inconsistent",capture_expired:"Refresh required",local_historical:"Local historical record"} as const;

function download(name:string,blob:Blob){
 const url=URL.createObjectURL(blob);const a=document.createElement("a");a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
export default function OfficialFXReference(){
 const [snapshot,setSnapshot]=useState<ECBSnapshot|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState(""),[now,setNow]=useState<Date|null>(null);
 const [file,setFile]=useState<File|null>(null),[pin,setPin]=useState(""),[fileKey,setFileKey]=useState(0);
 const gen=useRef(0),active=useRef<AbortController|null>(null),lastRequest=useRef(0);
 useEffect(()=>{const timer=setInterval(()=>setNow(new Date()),30000);return()=>{clearInterval(timer);gen.current++;active.current?.abort();};},[]);
 function clear(){gen.current++;active.current?.abort();active.current=null;setSnapshot(null);setError("");setBusy(false);setFile(null);setPin("");setFileKey(x=>x+1);}
 async function refresh(){
  if(busy)return;
  if(Date.now()-lastRequest.current<30000){setError("Wait 30 seconds between ECB requests.");return;}
  lastRequest.current=Date.now();const job=++gen.current;
  active.current?.abort();const ctrl=new AbortController();active.current=ctrl;setSnapshot(null);setError("");setBusy(true);
  const timeout=setTimeout(()=>ctrl.abort(),15000);
  try{const result=await fetchECB(ctrl.signal);if(ctrl.signal.aborted)throw Error("Refresh cancelled.");if(gen.current===job){setSnapshot(result);setNow(new Date());}}
  catch(e){if(gen.current===job)setError(ctrl.signal.aborted?"Refresh timed out. No result retained.":e instanceof TypeError?"Official ECB connection failed. Check the connection or use a pinned local CSV.":(e instanceof Error?e.message:"ECB refresh failed."));}
  finally{clearTimeout(timeout);if(gen.current===job){active.current=null;setBusy(false);}}
 }
 async function importLocal(){
  if(!file||busy||! /^[a-f0-9]{64}$/.test(pin))return;
  const job=++gen.current;active.current?.abort();setSnapshot(null);setError("");setBusy(true);
  try{
   if(file.size<1||file.size>MAX_BYTES)throw Error("Choose a nonempty CSV at most 32 KiB.");
   const result=await reviewECBFile(new Uint8Array(await file.arrayBuffer()),pin);
   if(gen.current===job){setSnapshot(result);setNow(new Date());setFile(null);setPin("");setFileKey(x=>x+1);}
  }catch(e){if(gen.current===job)setError(e instanceof Error?e.message:"Local source rejected.");}
  finally{if(gen.current===job)setBusy(false);}
 }
 const expired=!!(snapshot&&now&&(now.getTime()-Date.parse(snapshot.retrievedUtc)>15*60000||now.getTime()<Date.parse(snapshot.retrievedUtc)));
 return <Panel title="Officially published FX reference" subtitle="Latest available ECB daily observations. Separate from the generated market tape, not streaming prices or an executable FX quote.">
  <Badge tone={snapshot?.mode==="local_pinned_csv"?"amber":"teal"}>{snapshot?.mode==="local_pinned_csv"?"Declared ECB CSV · origin unverified":"Source: ECB statistics"}</Badge>
  <p className="mt-3 text-sm text-muted">Four currencies per euro, up to five published dates each. Refresh sends one direct, keyless HTTPS request to the ECB only; no portfolio or credentials are sent. The ECB may revise data or skip closed days. Rates are for information, not transaction pricing. Publication status uses the published TARGET calendar (2026–2028), the usual 16:00 Frankfurt time release and a local 30-minute grace period, not a guaranteed release time. A capture must still be at most 15 minutes old.</p>
  <div className="mt-3 flex flex-wrap gap-2 print:hidden"><Button className="min-h-11" disabled={busy} onClick={()=>void refresh()}>{busy?"Working…":"Refresh official FX reference"}</Button><Button variant="ghost" onClick={clear}>Clear FX reference</Button></div>
  <p role="status" className="mt-3 text-sm text-muted">{busy?"Reading or validating source bytes.":snapshot?(snapshot.mode==="official_https"?"ECB response checked locally.":"Pinned local CSV checked; origin not authenticated.") : "No official observations loaded."}</p>
  {error&&<p role="alert" className="mt-2 text-sm text-red-300">{error}</p>}
  <details className="mt-3 rounded border border-white/10 p-3"><summary className="cursor-pointer text-sm font-semibold text-mist">Offline / blocked connection fallback</summary>
   <p className="mt-2 text-sm text-muted">Import a separately obtained original ECB CSV, with an independently supplied digest. The app checks bytes and series metadata, not the origin. This is a local historical review, never labeled an official HTTPS retrieval.</p>
   <div className="mt-2 grid gap-3 sm:grid-cols-2">
    <label className="min-w-0 text-sm text-muted">ECB CSV file<input key={fileKey} aria-label="ECB CSV file" className="mt-1 block w-full min-w-0" type="file" accept=".csv,text/csv" disabled={busy} onChange={e=>{setFile(e.target.files?.[0]??null);setSnapshot(null);setError("");}}/></label>
    <label className="min-w-0 text-sm text-muted">Independent SHA-256<input aria-label="Independent ECB CSV SHA-256" className="mt-1 block w-full rounded border border-white/10 bg-ink-900 p-2 text-mist" maxLength={64} autoComplete="off" spellCheck={false} value={pin} disabled={busy} onChange={e=>{setPin(e.target.value);setSnapshot(null);setError("");}}/></label>
   </div>
   <Button className="mt-2" variant="ghost" disabled={busy||!file||! /^[a-f0-9]{64}$/.test(pin)} onClick={()=>void importLocal()}>Review pinned local FX CSV</Button>
  </details>
  {snapshot&&now&&<>
   <p className="mt-2 text-xs text-muted">{snapshot.mode==="official_https"?"Device receipt UTC":"Local import UTC (not source receipt)"}: {snapshot.retrievedUtc}. Historical publication timestamps and clock accuracy are not independently authenticated.</p>
   {expired&&<p role="alert" className="mt-2 text-sm text-risk">Refresh required: the captured response is older than 15 minutes or the device clock moved backwards.</p>}
   <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">{CURRENCIES.map(currency=>{
    const rows=snapshot.rows.filter(r=>r.currency===currency),latest=rows[rows.length-1],age=referenceAge(latest.day,now);
    const headline=ecbHeadlineState(snapshot.mode,snapshot.retrievedUtc,latest.day,now);
    const fresh=headline==="dated_reference"||headline==="next_release_not_due"||headline==="publication_window";
    return <article className="min-w-0 rounded-lg border border-white/10 bg-ink-900/60 p-3" key={currency}>
     <h3 className="text-sm font-semibold text-mist">{currency} per EUR</h3><Badge tone={fresh&&headline!=="publication_window"?"teal":"amber"}>{HEADLINE_LABELS[headline]}</Badge>
     <p className="mt-2 text-xl font-semibold text-mist num">{fresh?latest.rate:"Withheld"}</p>{snapshot.mode==="local_pinned_csv"&&<p className="mt-1 text-xs text-muted">Latest imported historical value: <span className="num">{latest.rate}</span></p>}
     <p className="text-xs text-muted">{latest.day}; {age>=0?age+" calendar days": "clock inconsistent"} before device UTC date</p>
     <details className="mt-3"><summary className="cursor-pointer text-sm text-muted">Published dates</summary><dl className="mt-2 space-y-1 text-sm">{rows.map(r=><div key={r.day} className="flex justify-between gap-2"><dt>{r.day}</dt><dd className="num">{r.rate}</dd></div>)}</dl></details>
    </article>;
   })}</div>
   <p className="mt-3 break-all text-xs text-muted">{snapshot.mode==="official_https"?"Original response":"Local CSV"} SHA-256: {snapshot.sha256}</p>
   <div className="mt-3 flex flex-wrap gap-2 print:hidden">
    <Button variant="ghost" onClick={()=>download(snapshot.mode==="official_https"?"ECB-statistics-reference-original.csv":"declared-ECB-reference-pinned-local.csv",new Blob([new Uint8Array(snapshot.raw)],{type:"text/csv"}))}>Export original ECB CSV</Button>
    <Button variant="ghost" onClick={()=>download("ECB-statistics-reference-receipt.json",new Blob([JSON.stringify({source:snapshot.mode==="official_https"?"ECB statistics":"User-declared ECB CSV; origin not authenticated",mode:snapshot.mode,url:ECB_URL,policy:ECB_POLICY,retrieved_utc:snapshot.mode==="official_https"?snapshot.retrievedUtc:null,imported_utc:snapshot.mode==="local_pinned_csv"?snapshot.retrievedUtc:null,sha256:snapshot.sha256,bytes:snapshot.raw.length,scope:"Daily published reference, not executable price or historical availability proof"},null,2)+"\n"],{type:"application/json"}))}>Export provenance receipt</Button>
   </div>
  </>}
  <p className="mt-3 text-xs text-muted">Source: ECB statistics. <a href={ECB_REFERENCE} target="_blank" rel="noreferrer" className="underline">Reference rate methodology</a> · <a href={ECB_POLICY} target="_blank" rel="noreferrer" className="underline">Reuse policy</a> · <a href={ECB_CALENDAR} target="_blank" rel="noreferrer" className="underline">TARGET calendar</a>. Original CSV is unmodified; refresh is opt-in and never runs in the background. Export support depends on the host browser.</p>
 </Panel>;
}
