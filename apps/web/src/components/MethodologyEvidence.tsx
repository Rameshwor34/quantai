"use client";
import {useState} from "react";
import {Badge,Button,Panel,Select} from "@/components/Ui";
import {METHODOLOGY_REVISION,METHODOLOGY_REGISTER,QUESTIONS,studiesFor,studyFor,studySource,studyText,type Question} from "@/lib/methodologyEvidence";

export default function MethodologyEvidence(){
  const [question,setQuestion]=useState<Question>("inference");
  const [id,setId]=useState("finite-calibration");
  const choices=studiesFor(question);
  const study=studyFor(id);
  function chooseQuestion(value:Question){setQuestion(value);setId(studiesFor(value)[0].id);}
  function download(){const url=URL.createObjectURL(new Blob([studyText(study.id)],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="quantai-methodology-"+study.id+".json";a.click();globalThis.setTimeout(()=>URL.revokeObjectURL(url),1000);}
  return <section id="methodology-evidence" className="mb-4 scroll-mt-24" aria-label="Controlled methodology evidence explorer">
    <Panel title="Methodology stress witnesses" right={<Badge tone="amber">source-transcribed</Badge>} subtitle="Choose a research question, inspect exact bounded conditions and values, and take away the practical methodological implication. No studies run in the browser.">
      <p className="text-xs text-muted">Pinned revision <span className="num break-all">{METHODOLOGY_REVISION}</span> | <a href={METHODOLOGY_REGISTER} target="_blank" rel="noopener noreferrer" className="text-money underline">Published M561–M600 register</a>. Studies use separate conditions, units, data and estimands; do not pool rows or rank methods across studies.</p>
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <Select label="Research question to investigate" value={question} options={QUESTIONS.map(q=>({value:q.value,label:q.label}))} onChange={chooseQuestion}/>
        <Select label="Published methodology study" value={study.id} options={choices.map(s=>({value:s.id,label:s.title}))} onChange={setId}/>
      </div>
      <p role="status" aria-live="polite" className="mt-2 text-xs text-muted">{choices.length} {choices.length===1?"study":"studies"} in this question; selected {study.title}.</p>
      <article data-methodology-study={study.id} className="mt-3 min-w-0 rounded border border-white/10 p-3">
        <Badge tone={study.kind==="actual local metadata audit"?"amber":"muted"}>{study.kind}</Badge>
        <h3 className="mt-2 font-medium text-mist">{study.title}</h3>
        <p className="mt-2 text-xs leading-relaxed text-muted">{study.design}</p>
        <div className="mt-3 overflow-x-auto" role="region" aria-label="Source-reported study values" tabIndex={0}>
          <table className="data"><caption className="sr-only">{study.title}: source-reported metrics and conditions</caption><thead><tr>{study.columns.map(c=><th scope="col" key={c}>{c}</th>)}</tr></thead><tbody>{study.rows.map((row,i)=><tr key={i}>{row.map((v,j)=>j===0?<th scope="row" key={j}>{v}</th>:<td className="num" key={j}>{v}</td>)}</tr>)}</tbody></table>
        </div>
        <dl className="mt-3 space-y-3 text-xs leading-relaxed text-muted">
          <div><dt className="font-medium text-mist">Reported finding</dt><dd className="mt-1">{study.finding}</dd></div>
          <div><dt className="font-medium text-mist">Methodological implication</dt><dd className="mt-1">{study.practice}</dd></div>
        </dl>
        <details className="mt-3 rounded border border-white/10 p-2"><summary className="cursor-pointer text-xs text-money">Interpretation conditions and limits</summary><p className="mt-2 text-xs leading-relaxed text-muted">{study.limits}</p><p className="mt-2 text-xs text-muted">Reported local aggregate receipt or digest <span className="num break-all">{study.receipt}</span>; not independently rehashed in this explorer.</p></details>
        <p className="mt-3 text-xs"><a href={studySource(study.id)} target="_blank" rel="noopener noreferrer" className="text-money underline">Pinned source: M{study.source} register</a></p>
        <div className="mt-3 flex flex-wrap gap-2"><Button onClick={download}>Download selected study excerpt</Button></div>
        <details className="mt-3"><summary className="cursor-pointer text-xs text-money">Selectable source-transcribed study JSON</summary><label className="mt-2 block text-xs text-muted">Selected study JSON (read-only)<textarea readOnly value={studyText(study.id)} rows={8} onFocus={e=>e.target.select()} className="num mt-1 w-full rounded border border-white/10 bg-ink-900 p-2 text-xs text-mist"/></label></details>
      </article>
      <p className="mt-3 text-xs text-muted">For independent reproduction, use <a href="#command-plan-builder" className="text-money underline">local command planning</a> and <a href="#research-evidence-audit" className="text-money underline">the pinned evidence audit</a>. This explorer does not re-run calculations, authenticate input data or establish market skill, publication acceptance, or operational readiness.</p>
    </Panel>
  </section>;
}
