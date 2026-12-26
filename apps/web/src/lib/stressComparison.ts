/** Exact local stress scenario comparison, not an export or market model. */
import type {Rational} from "./privatePortfolioIntake";
import {AMOUNTS,type StressResult} from "./privatePortfolioStress";
export const COMPARISON_EFFECTS=["currency_price_effect_base_minor","instrument_price_overlay_effect_base_minor","cash_fx_effect_base_minor","opening_position_fx_effect_base_minor","price_fx_interaction_base_minor"] as const;
export const COMPARISON_LABELS=["Currency price","Instrument overlay","Cash FX","Opening position FX","Price × FX interaction"] as const;
type F={n:bigint;d:bigint};
function need(x:unknown,m:string):asserts x{if(!x)throw Error(m);}
const abs=(x:bigint)=>x<0n?-x:x;
function gcd(a:bigint,b:bigint):bigint{a=abs(a);while(b){const t=a%b;a=b;b=t;}return a;}
function reduce(n:bigint,d:bigint):F{need(d>0n,"Positive denominator required.");const g=gcd(n,d);return {n:n/g,d:d/g};}
function read(x:Rational|null):F{need(x&&typeof x.numerator==="string"&&typeof x.denominator==="string"&&x.numerator.length<=1024&&x.denominator.length<=1024&&/^(?:0|-?[1-9]\d*)$/.test(x.numerator)&&/^[1-9]\d*$/.test(x.denominator),"Exact rational required.");const n=BigInt(x.numerator),d=BigInt(x.denominator);need(gcd(n,d)===1n,"Exact reduced rational required.");return {n,d};}
const add=(a:F,b:F)=>reduce(a.n*b.d+b.n*a.d,a.d*b.d),sub=(a:F,b:F)=>add(a,{n:-b.n,d:b.d}),eq=(a:F,b:F)=>a.n===b.n&&a.d===b.d,cmp=(a:F,b:F)=>a.n*b.d-b.n*a.d;
const zero=()=>({n:0n,d:1n}),encode=(a:F):Rational=>({numerator:String(a.n),denominator:String(a.d)});
const sign=(a:F)=>a.n<0n?"Decrease":a.n>0n?"Increase":"No change";
const count=(x:unknown)=>Number.isSafeInteger(x)&&typeof x==="number"&&x>=0;
type Row={id:number;nav:Rational|null;delta:Rational|null;fraction:Rational|null;direction:"Decrease"|"Increase"|"No change"|"Withheld";width:number};
const reasons=(b:StressResult["receipt"]["baseline"])=>[
 {label:"Missing active marks",n:b.absent_mark_count,remedy:"Supply actual timestamped marks for affected held positions; never fabricate a zero mark."},
 {label:"Stale active marks",n:b.stale_mark_count,remedy:"Reconcile quote age with the declared valuation instant and obtain authorized fresh marks."},
 {label:"Active currencies without fresh FX path",n:b.active_missing_fx_currency_count,remedy:"Supply an admissible fresh direct/reciprocal or declared anchor path; do not invent conversion rates."},
 {label:"Stale FX quotations (diagnostic)",n:b.stale_fx_quote_count,remedy:"Stale quote counts do not necessarily block a complete direct or anchor route."}];
export function stressComparison(r:StressResult){
 const b=r.receipt.baseline,s=r.receipt.scenarios;need(Array.isArray(s)&&s.length>=1&&s.length<=16&&s.every((x,i)=>x.scenario_id===i+1),"Invalid scenario sequence.");
 const blockers=reasons(b);need(blockers.every(x=>count(x.n)),"Invalid support count.");
 if(!b.nav_complete){
  need(b.nav_base_minor===null&&s.every(x=>!x.complete&&x.status==="withheld_incomplete_baseline"&&x.total_change_fraction_of_baseline_nav===null&&AMOUNTS.every(k=>x[k]===null)),"Incomplete baseline monetary outputs must be withheld.");
  const rows:Row[]=s.map(x=>({id:x.scenario_id,nav:null,delta:null,fraction:null,direction:"Withheld",width:0}));
  return {complete:false as const,rows,blockers};
 }
 const base=read(b.nav_base_minor);need(base.n>0n,"Complete baseline NAV must be positive.");need(b.absent_mark_count===0&&b.stale_mark_count===0&&b.active_missing_fx_currency_count===0,"Complete baseline has blocking evidence gap.");
 const amounts=s.map(x=>{need(x.complete&&x.status==="exact_hypothetical_sensitivity","Partial scenario cannot be promoted.");const nav=read(x.stressed_nav_base_minor),delta=read(x.total_change_base_minor),fraction=read(x.total_change_fraction_of_baseline_nav),effects=COMPARISON_EFFECTS.map(k=>read(x[k]));need(eq(read(x.baseline_nav_base_minor),base)&&eq(sub(nav,base),delta)&&eq(effects.reduce(add,zero()),delta)&&read(x.reconciliation_residual_base_minor).n===0n&&eq(reduce(delta.n*base.d,delta.d*base.n),fraction),"Scenario comparison does not reconcile.");return {nav,delta,fraction,effects};});
 const max=amounts.reduce((a,x)=>cmp(a,{n:abs(x.delta.n),d:x.delta.d})>=0n?a:{n:abs(x.delta.n),d:x.delta.d},zero());
 const rows:Row[]=amounts.map((x,i)=>({id:i+1,nav:encode(x.nav),delta:encode(x.delta),fraction:encode(x.fraction),direction:sign(x.delta),width:max.n===0n?0:Number(5000n*abs(x.delta.n)*max.d/(x.delta.d*max.n))/100}));
 return {complete:true as const,rows,blockers,amounts};
}
export function compareScenarios(r:StressResult,reference:number,comparison:number){
 const all=stressComparison(r);
 need(Number.isInteger(reference)&&Number.isInteger(comparison)&&reference>=1&&comparison>=1&&reference<=all.rows.length&&comparison<=all.rows.length,"Choose two valid scenario IDs.");
 if(!all.complete)return null;
 const a=all.amounts[reference-1],b=all.amounts[comparison-1],delta=sub(b.nav,a.nav),effects=b.effects.map((x,i)=>sub(x,a.effects[i])),fraction=sub(b.fraction,a.fraction);need(eq(effects.reduce(add,zero()),delta),"Pairwise difference must reconcile to five components.");
 return {delta:encode(delta),fraction:encode(fraction),direction:sign(delta),effects:effects.map(encode)};
}
export function percentRational(x:Rational|null){if(!x)return "Withheld";const f=read(x),v=(abs(f.n)*10000n*2n+f.d)/(2n*f.d);return (f.n<0n?"−":"")+(v/100n).toString()+"."+(v%100n).toString().padStart(2,"0")+"%";}
