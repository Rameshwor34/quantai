"use client";
import {useEffect,useRef,useState} from "react";
import {Badge,Button,ErrorPanel,Panel} from "@/components/Ui";
import {FIELDS,type Scenario} from "@/lib/mineScenario";
import {createMineRecipe,mineRecipeDifferences,mineRecipeText,parseMineRecipe,MINE_MODEL_FINGERPRINT,MINE_RECIPE_SCHEMA,type MineRecipe} from "@/lib/mineRecipe";
import {downloadPortableRecipeGuide,RECIPE_MAX_BYTES} from "@/lib/recipeJson";

export default function MineRecipeControls({applied,stale,resetVersion,onApply}:{
  applied:{a:Scenario;b:Scenario};stale:boolean;resetVersion:number;onApply:(a:Scenario,b:Scenario)=>void;
}){
  const [text,setText]=useState(""),[preview,setPreview]=useState<MineRecipe|null>(null);
  const [status,setStatus]=useState(""),[error,setError]=useState<string|null>(null);
  const generation=useRef(0);
  useEffect(()=>{
    generation.current++;
    setText("");setPreview(null);setError(null);setStatus("");
  },[resetVersion]);
  useEffect(()=>{
    setPreview(null);
    setStatus(message=>message.startsWith("Mine recipe validated")?"Applied scenarios changed; review again.":message);
  },[applied]);
  const current=stale?null:createMineRecipe(applied.a,applied.b);
  const output=current?mineRecipeText(current):"";
  const ready=!stale&&!!preview;
  const diff=preview?mineRecipeDifferences(applied,preview):[];
  function replaceText(value:string){
    generation.current++;setText(value);setPreview(null);setError(null);setStatus("");
  }
  async function readFile(file:File|undefined){
    if(!file)return;
    const ticket=++generation.current;
    setText("");setPreview(null);setError(null);setStatus("");
    if(file.size>RECIPE_MAX_BYTES){setError("Mine recipe file exceeds 8 KiB; choose a recipe-only JSON file.");return;}
    try{
      const result=new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer());
      if(ticket!==generation.current)return;
      setText(result);setStatus("Mine recipe file loaded locally. Review before applying.");
    }catch{if(ticket===generation.current)setError("Mine recipe file is not readable UTF-8 JSON.");}
  }
  function review(){
    setPreview(null);setError(null);setStatus("");
    try{
      if(stale)throw new Error("Apply or reset edited scenarios before reviewing a Mine recipe.");
      const recipe=parseMineRecipe(text);
      setPreview(recipe);setStatus("Mine recipe validated. Review differences; current results are unchanged.");
    }catch(e){setError(e instanceof Error?e.message:"Mine recipe validation failed.");}
  }
  function apply(){
    setError(null);
    try{
      if(!ready||!preview)throw new Error("Review a matching Mine recipe before applying.");
      const latest=parseMineRecipe(text);
      if(mineRecipeText(latest)!==mineRecipeText(preview))throw new Error("Mine recipe changed after review; review again.");
      onApply(latest.scenarios.a,latest.scenarios.b);
      setPreview(null);setStatus("Mine recipe applied. Both hypothetical scenarios recalculated locally, without updating historical evidence.");
    }catch(e){setPreview(null);setError(e instanceof Error?e.message:"Mine recipe application failed.");}
  }
  function download(){
    if(!current)return;
    const url=URL.createObjectURL(new Blob([output],{type:"application/json"}));
    const link=document.createElement("a");link.href=url;link.download="quantai-mine-operating-recipe.json";link.click();
    window.setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  async function copy(){
    if(!current)return;
    try{await navigator.clipboard.writeText(output);setStatus("Current Mine recipe copied.");}
    catch{setStatus("Clipboard unavailable. Open the selectable Mine recipe below to copy manually.");}
  }
  return <Panel title="Portable MineAI research recipe" right={<Badge tone="amber">source-pinned model</Badge>}
    subtitle="Save both applied A/B hypothetical inputs, fixed model assumptions and source fingerprints. No market feed, account, credentials, raw paths or stored historical results.">
    <p className="text-xs text-muted">Format {MINE_RECIPE_SCHEMA}. Canonical model and assumptions SHA-256 <span className="num break-all">{MINE_MODEL_FINGERPRINT}</span>. Source hashes are pinned and checked by release tests, not fetched in the browser. Imports never make network requests or execute code. This is research only, not investment advice or a forecast.</p>
    <div className="mt-3 flex flex-wrap gap-2">
      <Button disabled={!current} onClick={download}>Download Mine recipe</Button>
      <Button disabled={!current} variant="ghost" onClick={copy}>Copy Mine recipe</Button>
      <Button variant="ghost" onClick={downloadPortableRecipeGuide}>Download portable recipe guide</Button>
    </div>
    <details className="mt-3 rounded border border-white/10 p-3"><summary className="cursor-pointer text-xs text-money">Current selectable Mine recipe</summary>
      <label className="mt-2 block text-xs text-muted">Applied Mine recipe JSON (read-only)
        <textarea readOnly rows={5} value={output} placeholder="Apply valid scenarios to enable export." onFocus={e=>e.target.select()}
          className="num mt-1 w-full rounded border border-white/10 bg-ink-900 p-2 text-xs text-mist"/>
      </label>
    </details>
    <div className="mt-4 space-y-3">
      <label className="block text-xs text-muted">Import Mine recipe-only JSON file (maximum 8 KiB, local read only)
        <input type="file" accept=".json,application/json" onChange={e=>{const file=e.target.files?.[0];e.target.value="";void readFile(file);}}
          className="mt-1 block w-full min-w-0 rounded border border-white/10 bg-ink-900 p-2 text-xs text-mist"/>
      </label>
      <label className="block text-xs text-muted">Or paste Mine operating recipe JSON
        <textarea rows={5} maxLength={RECIPE_MAX_BYTES} value={text} onChange={e=>replaceText(e.target.value)}
          className="num mt-1 w-full rounded border border-white/10 bg-ink-900 p-2 text-xs text-mist"/>
      </label>
      <div className="flex flex-wrap gap-2">
        <Button disabled={stale||!text.trim()} onClick={review}>Review imported Mine recipe</Button>
        <Button disabled={!ready} onClick={apply}>Apply reviewed Mine recipe</Button>
        <Button variant="ghost" onClick={()=>replaceText("")}>Clear Mine import</Button>
      </div>
      {stale?<p className="text-xs text-money">Scenario edits are unapplied. Apply or reset them before exporting or importing a Mine recipe.</p>:null}
      {error?<ErrorPanel message={error}/>:null}
      <p role="status" aria-live="polite" className="text-xs text-muted">{status}</p>
      {preview?<div className="rounded border border-white/10 p-3">
        <h3 className="text-sm text-mist">Review Mine recipe ({diff.length} changed settings)</h3>
        <p className="mt-1 text-xs text-muted">Fixed model, assumptions and source fingerprints match. Current calculations are unchanged until you apply; unchanged settings omitted.</p>
        {diff.length?<div className="mt-2 overflow-x-auto" tabIndex={0} role="region" aria-label="Mine recipe A and B setting differences">
          <table className="data"><caption className="sr-only">Current versus imported Mine scenario settings</caption>
            <thead><tr><th scope="col">Scenario</th><th scope="col">Setting</th><th scope="col">Current</th><th scope="col">Imported</th></tr></thead>
            <tbody>{diff.map(d=><tr key={d.side+":"+d.key}><td>{d.side.toUpperCase()}</td><th scope="row">{FIELDS.find(f=>f.key===d.key)?.label??"Reference rig"}</th><td className="num">{d.from}</td><td className="num">{d.to}</td></tr>)}</tbody>
          </table></div>:<p className="mt-2 text-xs text-muted">Both scenario inputs match the current applied comparison.</p>}
      </div>:null}
      <p className="text-xs text-muted">Import the recipe-only file, not the full scenario result ledger. Re-export comparison results in the same browser model to reproduce them; no cross-runtime bit parity is claimed.</p>
    </div>
  </Panel>;
}
