"use client";

import { useRef, useState, type DragEvent } from "react";
import { Badge, Button, Panel } from "@/components/Ui";
import {
  browserReceipt, DEMO_CSV, MAX_BYTES, validateExternalCsv,
  type Calendar, type Declaration, type ReturnBasis, type Statistics, type ValidationBody
} from "@/lib/externalStrategyValidation";

function formatNumber(v:number|null, percentage=false):string {
  if(v===null) return "N/A";
  const x=percentage?v*100:v;
  return (Math.abs(x)>1e5 ? x.toExponential(3) : x.toFixed(percentage?2:3))+(percentage?"%":"");
}
const FEATURES: {label:string;key:keyof Statistics;percentage:boolean}[]=[
  {label:"Compounded return",key:"total_return",percentage:true},
  {label:"Annualized arithmetic mean",key:"annual_mean_return",percentage:true},
  {label:"Annualized sample volatility",key:"annual_volatility",percentage:true},
  {label:"Sharpe (zero risk-free rate)",key:"sharpe_zero_rf",percentage:false},
  {label:"Maximum drawdown",key:"max_drawdown",percentage:true},
];
function downloadText(text:string) {
  const url=URL.createObjectURL(new Blob([text],{type:"application/json"}));
  const anchor=document.createElement("a");anchor.href=url;
  anchor.download="quantai-strategy-validation-browser.json";anchor.click();
  // Revoke after the browser has dispatched the download, without retaining a persistent URL.
  window.setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function Result({body,receipt,demo}:{body:ValidationBody;receipt:string;demo:boolean}) {
  const c=body.cost_sensitivity;
  const bound=Math.max(1e-15,...c.scenarios.map(x=>Math.abs(x.strategy?.total_return??0)));
  return <div className="space-y-5" id="validation-report" data-testid="validation-report">
    <Panel title="Descriptive result" subtitle={demo?"Synthetic example; not measured market evidence.":"User-declared return series; not independent research certification."}
      right={<Badge tone="amber">Descriptive only</Badge>}>
      <div className="grid min-w-0 gap-4 md:grid-cols-2">
        <dl className="space-y-2 text-sm text-muted">
          <div><dt>Paired observations</dt><dd className="num text-mist">{body.coverage.observations}</dd></div>
          <div><dt>Observed span</dt><dd className="num text-mist">{body.coverage.first_date} to {body.coverage.last_date}</dd></div>
          <div><dt>Nominal missing slots</dt><dd className="num text-mist">{body.coverage.unobserved_nominal_slots} / {body.coverage.nominal_daily_slots}</dd></div>
        </dl>
        <dl className="space-y-2 text-sm text-muted">
          <div><dt>Declared basis</dt><dd className="text-mist">{body.declarations.basis}</dd></div>
          <div><dt>Declared clock</dt><dd className="text-mist">{body.declarations.clock} ({body.declarations.periods_per_year} periods/year)</dd></div>
          <div><dt>Turnover</dt><dd className="text-mist">{body.declarations.turnover_supplied?"Supplied, not independently verified":"Not supplied"}</dd></div>
        </dl>
      </div>
      <p className="mt-3 text-xs text-muted">{body.coverage.coverage_note} No gaps filled, dropped or aligned using future data.</p>
      <details className="mt-3 rounded-md border border-white/10 p-3">
        <summary className="cursor-pointer text-sm text-mist">Input byte commitment</summary>
        <div className="mt-2 break-all text-xs text-muted"><span className="num">{body.input.sha256}</span><p className="mt-1">{body.input.bytes} bytes. SHA-256 checks byte identity, not authenticity or rights.</p></div>
      </details>
    </Panel>
    <Panel title="Paired benchmark metrics" subtitle="Fractional daily returns converted for display. Reported net returns are not charged again.">
      <div className="overflow-x-auto">
        <table className="data" aria-label="Strategy and benchmark descriptive metrics">
          <thead><tr><th>Metric</th><th className="num">Strategy</th><th className="num">Benchmark</th></tr></thead>
          <tbody>{FEATURES.map(f=><tr key={f.key}><td>{f.label}</td><td className="num">{formatNumber(body.strategy[f.key],f.percentage)}</td><td className="num">{formatNumber(body.benchmark[f.key],f.percentage)}</td></tr>)}</tbody>
        </table>
      </div>
      <dl className="mt-4 grid gap-3 sm:grid-cols-3">
        {[
          ["Annual mean difference",formatNumber(body.paired.annual_mean_difference,true)],
          ["Annual tracking error",formatNumber(body.paired.annual_tracking_error,true)],
          ["Information ratio",formatNumber(body.paired.information_ratio)]
        ].map(([label,value])=><div key={label} className="rounded-lg border border-white/10 p-3"><dt className="text-xs text-muted">{label}</dt><dd className="num mt-1 text-lg text-mist">{value}</dd></div>)}
      </dl>
      <p className="mt-3 text-xs text-muted">Arithmetic annualization, not CAGR. Ratios are undefined for degenerate volatility. Compounding starts at NAV 1; drawdown includes this initial peak.</p>
    </Panel>
    <Panel title="Cost sensitivity" subtitle="One-way turnover supplied by the user, charges are hypothetical and the benchmark is unchanged.">
      {c.status==="withheld_reported_net"? <p className="text-sm text-muted">Withheld: reported strategy returns are already net. No double deduction.</p>
       : c.status==="withheld_missing_turnover"?<p className="text-sm text-muted">Withheld: no turnover column supplied. Turnover will not be manufactured.</p>
       : <>
          <p className="mb-3 text-xs text-muted">Fees = turnover × basis points / 10,000. Bars encode compounded returns on the same symmetric scale; zero is the center line. Invalid NAV scenarios remain visible.</p>
          <div className="space-y-3" aria-label="Cost sensitivity chart">
            {c.scenarios.map(s=>{
              const total=s.strategy?.total_return;
              return <div key={s.cost_bps} className="grid grid-cols-[3rem_minmax(0,1fr)_6.8rem] items-center gap-2 text-xs">
                <span className="num">{s.cost_bps} bps</span>
                <div className="relative h-5 rounded bg-white/[0.04]" aria-hidden="true">
                  <span className="absolute inset-y-0 left-1/2 border-l border-white/30"/>
                  {total!==undefined&&<span className={"absolute inset-y-1 rounded "+(total<0?"bg-alert":"bg-risk")}
                    style={{width:(Math.abs(total)/bound*50)+"%",left:(total<0?50-Math.abs(total)/bound*50:50)+"%"}}/>}
                </div>
                <span className="num break-words text-right">{total===undefined?"Invalid NAV/domain":formatNumber(total,true)}</span>
              </div>;
            })}
          </div>
          <div className="mt-4 overflow-x-auto">
            <table className="data" aria-label="Hypothetical cost scenario metrics">
              <thead><tr><th>Cost</th><th>State</th><th className="num">Return</th><th className="num">Sharpe</th><th className="num">Drawdown</th></tr></thead>
              <tbody>{c.scenarios.map(s=><tr key={s.cost_bps}><td>{s.cost_bps} bps</td><td>{s.status}</td><td className="num">{formatNumber(s.strategy?.total_return??null,true)}</td><td className="num">{formatNumber(s.strategy?.sharpe_zero_rf??null)}</td><td className="num">{formatNumber(s.strategy?.max_drawdown??null,true)}</td></tr>)}</tbody>
            </table>
          </div>
        </>}
    </Panel>
    <Panel title="Provenance & limitations" subtitle="A numerically consistent return series is not proof of a valid trading strategy.">
      <p className="text-sm font-semibold text-money">Independent validation not established.</p>
      <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-muted">
        {body.provenance.unknown.map(x=><li key={x}>{x.replace(/_/g," ")}</li>)}
      </ul>
      <p className="mt-3 text-sm text-muted">{body.limitations.leakage} {body.limitations.decision}</p>
      <div className="mt-4 flex flex-wrap gap-2 print:hidden">
        <Button onClick={()=>downloadText(receipt)}>Download aggregate JSON</Button>
        <Button variant="ghost" onClick={()=>window.print()}>Print report</Button>
      </div>
      <p className="mt-3 text-xs text-muted">Browser receipt uses sorted ECMAScript JSON; decoded metrics match the Python contract within numeric tolerance, but the CLI native receipt uses a different float encoding. There are no source rows, file paths or filenames in the receipt. It still contains endpoint dates, byte count, digest and aggregate metrics: review before sharing.</p>
    </Panel>
  </div>;
}

export default function ValidateStrategyPage(){
  const [basis,setBasis]=useState<ReturnBasis|"">("");
  const [calendar,setCalendar]=useState<Calendar|"">("");
  const [result,setResult]=useState<{body:ValidationBody;receipt:string;demo:boolean}|null>(null);
  const [status,setStatus]=useState("");
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const generation=useRef(0),picker=useRef<HTMLInputElement>(null);
  function clear(){
    generation.current++;
    setResult(null);setError("");setStatus("");setBusy(false);
    if(picker.current) picker.current.value="";
  }
  async function calculate(source:()=>Promise<Uint8Array>,decl:Declaration,demo:boolean){
    const job=++generation.current;
    setResult(null);setError("");setBusy(true);setStatus("Computing local descriptive metrics…");
    let bytes:Uint8Array|undefined;
    try{
      bytes=await source();
      const body=await validateExternalCsv(bytes,decl),receipt=await browserReceipt(body);
      if(generation.current===job){
        setResult({body,receipt,demo});
        setStatus("Local descriptive report ready.");
      }
    }catch(e){
      if(generation.current===job){
        setError(e instanceof Error?e.message:"Could not read the supplied file.");
        setStatus("");
      }
    }finally{
      // Keep only aggregates in React state; do not retain source bytes in persistent storage.
      bytes?.fill(0);
      if(generation.current===job){
        setBusy(false);
        if(picker.current) picker.current.value="";
      }
    }
  }
  function choose(files:FileList|null){
    if(!files||files.length!==1||!basis||!calendar){
      clear();setError("Choose declarations and exactly one CSV file.");return;
    }
    const f=files[0];
    if(f.size===0||f.size>MAX_BYTES){clear();setError("File must be nonempty and no larger than 256 KiB.");return;}
    void calculate(async()=>{
      const bytes=new Uint8Array(await f.slice(0,MAX_BYTES+1).arrayBuffer());
      if(bytes.length!==f.size) throw new Error("The selected file changed while reading.");
      return bytes;
    },{basis,calendar},false);
  }
  function drop(e:DragEvent<HTMLDivElement>){
    e.preventDefault();if(!busy) choose(e.dataTransfer.files);
  }
  function demo(){
    const d={basis:"gross",calendar:"business_daily"} as const;
    setBasis(d.basis);setCalendar(d.calendar);
    void calculate(async()=>new TextEncoder().encode(DEMO_CSV),d,true);
  }
  return <main id="strategy-validation" className="mx-auto max-w-5xl space-y-5 px-4 py-6 sm:px-6">
    <style jsx global>{`@media print {
  body:has(#strategy-validation){background:white!important;color:#101820!important}
  body:has(#strategy-validation) header.sticky, body:has(#strategy-validation) footer {display:none!important}
  #strategy-validation section,#strategy-validation section div{box-shadow:none!important;color:#101820!important}
  #strategy-validation section{background:white!important;border:1px solid #aaa!important;break-inside:avoid}
  #strategy-validation h1,#strategy-validation h2,#strategy-validation p,#strategy-validation dd,#strategy-validation dt,#strategy-validation th,#strategy-validation td,#strategy-validation li,#strategy-validation summary,#strategy-validation span{color:#101820!important}
  #strategy-validation .overflow-x-auto{overflow:visible!important}
}`}</style>
    <header className="space-y-2">
      <p className="text-[11px] font-medium uppercase tracking-[0.18em] text-risk">QuantAI / independent research intake</p>
      <h1 className="text-3xl font-semibold tracking-tight text-mist sm:text-4xl">Validate your strategy</h1>
      <p className="max-w-3xl text-sm leading-relaxed text-muted">Bring paired daily strategy and benchmark returns. Inspect arithmetic, coverage, and cost sensitivity locally without uploading your file. This is descriptive validation, not training, future performance prediction or trading.</p>
      <div className="flex flex-wrap gap-2"><Badge tone="teal">Browser-only</Badge><Badge tone="muted">No account or API</Badge><Badge tone="amber">No investment recommendation</Badge></div>
    </header>
    <div className="print:hidden">
      <Panel title="1 / Declare, then bring your data" subtitle="Only dates and numeric daily fractions. Do not include personal information, identifiers or credentials.">
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block text-sm text-muted">Reported strategy basis
            <select aria-label="Reported strategy basis" value={basis} onChange={e=>{clear();setBasis(e.target.value as ReturnBasis|"");}} className="mt-1 block w-full rounded border border-white/10 bg-ink-900 p-2 text-mist">
              <option value="">Select gross or net…</option><option value="gross">Gross (before costs)</option><option value="net">Reported net (no extra costs)</option>
            </select>
          </label>
          <label className="block text-sm text-muted">Observation calendar
            <select aria-label="Observation calendar" value={calendar} onChange={e=>{clear();setCalendar(e.target.value as Calendar|"");}} className="mt-1 block w-full rounded border border-white/10 bg-ink-900 p-2 text-mist">
              <option value="">Select daily calendar…</option><option value="business_daily">Business daily (252; no weekends)</option><option value="calendar_daily">Calendar daily (365)</option>
            </select>
          </label>
        </div>
        <div className="mt-4 min-w-0 rounded-xl border border-dashed border-risk/40 bg-risk/5 p-4" onDragOver={e=>e.preventDefault()} onDrop={drop}>
          <label htmlFor="strategy-csv" className="block text-sm font-semibold text-mist">Choose or drop one local CSV file</label>
          <input id="strategy-csv" ref={picker} type="file" accept=".csv,text/csv" disabled={!basis||!calendar||busy}
            onChange={e=>choose(e.target.files)} className="mt-2 block w-full min-w-0 text-sm text-muted file:mr-2 file:rounded file:border-0 file:bg-risk/20 file:px-2 file:py-1 file:text-risk disabled:opacity-50"/>
          <p className="mt-2 text-xs text-muted">2–4,096 strictly increasing paired dates; at most 256 KiB; one file, not uploaded. Clearing, changing declarations, or leaving this page discards the local report. JavaScript memory is not a secure erasure guarantee.</p>
        </div>
        <div className="mt-4 flex flex-wrap gap-2">
          <Button onClick={demo} disabled={busy}>Try synthetic demo</Button>
          <Button variant="ghost" onClick={clear}>Clear / cancel</Button>
        </div>
        <details className="mt-4 rounded-lg border border-white/10 p-3">
          <summary className="cursor-pointer text-sm text-mist">Exact CSV format and admission rules</summary>
          <pre className="formula mt-2">date,strategy_return,benchmark_return,turnover</pre>
          <p className="mt-2 text-sm text-muted">The turnover column is optional. Use ASCII, no quotation marks or whitespace, consistent LF/CRLF, ISO Gregorian dates 1900–2199, fractional returns (&gt; −1, ≤ 10) and, if supplied, one-way traded notional divided by start NAV in [0,10]. For example 0.01 means 1%. Both return columns are mandatory for each row. No sorting, deduplication, silent gap fill, or calendar inference.</p>
        </details>
        <div className="mt-3 min-h-5 text-sm text-muted" role="status" aria-live="polite">{status}</div>
        {error&&<p role="alert" className="mt-2 rounded border border-alert/50 bg-alert/10 p-3 text-sm text-red-300">{error} No report was retained. Correct the input and try again.</p>}
      </Panel>
    </div>
    {result&&<Result {...result}/>}
  </main>;
}
