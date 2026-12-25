/** Exact individual latent-label enumeration on the fixed generated M600 overlap fixture. */
export const PAIRED_REVISION="5b7fc2014c80706a5cd532f3ef6e3a76bdd6352d";
const root="https://github.com/Rameshwor34/quantai/blob/"+PAIRED_REVISION+"/";
export const PAIRED_SOURCE=root+"src/quantai/btcx/paired_threshold_bounds.py";
export const PAIRED_REPORT=root+"reports/extension_600_milestones.md";
export const METRIC_OPTIONS=[
  {value:"precision",label:"Precision"},{value:"recall",label:"Recall"},{value:"f1",label:"F1"},{value:"specificity",label:"Specificity"},
  {value:"balanced_accuracy",label:"Balanced accuracy"},{value:"mcc",label:"Matthews correlation (MCC)"},{value:"fpr",label:"False positive rate"},{value:"fnr",label:"False negative rate"},
] as const;
export type Metric=typeof METRIC_OPTIONS[number]["value"];
const METRICS=METRIC_OPTIONS.map(m=>m.value);
type Cell={a:0|1;b:0|1;known_positive:number;known_negative:number;unknown:number};
const cell=():Cell[]=>[
  {a:0,b:0,known_positive:0,known_negative:0,unknown:1},
  {a:0,b:1,known_positive:0,known_negative:1,unknown:1},
  {a:1,b:0,known_positive:0,known_negative:0,unknown:1},
  {a:1,b:1,known_positive:1,known_negative:0,unknown:1},
];
export const FIXTURE=Object.freeze(["early","late"].map(name=>Object.freeze({name,cells:Object.freeze(cell().map(c=>Object.freeze(c)))})));
type Confusion={tp:number;fp:number;fn:number;tn:number};
type MetricValues=Record<Metric,number|null>;
export function confusionMetrics(c:Confusion):MetricValues{
  const {tp,fp,fn,tn}=c;
  if([tp,fp,fn,tn].some(v=>!Number.isSafeInteger(v)||v<0||v>12))throw new Error("Confusion counts must be nonnegative integers within the generated fixture bound.");
  const ratio=(n:number,d:number)=>d===0?null:n/d;
  const precision=ratio(tp,tp+fp),recall=ratio(tp,tp+fn),specificity=ratio(tn,tn+fp);
  const denom=(tp+fp)*(tp+fn)*(tn+fp)*(tn+fn);
  return {precision,recall,f1:ratio(2*tp,2*tp+fp+fn),specificity,balanced_accuracy:recall===null||specificity===null?null:(recall+specificity)/2,mcc:denom?(tp*tn-fp*fn)/Math.sqrt(denom):null,fpr:specificity===null?null:1-specificity,fnr:recall===null?null:1-recall};
}
const emptyConf=():Confusion=>({tp:0,fp:0,fn:0,tn:0});
function confusion(cells:readonly Cell[],positiveUnknown:readonly number[],policy:"a"|"b"){
  const result=emptyConf();
  cells.forEach((c,i)=>{
    const p=c.known_positive+positiveUnknown[i],n=c.known_negative+c.unknown-positiveUnknown[i];
    if(c[policy]){result.tp+=p;result.fp+=n;}else{result.fn+=p;result.tn+=n;}
  });
  return result;
}
function addConf(a:Confusion,b:Confusion):Confusion{return {tp:a.tp+b.tp,fp:a.fp+b.fp,fn:a.fn+b.fn,tn:a.tn+b.tn};}
type Witness={early:number[];late:number[]};
type Envelope={min:number|null;max:number|null;defined_assignments:number;undefined_assignments:number;min_witness:Witness|null;max_witness:Witness|null};
const empty=():Envelope=>({min:null,max:null,defined_assignments:0,undefined_assignments:0,min_witness:null,max_witness:null});
function update(row:Envelope,value:number|null,counts:Witness){
  if(value===null){row.undefined_assignments++;return;}
  row.defined_assignments++;
  if(row.min===null||value<row.min){row.min=value;row.min_witness=counts;}
  if(row.max===null||value>row.max){row.max=value;row.max_witness=counts;}
}
const metricMap=()=>Object.fromEntries(METRICS.map(k=>[k,empty()])) as Record<Metric,Envelope>;
const delta=(a:number|null,b:number|null)=>a===null||b===null?null:b-a;
function direction(row:Envelope){
  if(row.defined_assignments===0)return "undefined on every feasible assignment";
  if(row.undefined_assignments>0)return "partly undefined; defined-case direction only";
  if((row.min??0)<0&&(row.max??0)>0)return "both signs feasible";
  if((row.min??0)>0)return "strictly positive on feasible assignments";
  if((row.max??0)<0)return "strictly negative on feasible assignments";
  if(row.min===0&&row.max===0)return "zero on feasible assignments";
  return "zero included; strict direction not established";
}
export function evaluatePairedPolicy(lo:number,hi:number){
  if(!Number.isSafeInteger(lo)||!Number.isSafeInteger(hi)||lo<0||hi>8||lo>hi)throw new Error("Shared unknown-positive range must satisfy 0 ≤ minimum ≤ maximum ≤ 8 (integers).");
  const pooledA=metricMap(),pooledB=metricMap(),paired=metricMap(),macro=metricMap();
  const profiles=Array.from({length:9},(_,k)=>({unknown_positives:k,assignments:0,paired:metricMap()}));
  let feasible=0;const configurations=new Set<string>();
  for(let mask=0;mask<256;mask++){
    const bits=Array.from({length:8},(_,i)=>(mask>>i)&1);
    const total=bits.reduce((s,v)=>s+v,0);
    if(total<lo||total>hi)continue;
    const counts:Witness={early:bits.slice(0,4),late:bits.slice(4)};
    const ea=confusion(FIXTURE[0].cells,counts.early,"a"),eb=confusion(FIXTURE[0].cells,counts.early,"b");
    const la=confusion(FIXTURE[1].cells,counts.late,"a"),lb=confusion(FIXTURE[1].cells,counts.late,"b");
    const a=addConf(ea,la),b=addConf(eb,lb);
    for(const c of [a,b]){
      if(c.tp+c.fp+c.fn+c.tn!==12||c.tp+c.fn!==total+2||c.fp+c.tn!==10-total)throw new Error("Generated confusion support mismatch.");
    }
    const ma=confusionMetrics(a),mb=confusionMetrics(b),mea=confusionMetrics(ea),meb=confusionMetrics(eb),mla=confusionMetrics(la),mlb=confusionMetrics(lb);
    feasible++;profiles[total].assignments++;
    configurations.add(counts.early.map((n,i)=>n+counts.late[i]).join(","));
    for(const metric of METRICS){
      const d=delta(ma[metric],mb[metric]),de=delta(mea[metric],meb[metric]),dl=delta(mla[metric],mlb[metric]);
      update(pooledA[metric],ma[metric],counts);update(pooledB[metric],mb[metric],counts);
      update(paired[metric],d,counts);update(macro[metric],de===null||dl===null?null:(de+dl)/2,counts);
      update(profiles[total].paired[metric],d,counts);
    }
  }
  const metrics=Object.fromEntries(METRICS.map(k=>{
    const a=pooledA[k],b=pooledB[k],p=paired[k],m=macro[k];
    const naive=a.min===null||a.max===null||b.min===null||b.max===null?null:[b.min-a.max,b.max-a.min];
    return [k,{pooled_a:a,pooled_b:b,paired_delta:p,macro_paired_delta:m,naive_independent_difference:naive,direction:direction(p)}];
  })) as Record<Metric,{pooled_a:Envelope;pooled_b:Envelope;paired_delta:Envelope;macro_paired_delta:Envelope;naive_independent_difference:number[]|null;direction:string}>;
  if(feasible===0)throw new Error("No feasible assignments.");
  for(const e of Object.values(metrics))for(const row of [e.pooled_a,e.pooled_b,e.paired_delta,e.macro_paired_delta])if(row.defined_assignments+row.undefined_assignments!==feasible)throw new Error("Metric support accounting mismatch.");
  return {fixture:FIXTURE,total_nodes:12,unknown_labels:8,range:[lo,hi],fixed_predicted_positive_a:6,fixed_predicted_positive_b:8,
    feasible_assignments:feasible,feasible_pooled_count_configurations:configurations.size,metrics,profiles:profiles.filter(p=>p.assignments>0),decision_valid:false};
}
export type PairedResult=ReturnType<typeof evaluatePairedPolicy>;
export function metricResult(r:PairedResult,metric:Metric){
  if(!METRICS.includes(metric))throw new Error("Unknown metric.");
  return r.metrics[metric];
}
export function pairedWitnessText(result:PairedResult,metric:Metric){
  metricResult(result,metric);
  return JSON.stringify({schema:"quantai-generated-paired-policy-witness-v1",source_revision:PAIRED_REVISION,source_implementation:PAIRED_SOURCE,source_report:PAIRED_REPORT,selected_metric:metric,...result,
    scope:"Fixed generated aggregate overlap counts; exhaustive common latent-label assignments conditional on the selected integer range. Endpoint witnesses are aggregate unknown-positive counts per overlap cell, not raw assignments or probabilities. No real graph, operational policy, H3 decision or model training."},null,2)+"\n";
}
