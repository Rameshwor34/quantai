"use client";
import {useState} from "react";
import {Badge,Button,Panel,Select} from "@/components/Ui";
import {PROFILES,REGISTER_URL,PLAN_REVISION,profileFor,defaults,createCommandPlan,planJson,argvText,type CommandPlan} from "@/lib/commandPlan";

export default function CommandPlanBuilder(){
  const [id,setId]=useState(PROFILES[0].id);
  const [settings,setSettings]=useState(()=>defaults(PROFILES[0].id));
  const [reviewed,setReviewed]=useState<CommandPlan|null>(null);
  const [status,setStatus]=useState("Choose a workflow and review its plan.");
  const profile=profileFor(id);
  function changeProfile(value:string){setId(value);setSettings(defaults(value));setReviewed(null);setStatus("Profile changed. Review required before export.");}
  function changeOption(key:string,value:string){setSettings(s=>({...s,[key]:value}));setReviewed(null);setStatus("Options changed. Review required before export.");}
  function review(){try{setReviewed(createCommandPlan(id,settings));setStatus("Unexecuted plan reviewed. Copy the argument array or download the plan.");}catch(e){setReviewed(null);setStatus(e instanceof Error?e.message:"Invalid plan.");}}
  function reset(){changeProfile(PROFILES[0].id);setStatus("Reset. No plan reviewed.");}
  async function copy(){if(!reviewed)return;try{await navigator.clipboard.writeText(argvText(reviewed));setStatus("Argument array copied.");}catch{setStatus("Clipboard unavailable. Select the argument array manually.");}}
  function download(){if(!reviewed)return;const url=URL.createObjectURL(new Blob([planJson(reviewed)],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="quantai-command-plan.json";a.click();window.setTimeout(()=>URL.revokeObjectURL(url),1000);}
  return <section id="command-plan-builder" className="mb-4 scroll-mt-24" aria-label="Offline command plan builder">
    <Panel title="Offline research command plan" right={<Badge tone="amber">planning only</Badge>} subtitle="Curated local CLI workflows; nothing executes in the browser. No arbitrary shell, route, path or executable input.">
      <p className="text-xs text-muted">Pinned source revision <span className="num break-all">{PLAN_REVISION}</span>. <a className="text-money underline" href={REGISTER_URL} target="_blank" rel="noopener noreferrer">Published M401–M440 register</a>. Its historical M280 checkpoint was pending at 25/30 pairs. The later completed replay is shown in the corrected graph panel; this plan retains its original source pin.</p>
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <Select label="Research workflow" value={id} options={PROFILES.map(p=>({value:p.id,label:p.label}))} onChange={changeProfile}/>
        {profile.options.map(o=><Select key={o.key} label={o.label} value={settings[o.key]} options={o.values.map(v=>({value:v,label:v}))} onChange={v=>changeOption(o.key,v)}/>)}
      </div>
      <dl className="mt-3 grid gap-2 text-xs text-muted sm:grid-cols-2">{[["Scope",profile.scope],["Local inputs",profile.inputs],["Rights",profile.rights],["Compute",profile.compute]].map(([label,value])=><div key={label} className="rounded border border-white/10 p-2"><dt className="font-medium text-mist">{label}</dt><dd className="mt-1">{value}</dd></div>)}</dl>
      <div className="mt-3 flex flex-wrap gap-2"><Button onClick={review}>Review command plan</Button><Button variant="ghost" onClick={reset}>Reset command plan</Button></div>
      <p role="status" aria-live="polite" className="mt-2 text-xs text-muted">{status}</p>
      {reviewed?<div className="mt-3 space-y-2 rounded border border-white/10 p-3" data-reviewed-plan="true">
        <p className="text-xs text-muted">Use a clean checkout at the pinned revision. This is a platform-neutral argument array, not an executable shell command. Replace placeholders as whole arguments in a local runner; never paste this JSON into a shell. The recorded host had 12 dependency version drifts.</p>
        {reviewed.placeholder_tokens.length>0?<p className="text-xs text-money">Required placeholders: {reviewed.placeholder_tokens.join(", ")}. Local paths and digest values are never collected here.</p>:null}
        <label className="block text-xs text-muted">Reviewed argument array (read-only)<textarea readOnly value={argvText(reviewed)} onFocus={e=>e.target.select()} rows={7} className="num mt-1 w-full rounded border border-white/10 bg-ink-900 p-2 text-xs text-mist"/></label>
        <div className="flex flex-wrap gap-2"><Button onClick={download}>Download command plan JSON</Button><Button variant="ghost" onClick={copy}>Copy argument array</Button></div>
        <p className="text-xs"><a href={reviewed.source} target="_blank" rel="noopener noreferrer" className="text-money underline">Pinned CLI implementation</a></p>
        <details><summary className="cursor-pointer text-xs text-money">Full portable plan (selectable)</summary><label className="mt-2 block text-xs text-muted">Plan JSON (read-only)<textarea readOnly value={planJson(reviewed)} onFocus={e=>e.target.select()} rows={8} className="num mt-1 w-full rounded border border-white/10 bg-ink-900 p-2 text-xs text-mist"/></label></details>
      </div>:null}
      <p className="mt-3 text-xs text-muted">For browser-generated recipe results use the <a href="#aggregate-comparison-workbench" className="text-money underline">aggregate comparison workbench</a>. A command plan does not rerun or authenticate an exported result.</p>
    </Panel>
  </section>;
}
