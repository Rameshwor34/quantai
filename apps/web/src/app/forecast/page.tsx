"use client";

import { useRef, useState, type DragEvent } from "react";
import { Badge, Button, Panel } from "@/components/Ui";
import {
  demoForecastBytes,DEMO_FORECAST_DECLARATION,DEMO_FORECAST_PIN,FORECAST_HEADER,FORECAST_MAX_BYTES,
  forecastBrowserReceipt,validateForecastCsv,type ForecastDeclaration,type ForecastValidationBody,type Score
} from "@/lib/externalForecastValidation";

import { forecastInterpretation } from "@/lib/forecastInterpretation";
function fmt(v:number|null,percent=false):string {
 if(v===null)return "N/A";
 const x=percent?v*100:v;
 if(!Number.isFinite(x))return "Outside display range";
 return (Math.abs(x)>1e5?x.toExponential(3):x.toFixed(percent?2:5))+(percent?"%":"");
}
function download(text:string){
 const url=URL.createObjectURL(new Blob([text],{type:"application/json"})),a=document.createElement("a");
 a.href=url;a.download="quantai-forecast-validation-browser.json";a.click();window.setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function Metric({label,value}:{label:string;value:string|number}){
 return <div className="min-w-0 rounded-lg border border-white/10 bg-ink-900/70 p-3"><p className="text-xs text-muted">{label}</p><p className="num mt-1 break-words text-lg font-semibold text-mist">{value}</p></div>;
}
function Calibration({name,score,color}:{name:string;score:Score;color:string}){
 const x=(v:number)=>40+220*v,y=(v:number)=>244-220*v;
 return <div className="min-w-0 rounded-lg border border-white/10 p-3">
  <p className="mb-1 text-sm text-mist">{name}</p>
  <svg viewBox="0 0 286 276" className="mx-auto h-auto w-full max-w-[300px]" role="img" aria-label={name+" calibration diagram; predicted mean x-axis, observed event frequency y-axis, dashed diagonal perfect calibration reference"}>
   <title>{name} calibration diagram on paired support; hollow points indicate fewer than 20 rows in bin.</title>
   {[0,.25,.5,.75,1].map(v=><g key={v}><line x1={x(v)} x2={x(v)} y1={24} y2={244} stroke="#8298a4" strokeOpacity=".25"/><line x1={40} x2={260} y1={y(v)} y2={y(v)} stroke="#8298a4" strokeOpacity=".25"/><text x={x(v)} y={259} textAnchor="middle" fontSize="9" fill="#8298a4">{v}</text><text x={31} y={y(v)+3} textAnchor="end" fontSize="9" fill="#8298a4">{v}</text></g>)}
   <line x1={40} y1={244} x2={260} y2={24} stroke="#8298a4" strokeDasharray="4 4"/>
   {score.calibration_bins.map((b,i)=>b.mean_probability!==null&&b.observed_frequency!==null&&<circle key={i} cx={x(b.mean_probability)} cy={y(b.observed_frequency)} r={Math.min(8,3+Math.sqrt(b.count)/2)} stroke={color} strokeWidth={2} fill={b.small_sample?"none":color}><title>{b.count+" observed rows"}</title></circle>)}
   <text x={150} y={274} textAnchor="middle" fontSize="10" fill="#8298a4">Mean probability</text>
   <text x={10} y={135} transform="rotate(-90 10 135)" textAnchor="middle" fontSize="10" fill="#8298a4">Observed frequency</text>
  </svg>
  <div className="mt-2 overflow-x-auto" role="region" tabIndex={0} aria-label={name+" exact calibration bins"}>
   <table className="data" aria-label={name+" calibration bins"}><thead><tr><th>Bin</th><th className="num">N</th><th className="num">Mean p</th><th className="num">Frequency</th><th>Small</th></tr></thead><tbody>
    {score.calibration_bins.map((b,i)=><tr key={i}><td>{b.lower.toFixed(1)}–{b.upper.toFixed(1)}{b.upper_inclusive?"]":")"}</td><td className="num">{b.count}</td><td className="num">{fmt(b.mean_probability)}</td><td className="num">{fmt(b.observed_frequency)}</td><td>{b.small_sample?"Yes":"No"}</td></tr>)}
   </tbody></table>
  </div>
 </div>;
}
function Interpretation({body}:{body:ForecastValidationBody}){
 const v=forecastInterpretation(body),[bin,setBin]=useState(0),selected=v.bins[bin];
 return <Panel title="Interpret the evidence before comparing scores" subtitle="Screen-only companion to the unchanged aggregate receipt. No ranking or deployment decision.">
  <h3 className="text-sm font-semibold text-mist">Eligible-label support partition</h3>
  <p className="mt-1 text-xs text-muted">Every eligible label belongs to exactly one group. Other issued rows are outside this denominator.</p>
  {v.total===0?<p className="mt-2 text-sm text-amber-300">No eligible labels: percentages and comparative scores are unavailable, not zero.</p>:<div className="mt-3 flex h-3 overflow-hidden rounded bg-white/10" aria-hidden="true">{v.share.map((s,i)=><div key={s.name} style={{width:(s.share!*100)+"%",backgroundColor:["#2dd4bf","#60a5fa","#f5b642","#64748b"][i]}}/>)}</div>}
  <dl className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">{v.share.map(s=><div key={s.name} className="min-w-0 rounded border border-white/10 p-2"><dt className="text-xs text-muted">{s.name}</dt><dd className="num text-mist">{s.count} ({fmt(s.share,true)})</dd></div>)}</dl>
  <p className="mt-2 text-sm text-muted">{v.skillReason} Even where scores exist, withheld predictions can change the comparison.</p>
  <h3 className="mt-5 text-sm font-semibold text-mist">Uncertainty admission gates</h3>
  <dl className="mt-2 grid gap-2 sm:grid-cols-3">{v.gates.map((g,i)=><div key={g.name} className="min-w-0 rounded border border-white/10 p-2"><dt className="text-xs text-muted">{g.name}</dt><dd className="num text-mist">{g.actual} / {g.required} minimum</dd><dd className="text-xs text-muted">{i===2&&!v.clusterReady?"Not run":g.actual>=g.required?"Threshold met":"Below threshold"}</dd></div>)}</dl>
  <p className="mt-2 text-sm text-muted">{v.uncertaintyReason}</p>
  <div className="mt-3 grid gap-3 sm:grid-cols-2">{([{label:"Brier gap",x:v.brier},{label:"Clipped log gap",x:v.log}]).map(({label,x})=><div key={label} className="min-w-0 rounded border border-white/10 p-3"><h4 className="text-sm text-mist">{label}</h4>{x?<><div className="relative mt-3 h-7 rounded bg-white/5" aria-hidden="true"><div className="absolute inset-y-0 left-1/2 border-l border-dashed border-white/60"/><div className="absolute top-3 h-1 bg-risk" style={{left:x.left+"%",width:(x.right-x.left)+"%",minWidth:2}}/><div className="absolute top-1 h-5 w-1 rounded bg-white" style={{left:x.estimate+"%",transform:"translateX(-50%)"}}/></div><p className="mt-2 text-xs text-muted">Estimate {fmt(x.point)}; interval {fmt(x.lower)} to {fmt(x.upper)}. Symmetric zero-centered axis ±{fmt(x.radius)} (separate scales).</p></>:<p className="mt-2 text-sm text-amber-300">Interval withheld; no plot or zero substitution.</p>}</div>)}</div>
  <p className="mt-2 text-xs text-muted">Zero-centered tracks show interval and point estimate; no significance badge or independent model choice.</p>
  <div className="mt-5 print:hidden">
   <label className="block text-sm font-semibold text-mist" htmlFor="forecast-bin">Explore one probability bin side by side</label>
   <select id="forecast-bin" value={bin} onChange={e=>setBin(Number(e.target.value))} className="mt-2 w-full rounded border border-white/10 bg-ink-900 p-2 text-sm text-mist sm:w-auto">{v.bins.map(({model:m},i)=><option key={i} value={i}>{m.lower.toFixed(1)} to {m.upper.toFixed(1)}{m.upper_inclusive?" (inclusive upper)":" (exclusive upper)"}</option>)}</select>
   <div className="mt-3 grid gap-2 sm:grid-cols-2" role="status" aria-live="polite">{([{name:"Model",b:selected.model},{name:"Baseline",b:selected.baseline}]).map(({name,b})=><div key={name} className="min-w-0 rounded border border-white/10 p-3"><h4 className="text-sm text-mist">{name}</h4><p className="num text-sm text-mist">{b.count} rows</p><p className="text-xs text-muted">Mean probability {fmt(b.mean_probability)}; observed frequency {fmt(b.observed_frequency)}</p><p className="text-xs text-muted">{b.count===0?"Empty bin; no estimate":b.small_sample?"Sparse bin (<20); descriptive only":"At least 20 rows; still descriptive only"}</p></div>)}</div>
   <p className="mt-2 text-xs text-muted">The two forecasters use identical overall paired rows but can place different rows in this bin. Do not interpret bin-level differences as paired effects. All ten bins remain in the full tables below.</p>
  </div>
 </Panel>;
}

function Report({body,receipt,demo}:{body:ForecastValidationBody;receipt:string;demo:boolean}){
 const c=body.coverage,p=body.paired,u=body.uncertainty;
 return <div id="forecast-report" className="space-y-5">
  <Panel title="Declared cutoff and evidence support" subtitle={demo?"Generated fixture; not real market or deployment evidence.":"User-supplied rows and asserted logical clocks; not independently verified."} right={<Badge tone="amber">Descriptive only</Badge>}>
   <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
    <Metric label="Issued rows" value={c.issued_rows}/><Metric label="Distinct instruments" value={c.instrument_count}/><Metric label="Issue clusters" value={c.issue_cluster_count}/><Metric label="Available labels" value={c.label_observed_by_cutoff}/>
    <Metric label="Matched model + baseline" value={p.count}/><Metric label="Positive paired labels" value={p.positive_labels}/><Metric label="Future targets" value={c.future_targets}/><Metric label="Matured/no eligible label" value={c.matured_target_no_eligible_label}/>
    <Metric label="Labels after cutoff" value={c.label_available_after_cutoff}/><Metric label="Missing label + timestamp" value={c.missing_label_and_availability}/><Metric label="Model only (eligible)" value={c.eligible_label_support.model_only}/><Metric label="Baseline only (eligible)" value={c.eligible_label_support.baseline_only}/>
   </div>
   <p className="mt-3 break-words text-xs text-muted">Horizon: {body.declarations.horizon_minutes} minutes · cutoff {body.declarations.as_of_utc} · block {body.declarations.block_length_issue_clusters} issue groups. First and last issue: {c.first_issue_utc} / {c.last_issue_utc}.</p>
   <div className="mt-3 overflow-x-auto" role="region" tabIndex={0} aria-label="Paired support and abstentions">
    <table className="data" aria-label="Forecast support"><thead><tr><th>Support</th><th className="num">Model</th><th className="num">Baseline</th><th className="num">Joint</th></tr></thead><tbody>
     {[["All issued",c.all_issued_support],["Eligible labels",c.eligible_label_support]].map(([label,raw])=>{const x=raw as typeof c.all_issued_support;return <tr key={String(label)}><td>{String(label)}</td><td className="num">{x.model} ({fmt(x.model_coverage,true)})</td><td className="num">{x.baseline} ({fmt(x.baseline_coverage,true)})</td><td className="num">{x.joint} ({fmt(x.joint_coverage,true)})</td></tr>;})}
    </tbody></table>
   </div>
   <p className="mt-2 text-xs text-muted">Both abstain on {c.eligible_label_support.both_abstain} eligible labels. No missing prediction or label is filled. Paired support can differ from independently observed model coverage.</p>
  </Panel>
  <Interpretation body={body}/>
  <Panel title="Matched descriptive score comparison" subtitle="Lower Brier and clipped log diagnostic are better on this same paired support.">
   <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Score metrics">
    <table className="data" aria-label="Matched scores"><thead><tr><th>Metric</th><th className="num">Model</th><th className="num">Baseline</th></tr></thead><tbody>
     {[["Brier",body.model.brier,body.baseline.brier],["Clipped log diagnostic",body.model.clipped_log_loss,body.baseline.clipped_log_loss],["Fixed-bin ECE",body.model.calibration_ece_fixed_bins,body.baseline.calibration_ece_fixed_bins],["Clipped probabilities",body.model.clipped_probability_count,body.baseline.clipped_probability_count]].map(([label,a,b])=><tr key={String(label)}><td>{String(label)}</td><td className="num">{fmt(a as number|null)}</td><td className="num">{fmt(b as number|null)}</td></tr>)}
    </tbody></table>
   </div>
   <div className="mt-3 grid gap-3 sm:grid-cols-3">
    <Metric label="Brier gap (model − baseline)" value={fmt(p.brier_gap_model_minus_baseline)}/><Metric label="Clipped log gap" value={fmt(p.clipped_log_gap_model_minus_baseline)}/><Metric label="Brier skill vs baseline" value={fmt(p.brier_skill_over_baseline)}/>
   </div>
   <p className="mt-2 break-words text-xs text-muted">Brier skill status: {p.brier_skill_status}. Tiny positive squared losses can round to zero. Nonfinite ratios are withheld, not substituted with zero. Clipped log uses epsilon 0.000001 and is not the strict log score on original probabilities.</p>
  </Panel>
  <Panel title="Fixed-bin calibration" subtitle="Hollow points: fewer than 20 rows within that bin; empty bins retained in the table.">
   <div className="grid gap-4 md:grid-cols-2"><Calibration name="Model" score={body.model} color="#2dd4bf"/><Calibration name="Baseline" score={body.baseline} color="#f5b642"/></div>
   <p className="mt-2 text-xs text-muted">Equal probability widths [lower, upper), except the final bin includes 1. ECE is descriptive, not an inference test or calibration certificate.</p>
  </Panel>
  <Panel title="Clustered uncertainty sensitivity" subtitle="Noncircular moving blocks of contiguous supplied issue groups; row-weighted paired loss gaps.">
   <div className="grid gap-3 sm:grid-cols-3"><Metric label="Issue groups" value={u.issue_clusters}/><Metric label="Paired issue groups" value={u.paired_issue_clusters}/><Metric label="Valid draws" value={u.valid_draws+" / "+u.planned_draws}/></div>
   <p className="mt-3 text-sm text-mist">Status: {u.status}</p>
   <p className="mt-2 text-sm text-muted">Brier gap percentile interval: <span className="num text-mist">{u.brier_gap_interval?u.brier_gap_interval.map(x=>fmt(x)).join(" to "):"Withheld"}</span></p>
   <p className="text-sm text-muted">Clipped log gap percentile interval: <span className="num text-mist">{u.clipped_log_gap_interval?u.clipped_log_gap_interval.map(x=>fmt(x)).join(" to "):"Withheld"}</span></p>
   <p className="mt-2 text-xs text-muted">Seed {u.seed}, block length {u.block_length_issue_clusters}, 1,000 planned draws, zero-paired issue groups retained. CPython-compatible seeded resampling checked against the Python implementation. These percentile summaries are descriptive sensitivity, not guaranteed coverage; issue groups may not be equally spaced in time. Minimum 12 paired groups and at least four block lengths of total groups.</p>
  </Panel>
  <Panel title="Evidence boundaries and aggregate receipt" subtitle="No independent verification of actual publication clocks, training, target labels or rights.">
   <p className="break-all num text-xs text-muted">Source SHA-256: {body.input.sha256}</p>
   <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-muted">{body.provenance.unknown.map(x=><li key={x}>{x.replace(/_/g," ")}</li>)}</ul>
   <p className="mt-3 text-sm text-muted">{body.limitations.timing} {body.limitations.prespecification} {body.limitations.decision}</p>
   <div className="mt-3 flex flex-wrap gap-2 print:hidden"><Button onClick={()=>download(receipt)}>Download aggregate JSON</Button><Button variant="ghost" onClick={()=>window.print()}>Print report</Button></div>
   <p className="mt-3 text-xs text-muted">Browser envelope uses sorted ECMAScript JSON and hash; decoded metrics and seeded intervals match Python within tolerance, not CLI float-byte format. No raw rows, instrument identifiers, filenames or paths in this aggregate. Endpoint timestamps, counts, digest and metrics remain: inspect before sharing.</p>
  </Panel>
 </div>;
}
export default function ForecastValidationPage(){
 const [horizon,setHorizon]=useState(""),[asOf,setAsOf]=useState(""),[block,setBlock]=useState("");
 const [result,setResult]=useState<{body:ForecastValidationBody;receipt:string;demo:boolean}|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState(""),[status,setStatus]=useState("");
 const generation=useRef(0),picker=useRef<HTMLInputElement>(null);
 function clear(){generation.current++;setResult(null);setBusy(false);setError("");setStatus("");if(picker.current)picker.current.value="";}
 const declared=/^[1-9]\d{0,4}$/.test(horizon)&&Number(horizon)<=10080&&/^[1-9]\d?$/.test(block)&&Number(block)<=32&&/^(?:19|20|21)\d{2}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(asOf);
 async function calculate(source:()=>Promise<Uint8Array>,d:ForecastDeclaration,demo:boolean){
  const job=++generation.current;setResult(null);setError("");setBusy(true);setStatus("Computing paired local report and clustered sensitivity…");
  let bytes:Uint8Array|undefined;
  try{
   // Allow pending status to paint before bounded local resampling.
   await new Promise(resolve=>window.setTimeout(resolve,0));bytes=await source();
   if(generation.current!==job)return;
   const body=await validateForecastCsv(bytes,d);
   if(demo&&body.input.sha256!==DEMO_FORECAST_PIN)throw Error("Bundled fixture digest mismatch.");
   const receipt=await forecastBrowserReceipt(body);
   if(generation.current===job){setResult({body,receipt,demo});setStatus("Local descriptive report ready.");}
  }catch(e){if(generation.current===job){setError(e instanceof Error?e.message:"Could not read file.");setStatus("");}}
  finally{bytes?.fill(0);if(generation.current===job){setBusy(false);if(picker.current)picker.current.value="";}}
 }
 function choose(files:FileList|null){
  if(!declared||!files||files.length!==1){clear();setError("Enter declarations and choose exactly one CSV.");return;}
  const f=files[0];if(!f.size||f.size>FORECAST_MAX_BYTES){clear();setError("CSV must be nonempty and at most 512 KiB.");return;}
  void calculate(async()=>{const data=new Uint8Array(await f.slice(0,FORECAST_MAX_BYTES+1).arrayBuffer());if(data.length!==f.size)throw Error("File changed while reading.");return data;},
   {horizon_minutes:Number(horizon),as_of_utc:asOf,block_length_issue_clusters:Number(block)},false);
 }
 function drop(e:DragEvent<HTMLDivElement>){e.preventDefault();if(!busy)choose(e.dataTransfer.files);}
 function demo(){setHorizon(String(DEMO_FORECAST_DECLARATION.horizon_minutes));setAsOf(DEMO_FORECAST_DECLARATION.as_of_utc);setBlock(String(DEMO_FORECAST_DECLARATION.block_length_issue_clusters));void calculate(async()=>demoForecastBytes(),DEMO_FORECAST_DECLARATION,true);}
 return <main id="forecast-validation" className="mx-auto max-w-5xl space-y-5 px-4 py-6 sm:px-6">
  <style jsx global>{`@media print {
 body:has(#forecast-validation){background:white!important;color:#101820!important}
 body:has(#forecast-validation) header.sticky,body:has(#forecast-validation) footer{display:none!important}
 #forecast-validation section,#forecast-validation section div{box-shadow:none!important;color:#101820!important}
 #forecast-validation section{background:white!important;border:1px solid #aaa!important}
 #forecast-validation h1,#forecast-validation h2,#forecast-validation p,#forecast-validation td,#forecast-validation th,#forecast-validation li,#forecast-validation span{color:#101820!important}
 #forecast-validation .overflow-x-auto{overflow:visible!important}
}`}</style>
  <header className="space-y-2"><p className="text-[11px] font-medium uppercase tracking-[0.18em] text-risk">QuantAI / local AI evidence intake</p><h1 className="text-3xl font-semibold tracking-tight text-mist sm:text-4xl">Validate forecasts</h1>
   <p className="max-w-3xl text-sm leading-relaxed text-muted">Bring binary event probabilities, paired benchmarks and declared UTC availability. Evaluate descriptive support, Brier and clipped log diagnostics, fixed-bin calibration and clustered sensitivity in your browser.</p>
   <div className="flex flex-wrap gap-2"><Badge tone="teal">Browser-only</Badge><Badge tone="muted">No upload or API</Badge><Badge tone="amber">Not live model validation</Badge></div>
  </header>
  <div className="print:hidden"><Panel title="Declare forecast evaluation before choosing data" subtitle="Only instrument keys, logical UTC timestamps, binary labels and numeric probabilities. Do not include personal information or credentials.">
   <div className="grid gap-3 sm:grid-cols-3">
    <label className="block text-sm text-muted">Horizon (minutes)<input aria-label="Horizon minutes" inputMode="numeric" value={horizon} onChange={e=>{clear();setHorizon(e.target.value);}} className="mt-1 block w-full rounded border border-white/10 bg-ink-900 p-2 text-mist" placeholder="e.g. 60"/></label>
    <label className="block text-sm text-muted">As-of UTC cutoff<input aria-label="As-of UTC cutoff" type="text" value={asOf} onChange={e=>{clear();setAsOf(e.target.value);}} className="mt-1 block w-full rounded border border-white/10 bg-ink-900 p-2 text-mist" placeholder="2024-01-17T02:00:00Z"/></label>
    <label className="block text-sm text-muted">Block length (issue groups)<input aria-label="Block length issue groups" inputMode="numeric" value={block} onChange={e=>{clear();setBlock(e.target.value);}} className="mt-1 block w-full rounded border border-white/10 bg-ink-900 p-2 text-mist" placeholder="1–32"/></label>
   </div>
   <div className="mt-4 min-w-0 rounded-xl border border-dashed border-risk/40 bg-risk/5 p-4" onDragOver={e=>e.preventDefault()} onDrop={drop}>
    <label htmlFor="forecast-csv" className="block text-sm font-semibold text-mist">Choose or drop one local CSV</label>
    <input id="forecast-csv" ref={picker} type="file" accept=".csv,text/csv,.txt" disabled={!declared||busy} onChange={e=>choose(e.target.files)} className="mt-2 block w-full min-w-0 text-sm text-muted file:mr-2 file:rounded file:border-0 file:bg-risk/20 file:px-2 file:py-1 file:text-risk disabled:opacity-50"/>
    <p className="mt-2 text-xs text-muted">1–4,096 rows; at most 512 KiB. Choose declarations first. Input stays in browser memory for this calculation, not persistent storage. Clear or edit declarations to discard the report; JavaScript memory is not a secure erasure guarantee.</p>
   </div>
   <div className="mt-4 flex flex-wrap gap-2"><Button onClick={demo} disabled={busy}>Try generated demo</Button><Button variant="ghost" onClick={clear}>Clear / cancel</Button></div>
   <details className="mt-4 rounded-lg border border-white/10 p-3"><summary className="cursor-pointer text-sm text-mist">Exact CSV schema and timing rules</summary><pre className="formula mt-2">{FORECAST_HEADER}</pre>
    <p className="mt-2 text-sm text-muted">ASCII, unquoted, consistent LF or CRLF, strictly increasing issue UTC then instrument key. UTC format YYYY-MM-DDTHH:mm:ssZ, years 1900–2199. Target minus issue must equal the declared positive horizon. Label and availability are both present or both blank; availability cannot precede target. Issues after cutoff are invalid. Empty probability means abstention; otherwise exact [0,1] before binary64 conversion. Label must be 0 or 1. No sorting, filling, trimming or inferred clocks.</p>
   </details>
   <p role="status" aria-live="polite" className="mt-3 min-h-5 text-sm text-muted">{status}</p>
   {error&&<p role="alert" className="mt-2 rounded border border-alert/50 bg-alert/10 p-3 text-sm text-red-300">{error} No report retained.</p>}
  </Panel></div>
  {result&&<Report {...result}/>}
 </main>;
}
