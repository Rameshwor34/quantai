import {panelPin} from "./executionRecipe";
import {equalWeightSeries,historicalLossTail,type ReturnPanel} from "./riskForecast";
import type {RiskSet} from "./data";
export const ES_REVISION="44ac2f7cb9d79ddeb53ec5d79173000c72db0bab";
export const ES_SOURCE="https://github.com/Rameshwor34/quantai/blob/"+ES_REVISION+"/src/quantai/portfolio/es_attribution.py";
export const ALPHAS=[.95,.93] as const;
const sum=(x:number[])=>x.reduce((a,b)=>a+b,0);
const dot=(x:number[],w:number[])=>sum(x.map((v,i)=>v*w[i]));
function valid(x:number[][],w:number[],alpha:number){
 if(!x.length||!w.length||!(alpha>0&&alpha<1)||w.some(v=>!Number.isFinite(v)||v<0)||Math.abs(sum(w)-1)>1e-10||x.some(row=>row.length!==w.length||row.some(v=>!Number.isFinite(v)||v< -1)))throw Error("Invalid finite long-only simple-return attribution.");
}
export function activeTailFace(losses:number[],alpha:number){
 if(!losses.length||losses.some(v=>!Number.isFinite(v))||!(alpha>0&&alpha<1))throw Error("Invalid tail observations or confidence.");
 let mass=(1-alpha)*losses.length;const nearest=Math.round(mass);
 if(nearest>=1&&Math.abs(mass-nearest)<=1e-12*Math.max(1,mass))mass=nearest;
 const rank=Math.min(losses.length,Math.max(1,Math.ceil(mass))),boundary=[...losses].sort((a,b)=>b-a)[rank-1];
 const strict=losses.map(v=>v>boundary),tied=losses.map(v=>v===boundary),ns=strict.filter(Boolean).length,nt=tied.filter(Boolean).length;
 const raw=mass-ns;if(raw< -1e-10||raw>nt+1e-10)throw Error("Infeasible active tail face.");
 const remaining=Math.max(0,Math.min(nt,raw)),weights=losses.map((_,i)=>(strict[i]?1:tied[i]?remaining/nt:0)/mass),es=dot(losses,weights);
 if(Math.abs(sum(weights)-1)>1e-10||Math.abs(es-historicalLossTail(losses.map(v=>-v),alpha).es)>1e-10*Math.max(1,Math.abs(es)))throw Error("Tail objective reconciliation failed.");
 return {mass,boundary,strict,tied,ns,nt,remaining,weights,es,nonunique:nt>1&&remaining>0&&remaining<nt};
}
function extreme(values:number[],f:ReturnType<typeof activeTailFace>,maximize:boolean){
 let total=sum(values.filter((_,i)=>f.strict[i])),remaining=f.remaining;
 const candidates=values.filter((_,i)=>f.tied[i]).sort((a,b)=>maximize?b-a:a-b);
 for(const v of candidates){const q=Math.max(0,Math.min(1,remaining));total+=q*v;remaining-=q;}
 if(Math.abs(remaining)>1e-10)throw Error("Boundary mass not exhausted.");
 return total/f.mass;
}
export function esAttribution(x:number[][],w:number[],assets:string[],alpha:number){
 valid(x,w,alpha);
 if(assets.length!==w.length||new Set(assets).size!==assets.length)throw Error("Invalid asset labels.");
 const losses=x.map(row=>-dot(row,w)),f=activeTailFace(losses,alpha),components=x.map(row=>row.map((v,i)=>-v*w[i]));
 function record(v:number[]){
  const symmetric=dot(v,f.weights),lo=extreme(v,f,false),hi=extreme(v,f,true);
  if(symmetric<lo-1e-10||symmetric>hi+1e-10)throw Error("Symmetric contribution outside sharp range.");
  return {symmetric_contribution:symmetric,sharp_range:[lo,hi],identification_width:Math.max(0,hi-lo),share_of_positive_es:f.es>0?symmetric/f.es:null};
 }
 const asset_contributions=Object.fromEntries(assets.map((a,i)=>[a,record(components.map(row=>row[i]))]));
 const group_contributions={first_asset:record(components.map(row=>row[0])),remaining_assets:record(components.map(row=>sum(row.slice(1)))),all_assets:record(components.map(sum))};
 const chosen=Object.values(asset_contributions).map(a=>a.symmetric_contribution),additivity_error=Math.abs(sum(chosen)-f.es);
 if(additivity_error>1e-10*Math.max(1,Math.abs(f.es)))throw Error("ES additivity failed.");
 return {n:x.length,alpha,signed_portfolio_es:f.es,tail_mass:f.mass,tail_boundary_loss:f.boundary,strict_rows:f.ns,boundary_tie_rows:f.nt,remaining_boundary_mass:f.remaining,tail_face_nonunique:f.nonunique,asset_contributions,group_contributions,negative_symmetric_asset_contributions:chosen.filter(v=>v<0).length,max_component_identification_width:Math.max(...Object.values(asset_contributions).map(a=>a.identification_width)),additivity_error};
}
export function esTransfer(x:number[][],w:number[],alpha:number,donor:number,recipient:number,step:number,cap=.4){
 valid(x,w,alpha);
 if(!Number.isInteger(donor)||!Number.isInteger(recipient)||donor<0||recipient<0||donor>=w.length||recipient>=w.length||donor===recipient||!Number.isFinite(step)||step<=0||w.some(v=>v>cap)||w[donor]<step||w[recipient]+step>cap)throw Error("Infeasible transfer.");
 const f=activeTailFace(x.map(row=>-dot(row,w)),alpha),directional=x.map(row=>row[donor]-row[recipient]),right=extreme(directional,f,true),left=extreme(directional,f,false);
 const moved=w.map((v,i)=>v+(i===recipient?step:i===donor?-step:0)),finite=historicalLossTail(x.map(row=>dot(row,moved)),alpha).es,change=finite-f.es,floor=step*right;
 if(change<floor-1e-10*Math.max(1,Math.abs(finite)))throw Error("Convex supporting line violated.");
 return {step,right_derivative:right,left_derivative:left,derivative_face_width:right-left,baseline_es:f.es,finite_step_es:finite,finite_step_change:change,directional_lower_bound_change:floor,supporting_line_slack:change-floor};
}
export function tieOracle(){
 const x=[[-.4,0],[0,-.4],[0,0]],w=[.5,.5],alpha=2/3;
 return {attribution:esAttribution(x,w,["a","b"],alpha),transfer:esTransfer(x,w,alpha,0,1,.05,1)};
}
export function evaluateEsWitness(panel:ReturnPanel,expected:RiskSet,block:number,alpha:number,donor:string,recipient:string){
 equalWeightSeries(panel,expected);
 if(panel.n_obs<240||![0,1,2,3].includes(block)||!ALPHAS.some(a=>a===alpha))throw Error("Unknown fixed ES window or confidence.");
 const start=panel.n_obs-240+30*block,assets=panel.assets,w=assets.map(()=>1/assets.length);
 const x=panel.dates.slice(start,start+150).map((_,i)=>assets.map(a=>panel.returns[a][start+i])),train=x.slice(0,120),heldout=x.slice(120);
 return {schema:"quantai.synthetic-es-attribution.v1",revision:ES_REVISION,source:{panel:panelPin(panel.id),train_start:panel.dates[start],train_end:panel.dates[start+119],heldout_start:panel.dates[start+120],heldout_end:panel.dates[start+149]},settings:{block,alpha,allocation:"fixed equal weights before costs",weight_each:w[0],donor,recipient,step:.01,maximum_weight:.4},training:esAttribution(train,w,assets,alpha),heldout_hindsight:esAttribution(heldout,w,assets,alpha),training_transfer:esTransfer(train,w,alpha,assets.indexOf(donor),assets.indexOf(recipient),.01)};
}
export function esWitnessText(report:ReturnType<typeof evaluateEsWitness>){
 return JSON.stringify(report,(_,v)=>typeof v==="number"&&!Number.isInteger(v)?Number(v.toPrecision(12)):v,2)+"\n";
}
