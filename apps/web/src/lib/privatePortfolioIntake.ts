/** Private fixed-basket portfolio intake: exact rational arithmetic, no market access. */
import { sha256 } from "./externalStrategyValidation";
export const PORTFOLIO_MAX_BYTES=512*1024;
export const PORTFOLIO_DEMO_PIN="1675960737a2cc37f5d5556fdd892c676381e7e8c9d78bffc23495c35eea00d7";
const EMBEDDED="ewogICJzY2hlbWEiOiAicXVhbnRhaS1wcml2YXRlLXBvcnRmb2xpby1pbnRha2UtdjEiLAogICJtb2RlIjogIm9mZmxpbmUtdmFsdWF0aW9uIiwKICAiaG9sZGluZ19iYXNpcyI6ICJmaXhlZF9sb25nX29ubHlfbm9fbGlhYmlsaXRpZXMiLAogICJiYXNlX2N1cnJlbmN5IjogIlVTRCIsCiAgImFuY2hvcl9jdXJyZW5jeSI6ICJFVVIiLAogICJ2YWx1YXRpb25fYXQiOiAiMjAyNi0wMS0wMlQxNjozMDowMFoiLAogICJob2xkaW5nc19hdCI6ICIyMDI2LTAxLTAyVDE2OjMwOjAwWiIsCiAgIm1heF9tYXJrX2FnZV9zZWNvbmRzIjogMzYwMCwKICAibWF4X2Z4X2FnZV9zZWNvbmRzIjogMzYwMCwKICAiY3VycmVuY2llcyI6IFsKICAgIHsKICAgICAgImNvZGUiOiAiVVNEIiwKICAgICAgIm1pbm9yX2RpZ2l0cyI6IDIKICAgIH0sCiAgICB7CiAgICAgICJjb2RlIjogIkVVUiIsCiAgICAgICJtaW5vcl9kaWdpdHMiOiAyCiAgICB9LAogICAgewogICAgICAiY29kZSI6ICJKUFkiLAogICAgICAibWlub3JfZGlnaXRzIjogMAogICAgfSwKICAgIHsKICAgICAgImNvZGUiOiAiR0JQIiwKICAgICAgIm1pbm9yX2RpZ2l0cyI6IDIKICAgIH0sCiAgICB7CiAgICAgICJjb2RlIjogIkNBRCIsCiAgICAgICJtaW5vcl9kaWdpdHMiOiAyCiAgICB9CiAgXSwKICAiY2FzaCI6IFsKICAgIHsKICAgICAgImN1cnJlbmN5IjogIlVTRCIsCiAgICAgICJhbW91bnRfbWFqb3IiOiAiMTAwLjAwIgogICAgfSwKICAgIHsKICAgICAgImN1cnJlbmN5IjogIkVVUiIsCiAgICAgICJhbW91bnRfbWFqb3IiOiAiMjAuMDAiCiAgICB9LAogICAgewogICAgICAiY3VycmVuY3kiOiAiSlBZIiwKICAgICAgImFtb3VudF9tYWpvciI6ICIxMDAwIgogICAgfQogIF0sCiAgInBvc2l0aW9ucyI6IFsKICAgIHsKICAgICAgImluc3RydW1lbnQiOiAiU1lOLUVVIiwKICAgICAgImN1cnJlbmN5IjogIkVVUiIsCiAgICAgICJxdWFudGl0eV91bml0cyI6ICIxLjUiLAogICAgICAidW5pdHNfcGVyX2xvdCI6ICIwLjUiLAogICAgICAicXVvdGVfYmFzaXMiOiAibWFqb3JfcGVyX3VuaXQiLAogICAgICAibWFyayI6IHsKICAgICAgICAiY3VycmVuY3kiOiAiRVVSIiwKICAgICAgICAicHJpY2VfbWFqb3IiOiAiMTAuMDAiLAogICAgICAgICJwcmljZV9iYXNpcyI6ICJtYWpvcl9wZXJfdW5pdCIsCiAgICAgICAgImV2ZW50X2F0IjogIjIwMjYtMDEtMDJUMTY6MDA6MDBaIiwKICAgICAgICAib2JzZXJ2ZWRfYXQiOiAiMjAyNi0wMS0wMlQxNjoxNTowMFoiCiAgICAgIH0KICAgIH0sCiAgICB7CiAgICAgICJpbnN0cnVtZW50IjogIlNZTi1KUCIsCiAgICAgICJjdXJyZW5jeSI6ICJKUFkiLAogICAgICAicXVhbnRpdHlfdW5pdHMiOiAiMjAiLAogICAgICAidW5pdHNfcGVyX2xvdCI6ICIxIiwKICAgICAgInF1b3RlX2Jhc2lzIjogIm1ham9yX3Blcl91bml0IiwKICAgICAgIm1hcmsiOiB7CiAgICAgICAgImN1cnJlbmN5IjogIkpQWSIsCiAgICAgICAgInByaWNlX21ham9yIjogIjIwMCIsCiAgICAgICAgInByaWNlX2Jhc2lzIjogIm1ham9yX3Blcl91bml0IiwKICAgICAgICAiZXZlbnRfYXQiOiAiMjAyNi0wMS0wMlQxNjowMDowMFoiLAogICAgICAgICJvYnNlcnZlZF9hdCI6ICIyMDI2LTAxLTAyVDE2OjE1OjAwWiIKICAgICAgfQogICAgfSwKICAgIHsKICAgICAgImluc3RydW1lbnQiOiAiU1lOLUdCIiwKICAgICAgImN1cnJlbmN5IjogIkdCUCIsCiAgICAgICJxdWFudGl0eV91bml0cyI6ICIyIiwKICAgICAgInVuaXRzX3Blcl9sb3QiOiAiMSIsCiAgICAgICJxdW90ZV9iYXNpcyI6ICJtYWpvcl9wZXJfbG90IiwKICAgICAgIm1hcmsiOiB7CiAgICAgICAgImN1cnJlbmN5IjogIkdCUCIsCiAgICAgICAgInByaWNlX21ham9yIjogIjExLjAwIiwKICAgICAgICAicHJpY2VfYmFzaXMiOiAibWFqb3JfcGVyX2xvdCIsCiAgICAgICAgImV2ZW50X2F0IjogIjIwMjYtMDEtMDJUMTY6MDA6MDBaIiwKICAgICAgICAib2JzZXJ2ZWRfYXQiOiAiMjAyNi0wMS0wMlQxNjoxNTowMFoiCiAgICAgIH0KICAgIH0KICBdLAogICJmeF9xdW90ZXMiOiBbCiAgICB7CiAgICAgICJmcm9tX2N1cnJlbmN5IjogIkVVUiIsCiAgICAgICJ0b19jdXJyZW5jeSI6ICJVU0QiLAogICAgICAidG9fbWFqb3JfcGVyX2Zyb21fbWFqb3IiOiAiMS4yIiwKICAgICAgImV2ZW50X2F0IjogIjIwMjYtMDEtMDJUMTY6MDU6MDBaIiwKICAgICAgIm9ic2VydmVkX2F0IjogIjIwMjYtMDEtMDJUMTY6MjA6MDBaIgogICAgfSwKICAgIHsKICAgICAgImZyb21fY3VycmVuY3kiOiAiRVVSIiwKICAgICAgInRvX2N1cnJlbmN5IjogIkpQWSIsCiAgICAgICJ0b19tYWpvcl9wZXJfZnJvbV9tYWpvciI6ICIxNjAiLAogICAgICAiZXZlbnRfYXQiOiAiMjAyNi0wMS0wMlQxNjowNTowMFoiLAogICAgICAib2JzZXJ2ZWRfYXQiOiAiMjAyNi0wMS0wMlQxNjoyMDowMFoiCiAgICB9LAogICAgewogICAgICAiZnJvbV9jdXJyZW5jeSI6ICJVU0QiLAogICAgICAidG9fY3VycmVuY3kiOiAiR0JQIiwKICAgICAgInRvX21ham9yX3Blcl9mcm9tX21ham9yIjogIjAuOCIsCiAgICAgICJldmVudF9hdCI6ICIyMDI2LTAxLTAyVDE2OjA1OjAwWiIsCiAgICAgICJvYnNlcnZlZF9hdCI6ICIyMDI2LTAxLTAyVDE2OjIwOjAwWiIKICAgIH0KICBdCn0NCg==";
export const demoPortfolioBytes=()=>Uint8Array.from(atob(EMBEDDED),c=>c.charCodeAt(0));
const SCHEMA="quantai-private-portfolio-intake-v1",MODE="offline-valuation",BASIS="fixed_long_only_no_liabilities";
const MAX_MINOR=10n**12n,MAX_LOTS=10n**6n,MAX_RATIO=10n**9n;
function fail(m:string):never{throw Error(m);}
function insist(ok:boolean,m:string):void{if(!ok)fail(m);}

