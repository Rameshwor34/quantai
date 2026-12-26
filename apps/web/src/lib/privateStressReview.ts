/** Source-free native receipt semantic review; no original-source replay. */
import {sha256} from "./externalStrategyValidation";
import {deskCanonical,admitDeskReceipt} from "./privateEvidenceDesk";
import {validatePortfolioJson,demoPortfolioBytes} from "./privatePortfolioIntake";
import {AMOUNTS,demoStressBytes,runStressDemo} from "./privatePortfolioStress";
export const REVIEW_PORTFOLIO_CAP=128*1024-512,REVIEW_STRESS_CAP=1024*1024;
export const SOURCE_CLASSES=["synthetic-fixture","conditional-review","research-only","access-blocked","customer-rights-required","unverified","unknown-source"] as const;
export type SourceClass=typeof SOURCE_CLASSES[number];
export const DIRECTION_FIELDS=["currency_price_effect_base_minor","instrument_price_overlay_effect_base_minor","cash_fx_effect_base_minor","opening_position_fx_effect_base_minor","price_fx_interaction_base_minor","total_change_base_minor"] as const;
const SCENARIO_DECLARATIONS={shock_units:"percentage_of_reference",fx_direction:"base_major_per_local_major",local_overlay:"multiplicative_currency_then_instrument",unlisted_shocks:"zero_percent"};
const STRESS_LIMITS={shock_scope:"Stipulated shocks to local marked positions and resolved base conversion rates, not calibrated probability or market forecast.",overlay:"Currency price multiplier applies first, then individual instrument overlay including their local product.",fx:"FX shock multiplies base major per local major on both cash and positions; existing routes not reselected.",completeness:"Any missing or stale active mark or missing FX path blocks all scenario monetary amounts, including unaffected currencies.",price:"Positive hypothetical prices and FX only; no liquidation proceeds, borrowing, margin, realized P&L or trade instruction.",privacy:"No raw instrument or holding rows exported. Aggregated financial amounts may still be sensitive.",provenance:"User-asserted holdings, marks, clocks, currency metadata, rights and scenario parameters not independently authenticated."};
const LIMITATIONS=["Receipt identity and visible aggregate identities do not authenticate holdings, prices, FX, clocks, or shock parameters.","Aggregate-only review bounds the instrument overlay and checks currency arithmetic; it cannot reconstruct instrument-level shocks.","Original-source mode recomputes supplied bytes exactly, not independently observed prices or customer risk.","Attribution directions are redacted deterministic scenario effects, not instructions, probabilities, forecasts, liquidation or realized P&L.","Declared source classes are self-reported routing labels, not checked commercial rights or actual lineage.","A native receipt does not independently authenticate the producer, execution environment or its version history.","No commercial, valuation, risk, security, redistribution, or actual order clearance is granted.","Counts, directions and digest commitments may still be sensitive; the HTML omits the commitments."];
const AUTHORIZATION={commercial_release:false,source_rights:false,data_redistribution:false,valuation_certification:false,stress_probability_or_risk_certification:false,liquidation_or_performance_claim:false,security_clearance:false,actual_orders:false};
const PORTFOLIO_SCHEMA="quantai-private-portfolio-valuation-v1",STRESS_SCHEMA="quantai-private-portfolio-stress-receipt-v1";
const enc=(s:string)=>new TextEncoder().encode(s),pin=/^[0-9a-f]{64}$/;
type O=Record<string,unknown>;
function need(x:unknown,m:string):asserts x{if(!x)throw Error(m);}
function fields(x:unknown,k:readonly string[]):O{need(x&&typeof x==="object"&&!Array.isArray(x),"Expected native aggregate object.");const o=x as O;need(Object.keys(o).length===k.length&&k.every(z=>Object.prototype.hasOwnProperty.call(o,z)),"Unexpected or missing receipt field.");return o;}
function integer(x:unknown,lo:number,hi:number):number{need(typeof x==="number"&&Number.isSafeInteger(x)&&x>=lo&&x<=hi,"Bounded integer required.");return x;}
function flag(x:unknown):boolean{need(typeof x==="boolean","Explicit boolean status required.");return x;}
function exact(x:unknown,y:unknown,m="Native declarations or aggregate identity mismatch."){need(deskCanonical(x)===deskCanonical(y),m);}
function hashText(x:unknown):string{need(typeof x==="string"&&x.length===64&&pin.test(x),"Expected lowercase SHA-256.");return x;}
function identity(x:unknown,cap:number){const o=fields(x,["bytes","sha256"]);return {bytes:integer(o.bytes,1,cap),sha256:hashText(o.sha256)};}
async function frame(raw:Uint8Array,expected:string,cap:number,keys:string[]){
 need(raw instanceof Uint8Array&&raw.length>0&&raw.length<=cap,"Native receipt outside browser byte bound.");
 need(await sha256(raw)===hashText(expected),"Supplied receipt SHA-256 does not match.");
 for(const b of raw)need(b===10||b>=32&&b<=126,"Native canonical ASCII receipt required.");
 const text=new TextDecoder("utf-8",{fatal:true}).decode(raw);let value:unknown;
 try{value=JSON.parse(text);}catch{throw Error("Malformed native JSON.");}
 const stack:[unknown,number][]=[[value,0]];let count=0;
 while(stack.length){const [v,d]=stack.pop()!;need(++count<=22000&&d<=16,"Receipt structural bounds exceeded.");if(typeof v==="string")need(v.length<=4096,"Receipt string bound exceeded.");if(typeof v==="number")need(Number.isSafeInteger(v),"Only exact integer JSON tokens and rational strings admitted.");if(v&&typeof v==="object")for(const x of Object.values(v))stack.push([x,d+1]);}
 const obj=fields(value,[...keys,"content_sha256"]);need(deskCanonical(obj)+"\n"===text,"Native canonical or duplicate-key frame mismatch.");
 const internal=hashText(obj.content_sha256),body=Object.fromEntries(Object.entries(obj).filter(([k])=>k!=="content_sha256"));
 need(await sha256(enc(deskCanonical(body)))===internal,"Native receipt content digest mismatch.");return {body,internal};
}
type F={n:bigint;d:bigint};
function frac(n:bigint,d=1n):F{need(d!==0n,"Zero divisor.");if(d<0n){n=-n;d=-d;}let a=n<0n?-n:n,b=d;while(b){const r=a%b;a=b;b=r;}return {n:n/a,d:d/a};}
const zero=()=>frac(0n),one=()=>frac(1n),add=(a:F,b:F)=>frac(a.n*b.d+b.n*a.d,a.d*b.d),sub=(a:F,b:F)=>add(a,frac(-b.n,b.d)),mul=(a:F,b:F)=>frac(a.n*b.n,a.d*b.d),div=(a:F,b:F)=>frac(a.n*b.d,a.d*b.n),eq=(a:F,b:F)=>a.n===b.n&&a.d===b.d;
function rational(x:unknown,positive=false):F{const o=fields(x,["numerator","denominator"]),n=o.numerator,d=o.denominator;need(typeof n==="string"&&typeof d==="string"&&/^(?:0|-?[1-9][0-9]{0,2047})$/.exec(n)?.[0]===n&&/^[1-9][0-9]{0,2047}$/.exec(d)?.[0]===d,"Invalid canonical rational.");const f=frac(BigInt(n),BigInt(d));need(String(f.n)===n&&String(f.d)===d&&(!positive||f.n>=0n),"Unreduced or out-of-domain rational.");return f;}
function multiplier(x:unknown){const f=rational(x,true);need(f.n>0n&&f.n<=6n*f.d&&(f.n*100000000n)%f.d===0n,"Multiplier outside positive 1e-8 grid.");return f;}
function direction(x:F|null){return x===null?"withheld":x.n>0n?"increase":x.n<0n?"decrease":"zero";}
function expectedParts(c:F,p:F,l:F,fx:F,overlay:F,count:number){
 const currency=mul(p,sub(l,one())),price=mul(p,l),after=add(price,overlay);
 need(count>0||overlay.n===0n,"Overlay effect without declared overlay count.");
 need(price.n===0n?after.n===0n:after.n*price.d*100000000n>=price.n*after.d&&after.n*price.d<=price.n*after.d*6n,"Aggregate overlay outside possible domain.");
 const c1=mul(c,fx),p1=mul(after,fx),cashFx=mul(c,sub(fx,one())),posFx=mul(p,sub(fx,one())),interaction=mul(add(currency,overlay),sub(fx,one())),delta=sub(add(c1,p1),add(c,p)),residual=[currency,overlay,cashFx,posFx,interaction].reduce(sub,delta);
 need(residual.n===0n,"Visible exact decomposition mismatch.");
 return [c,p,add(c,p),c1,p1,add(c1,p1),sub(c1,c),sub(p1,p),currency,overlay,cashFx,posFx,interaction,delta,residual];
}
export async function reviewPinnedStress(portfolio:Uint8Array,stress:Uint8Array,options:{portfolioPin:string;stressPin:string;portfolioClass:SourceClass;scenarioClass:SourceClass}){
 need(SOURCE_CLASSES.includes(options.portfolioClass)&&SOURCE_CLASSES.includes(options.scenarioClass),"Declare both conservative source classes.");
 need(portfolio instanceof Uint8Array&&stress instanceof Uint8Array&&portfolio.length<=REVIEW_PORTFOLIO_CAP&&stress.length<=REVIEW_STRESS_CAP,"Browser receipt byte bounds exceeded.");
 const p=new Uint8Array(portfolio),s=new Uint8Array(stress);
 try{
 const vf=await frame(p,options.portfolioPin,REVIEW_PORTFOLIO_CAP,["schema","scope","input","declarations","coverage","complete_portfolio","currency_exposures","limitations"]);
 const sf=await frame(s,options.stressPin,REVIEW_STRESS_CAP,["schema","scope","inputs","baseline","scenario_declarations","scenarios","limitations"]);
 const valuation=vf.body,stressBody=sf.body;
 // Reuse the existing stricter browser aggregate-only portfolio reconciliation.
 // A native canonical frame is validated above before constructing the temporary browser frame.
 const framed=enc(deskCanonical({schema:"quantai-private-portfolio-browser-envelope-v1",encoding:"sorted_keys_ecmascript_json_utf8",body:valuation,content_sha256:vf.internal})+"\n");
 await admitDeskReceipt(framed,"portfolio",await sha256(framed));
 const decl=valuation.declarations as O,cov=valuation.coverage as O,total=valuation.complete_portfolio as O,base=decl.base_currency;
 const complete=flag(total.nav_complete),vs=valuation.currency_exposures as O[];
 const values=vs.map(r=>{
 const cash=rational(r.cash_local_minor,true),pos=r.position_local_minor===null?null:rational(r.position_local_minor,true),nav=r.native_currency_nav_base_minor===null?null:rational(r.native_currency_nav_base_minor,true),n=integer(r.position_count,0,64);
 need((pos===null||(pos.n>0n)===(n>0))&&(nav===null||(nav.n>0n)===r.active),"Baseline activity mismatch.");
 if(nav===null)return {r,c:null,p:null};
 if(r.active){need(pos,"Resolved value missing position amount.");const factor=div(nav,add(cash,pos));if(r.currency===base)need(eq(factor,one()),"Base identity conversion mismatch.");return {r,c:mul(cash,factor),p:mul(pos,factor)};}
 return {r,c:zero(),p:zero()};
 });
 need(stressBody.schema===STRESS_SCHEMA&&stressBody.scope==="private_hypothetical_fixed_basket_sensitivity_only","Native stress schema or scope mismatch.");
 exact(stressBody.scenario_declarations,SCENARIO_DECLARATIONS);exact(stressBody.limitations,STRESS_LIMITS);
 const sources=fields(stressBody.inputs,["portfolio","scenarios"]),pIdentity=identity(sources.portfolio,512*1024),sIdentity=identity(sources.scenarios,256*1024);exact(pIdentity,identity(valuation.input,512*1024),"Original portfolio source identities differ.");
 const coverageNames=["position_count","active_currency_count","absent_mark_count","stale_mark_count","stale_fx_quote_count","active_missing_fx_currency_count"];
 const b=fields(stressBody.baseline,["valuation_at","base_currency","base_minor_digits","nav_complete","nav_base_minor",...coverageNames]);
 need(b.valuation_at===decl.valuation_at&&b.base_currency===base&&flag(b.nav_complete)===complete&&b.base_minor_digits===vs.find(r=>r.currency===base)?.minor_digits,"Stress baseline declaration mismatch.");
 exact(b.nav_base_minor,total.nav_base_minor,"Baseline NAV mismatch.");for(const k of coverageNames)need(integer(b[k],0,4096)===cov[k],"Stress baseline counts differ.");
 const cases=stressBody.scenarios;need(Array.isArray(cases)&&cases.length>=1&&cases.length<=16,"Scenario count outside bounds.");
 const reviews=cases.map((x,index)=>{
 const a=fields(x,["scenario_id","complete","status","currency_price_shock_count","instrument_price_shock_count","fx_shock_count","native_currency_only_reconciled","total_change_fraction_of_baseline_nav","currency_contributions",...AMOUNTS]);
 need(integer(a.scenario_id,1,16)===index+1&&flag(a.complete)===complete&&flag(a.native_currency_only_reconciled)===complete&&a.status===(complete?"exact_hypothetical_sensitivity":"withheld_incomplete_baseline"),"Scenario order or completeness claim mismatch.");
 const localCount=integer(a.currency_price_shock_count,0,vs.filter(r=>Number(r.position_count)>0).length),overlayCount=integer(a.instrument_price_shock_count,0,vs.reduce((n,r)=>n+Number(r.position_count),0)),fxCount=integer(a.fx_shock_count,0,vs.filter(r=>r.active&&r.currency!==base).length);
 const rows=a.currency_contributions;need(Array.isArray(rows)&&rows.length===values.length,"Scenario currency coverage mismatch.");
 const sums=AMOUNTS.map(zero);let al=0,af=0,ao=0;
 rows.forEach((v,i)=>{
  const r=fields(v,["currency","active","currency_price_multiplier","fx_conversion_multiplier","instrument_overlay_count",...AMOUNTS]),baseline=values[i],local=multiplier(r.currency_price_multiplier),fx=multiplier(r.fx_conversion_multiplier),count=integer(r.instrument_overlay_count,0,Number(baseline.r.position_count));
  need(r.currency===baseline.r.currency&&flag(r.active)===baseline.r.active,"Currency identity/activity differs.");
  need((Number(baseline.r.position_count)>0||eq(local,one()))&&((r.active&&r.currency!==base)||eq(fx,one())),"Shock on ineligible currency axis.");
  al+=Number(!eq(local,one()));af+=Number(!eq(fx,one()));ao+=count;
  if(!complete){need(AMOUNTS.every(k=>r[k]===null),"Incomplete baseline leaked currency amount.");return;}
  need(baseline.c&&baseline.p,"Complete baseline missing amount.");
  const actual=AMOUNTS.map(k=>rational(r[k])),expected=expectedParts(baseline.c,baseline.p,local,fx,rational(r.instrument_price_overlay_effect_base_minor),count);
  need(actual.every((v,j)=>eq(v,expected[j])),"Scenario currency exact decomposition mismatch.");expected.forEach((v,j)=>sums[j]=add(sums[j],v));
 });
 need(al<=localCount&&af<=fxCount&&ao===overlayCount,"Scenario aggregate shock counts infeasible.");
 if(!complete)need(a.total_change_fraction_of_baseline_nav===null&&AMOUNTS.every(k=>a[k]===null),"Incomplete baseline leaked whole scenario amount.");
 else{need(AMOUNTS.every((k,j)=>eq(rational(a[k]),sums[j]))&&sums[2].n>0n&&sums[5].n>0n,"Scenario aggregate totals/positive NAV mismatch.");need(eq(rational(a.total_change_fraction_of_baseline_nav),div(sums[13],sums[2])),"Scenario change fraction mismatch.");}
 return {ordinal:index+1,status:complete?"complete_descriptive_sensitivity":"incomplete_withheld",aggregate_identity_reviewed:complete,currency_price_shock_count:localCount,instrument_price_overlay_count:overlayCount,fx_shock_count:fxCount,attribution_directions:Object.fromEntries(DIRECTION_FIELDS.map(k=>[k,direction(complete?sums[AMOUNTS.indexOf(k)]:null)]))};
 });
 const body={schema:"quantai-private-stress-review-v1",scope:"redacted_private_stress_evidence_review_only",mode:"aggregate_only_summary_review",declared_lineage:{portfolio:{...pIdentity,declared_source_class:options.portfolioClass},scenarios:{...sIdentity,declared_source_class:options.scenarioClass},actual_source_rights_verified:false},
 receipt_commitments:{portfolio:{schema:PORTFOLIO_SCHEMA,file_sha256:options.portfolioPin,content_sha256:vf.internal,bytes:p.length},stress:{schema:STRESS_SCHEMA,file_sha256:options.stressPin,content_sha256:sf.internal,bytes:s.length}},
 baseline:{status:complete?"complete_descriptive":"incomplete_withheld",...Object.fromEntries(["currency_count","active_currency_count","position_count","absent_mark_count","stale_mark_count","active_missing_fx_currency_count"].map(k=>[k,integer(cov[k],0,4096)]))},
 scenario_count:reviews.length,scenario_reviews:reviews,authorization:AUTHORIZATION,limitations:LIMITATIONS};
 const result={...body,review_content_sha256:await sha256(enc(deskCanonical(body)))};need(enc(deskCanonical(result)+"\n").length<=128*1024,"Review output too large.");return result;
 }finally{p.fill(0);s.fill(0);}
}
export type ReviewResult=Awaited<ReturnType<typeof reviewPinnedStress>>;
export const REVIEW_DEMO_PORTFOLIO_PIN="7d094b7576590983b9bb37201a18d7506d8ffe602476254b2ee6a641a724a942",REVIEW_DEMO_STRESS_PIN="01ac6ca9f6e6026f58280805c2bc543954878646455474625c4b51ffc585c02f";
export async function demoNativePair(){
 const body=await validatePortfolioJson(demoPortfolioBytes()),portfolio=enc(deskCanonical({...body,content_sha256:await sha256(enc(deskCanonical(body)))})+"\n");
 const stress=enc(deskCanonical((await runStressDemo()).receipt)+"\n");need(await sha256(portfolio)===REVIEW_DEMO_PORTFOLIO_PIN&&await sha256(stress)===REVIEW_DEMO_STRESS_PIN,"Generated pair does not match independently computed native fixture pins.");return {portfolio,stress};
}
export async function demoReview(){const {portfolio,stress}=await demoNativePair();return reviewPinnedStress(portfolio,stress,{portfolioPin:REVIEW_DEMO_PORTFOLIO_PIN,stressPin:REVIEW_DEMO_STRESS_PIN,portfolioClass:"synthetic-fixture",scenarioClass:"synthetic-fixture"});}
export const nativeReviewJson=(r:ReviewResult)=>deskCanonical(r)+"\n";
