import type { ForecastValidationBody } from "./externalForecastValidation";
export function forecastInterpretation(b:ForecastValidationBody){
 const c=b.coverage,p=b.paired,u=b.uncertainty;
 const s=c.eligible_label_support;
 const partition=[{name:"Joint forecasts",count:s.joint},{name:"Model only",count:s.model_only},{name:"Baseline only",count:s.baseline_only},{name:"Both abstain",count:s.both_abstain}];
 const total=c.label_observed_by_cutoff;
 if(partition.reduce((a,x)=>a+x.count,0)!==total||s.joint!==p.count)throw Error("Forecast support does not reconcile.");
 const share=partition.map(x=>({...x,share:total?x.count/total:null}));
 const gates=[{name:"Paired issue groups",actual:u.paired_issue_clusters,required:12},{name:"All issue groups",actual:u.issue_clusters,required:Math.max(12,4*u.block_length_issue_clusters)},{name:"Valid draws",actual:u.valid_draws,required:Math.ceil(.95*u.planned_draws)}];
 const clusterReady=gates.slice(0,2).every(x=>x.actual>=x.required);
 const uncertaintyReason=u.status==="withheld_small_sample"?"Insufficient issue-group support; resampling not run. More eligible paired issue groups or more total issue groups are required under the declared block length.":u.status==="withheld_insufficient_valid_draws"?"Too few valid resamples. The interval remains withheld; no missing draw is replaced.":"Descriptive percentile sensitivity only; not a guaranteed confidence level or evidence of out-of-sample performance.";
 const skillReason=p.brier_skill_status==="defined"?"Defined on paired support only.":p.brier_skill_status==="withheld_no_paired_support"?"No eligible row has both forecasts; comparative scores are unavailable.":p.brier_skill_status==="withheld_zero_or_rounded_zero_baseline"?"Baseline squared loss is zero or rounded to zero, so relative skill has no valid denominator.":"The relative skill ratio is nonfinite and remains withheld.";
 const interval=(x:[number,number]|null,point:number|null)=>{
  if(x===null)return null;
  if(point===null||!Number.isFinite(point)||!x.every(Number.isFinite)||x[0]>x[1])throw Error("Invalid forecast interval.");
  const radius=Math.max(Math.abs(x[0]),Math.abs(x[1]),Math.abs(point));
  const pos=(v:number)=>radius?50+50*(v/radius):50;
  return {lower:x[0],upper:x[1],point,radius,left:pos(x[0]),right:pos(x[1]),estimate:pos(point)};
 };
 const bins=b.model.calibration_bins.map((m,i)=>({model:m,baseline:b.baseline.calibration_bins[i]}));
 return {share,total,gates,clusterReady,uncertaintyReason,skillReason,bins,brier:interval(u.brier_gap_interval,p.brier_gap_model_minus_baseline),log:interval(u.clipped_log_gap_interval,p.clipped_log_gap_model_minus_baseline)};
}
