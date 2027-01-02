"use client";
import {useMemo,useState} from "react";
import {Badge,Button,Panel,Select} from "@/components/Ui";
import {FIXTURE,METRIC_OPTIONS,PAIRED_REVISION,PAIRED_SOURCE,PAIRED_REPORT,evaluatePairedPolicy,metricResult,pairedWitnessText,type Metric} from "@/lib/pairedPolicyWitness";

const options=Array.from({length:9},(_,i)=>({value:i,label:String(i)}));
const fmt=(v:number|null)=>v===null?"undefined":(v>=0?"+":"")+v.toFixed(8);
const interval=(row:{min:number|null;max:number|null})=>row.min===null||row.max===null?"undefined":"["+fmt(row.min)+", "+fmt(row.max)+"]";
export default function PairedPolicyWorkbench(){
  const [lo,setLo]=useState(3),[hi,setHi]=useState(5);
  const [applied,setApplied]=useState({lo:3,hi:5});
  const [metric,setMetric]=useState<Metric>("f1");
  const [status,setStatus]=useState("Default generated range [3, 5] applied.");
  const stale=lo!==applied.lo||hi!==applied.hi;
  const report=useMemo(()=>evaluatePairedPolicy(applied.lo,applied.hi),[applied]);
  const current=!stale?metricResult(report,metric):null;
  function changeRange(side:"lo"|"hi",value:number){if(side==="lo")setLo(value);else setHi(value);setStatus("Range edited. Results and export withheld until applied.");}
  function apply(){if(lo>hi){setStatus("Invalid range: minimum cannot exceed maximum.");return;}setApplied({lo,hi});setStatus("Shared assignment range applied.");}
  function reset(){setLo(3);setHi(5);setApplied({lo:3,hi:5});setMetric("f1");setStatus("Reset to generated default range [3, 5].");}
  function download(){if(stale)return;const url=URL.createObjectURL(new Blob([pairedWitnessText(report,metric)],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="quantai-generated-paired-policy-witness.json";a.click();globalThis.setTimeout(()=>URL.revokeObjectURL(url),1000);}
  return <section id="paired-policy-workbench" className="mb-4 scroll-mt-24 space-y-4" aria-label="Generated paired policy uncertain labels witness">
    <Panel title="Shared unknown labels: paired A/B contrast" right={<Badge tone="amber">generated fixture only</Badge>} subtitle="Exact feasible assignments from the fixed two-stratum M600 generated overlap counts. This is not a real graph, operational policy comparison, H3 test or model training.">
      <p className="text-xs text-muted">The same unknown labels must apply to both A and B, rather than letting each policy choose different labels. Each of 12 generated nodes belongs to a fixed overlap cell; eight are unknown, two known positive and two known negative. A predicts positive in six, B in eight (B uses two more hypothetical reviews).</p>
      <p className="mt-2 text-xs text-muted">Pinned revision <span className="num break-all">{PAIRED_REVISION}</span> | <a href={PAIRED_SOURCE} target="_blank" rel="noopener noreferrer" className="text-money underline">Source fixture and independent Python bounds</a> | <a href={PAIRED_REPORT} target="_blank" rel="noopener noreferrer" className="text-money underline">M600 generated witness report</a>.</p>
      <div className="mt-3 overflow-x-auto" role="region" aria-label="Fixed generated A B overlap counts" tabIndex={0}><table className="data"><caption className="sr-only">Fixed generated counts in each stratum and prediction overlap</caption><thead><tr>{["Stratum","A predicted","B predicted","Known positive","Known negative","Unknown"].map(v=><th scope="col" key={v}>{v}</th>)}</tr></thead><tbody>{FIXTURE.flatMap(g=>g.cells.map(c=><tr key={g.name+c.a+c.b}><th scope="row">{g.name}</th><td>{c.a}</td><td>{c.b}</td><td>{c.known_positive}</td><td>{c.known_negative}</td><td>{c.unknown}</td></tr>))}</tbody></table></div>
      <div className="mt-3 grid gap-3 sm:grid-cols-3"><Select label="Minimum unknown positives" value={lo} options={options} onChange={v=>changeRange("lo",v)}/><Select label="Maximum unknown positives" value={hi} options={options} onChange={v=>changeRange("hi",v)}/><Select label="Contrast metric" value={metric} options={METRIC_OPTIONS.map(m=>({value:m.value,label:m.label}))} onChange={setMetric}/></div>
      <div className="mt-3 flex flex-wrap gap-2"><Button disabled={lo>hi} onClick={apply}>Apply shared positive range</Button><Button variant="ghost" onClick={reset}>Reset paired witness</Button><Button disabled={stale} onClick={download}>Download paired witness JSON</Button></div>
      {lo>hi?<p role="alert" className="mt-2 text-xs text-money">Invalid range: minimum exceeds maximum; no applied result.</p>:null}
      <p role="status" aria-live="polite" className="mt-2 text-xs text-muted">{status}</p>
      {current?<p className="mt-2 text-xs text-mist">Applied [{report.range.join(", ")}]: {report.feasible_assignments} feasible individual assignments; {report.feasible_pooled_count_configurations} distinct pooled count configurations. Counts are not probabilities or a prevalence estimate.</p>:null}
    </Panel>
    {current?<Panel title="Exact shared-assignment metric envelopes" subtitle="B minus A, not a decision rule. Equal-stratum macro averages stratum contrasts only when both are defined; pooled uses all nodes.">
      <div className="overflow-x-auto" role="region" aria-label="Selected paired and independent metric ranges" tabIndex={0}><table className="data"><caption className="sr-only">Selected metric envelopes under common or naive independent unknown labels</caption><thead><tr><th scope="col">Estimand</th><th scope="col">Conditional envelope</th><th scope="col">Defined / undefined assignments</th></tr></thead><tbody>
        {([["Pooled A",current.pooled_a],["Pooled B",current.pooled_b],["Exact pooled B minus A",current.paired_delta],["Exact equal-stratum macro B minus A",current.macro_paired_delta]] as const).map(([label,row])=><tr key={label}><th scope="row">{label}</th><td className="num whitespace-nowrap">{interval(row)}</td><td className="num">{row.defined_assignments} / {row.undefined_assignments}</td></tr>)}
        <tr><th scope="row">Naive independent pooled subtraction</th><td className="num whitespace-nowrap">{current.naive_independent_difference===null?"undefined":"["+current.naive_independent_difference.map(fmt).join(", ")+"]"}</td><td>Not a shared assignment</td></tr>
      </tbody></table></div>
      <p className="mt-3 text-xs text-mist">Pooled contrast: {current.direction}. Positive B−A means a larger metric, not necessarily better for false-positive/negative rates.</p>
      {current.paired_delta.min!==null&&current.paired_delta.max!==null&&current.naive_independent_difference?<div className="mt-3 space-y-2" role="group" aria-label="Shared versus naive range comparison">
        {([["Shared exact",current.paired_delta.min,current.paired_delta.max],["Naive independent",current.naive_independent_difference[0],current.naive_independent_difference[1]]] as const).map(([label,a,b])=>{
          const lower=Math.min(0,current.paired_delta.min!,current.naive_independent_difference![0]),upper=Math.max(0,current.paired_delta.max!,current.naive_independent_difference![1]),span=upper-lower||1;
          return <div key={label} className="rounded border border-white/10 p-2"><p className="text-xs text-muted">{label}: {fmt(a)} to {fmt(b)}</p><div aria-hidden="true" className="relative mt-2 h-3"><span className="absolute inset-y-0 w-px bg-white/40" style={{left:((0-lower)/span*100)+"%"}}/><span className="absolute top-1/2 h-0.5 bg-money" style={{left:((a-lower)/span*100)+"%",width:((b-a)/span*100)+"%"}}/></div></div>;
        })}<p className="text-xs text-muted">Bars show the same numeric axis for this metric; vertical line is zero. Not confidence intervals.</p>
      </div>:null}
      <h3 className="mt-4 text-sm font-medium text-mist">Exact pooled contrast by feasible unknown-positive count</h3>
      <div className="mt-2 overflow-x-auto" role="region" aria-label="Exact pooled contrast profile" tabIndex={0}><table className="data"><caption className="sr-only">Feasible integer shared unknown-positive counts and selected metric ranges</caption><thead><tr><th scope="col">Unknown positives</th><th scope="col">Assignments</th><th scope="col">Shared B minus A</th><th scope="col">Defined / undefined</th></tr></thead><tbody>{report.profiles.map(p=><tr key={p.unknown_positives}><th scope="row">{p.unknown_positives}</th><td>{p.assignments}</td><td className="num whitespace-nowrap">{interval(p.paired[metric])}</td><td>{p.paired[metric].defined_assignments} / {p.paired[metric].undefined_assignments}</td></tr>)}</tbody></table></div>
      <details className="mt-3 rounded border border-white/10 p-2"><summary className="cursor-pointer text-xs text-money">Representative exact endpoint count witnesses</summary>
        <p className="mt-2 text-xs text-muted">Unknown-positive counts in each overlap cell, ordered (A0,B0), (A0,B1), (A1,B0), (A1,B1). One representative per endpoint; no individual assignments or probabilities.</p>
        {([["Pooled minimum",current.paired_delta.min_witness],["Pooled maximum",current.paired_delta.max_witness],["Macro minimum",current.macro_paired_delta.min_witness],["Macro maximum",current.macro_paired_delta.max_witness]] as const).map(([label,w])=><p key={label} className="mt-2 text-xs text-muted">{label}: {w?"early ["+w.early.join(", ")+"]; late ["+w.late.join(", ")+"]":"undefined"}</p>)}
      </details>
      <p className="mt-3 text-xs text-muted">No assignment weights or probabilities are assumed. Undefined metrics would be counted separately, never converted to zero. Naive subtraction can include incompatible assignments; these conditional generated bounds are not operational policy recommendations or real graph calibration.</p>
    </Panel>:null}
  </section>;
}
