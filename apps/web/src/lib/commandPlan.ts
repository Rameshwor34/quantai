/** Offline command templates only: never interpret a command, route or local path from user input. */
export const PLAN_REVISION="1998527d1c4b1c052e0b4d849ccc414181bbf239";
export const REGISTER_URL="https://github.com/Rameshwor34/quantai/blob/"+PLAN_REVISION+"/reports/extension_440_milestones.md";
const ROOT_URL="https://github.com/Rameshwor34/quantai/blob/"+PLAN_REVISION+"/";
type Option={key:string;label:string;values:readonly string[];initial:string};
type Profile={id:string;label:string;script:string;scope:string;inputs:string;rights:string;compute:string;options:readonly Option[];argv:(settings:Record<string,string>)=>string[]};
const panels="Three committed synthetic return panels (apps/web/public/data/returns); verify the public receipt first.";
const syntheticRights="Project-generated synthetic data (CC0); code licence grant remains to be verified. No real-market observations or registered holdout.";
const localRights="Use only local inputs you have rights to inspect; never redistribute raw data. Code licence and source rights remain independent.";
const flag=(key:string,value:string)=>value==="yes"?[key]:[];
const yesNo=(key:string,label:string,initial="no"):Option=>({key,label,values:["no","yes"],initial});
const fixed=(id:string,label:string,script:string,scope:string,inputs:string,rights:string,compute:string):Profile=>({id,label,script,scope,inputs,rights,compute,options:[],argv:()=>[]});
export const PROFILES:readonly Profile[]=[
  {...fixed("public-receipt","Public byte receipt","scripts/verify_public_artifacts.py","Verify existing public bytes; no regeneration.","Committed reports/public_artifact_receipt.json and public data.",localRights,"CPU, filesystem reads; byte hashes are not scientific validation."),argv:()=>["--verify-receipt","reports/public_artifact_receipt.json","--summary"]},
  {...fixed("dependency-lock","Installed dependency audit","scripts/audit_dependencies.py","Inspect installed metadata; never install or repair packages.","Pinned requirements.lock, pyproject.toml and installed environment.",localRights,"CPU, metadata only. Exact mode may fail on version drift."),options:[yesNo("exact","Require exact version pins"),yesNo("runtime","Runtime direct dependencies only")],argv:s=>["--summary",...flag("--require-exact",s.exact),...flag("--runtime-only",s.runtime)]},
  {...fixed("release-verify","Pinned research release","scripts/verify_research_release.py","Verify exact clean source and committed evidence; optional help parser smoke only.","Clean worktree at the exact plan revision, installed dependencies.",localRights,"CPU, Git/source inspection; optional CLI help subprocesses, no training."),options:[yesNo("smoke","Run documented help-parser smoke","yes")],argv:s=>["--revision",PLAN_REVISION,...flag("--smoke",s.smoke)]},
  fixed("execution-study","Synthetic execution study","scripts/run_execution_study.py","Hypothetical capacity and transaction friction; not market execution.",panels,syntheticRights,"CPU, bounded allocation simulations; no orders."),
  fixed("aggregate-risk","Synthetic risk diagnostics","scripts/audit_aggregate_risk.py","Forecast and exceedance diagnostics on fixed synthetic panels.",panels,syntheticRights,"CPU, bounded rolling statistics; no trading."),
  fixed("risk-family","Synthetic risk family","scripts/audit_risk_family.py","Compare fixed synthetic risk forecast families.",panels,syntheticRights,"CPU, rolling forecast grids; no investment decision."),
  fixed("robust-allocation","Synthetic robust allocation","scripts/audit_robust_allocation.py","Historical-support robust allocation; no prospective market claim.",panels,syntheticRights,"CPU, local optimization; numerical solver required."),
  fixed("econometric-control","Known-truth synthetic control","scripts/run_econometric_control.py","Generated null and planted signal; invalid leakage canary remains nontradable.","Generated fixtures; no local market dataset.",syntheticRights,"CPU, bounded fixed-seed control trials."),
  fixed("mine-risk","Hypothetical MineAI cash-flow risk","scripts/audit_mine_economic_risk.py","Deterministic hypothetical economic stress; no mining, equipment advice or forecast.","Generated assumptions, no external data.",syntheticRights,"CPU, fixed scenario calculations; no GPU mining."),
  {...fixed("toy-graph","Toy graph label/drift experiment","scripts/audit_btcx_controlled_drift.py","Known-truth generated graph; no registered H3 or real classification.","Generated fixtures, no local real graph.",syntheticRights,"CPU, 27 fixed trials; selected step size affects cost."),options:[{key:"nodes",label:"Toy nodes per step",values:["20","40","60","80","100"],initial:"60"},{key:"budget",label:"Review budget per step",values:["1","5","10","20"],initial:"10"}],argv:s=>["--nodes-per-step",s.nodes,"--budget",s.budget]},
  {...fixed("synthetic-structure","Synthetic graph structure audit","scripts/audit_btcx_structural_drift.py","Read-only synthetic graph structure; no fitting.","Existing synthetic node/edge parquet in project data root.",syntheticRights,"CPU, local graph reading; no training."),argv:()=>["--dataset","synthetic"]},
  {...fixed("h4-sensitivity","Local BTC complete-month retrospective","scripts/audit_h4_robustness.py","Read-only retrospective price/difficulty sensitivity; primary H4 unchanged.","Existing, matching daily and monthly BTC files. Replace the two path placeholders locally.", "Coin Metrics CC BY-NC 4.0; use licensed local files, attribute provider, no commercial use or data acquisition.", "CPU, chronological expanding fits and bounded paired statistics; no prospective result."),argv:()=>["--daily","REPLACE_WITH_BTC_DAILY_PATH","--monthly","REPLACE_WITH_BTC_MONTHLY_PATH"]},
  {...fixed("checkpoint-audit","Existing registered checkpoint audit","scripts/audit_registered_checkpoint.py","Read-only audit of existing aggregate checkpoint; incomplete checkpoints have no verdict.","Existing checkpoint, matching frozen source, licensed original data directory and independently retained SHA-256. Replace all placeholders locally.","Elliptic CC BY-NC-ND 4.0; noncommercial, no raw or modified row republication.","CPU, hashes and aggregate arithmetic, no model fitting; full input hashing may take time."),argv:()=>["REPLACE_WITH_CHECKPOINT_PATH","--frozen-repo","REPLACE_WITH_FROZEN_REPO_PATH","--data-dir","REPLACE_WITH_MATCHING_DATA_DIR","--expected-sha256","REPLACE_WITH_INDEPENDENT_SHA256"]},
];
export function profileFor(id:string):Profile{
  const profile=PROFILES.find(p=>p.id===id);
  if(!profile)throw new Error("Unknown command profile.");
  return profile;
}
export function defaults(id:string):Record<string,string>{return Object.fromEntries(profileFor(id).options.map(o=>[o.key,o.initial]));}
export function createCommandPlan(id:string,settings:unknown){
  const profile=profileFor(id);
  if(!settings||typeof settings!=="object"||Array.isArray(settings)||![Object.prototype,null].includes(Object.getPrototypeOf(settings)))throw new Error("Settings must be a plain object.");
  const keys=Reflect.ownKeys(settings);
  if(keys.length!==profile.options.length||keys.some(k=>typeof k!=="string"||!profile.options.some(o=>o.key===k)))throw new Error("Unsupported or missing option.");
  const normalized:Record<string,string>={};
  for(const o of profile.options){
    const descriptor=Object.getOwnPropertyDescriptor(settings,o.key);
    if(!descriptor||!("value" in descriptor)||typeof descriptor.value!=="string"||!o.values.includes(descriptor.value))throw new Error("Invalid option: "+o.label);
    normalized[o.key]=descriptor.value;
  }
  if(id==="toy-graph"&&Number(normalized.budget)>Number(normalized.nodes))throw new Error("Budget cannot exceed toy nodes per step.");
  const args=["python",profile.script,...profile.argv(normalized)];
  return {schema:"quantai-command-plan-v1",revision:PLAN_REVISION,profile:id,label:profile.label,options:normalized,working_directory:"REPLACE_WITH_CLEAN_CHECKOUT_AT_PINNED_REVISION",argv:args,placeholder_tokens:args.filter(a=>a.startsWith("REPLACE_WITH_")),scope:profile.scope,required_local_inputs:profile.inputs,rights:profile.rights,compute:profile.compute,source:ROOT_URL+profile.script,register:REGISTER_URL,
    instructions:["Argument array only, not a shell command. Replace placeholder tokens as entire arguments in your own local runner.","Use the exact pinned clean checkout and a verified installed Python environment. The recorded host had 12 version drifts.","Verify local rights and input hashes independently; this is an unexecuted plan, not an evidence receipt.","No registered holdout access, network requests, trading, mining or automatic execution."]};
}
export type CommandPlan=ReturnType<typeof createCommandPlan>;
export function planJson(plan:CommandPlan){return JSON.stringify(plan,null,2)+"\n";}
export function argvText(plan:CommandPlan){return JSON.stringify(plan.argv,null,2);}
