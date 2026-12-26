"use client";
import {useRef,useState,type KeyboardEvent} from "react";
import {Panel} from "@/components/Ui";
import {CATEGORY,CODES,YEARS,type CoverageReview,type CoverageView} from "@/lib/sourceCoverageReview";
import {coverageVisualModel,cellText,type CoverageCell,type CoverageYear} from "@/lib/sourceCoverageVisuals";
const short={ "099741":"Euro FX","133741":"Bitcoin","133742":"Micro BTC","13874A":"E-mini S&P"} as const;
const shades=["bg-ink-900 border-dashed","bg-risk/5","bg-risk/10","bg-risk/20","bg-risk/30"];
const pct=(v:number,n:number)=>100*v/n+"%";
export function CaptureTimeline({review,view,onView}:{review:CoverageReview;view:CoverageView;onView:(v:CoverageView)=>void}){
 const model=coverageVisualModel(review,view,"2026");
 return <div id="coverage-timeline" className="mt-4">
  <p className="text-xs font-semibold uppercase tracking-wider text-muted">Capture timeline · schematic checkpoints, not time-scaled</p>
  <ol className="mt-2 grid gap-2 sm:grid-cols-3">{model.timeline.map((step,i)=><li key={step.id} className="min-w-0">
   <button type="button" onClick={()=>onView(step.id)} aria-pressed={step.active} aria-label={step.label+": "+step.state+(step.stamp?", "+step.stamp+" UTC":"")} className={`w-full rounded-lg border p-3 text-left focus-visible:outline focus-visible:outline-2 focus-visible:outline-money ${step.active?"border-money/50 bg-money/10":"border-white/10 bg-ink-900/50 hover:border-risk/35"}`}>
    <span className="block text-[11px] text-muted">Checkpoint {i+1}{step.active?" · selected":""}</span><span className="mt-1 block text-sm font-semibold text-mist">{step.label}</span><span className="mt-1 block text-xs text-muted">{step.state}</span>{step.stamp&&<span className="num mt-2 block break-all text-xs text-mist">{step.stamp}</span>}
   </button></li>)}</ol>
  {!model.visible&&<p className="mt-2 text-xs text-muted">Capture dates and quantitative data are withheld in the before-capture view.</p>}
 </div>;
}
export default function CoverageVisuals({review,view,year,onYear}:{review:CoverageReview;view:CoverageView;year:CoverageYear;onYear:(y:CoverageYear)=>void}){
 const model=coverageVisualModel(review,view,year),[picked,setPicked]=useState<{year:CoverageYear;code:string}|null>(null),refs=useRef(new Map<string,HTMLButtonElement>());
 if(!model.visible)return null;
 const selected=model.cells.find(c=>c.year===picked?.year&&c.code===picked.code)??model.breakdown[0];
 function select(cell:CoverageCell){setPicked({year:cell.year,code:cell.code});}
 function key(e:KeyboardEvent<HTMLButtonElement>,c:CoverageCell){
  let row=YEARS.indexOf(c.year),col=CODES.indexOf(c.code);
  if(e.key==="ArrowRight")col=Math.min(col+1,CODES.length-1);
  else if(e.key==="ArrowLeft")col=Math.max(col-1,0);
  else if(e.key==="ArrowDown")row=Math.min(row+1,YEARS.length-1);
  else if(e.key==="ArrowUp")row=Math.max(row-1,0);
  else if(e.key==="Home")col=0;
  else if(e.key==="End")col=CODES.length-1;
  else return;
  e.preventDefault();refs.current.get(YEARS[row]+":"+CODES[col])?.focus();
 }
 return <div id="coverage-dashboard" className="space-y-5">
  <Panel title="Year × contract coverage" subtitle="Each cell shows reconciled labels divided by that year's source-label axis. Counts are exact; color bands do not imply a price, return or probability.">
   <p id="heatmap-instructions" className="text-xs text-muted">Tab or use arrow keys across cells; focus, hover or tap to reveal exact label counts. Activating a cell also selects its year below.</p>
   <div className="mt-3 flex flex-wrap gap-2 text-xs text-muted" aria-label="Reconciled coverage legend">{["0%","Above 0%, below 50%","50% to below 75%","75% to below 100%","100%"].map((label,i)=><span key={label} className="flex items-center gap-1"><span aria-hidden="true" className={`h-3 w-4 rounded border border-white/25 ${shades[i]}`}/>{label}</span>)}</div>
   <div className="relative mt-3 overflow-x-auto" role="region" aria-label="Scrollable year and contract coverage heatmap" tabIndex={0}>
    <table className="w-full min-w-[430px] text-center text-xs text-muted"><caption className="mb-2 text-left text-sm font-semibold text-mist">Exact reconciled report-label support by year and selected contract</caption><thead><tr><th scope="col" className="p-1 text-left">Year</th>{CODES.map(code=><th key={code} scope="col" className="p-1" title={CATEGORY[code]}><span aria-hidden="true">{short[code]}</span><span className="sr-only">{CATEGORY[code]}</span></th>)}</tr></thead><tbody>{YEARS.map(y=><tr key={y}><th scope="row" className="p-1 text-left text-mist">{y}</th>{CODES.map(code=>{const c=model.cells.find(x=>x.year===y&&x.code===code)!,active=selected?.year===y&&selected.code===code;return <td key={code} className="p-1"><button ref={el=>{const k=y+":"+code;if(el)refs.current.set(k,el);else refs.current.delete(k);}} type="button" data-coverage-cell={y+":"+code} aria-label={cellText(c)} aria-pressed={active} aria-describedby={active?"coverage-cell-detail":undefined} onFocus={()=>select(c)} onPointerEnter={()=>select(c)} onClick={()=>{select(c);onYear(c.year);}} onKeyDown={e=>key(e,c)} className={`num min-h-10 w-full rounded-md border px-1 py-2 text-xs font-semibold text-mist focus-visible:outline focus-visible:outline-2 focus-visible:outline-money ${shades[c.intensity]} ${active?"border-money":"border-white/20"}`}>{c.reconciled}/{c.total}</button></td>;})}</tr>)}</tbody></table>
   </div>
   {selected&&<div id="coverage-cell-detail" role="status" aria-live="polite" className="mt-3 min-h-20 rounded border border-money/30 bg-ink-900/60 p-3"><p className="font-semibold text-mist">{selected.year} · {selected.category}</p><p className="mt-1 text-sm text-muted">{selected.reconciled} reconciled / {selected.total} report labels · {selected.observed} observed</p><p className="mt-1 text-xs text-muted">{selected.quarantined} observed quarantined · {selected.notObserved} not observed for this code. Neither is assigned a return or price.</p></div>}
  </Panel>
  <Panel title={year+" · selected contract support decomposition"} subtitle="Per code, annual source-label axis = reconciled + observed quarantined + not observed. Denominators are separate; no pooled cross-contract count.">
   <div className="flex flex-wrap gap-3 text-xs text-muted"><span className="inline-flex items-center gap-1"><span aria-hidden="true" className="h-2 w-4 bg-risk"/>Reconciled</span><span className="inline-flex items-center gap-1"><span aria-hidden="true" className="h-2 w-4 bg-money"/>Observed quarantined</span><span className="inline-flex items-center gap-1"><span aria-hidden="true" className="h-2 w-4 bg-ink-800 border border-white/25"/>Not observed</span></div>
   <div className="mt-3 space-y-3">{model.breakdown.map(c=><div key={c.code} className="rounded-lg border border-white/10 p-3"><p className="text-sm font-semibold text-mist">{c.category}</p><div role="img" aria-label={cellText(c)} className="mt-2 flex h-4 overflow-hidden rounded border border-white/10 bg-ink-900"><span className="bg-risk" style={{width:pct(c.reconciled,c.total)}}/><span className="bg-money" style={{width:pct(c.quarantined,c.total)}}/><span className="bg-ink-800" style={{width:pct(c.notObserved,c.total)}}/></div><div className="mt-2 grid grid-cols-3 gap-2 text-xs text-muted"><p><span className="num font-semibold text-mist">{c.reconciled}</span> reconciled</p><p><span className="num font-semibold text-mist">{c.quarantined}</span> quarantined</p><p><span className="num font-semibold text-mist">{c.notObserved}</span> not observed</p></div></div>)}</div>
   {model.currentAllSource?<div className="mt-4 rounded border border-white/10 p-3"><p className="text-sm font-semibold text-mist">{year} current archive · all-contract source rows</p><div role="img" aria-label={model.currentAllSource.nonQuarantined+" non-quarantined rows and "+model.currentAllSource.quarantined+" quarantined rows out of "+model.currentAllSource.total+" source rows"} className="mt-2 flex h-4 overflow-hidden rounded bg-ink-800"><span className="bg-risk" style={{width:pct(model.currentAllSource.nonQuarantined,model.currentAllSource.total)}}/><span className="bg-money" style={{width:pct(model.currentAllSource.quarantined,model.currentAllSource.total)}}/></div><p className="mt-2 text-xs text-muted"><span className="num text-mist">{model.currentAllSource.nonQuarantined}</span> non-quarantined · <span className="num text-mist">{model.currentAllSource.quarantined}</span> quarantined · <span className="num text-mist">{model.currentAllSource.total}</span> source rows. Different denominator from selected contract labels.</p></div>:<p className="mt-3 text-xs text-muted">All-contract source-row denominator is not included in this historical aggregate. No all-contract percentage inferred.</p>}
  </Panel>
 </div>;
}
