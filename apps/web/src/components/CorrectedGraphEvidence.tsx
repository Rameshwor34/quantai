"use client";
import {useState} from "react";
import RegisteredGraphSummaryVerifier from "@/components/RegisteredGraphSummaryVerifier";
import {Badge,Button,Panel,Select} from "@/components/Ui";
import {GRAPH_REPORT_REVISION,GRAPH_REPORT_URL,GRAPH_REGISTER_URL,GRAPH_RUNNER_REVISION,GRAPH_RECEIPTS,WINDOWS,SUPPORT,INFLUENCE,LIMITS,signed6,modelValueRows,correctedGraphText} from "@/lib/correctedGraphEvidence";

export default function CorrectedGraphEvidence(){
  const [window,setWindow]=useState<"pooled"|"post">("pooled");
  const rows=modelValueRows(window);
  function download(){const url=URL.createObjectURL(new Blob([correctedGraphText()],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="quantai-corrected-graph-report-excerpt.json";a.click();globalThis.setTimeout(()=>URL.revokeObjectURL(url),1000);}
  return <section id="corrected-graph-evidence" className="mb-4 scroll-mt-24" aria-label="Corrected registered real graph evidence">
    <Panel title="M280 corrected real graph: registered replay" right={<Badge tone="amber">30/30 completed, report evidence</Badge>} subtitle="Independent aggregate reconciliation completed. Separate from all historical public JSON and the synthetic BTC-X demo.">
      <p className="text-sm text-mist">Both registered windows: H3 not rejected. The previous historical real post-drift rejection is no longer supported by the corrected replay. A failure to reject is not equivalence.</p>
      <p className="mt-2 text-xs text-muted">Pinned documentation revision <span className="num break-all">{GRAPH_REPORT_REVISION}</span>. <a href={GRAPH_REPORT_URL} target="_blank" rel="noopener noreferrer" className="text-money underline">Exact M280 completion source</a> | <a href={GRAPH_REGISTER_URL} target="_blank" rel="noopener noreferrer" className="text-money underline">M520 register</a>.</p>
      <p className="mt-2 text-xs text-muted">Real historical and corrected F1 gaps (GNN minus tree) share graph, seeds, threshold and support. Change is corrected minus historical, not a causal effect. Corrected 95% intervals are paired across five training seeds.</p>
      <div className="mt-3 overflow-x-auto" role="region" aria-label="Registered historical and corrected real F1 gap table" tabIndex={0}><table className="data"><caption className="sr-only">Historical real versus corrected real registered H3 windows</caption><thead><tr>{["Window","Historical mean / decision","Corrected mean / decision","Corrected 95% interval","Descriptive change"].map(t=><th scope="col" key={t}>{t}</th>)}</tr></thead><tbody>{WINDOWS.map(w=><tr key={w.window}><th scope="row">{w.window}</th><td className="num">{signed6(w.historical)}<br/>{w.historicalDecision}</td><td className="num">{signed6(w.corrected)}<br/>{w.correctedDecision}</td><td className="num whitespace-nowrap">[{signed6(w.lo)}, {signed6(w.hi)}]</td><td className="num">{signed6(w.corrected-w.historical)}</td></tr>)}</tbody></table></div>
      <div className="mt-3 space-y-2" role="group" aria-label="Corrected paired seed confidence interval plots">
        {WINDOWS.map(w=>{const min=Math.min(0,w.lo),max=Math.max(0,w.hi),pad=(max-min)*.08,position=(v:number)=>(v-min+pad)/(max-min+2*pad)*100;return <div key={w.window} className="rounded border border-white/10 p-2"><p className="text-xs text-mist">{w.window} · own axis includes zero</p><div aria-hidden="true" className="relative my-2 h-4"><span className="absolute inset-y-0 w-px bg-white/40" style={{left:position(0)+"%"}}/><span className="absolute top-1/2 h-0.5 bg-money" style={{left:position(w.lo)+"%",width:(position(w.hi)-position(w.lo))+"%"}}/><span className="absolute top-1/2 h-2 w-2 -translate-x-1/2 -translate-y-1/2 rounded-full bg-money" style={{left:position(w.corrected)+"%"}}/></div><p className="num text-xs text-muted">{signed6(w.corrected)} [{signed6(w.lo)}, {signed6(w.hi)}]</p></div>;})}
        <p className="text-xs text-muted">Dot: corrected mean. Bar: interval. Vertical line: zero. Each panel has its own scale; compare numeric values, not bar lengths.</p>
      </div>
      <div className="mt-4 grid gap-3 sm:grid-cols-2"><div>
        <Select label="Corrected real model F1 window" value={window} options={[{value:"pooled",label:"Pooled steps 35–49"},{value:"post",label:"Post-drift steps 43–49"}]} onChange={setWindow}/>
        <p role="status" aria-live="polite" className="mt-2 text-xs text-muted">{window==="pooled"?"Six pooled values reported.":"Two post-drift values reported; four are unreported, not zero."}</p>
        <div className="mt-2 overflow-x-auto" role="region" tabIndex={0} aria-label="Corrected model F1 values"><table className="data"><caption className="sr-only">Source-reported corrected model F1 values, no post-drift rank inferred</caption><thead><tr><th scope="col">Model</th><th scope="col">Family</th><th scope="col">F1</th></tr></thead><tbody>{rows.map(m=><tr key={m.name}><th scope="row">{m.name}</th><td>{m.family}</td><td className="num">{m.value===null?"Unreported":m.value.toFixed(6)}</td></tr>)}</tbody></table></div>
      </div><div className="rounded border border-white/10 p-3 text-xs text-muted">
        <h3 className="font-medium text-mist">Support and registered protocol</h3>
        <p className="mt-2">{SUPPORT.nodes.toLocaleString("en-US")} nodes; {SUPPORT.edges.toLocaleString("en-US")} edges; {SUPPORT.features} supplied features; {SUPPORT.unknown.toLocaleString("en-US")} unknown labels (77.15%). Known test: 16,670 / 1,083 illicit, pre: 9,983 / 914, post: 6,687 / 169. Train 1–34, test 35–49, marker 43, threshold 0.5, six models × five seeds.</p>
        <p className="mt-2">LightGBM ranks first pooled. Best reported post-drift GNN is EvolveGCN (0.048453); logistic is 0.105360. Other post values are unreported here. No operational model quality claim.</p>
        <details className="mt-3"><summary className="cursor-pointer text-money">Post-hoc influence and alternate step diagnostics</summary><p className="mt-2">Omit GCN: {signed6(INFLUENCE.omit_GCN)}; omit EvolveGCN: {signed6(INFLUENCE.omit_EvolveGCN)}. Macro-step {signed6(INFLUENCE.macro_step)}, known-weighted {signed6(INFLUENCE.known_weighted)}, positive-weighted {signed6(INFLUENCE.positive_weighted)}. Removing steps {INFLUENCE.sign_change_steps.join(" or ")} changes macro gap sign. These are not alternate registered decisions.</p></details>
      </div></div>
      <details className="mt-3 rounded border border-white/10 p-3"><summary className="cursor-pointer text-xs text-money">Interpretation limits and local receipt lineage</summary>
        <ul className="mt-2 space-y-2 text-xs text-muted">{LIMITS.map(l=><li key={l}>{l}</li>)}</ul>
        <p className="mt-3 text-xs text-muted">Frozen runner <span className="num break-all">{GRAPH_RUNNER_REVISION}</span></p>
        <dl className="mt-2 space-y-2 text-xs text-muted">{Object.entries(GRAPH_RECEIPTS).map(([key,value])=><div key={key}><dt>{key.replace(/_/g," ")} SHA-256 (reported local file)</dt><dd className="num break-all">{value}</dd></div>)}</dl>
      </details>
      <div className="mt-3 flex flex-wrap gap-2"><Button onClick={download}>Download corrected graph report excerpt</Button></div><p className="mt-2 text-xs text-muted">The excerpt is source-transcribed aggregate evidence, not new artifact JSON, no raw graph rows or local checkpoint files.</p>
      <RegisteredGraphSummaryVerifier/>
    </Panel>
  </section>;
}
