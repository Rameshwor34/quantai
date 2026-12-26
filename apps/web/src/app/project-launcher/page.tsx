"use client";
import {useState,useRef,type DragEvent} from "react";
import {Badge,Button,Panel} from "@/components/Ui";
import {PROJECT_KINDS,PROJECT_CAPS,ProjectInputError,demoProjectInputs,runLocalProject,projectManifest,projectManifestReceipt,type ProjectKind,type ProjectInput,type ProjectResult,type Pin} from "@/lib/privateProjectLauncher";
import type {ReturnBasis,Calendar} from "@/lib/externalStrategyValidation";
import {PROJECT_GUIDE,EXAMPLE_FORECAST,intakeChecks,generatedProjectExample,detectGeneratedProjectInput,projectRecovery} from "@/lib/projectIntakeGuide";
const names={strategy:"Strategy returns",forecast:"Binary event forecasts",portfolio:"Fixed-basket valuation"};
type Config={selected:boolean;file:File|null;mode:"local_computed"|"supplied"|"";pin:string};
const initial=():Record<ProjectKind,Config>=>({strategy:{selected:false,file:null,mode:"",pin:""},forecast:{selected:false,file:null,mode:"",pin:""},portfolio:{selected:false,file:null,mode:"",pin:""}});
const words=(x:string)=>x.replace(/_/g," ");
function download(text:string,name:string){const url=URL.createObjectURL(new Blob([text],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download=name;a.click();window.setTimeout(()=>URL.revokeObjectURL(url),1000);}
export default function Launcher(){
 const [configs,setConfigs]=useState(initial),[basis,setBasis]=useState<ReturnBasis|"">(""),[clock,setClock]=useState<Calendar|"">(""),[horizon,setHorizon]=useState(""),[cutoff,setCutoff]=useState(""),[block,setBlock]=useState(""),[fixed,setFixed]=useState(false);
 const [result,setResult]=useState<ProjectResult|null>(null),[origin,setOrigin]=useState<"local_files"|"generated_demo">("local_files"),[busy,setBusy]=useState(false),[error,setError]=useState(""),[status,setStatus]=useState("");
 const generation=useRef(0),[resetKey,setResetKey]=useState(0),pickers=useRef<Partial<Record<ProjectKind,HTMLInputElement|null>>>({});
 const [examplePins,setExamplePins]=useState<Partial<Record<ProjectKind,string>>>({}),[recovery,setRecovery]=useState<ReturnType<typeof projectRecovery>|null>(null);
 const selected=PROJECT_KINDS.filter(k=>configs[k].selected);
 const checks=(k:ProjectKind)=>{const c=configs[k];return intakeChecks(k,{selected:c.selected,bytes:c.file?.size??null,mode:c.mode,pin:c.pin,basis,clock,horizon,cutoff,block,fixed});};
 const ready=selected.length>0&&selected.every(k=>checks(k).every(x=>x.ready));
 const manifest=result?projectManifest(result,origin):null;
 function clearResult(){setResult(null);setError("");setStatus("");setRecovery(null);}
 function invalidate(){generation.current++;clearResult();}
 function update(k:ProjectKind,p:Partial<Config>){invalidate();setConfigs(prev=>({...prev,[k]:{...prev[k],...p}}));}
 function pick(k:ProjectKind,files:FileList|null,fromDrop=false){
  if(busy)return;
  if(!files||files.length!==1||!files[0].size||files[0].size>PROJECT_CAPS[k]){if(pickers.current[k])pickers.current[k]!.value="";update(k,{file:null});setError("Choose exactly one nonempty file within this family byte limit.");setRecovery({family:k,phase:"admission",reason:"Choose exactly one nonempty file within this family byte limit.",remedy:"Select an original file within the published family limit. No data were substituted."});return;}
  if(fromDrop&&pickers.current[k])pickers.current[k]!.value="";update(k,{file:files[0]});
 }
 function drop(k:ProjectKind,e:DragEvent<HTMLDivElement>){e.preventDefault();pick(k,e.dataTransfer.files,true);}
 function clear(){generation.current++;setConfigs(initial());setResetKey(k=>k+1);setBasis("");setClock("");setHorizon("");setCutoff("");setBlock("");setFixed(false);setBusy(false);setExamplePins({});invalidate();}
 async function run(demo:boolean){
  if(!demo&&!ready){setError("Complete the readiness checklist before validating.");return;}
  const job=++generation.current;setBusy(true);clearResult();setStatus("Reading local inputs and validating every selected family before any report.");
  const inputs:ProjectInput[]=[];
  try{
   if(demo){inputs.push(...demoProjectInputs());}else{
    for(const k of selected){
     const c=configs[k],file=c.file!;
     const bytes=new Uint8Array(await file.slice(0,PROJECT_CAPS[k]+1).arrayBuffer());
     if(bytes.length!==file.size){bytes.fill(0);throw Error("File changed while reading.");}
     const pin:Pin=c.mode==="supplied"?{mode:"supplied",expected:c.pin}:{mode:"local_computed"};
     if(k==="strategy")inputs.push({kind:k,bytes,pin,declaration:{basis:basis as ReturnBasis,calendar:clock as Calendar}});
     else if(k==="forecast")inputs.push({kind:k,bytes,pin,declaration:{horizon_minutes:Number(horizon),as_of_utc:cutoff,block_length_issue_clusters:Number(block)}});
     else inputs.push({kind:k,bytes,pin,declaration:{holding_basis:"fixed_long_only_no_liabilities"}});
    }
   }
   let generated=demo;if(!demo){const matches=await Promise.all(inputs.map(async input=>({kind:input.kind,match:await detectGeneratedProjectInput(input.kind,input.bytes)})));const count=matches.filter(x=>x.match).length;if(count&&count!==matches.length)throw new ProjectInputError(matches.find(x=>x.match)!.kind,"admission","Bundled generated files cannot be mixed with other local inputs.");generated=count===matches.length;}
   if(generation.current!==job)return;
   const validated=await runLocalProject(inputs);
   if(generation.current===job){setResult(validated);setOrigin(generated?"generated_demo":"local_files");setStatus(generated?"Generated sample identity confirmed. Aggregate receipts are synthetic evidence only.":"All selected sources validated locally. Aggregate receipts are available; no source authenticity or clearance established.");setConfigs(initial());setResetKey(x=>x+1);setBasis("");setClock("");setHorizon("");setCutoff("");setBlock("");setFixed(false);}
  }catch(e){if(generation.current===job){const reason=projectRecovery(e);setRecovery(reason);setError(reason.reason);setStatus("");}}
  finally{inputs.forEach(x=>x.bytes.fill(0));if(generation.current===job)setBusy(false);}
 }
 async function exportManifest(){if(!result)return;const job=generation.current;try{const receipt=await projectManifestReceipt(result,origin);if(job===generation.current)download(receipt,"quantai-private-project-manifest.json");}catch{setError("Manifest generation failed.");}}
 async function downloadExample(k:ProjectKind){const job=generation.current;let bytes:Uint8Array|undefined;try{const e=await generatedProjectExample(k);bytes=e.bytes;if(job!==generation.current)return;const url=URL.createObjectURL(new Blob([new Uint8Array(bytes)],{type:e.contentType}));const a=document.createElement("a");a.href=url;a.download=e.filename;a.click();window.setTimeout(()=>URL.revokeObjectURL(url),1000);setExamplePins(prev=>({...prev,[k]:e.pin}));}catch{if(job===generation.current)setError("Generated sample download failed. No local inputs were changed.");}finally{bytes?.fill(0);}}
 function exampleDeclarations(k:ProjectKind){invalidate();if(k==="strategy"){setBasis("gross");setClock("business_daily");}else if(k==="forecast"){setHorizon(String(EXAMPLE_FORECAST.horizon_minutes));setCutoff(EXAMPLE_FORECAST.as_of_utc);setBlock(String(EXAMPLE_FORECAST.block_length_issue_clusters));}else setFixed(true);}
 const inputClass="mt-1 block w-full min-w-0 rounded border border-white/10 bg-ink-900 p-2 text-mist";
 return <main id="private-project-launcher" className="mx-auto max-w-5xl space-y-5 px-4 py-6 sm:px-6">
 <style jsx global>{`@media print {body:has(#private-project-launcher){background:white!important;color:#101820!important}body:has(#private-project-launcher) header.sticky,body:has(#private-project-launcher) footer{display:none!important}#private-project-launcher section,#private-project-launcher article,#private-project-launcher section div{color:#101820!important;background:white!important;box-shadow:none!important}#private-project-launcher h1,#private-project-launcher h2,#private-project-launcher h3,#private-project-launcher p,#private-project-launcher li,#private-project-launcher span,#private-project-launcher dd,#private-project-launcher dt{color:#101820!important}#private-project-launcher article{break-inside:avoid}}`}</style>
 <header className="space-y-2"><p className="text-xs uppercase tracking-[0.18em] text-risk">QuantAI / private project intake</p><h1 className="text-3xl font-semibold text-mist sm:text-4xl">Project Launcher</h1><p className="text-sm text-muted">Run one to three distinct local validation families together. This browser protocol calculates descriptive aggregates directly, not a native dossier or a pooled financial score.</p><div className="flex flex-wrap gap-2"><Badge tone="teal">Local calculations</Badge><Badge tone="muted">No uploads</Badge><Badge tone="amber">No clearances</Badge></div></header>
 <div className="space-y-4 print:hidden"><Panel title="Choose local research inputs" subtitle="Every selected family must pass before any report is retained. Choose only files you intend to process on this device.">
 <p className="mb-3 text-sm text-muted">New to the file formats? Select a family, download the generated sample and review its declarations, then manually select that file. Downloading never changes declarations or fills a file. Generated examples are not actual evidence.</p>
 <div className="grid gap-3">{PROJECT_KINDS.map(k=>{const c=configs[k];return <fieldset key={k} disabled={busy} className="min-w-0 rounded-lg border border-white/10 p-4">
 <legend className="px-2 text-sm font-semibold text-mist"><label><input type="checkbox" checked={c.selected} onChange={e=>update(k,{selected:e.target.checked,file:null,pin:"",mode:""})}/> {names[k]}</label></legend>
 {c.selected&&<div className="space-y-3">
 <details className="rounded border border-white/10 p-3"><summary className="cursor-pointer text-sm font-semibold text-mist">Format and generated file example</summary><p className="mt-2 text-xs text-muted">{PROJECT_GUIDE[k].format} · {PROJECT_GUIDE[k].check}</p><p className="mt-2 break-all text-xs text-muted">{PROJECT_GUIDE[k].schema}</p><p className="mt-2 text-xs text-muted">{PROJECT_GUIDE[k].declaration}</p><div className="mt-3 flex flex-wrap gap-2"><Button variant="ghost" onClick={()=>void downloadExample(k)}>Download generated {k} sample</Button><Button variant="ghost" onClick={()=>exampleDeclarations(k)}>Use example declarations only</Button></div>{examplePins[k]&&<p role="status" className="mt-2 break-all text-xs text-muted">Generated sample SHA-256: <code>{examplePins[k]}</code>. This is a bundled fixture pin, not independent attestation. Choose the downloaded file manually.</p>}</details>
 <ul aria-label={names[k]+" readiness checklist"} className="space-y-1 text-xs text-muted">{checks(k).map(x=><li key={x.key} className="rounded border border-white/10 p-2"><span className={x.ready?"text-risk":"text-money"}>{x.ready?"Ready":"Needs input"}: {x.label}</span>{!x.ready&&<span className="ml-2">{x.remedy}</span>}</li>)}</ul>
 {k==="strategy"&&<div className="grid gap-3 sm:grid-cols-2"><label className="text-sm text-muted">Return basis<select className={inputClass} value={basis} onChange={e=>{invalidate();setBasis(e.target.value as ReturnBasis|"");}}><option value="">Choose basis</option><option value="gross">Gross</option><option value="net">Net</option></select></label><label className="text-sm text-muted">Calendar clock<select className={inputClass} value={clock} onChange={e=>{invalidate();setClock(e.target.value as Calendar|"");}}><option value="">Choose clock</option><option value="business_daily">Business daily</option><option value="calendar_daily">Calendar daily</option></select></label></div>}
 {k==="forecast"&&<div className="grid gap-3 sm:grid-cols-3"><label className="text-sm text-muted">Horizon minutes<input className={inputClass} type="number" min="1" value={horizon} onChange={e=>{invalidate();setHorizon(e.target.value);}}/></label><label className="text-sm text-muted">As-of UTC cutoff<input className={inputClass} placeholder="YYYY-MM-DDTHH:mm:ssZ" value={cutoff} onChange={e=>{invalidate();setCutoff(e.target.value);}}/></label><label className="text-sm text-muted">Block length (issue clusters)<input className={inputClass} type="number" min="1" value={block} onChange={e=>{invalidate();setBlock(e.target.value);}}/></label></div>}
 {k==="portfolio"&&<label className="block text-sm text-muted"><input type="checkbox" checked={fixed} onChange={e=>{invalidate();setFixed(e.target.checked);}}/> I declare fixed long-only holdings with no liabilities, as required by the valuation schema.</label>}
 <div className="grid gap-3 sm:grid-cols-2"><label className="text-sm text-muted">{names[k]} pin mode<select className={inputClass} value={c.mode} onChange={e=>update(k,{mode:e.target.value as Config["mode"],pin:""})}><option value="">Choose pin mode</option><option value="supplied">Supply separately obtained SHA-256</option><option value="local_computed">Compute locally (not independent)</option></select></label>
 {c.mode==="supplied"&&<label className="text-sm text-muted">{names[k]} expected SHA-256<input className={inputClass} autoComplete="off" spellCheck={false} maxLength={64} value={c.pin} onChange={e=>update(k,{pin:e.target.value})}/></label>}</div>
 <div className="min-w-0 rounded border border-dashed border-risk/40 p-3" onDragOver={e=>e.preventDefault()} onDrop={e=>drop(k,e)}><label className="block text-sm text-muted" htmlFor={"project-file-"+k}>Choose or drop {names[k]} {k==="portfolio"?"JSON":"CSV"}</label><input id={"project-file-"+k} ref={el=>{pickers.current[k]=el;}} key={resetKey} type="file" accept={k==="portfolio"?".json,application/json":".csv,text/csv"} onChange={e=>pick(k,e.target.files)} className="mt-2 block w-full min-w-0 text-sm text-muted"/><p className="mt-2 text-xs text-muted">{c.file?"File selected":"No file selected"} · max {PROJECT_CAPS[k]/1024} KiB</p></div>
 </div>}</fieldset>;})}</div>
 <div className="mt-4 flex flex-wrap gap-2"><Button disabled={busy||!ready} onClick={()=>void run(false)}>Validate selected project</Button><Button variant="ghost" disabled={busy||selected.length>0} onClick={()=>void run(true)}>Run generated examples</Button><Button variant="ghost" onClick={clear}>Clear / cancel</Button></div>
 <p role="status" aria-live="polite" className="mt-3 text-sm text-muted">{status}</p>{error&&<div role="alert" className="mt-2 rounded border border-alert/40 p-3 text-sm text-red-300"><p>{recovery?.family?names[recovery.family]+(recovery.phase?" · "+recovery.phase:"")+": ":""}{error} No project results retained.</p>{recovery&&<p className="mt-2 text-muted">{recovery.remedy}</p>}</div>}
 </Panel></div>
 <Panel title="Project manifest" subtitle="Separate observation units and evidence status; never pooled or ranked.">
 {!manifest?<p className="text-sm text-muted">No completed project. Select local inputs or run generated examples.</p>:<><p className="mb-3 text-sm text-money">{origin==="generated_demo"?"Generated examples only; bundled fixture pins are not independent attestation.":"Local supplied files; declared provenance is unverified."}</p>
 <div className="grid gap-3 sm:grid-cols-3">{manifest.items.map(r=><article key={r.kind} className="min-w-0 rounded border border-white/10 p-3"><h3 className="font-semibold text-mist">{names[r.kind]}</h3><p className="mt-2 text-sm text-money">{words(r.status)}</p><p className="mt-2 text-sm text-muted">{r.reported_units} {words(r.reported_unit)}</p><p className="text-sm text-muted">Paired support: {r.paired_support_count??"not applicable"}</p><p className="text-sm text-muted">{r.pin_status==="local_computed"?"Local computed pin":"Supplied pin matches; independence not verified"}</p><p className="text-xs text-muted">Source arithmetic recomputed locally</p><Button variant="ghost" className="mt-2 print:hidden" onClick={()=>download(result!.find(x=>x.kind===r.kind)!.receipt,"quantai-"+r.kind+"-browser-receipt.json")}>Download {r.kind} aggregate receipt</Button></article>)}</div>
 <p className="mt-3 text-sm text-muted">Missing families: {manifest.missing_kinds.map(k=>names[k]).join(", ")||"None (presence only)"}</p>
 <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-muted">{manifest.unknown.map(x=><li key={x}>{words(x)}</li>)}{manifest.limitations.map(x=><li key={x}>{x}</li>)}</ul>
 <div className="mt-4 grid gap-2 sm:grid-cols-2">{Object.keys(manifest.authorization).map(k=><p key={k} className="rounded border border-money/25 p-2 text-sm text-money">{words(k)}: not cleared</p>)}</div>
 <div className="mt-4 flex flex-wrap gap-2 print:hidden"><Button onClick={()=>void exportManifest()}>Download privacy-reduced manifest</Button><Button variant="ghost" onClick={()=>window.print()}>Print manifest</Button></div></>}
 <p className="mt-3 text-xs text-muted">The manifest excludes source hashes, raw rows, paths, dates, instruments, balances and financial metrics. Individual aggregates contain sensitive metrics and declarations; download them deliberately. No storage writes or uploads from the launcher. Clear or leave the page to discard local state; browser memory is not a secure erasure guarantee.</p>
 </Panel></main>;
}