/** Strict JSON: reject decoded duplicate keys, non-integral numeric tokens, excessive nesting,
 * and unsafe integers before ordinary object admission. All valid monetary values are strings.
 */
export function strictPortfolioJson(bytes:Uint8Array):unknown{
 if(!(bytes instanceof Uint8Array)||bytes.length===0||bytes.length>PORTFOLIO_MAX_BYTES)
  fail("Portfolio input outside 512 KiB bounds.");
 if(bytes[0]===239&&bytes[1]===187&&bytes[2]===191)fail("UTF-8 BOM is not admitted.");
 const source=new TextDecoder("utf-8",{fatal:true}).decode(bytes);
 let i=0,nodes=0;
 function ws(){while(i<source.length&&/[ \t\r\n]/.test(source[i]))i++;}
 function string():string{
  if(source[i]!=='"')fail("Expected JSON string.");
  const start=i++;
  while(i<source.length){
   const c=source[i++];
   if(c==='"'){
    let result:unknown;try{result=JSON.parse(source.slice(start,i));}catch{fail("Malformed JSON string.");}
    if(typeof result!=="string")fail("Malformed JSON string.");
    return result;
   }
   if(c==="\\"){if(i>=source.length)fail("Malformed escape.");i++;}
  }
  return fail("Unterminated JSON string.");
 }
 function value(depth:number):unknown{
  if(depth>16||++nodes>10000)fail("JSON structure exceeds intake bound.");
  ws();const ch=source[i];
  if(ch==='"')return string();
  if(ch==="{"){
   i++;ws();const o=Object.create(null) as Record<string,unknown>;
   if(source[i]==="}"){i++;return o;}
   while(true){
    ws();const k=string();if(Object.prototype.hasOwnProperty.call(o,k))fail("Duplicate decoded JSON field.");
    ws();if(source[i++]!==":")fail("Expected JSON field delimiter.");
    o[k]=value(depth+1);ws();const d=source[i++];if(d==="}")return o;if(d!==",")fail("Malformed JSON object.");
   }
  }
  if(ch==="["){
   i++;ws();const a:unknown[]=[];
   if(source[i]==="]"){i++;return a;}
   while(true){a.push(value(depth+1));ws();const d=source[i++];if(d==="]")return a;if(d!==",")fail("Malformed JSON array.");}
  }
  for(const [literal,result] of [["true",true],["false",false],["null",null]] as const)
   if(source.startsWith(literal,i)){i+=literal.length;return result;}
  const token=source.slice(i).match(/^-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?/);
  if(token){
   const raw=token[0];i+=raw.length;
   if(/[.eE]/.test(raw))fail("JSON numeric fields require integer tokens; money uses strings.");
   const n=Number(raw);if(!Number.isSafeInteger(n))fail("Unsafe JSON integer.");
   return n===0?0:n;
  }
  return fail("Invalid JSON token.");
 }
 const result=value(0);ws();if(i!==source.length)fail("Trailing JSON content.");return result;
}
function fields(value:unknown,expected:readonly string[]):Record<string,unknown>{
 if(!value||typeof value!=="object"||Array.isArray(value))fail("Expected exact JSON object.");
 const row=value as Record<string,unknown>,keys=Object.keys(row);
 if(keys.length!==expected.length||expected.some(k=>!Object.prototype.hasOwnProperty.call(row,k)))fail("Unexpected or missing fields.");
 return row;
}
function array(v:unknown,max:number,min=0):unknown[]{
 if(!Array.isArray(v)||v.length<min||v.length>max)fail("Array size outside declared bound.");return v;
}
function integer(v:unknown,low:number,high:number):number{
 if(typeof v!=="number"||!Number.isSafeInteger(v)||v<low||v>high)fail("Invalid bounded integer.");return v;
}
function text(v:unknown,pattern:RegExp):string{
 if(typeof v!=="string"||pattern.exec(v)?.[0]!==v)fail("Invalid identifier or clock.");return v;
}
function clock(v:unknown):string{
 const s=text(v,/^(?:19|20|21)\d{2}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/),t=Date.parse(s);
 if(!Number.isFinite(t)||new Date(t).toISOString().replace(".000Z","Z")!==s)fail("Invalid canonical UTC second timestamp.");
 return s;
}
function age(at:string,event:string,observed:string):number{
 if(event>observed||observed>at)fail("Quote clocks contradict valuation as-of instant.");
 return (Date.parse(at)-Date.parse(event))/1000;
}
type Fraction={n:bigint;d:bigint};
export type Rational={numerator:string;denominator:string};
function gcd(a:bigint,b:bigint):bigint{a=a<0n?-a:a;b=b<0n?-b:b;while(b){const r=a%b;a=b;b=r;}return a||1n;}
function fraction(n:bigint,d=1n):Fraction{
 if(!d)fail("Zero rational denominator.");
 if(d<0n){n=-n;d=-d;}
 const g=gcd(n,d);return {n:n/g,d:d/g};
}
const zero=()=>fraction(0n),one=()=>fraction(1n);
const mul=(a:Fraction,b:Fraction)=>fraction(a.n*b.n,a.d*b.d);
const add=(a:Fraction,b:Fraction)=>fraction(a.n*b.d+b.n*a.d,a.d*b.d);
const sub=(a:Fraction,b:Fraction)=>add(a,fraction(-b.n,b.d));
const div=(a:Fraction,b:Fraction)=>fraction(a.n*b.d,a.d*b.n);
const eq=(a:Fraction,b:Fraction)=>a.n===b.n&&a.d===b.d;
const scale=(n:number)=>fraction(10n**BigInt(n));
function rational(v:Fraction|bigint|null):Rational|null{
 if(v===null)return null;
 const f=typeof v==="bigint"?fraction(v):v;
 return {numerator:f.n.toString(),denominator:f.d.toString()};
}
function decimal(v:unknown,positive:boolean):Fraction{
 const s=text(v,/^-?(?:0|[1-9][0-9]{0,17})(?:\.[0-9]{1,12})?$/);
 const [whole,part=""]=s.split("."),negative=whole.startsWith("-");
 const n=BigInt(whole.replace("-","")+part)*(negative?-1n:1n);
 if(n<0n||(positive&&n===0n))fail("Negative or zero amount outside admitted domain.");
 return fraction(n,10n**BigInt(part.length));
}
function exactInteger(v:Fraction,low:bigint,high:bigint):bigint{
 if(v.d!==1n||v.n<low||v.n>high)fail("Not exactly representable within declared minor-unit or lot bounds; rounding forbidden.");
 return v.n;
}
type Currency={code:string;digits:number};
type Position={code:string;lots:bigint;mark:bigint|null;status:"fresh"|"stale"|"absent"};
type Rate={from:string;to:string;rate:Fraction;fresh:boolean};
type Intake={at:string;base:string;anchor:string;markMax:number;fxMax:number;currencies:Currency[];cash:Map<string,bigint>;positions:Position[];rates:Rate[]};
function admit(bytes:Uint8Array):Intake{
 const x=fields(strictPortfolioJson(bytes),["schema","mode","holding_basis","base_currency","anchor_currency","valuation_at","holdings_at","max_mark_age_seconds","max_fx_age_seconds","currencies","cash","positions","fx_quotes"]);
 insist(x.schema===SCHEMA&&x.mode===MODE&&x.holding_basis===BASIS,"Explicit offline fixed-long-only declarations required.");
 const at=clock(x.valuation_at);insist(clock(x.holdings_at)===at,"Holdings and valuation clocks must match.");
 const markMax=integer(x.max_mark_age_seconds,1,31*86400),fxMax=integer(x.max_fx_age_seconds,1,31*86400);
 const currencies=array(x.currencies,16,2).map(v=>{
  const r=fields(v,["code","minor_digits"]);return {code:text(r.code,/^[A-Z]{3}$/),digits:integer(r.minor_digits,0,4)};
 });
 const known=new Map(currencies.map(c=>[c.code,c.digits]));
 insist(known.size===currencies.length,"Duplicate currency metadata.");
 function currency(v:unknown):string{
  if(typeof v!=="string"||!known.has(v))fail("Unknown or undeclared currency.");return v;
 }
 const base=currency(x.base_currency),anchor=currency(x.anchor_currency);insist(base!==anchor,"Distinct declared anchor required.");
 const cash=new Map<string,bigint>();
 for(const v of array(x.cash,16)){
  const r=fields(v,["currency","amount_major"]),code=currency(r.currency);
  insist(!cash.has(code),"Duplicate cash currency balance.");
  cash.set(code,exactInteger(mul(decimal(r.amount_major,false),scale(known.get(code)!)),0n,MAX_MINOR));
 }
 const seenSymbols=new Set<string>(),positions:Position[]=[];
 for(const v of array(x.positions,64)){
  const r=fields(v,["instrument","currency","quantity_units","units_per_lot","quote_basis","mark"]);
  const symbol=text(r.instrument,/^[A-Z][A-Z0-9_-]{0,31}$/),code=currency(r.currency);
  insist(!seenSymbols.has(symbol),"Duplicate instrument.");seenSymbols.add(symbol);
  const lot=decimal(r.units_per_lot,true),quantity=decimal(r.quantity_units,true),lots=exactInteger(div(quantity,lot),1n,MAX_LOTS);
  const basis=text(r.quote_basis,/^(?:major_per_unit|major_per_lot)$/);
  if(r.mark===null){positions.push({code,lots,mark:null,status:"absent"});continue;}
  const m=fields(r.mark,["currency","price_major","price_basis","event_at","observed_at"]);
  insist(m.currency===code&&m.price_basis===basis,"Mark currency or price basis conflicts with holding.");
  const p=decimal(m.price_major,true),major=basis==="major_per_unit"?mul(p,lot):p;
  const local=exactInteger(mul(major,scale(known.get(code)!)),1n,MAX_MINOR),elapsed=age(at,clock(m.event_at),clock(m.observed_at));
  positions.push({code,lots,mark:elapsed<=markMax?local:null,status:elapsed<=markMax?"fresh":"stale"});
 }
 insist(positions.length>0||Array.from(cash.values()).some(n=>n>0n),"Nonempty long-only basket required.");
 const rates:Rate[]=[],pairs=new Set<string>();
 for(const v of array(x.fx_quotes,120)){
  const r=fields(v,["from_currency","to_currency","to_major_per_from_major","event_at","observed_at"]);
  const from=currency(r.from_currency),to=currency(r.to_currency),key=[from,to].sort().join("/");
  insist(from!==to&&!pairs.has(key),"Duplicate, conflicting or same-currency FX quote.");pairs.add(key);
  const rate=decimal(r.to_major_per_from_major,true);
  insist(rate.n<=MAX_RATIO&&rate.d<=MAX_RATIO,"Reduced FX ratio outside 1e9 bound.");
  const elapsed=age(at,clock(r.event_at),clock(r.observed_at));
  rates.push({from,to,rate,fresh:elapsed<=fxMax});
 }
 return {at,base,anchor,markMax,fxMax,currencies,cash,positions,rates};
}
type Edge={rate:Fraction;reciprocal:boolean};
type Route="identity"|"direct"|"fixed-anchor"|"missing-or-stale"|"inactive-no-conversion-required";
type Conversion={rate:Fraction|null;route:Route;reciprocal:boolean;alternate:Fraction|null};
function convert(i:Intake,code:string,active:boolean):Conversion{
 if(!active)return {rate:null,route:"inactive-no-conversion-required",reciprocal:false,alternate:null};
 if(code===i.base)return {rate:one(),route:"identity",reciprocal:false,alternate:null};
 function edge(from:string,to:string):Edge|null{
  const r=i.rates.find(r=>r.fresh&&((r.from===from&&r.to===to)||(r.from===to&&r.to===from)));
  if(!r)return null;
  return r.from===from?{rate:r.rate,reciprocal:false}:{rate:div(one(),r.rate),reciprocal:true};
 }
 const direct=edge(code,i.base);
 const a=code!==i.anchor?edge(code,i.anchor):null,b=code!==i.anchor?edge(i.anchor,i.base):null;
 const cross=a&&b?mul(a.rate,b.rate):null;
 if(direct)return {rate:direct.rate,route:"direct",reciprocal:direct.reciprocal,alternate:cross};
 if(a&&b&&cross)return {rate:cross,route:"fixed-anchor",reciprocal:a.reciprocal||b.reciprocal,alternate:null};
 return {rate:null,route:"missing-or-stale",reciprocal:false,alternate:null};
}
export async function validatePortfolioJson(bytes:Uint8Array){
 const i=admit(bytes),baseDigits=i.currencies.find(c=>c.code===i.base)!.digits;
 const result=[...i.currencies].sort((a,b)=>a.code<b.code?-1:a.code>b.code?1:0).map(c=>{
  const p=i.positions.filter(p=>p.code===c.code),cash=i.cash.get(c.code)||0n,active=cash>0n||p.length>0;
  const absent=p.filter(x=>x.status==="absent").length,stale=p.filter(x=>x.status==="stale").length;
  const position=absent||stale?null:p.reduce((s,x)=>s+x.lots*x.mark!,0n);
  const conversion=convert(i,c.code,active);
  const factor=conversion.rate===null?null:mul(conversion.rate,div(scale(baseDigits),scale(c.digits)));
  const nav=!active?zero():position===null||factor===null?null:mul(fraction(cash+position),factor);
  return {c,p,cash,active,absent,stale,position,conversion,factor,nav};
 });
 const total=result.some(r=>r.nav===null)?null:result.reduce((s,r)=>add(s,r.nav!),zero());
 if(total!==null)insist(total.n>0n,"Positive basket must have positive NAV.");
 const weights=total===null?null:result.map(r=>div(r.nav!,total));
 const totalCash=total===null?null:result.reduce((s,r)=>r.active?add(s,mul(fraction(r.cash),r.factor!)):s,zero());
 const foreign=total===null?null:result.reduce((s,r)=>r.c.code===i.base?s:add(s,r.nav!),zero());
 if(weights)insist(eq(weights.reduce(add,zero()),one()),"Currency weights failed reconciliation.");
 if(totalCash&&total)insist(totalCash.n>=0n&&sub(total,totalCash).n>=0n,"Cash and position split failed reconciliation.");
 return {
  schema:"quantai-private-portfolio-valuation-v1" as const,scope:"private_descriptive_fixed_basket_only" as const,
  input:{bytes:bytes.length,sha256:await sha256(bytes)},
  declarations:{holdings_at:i.at,valuation_at:i.at,currency_precision:"user_declared_not_iso_verified",holding_basis:BASIS,base_currency:i.base,anchor_currency:i.anchor,
   max_mark_age_seconds:i.markMax,max_fx_age_seconds:i.fxMax},
  coverage:{currency_count:i.currencies.length,active_currency_count:result.filter(r=>r.active).length,position_count:i.positions.length,
   absent_mark_count:i.positions.filter(p=>p.status==="absent").length,stale_mark_count:i.positions.filter(p=>p.status==="stale").length,
   fresh_mark_count:i.positions.filter(p=>p.status==="fresh").length,fx_quote_count:i.rates.length,stale_fx_quote_count:i.rates.filter(r=>!r.fresh).length,
   active_missing_fx_currency_count:result.filter(r=>r.active&&r.factor===null).length},
  complete_portfolio:{nav_complete:total!==null,nav_base_minor:rational(total),cash_base_minor:rational(totalCash),
   position_base_minor:rational(total&&totalCash?sub(total,totalCash):null),
   nonbase_currency_value_fraction:rational(total&&foreign?div(foreign,total):null),
   currency_value_hhi:rational(weights?weights.reduce((s,w)=>add(s,mul(w,w)),zero()):null)},
  currency_exposures:result.map((r,index)=>({currency:r.c.code,minor_digits:r.c.digits,active:r.active,position_count:r.p.length,
   absent_mark_count:r.absent,stale_mark_count:r.stale,cash_local_minor:rational(r.cash),position_local_minor:rational(r.position),
   native_currency_nav_base_minor:rational(r.nav),complete_portfolio_weight:rational(weights?weights[index]:null),
   fx_route:r.conversion.route,fx_uses_reciprocal:r.conversion.reciprocal,
   fx_anchor_alternate_disagrees:r.conversion.alternate===null?null:!eq(r.conversion.alternate,r.conversion.rate!)})),
  limitations:{timing:"User-asserted clocks only; stale/future quotations are not carried forward.",
   data_rights_and_authenticity:"Externally supplied currency metadata, balances, prices, FX and rights not verified.",
   incomplete_nav:"Any active missing or stale mark or missing FX path blocks whole-portfolio NAV and all weights.",
   fx:"Fresh direct or reciprocal rate preferred, otherwise only declared fresh fixed-anchor cross; no arbitrage claim.",
   concentration:"Currency denomination weights and HHI, not economic FX exposure, VaR or investment risk prediction.",
   scope:"One fixed-basket mark snapshot; no attribution, flows, leverage, fees, trades, or investment advice.",
   privacy:"Aggregate-only output can still be financially sensitive; keep receipt local unless deliberately shared."}
 };
}
export type PortfolioBody=Awaited<ReturnType<typeof validatePortfolioJson>>;
function canonical(v:unknown):string{
 if(v===null||typeof v==="boolean"||typeof v==="string")return JSON.stringify(v);
 if(typeof v==="number"){if(!Number.isSafeInteger(v))fail("Unexpected noninteger aggregate.");return JSON.stringify(v);}
 if(Array.isArray(v))return "["+v.map(canonical).join(",")+"]";
 if(v&&typeof v==="object"){const o=v as Record<string,unknown>;return "{"+Object.keys(o).sort().map(k=>JSON.stringify(k)+":"+canonical(o[k])).join(",")+"}";}
 return fail("Invalid aggregate value.");
}
export async function portfolioBrowserReceipt(body:PortfolioBody){
 const content_sha256=await sha256(new TextEncoder().encode(canonical(body)));
 return canonical({schema:"quantai-private-portfolio-browser-envelope-v1",encoding:"sorted_keys_ecmascript_json_utf8",body,content_sha256})+"\n";
}
/** Display exact minor units and a rounded major-unit approximation without Number overflow. */
export function decimalDisplay(v:Rational|null,digits:number,places=2):string{
 if(v===null)return "N/A";
 const n=BigInt(v.numerator),d=BigInt(v.denominator)*10n**BigInt(digits),scale=10n**BigInt(places);
 const q=(n*scale*2n+d)/(2n*d); // nearest half up; all report values are nonnegative
 const text=q.toString().padStart(places+1,"0");
 return places?text.slice(0,-places)+"."+text.slice(-places):text;
}
/** Bounded chart widths computed by integer division, not loss of huge rational precision. */
export function weightBar(v:Rational|null):number{
 if(v===null)return 0;
 const n=BigInt(v.numerator),d=BigInt(v.denominator);
 if(n<0n||n>d||d<=0n)fail("Invalid concentration weight.");
 return Number((n*10000n)/d)/100;
}
