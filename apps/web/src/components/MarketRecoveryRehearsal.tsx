"use client";

import {useState} from "react";
import {Badge,Button,Panel} from "@/components/Ui";
import {formatTicks} from "@/lib/marketTape";
import evidence from "../../../../reports/product_market_recovery_demo_review.json";

const stages=[
 "Before connection","Buffering before anchor","First pinned anchor + buffered ticks","Index joins",
 "Equity sequence gap","Late missing tick cannot repair gap","New connection awaits anchor",
 "Old connection ignored; new delta buffered","New pinned anchor + recovered suffix",
 "Equity disconnects","Index ages out",
] as const;
const statusText:Record<string,string>={
 not_connected:"Not connected", awaiting_snapshot:"Awaiting pinned snapshot",
 continuous:"Contiguous after snapshot",withheld:"Withheld",stale:"Stale — withheld",
};
const reasonText:Record<string,string>={
 no_connection:"No connection has been declared.",
 connection_needs_pinned_anchor:"A connection alone never makes a price current.",
 pinned_anchor_and_contiguous_suffix:"A pinned latest-observation anchor and its contiguous suffix are admitted.",
 gap_or_event_clock_reversal:"A gap or reversed event clock blocks current observations until a new epoch.",
 disconnected:"Disconnected; no current observation is available.",
 observation_aged_out:"The last accepted observation exceeded the declared replay age.",
};

export default function MarketRecoveryRehearsal(){
 const [step,setStep]=useState(0);
 const frame=evidence.cutoffs[step];
 return <Panel title="5. Reconnect and gap recovery" subtitle="Interactive generated evidence · separate from your local capture">
  <div className="flex flex-wrap items-center gap-2"><Badge tone="amber">Fictional recovery rehearsal</Badge><span className="text-xs text-muted">11 frozen receipt cutoffs · 14 source frames</span></div>
  <p className="mt-3 max-w-3xl text-sm text-muted">Inspect how the system would withhold an unreliable observation, preserve an unaffected instrument, and resume only after a new pinned snapshot. These are precomputed Python replay results, not a live feed or a browser reconstruction of missing trades.</p>
  <div className="mt-4 rounded-lg border border-white/10 bg-ink-900/50 p-3 sm:p-4">
   <label htmlFor="recovery-step" className="block text-sm font-semibold text-mist">Recovery cutoff</label>
   <select id="recovery-step" value={step} onChange={e=>setStep(Number(e.target.value))} className="mt-2 min-h-11 w-full min-w-0 rounded border border-white/15 bg-ink-900 p-2 text-sm text-mist">
    {evidence.cutoffs.map((cut,i)=><option key={cut.cutoffUtc} value={i}>{cut.cutoffUtc.slice(11,19)} UTC · {stages[i]}</option>)}
   </select>
   <div className="mt-3 flex flex-wrap gap-2"><Button className="min-h-11" variant="ghost" disabled={step===0} onClick={()=>setStep(s=>Math.max(0,s-1))}>Previous cutoff</Button><Button className="min-h-11" disabled={step===evidence.cutoffs.length-1} onClick={()=>setStep(s=>Math.min(evidence.cutoffs.length-1,s+1))}>Next cutoff</Button><Button className="min-h-11" variant="ghost" onClick={()=>setStep(0)}>Reset rehearsal</Button></div>
   <div className="mt-4" role="status" aria-live="polite">
    <p className="text-xs text-muted">Step {step+1} of {evidence.cutoffs.length} · {frame.framesProcessed} frames received</p>
    <h3 className="mt-1 text-lg font-semibold text-mist">{stages[step]}</h3>
   </div>
  </div>
  <div className="mt-3 grid gap-3 md:grid-cols-2">
   {frame.instruments.map(x=><article key={x.id} aria-label={x.id==="A"?"Fictional equity recovery":"Fictional index recovery"} className="min-w-0 rounded-lg border border-white/10 bg-ink-900/50 p-3 sm:p-4">
    <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="font-semibold text-mist">{x.id==="A"?"Fictional equity":"Fictional index reference"}</h3><Badge tone={x.status==="continuous"?"teal":"amber"}>{statusText[x.status]??"Withheld"}</Badge></div>
    <p className="mt-3 text-xs text-muted">Current observation</p>
    <p className="num mt-1 break-words text-xl font-semibold text-mist">{x.currentObservation?formatTicks(x.currentObservation.priceTicks,x.decimals)+" "+x.unit:"— withheld"}</p>
    <p className="mt-2 text-sm text-muted">{reasonText[x.reason]??"The recorded state does not admit a current observation."}</p>
    <dl className="mt-4 grid grid-cols-2 gap-x-3 gap-y-2 text-xs">
     <div><dt className="text-muted">Epoch</dt><dd className="break-words text-mist">{x.epoch??"—"}</dd></div>
     <div><dt className="text-muted">Current sequence</dt><dd className="num text-mist">{x.currentObservation?.sequence??"—"}</dd></div>
     <div><dt className="text-muted">Latest anchor</dt><dd className="num text-mist">{x.snapshotAnchor?.sequence??"—"}</dd></div>
     <div><dt className="text-muted">Event age</dt><dd className="num text-mist">{x.currentObservation?x.currentObservation.ageSeconds+"s":"—"}</dd></div>
     <div><dt className="text-muted">Observed gaps</dt><dd className="num text-mist">{x.gapCount}</dd></div>
     <div><dt className="text-muted">Old-epoch frames ignored</dt><dd className="num text-mist">{x.ignoredOldEpoch}</dd></div>
    </dl>
   </article>)}
  </div>
  <details className="mt-3 rounded border border-white/10 p-3"><summary className="cursor-pointer text-sm font-semibold text-mist">Inspect generated evidence provenance</summary><p className="mt-2 text-sm text-muted">Raw fictional recording SHA-256 (not source authentication or a license):</p><p className="mt-1 break-all font-mono text-xs text-mist">{evidence.rawSha256}</p><p className="mt-2 text-xs text-muted">A snapshot anchor establishes only a new latest-observation boundary. No missing historical transactions, order book, provider rights, or executable prices are inferred.</p></details>
 </Panel>;
}
