/** Local aggregate-only Evidence Desk. No source recomputation or commercial clearance. */
import {browserReceipt,DEMO_CSV,sha256,validateExternalCsv,UNKNOWN as STRATEGY_UNKNOWN} from "./externalStrategyValidation";
import {demoForecastBytes,DEMO_FORECAST_DECLARATION,DEMO_FORECAST_PIN,forecastBrowserReceipt,validateForecastCsv} from "./externalForecastValidation";
import {demoPortfolioBytes,PORTFOLIO_DEMO_PIN,portfolioBrowserReceipt,validatePortfolioJson} from "./privatePortfolioIntake";
import {demoPaperBytes,PAPER_PIN,verifyPaperReceipt} from "./paperReceipt";

export const DESK_MAX_ITEMS=5,DESK_MAX_BYTES=128*1024;
export const DESK_KINDS=["strategy","forecast","portfolio","paper"] as const;
export type DeskKind=typeof DESK_KINDS[number];
type O=Record<string,unknown>;
type Status="descriptive_paired_returns"|"paired_forecast_support"|"no_paired_forecast_support"|"complete_snapshot_arithmetic"|"whole_nav_withheld"|"pinned_offline_halted_fixture";
export type DeskEvidence={
 kind:DeskKind;fileSha:string; // internal only, never included in report
 pinOrigin:"user_supplied_pin_matches"|"generated_demo_pin_matches";
 reported_unit:"paired_return_observations"|"issued_forecast_rows"|"fixed_basket_snapshot"|"paper_events";
 reported_units:number;paired_support_count:number|null;status:Status;
 body_and_frame_checked:true;source_recomputed:false;
};
const ENVELOPES={
 strategy:"quantai-external-strategy-validation-browser-envelope-v1",
 forecast:"quantai-external-forecast-validation-browser-envelope-v1",
 portfolio:"quantai-private-portfolio-browser-envelope-v1",
};
function fail(m:string):never{throw Error(m);}
function need(ok:unknown,m:string):void{if(!ok)fail(m);}
function fields(v:unknown,keys:readonly string[]):O{
 if(!v||typeof v!=="object"||Array.isArray(v))fail("Expected exact aggregate object.");
 const o=v as O,actual=Object.keys(o);
 if(actual.length!==keys.length||keys.some(k=>!Object.prototype.hasOwnProperty.call(o,k)))fail("Unexpected or missing aggregate fields.");
 return o;
}
function arr(v:unknown,max:number,min=0):unknown[]{
 if(!Array.isArray(v)||v.length>max||v.length<min)fail("Aggregate array exceeds bound.");return v;
}
function integer(v:unknown,lo=0,hi=Number.MAX_SAFE_INTEGER):number{
 if(typeof v!=="number"||!Number.isSafeInteger(v)||v<lo||v>hi)fail("Count outside exact bounded integer domain.");return v;
}
function finite(v:unknown,lo=-Number.MAX_VALUE,hi=Number.MAX_VALUE):number{
 if(typeof v!=="number"||!Number.isFinite(v)||v<lo||v>hi)fail("Aggregate metric outside finite domain.");return v;
}
function flag(v:unknown):boolean{if(typeof v!=="boolean")fail("Boolean required.");return v;}
function literal(v:unknown,values:readonly string[]):string{
 if(typeof v!=="string"||!values.includes(v))fail("Unsupported aggregate status or declaration.");return v;
}
function pin(v:unknown):string{if(typeof v!=="string"||!/^[0-9a-f]{64}$/.test(v)||v.length!==64)fail("Expected lowercase 64-character SHA-256.");return v;}
function utc(v:unknown):number{
 if(typeof v!=="string"||!/^(?:19|20|21)\d{2}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(v))fail("Invalid UTC clock.");
 const t=Date.parse(v);if(!Number.isFinite(t)||new Date(t).toISOString().replace(".000Z","Z")!==v)fail("Invalid UTC clock.");return t;
}
function day(v:unknown):number{
 if(typeof v!=="string"||!/^(?:19|20|21)\d{2}-\d{2}-\d{2}$/.test(v)||v.length!==10)fail("Invalid coverage date.");
 return utc(v+"T00:00:00Z");
}
function close(a:number,b:number,eps=1e-10):boolean{return Math.abs(a-b)<=eps*Math.max(1,Math.abs(a),Math.abs(b));}
export function deskCanonical(v:unknown):string{
 if(v===null||typeof v==="boolean"||typeof v==="string")return JSON.stringify(v);
 if(typeof v==="number"){if(!Number.isFinite(v))fail("Nonfinite aggregate number.");return JSON.stringify(v);}
 if(Array.isArray(v))return "["+v.map(deskCanonical).join(",")+"]";
 if(v&&typeof v==="object"){const o=v as O;return "{"+Object.keys(o).sort().map(k=>JSON.stringify(k)+":"+deskCanonical(o[k])).join(",")+"}";}
 return fail("Invalid aggregate JSON.");
}
function exact(v:unknown,expected:unknown):void{need(deskCanonical(v)===deskCanonical(expected),"Unexpected aggregate scope or provenance.");}
function checkedJson(bytes:Uint8Array):{value:unknown;text:string}{
 for(const b of bytes)if(b!==10&&b!==13&&b!==9&&(b<32||b>126))fail("Noncanonical aggregate encoding.");
 const text=new TextDecoder("utf-8",{fatal:true}).decode(bytes);
 let value:unknown;try{value=JSON.parse(text);}catch{fail("Malformed aggregate JSON.");}
 const stack:[unknown,number][]=[[value,0]];let count=0;
 while(stack.length){
  const [v,d]=stack.pop()!;if(d>16||++count>16384)fail("Aggregate structure exceeds bound.");
  if(typeof v==="string"&&v.length>4096)fail("Aggregate text exceeds bound.");
  if(v&&typeof v==="object")for(const x of Object.values(v))stack.push([x,d+1]);
 }
 // Producer's exact wire format; duplicate fields or alternative JSON representations cannot survive.
 need(deskCanonical(value)+"\n"===text,"Duplicate, noncanonical or malformed aggregate bytes.");
 return {value,text};
}
function input(v:unknown,max:number){const o=fields(v,["sha256","bytes"]);pin(o.sha256);integer(o.bytes,1,max);}
function strategyMetrics(v:unknown){
 const x=fields(v,["total_return","annual_mean_return","annual_volatility","sharpe_zero_rf","max_drawdown"]);
 finite(x.total_return,-1);finite(x.annual_mean_return);finite(x.annual_volatility,0);if(x.sharpe_zero_rf!==null)finite(x.sharpe_zero_rf);finite(x.max_drawdown,0,1);
}
function strategyPair(v:unknown){
 const x=fields(v,["annual_mean_difference","annual_tracking_error","information_ratio"]);
 finite(x.annual_mean_difference);finite(x.annual_tracking_error,0);if(x.information_ratio!==null)finite(x.information_ratio);
}
function strategy(v:unknown){
 const b=fields(v,["schema","scope","input","declarations","coverage","strategy","benchmark","paired","cost_sensitivity","provenance","limitations"]);
 exact(b.schema,"quantai-external-strategy-validation-v1");exact(b.scope,"descriptive_only");input(b.input,256*1024);
 const d=fields(b.declarations,["basis","clock","return_units","periods_per_year","turnover_supplied","turnover_units"]);
 const basis=literal(d.basis,["gross","net"]),calendar=literal(d.clock,["business_daily","calendar_daily"]),turn=flag(d.turnover_supplied);
 exact(d.return_units,"daily_simple_fraction");exact(d.periods_per_year,calendar==="business_daily"?252:365);exact(d.turnover_units,turn?"one_way_notional_fraction_of_start_nav":null);
 const c=fields(b.coverage,["observations","first_date","last_date","calendar_span_days","nominal_daily_slots","unobserved_nominal_slots","coverage_note"]);
 const n=integer(c.observations,2,4096),first=day(c.first_date),last=day(c.last_date),span=(last-first)/86400000+1;
 need(span>=1&&span<=110000,"Invalid calendar span.");
 let slots=span;if(calendar==="business_daily"){
  need(![0,6].includes(new Date(first).getUTCDay())&&![0,6].includes(new Date(last).getUTCDay()),"Weekend business endpoint.");
  slots=0;for(let t=first;t<=last;t+=86400000)if(![0,6].includes(new Date(t).getUTCDay()))slots++;
 }
 need(c.calendar_span_days===span&&c.nominal_daily_slots===slots&&slots>=n&&c.unobserved_nominal_slots===slots-n,"Coverage arithmetic mismatch.");
 exact(c.coverage_note,"Nominal slots ignore exchange holidays, closures and unknown omitted observations.");
 strategyMetrics(b.strategy);strategyMetrics(b.benchmark);strategyPair(b.paired);
 const cost=fields(b.cost_sensitivity,["status","scenarios"]),expected=basis==="net"?"withheld_reported_net":turn?"available":"withheld_missing_turnover";
 exact(cost.status,expected);
 const scenarios=arr(cost.scenarios,5,expected==="available"?5:0);
 need(scenarios.length===(expected==="available"?5:0),"Unexpected cost scenarios.");
 scenarios.forEach((v,i)=>{
  const s=fields(v,["cost_bps","status","strategy","paired"]);exact(s.cost_bps,[0,5,10,25,50][i]);
  const status=literal(s.status,["ok","invalid_nonpositive_nav","invalid_numeric_domain"]);
  if(status==="ok"){strategyMetrics(s.strategy);strategyPair(s.paired);if(i===0){exact(s.strategy,b.strategy);exact(s.paired,b.paired);}}
  else need(i>0&&s.strategy===null&&s.paired===null,"Invalid cost scenario.");
 });
 exact(b.provenance,{byte_identity:"sha256_of_supplied_bytes",basis_and_clock:"user_declared_unverified",unknown:[...STRATEGY_UNKNOWN],independent_validation:"not_established"});
 exact(b.limitations,{metric_basis:"Observed paired slots only; arithmetic annualization, not CAGR or expected future return.",risk_free_rate:0,
  cost_model:"Hypothetical additive fee per start NAV; unchanged benchmark, no spread or market impact.",
  leakage:"Cannot detect training leakage, selection bias, or actual information availability from returns alone.",
  decision:"Not financial advice, independent research certification, or permission for any trade."});
 return {reported_unit:"paired_return_observations" as const,reported_units:n,paired_support_count:n,status:"descriptive_paired_returns" as const};
}
function support(v:unknown,n:number,eligible:boolean){
 const keys=["model","baseline","joint","model_coverage","baseline_coverage","joint_coverage"];
 const r=fields(v,eligible?[...keys,"model_only","baseline_only","both_abstain"]:keys);
 const m=integer(r.model,0,n),b=integer(r.baseline,0,n),j=integer(r.joint,0,Math.min(m,b));
 need(m+b-j<=n,"Support partition mismatch.");
 for(const [k,count] of [["model",m],["baseline",b],["joint",j]] as const){
  const x=r[k+"_coverage"];need(n?close(finite(x,0,1),count/n):x===null,"Coverage ratio mismatch.");
 }
 if(eligible)need(r.model_only===m-j&&r.baseline_only===b-j&&r.both_abstain===n-m-b+j,"Abstention partition mismatch.");
 return {m,b,j};
}
const MAX_LOG=-Math.log(1e-6);
function forecastScore(v:unknown,n:number,positive:number){
 const s=fields(v,["paired_count","brier","clipped_log_loss","clipped_probability_count","calibration_bins","calibration_ece_fixed_bins"]);
 exact(s.paired_count,n);integer(s.clipped_probability_count,0,n);
 const bins=arr(s.calibration_bins,10,10);let count=0,pos=0,ece=0;
 bins.forEach((v,i)=>{
  const x=fields(v,["lower","upper","upper_inclusive","count","mean_probability","observed_frequency","small_sample"]);
  const k=integer(x.count,0,n);need(x.lower===i/10&&x.upper===(i+1)/10&&x.upper_inclusive===(i===9)&&x.small_sample===(k<20),"Calibration bin metadata mismatch.");
  if(k){
   const p=finite(x.mean_probability,0,1),y=finite(x.observed_frequency,0,1),events=Math.round(y*k);
   need(p>=i/10-1e-12&&p<=(i+1)/10+1e-12&&close(events,y*k),"Calibration count or bin mean mismatch.");
   pos+=events;ece+=k*Math.abs(p-y);
  }else need(x.mean_probability===null&&x.observed_frequency===null,"Empty calibration bin must be null.");
  count+=k;
 });
 need(count===n&&pos===positive,"Calibration support mismatch.");
 if(n){
  const brier=finite(s.brier,0,1),log=finite(s.clipped_log_loss,0,MAX_LOG+1e-10);
  need(close(finite(s.calibration_ece_fixed_bins,0,1),ece/n),"Calibration ECE mismatch.");return {brier,log};
 }
 need(s.brier===null&&s.clipped_log_loss===null&&s.calibration_ece_fixed_bins===null,"Unsupported metrics must be null.");
 return {brier:null,log:null};
}
function forecast(v:unknown){
 const b=fields(v,["schema","scope","input","declarations","coverage","model","baseline","paired","uncertainty","provenance","limitations"]);
 exact(b.schema,"quantai-external-forecast-validation-v1");exact(b.scope,"descriptive_only");input(b.input,512*1024);
 const d=fields(b.declarations,["horizon_minutes","as_of_utc","block_length_issue_clusters","probability_units"]);
 integer(d.horizon_minutes,1,10080);const cutoff=utc(d.as_of_utc),block=integer(d.block_length_issue_clusters,1,32);exact(d.probability_units,"binary_event_probability");
 const c=fields(b.coverage,["issued_rows","instrument_count","issue_cluster_count","first_issue_utc","last_issue_utc","matured_targets","future_targets","label_observed_by_cutoff","label_available_after_cutoff","missing_label_and_availability","matured_target_no_eligible_label","all_issued_support","eligible_label_support"]);
 const n=integer(c.issued_rows,1,4096),clusters=integer(c.issue_cluster_count,1,n),first=utc(c.first_issue_utc),last=utc(c.last_issue_utc);
 integer(c.instrument_count,1,n);need(first<=last&&last<=cutoff&&(first===last)===(clusters===1),"Issue clock partition mismatch.");
 const mature=integer(c.matured_targets,0,n),eligible=integer(c.label_observed_by_cutoff,0,mature);
 need(c.future_targets===n-mature&&c.matured_target_no_eligible_label===mature-eligible&&eligible+integer(c.label_available_after_cutoff,0,n)+integer(c.missing_label_and_availability,0,n)===n,"Label timing partition mismatch.");
 const all=support(c.all_issued_support,n,false),common=support(c.eligible_label_support,eligible,true);
 for(const k of ["m","b","j"] as const)need(all[k]>=common[k]&&all[k]-common[k]<=n-eligible,"Common support mismatch.");
 const p=fields(b.paired,["count","positive_labels","brier_gap_model_minus_baseline","brier_skill_over_baseline","brier_skill_status","clipped_log_gap_model_minus_baseline"]);
 const k=integer(p.count,0,eligible),positives=integer(p.positive_labels,0,k);need(k===common.j,"Paired support mismatch.");
 const m=forecastScore(b.model,k,positives),base=forecastScore(b.baseline,k,positives);
 if(k){
  need(close(finite(p.brier_gap_model_minus_baseline,-1,1),m.brier!-base.brier!)&&close(finite(p.clipped_log_gap_model_minus_baseline,-MAX_LOG-1e-10,MAX_LOG+1e-10),m.log!-base.log!),"Score gap mismatched.");
  const expected=base.brier!<=0?null:1-m.brier!/base.brier!;
  const status=expected===null?"withheld_zero_or_rounded_zero_baseline":Number.isFinite(expected)?"defined":"withheld_nonfinite_ratio";
  need(p.brier_skill_status===status,"Brier skill status mismatch.");
  need(status==="defined"?close(finite(p.brier_skill_over_baseline),expected!):p.brier_skill_over_baseline===null,"Brier skill value mismatch.");
 }else need(p.brier_gap_model_minus_baseline===null&&p.clipped_log_gap_model_minus_baseline===null&&p.brier_skill_over_baseline===null&&p.brier_skill_status==="withheld_no_paired_support","Unsupported paired scores must be null.");
 const u=fields(b.uncertainty,["method","seed","planned_draws","block_length_issue_clusters","issue_clusters","paired_issue_clusters","retains_zero_paired_issue_clusters","valid_draws","status","brier_gap_interval","clipped_log_gap_interval"]);
 const pc=integer(u.paired_issue_clusters,0,Math.min(clusters,k)),draws=integer(u.valid_draws,0,1000);
 need((pc===0)===(k===0)&&u.method==="noncircular_moving_contiguous_issue_cluster_percentile"&&u.seed===271828&&u.planned_draws===1000&&u.block_length_issue_clusters===block&&u.issue_clusters===clusters&&u.retains_zero_paired_issue_clusters===true,"Bootstrap declaration mismatch.");
 const small=clusters<Math.max(12,4*block)||pc<12;
 const status=small?"withheld_small_sample":draws<950?"withheld_insufficient_valid_draws":"descriptive_percentile_only";
 need(u.status===status&&(!small||draws===0),"Uncertainty support mismatch.");
 for(const [interval,bound] of [[u.brier_gap_interval,1],[u.clipped_log_gap_interval,MAX_LOG+1e-10]] as const){
  if(status!=="descriptive_percentile_only")need(interval===null,"Withheld interval must be null.");
  else{const a=arr(interval,2,2);need(finite(a[0],-bound,bound)<=finite(a[1],-bound,bound),"Inverted percentile interval.");}
 }
 exact(b.provenance,{timing_and_labels:"externally_asserted_not_independently_verified",unknown:["actual_issue_and_label_publication_clocks","data_lineage_and_rights","target_definition_and_label_accuracy","training_holdout_and_selection","missing_forecasts_and_label_selection_mechanism","deployment_distribution"]});
 exact(b.limitations,{numeric_semantics:"Binary64 arithmetic; tiny positive squared losses can round to zero. Nonfinite skill withheld.",
  clipped_log_epsilon:1e-6,clipped_log_semantics:"Diagnostic on clipped probabilities; not full strict log score for original probabilities.",
  abstention:"Scores only paired available forecasts and labels; omitted support may change ranking.",
  calibration:"Fixed probability bins, descriptive ECE; small bins are not evidence of calibration.",
  timing:"Logical clocks checked; input alone cannot establish real as-issued availability or prevent training leakage.",
  bootstrap:"Contiguous supplied issue groups, not equal elapsed time; row-weighted percentile sensitivity, no coverage guarantee.",
  prespecification:"Horizon, cutoff and block length declared by caller; prior registration is not established.",
  decision:"No research certification, deployment guarantee, financial advice or trading instruction."});
 return {reported_unit:"issued_forecast_rows" as const,reported_units:n,paired_support_count:k,status:k?"paired_forecast_support" as const:"no_paired_forecast_support" as const};
}
type F={n:bigint;d:bigint};
function gcd(a:bigint,b:bigint){while(b){const t=a%b;a=b;b=t;}return a||1n;}
function frac(n:bigint,d=1n):F{need(d>0n&&n>=0n,"Invalid nonnegative rational.");const g=gcd(n,d);return {n:n/g,d:d/g};}
const add=(a:F,b:F)=>frac(a.n*b.d+b.n*a.d,a.d*b.d),mul=(a:F,b:F)=>frac(a.n*b.n,a.d*b.d),div=(a:F,b:F)=>frac(a.n*b.d,a.d*b.n),eq=(a:F,b:F)=>a.n===b.n&&a.d===b.d;
function rational(v:unknown,nullable=false):F|null{
 if(nullable&&v===null)return null;
 const r=fields(v,["numerator","denominator"]),n=r.numerator,d=r.denominator;
 if(typeof n!=="string"||typeof d!=="string"||!/^(?:0|[1-9]\d{0,1023})$/.test(n)||!/^[1-9]\d{0,1023}$/.test(d)||n.endsWith("\n")||d.endsWith("\n"))fail("Malformed bounded rational strings.");
 const f=frac(BigInt(n),BigInt(d));need(f.n.toString()===n&&f.d.toString()===d,"Rational must be reduced.");return f;
}
function rExact(v:unknown,e:F|null){const r=rational(v,true);need(r===null?e===null:e!==null&&eq(r,e),"Valuation rational summary mismatch.");}
function ccy(v:unknown):string{if(typeof v!=="string"||v.length!==3||!/^[A-Z]{3}$/.test(v))fail("Invalid declared currency.");return v;}
function portfolio(v:unknown){
 const b=fields(v,["schema","scope","input","declarations","coverage","complete_portfolio","currency_exposures","limitations"]);
 exact(b.schema,"quantai-private-portfolio-valuation-v1");exact(b.scope,"private_descriptive_fixed_basket_only");input(b.input,512*1024);
 const d=fields(b.declarations,["holdings_at","valuation_at","currency_precision","holding_basis","base_currency","anchor_currency","max_mark_age_seconds","max_fx_age_seconds"]);
 need(utc(d.holdings_at)===utc(d.valuation_at),"Snapshot declaration clock mismatch.");
 exact(d.currency_precision,"user_declared_not_iso_verified");exact(d.holding_basis,"fixed_long_only_no_liabilities");
 const base=ccy(d.base_currency),anchor=ccy(d.anchor_currency);need(base!==anchor,"Distinct fixed anchor required.");
 integer(d.max_mark_age_seconds,1,31*86400);integer(d.max_fx_age_seconds,1,31*86400);
 const c=fields(b.coverage,["currency_count","active_currency_count","position_count","absent_mark_count","stale_mark_count","fresh_mark_count","fx_quote_count","stale_fx_quote_count","active_missing_fx_currency_count"]);
 const n=integer(c.currency_count,2,16),pCount=integer(c.position_count,0,64),qCount=integer(c.fx_quote_count,0,n*(n-1)/2);
 integer(c.stale_fx_quote_count,0,qCount);
 const raw=arr(b.currency_exposures,n,n);let previous="",activeCount=0,positions=0,absent=0,stale=0,missingFx=0;
 const rows=raw.map(v=>{
  const r=fields(v,["currency","minor_digits","active","position_count","absent_mark_count","stale_mark_count","cash_local_minor","position_local_minor","native_currency_nav_base_minor","complete_portfolio_weight","fx_route","fx_uses_reciprocal","fx_anchor_alternate_disagrees"]);
  const code=ccy(r.currency);need(code>previous,"Currency rows not unique and sorted.");previous=code;
  integer(r.minor_digits,0,4);
  const count=integer(r.position_count,0,pCount),a=integer(r.absent_mark_count,0,count),s=integer(r.stale_mark_count,0,count-a);
  const cash=rational(r.cash_local_minor)!,pos=rational(r.position_local_minor,true),nav=rational(r.native_currency_nav_base_minor,true);
  need(cash.d===1n&&cash.n<=10n**12n&&(pos===null? a+s>0:pos.d===1n&&a+s===0&&pos.n<=BigInt(count)*10n**18n),"Local minor or missing mark mismatch.");
  if(!count)need(pos!==null&&pos.n===0n,"Zero-position subtotal mismatch.");
  else if(pos)need(pos.n>0n,"Positive positions need positive local value.");
  const active=flag(r.active);need(active===(cash.n>0n||count>0),"Currency activity mismatch.");
  const route=literal(r.fx_route,["identity","direct","fixed-anchor","missing-or-stale","inactive-no-conversion-required"]),recip=flag(r.fx_uses_reciprocal);
  const alt=r.fx_anchor_alternate_disagrees;need(alt===null||typeof alt==="boolean","Invalid alternate route flag.");
  if(!active)need(route==="inactive-no-conversion-required"&&!recip&&alt===null&&nav?.n===0n,"Inactive route mismatch.");
  else if(code===base)need(route==="identity"&&!recip&&alt===null,"Base route mismatch.");
  else need(["direct","fixed-anchor","missing-or-stale"].includes(route),"Active conversion route mismatch.");
  if(route==="fixed-anchor")need(code!==anchor&&alt===null,"Anchor route invalid.");
  if(route==="missing-or-stale")need(!recip&&alt===null,"Missing route cannot carry rate flags.");
  if(alt!==null)need(route==="direct"&&code!==anchor,"Alternate route flag requires non-anchor direct conversion.");
  const missing=active&&(pos===null||route==="missing-or-stale");
  if(missing)need(nav===null,"Missing active quote must withhold value.");
  else need(nav!==null&&(!active||nav.n>0n),"Complete currency value missing.");
  if(active&&code===base&&pos!==null)need(nav!==null&&eq(nav,add(cash,pos)),"Base identity value mismatch.");
  activeCount+=Number(active);positions+=count;absent+=a;stale+=s;missingFx+=Number(active&&route==="missing-or-stale");
  return {code,cash,pos,nav,active,weight:r.complete_portfolio_weight};
 });
 need(rows.some(r=>r.code===base)&&rows.some(r=>r.code===anchor)&&activeCount>0,"Declared base/anchor or active basket missing.");
 need(c.active_currency_count===activeCount&&positions===pCount&&c.absent_mark_count===absent&&c.stale_mark_count===stale&&c.fresh_mark_count===positions-absent-stale&&c.active_missing_fx_currency_count===missingFx,"Coverage counts mismatch.");
 const total=rows.some(r=>r.nav===null)?null:rows.reduce((s,r)=>add(s,r.nav!),frac(0n));
 const complete=fields(b.complete_portfolio,["nav_complete","nav_base_minor","cash_base_minor","position_base_minor","nonbase_currency_value_fraction","currency_value_hhi"]);
 need(complete.nav_complete===(total!==null),"Whole NAV completeness mismatch.");rExact(complete.nav_base_minor,total);
 if(total){
  need(total.n>0n,"Positive basket expected.");
  const weights=rows.map(r=>div(r.nav!,total));rows.forEach((r,i)=>rExact(r.weight,weights[i]));
  const cash=rows.reduce((s,r)=>r.active?add(s,mul(r.cash,div(r.nav!,add(r.cash,r.pos!)))):s,frac(0n));
  rExact(complete.cash_base_minor,cash);const position=rational(complete.position_base_minor)!;need(eq(add(cash,position),total),"Cash and position sum mismatch.");
  const foreign=rows.reduce((s,r)=>r.code!==base?add(s,r.nav!):s,frac(0n));
  rExact(complete.nonbase_currency_value_fraction,div(foreign,total));
  rExact(complete.currency_value_hhi,weights.reduce((s,w)=>add(s,mul(w,w)),frac(0n)));
 }else{
  for(const name of ["cash_base_minor","position_base_minor","nonbase_currency_value_fraction","currency_value_hhi"])need(complete[name]===null,"Incomplete whole-portfolio values must be null.");
  need(rows.every(r=>r.weight===null),"Incomplete weights must be null.");
 }
 exact(b.limitations,{timing:"User-asserted clocks only; stale/future quotations are not carried forward.",
  data_rights_and_authenticity:"Externally supplied currency metadata, balances, prices, FX and rights not verified.",
  incomplete_nav:"Any active missing or stale mark or missing FX path blocks whole-portfolio NAV and all weights.",
  fx:"Fresh direct or reciprocal rate preferred, otherwise only declared fresh fixed-anchor cross; no arbitrage claim.",
  concentration:"Currency denomination weights and HHI, not economic FX exposure, VaR or investment risk prediction.",
  scope:"One fixed-basket mark snapshot; no attribution, flows, leverage, fees, trades, or investment advice.",
  privacy:"Aggregate-only output can still be financially sensitive; keep receipt local unless deliberately shared."});
 return {reported_unit:"fixed_basket_snapshot" as const,reported_units:1,paired_support_count:null,status:total?"complete_snapshot_arithmetic" as const:"whole_nav_withheld" as const};
}
async function admit(bytes:Uint8Array,kind:DeskKind,expectedPin:string,pinOrigin:DeskEvidence["pinOrigin"]):Promise<DeskEvidence>{
 need(DESK_KINDS.includes(kind),"Select a supported receipt family.");pin(expectedPin);
 const max=kind==="strategy"?64*1024:DESK_MAX_BYTES;
 if(!(bytes instanceof Uint8Array)||!bytes.length||bytes.length>max)fail("Receipt file outside family byte bound.");
 const copy=new Uint8Array(bytes),fileSha=await sha256(copy);need(fileSha===expectedPin,"Supplied file SHA-256 does not match.");
 const frame={kind,fileSha,pinOrigin,body_and_frame_checked:true as const,source_recomputed:false as const};
 if(kind==="paper"){
  need(expectedPin===PAPER_PIN,"Only the pinned M1080 paper fixture is admitted.");
  const r=await verifyPaperReceipt(copy);
  return {...frame,reported_unit:"paper_events",reported_units:r.receipt.summary.observations,paired_support_count:null,status:"pinned_offline_halted_fixture"};
 }
 const {value}=checkedJson(copy),e=fields(value,["schema","encoding","body","content_sha256"]);
 exact(e.schema,ENVELOPES[kind]);exact(e.encoding,"sorted_keys_ecmascript_json_utf8");
 const internal=pin(e.content_sha256);need(await sha256(new TextEncoder().encode(deskCanonical(e.body)))===internal,"Body SHA-256 mismatch.");
 const facts=kind==="strategy"?strategy(e.body):kind==="forecast"?forecast(e.body):portfolio(e.body);
 return {...frame,...facts};
}
export const admitDeskReceipt=(bytes:Uint8Array,kind:DeskKind,expectedPin:string)=>admit(bytes,kind,expectedPin,"user_supplied_pin_matches");
export function appendDeskReceipt(items:DeskEvidence[],row:DeskEvidence):DeskEvidence[]{
 need(items.length<DESK_MAX_ITEMS,"Evidence Desk contains at most five receipts.");
 need(!items.some(x=>x.fileSha===row.fileSha),"Duplicate receipt file.");
 return [...items,row];
}
export async function demoDeskReceipts():Promise<DeskEvidence[]>{
 const s=await validateExternalCsv(new TextEncoder().encode(DEMO_CSV),{basis:"gross",calendar:"business_daily"});
 const f=await validateForecastCsv(demoForecastBytes(),DEMO_FORECAST_DECLARATION);
 need(f.input.sha256===DEMO_FORECAST_PIN,"Generated forecast fixture digest mismatch.");
 const p=await validatePortfolioJson(demoPortfolioBytes());need(p.input.sha256===PORTFOLIO_DEMO_PIN,"Generated portfolio fixture digest mismatch.");
 const enc=new TextEncoder(),sources:[DeskKind,Uint8Array][]=[
  ["strategy",enc.encode(await browserReceipt(s))],["forecast",enc.encode(await forecastBrowserReceipt(f))],
  ["portfolio",enc.encode(await portfolioBrowserReceipt(p))],["paper",demoPaperBytes()]
 ];
 const rows:DeskEvidence[]=[];
 for(const [kind,bytes] of sources)rows.push(await admit(bytes,kind,kind==="paper"?PAPER_PIN:await sha256(bytes),"generated_demo_pin_matches"));
 return rows;
}
export function deskSummary(items:DeskEvidence[]){
 need(Array.isArray(items)&&items.length<=DESK_MAX_ITEMS,"Summary exceeds item bound.");
 const hashes=new Set<string>();
 for(const r of items){
  need(DESK_KINDS.includes(r.kind)&&!hashes.has(pin(r.fileSha)),"Invalid or duplicate summary item.");hashes.add(r.fileSha);
  literal(r.pinOrigin,["user_supplied_pin_matches","generated_demo_pin_matches"]);
  need(r.body_and_frame_checked===true&&r.source_recomputed===false,"Invalid summary evidence status.");
  const n=integer(r.reported_units,1,4096);
  if(r.kind==="strategy")need(r.reported_unit==="paired_return_observations"&&n>=2&&r.paired_support_count===n&&r.status==="descriptive_paired_returns","Strategy summary mismatch.");
  else if(r.kind==="forecast"){const k=integer(r.paired_support_count,0,n);need(r.reported_unit==="issued_forecast_rows"&&r.status===(k?"paired_forecast_support":"no_paired_forecast_support"),"Forecast summary mismatch.");}
  else if(r.kind==="portfolio")need(r.reported_unit==="fixed_basket_snapshot"&&n===1&&r.paired_support_count===null&&["complete_snapshot_arithmetic","whole_nav_withheld"].includes(r.status),"Portfolio summary mismatch.");
  else need(r.reported_unit==="paper_events"&&n===18&&r.paired_support_count===null&&r.fileSha===PAPER_PIN&&r.status==="pinned_offline_halted_fixture","Paper summary mismatch.");
 }
 return {
  schema:"quantai-private-browser-evidence-desk-v1",scope:"Aggregate browser receipt identity and limited structural reconciliation; no source replay.",
  items:items.map((r,i)=>({ordinal:i+1,kind:r.kind,pin_status:r.pinOrigin,reported_unit:r.reported_unit,
   reported_units:r.reported_units,paired_support_count:r.paired_support_count,status:r.status,body_and_frame_checked:true,source_recomputed:false})),
  receipt_counts:{strategy:items.filter(x=>x.kind==="strategy").length,forecast:items.filter(x=>x.kind==="forecast").length,
   portfolio:items.filter(x=>x.kind==="portfolio").length,paper:items.filter(x=>x.kind==="paper").length},
  missing_kinds:DESK_KINDS.filter(k=>!items.some(r=>r.kind===k)),sources_recomputed:0,
  unknown:["data_provenance_and_licence","actual_source_computation_and_accuracy","actual_information_availability","market_marks_and_execution_quality","model_selection_and_prospective_skill","security_and_regulatory_eligibility"],
  limitations:["Different observation units are not pooled or ranked.","A matching declared file pin and body commitment do not establish truth or a genuine independently supplied pin.","Consistently forged aggregates re-sealed under a new pin may pass; source replay is absent.","Generated demo pins are computed locally from synthetic examples; not independent attestation.","Not native dossier evidence or commercial clearance."],
  authorization:{commercial_release:false,data_redistribution:false,model_performance:false,valuation:false,actual_orders:false,security_clearance:false}
 };
}
export type DeskSummary=ReturnType<typeof deskSummary>;
export async function deskSummaryReceipt(items:DeskEvidence[]){
 const body=deskSummary(items);return deskCanonical({schema:"quantai-private-browser-evidence-desk-envelope-v1",encoding:"sorted_keys_ecmascript_json_utf8",
 body,content_sha256:await sha256(new TextEncoder().encode(deskCanonical(body)))})+"\n";
}
