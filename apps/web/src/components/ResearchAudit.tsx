"use client";

import {useState} from "react";
import {Badge,Button,Panel,Select} from "@/components/Ui";
import {AUDIT_REVISION,REPLAY_REVISION,REPLAY_RECEIPT,CRYPTO_REPLAY_REVISION,CRYPTO_REPLAY_RECEIPT,CRYPTO_REPLAY_ROWS,PUBLIC_RECEIPT,DOCS,REGISTER_COUNT,READINESS_OPTIONS,filterReadiness,type ReadinessState,REPLAY_ROWS,CLASS_OPTIONS,LICENSES,STEPS,filterAudit,auditUrl,reproductionText,type EvidenceClass,type AuditPath} from "@/lib/evidenceAudit";

function SourceLink({path,children}:{path:AuditPath;children:React.ReactNode}){
  return <a href={auditUrl(path)} target="_blank" rel="noopener noreferrer" className="break-words text-money underline underline-offset-2">{children}</a>;
}

export default function ResearchAudit(){
  const [category,setCategory]=useState<"all"|EvidenceClass>("all");
  const [readiness,setReadiness]=useState<"all"|ReadinessState>("all");
  const readinessRows=filterReadiness(readiness);
  const [copyStatus,setCopyStatus]=useState("");
  const entries=filterAudit(category);
  const plan=reproductionText();
  function download(){
    const url=URL.createObjectURL(new Blob([plan],{type:"text/plain;charset=utf-8"}));
    const a=document.createElement("a");a.href=url;a.download="quantai-pinned-reproduction-plan.txt";a.click();
    window.setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  async function copy(){
    try{await navigator.clipboard.writeText(plan);setCopyStatus("Reproduction plan copied.");}
    catch{setCopyStatus("Clipboard unavailable. Open the selectable plan below and copy manually.");}
  }
  return <section id="research-evidence-audit" className="mb-4 space-y-4 scroll-mt-24" aria-label="Pinned research evidence audit">
    <Panel title="Research evidence audit" right={<Badge tone="amber">pinned report evidence</Badge>}
      subtitle="Source-controlled aggregate evidence, separate from the original static experiment snapshots. No external fetch is needed to read this section.">
      <p className="text-xs text-muted">Document revision <span className="num break-all">{AUDIT_REVISION}</span>. Links point to immutable files at this revision; original receipt and public data bytes have not been replaced. Passing engineering checks is not independent scientific validation.</p>
      <div className="mt-3 max-w-sm"><Select label="Evidence class" value={category} options={CLASS_OPTIONS} onChange={setCategory}/></div>
      <p role="status" aria-live="polite" className="mt-2 text-xs text-muted">{entries.length} evidence {entries.length===1?"record":"records"} shown</p>
      <div className="mt-3 grid min-w-0 gap-3 sm:grid-cols-2">
        {entries.map(entry=><article key={entry.id} data-evidence-class={entry.category} className="min-w-0 rounded-lg border border-white/10 bg-ink-900/60 p-3">
          <Badge tone={entry.category==="prospective"?"muted":"amber"}>{entry.status}</Badge>
          <h3 className="mt-2 font-medium text-sm text-mist">{entry.title}</h3>
          <p className="mt-2 text-xs leading-relaxed text-muted">{entry.summary}</p>
          <details className="mt-3"><summary className="cursor-pointer text-xs text-money">Evidence details and limitations</summary>
            <ul className="mt-2 space-y-2 text-xs leading-relaxed text-muted">{entry.details.map(d=><li key={d}>• {d}</li>)}</ul>
          </details>
          <p className="mt-3 text-xs"><SourceLink path={entry.source}>Pinned source report</SourceLink></p>
        </article>)}
      </div>
    </Panel>
    {category==="all"||category==="corrected_synthetic"?<Panel title="M120 equities and M240 crypto: corrected synthetic replay comparison" subtitle="Exact reported values from the two completed registers; separate synthetic markets, no pooling or real-money claim.">
      <div className="overflow-x-auto" role="region" aria-label="Historical and corrected synthetic replay comparison" tabIndex={0}><table className="data"><caption className="sr-only">Historical and corrected synthetic equities and crypto results</caption><thead><tr>
        <th scope="col">Reading</th><th scope="col">Equity historical</th><th scope="col">Equity corrected</th><th scope="col">Crypto historical</th><th scope="col">Crypto corrected</th></tr></thead>
        <tbody>{REPLAY_ROWS.map(([label,before,after],i)=><tr key={label}><th scope="row">{label}</th><td className="num">{before}</td><td className="num">{after}</td><td className="num">{CRYPTO_REPLAY_ROWS[i][1]}</td><td className="num">{CRYPTO_REPLAY_ROWS[i][2]}</td></tr>)}</tbody></table></div>
      <p className="mt-3 text-xs text-muted">Equity H1 remains negative; crypto H1 crosses zero but both crypto intervals include zero. H2 inflation remains positive in both; best honest models remain Momentum (equities) and 1/N (crypto). Gates fail in both before/after comparisons. Reopened synthetic holdouts: equities 2025-07-22 to 2026-12-31; crypto 2025-07-02 to 2026-12-31. Neither is a new untouched or real-market validation. Do not pool the separate markets or infer a causal correction effect.</p>
      <details className="mt-3 rounded border border-white/10 p-3"><summary className="cursor-pointer text-xs text-money">Replay and public-byte receipts</summary>
        <dl className="mt-3 space-y-2 text-xs text-muted">
          <div><dt>Original runner revision</dt><dd className="num break-all text-mist">{REPLAY_REVISION}</dd></div>
          <div><dt>Original M120 receipt SHA-256 (legacy v1)</dt><dd className="num break-all text-mist">{REPLAY_RECEIPT}</dd></div>
          <div><dt>Original M240 runner revision</dt><dd className="num break-all text-mist">{CRYPTO_REPLAY_REVISION}</dd></div>
          <div><dt>Original M240 receipt SHA-256 (v2)</dt><dd className="num break-all text-mist">{CRYPTO_REPLAY_RECEIPT}</dd></div>
          <div><dt>Unchanged public 323-file snapshot SHA-256</dt><dd className="num break-all text-mist">{PUBLIC_RECEIPT}</dd></div>
        </dl><p className="mt-2 text-xs text-muted">This page presents the locally reported digest; independent checking requires the original receipt and separately retained digest. The M120 frozen misleading real-data note does not change the synthetic input identity; M240 additionally verified unchanged post-run source and dependency lock.</p>
      </details>
      <p className="mt-3 text-xs"><SourceLink path="reports/extension_120_milestones.md">Full M120 evidence and matched-calendar results</SourceLink>{" | "}<SourceLink path="reports/extension_240_milestones.md">Full M240 evidence and matched-calendar results</SourceLink></p>
    </Panel>:null}
    <Panel title="Research-readiness matrix" subtitle="Pinned report states only, not a live readiness score, publication guarantee or current training status. Evidence is bounded; blocked states and unmet prerequisites are not validated.">
      <div className="max-w-sm"><Select label="Readiness state" value={readiness} options={READINESS_OPTIONS} onChange={setReadiness}/></div>
      <p role="status" aria-live="polite" className="mt-2 text-xs text-muted">{readinessRows.length} readiness areas shown</p>
      <div className="mt-3 grid gap-2 sm:grid-cols-2">{readinessRows.map(row=><article key={row.area} data-readiness-state={row.state} className="min-w-0 rounded border border-white/10 p-3">
        <Badge tone={row.state==="evidence"?"muted":"amber"}>{READINESS_OPTIONS.find(o=>o.value===row.state)?.label}</Badge>
        <h3 className="mt-2 text-sm font-medium text-mist">{row.area}</h3>
        <p className="mt-2 text-xs leading-relaxed break-words text-muted">{row.evidence}</p>
        <details className="mt-2"><summary className="cursor-pointer text-xs text-money">Next prerequisite</summary><p className="mt-2 text-xs leading-relaxed text-muted">{row.prerequisite}</p></details>
        <p className="mt-2 text-xs"><SourceLink path={row.source}>Pinned source</SourceLink></p>
      </article>)}</div>
    </Panel>
    <Panel title="Data rights and research limitations" subtitle="The repository's data register documents distinct source restrictions; public visibility is not commercial permission.">
      <div className="grid gap-2 sm:grid-cols-2">{LICENSES.map(([dataset,licence,restriction])=><div key={dataset} className="rounded border border-white/10 p-3">
        <h3 className="text-xs font-semibold text-mist">{dataset}</h3><p className="mt-1 text-xs text-muted">{licence}</p>
        <p className="mt-1 text-xs text-muted">{restriction}</p></div>)}</div>
      <p className="mt-3 text-xs text-muted">Review current source terms and obtain suitable licences before commercial use of data, data-dependent outputs or models. Synthetic results, incomplete membership, vendor gaps, unknown graph labels, model selection and prior holdout reopening limit interpretation. No live trading, live mining, investment advice or AML alerting.</p>
      <p className="mt-3 text-xs"><SourceLink path="DATASETS.md">Pinned dataset and licence register</SourceLink></p>
    </Panel>
    <Panel title="520 milestone registers and reproduction sources" subtitle="Thirteen consecutive 40-milestone registers at a fixed Git commit; links require network when opened.">
      <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">{DOCS.slice(0,REGISTER_COUNT).map(doc=><li key={doc.path} className="rounded border border-white/10 p-3 text-sm"><SourceLink path={doc.path}>{doc.title}</SourceLink></li>)}</ul>
      <details className="mt-3 rounded border border-white/10 p-3"><summary className="cursor-pointer text-xs text-money">Additional source reports and scripts</summary>
        <ul className="mt-3 space-y-2 text-xs">{DOCS.slice(REGISTER_COUNT).map(doc=><li key={doc.path}><SourceLink path={doc.path}>{doc.title}</SourceLink></li>)}</ul>
      </details>
    </Panel>
    <Panel title="Copy or download reproduction steps" subtitle="Local commands only; none execute in the browser. Placeholder paths and digest values must be replaced.">
      <div className="flex flex-wrap gap-2"><Button onClick={download}>Download reproduction plan</Button><Button variant="ghost" onClick={copy}>Copy reproduction plan</Button></div>
      <p role="status" className="mt-2 text-xs text-muted">{copyStatus}</p>
      <details className="mt-3 rounded border border-white/10 p-3"><summary className="cursor-pointer text-xs text-money">Full selectable reproduction plan</summary>
        <label className="mt-3 block text-xs text-muted">Reproduction text (read-only)
          <textarea readOnly value={plan} onFocus={e=>e.target.select()} rows={8} className="num mt-1 w-full resize-y rounded-md border border-white/10 bg-ink-900 p-2 text-xs text-mist"/>
        </label>
      </details>
      <div className="mt-3 space-y-2">{STEPS.map(step=><details key={step.title} className="min-w-0 rounded border border-white/10 p-3">
        <summary className="cursor-pointer text-xs font-medium text-money">{step.title}</summary>
        <p className="mt-2 text-xs text-muted">{step.note}</p>
        <pre className="num mt-2 overflow-x-auto whitespace-pre-wrap break-words rounded bg-ink-900 p-2 text-xs text-mist">{step.command}</pre>
        <p className="mt-2 text-xs"><SourceLink path={step.source}>Pinned instructions or implementation</SourceLink></p>
      </details>)}</div>
    </Panel>
  </section>;
}
