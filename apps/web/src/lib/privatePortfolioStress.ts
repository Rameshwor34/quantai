/** Exact local fixed-basket stress. Native decoded receipt parity; separate browser manifest. */
import {sha256} from "./externalStrategyValidation";
import {deskCanonical} from "./privateEvidenceDesk";
import {validatePortfolioJson,strictPortfolioJson,demoPortfolioBytes,PORTFOLIO_DEMO_PIN,PORTFOLIO_MAX_BYTES,type Rational} from "./privatePortfolioIntake";
export const STRESS_MAX_BYTES=256*1024,STRESS_MAX_RECEIPT_BYTES=1024*1024;
export const STRESS_DEMO_PIN="61d003f4ee3c35a261361835149d4a1c444dd93beaf3d49dd4c01b2212a7175e";
const DEMO="ewogICJzY2hlbWEiOiAicXVhbnRhaS1wcml2YXRlLXBvcnRmb2xpby1zdHJlc3MtdjEiLAogICJtb2RlIjogImh5cG90aGV0aWNhbC1maXhlZC1iYXNrZXQtc3RyZXNzIiwKICAiYmFzZV9jdXJyZW5jeSI6ICJVU0QiLAogICJzaG9ja191bml0cyI6ICJwZXJjZW50YWdlX29mX3JlZmVyZW5jZSIsCiAgImZ4X2RpcmVjdGlvbiI6ICJiYXNlX21ham9yX3Blcl9sb2NhbF9tYWpvciIsCiAgInVubGlzdGVkX3Nob2NrcyI6ICJ6ZXJvX3BlcmNlbnQiLAogICJsb2NhbF9vdmVybGF5IjogIm11bHRpcGxpY2F0aXZlX2N1cnJlbmN5X3RoZW5faW5zdHJ1bWVudCIsCiAgInNjZW5hcmlvcyI6IFsKICAgIHsKICAgICAgInNjZW5hcmlvX2lkIjogMSwKICAgICAgImN1cnJlbmN5X3ByaWNlX3Nob2NrcyI6IFtdLAogICAgICAiaW5zdHJ1bWVudF9wcmljZV9zaG9ja3MiOiBbXSwKICAgICAgImZ4X3Nob2NrcyI6IFtdCiAgICB9LAogICAgewogICAgICAic2NlbmFyaW9faWQiOiAyLAogICAgICAiY3VycmVuY3lfcHJpY2Vfc2hvY2tzIjogWwogICAgICAgIHsKICAgICAgICAgICJjdXJyZW5jeSI6ICJFVVIiLAogICAgICAgICAgInBlcmNlbnQiOiAiLTEwIgogICAgICAgIH0KICAgICAgXSwKICAgICAgImluc3RydW1lbnRfcHJpY2Vfc2hvY2tzIjogWwogICAgICAgIHsKICAgICAgICAgICJpbnN0cnVtZW50IjogIlNZTi1FVSIsCiAgICAgICAgICAicGVyY2VudCI6ICIyMCIKICAgICAgICB9LAogICAgICAgIHsKICAgICAgICAgICJpbnN0cnVtZW50IjogIlNZTi1HQiIsCiAgICAgICAgICAicGVyY2VudCI6ICItMjUiCiAgICAgICAgfQogICAgICBdLAogICAgICAiZnhfc2hvY2tzIjogWwogICAgICAgIHsKICAgICAgICAgICJjdXJyZW5jeSI6ICJFVVIiLAogICAgICAgICAgInBlcmNlbnQiOiAiLTUiCiAgICAgICAgfSwKICAgICAgICB7CiAgICAgICAgICAiY3VycmVuY3kiOiAiSlBZIiwKICAgICAgICAgICJwZXJjZW50IjogIjEwIgogICAgICAgIH0KICAgICAgXQogICAgfSwKICAgIHsKICAgICAgInNjZW5hcmlvX2lkIjogMywKICAgICAgImN1cnJlbmN5X3ByaWNlX3Nob2NrcyI6IFsKICAgICAgICB7CiAgICAgICAgICAiY3VycmVuY3kiOiAiSlBZIiwKICAgICAgICAgICJwZXJjZW50IjogIi0xNSIKICAgICAgICB9LAogICAgICAgIHsKICAgICAgICAgICJjdXJyZW5jeSI6ICJHQlAiLAogICAgICAgICAgInBlcmNlbnQiOiAiNTAwIgogICAgICAgIH0KICAgICAgXSwKICAgICAgImluc3RydW1lbnRfcHJpY2Vfc2hvY2tzIjogW10sCiAgICAgICJmeF9zaG9ja3MiOiBbCiAgICAgICAgewogICAgICAgICAgImN1cnJlbmN5IjogIkpQWSIsCiAgICAgICAgICAicGVyY2VudCI6ICItNTAiCiAgICAgICAgfQogICAgICBdCiAgICB9CiAgXQp9DQo=";
export const demoStressBytes=()=>({portfolio:demoPortfolioBytes(),scenario:Uint8Array.from(atob(DEMO),c=>c.charCodeAt(0))});
type F={n:bigint;d:bigint};
function need(ok:unknown,m:string):asserts ok{if(!ok)throw Error(m);}
function frac(n:bigint,d=1n):F{need(d!==0n,"Zero divisor.");if(d<0n){n=-n;d=-d;}let a=n<0n?-n:n,b=d;while(b){const r=a%b;a=b;b=r;}return {n:n/a,d:d/a};}
const zero=()=>frac(0n),one=()=>frac(1n),add=(a:F,b:F)=>frac(a.n*b.d+b.n*a.d,a.d*b.d),sub=(a:F,b:F)=>add(a,frac(-b.n,b.d)),mul=(a:F,b:F)=>frac(a.n*b.n,a.d*b.d),div=(a:F,b:F)=>frac(a.n*b.d,a.d*b.n),eq=(a:F,b:F)=>a.n===b.n&&a.d===b.d;
const rat=(f:F|null):Rational|null=>f?{numerator:String(f.n),denominator:String(f.d)}:null;
const unrat=(r:Rational|null):F=>{need(r,"Unavailable amount.");return frac(BigInt(r.numerator),BigInt(r.denominator));};
function decimal(s:string):F{const [w,p=""]=s.split(".");return frac(BigInt(w.replace("-","")+p)*(w.startsWith("-")?-1n:1n),10n**BigInt(p.length));}
function fields(v:unknown,keys:string[]):Record<string,unknown>{need(v&&typeof v==="object"&&!Array.isArray(v),"Expected scenario object.");const o=v as Record<string,unknown>;need(Object.keys(o).length===keys.length&&keys.every(k=>Object.prototype.hasOwnProperty.call(o,k)),"Unexpected scenario fields.");return o;}
function array(v:unknown,max:number,min=0):unknown[]{need(Array.isArray(v)&&v.length<=max&&v.length>=min,"Scenario array outside bounds.");return v;}
function shock(v:unknown):F{need(typeof v==="string"&&/^-?(?:0|[1-9][0-9]{0,2})(?:\.[0-9]{1,6})?$/.exec(v)?.[0]===v,"Shock requires bounded plain percent text.");const f=decimal(v);need(f.n>-100n*f.d&&f.n<=500n*f.d,"Shock outside (-100, 500] percent.");return add(one(),div(f,frac(100n)));}
function axis(v:unknown,key:string,allowed:Set<string>,max:number){const out=new Map<string,F>();for(const x of array(v,max)){const o=fields(x,[key,"percent"]),id=o[key];need(typeof id==="string"&&allowed.has(id)&&!out.has(id),"Unknown, inactive or duplicate shock key.");out.set(id,shock(o.percent));}return out;}
export const AMOUNTS=["baseline_cash_base_minor","baseline_position_base_minor","baseline_nav_base_minor","stressed_cash_base_minor","stressed_position_base_minor","stressed_nav_base_minor","cash_change_base_minor","position_change_base_minor","currency_price_effect_base_minor","instrument_price_overlay_effect_base_minor","cash_fx_effect_base_minor","opening_position_fx_effect_base_minor","price_fx_interaction_base_minor","total_change_base_minor","reconciliation_residual_base_minor"] as const;
type Amount=typeof AMOUNTS[number];
const mapAmounts=(a:(Rational|null)[])=>Object.fromEntries(AMOUNTS.map((k,i)=>[k,a[i]])) as Record<Amount,Rational|null>;
const declarations={shock_units:"percentage_of_reference",fx_direction:"base_major_per_local_major",local_overlay:"multiplicative_currency_then_instrument",unlisted_shocks:"zero_percent"};
type RawPosition={instrument:string;currency:string;quantity_units:string;units_per_lot:string;quote_basis:string;mark:{price_major:string}|null};
type RawPortfolio={positions:RawPosition[]};
function exactParts(c:F,p:F,price:F,overlay:F,factor:F,fx:F){
 const c0=mul(c,factor),p0=mul(p,factor),c1=mul(c0,fx),p1=mul(mul(overlay,factor),fx);
 const currency=mul(sub(price,p),factor),inst=mul(sub(overlay,price),factor),cashFx=mul(c0,sub(fx,one())),posFx=mul(p0,sub(fx,one())),interaction=mul(mul(sub(overlay,p),factor),sub(fx,one())),delta=sub(add(c1,p1),add(c0,p0));
 const residual=[currency,inst,cashFx,posFx,interaction].reduce(sub,delta);
 need(residual.n===0n&&eq(sub(c1,c0),cashFx)&&eq(sub(p1,p0),[currency,inst,posFx,interaction].reduce(add,zero())),"Stress decomposition failed.");
 return [c0,p0,add(c0,p0),c1,p1,add(c1,p1),sub(c1,c0),sub(p1,p0),currency,inst,cashFx,posFx,interaction,delta,residual];
}
export type StressPin={mode:"local_computed"}|{mode:"supplied";portfolio:string;scenario:string};
export async function validatePrivateStress(portfolio:Uint8Array,scenario:Uint8Array,pin:StressPin){
 need(portfolio instanceof Uint8Array&&portfolio.length>0&&portfolio.length<=PORTFOLIO_MAX_BYTES&&scenario instanceof Uint8Array&&scenario.length>0&&scenario.length<=STRESS_MAX_BYTES,"Source files outside byte limits.");
 need(pin?.mode==="local_computed"||pin?.mode==="supplied"&&/^[0-9a-f]{64}$/.test(pin.portfolio)&&/^[0-9a-f]{64}$/.test(pin.scenario),"Explicit local or supplied lowercase SHA-256 pins required.");
 const pb=new Uint8Array(portfolio),sb=new Uint8Array(scenario);
 try{
 const ps=await sha256(pb),ss=await sha256(sb);need(ps!==ss,"Portfolio and scenario input bytes must differ.");
 if(pin.mode==="supplied")need(ps===pin.portfolio&&ss===pin.scenario,"One or both supplied source pins do not match.");
 const v=await validatePortfolioJson(pb),raw=strictPortfolioJson(pb) as RawPortfolio;
 const base=v.declarations.base_currency,baseDigits=v.currency_exposures.find(r=>r.currency===base)!.minor_digits;
 const positionCurrencies=new Set(raw.positions.map(r=>r.currency)),symbols=new Set(raw.positions.map(r=>r.instrument)),activeFx=new Set(v.currency_exposures.filter(r=>r.active&&r.currency!==base).map(r=>r.currency));
 const spec=fields(strictPortfolioJson(sb),["schema","mode","base_currency",...Object.keys(declarations),"scenarios"]);
 need(spec.schema==="quantai-private-portfolio-stress-v1"&&spec.mode==="hypothetical-fixed-basket-stress"&&spec.base_currency===base&&Object.entries(declarations).every(([k,x])=>spec[k]===x),"Explicit compatible scenario declarations required.");
 const scenarios=array(spec.scenarios,16,1).map((x,index)=>{
  const o=fields(x,["scenario_id","currency_price_shocks","instrument_price_shocks","fx_shocks"]);
  need(o.scenario_id===index+1,"Scenario IDs must be consecutive integers starting at one.");
  return {id:index+1,local:axis(o.currency_price_shocks,"currency",positionCurrencies,16),inst:axis(o.instrument_price_shocks,"instrument",symbols,64),fx:axis(o.fx_shocks,"currency",activeFx,16)};
 });
 const complete=v.complete_portfolio.nav_complete,total=complete?unrat(v.complete_portfolio.nav_base_minor):null;
 const rows=scenarios.map(s=>{
 const agg=AMOUNTS.map(zero);let predecessor=zero(),overlayWithFx=zero();
 const currency_contributions=v.currency_exposures.map(r=>{
  const positions=raw.positions.filter(p=>p.currency===r.currency),local=s.local.get(r.currency)||one(),fx=s.fx.get(r.currency)||one();
  const info={currency:r.currency,active:r.active,currency_price_multiplier:rat(local)!,fx_conversion_multiplier:rat(fx)!,instrument_overlay_count:positions.filter(p=>s.inst.has(p.instrument)).length};
  if(!complete)return {...info,...mapAmounts(AMOUNTS.map(()=>null))};
  let parts=AMOUNTS.map(zero);
  if(r.active){
   const cash=unrat(r.cash_local_minor),position=unrat(r.position_local_minor),factor=div(unrat(r.native_currency_nav_base_minor),add(cash,position));
   const amounts=positions.map(p=>{need(p.mark,"Complete basket missing mark.");const price=decimal(p.mark.price_major),qty=decimal(p.quantity_units),lot=decimal(p.units_per_lot);
    const amount=mul(mul(price,p.quote_basis==="major_per_unit"?qty:div(qty,lot)),frac(10n**BigInt(r.minor_digits)));need(amount.d===1n,"Instrument local amount not exact.");return {symbol:p.instrument,amount};});
   need(eq(amounts.map(a=>a.amount).reduce(add,zero()),position),"Instrument amount reconciliation failed.");
   const pCurrency=mul(position,local),pOverlay=mul(amounts.map(a=>mul(a.amount,s.inst.get(a.symbol)||one())).reduce(add,zero()),local);
   parts=exactParts(cash,position,pCurrency,pOverlay,factor,fx);
   const pred=mul(mul(add(cash,pCurrency),factor),fx),overlay=mul(mul(sub(pOverlay,pCurrency),factor),fx);
   need(eq(sub(parts[5],pred),overlay),"Currency predecessor and instrument overlay disagree.");
   predecessor=add(predecessor,pred);overlayWithFx=add(overlayWithFx,overlay);
  }
  parts.forEach((p,i)=>agg[i]=add(agg[i],p));
  return {...info,...mapAmounts(parts.map(rat))};
 });
 if(complete)need(total&&eq(agg[2],total)&&eq(agg[5],add(predecessor,overlayWithFx))&&agg[5].n>0n&&agg[14].n===0n,"Whole stress reconciliation failed.");
 return {scenario_id:s.id,complete,status:complete?"exact_hypothetical_sensitivity" as const:"withheld_incomplete_baseline" as const,currency_price_shock_count:s.local.size,instrument_price_shock_count:s.inst.size,fx_shock_count:s.fx.size,native_currency_only_reconciled:complete,total_change_fraction_of_baseline_nav:complete?rat(div(agg[13],total!)):null,...mapAmounts(complete?agg.map(rat):AMOUNTS.map(()=>null)),currency_contributions};
 });
 const body={schema:"quantai-private-portfolio-stress-receipt-v1",scope:"private_hypothetical_fixed_basket_sensitivity_only",inputs:{portfolio:{bytes:pb.length,sha256:ps},scenarios:{bytes:sb.length,sha256:ss}},
 baseline:{valuation_at:v.declarations.valuation_at,base_currency:base,base_minor_digits:baseDigits,nav_complete:complete,nav_base_minor:v.complete_portfolio.nav_base_minor,position_count:v.coverage.position_count,active_currency_count:v.coverage.active_currency_count,absent_mark_count:v.coverage.absent_mark_count,stale_mark_count:v.coverage.stale_mark_count,stale_fx_quote_count:v.coverage.stale_fx_quote_count,active_missing_fx_currency_count:v.coverage.active_missing_fx_currency_count},
 scenario_declarations:declarations,scenarios:rows,limitations:{
 shock_scope:"Stipulated shocks to local marked positions and resolved base conversion rates, not calibrated probability or market forecast.",
 overlay:"Currency price multiplier applies first, then individual instrument overlay including their local product.",
 fx:"FX shock multiplies base major per local major on both cash and positions; existing routes not reselected.",
 completeness:"Any missing or stale active mark or missing FX path blocks all scenario monetary amounts, including unaffected currencies.",
 price:"Positive hypothetical prices and FX only; no liquidation proceeds, borrowing, margin, realized P&L or trade instruction.",
 privacy:"No raw instrument or holding rows exported. Aggregated financial amounts may still be sensitive.",
 provenance:"User-asserted holdings, marks, clocks, currency metadata, rights and scenario parameters not independently authenticated."}};
 const receipt={...body,content_sha256:await sha256(new TextEncoder().encode(deskCanonical(body)))};
 need(new TextEncoder().encode(deskCanonical(receipt)+"\n").length<=STRESS_MAX_RECEIPT_BYTES,"Stress aggregate exceeds receipt byte bound.");
 return {receipt,pinStatus:pin.mode==="supplied"?"supplied_pins_match" as const:"locally_computed_pins" as const};
 }finally{pb.fill(0);sb.fill(0);}
}
export const runStressDemo=()=>{const {portfolio,scenario}=demoStressBytes();return validatePrivateStress(portfolio,scenario,{mode:"supplied",portfolio:PORTFOLIO_DEMO_PIN,scenario:STRESS_DEMO_PIN});};
export type StressResult=Awaited<ReturnType<typeof validatePrivateStress>>;
export function redactedStressSummary(r:StressResult,origin:"generated_demo"|"local_files"){
 const b=r.receipt.baseline;return {schema:"quantai-private-browser-portfolio-stress-summary-v1",origin,scope:"hypothetical fixed-basket arithmetic only",pin_status:r.pinStatus,baseline:{nav_complete:b.nav_complete,position_count:b.position_count,active_currency_count:b.active_currency_count,absent_mark_count:b.absent_mark_count,stale_mark_count:b.stale_mark_count,stale_fx_quote_count:b.stale_fx_quote_count,active_missing_fx_currency_count:b.active_missing_fx_currency_count},
 scenarios:r.receipt.scenarios.map(x=>({ordinal:x.scenario_id,status:x.status,complete:x.complete,currency_price_shock_count:x.currency_price_shock_count,instrument_price_shock_count:x.instrument_price_shock_count,fx_shock_count:x.fx_shock_count,exact_reconciled:x.native_currency_only_reconciled})),
 authorization:{financial_recommendation:false,valuation_certification:false,commercial_release:false,actual_orders:false,data_redistribution:false,market_forecast:false},limitations:["No currency or instrument identifiers, dates, quantities, source hashes, monetary amounts, returns or shock magnitudes exported.","Supplied matching source pins establish byte identity, not data authenticity or independent provenance.","Generated example pins are bundled, not independent attestation.","Browser arithmetic reconciles a currency-only predecessor locally; native verification is separate.","No forecast, liquidation, probabilistic risk, or execution claim."]};
}
export async function redactedStressReceipt(r:StressResult,origin:"generated_demo"|"local_files"){
 const body=redactedStressSummary(r,origin);return deskCanonical({schema:"quantai-private-browser-portfolio-stress-envelope-v1",encoding:"sorted_keys_ecmascript_json_utf8",body,content_sha256:await sha256(new TextEncoder().encode(deskCanonical(body)))})+"\n";
}
