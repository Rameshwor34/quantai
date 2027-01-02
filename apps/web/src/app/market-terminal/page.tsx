"use client";
import Link from "next/link";
import {useMemo,useRef,useState} from "react";
import {Badge,Button,Panel,StatTile} from "@/components/Ui";
import OfficialFXReference from "@/components/OfficialFXReference";
import NRBReferenceFx from "@/components/NRBReferenceFx";
import TreasuryCurveLocal from "@/components/TreasuryCurveLocal";
import MarketObservedBars from "@/components/MarketObservedBars";
import MarketRecoveryRehearsal from "@/components/MarketRecoveryRehearsal";
import {generatedTape,parseTape,TAPE_MAX_BYTES,tapeCutoffs,tapeSnapshot,formatTicks,type Tape,type TapeView,type TapeStatus} from "@/lib/marketTape";

const statusLabel:Record<TapeStatus,string>={no_observation:"No observation",within_declared_age:"Within replay age limit",stale:"Stale — withheld",sequence_gap:"Sequence gap — withheld",conflicting_duplicate:"Conflict — withheld",out_of_order:"Out of order — withheld"};
const tone=(s:TapeStatus)=>s==="within_declared_age"?"teal":s==="no_observation"?"muted":"amber";
const groupLabel={crypto:"Crypto research",us_equity:"US equity",nepal_equity:"Nepal equity",index_reference:"Index reference"};
function Trace({view}:{view:TapeView}){
 const rows=view.accepted;
 const values=rows.map(x=>Number(x.priceTicks));
 const lo=Math.min(...values),hi=Math.max(...values),span=Math.max(hi-lo,1);
 const points=values.map((p,i)=>[24+i*312/Math.max(values.length-1,1),112-(p-lo)/span*88]);
 return <div className="rounded-lg border border-white/10 bg-ink-900/70 p-3">
  {rows.length?<><svg className="w-full max-h-64" viewBox="0 0 360 136" role="img" aria-label={"Accepted observation trace for "+view.instrument.display}>
   {[24,68,112].map(y=><line key={y} x1="24" x2="336" y1={y} y2={y} stroke="#354b57" strokeDasharray="3 5"/>)}
   <polyline fill="none" stroke="#2dd4bf" strokeWidth="2.6" points={points.map(p=>p.join(",")).join(" ")}/>
   <circle cx={points[points.length-1][0]} cy={points[points.length-1][1]} r="3.5" fill="#f5b642"/>
  </svg><div className="flex flex-wrap justify-between gap-2 text-xs text-muted"><span>Low {formatTicks(String(lo),view.instrument.decimals)}</span><span>High {formatTicks(String(hi),view.instrument.decimals)} {view.instrument.unit}</span></div>
  <p className="mt-2 text-xs text-muted">Accepted prefix in sequence order, not a time-scaled chart or complete market history. No interpolation across a gap.</p></>:<p className="text-sm text-muted">No accepted sample at this cutoff.</p>}
 </div>;
}
export default function MarketTerminal(){
 const [tape,setTape]=useState<Tape|null>(null),[mode,setMode]=useState<"generated"|"private">("generated"),[cutoff,setCutoff]=useState(0),[active,setActive]=useState(""),[query,setQuery]=useState(""),[error,setError]=useState(""),[allowed,setAllowed]=useState(false),[busy,setBusy]=useState(false),[file,setFile]=useState<File|null>(null);
 const fileRef=useRef<HTMLInputElement>(null),generation=useRef(0);
 const cuts=useMemo(()=>tape?tapeCutoffs(tape):[],[tape]);
 const views=useMemo(()=>tape&&cuts[cutoff]?tapeSnapshot(tape,cuts[cutoff]):[],[tape,cuts,cutoff]);
 const selected=views.find(x=>x.instrument.id===active);
 const visible=views.filter(x=>(x.instrument.display+" "+x.instrument.id+" "+groupLabel[x.instrument.market]+" "+x.instrument.venue).toLowerCase().includes(query.toLowerCase()));
 const total=views.reduce((s,v)=>s+v.eligible,0);
 function reset(){generation.current++;setTape(null);setActive("");setCutoff(0);setError("");setBusy(false);setFile(null);setAllowed(false);if(fileRef.current)fileRef.current.value="";}
 function apply(t:Tape,m:"generated"|"private"){setTape(t);setMode(m);setActive(t.instruments[0].id);setCutoff(0);setQuery("");}
 function demo(){reset();apply(generatedTape(),"generated");}
 async function read(){
  if(!file||!allowed||busy)return;const n=++generation.current;setTape(null);setActive("");setError("");setBusy(true);
  try{if(file.size<1||file.size>TAPE_MAX_BYTES)throw Error("Choose a nonempty JSON tape at most 384 KiB.");
   const bytes=await file.arrayBuffer();if(n!==generation.current)return;
   const raw=new TextDecoder("utf-8",{fatal:true}).decode(bytes);apply(parseTape(raw),"private");
  }catch(e){if(n===generation.current)setError(e instanceof Error?e.message:"Import failed.");}
  finally{if(n===generation.current)setBusy(false);}
 }
 return <main id="market-terminal-workspace" className="mx-auto max-w-7xl space-y-5 px-4 py-3 sm:px-6 sm:py-6">
  <section className="rounded-xl border border-risk/30 bg-ink-850 p-3 sm:p-6">
   <div className="flex flex-wrap items-center justify-between gap-1.5 sm:gap-2"><h1 className="text-2xl font-semibold text-mist sm:text-4xl">Market Terminal</h1><Badge tone="amber">Read-only · no streaming trade feed</Badge></div>
   <div className="mt-2 flex flex-wrap gap-2 print:hidden sm:mt-4"><Button className="min-h-11" onClick={demo}>Load generated tape</Button><Button className="min-h-11" variant="ghost" onClick={reset}>Clear</Button><Link href="/market-intake/" className="min-h-11 rounded border border-white/15 px-3 py-2 text-sm text-mist">Audit OHLCV files</Link></div>
   <p className="mt-3 text-xs font-semibold uppercase tracking-widest text-risk">Market intelligence / replay</p><p className="mt-1 text-sm text-muted">Inspect recorded market observations and separately review daily FX and Treasury context, not live executable quotes.</p>
   <p className="mt-2 max-w-3xl text-sm leading-relaxed text-muted">Replay a fictional multi-market tape by information time, inspect sequence gaps and stale values, or import an authorized local capture. Market tapes are not streamed, traded, uploaded or stored by this tool. The separate opt-in ECB reference is retrieved directly from its publisher; Treasury XML is reviewed privately from a pinned local file.</p>
  </section>
  <Panel title="1. Evidence clock" subtitle="Replay cutoff uses receipt time; age uses event time. Declared clocks are not source authentication.">
   {!tape?<p className="text-sm text-muted">No tape loaded. All market observations withheld. Load the fictional example or an authorized local JSON tape below.</p>:<>
    <div className="flex flex-wrap items-center gap-2"><Badge tone={mode==="generated"?"amber":"muted"}>{mode==="generated"?"Fictional generated prices":"Private user-declared capture"}</Badge><span className="text-xs text-muted">Age threshold: {tape.declaredMaxAgeSeconds} seconds</span></div>
    {cuts.length?<><label htmlFor="terminal-cutoff" className="mt-3 block text-sm font-semibold text-mist">As-of UTC: <span className="num">{cuts[cutoff]}</span></label><input id="terminal-cutoff" type="range" min={0} max={cuts.length-1} step={1} value={cutoff} onChange={e=>setCutoff(Number(e.target.value))} className="mt-2 w-full accent-risk"/>
     <div className="mt-2 flex flex-wrap gap-2"><Button variant="ghost" disabled={cutoff===0} onClick={()=>setCutoff(0)}>First receipt</Button><Button variant="ghost" disabled={cutoff===cuts.length-1} onClick={()=>setCutoff(v=>Math.min(v+1,cuts.length-1))}>Next receipt</Button><Button variant="ghost" disabled={cutoff===cuts.length-1} onClick={()=>setCutoff(cuts.length-1)}>Age-out scenario</Button></div>
     <p className="mt-2 text-xs text-muted">The final cutoff advances the replay clock only; it is not an observed market event.</p></>:<p className="mt-2 text-sm text-muted">This declared tape contains no events.</p>}
    <div className="mt-4 grid grid-cols-2 gap-2 lg:grid-cols-4"><StatTile label="Instruments" value={tape.instruments.length}/><StatTile label="Eligible events" value={total}/><StatTile label="Not yet received" value={tape.events.length-total}/><StatTile label="Within age limit" value={views.filter(v=>v.status==="within_declared_age").length}/></div>
   </>}
  </Panel>
  {tape&&<div className="grid gap-4 lg:grid-cols-[1fr_1.6fr] print:hidden">
   <Panel title="2. Watchlist" subtitle="Select a venue-specific instrument or index observation. No cross-venue price consolidation.">
    <label className="block text-xs text-muted">Filter watchlist<input value={query} onChange={e=>setQuery(e.target.value)} className="mt-1 w-full min-w-0 rounded border border-white/15 bg-ink-900 p-2 text-mist" placeholder="Search instrument or market"/></label>
    <div className="mt-3 space-y-2">{visible.map(v=><button key={v.instrument.id} type="button" aria-pressed={active===v.instrument.id} onClick={()=>setActive(v.instrument.id)} className={"w-full rounded-lg border p-3 text-left focus-visible:outline focus-visible:outline-2 focus-visible:outline-money "+(active===v.instrument.id?"border-risk/60 bg-risk/10":"border-white/10 bg-ink-900/60")}><span className="block break-words font-semibold text-mist">{v.instrument.display}</span><span className="mt-1 block break-words text-xs text-muted">{groupLabel[v.instrument.market]} · {v.instrument.venue} · {v.instrument.source}</span><span className="mt-2 flex flex-wrap items-center justify-between gap-2"><Badge tone={tone(v.status)}>{statusLabel[v.status]}</Badge><span className="num text-sm text-mist">{v.status==="within_declared_age"?formatTicks(v.accepted[v.accepted.length-1].priceTicks,v.instrument.decimals)+" "+v.instrument.unit:"—"}</span></span></button>)}</div>{!visible.length&&<p className="mt-3 text-sm text-muted">No matching instruments at this cutoff.</p>}
   </Panel>
   <Panel title="3. Instrument evidence" subtitle="Accepted prefix and explicit quality state; not a buy/sell signal.">
    {selected?<><div className="flex flex-wrap items-start justify-between gap-2"><h2 className="break-words text-xl font-semibold text-mist">{selected.instrument.display}</h2><Badge tone={tone(selected.status)}>{statusLabel[selected.status]}</Badge></div>
    <div className="mt-3 grid grid-cols-2 gap-2"><StatTile label="Accepted" value={selected.accepted.length}/><StatTile label="Exact duplicates" value={selected.duplicates}/><StatTile label="Withheld" value={selected.withheld}/><StatTile label="Age in replay" value={selected.ageSeconds===null?"—":selected.ageSeconds+"s"}/></div>
    <div className="mt-3"><Trace view={selected}/></div>
    <MarketObservedBars key={selected.instrument.id} view={selected} cutoffUtc={cuts[cutoff]}/>
    <p className="mt-3 text-sm text-muted">{selected.status==="sequence_gap"?"At least "+selected.missingMinimum+" sequence position(s) were missing at the first gap; further events remain withheld until a separately declared capture.":selected.status==="stale"?"The accepted prefix remains historical, but its last value is withheld from the watchlist.":selected.status==="conflicting_duplicate"||selected.status==="out_of_order"?"Conflicting or out-of-order evidence quarantines remaining events.":"No quote, volume, executable price, liquidity, order book or return is inferred."}</p>
    <details className="mt-3 rounded border border-white/10 p-3"><summary className="cursor-pointer text-sm font-semibold text-mist">Inspect accepted event and receipt clocks</summary><div className="mt-2 overflow-x-auto" tabIndex={0} aria-label="Accepted event table">
     <table className="w-full text-left text-xs text-muted"><caption className="mb-2 text-left">Last 20 accepted observed events; all are historical at replay cutoff.</caption><thead><tr><th scope="col" className="p-2">Seq.</th><th scope="col" className="p-2">Event UTC</th><th scope="col" className="p-2">Receipt UTC</th><th scope="col" className="p-2">Price ({selected.instrument.unit})</th></tr></thead><tbody>{selected.accepted.slice(-20).map(x=><tr key={x.sequence} className="border-t border-white/10"><td className="p-2">{x.sequence}</td><td className="whitespace-nowrap p-2">{x.eventUtc}</td><td className="whitespace-nowrap p-2">{x.receivedUtc}</td><td className="p-2 num">{formatTicks(x.priceTicks,selected.instrument.decimals)}</td></tr>)}</tbody></table></div></details></>:<p className="text-sm text-muted">No instrument observation available.</p>}
   </Panel>
  </div>}
  <Panel title="4. Private capture intake" subtitle="Local only, bounded schema, explicit rights declaration. No credentials or actual customer data needed." className="print:hidden">
    <label className="block text-sm text-muted">Authorized JSON tape (384 KiB max)<input ref={fileRef} type="file" accept=".json,application/json" disabled={busy} onChange={e=>{generation.current++;setTape(null);setActive("");setError("");setAllowed(false);setBusy(false);setFile(e.target.files?.[0]??null);}} className="mt-2 block w-full min-w-0 text-sm text-mist"/></label>
    <label className="mt-3 block text-sm text-muted"><input type="checkbox" checked={allowed} onChange={e=>setAllowed(e.target.checked)} disabled={busy}/> I am authorized to analyze these data locally and have declared the session, instrument identities, units, sequence origins and UTC event/receipt clocks.</label>
    <div className="mt-3 flex flex-wrap gap-2"><Button disabled={!allowed||!file||busy} onClick={()=>void read()}>Review local capture</Button><Button variant="ghost" onClick={reset}>Discard capture</Button></div>{error&&<p role="alert" className="mt-3 text-sm text-red-300">{error} No result retained.</p>}
    <details className="mt-4 rounded border border-white/10 p-3"><summary className="cursor-pointer text-sm font-semibold text-mist">File contract and limits</summary><p className="mt-2 text-sm text-muted">Version quantai.market-tape.v1. One declared capture session, up to 32 instruments and 1,600 ticks. Each instrument declares ID, market class, display, venue, source, kind (trade or index_value), unit, decimals and firstSequence. Each observation declares instrument, sequence, eventUtc, receivedUtc and positive integer priceTicks as a string. This first version cannot resume after an anomaly; new captures require independent provenance review.</p><p className="mt-2 text-sm text-muted">No public-feed rights or market-data licensing is inferred from successful import. Real trading, wallet and brokerage actions are absent. Clearing or leaving removes UI state, not secure erasure.</p></details>
  </Panel>
  <MarketRecoveryRehearsal/>
  <OfficialFXReference/>
  <NRBReferenceFx/>
  <TreasuryCurveLocal/>
  <Panel title="6. Next streaming market integrations" subtitle="Not connected. Free access alone does not permit commercial redistribution. Before an adapter ships, verify data entitlement, publication rights, timestamps, sequence behavior and recovery."><div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">{["Bitcoin market data","S&P 500 index","US listed shares","NEPSE secondary market"].map(x=><article key={x} className="rounded border border-white/10 p-3"><h3 className="text-sm font-semibold text-mist">{x}</h3><p className="mt-2 text-xs text-muted">Provider and publication rights unverified.</p><Badge tone="muted">Not connected</Badge></article>)}</div></Panel>
 </main>;
}
