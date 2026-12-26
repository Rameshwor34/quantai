/** Browser-only exact arithmetic parity with executed_fill_intake.py. */
import {sha256} from "./externalStrategyValidation";
import {deskCanonical} from "./privateEvidenceDesk";
export const FILL_MAX_BYTES=1024*1024;
export const FILL_DEMO_PIN="7eaded3cf854d188dfdabd67779f43d729d0c5125afd8a5c50f587dd40a8099e";
const DEMO="ewogICJzY2hlbWEiOiAicXVhbnRhaS1leGVjdXRlZC1maWxsLWxlZGdlci12MSIsCiAgImRlY2xhcmF0aW9ucyI6IHsKICAgICJzb3VyY2VfYXV0aG9yaXphdGlvbiI6ICJ1c2VyX293bmVkX29yX2F1dGhvcml6ZWQiLAogICAgImluc3RydW1lbnRfdHlwZSI6ICJ1bmxldmVyYWdlZF9zcG90X3VuaXRzIiwKICAgICJwcmljZV91bml0cyI6ICJhY2NvdW50X2N1cnJlbmN5X3Blcl9pbnN0cnVtZW50X3VuaXQiLAogICAgInF1YW50aXR5X3VuaXRzIjogInNpZ25lZF9pbnN0cnVtZW50X3VuaXRzIiwKICAgICJmZWVfdW5pdHMiOiAiYWNjb3VudF9jdXJyZW5jeV9ub25uZWdhdGl2ZSIsCiAgICAiY2FzaF9mbG93X3Njb3BlIjogImZpbGxzX2FuZF9mZWVzX29ubHlfbm9fb3RoZXJfbW92ZW1lbnRzIiwKICAgICJpbnZlbnRvcnlfc2NvcGUiOiAiZmlsbHNfb25seV9ub19jb3Jwb3JhdGVfYWN0aW9uc19vcl90cmFuc2ZlcnMiLAogICAgImV4ZWN1dGlvbl9zY29wZSI6ICJhY3R1YWxfcmVwb3J0ZWRfZXhlY3V0aW9uc19ub3Rfb3JkZXJzIiwKICAgICJzZXF1ZW5jZV9zY29wZSI6ICJjb250aWd1b3VzX2RlY2xhcmVkX2xlZGdlcl9vcmRlciIsCiAgICAic25hcHNob3Rfc2NvcGUiOiAib3BlbmluZ19iZWZvcmVfZmlyc3RfYW5kX2Nsb3NpbmdfYWZ0ZXJfbGFzdF9maWxsIiwKICAgICJiYWxhbmNlX3BvbGljeSI6ICJub25uZWdhdGl2ZV9jYXNoX2FuZF9pbnZlbnRvcnlfYWZ0ZXJfZXZlcnlfZmlsbCIKICB9LAogICJjdXJyZW5jeSI6ICJVU0QiLAogICJpbnN0cnVtZW50cyI6IFsKICAgICJTWU5fQSIsCiAgICAiU1lOX0IiLAogICAgIlVOQ0hBTkdFRCIKICBdLAogICJvcGVuaW5nIjogewogICAgInRpbWVzdGFtcCI6ICIyMDI2LTAxLTAxVDAwOjAwOjAwWiIsCiAgICAiY2FzaCI6ICIxMDAwIiwKICAgICJpbnZlbnRvcnkiOiB7CiAgICAgICJTWU5fQSI6ICIxIiwKICAgICAgIlNZTl9CIjogIjAiLAogICAgICAiVU5DSEFOR0VEIjogIjIiCiAgICB9CiAgfSwKICAiY2xvc2luZyI6IHsKICAgICJ0aW1lc3RhbXAiOiAiMjAyNi0wMS0wMlQwMDowMDowMFoiLAogICAgImNhc2giOiAiOTY0LjciLAogICAgImludmVudG9yeSI6IHsKICAgICAgIlNZTl9BIjogIjIiLAogICAgICAiU1lOX0IiOiAiMC41IiwKICAgICAgIlVOQ0hBTkdFRCI6ICIyIgogICAgfQogIH0sCiAgImZpbGxzIjogWwogICAgewogICAgICAic2VxdWVuY2UiOiAxLAogICAgICAiZmlsbF9pZCI6ICJTWU4xIiwKICAgICAgInRpbWVzdGFtcCI6ICIyMDI2LTAxLTAxVDAxOjAwOjAwWiIsCiAgICAgICJpbnN0cnVtZW50IjogIlNZTl9BIiwKICAgICAgImN1cnJlbmN5IjogIlVTRCIsCiAgICAgICJzaWduZWRfcXVhbnRpdHkiOiAiMiIsCiAgICAgICJwcmljZSI6ICIxMCIsCiAgICAgICJmZWUiOiAiMC4xIgogICAgfSwKICAgIHsKICAgICAgInNlcXVlbmNlIjogMiwKICAgICAgImZpbGxfaWQiOiAiU1lOMiIsCiAgICAgICJ0aW1lc3RhbXAiOiAiMjAyNi0wMS0wMVQwMTowMDowMFoiLAogICAgICAiaW5zdHJ1bWVudCI6ICJTWU5fQSIsCiAgICAgICJjdXJyZW5jeSI6ICJVU0QiLAogICAgICAic2lnbmVkX3F1YW50aXR5IjogIi0xIiwKICAgICAgInByaWNlIjogIjE1IiwKICAgICAgImZlZSI6ICIwLjIiCiAgICB9LAogICAgewogICAgICAic2VxdWVuY2UiOiAzLAogICAgICAiZmlsbF9pZCI6ICJTWU4zIiwKICAgICAgInRpbWVzdGFtcCI6ICIyMDI2LTAxLTAxVDAyOjAwOjAwLjEyMzQ1NloiLAogICAgICAiaW5zdHJ1bWVudCI6ICJTWU5fQiIsCiAgICAgICJjdXJyZW5jeSI6ICJVU0QiLAogICAgICAic2lnbmVkX3F1YW50aXR5IjogIjAuNSIsCiAgICAgICJwcmljZSI6ICI2MCIsCiAgICAgICJmZWUiOiAiMCIKICAgIH0KICBdCn0K";
export const demoFillBytes=()=>Uint8Array.from(atob(DEMO),c=>c.charCodeAt(0));
const declarations={source_authorization:"user_owned_or_authorized",instrument_type:"unleveraged_spot_units",price_units:"account_currency_per_instrument_unit",quantity_units:"signed_instrument_units",fee_units:"account_currency_nonnegative",cash_flow_scope:"fills_and_fees_only_no_other_movements",inventory_scope:"fills_only_no_corporate_actions_or_transfers",execution_scope:"actual_reported_executions_not_orders",sequence_scope:"contiguous_declared_ledger_order",snapshot_scope:"opening_before_first_and_closing_after_last_fill",balance_policy:"nonnegative_cash_and_inventory_after_every_fill"};
const limitations=["source_authorization_and_snapshot_authenticity_user_declared_not_verified","contiguous_export_sequence_does_not_prove_complete_broker_execution_history","no_external_cash_movement_corporate_action_transfer_or_fx_conversion_supported","no_inferred_fill_no_market_price_no_mark_to_market_no_profit_or_performance_claim","no_broker_connector_orders_or_trading_interface","aggregate_receipt_contains_private_financial_information_do_not_publish"];
function requireThat(ok:unknown,message:string):asserts ok {if(!ok)throw Error(message);}
function strictJson(bytes:Uint8Array):unknown {
 for(const b of bytes)requireThat(b<128,"ASCII JSON required.");
 const s=new TextDecoder().decode(bytes);let i=0,n=0;
 const ws=()=>{while(i<s.length&&" \r\n\t".includes(s[i]))i++;};
 function str():string{ws();requireThat(s[i]==='"',"JSON string required.");const start=i++;let escape=false;while(i<s.length){const c=s[i++];if(c==='"'&&!escape)return JSON.parse(s.slice(start,i));if(c==="\\")escape=!escape;else escape=false;}throw Error("Unterminated JSON string.");}
 function value(depth:number):unknown{
  requireThat(++n<=100000&&depth<=12,"JSON structure exceeds bounds.");ws();
  if(s[i]==='"')return str();
  if(s[i]==="{"){i++;const o:Record<string,unknown>=Object.create(null);ws();if(s[i]==="}"){i++;return o;}while(true){const k=str();requireThat(!Object.prototype.hasOwnProperty.call(o,k),"Duplicate JSON key.");ws();requireThat(s[i++]===":","Invalid JSON separator.");o[k]=value(depth+1);ws();const c=s[i++];if(c==="}")return o;requireThat(c===",","Invalid JSON object.");}}
  if(s[i]==="["){i++;const a:unknown[]=[];ws();if(s[i]==="]"){i++;return a;}while(true){requireThat(a.length<4096,"JSON array exceeds bounds.");a.push(value(depth+1));ws();const c=s[i++];if(c==="]")return a;requireThat(c===",","Invalid JSON array.");}}
  // The native schema permits JSON integers only for sequence; noninteger lexical
  // numeric tokens cannot be silently coerced to an integer.
  const number=/-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?/y;number.lastIndex=i;const m=number.exec(s);
  if(m){i=number.lastIndex;requireThat(/^-?(?:0|[1-9]\d*)$/.test(m[0])&&Number.isSafeInteger(Number(m[0])),"Noninteger JSON number.");return Number(m[0]);}
  for(const [token,parsed] of [["true",true],["false",false],["null",null]] as const){if(s.startsWith(token,i)){i+=token.length;return parsed;}}
  throw Error("Invalid JSON value.");
 }
 const out=value(0);ws();requireThat(i===s.length,"Unexpected trailing JSON.");return out;
}
function fields(v:unknown,keys:string[]):Record<string,unknown>{requireThat(v!==null&&typeof v==="object"&&!Array.isArray(v),"Expected exact object.");const o=v as Record<string,unknown>;requireThat(Object.keys(o).length===keys.length&&keys.every(k=>Object.prototype.hasOwnProperty.call(o,k)),"Unexpected exact schema.");return o;}
function arr(v:unknown,max:number):unknown[]{requireThat(Array.isArray(v)&&v.length>0&&v.length<=max,"Invalid array count.");return v;}
function id(v:unknown):string{requireThat(typeof v==="string"&&/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$/.exec(v)?.[0]===v,"Invalid identifier.");return v;}
function stamp(v:unknown):string{
 requireThat(typeof v==="string"&&/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{6})?Z$/.exec(v)?.[0]===v,"Explicit UTC timestamp required.");
 const y=Number(v.slice(0,4)),m=Number(v.slice(5,7)),d=Number(v.slice(8,10)),h=Number(v.slice(11,13)),min=Number(v.slice(14,16)),sec=Number(v.slice(17,19));
 const leap=y%4===0&&(y%100!==0||y%400===0);
 requireThat(y>0&&m>=1&&m<=12&&d>=1&&d<=[31,leap?29:28,31,30,31,30,31,31,30,31,30,31][m-1]&&h<24&&min<60&&sec<60,"Invalid Gregorian timestamp.");
 return v.length===20?v.slice(0,-1)+".000000Z":v;
}
// All inputs have <=12 decimal places; scale quantities and prices by 10^12,
// and cash/notionals by 10^24. Exact bounded integer arithmetic.
const SCALE=10n**12n,CASH_SCALE=SCALE*SCALE;
function dec(v:unknown):bigint{requireThat(typeof v==="string"&&/^-?(?:0|[1-9]\d{0,14})(?:\.\d{1,12})?$/.exec(v)?.[0]===v,"Expected bounded decimal string.");const [w,f=""]=v.split(".");const n=BigInt(w.replace("-","")+f.padEnd(12,"0"))*(w.startsWith("-")?-1n:1n);requireThat(n!==0n||!w.startsWith("-"),"Negative zero prohibited.");return n;}
function exact(n:bigint):string{let a=n<0n?-n:n,b=CASH_SCALE;while(b){const r=a%b;a=b;b=r;}const numerator=n/a,denominator=CASH_SCALE/a;return denominator===1n?String(numerator):String(numerator)+"/"+String(denominator);}
function snapshot(v:unknown,universe:Set<string>){const o=fields(v,["timestamp","cash","inventory"]),cash=dec(o.cash)*SCALE;requireThat(cash>=0n,"Negative declared cash.");const inv=fields(o.inventory,Array.from(universe)),inventory=new Map(Array.from(universe,k=>[k,dec(inv[k])]));requireThat(Array.from(inventory.values()).every(n=>n>=0n),"Negative declared inventory.");return {when:stamp(o.timestamp),cash,inventory};}
export type FillPin={mode:"local_computed"}|{mode:"supplied";sha:string};
export async function validatePrivateFills(input:Uint8Array,pin:FillPin){
 requireThat(input instanceof Uint8Array&&input.length>0&&input.length<=FILL_MAX_BYTES,"Invalid source size.");
 requireThat(pin?.mode==="local_computed"||pin?.mode==="supplied"&&/^[0-9a-f]{64}$/.exec(pin.sha)?.[0]===pin.sha,"Explicit SHA-256 mode required.");
 const bytes=new Uint8Array(input);
 try{
 const hash=await sha256(bytes);if(pin.mode==="supplied")requireThat(hash===pin.sha,"Supplied source pin does not match.");
 const src=fields(strictJson(bytes),["schema","declarations","currency","instruments","opening","closing","fills"]);
 const decl=fields(src.declarations,Object.keys(declarations));
 requireThat(src.schema==="quantai-executed-fill-ledger-v1"&&Object.entries(declarations).every(([k,v])=>decl[k]===v),"Required declarations absent.");
 const currency=src.currency;requireThat(typeof currency==="string"&&/^[A-Z]{3}$/.exec(currency)?.[0]===currency,"Explicit single account currency required.");
 const ids=arr(src.instruments,256).map(id),universe=new Set(ids);requireThat(universe.size===ids.length,"Duplicate instruments.");
 const opened=snapshot(src.opening,universe),closed=snapshot(src.closing,universe);requireThat(opened.when<closed.when,"Invalid snapshot window.");
 const fills=arr(src.fills,4096),inv=new Map(opened.inventory),net=new Map(ids.map(k=>[k,0n])),touched=new Set<string>(),fillIds=new Set<string>();
 let cash=opened.cash,minCash=cash,buyValue=0n,sellValue=0n,fees=0n,buys=0,sells=0,same=0,prev=opened.when;
 fills.forEach((f,i)=>{
  const row=fields(f,["sequence","fill_id","timestamp","instrument","currency","signed_quantity","price","fee"]);
  requireThat(row.sequence===i+1,"Sequence must be contiguous.");
  const fid=id(row.fill_id);requireThat(!fillIds.has(fid),"Duplicate execution identifier.");fillIds.add(fid);
  const when=stamp(row.timestamp);requireThat(opened.when<when&&when<closed.when&&when>=prev,"Out-of-window or nonchronological fill.");same+=Number(when===prev);prev=when;
  const k=id(row.instrument);requireThat(universe.has(k)&&row.currency===currency,"Unknown instrument or nonaccount currency.");
  const q=dec(row.signed_quantity),p=dec(row.price),fee=dec(row.fee)*SCALE;requireThat(q!==0n&&p>0n&&fee>=0n,"Invalid fill quantity, price or fee.");
  const notional=q*p;fees+=fee;if(q>0n){buys++;buyValue+=notional;}else{sells++;sellValue-=notional;}
  cash-=notional+fee;inv.set(k,inv.get(k)!+q);net.set(k,net.get(k)!+q);touched.add(k);if(cash<minCash)minCash=cash;
  requireThat(cash>=0n&&inv.get(k)!>=0n,"Negative cash or inventory during replay.");
 });
 const delta=cash-closed.cash,mismatches=ids.filter(k=>inv.get(k)!==closed.inventory.get(k)!).length;
 const body={schema:"quantai-executed-fill-reconciliation-v1",status:delta===0n&&mismatches===0?"matched_declared_snapshots":"snapshot_mismatch",input:{sha256:hash,bytes:bytes.length},scope:"private_offline_exact_arithmetic_only",account_currency:currency,
 coverage:{fill_count:fills.length,buy_count:buys,sell_count:sells,same_timestamp_following_count:same,instrument_count:ids.length,touched_instrument_count:touched.size},
 cash:{opening:exact(opened.cash),buy_notional:exact(buyValue),sell_notional:exact(sellValue),fees:exact(fees),gross_executed_notional:exact(buyValue+sellValue),computed_closing:exact(cash),declared_closing:exact(closed.cash),computed_minus_declared_closing:exact(delta),minimum_replayed_cash:exact(minCash)},
 inventory:{matching_count:ids.length-mismatches,mismatch_count:mismatches,conservation:ids.every(k=>inv.get(k)===opened.inventory.get(k)!+net.get(k)!)},cash_conservation:cash===opened.cash-buyValue+sellValue-fees,
 arithmetic_units:"canonical_exact_rational_strings_in_account_currency",ordering:"declared_contiguous_sequence_breaks_equal_utc_timestamps",limitations};
 const receipt={...body,body_sha256:await sha256(new TextEncoder().encode(deskCanonical(body)))};
 return {receipt,pinStatus:pin.mode==="supplied"?"supplied_pin_matches" as const:"locally_computed_pin" as const};
 }finally{bytes.fill(0);}
}
export const runFillDemo=()=>validatePrivateFills(demoFillBytes(),{mode:"supplied",sha:FILL_DEMO_PIN});
export type FillResult=Awaited<ReturnType<typeof validatePrivateFills>>;
export type FillOrigin="generated_demo"|"local_file";
export function redactedFillSummary(r:FillResult,origin:FillOrigin){const v=r.receipt;return {schema:"quantai-private-browser-fill-summary-v1",origin,pin_status:r.pinStatus,status:v.status,coverage:v.coverage,inventory:v.inventory,cash_conservation:v.cash_conservation,cash_snapshot_matches:v.cash.computed_minus_declared_closing==="0",scope:"offline declared snapshot arithmetic only",authorization:{trading:false,broker_verified:false,commercial_release:false,financial_recommendation:false},limitations:["No raw identifiers, timestamps, currency, source hashes, quantities, or monetary amounts exported.","Counts and status can still be sensitive.","Matching supplied pins establish byte identity only. Generated example pin is bundled.","No independent broker execution, completeness or snapshot authentication."]};}
export async function redactedFillReceipt(r:FillResult,origin:FillOrigin){const body=redactedFillSummary(r,origin);return deskCanonical({schema:"quantai-private-browser-fill-envelope-v1",body,content_sha256:await sha256(new TextEncoder().encode(deskCanonical(body)))})+"\n";}
