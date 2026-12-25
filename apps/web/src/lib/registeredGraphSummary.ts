/** Independent local arithmetic applied only to the exact published aggregate witness. */
import {strictAggregateJson,exactKeys} from "./recipeJson";

export const SUMMARY_REVISION="dffd798471450d062b3f47c39b30758ead9b1b08";
export const SUMMARY_SHA256="f8f948f786ffddf24a85958f932f2c6161e834bc75f43d41874539613af82460";
export const SUMMARY_CONTENT="15933533368006b75e942640b4d66b03d7615baa933ee07691ce6c94db256fb0";
export const SUMMARY_BYTES=5790;
export const SUMMARY_MAX_BYTES=8192;
export const SUMMARY_URL="https://github.com/Rameshwor34/quantai/blob/"+SUMMARY_REVISION+"/reports/registered_graph_replay_summary.json";
export const SUMMARY_RAW_URL="https://raw.githubusercontent.com/Rameshwor34/quantai/"+SUMMARY_REVISION+"/reports/registered_graph_replay_summary.json";
export const SUMMARY_SCOPE="complete registered aggregate replay; seed-paired arithmetic only, not raw-score verification, independent temporal uncertainty or operational AML";
export const SUMMARY_CAVEATS=["Unknown labels are excluded from known-class metrics.","Anonymous supplied feature timing is not independently verified.","Five paired seeds share the same held-out dates; intervals quantify conditional seed dispersion only.","Failure to reject is not equivalence. No alternative family is selected post hoc.","This corrected aggregate is separate from the immutable historical public web JSON."] as const;
const IDENTITY={"checkpoint_sha256":"10a72ecf10dc5100309c0c2fc6a01d9ff396eba7066a03e8dbbd5e32d989e59a","final_aggregate_sha256":"4fc5f715a2cd408e4bc33b7d0b4ca1760431fde23894aeb152660c439912e80d","frozen_revision":"fc6c9ae7f56e6997e812358a7307bef104fe29dd","graph_sha256":"1c330583d9776ab18871aec29510f7c944ba106ae9fdb03e45cac50fa411bdb2","independent_family_audit_sha256":"04a92550f90df11fd13ca7445b97ffd2561177606aebb25d6f44f4bdd220686b","source_sha256":"e3005b348c12c0595575a0f8ce9e48650c26a30fa78496f2542ac9cf1a04cda9"};
const COUNTS={"n_edges":234355,"n_features":165,"n_illicit":4545,"n_licit":42019,"n_nodes":203769,"n_steps":49,"n_unknown":157205,"unknown_share":0.7714863399241297};
const SUPPORT={"pooled":{"n":16670,"n_illicit":1083},"post_drift":{"n":6687,"n_illicit":169},"pre_drift":{"n":9983,"n_illicit":914}};
const PROTOCOL={"completed_pairs":30,"drift_step":43,"seeds":[0,1,2,3,4],"test_steps":[35,49],"threshold":0.5,"train_steps":[1,34]};
const FAMILIES={logistic:"linear",random_forest:"tree",lightgbm:"tree",gcn:"gnn",graphsage:"gnn",evolvegcn:"gnn"} as const;
type Model=keyof typeof FAMILIES;
const MODELS=Object.keys(FAMILIES) as Model[];
const SEEDS=["0","1","2","3","4"] as const;
const WINDOWS=["pooled","post_drift"] as const;
export type SummaryWindow=typeof WINDOWS[number];
const T_CRITICAL=2.7764451051977987;
type Values=Record<Model,number[]>;
const mean=(v:number[])=>v.reduce((a,b)=>a+b,0)/v.length;
function ensure(ok:unknown,message:string):asserts ok {if(!ok)throw new Error(message);}
function close(a:unknown,b:number){return typeof a==="number"&&Number.isFinite(a)&&Math.abs(a-b)<=Math.max(1e-12,1e-10*Math.max(Math.abs(a),Math.abs(b)));}
function compareValues(actual:unknown,expected:Record<string,unknown>,label:string){
  const record=exactKeys(actual,Object.keys(expected),label);
  for(const key of Object.keys(expected)){
    const want=expected[key],value=record[key];
    if(Array.isArray(want))ensure(Array.isArray(value)&&value.length===want.length&&want.every((x,i)=>value[i]===x),label+" mismatch: "+key);
    else ensure(value===want,label+" mismatch: "+key);
  }
  return record;
}
function parseValues(raw:unknown):Values{
  const obj=exactKeys(raw,MODELS,"Registered model grid"),result={} as Values;
  for(const model of MODELS){
    const values=exactKeys(obj[model],SEEDS,"Registered seed grid "+model);
    result[model]=SEEDS.map(seed=>{
      const value=values[seed];
      ensure(typeof value==="number"&&Number.isFinite(value)&&value>=0&&value<=1,"Invalid seed F1.");
      return value;
    });
  }
  return result;
}
function aggregate(values:Values){
  const gaps=SEEDS.map((seed,i)=>{
    const gnn=mean(MODELS.filter(m=>FAMILIES[m]==="gnn").map(m=>values[m][i]));
    const tree=mean(MODELS.filter(m=>FAMILIES[m]==="tree").map(m=>values[m][i]));
    return {seed:Number(seed),gnn_mean_f1:gnn,tree_mean_f1:tree,gap:gnn-tree};
  });
  const gap_mean=mean(gaps.map(r=>r.gap));
  const sample_sd=Math.sqrt(gaps.reduce((s,r)=>s+(r.gap-gap_mean)**2,0)/(gaps.length-1));
  const half=T_CRITICAL*sample_sd/Math.sqrt(gaps.length);
  return {gap_mean,ci_low:gap_mean-half,ci_high:gap_mean+half,n_seeds:gaps.length,rejected_h3:gap_mean-half>0,sample_sd,t_critical:T_CRITICAL,gaps};
}
/** Pure strict shape/arithmetic check for tests. Only admitSummaryBytes binds exact published bytes. */
export function reconstructSummary(text:string){
  ensure(typeof text==="string"&&new TextEncoder().encode(text).length<=SUMMARY_MAX_BYTES,"Summary exceeds 8 KiB.");
  const root=exactKeys(strictAggregateJson(text),["schema","scope","caveats","source_identity","graph_counts","known_support","protocol","per_seed_f1","model_mean_f1_ranked_pooled","h3","content_sha256"],"Registered graph summary");
  ensure(root.schema==="quantai-registered-graph-summary-v1"&&root.scope===SUMMARY_SCOPE,"Registered summary scope mismatch.");
  const caveat=root.caveats;
  ensure(Array.isArray(caveat)&&caveat.length===SUMMARY_CAVEATS.length&&SUMMARY_CAVEATS.every((v,i)=>caveat[i]===v),"Summary caveat mismatch.");
  ensure(root.content_sha256===SUMMARY_CONTENT,"Pinned embedded content digest field mismatch.");
  compareValues(root.source_identity,IDENTITY,"Frozen source identity");
  compareValues(root.graph_counts,COUNTS,"Known graph counts");
  ensure(COUNTS.n_illicit+COUNTS.n_licit+COUNTS.n_unknown===COUNTS.n_nodes&&close(COUNTS.unknown_share,COUNTS.n_unknown/COUNTS.n_nodes),"Graph label count mismatch.");
  const support=exactKeys(root.known_support,Object.keys(SUPPORT),"Known-class support");
  for(const w of Object.keys(SUPPORT) as (keyof typeof SUPPORT)[]){
    const expected=SUPPORT[w];compareValues(support[w],expected,"Known-class support "+w);
    ensure(Number.isSafeInteger(expected.n)&&Number.isSafeInteger(expected.n_illicit)&&expected.n_illicit>0&&expected.n_illicit<expected.n,"Invalid known-class support.");
  }
  ensure(SUPPORT.pooled.n===SUPPORT.pre_drift.n+SUPPORT.post_drift.n&&SUPPORT.pooled.n_illicit===SUPPORT.pre_drift.n_illicit+SUPPORT.post_drift.n_illicit&&SUPPORT.pooled.n<=COUNTS.n_licit+COUNTS.n_illicit&&SUPPORT.pooled.n_illicit<=COUNTS.n_illicit,"Known-class support additivity mismatch.");
  compareValues(root.protocol,PROTOCOL,"Registered protocol");
  const windowRaw=exactKeys(root.per_seed_f1,WINDOWS,"Registered windows");
  const values={pooled:parseValues(windowRaw.pooled),post_drift:parseValues(windowRaw.post_drift)};
  const h3={pooled:aggregate(values.pooled),post_drift:aggregate(values.post_drift)};
  const reported=exactKeys(root.h3,WINDOWS,"Reported H3");
  let max_residual=0;
  for(const w of WINDOWS){
    const row=exactKeys(reported[w],["gap_mean","ci_low","ci_high","n_seeds","rejected_h3"],"Reported H3 "+w);
    const actual=h3[w];
    for(const key of ["gap_mean","ci_low","ci_high"] as const){
      ensure(close(row[key],actual[key]),"H3 arithmetic mismatch: "+w+" "+key);
      max_residual=Math.max(max_residual,Math.abs((row[key] as number)-actual[key]));
    }
    ensure(row.n_seeds===actual.n_seeds&&row.rejected_h3===actual.rejected_h3,"H3 decision mismatch: "+w);
  }
  const ranked=MODELS.map(model=>({model,family:FAMILIES[model],pooled_mean_f1:mean(values.pooled[model]),post_drift_mean_f1:mean(values.post_drift[model])})).sort((a,b)=>b.pooled_mean_f1-a.pooled_mean_f1||(a.model<b.model?-1:a.model>b.model?1:0));
  ensure(Array.isArray(root.model_mean_f1_ranked_pooled)&&root.model_mean_f1_ranked_pooled.length===ranked.length,"Ranked model count mismatch.");
  ranked.forEach((m,i)=>{
    const row=exactKeys((root.model_mean_f1_ranked_pooled as unknown[])[i],["model","family","pooled_mean_f1","post_drift_mean_f1"],"Reported ranked model");
    ensure(row.model===m.model&&row.family===m.family,"Ranked model identity/order mismatch.");
    for(const key of ["pooled_mean_f1","post_drift_mean_f1"] as const){
      ensure(close(row[key],m[key]),"Ranked model arithmetic mismatch: "+m.model);
      max_residual=Math.max(max_residual,Math.abs((row[key] as number)-m[key]));
    }
  });
  return {registered_pairs:30,graph_counts:COUNTS,known_support:SUPPORT,h3,ranked_pooled_means:ranked,max_residual};
}
export async function admitSummaryBytes(bytes:Uint8Array){
  ensure(bytes.byteLength===SUMMARY_BYTES,"Published summary byte length mismatch.");
  ensure(globalThis.crypto?.subtle,"Secure SHA-256 unavailable; verification withheld.");
  const digest=await globalThis.crypto.subtle.digest("SHA-256",Uint8Array.from(bytes).buffer);
  const hex=Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,"0")).join("");
  ensure(hex===SUMMARY_SHA256,"Published summary SHA-256 mismatch.");
  const text=new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(bytes);
  return reconstructSummary(text);
}
export type VerifiedGraphSummary=ReturnType<typeof reconstructSummary>;
export function graphVerificationText(result:VerifiedGraphSummary){
  return JSON.stringify({schema:"quantai-browser-registered-graph-verification-v1",source_revision:SUMMARY_REVISION,source_url:SUMMARY_URL,summary_sha256:SUMMARY_SHA256,expected_embedded_content_sha256:SUMMARY_CONTENT,scope:SUMMARY_SCOPE,caveats:SUMMARY_CAVEATS,verification:"Exact source bytes matched; embedded content field matched (not separately canonicalized); independent seed-paired arithmetic and ranking recomputed. No raw scores or model execution.",...result},null,2)+"\n";
}
