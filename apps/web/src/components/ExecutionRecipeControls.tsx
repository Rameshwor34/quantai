"use client";

import {useEffect,useRef,useState} from "react";
import {downloadPortableRecipeGuide} from "@/lib/recipeJson";
import {Badge,Button,ErrorPanel,Panel} from "@/components/Ui";
import {CAPACITY_FIELDS,type CapacitySettings} from "@/lib/executionCapacity";
import {createRecipe,panelPin,parseRecipe,recipeDifferences,recipeText,requireMatchingPanel,RECIPE_MAX_BYTES,RECIPE_SCHEMA,type ExecutionRecipe} from "@/lib/executionRecipe";

export default function ExecutionRecipeControls({panelId,verified,settings,stale,resetVersion,onApply}:{
  panelId:string;verified:boolean;settings:CapacitySettings;stale:boolean;resetVersion:number;onApply:(value:CapacitySettings)=>void;
}){
  const [text,setText]=useState(""),[preview,setPreview]=useState<ExecutionRecipe|null>(null);
  const [status,setStatus]=useState(""),[error,setError]=useState<string|null>(null);
  const generation=useRef(0);
  useEffect(()=>{
    generation.current++;
    setPreview(null);setError(null);setStatus("");
  },[panelId]);
  useEffect(()=>{
    generation.current++;
    setText("");setPreview(null);setError(null);setStatus("");
  },[resetVersion]);
  useEffect(()=>{setPreview(null);setStatus(message=>message.startsWith("Recipe validated")?"Applied settings changed; review again.":message);},[settings]);
  const pin=panelPin(panelId);
  const current=verified&&!stale?createRecipe(panelId,settings):null;
  const output=current?recipeText(current):"";
  const reviewed=preview?.panel.id===panelId&&preview.panel.sha256===pin.sha256?preview:null;
  const ready=verified&&!stale&&!!reviewed;
  const differences=reviewed?recipeDifferences(settings,reviewed.settings):[];
  function replaceText(value:string){
    generation.current++;setText(value);setPreview(null);setError(null);setStatus("");
  }
  async function readFile(file:File|undefined){
    if(!file)return;
    const ticket=++generation.current;
    setText("");setPreview(null);setError(null);setStatus("");
    if(file.size>RECIPE_MAX_BYTES){setError("Recipe file exceeds 8 KiB; choose a recipe-only JSON file.");return;}
    try{
      const result=new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer());
      if(ticket!==generation.current)return;
      setText(result);setStatus("File loaded locally. Review before applying.");
    }catch{if(ticket===generation.current)setError("Recipe file is not readable UTF-8 JSON.");}
  }
  function review(){
    setPreview(null);setError(null);setStatus("");
    try{
      if(!verified)throw new Error("Wait for the selected panel SHA-256 verification.");
      if(stale)throw new Error("Apply or reset the current edited settings before reviewing a recipe.");
      const r=requireMatchingPanel(parseRecipe(text),panelId);
      setPreview(r);setStatus("Recipe validated. Review differences; current results are unchanged.");
    }catch(e){setError(e instanceof Error?e.message:"Recipe validation failed.");}
  }
  function apply(){
    setError(null);
    try{
      if(!ready||!reviewed)throw new Error("Review a matching verified recipe before applying.");
      const latest=requireMatchingPanel(parseRecipe(text),panelId);
      if(recipeText(latest)!==recipeText(reviewed))throw new Error("Recipe changed after review; review again.");
      onApply(latest.settings);
      setPreview(null);setStatus("Recipe applied. Results are recalculated locally; no stored evidence is overwritten.");
    }catch(e){setPreview(null);setError(e instanceof Error?e.message:"Recipe application failed.");}
  }
  function download(){
    if(!current)return;
    const url=URL.createObjectURL(new Blob([output],{type:"application/json"}));
    const a=document.createElement("a");a.href=url;a.download=`quantai-execution-recipe-${panelId}.json`;a.click();
    window.setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  async function copy(){
    if(!current)return;
    try{await navigator.clipboard.writeText(output);setStatus("Current recipe copied.");}
    catch{setStatus("Clipboard unavailable. Open the selectable current recipe below to copy manually.");}
  }
  return <Panel title="Portable execution research recipe" right={<Badge tone={verified?"teal":"muted"}>{verified?"verified panel bytes":"verification pending"}</Badge>}
    subtitle="Save the settings that reproduce this hypothetical comparison; no source return rows, model results, identifiers beyond the public panel ID, accounts or credentials.">
    <p className="text-xs text-muted">Format {RECIPE_SCHEMA}. Panel {panelId}, {pin.bytes.toLocaleString("en-US")} bytes. SHA-256 {<span className="num break-all">{pin.sha256}</span>}. Recipes are settings only; imports never make network requests or execute code. Full capacity result JSON is an evidence export, not a recipe file.</p>
    <div className="mt-3 flex flex-wrap gap-2">
      <Button disabled={!current} onClick={download}>Download execution recipe</Button>
      <Button disabled={!current} variant="ghost" onClick={copy}>Copy execution recipe</Button>
      <Button variant="ghost" onClick={downloadPortableRecipeGuide}>Download portable recipe guide</Button>
    </div>
    <details className="mt-3 rounded border border-white/10 p-3"><summary className="cursor-pointer text-xs text-money">Current selectable recipe</summary>
      <label className="mt-2 block text-xs text-muted">Applied recipe JSON (read-only)
        <textarea readOnly rows={5} value={output} placeholder="Apply verified settings to enable export." onFocus={e=>e.target.select()}
          className="num mt-1 w-full rounded border border-white/10 bg-ink-900 p-2 text-xs text-mist"/>
      </label>
    </details>
    <div className="mt-4 space-y-3">
      <label className="block text-xs text-muted">Import a recipe-only JSON file (maximum 8 KiB, local read only)
        <input type="file" accept=".json,application/json" onChange={e=>{const file=e.target.files?.[0];e.target.value="";void readFile(file);}}
          className="mt-1 block w-full min-w-0 rounded border border-white/10 bg-ink-900 p-2 text-xs text-mist"/>
      </label>
      <label className="block text-xs text-muted">Or paste execution recipe JSON
        <textarea rows={5} maxLength={RECIPE_MAX_BYTES} value={text} onChange={e=>replaceText(e.target.value)}
          className="num mt-1 w-full rounded border border-white/10 bg-ink-900 p-2 text-xs text-mist"/>
      </label>
      <div className="flex flex-wrap gap-2">
        <Button disabled={!verified||stale||!text.trim()} onClick={review}>Review imported recipe</Button>
        <Button disabled={!ready} onClick={apply}>Apply reviewed recipe</Button>
        <Button variant="ghost" onClick={()=>replaceText("")}>Clear import</Button>
      </div>
      {stale?<p className="text-xs text-money">Current settings have unapplied edits. Apply or reset them before exporting or importing a recipe.</p>:null}
      {error?<ErrorPanel message={error}/>:null}
      <p role="status" aria-live="polite" className="text-xs text-muted">{status}</p>
      {reviewed?<div className="rounded border border-white/10 p-3">
        <h3 className="text-sm text-mist">Review before applying ({differences.length} changed settings)</h3>
        <p className="mt-1 text-xs text-muted">Dataset and protocol match; unchanged fields omitted. Import does not establish real-market evidence.</p>
        {differences.length?<div className="mt-2 overflow-x-auto" tabIndex={0} role="region" aria-label="Recipe setting differences">
          <table className="data"><caption className="sr-only">Current versus imported execution settings</caption>
            <thead><tr><th scope="col">Setting</th><th scope="col">Current</th><th scope="col">Imported</th></tr></thead>
            <tbody>{differences.map(d=><tr key={d.key}><th scope="row">{CAPACITY_FIELDS.find(f=>f.key===d.key)?.label??"Rebalance schedule (observations)"}</th><td className="num">{d.from}</td><td className="num">{d.to}</td></tr>)}</tbody>
          </table></div>:<p className="mt-2 text-xs text-muted">Recipe settings match the current applied comparison.</p>}
      </div>:null}
    </div>
  </Panel>;
}
