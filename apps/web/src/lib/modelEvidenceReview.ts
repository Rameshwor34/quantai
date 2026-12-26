/** Private source-free review of one fixed native CFTC ridge aggregate. */
import {sha256} from "./externalStrategyValidation";
import {deskCanonical} from "./privateEvidenceDesk";
import {nativeCoverageCanonical,CATEGORY} from "./sourceCoverageReview";
export const RIDGE_MAX_BYTES=128*1024, RIDGE_NATIVE_PIN="3fa6e17405453abd9e6868a8f8fe8303cbf461d326b9d5267ff76157142e5075";
export const RIDGE_CODES=["099741","133741","133742","13874A"] as const;
export type RidgeCode=typeof RIDGE_CODES[number];
export const CORE_CODES=["099741","133741","13874A"] as const;
export const RIDGE_YEARS=["2019","2020","2021","2022","2023","2024","2025","2026"] as const;
export const COHORTS=["2023","2024","2025","2026_partial","2024-2026_holdout"] as const;
export type Cohort=typeof COHORTS[number];
export const SUPPORTS=["per_code","four_code_common","three_core_common"] as const;
export type Support=typeof SUPPORTS[number];
export const BASELINES=["zero","persistence","rolling_mean"] as const;
export type Baseline=typeof BASELINES[number];
export const MODEL_LABELS={zero:"Zero change",persistence:"Persistence",rolling_mean:"Three-week mean",ridge:"Ridge"};
export const RIDGE_SCHEMA="quantai-cftc-oi-ridge-fixed-research-v1";
export const PROTOCOL={fixed_model_and_lag_before_initial_execution:true,identity_guard_revision:"strengthened after initial diagnostic to exclude unseen training identity; no change to model, parameters or lag",historical_preregistration_claim:false,train_years:[2019,2020,2021,2022],validation_year:2023,no_validation_tuning:true,test_years:[2024,2025,2026],last_weekly_label:"2026-12-08",fixed_contract_codes:RIDGE_CODES,target:"exact consecutive weekly OI percent change, not price/return",target_issue_proxy:"d 00:00 UTC; fixed lag 8 calendar days strict-before issue, latest d-14; no actual historical release proof",chain:"exact Tuesday d,d-7,d-14,d-21,d-28,d-35 rows, same identity/unit and reconciled, no fill; unseen training identity excluded",feature_names:["lag1_oi_change_div10","lag2_oi_change_div10","lag3_oi_change_div10","leveraged_net_share","asset_manager_net_share"],feature_quantization_dimensionless_ticks:10000,target_ticks_per_percent:10000,ridge_lambda:"1",intercept_penalized:false,ridge_objective:"mean squared error of y in units of 10 percentage points + lambda*sum(nonintercept coeff squared)",naive_baselines:"zero change, latest available completed week change, arithmetic mean of three latest available completed week changes",minimum_train:40,minimum_eval:20,exact_rational_fit:true,uncertainty:"paired leave-one-calendar-quarter-out MAE difference range not confidence interval",all_models_frozen_before_validation_or_test:true,model_or_prediction_exported:false,identical_per_code_and_common_cohort_comparison:true};
export const SOURCES={current_capture_bridge_sha256:"6d26279ad7e2857cc6f0fd1461423800294b8077d452c32669d8a26ae60bf81d",historical_panel_sha256:"d74b9fb2752acca5d6e57bc37fcbd7ec1847dfc15a5cb7ff83d626a3e9674087",official_index:"https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalCompressed/index.htm",rights:"conditional-review local research only"};
export const CLAIMS={trade_or_signal:false,return_or_price_prediction:false,live_model:false,as_issued_verified:false,forecast_edge_verified:false,commercial_clearance:false,actual_orders:false,raw_rows_exported:false};
export const LIMITATIONS=["latest-capture revised historical snapshots, no true issue-time vintage","holdout chronology only, no independently preregistered prospective study","selected contracts have different contract units and OI magnitudes; no cross-code pooled loss","differences are descriptive paired errors with serial dependence; no statistical significance claim","December 2026 semiweekly regime excluded; current report source not a real-time feed"];
type O=Record<string,unknown>;
const enc=(s:string)=>new TextEncoder().encode(s);
function need(x:unknown,m:string):asserts x{if(!x)throw Error(m);}
function fields(x:unknown,k:readonly string[]):O{need(x&&typeof x==="object"&&!Array.isArray(x),"Expected exact model evidence object.");const o=x as O;need(Object.keys(o).length===k.length&&k.every(z=>Object.prototype.hasOwnProperty.call(o,z)),"Unexpected or missing model evidence fields.");return o;}
function integer(x:unknown,lo:number,hi:number){need(typeof x==="number"&&Number.isSafeInteger(x)&&x>=lo&&x<=hi,"Bounded exact evidence integer required.");return x;}
function exact(x:unknown,y:unknown,m:string){need(deskCanonical(x)===deskCanonical(y),m);}
function pin(x:unknown){need(typeof x==="string"&&x.length===64&&/^[0-9a-f]{64}$/.test(x),"Expected lowercase SHA-256.");return x;}
const REASONS=["supported","not_registered_weekly_label","missing_exact_week_chain","noncomparable_or_unreconciled_chain","unseen_training_identity"];
const MODELS=["zero","persistence","rolling_mean","ridge"] as const;
type Model=typeof MODELS[number];
const MAX_MAE=1e12,MAX_DELTA=1e15;
type Interval={lo:bigint;hi:bigint};
function ceilDiv(a:bigint,b:bigint){return a>=0n?(a+b-1n)/b:a/b;}
function floorDiv(a:bigint,b:bigint){return a>=0n?a/b:(a-b+1n)/b;}
/** Exact nonnegative integer error total range under Python nearest-even rounded mean. */
export function meanSumBounds(rounded:number,n:number):Interval{
 integer(rounded,0,MAX_MAE);integer(n,1,162);
 const m=BigInt(rounded),d=BigInt(n),tie=m%2n===0n;
 const lo=ceilDiv(2n*m*d-d+(tie?0n:1n),2n),hi=floorDiv(2n*m*d+d-(tie?0n:1n),2n);
 return {lo:lo<0n?0n:lo,hi};
}
export function roundedMean(total:number,n:number):number{
 integer(total,-MAX_DELTA,MAX_DELTA);integer(n,1,162);
 const sign=total<0?-1:1,a=BigInt(Math.abs(total)),d=BigInt(n),q=a/d,r=a%d;
 return sign*Number(q+(2n*r>d||2n*r===d&&q%2n===1n?1n:0n));
}
function intersection(a:Interval,b:Interval):Interval{return {lo:a.lo>b.lo?a.lo:b.lo,hi:a.hi<b.hi?a.hi:b.hi};}
export type Withheld={targets:number;suppressed:true};
export type Metric={targets:number;suppressed:false;mae_ticks:Record<Model,number>;ridge_minus_baseline_absolute_error_total_ticks:Record<Baseline,number>;leave_one_calendar_quarter_out_paired_mae_delta_ticks_range:Record<Baseline,[number,number]|null>;calendar_quarters:number};
export type ResultMetric=Withheld|Metric;
function sums(metric:Metric){
 const ranges=Object.fromEntries(MODELS.map(k=>[k,meanSumBounds(metric.mae_ticks[k],metric.targets)])) as Record<Model,Interval>;
 let ridge=ranges.ridge;
 for(const k of BASELINES){const delta=BigInt(metric.ridge_minus_baseline_absolute_error_total_ticks[k]),b=ranges[k];ridge=intersection(ridge,{lo:b.lo+delta,hi:b.hi+delta});}
 need(ridge.lo<=ridge.hi,"Rounded MAE and exact paired totals have no common integer error sum.");
 return {ridge,...Object.fromEntries(BASELINES.map(k=>{const d=BigInt(metric.ridge_minus_baseline_absolute_error_total_ticks[k]);return [k,{lo:ridge.lo-d,hi:ridge.hi-d}];}))} as Record<Model,Interval>;
}
function readMetric(x:unknown,targets:number,fitted:boolean,quartersMax:number):ResultMetric{
 const suppressed=targets<20||!fitted;
 if(suppressed){const r=fields(x,["targets","suppressed"]);need(r.targets===targets&&r.suppressed===true,"Suppressed metrics must contain only support count and status.");return {targets,suppressed:true};}
 const r=fields(x,["targets","suppressed","mae_ticks","ridge_minus_baseline_absolute_error_total_ticks","leave_one_calendar_quarter_out_paired_mae_delta_ticks_range","calendar_quarters"]);
 need(r.targets===targets&&r.suppressed===false,"Same-support target count or suppression mismatch.");
 const mae=fields(r.mae_ticks,MODELS),delta=fields(r.ridge_minus_baseline_absolute_error_total_ticks,BASELINES),range=fields(r.leave_one_calendar_quarter_out_paired_mae_delta_ticks_range,BASELINES),q=integer(r.calendar_quarters,1,Math.min(quartersMax,targets));
 const ma=Object.fromEntries(MODELS.map(k=>[k,integer(mae[k],0,MAX_MAE)])) as Record<Model,number>;
 const de=Object.fromEntries(BASELINES.map(k=>[k,integer(delta[k],-MAX_DELTA,MAX_DELTA)])) as Record<Baseline,number>;
 const ranges=Object.fromEntries(BASELINES.map(k=>{
  const value=range[k];if(value===null)return [k,null];
  need(Array.isArray(value)&&value.length===2&&q>=2&&targets>20&&targets<=q*(targets-20),"Leave-quarter range unsupported by available counts.");
  const lo=integer(value[0],-MAX_MAE,MAX_MAE),hi=integer(value[1],lo,MAX_MAE),full=roundedMean(de[k],targets);
  need(lo<=full&&full<=hi,"Whole paired mean outside leave-quarter range.");return [k,[lo,hi] as [number,number]];
 })) as Record<Baseline,[number,number]|null>;
 need(BASELINES.every(k=>(ranges[k]===null)===(ranges.zero===null)),"Quarter range suppression must be shared on identical support.");
 const m:Metric={targets,suppressed:false,mae_ticks:ma,ridge_minus_baseline_absolute_error_total_ticks:de,leave_one_calendar_quarter_out_paired_mae_delta_ticks_range:ranges,calendar_quarters:q};sums(m);return m;
}
type Coverage=Record<RidgeCode,Record<typeof RIDGE_YEARS[number],Record<string,number>>>;
type Training=Record<RidgeCode,{targets:number;fitted:boolean}>;
type CohortResult={all_four_common_targets:number;core_three_common_targets:number;contracts:Record<RidgeCode,Partial<Record<Support,ResultMetric>>>};
function axis(y:string){return y==="2024"?53:52;}
function groupYears(cohort:Cohort){return cohort==="2024-2026_holdout"?["2024","2025","2026"] as const:[cohort==="2026_partial"?"2026":cohort] as const;}
function supportCount(coverage:Coverage,code:RidgeCode,ys:readonly string[]){return ys.reduce((a,y)=>a+(coverage[code][y as typeof RIDGE_YEARS[number]].supported??0),0);}
function metricResult(x:unknown,cohort:Cohort,coverage:Coverage,training:Training):CohortResult{
 const r=fields(x,["all_four_common_targets","core_three_common_targets","contracts"]),ys=groupYears(cohort),counts=RIDGE_CODES.map(c=>supportCount(coverage,c,ys)),total=ys.reduce((a,y)=>a+axis(y),0),coreCounts=CORE_CODES.map(c=>supportCount(coverage,c,ys)),common=integer(r.all_four_common_targets,Math.max(0,counts.reduce((a,b)=>a+b,0)-3*total),Math.min(...counts)),core=integer(r.core_three_common_targets,Math.max(common,coreCounts.reduce((a,b)=>a+b,0)-2*total),Math.min(...coreCounts));
 const rows=fields(r.contracts,RIDGE_CODES),contracts=Object.fromEntries(RIDGE_CODES.map((code,i)=>{
  const isCore=CORE_CODES.some(c=>c===code),k=isCore?SUPPORTS:SUPPORTS.slice(0,2),v=fields(rows[code],k),p=readMetric(v.per_code,counts[i],training[code].fitted,ys.length*4),c=readMetric(v.four_code_common,common,training[code].fitted,ys.length*4);
  if(p.targets===c.targets)exact(p,c,"Equal per-code and common support must carry identical metric aggregates.");
  if(isCore){const t=readMetric(v.three_core_common,core,training[code].fitted,ys.length*4);if(p.targets===t.targets)exact(p,t,"Equal per-code/core support differs.");if(c.targets===t.targets)exact(c,t,"Equal common/core support differs.");return [code,{per_code:p,four_code_common:c,three_core_common:t}];}
  return [code,{per_code:p,four_code_common:c}];
 })) as CohortResult["contracts"];
 return {all_four_common_targets:common,core_three_common_targets:core,contracts};
}
export async function reviewModelEvidence(raw:Uint8Array,expectedPin:string){
 need(raw instanceof Uint8Array&&raw.length>0&&raw.length<=RIDGE_MAX_BYTES,"Bounded nonempty native model aggregate required.");
 const bytes=new Uint8Array(raw);
 try{
 const fileSha=await sha256(bytes);need(fileSha===pin(expectedPin),"Supplied native file SHA-256 does not match.");
 for(const b of bytes)need(b===10||b>=32&&b<=126,"Canonical ASCII native aggregate required.");
 const text=new TextDecoder("utf-8",{fatal:true}).decode(bytes);let parsed:unknown;try{parsed=JSON.parse(text);}catch{throw Error("Malformed native aggregate.");}
 const stack:[unknown,number][]=[[parsed,0]];let count=0;
 while(stack.length){const [v,d]=stack.pop()!;need(++count<=25000&&d<=12,"Receipt structure exceeds bounds.");if(typeof v==="number")need(Number.isSafeInteger(v),"Exact integer JSON evidence required.");if(typeof v==="string")need(v.length<=4096,"Receipt text bound exceeded.");if(v&&typeof v==="object")for(const x of Object.values(v))stack.push([x,d+1]);}
 const root=fields(parsed,["schema","status","sources","protocol","results","claims","limitations","aggregate_sha256"]);
 need(nativeCoverageCanonical(root)+"\n"===text,"Duplicate or noncanonical native receipt frame.");
 const internal=pin(root.aggregate_sha256),body=Object.fromEntries(Object.entries(root).filter(([k])=>k!=="aggregate_sha256"));need(await sha256(enc(nativeCoverageCanonical(body)))===internal,"Native aggregate digest mismatch.");
 need(root.schema===RIDGE_SCHEMA&&root.status==="latest-capture retrospective predictive baseline, not price returns","Unregistered native model scope.");
 exact(root.sources,SOURCES,"Source or rights declaration differs.");exact(root.protocol,PROTOCOL,"Fixed pre-execution model/lag or post-hoc identity protocol differs.");exact(root.claims,CLAIMS,"All trading/forecast/live claims must remain false.");exact(root.limitations,LIMITATIONS,"Native limitations differ.");
 const r=fields(root.results,["coverage","training_contracts","validation_2023_no_tuning","frozen_holdout"]),c=fields(r.coverage,RIDGE_CODES);
 const coverage=Object.fromEntries(RIDGE_CODES.map(code=>{
  const years=fields(c[code],RIDGE_YEARS);
  return [code,Object.fromEntries(RIDGE_YEARS.map(y=>{
   const x=years[y];need(x&&typeof x==="object"&&!Array.isArray(x),"Expected coverage reason counters.");const o=x as O;need(Object.keys(o).every(k=>REASONS.includes(k)),"Unexpected coverage reason.");
   const v=Object.fromEntries(Object.entries(o).map(([k,z])=>[k,integer(z,1,axis(y))]));need(Object.values(v).reduce((a,b)=>a+b,0)===axis(y),"Coverage reason counters do not exhaust native source axis.");if(y==="2026")need((v.supported??0)<=49,"Semiweekly regime not excluded.");return [y,v];
  }))];
 })) as Coverage;
 const tr=fields(r.training_contracts,RIDGE_CODES),training=Object.fromEntries(RIDGE_CODES.map(code=>{
  const x=fields(tr[code],["targets","fitted"]),n=supportCount(coverage,code,["2019","2020","2021","2022"]);need(x.targets===n&&x.fitted===(n>=40),"Training support or fitting threshold differs.");return [code,{targets:n,fitted:n>=40}];
 })) as Training;
 const h=fields(r.frozen_holdout,COHORTS.slice(1)),cohorts=Object.fromEntries(COHORTS.map(k=>[k,metricResult(k==="2023"?r.validation_2023_no_tuning:h[k],k,coverage,training)])) as Record<Cohort,CohortResult>;
 const annual=["2024","2025","2026_partial"] as const,pooled=cohorts["2024-2026_holdout"];
 need(pooled.all_four_common_targets===annual.reduce((a,y)=>a+cohorts[y].all_four_common_targets,0)&&pooled.core_three_common_targets===annual.reduce((a,y)=>a+cohorts[y].core_three_common_targets,0),"Later combined common support differs from annual sum.");
 for(const code of RIDGE_CODES)for(const support of SUPPORTS){
  const m=pooled.contracts[code][support];if(!m)continue;
  const parts=annual.map(y=>cohorts[y].contracts[code][support]!);need(m.targets===parts.reduce((a,x)=>a+x.targets,0),"Combined support differs from annual sum.");
  if(!m.suppressed&&parts.every(x=>!x.suppressed)){
   const scored=parts as Metric[];
   for(const b of BASELINES)need(m.ridge_minus_baseline_absolute_error_total_ticks[b]===scored.reduce((a,x)=>a+x.ridge_minus_baseline_absolute_error_total_ticks[b],0),"Exact paired combined error total differs from annual sum.");
   const full=sums(m),p=scored.map(sums);
   for(const k of MODELS){const combined=p.reduce((a,x)=>({lo:a.lo+x[k].lo,hi:a.hi+x[k].hi}),{lo:0n,hi:0n}),i=intersection(full[k],combined);need(i.lo<=i.hi,"Rounded combined MAE inconsistent with annual error sums.");}
  }
 }
 return {fileSha,internal,registeredWitness:fileSha===RIDGE_NATIVE_PIN,coverage,training,cohorts};
 }finally{bytes.fill(0);}
}
export type ModelEvidence=Awaited<ReturnType<typeof reviewModelEvidence>>;
export function metricFor(r:ModelEvidence,cohort:Cohort,code:RidgeCode,support:Support){
 need(COHORTS.includes(cohort)&&RIDGE_CODES.includes(code)&&SUPPORTS.includes(support),"Unknown cohort/contract/support selection.");
 const m=r.cohorts[cohort].contracts[code][support];need(m,"Selected support is not defined for this contract.");return m;
}
export function aggregateReviewSummary(r:ModelEvidence){
 return {schema:"quantai-private-browser-cftc-model-review-v1",scope:"native retrospective OI-change aggregate review only",original_sources_recomputed:false,model_refitted:false,registered_witness_pin_matches:r.registeredWitness,claims:CLAIMS,cohort_modes:{training:"2019-2022 fixed fit",validation:"2023 no tuning",later:"2024-2026 chronological exploratory, not prospective"},identity_guard:"post-hoc restriction after initial diagnostic; original unrevised results not in receipt",training:r.training,
 coverage:RIDGE_CODES.map(code=>({code,category:CATEGORY[code],years:r.coverage[code]})),
 cohorts:COHORTS.map(cohort=>({cohort,all_four_common_targets:r.cohorts[cohort].all_four_common_targets,core_three_common_targets:r.cohorts[cohort].core_three_common_targets,contracts:RIDGE_CODES.map(code=>({code,metrics:SUPPORTS.flatMap(s=>{const m=r.cohorts[cohort].contracts[code][s];if(!m)return [];return [{support:s,targets:m.targets,suppressed:m.suppressed,...(!m.suppressed?{paired_directions:Object.fromEntries(BASELINES.map(b=>[b,m.ridge_minus_baseline_absolute_error_total_ticks[b]<0?"lower_error":m.ridge_minus_baseline_absolute_error_total_ticks[b]>0?"higher_error":"equal_error"]))}:{})}];})}))})),
 limitations:[...LIMITATIONS,"Visible exact aggregate arithmetic and same-support bounds only; no source rows, original model coefficients, predictions, per-target dates or baseline outputs reexecuted.","Supplied matching receipt pin does not independently authenticate underlying sources; coherently re-sealed aggregates may pass structural checks. Only fixed witness pin identifies its exact bytes.","Redacted local summary contains only support counts, statuses and paired directions, not MAE/paired numerical errors, source digests or actual training/prediction data. Conditional rights review; keep local."]};
}
export async function modelEvidenceReceipt(r:ModelEvidence){const body=aggregateReviewSummary(r);return deskCanonical({schema:"quantai-private-browser-cftc-model-review-envelope-v1",encoding:"sorted_keys_ecmascript_json_utf8",body,content_sha256:await sha256(enc(deskCanonical(body)))})+"\n";}
export {CATEGORY};
