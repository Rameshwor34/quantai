"use client";

import {useRef,useState} from "react";
import {Badge,Button,Panel,ErrorPanel} from "@/components/Ui";
import {admitAggregate,compareAggregates,type AdmittedAggregate,type AggregateComparison} from "@/lib/aggregateComparison";
import {AGGREGATE_MAX_BYTES} from "@/lib/recipeJson";
import {fmtNum} from "@/lib/format";

type SlotName="left"|"right";
type Slot={data:AdmittedAggregate|null;pending:boolean;error:string|null};
const empty=():Slot=>({data:null,pending:false,error:null});
function show(v:number|null,unit:string){return v===null?"undefined":fmtNum(v,unit==="observations"?0:unit==="USD/kWh"?5:2)+(unit==="%"?"%":unit==="pp"?" pp":"");}

export default function AggregateComparisonWorkbench(){
  const [slots,setSlots]=useState<Record<SlotName,Slot>>({left:empty(),right:empty()});
  const [result,setResult]=useState<AggregateComparison|null>(null),[error,setError]=useState<string|null>(null),[status,setStatus]=useState("");
  const generation=useRef({left:0,right:0});
  function update(side:SlotName,value:Slot){setSlots(previous=>({...previous,[side]:value}));}
  async function read(side:SlotName,file:File|undefined){
    if(!file)return;
    const ticket=++generation.current[side];
    setResult(null);setError(null);setStatus("Previous comparison cleared. Loading a local aggregate file.");
    update(side,{data:null,pending:true,error:null});
    if(file.size>AGGREGATE_MAX_BYTES){update(side,{data:null,pending:false,error:"Aggregate file exceeds 4 MiB. Use a current full result JSON."});setStatus("Import rejected; no comparison available.");return;}
    try{
      // Preserve a UTF-8 BOM for strict rejection rather than silently normalising supplied bytes.
      const text=new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(await file.arrayBuffer());
      const data=await admitAggregate(text);
      if(ticket!==generation.current[side])return;
      update(side,{data,pending:false,error:null});setStatus("Aggregate admitted for comparison; no experiment was rerun.");
    }catch(e){if(ticket===generation.current[side]){update(side,{data:null,pending:false,error:e instanceof Error?e.message:"Aggregate file could not be admitted."});setStatus("Import rejected; no comparison available.");}}
  }
  function clear(){
    generation.current.left++;generation.current.right++;
    setSlots({left:empty(),right:empty()});setResult(null);setError(null);setStatus("Both imported results cleared.");
  }
  const ready=!!slots.left.data&&!!slots.right.data&&!slots.left.pending&&!slots.right.pending;
  function compare(){
    if(!ready||!slots.left.data||!slots.right.data)return;
    setError(null);setResult(null);
    try{
      const comparison=compareAggregates(slots.left.data,slots.right.data);
      setResult(comparison);setStatus(comparison.compatible?"Compatible aggregate comparison ready.":"Imports are incompatible; no metric delta was calculated.");
    }catch(e){setError(e instanceof Error?e.message:"Aggregate comparison failed.");}
  }
  function download(){
    if(!result?.compatible)return;
    const url=URL.createObjectURL(new Blob([JSON.stringify(result,null,2)],{type:"application/json"}));
    const link=document.createElement("a");link.href=url;link.download="quantai-aggregate-comparison.json";link.click();
    window.setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  return <section id="aggregate-comparison-workbench" aria-label="Offline aggregate result comparison" className="mb-4 space-y-4 scroll-mt-24">
    <Panel title="Compare two previously exported aggregate results" right={<Badge tone="amber">local import only</Badge>}
      subtitle="Inspect supplied Execution Capacity or MineAI full result JSON with embedded current recipe. This workbench never runs the models, fetches inputs, uploads files or signs results.">
      <p className="text-xs text-muted">Each file is limited to 4 MiB and read only in your browser. Admission checks the claimed source and recipe identities, version, schemas, clocks and internal arithmetic. A file hash identifies the supplied UTF-8 bytes, not authenticated experiment provenance. Coordinated alteration may pass internal checks. Historical snapshots, recipe-only files and cross-family comparisons are refused.</p>
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        {(["left","right"] as const).map(side=><div className="min-w-0 rounded border border-white/10 p-3" key={side}>
          <label className="block text-xs text-muted">{side==="left"?"Left aggregate JSON":"Right aggregate JSON"}
            <input type="file" accept=".json,application/json" onChange={e=>{const file=e.target.files?.[0];e.target.value="";void read(side,file);}}
              className="mt-1 block w-full min-w-0 rounded border border-white/10 bg-ink-900 p-2 text-xs text-mist"/>
          </label>
          {slots[side].pending?<p role="status" className="mt-2 text-xs text-muted">Checking aggregate shape and fingerprints…</p>:null}
          {slots[side].error?<ErrorPanel message={slots[side].error!}/>:null}
          {slots[side].data?<div className="mt-2 text-xs text-muted"><Badge tone="teal">admitted, not authenticated</Badge>
            <p className="mt-1">{slots[side].data!.classification}</p>
            <p className="mt-1 num break-all">Supplied file SHA-256: {slots[side].data!.fileSha256}</p></div>:null}
        </div>)}
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        <Button disabled={!ready} onClick={compare}>Compare admitted results</Button>
        <Button variant="ghost" onClick={clear}>Clear imported results</Button>
        <Button disabled={!result?.compatible} onClick={download}>Download aggregate comparison</Button>
      </div>
      <p role="status" aria-live="polite" className="mt-2 text-xs text-muted">{status}</p>
      {error?<ErrorPanel message={error}/>:null}
      {result&&!result.compatible?<div role="alert" className="mt-3 text-sm text-money">Incompatible exports: {result.reason}</div>:null}
    </Panel>
    {result?.compatible&&"classification" in result&&result.classification?<><Panel title="Compatible reported metrics" subtitle={result.classification}>
      <p className="text-xs text-muted">{result.semantics}</p>
      <p className="mt-2 text-xs text-muted">Changed assumption keys: {result.changed_assumption_keys.length?result.changed_assumption_keys.join(", "):"none"}.</p>
      <div className="mt-3 overflow-x-auto" role="region" aria-label="Matched aggregate metric table" tabIndex={0}>
        <table className="data"><caption className="sr-only">Matched metric differences, right export minus left export</caption>
          <thead><tr>{["Internal scenario","Metric","Value unit","Left export","Right export","Right minus left","Delta unit"].map(k=><th scope="col" key={k}>{k}</th>)}</tr></thead>
          <tbody>{result.rows.map(row=><tr key={row.scenario+row.metric}><td>{row.scenario}</td><th scope="row">{row.label}</th><td>{row.value_unit}</td>
            <td className="num">{show(row.left,row.value_unit)}</td><td className="num">{show(row.right,row.value_unit)}</td>
            <td className="num">{show(row.delta,row.delta_unit)}</td><td>{row.delta_unit}</td></tr>)}</tbody></table>
      </div>
    </Panel><Panel title="Internal reconciliation and interpretation limits" subtitle="Only aggregate identities that can be checked from these exports are reconciled. No original dataset rows, position matrices or Monte Carlo paths were read.">
      {(["left","right"] as const).map(side=><div key={side} className="mt-2 rounded border border-white/10 p-3">
        <h3 className="text-sm text-mist">{side==="left"?"Left export":"Right export"}</h3>
        {result.reconciliation[side].map(c=><p key={c.side+":"+c.unit} className="mt-2 text-xs text-muted">Scenario {c.side}: checked maximum {c.maxResidual===null?"not applicable":c.maxResidual.toExponential(3)+" "+c.unit}; reported maximum {c.reportedMaxResidual===null?"not separately supplied":c.reportedMaxResidual.toExponential(3)+" "+c.unit}. {c.scope}</p>)}
      </div>)}
      <p className="mt-3 text-xs text-muted">The comparison download contains matched scalar metrics, changed assumption names, identities, hashes and reconciliation notes only. No original imported result ledger, entered settings, file names or raw paths are copied.</p>
    </Panel></>:null}
  </section>;
}
