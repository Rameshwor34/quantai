/** Exact native integer JSON and rational TIC prior-context review. */
import {sha256} from "./externalStrategyValidation";
import {deskCanonical} from "./privateEvidenceDesk";
export const PRIOR_MAX=256*1024;
export const PRIOR_WINDOWS=[["2023-02","2024-12",23],["2025-01","2026-10",22]] as const;
export const PRIOR_CODES={"99996":"Grand Total","99990":"Of Which: Foreign Official","99991":"Of Which: Foreign Non-Official","42609":"Japan","41408":"China, Mainland","13005":"United Kingdom","29998":"Canada"} as const;
export const LAGS=["1","2","3"] as const;
export const STATES=["below|negative","below|flat","below|positive","equal|negative","equal|flat","equal|positive","above|negative","above|flat","above|positive"] as const;
export const COMPONENTS=["stock_change","net_sales","price_valuation","other_residual"] as const;
type Code=keyof typeof PRIOR_CODES;type Lag=typeof LAGS[number];type State=typeof STATES[number];type Component=typeof COMPONENTS[number];type O=Record<string,unknown>;type Rat=[bigint,bigint];
export type Fraction=[string,string];
function need(x:unknown,m:string):asserts x{if(!x)throw Error(m);}
function obj(x:unknown):O{need(x&&typeof x==="object"&&!Array.isArray(x),"Native object required.");return x as O;}
function fields(x:unknown,keys:readonly string[]){const o=obj(x);need(Object.keys(o).length===keys.length&&keys.every(k=>Object.prototype.hasOwnProperty.call(o,k)),"Unexpected native fields.");return o;}
export function exactCanonical(x:unknown):string{
 if(typeof x==="bigint")return x.toString();if(Array.isArray(x))return "["+x.map(exactCanonical).join(",")+"]";if(x&&typeof x==="object")return "{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+exactCanonical((x as O)[k])).join(",")+"}";return JSON.stringify(x);
}
function eq(a:unknown,b:unknown){need(exactCanonical(a)===exactCanonical(b),"Native protocol or arithmetic mismatch.");}
/** Translate only unquoted integer tokens to BigInt. Canonical reserialization rejects collisions, duplicate keys, escapes, -0 and non-integer JSON. */
export function parseExact(t:string):unknown{
 const tokens=t.match(/"(?:[^"\\]|\\.)*"|-?(?:0|[1-9][0-9]*)|true|false|null|[{}\[\]:,]/g);need(tokens&&tokens.join("")===t,"Noncanonical native integer JSON.");
 const wrapped=tokens.map(s=>/^-?[0-9]+$/.test(s)?(need(s.length<=256,"Native integer exceeds bound."),JSON.stringify("~N"+s)):s).join("");
 const value=JSON.parse(wrapped,(_k,v)=>typeof v==="string"&&/^~N-?[0-9]+$/.test(v)?BigInt(v.slice(2)):v);eq(exactCanonical(value),t);return value;
}
function count(x:unknown,lo=0,hi=22){need(typeof x==="bigint"&&x>=BigInt(lo)&&x<=BigInt(hi),"Invalid exact count.");return Number(x);}
const abs=(x:bigint)=>x<0n?-x:x;
function gcd(a:bigint,b:bigint):bigint{a=abs(a);while(b){const t=a%b;a=b;b=t;}return a;}
function reduced(a:bigint,b:bigint):Rat{const d=gcd(a,b);return [a/d,b/d];}
function add(a:Rat,b:Rat):Rat{return reduced(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);}
function times(a:Rat,n:number):Rat{return reduced(a[0]*BigInt(n),a[1]);}
function absRat(a:Rat):Rat{return [abs(a[0]),a[1]];}
function cmp(a:Rat,b:Rat){return a[0]*b[1]-b[0]*a[1];}
function frac(x:unknown):Rat{need(Array.isArray(x)&&x.length===2&&typeof x[0]==="bigint"&&typeof x[1]==="bigint"&&x[1]>0n,"Exact native rational required.");const a=x as Rat;need(gcd(a[0],a[1])===1n&&abs(a[0])<=4000000000000000n*a[1],"Nonreduced or out-of-domain rational.");return a;}
const encode=(a:Rat):Fraction=>[a[0].toString(),a[1].toString()];
type Stats={n:number;mean:Record<Component,Fraction>|null;median:Record<Component,Fraction>|null;meanAbs:Record<Component,Fraction>|null};
type RawStats={n:number;mean:Record<Component,Rat>|null;median:Record<Component,Rat>|null;meanAbs:Record<Component,Rat>|null};
function summary(x:unknown,n:number):RawStats{
 const o=fields(x,["n","mean_ppm","median_ppm","mean_abs_ppm"]);eq(o.n,BigInt(n));if(!n){eq(o.mean_ppm,null);eq(o.median_ppm,null);eq(o.mean_abs_ppm,null);return {n,mean:null,median:null,meanAbs:null};}
 const record=(x:unknown)=>{const o=fields(x,COMPONENTS);return Object.fromEntries(COMPONENTS.map(k=>[k,frac(o[k])])) as Record<Component,Rat>;};
 const mean=record(o.mean_ppm),median=record(o.median_ppm),meanAbs=record(o.mean_abs_ppm);
 eq(mean.stock_change,add(add(mean.net_sales,mean.price_valuation),mean.other_residual));
 for(const k of COMPONENTS){need(cmp(absRat(mean[k]),meanAbs[k])<=0n&&cmp(absRat(median[k]),times(meanAbs[k],n))<=0n,"Mean absolute or median bound inconsistent.");if(n===1){eq(mean[k],median[k]);eq(absRat(mean[k]),meanAbs[k]);}if(n===2)eq(mean[k],median[k]);}
 return {n,mean,median,meanAbs};
}
function convert(x:RawStats):Stats{const f=(o:Record<Component,Rat>|null)=>o?Object.fromEntries(COMPONENTS.map(k=>[k,encode(o[k])])) as Record<Component,Fraction>:null;return {n:x.n,mean:f(x.mean),median:f(x.median),meanAbs:f(x.meanAbs)};}
function win(x:unknown,i:number){
 const o=fields(x,["start","end","native_months","eligible_adjacent_outcomes","common_all_lag_outcomes","unclassified_by_lag","context_label_transitions_vs_primary","unpartitioned_common","fixed_partitions","historical_capture_only_admissible"]),[start,end,n]=PRIOR_WINDOWS[i];eq(o.start,start);eq(o.end,end);eq(o.native_months,BigInt(n));eq(o.historical_capture_only_admissible,0n);
 const eligible=count(o.eligible_adjacent_outcomes,0,n-1),common=count(o.common_all_lag_outcomes,0,eligible);
 const uc=fields(o.unclassified_by_lag,LAGS),unclassified=Object.fromEntries(LAGS.map(k=>[k,count(uc[k],0,eligible-common)])) as Record<Lag,number>;need(common>=Math.max(0,eligible-Object.values(unclassified).reduce((a,b)=>a+b,0)),"Common support outside all-lag intersection bounds.");
 const tr=fields(o.context_label_transitions_vs_primary,LAGS),transitions=Object.fromEntries(LAGS.map(k=>[k,count(tr[k],0,common)])) as Record<Lag,number>;eq(transitions["2"],0);
 const baseline=summary(o.unpartitioned_common,common),p=fields(o.fixed_partitions,LAGS),groups={} as Record<Lag,Record<State,Stats>>,counts={} as Record<Lag,Record<State,number>>;
 for(const lag of LAGS){const q=fields(p[lag],STATES),stats={} as Record<State,RawStats>;counts[lag]={} as Record<State,number>;groups[lag]={} as Record<State,Stats>;let total=0;
  for(const k of STATES){const s=fields(q[k],["descriptive_support_at_least_six","n","mean_ppm","median_ppm","mean_abs_ppm"]),sn=count(s.n,0,common);eq(s.descriptive_support_at_least_six,sn>=6);const {descriptive_support_at_least_six:_,...body}=s;const z=summary(body,sn);stats[k]=z;counts[lag][k]=sn;groups[lag][k]=convert(z);total+=sn;}
  eq(total,common);if(common){for(const k of COMPONENTS)for(const key of ["mean","meanAbs"] as const){const sum=STATES.reduce((a,s)=>stats[s].n?add(a,times(stats[s][key]![k],stats[s].n)):a,[0n,1n] as Rat);eq(sum,times(baseline[key]![k],common));}}
 }
 for(const lag of LAGS){const a=counts[lag],b=counts["2"];const lo=common-STATES.reduce((z,k)=>z+Math.min(a[k],b[k]),0),hi=common-STATES.reduce((z,k)=>z+Math.max(0,a[k]+b[k]-common),0);need(transitions[lag]>=lo&&transitions[lag]<=hi,"Reported label migrations outside marginal bounds.");}
 return {start,end,n,eligible,common,unclassified,transitions,baseline:convert(baseline),groups,counts};
}
export async function reviewPrior(raw:Uint8Array,pin:string){
 need(raw.length>0&&raw.length<=PRIOR_MAX&&/^[0-9a-f]{64}$/.test(pin),"Bounded native aggregate and separately supplied lowercase SHA-256 required.");need(await sha256(raw)===pin,"Independent file pin mismatch.");const t=new TextDecoder("utf-8",{fatal:true}).decode(raw);need(/^[\x20-\x7e]+\n$/.test(t),"Canonical ASCII JSON required.");
 const o=fields(parseExact(t.slice(0,-1)),[...Object.keys(PRIOR_FIXED),"panels","aggregate_sha256"]);eq(exactCanonical(o)+"\n",t);const {aggregate_sha256,...content}=o;need(await sha256(new TextEncoder().encode(exactCanonical(content)))===aggregate_sha256,"Native aggregate digest mismatch.");for(const k of Object.keys(PRIOR_FIXED))eq(o[k],PRIOR_FIXED[k as keyof typeof PRIOR_FIXED]);
 const s=fields(o.panels,Object.keys(PRIOR_CODES)),panels=Object.fromEntries(Object.entries(PRIOR_CODES).map(([code,name])=>{const x=fields(s[code],["name","windows"]);eq(x.name,name);need(Array.isArray(x.windows)&&x.windows.length===2,"Exactly two fixed windows required.");return [code,x.windows.map(win)];})) as Record<Code,ReturnType<typeof win>[]>;
 for(let i=0;i<2;i++){const full=Object.values(panels).map(p=>p[i]).filter(w=>w.common===w.n-1);for(const w of full.slice(1)){eq(w.counts,full[0].counts);eq(w.transitions,full[0].transitions);}}
 return {panels};
}
export type PriorReview=Awaited<ReturnType<typeof reviewPrior>>;
export async function priorExport(r:PriorReview){const o={schema:"quantai-browser-tic-prior-redacted-v1",source_free_review:true,commercial_clearance:false,historical_as_issued:false,forecast:false,causality:false,panels:Object.values(r.panels).map(ws=>ws.map(w=>({months:w.n,eligible:w.eligible,common:w.common,unclassified:w.unclassified,transitions:w.transitions,state_counts:LAGS.map(k=>STATES.map(s=>w.counts[k][s])),capture_only_admissible:0})))};return deskCanonical({...o,browser_sha256:await sha256(new TextEncoder().encode(deskCanonical(o)))})+"\n";}
export function approximate(x:Fraction|null|undefined){if(!x)return "Unavailable";const a=BigInt(x[0]),b=BigInt(x[1]),v=(10n*abs(a)*2n+b)/(2n*b);return (a<0n?"−":"")+(v/10n).toString()+"."+(v%10n).toString();}
export function sign(x:Fraction|null|undefined){return !x?"Unavailable":BigInt(x[0])<0n?"Negative":BigInt(x[0])>0n?"Positive":"Zero";}

export const PRIOR_FIXED=parseExact("{\"claims\":{\"actual_orders\":false,\"causality\":false,\"commercial_clearance\":false,\"forecast\":false,\"historical_as_issued\":false,\"investment_signal\":false,\"out_of_sample\":false,\"raw_rows_exported\":false},\"classification\":\"retrospective descriptive partition of previously examined revised sources\",\"method\":{\"admission\":\"minimum 15 observed native days each month; H10 numeric at least 75% native labels; no missing months, interpolation or forward filling\",\"availability\":\"strictly prior observation-month labels but all files captured in December2026 and subject to revisions; not historical first-release or as-issued data\",\"benchmark\":\"unpartitioned same-support unconditional descriptive summary, not a forecast\",\"classification\":\"H10 feature-month mean compared to prior 12 monthly means' median (excluding feature month); monthly mean US 10y minus 2y par-yield sign; ties separate\",\"fixed_trailing_months\":12,\"outcome\":\"exact millionths of prior TIC total holdings; separate total stock delta, reported total net sales, long price valuation, and unexplained other residual; not a return\",\"primary_lag_completed_months\":2,\"rights\":\"local public official source research only; conditional downstream rights; no raw redistribution\",\"sensitivity_lag_months\":[1,2,3],\"support\":\"all lag groups use common eligible outcomes; support under six flagged, no significance or optimal lag selection\",\"windows\":\"post-SLT change fixed Feb2023-Dec2024, Jan2025-Oct2026; adjacent outcome does not cross window\"},\"pins\":{\"H10\":\"04f93700f0b2334640ca0e6e2435c83946fe5dbf4bd24133eac62c143335c5ba\",\"H10_payload\":\"6f835d500ec8d7a08d01c4f4b5a2ae71354c8d15f3eebbacd8106ebbec3abc66\",\"TIC\":\"75223cb93ff98c81987fbf0b31dce48a755fbbc37b4c6e17c7cf6559898bf3a8\",\"TIC_payload\":\"1da91a86315d09d9624b88c33c415d963d3b005b1b7bf9f0d202f1f307aa50f9\",\"Treasury_archive\":\"39ca936b8d770d1bdefed7210dd300e523f09d72c69f9ca3a7b1234cb82a2cd3\",\"Treasury_current\":\"e067919c22fef33da8c699cfb90d45bb6fc00fe14912e4e97430e8c18a603a3d\"},\"schema\":\"quantai-tic-prior-context-v1\"}") as {claims:Record<string,boolean>;classification:string;method:Record<string,unknown>;pins:Record<string,string>;schema:string};
