/** Private local OHLCV support arithmetic; exact native canonical receipt parity. */
import {sha256} from "./externalStrategyValidation";
import {deskCanonical} from "./privateEvidenceDesk";
export const MARKET_CSV_MAX=2*1024*1024,MARKET_META_MAX=64*1024;
export const MARKET_CSV_PIN="e6f82dd099c0af60bd7c99c26889d614974d963ddfbfdf4c8ec8f8d089d32e2b",MARKET_META_PIN="8c94e266988fef612b76be1746dd11c186a7bf15fce17e069e035b74936e546a";
const CSV_DEMO="aW5zdHJ1bWVudCxiYXJfc3RhcnRfdXRjLGJhcl9lbmRfdXRjLGF2YWlsYWJsZV9hdF91dGMsb3BlbixoaWdoLGxvdyxjbG9zZSx2b2x1bWUKU1lOX0EsMjAyNi0wMS0wMVQwMDowMDowMFosMjAyNi0wMS0wMlQwMDowMDowMFosMjAyNi0wMS0wMlQwMTowMDowMFosMTAsMTIsOSwxMSwxMDAKU1lOX0IsMjAyNi0wMS0wMVQwMDowMDowMFosMjAyNi0wMS0wMlQwMDowMDowMFosMjAyNi0wMS0wMlQwMjowMDowMFosMjAsMjIsMTksMjEsMjAuNQpTWU5fQSwyMDI2LTAxLTAyVDAwOjAwOjAwWiwyMDI2LTAxLTAzVDAwOjAwOjAwWiwyMDI2LTAxLTA0VDAyOjAwOjAwWiwxMSwxMSwxMCwxMCwwClNZTl9CLDIwMjYtMDEtMDNUMDA6MDA6MDBaLDIwMjYtMDEtMDRUMDA6MDA6MDBaLDIwMjYtMDEtMDRUMDM6MDA6MDBaLDIxLDI0LDIwLDIzLDUKU1lOX0EsMjAyNi0wMS0wNFQwMDowMDowMFosMjAyNi0wMS0wNVQwMDowMDowMFosMjAyNi0wMS0wNVQwMTowMDowMFosMTAsMTIsMTAsMTIsNTAKU1lOX0IsMjAyNi0wMS0wNFQwMDowMDowMFosMjAyNi0wMS0wNVQwMDowMDowMFosMjAyNi0wMS0wNVQwMjowMDowMFosMjMsMjMsMjIsMjIsMTAK",META_DEMO="ewogICJzY2hlbWEiOiAicXVhbnRhaS1wcml2YXRlLW9obGN2LXYxIiwKICAic291cmNlX2F1dGhvcml6YXRpb24iOiAidXNlcl9vd25lZF9vcl9hdXRob3JpemVkIiwKICAidGltZXpvbmUiOiAiVVRDIiwKICAiaW50ZXJ2YWwiOiAiMWQiLAogICJjYWxlbmRhciI6ICJ1dGNfY2FsZW5kYXJfZ3JpZCIsCiAgInByaWNlX2Jhc2lzIjogInJhd191bmFkanVzdGVkIiwKICAidm9sdW1lX2Jhc2lzIjogInNvdXJjZV9yZXBvcnRlZF9ub25uZWdhdGl2ZV91bml0cyIsCiAgImF2YWlsYWJpbGl0eV9iYXNpcyI6ICJ1c2VyX2RlY2xhcmVkX3Jvd19hdmFpbGFiaWxpdHlfbm90X2F1dGhlbnRpY2F0ZWQiLAogICJncmlkX3N0YXJ0X3V0YyI6ICIyMDI2LTAxLTAxVDAwOjAwOjAwWiIsCiAgImdyaWRfZW5kX2V4Y2x1c2l2ZV91dGMiOiAiMjAyNi0wMS0wNVQwMDowMDowMFoiLAogICJjYXB0dXJlZF9hdF91dGMiOiAiMjAyNi0wMS0wNlQwMDowMDowMFoiLAogICJpbnN0cnVtZW50cyI6IFsKICAgIHsKICAgICAgImluc3RydW1lbnQiOiAiU1lOX0EiLAogICAgICAicHJpY2VfY3VycmVuY3kiOiAiVVNEIiwKICAgICAgInZvbHVtZV91bml0IjogInNoYXJlcyIKICAgIH0sCiAgICB7CiAgICAgICJpbnN0cnVtZW50IjogIlNZTl9CIiwKICAgICAgInByaWNlX2N1cnJlbmN5IjogIkpQWSIsCiAgICAgICJ2b2x1bWVfdW5pdCI6ICJiYXNlX2Fzc2V0X3VuaXRzIgogICAgfQogIF0KfQo=";
export const marketDemoBytes=()=>({csv:Uint8Array.from(atob(CSV_DEMO),c=>c.charCodeAt(0)),metadata:Uint8Array.from(atob(META_DEMO),c=>c.charCodeAt(0))});
const HEADER="instrument,bar_start_utc,bar_end_utc,available_at_utc,open,high,low,close,volume";
const INTERVALS:Record<string,number>={"1m":60000,"5m":300000,"15m":900000,"1h":3600000,"1d":86400000};
const limitations=["source_rights_currency_units_and_row_availability_user_declared_not_independently_verified","capture_clock_is_not_historical_first_release_and_retrospective_clock_is_not_as_issued","adjusted_capture_vintage_not_admitted_under_retrospective_row_clock","utc_calendar_or_nominal_weekday_grid_not_exchange_calendar_no_holiday_inference","missing_cells_never_filled_zero_volume_distinct_from_missing","no_price_returns_fx_conversion_volume_aggregation_forecast_or_trade","no_proprietary_feed_no_commercial_redistribution_permission_claim"];
function need(ok:unknown,m:string):asserts ok{if(!ok)throw Error(m);}
function ascii(b:Uint8Array){for(const x of b)need(x<128,"ASCII bytes required.");return new TextDecoder().decode(b);}
function strictMeta(bytes:Uint8Array):unknown{
 const s=ascii(bytes);let i=0,n=0;const ws=()=>{while(i<s.length&&" \r\n\t".includes(s[i]))i++;};
 function str():string{ws();need(s[i]==='"',"Expected JSON string.");const start=i++;let escape=false;while(i<s.length){const c=s[i++];if(c==='"'&&!escape)return JSON.parse(s.slice(start,i));if(c==="\\")escape=!escape;else escape=false;}throw Error("Unterminated JSON string.");}
 function value(depth:number):unknown{
  need(++n<=5000&&depth<=8,"Metadata structure too large.");ws();
  if(s[i]==='"')return str();
  if(s[i]==="{"){i++;const o:Record<string,unknown>=Object.create(null);ws();if(s[i]==="}"){i++;return o;}while(true){const k=str();need(!Object.prototype.hasOwnProperty.call(o,k),"Duplicate metadata key.");ws();need(s[i++]===":","Invalid metadata separator.");o[k]=value(depth+1);ws();const c=s[i++];if(c==="}")return o;need(c===",","Invalid metadata object.");}}
  if(s[i]==="["){i++;const a:unknown[]=[];ws();if(s[i]==="]"){i++;return a;}while(true){need(a.length<128,"Metadata array exceeds 128 entries.");a.push(value(depth+1));ws();const c=s[i++];if(c==="]")return a;need(c===",","Invalid metadata array.");}}
  throw Error("Metadata permits declared strings, objects and arrays only.");
 }
 const out=value(0);ws();need(i===s.length,"Unexpected trailing metadata.");return out;
}
function fields(v:unknown,keys:string[]):Record<string,unknown>{need(v!==null&&typeof v==="object"&&!Array.isArray(v),"Expected exact object.");const o=v as Record<string,unknown>;need(Object.keys(o).length===keys.length&&keys.every(k=>Object.prototype.hasOwnProperty.call(o,k)),"Unexpected exact schema.");return o;}
function id(v:unknown):string{need(typeof v==="string"&&/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$/.exec(v)?.[0]===v,"Invalid instrument.");return v;}
function stamp(v:unknown):number{need(typeof v==="string"&&/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.exec(v)?.[0]===v&&v.slice(0,4)!=="0000","Canonical UTC seconds required.");const t=Date.parse(v);need(Number.isFinite(t)&&new Date(t).toISOString().replace(".000Z","Z")===v,"Invalid Gregorian UTC timestamp.");return t;}
function dec(v:string):bigint{need(/^(?:0|[1-9]\d{0,14})(?:\.\d{1,12})?$/.exec(v)?.[0]===v,"Invalid exact decimal string.");const [w,f=""]=v.split(".");return BigInt(w+f.padEnd(12,"0"));}
function csvLines(b:Uint8Array){let s=ascii(b);if(s.includes("\r")){const removed=s.replace(/\r\n/g,"");need(!removed.includes("\r")&&!removed.includes("\n"),"Mixed line endings.");s=s.replace(/\r\n/g,"\n");}const lines=s.split("\n");if(lines[lines.length-1]==="")lines.pop();need(lines[0]===HEADER&&lines.length>1&&lines.length<=8193,"Invalid CSV header or row count.");return lines.slice(1);}
export type MarketClock="capture_only"|"retrospective_declared_row_availability";
export type MarketPin={mode:"local_computed"}|{mode:"supplied";csv:string;metadata:string};
export async function validateMarketIntake(csv:Uint8Array,metadata:Uint8Array,pin:MarketPin,clock:MarketClock,asOf:string){
 need(csv instanceof Uint8Array&&csv.length>0&&csv.length<=MARKET_CSV_MAX&&metadata instanceof Uint8Array&&metadata.length>0&&metadata.length<=MARKET_META_MAX,"Input size outside limits.");
 need(pin?.mode==="local_computed"||pin?.mode==="supplied"&&/^[0-9a-f]{64}$/.exec(pin.csv)?.[0]===pin.csv&&/^[0-9a-f]{64}$/.exec(pin.metadata)?.[0]===pin.metadata,"Explicit local or supplied dual SHA-256 pins required.");
 need(clock==="capture_only"||clock==="retrospective_declared_row_availability","Explicit availability clock required.");
 const cb=new Uint8Array(csv),mb=new Uint8Array(metadata);
 try{
  const ch=await sha256(cb),mh=await sha256(mb);if(pin.mode==="supplied")need(ch===pin.csv&&mh===pin.metadata,"One or both supplied pins do not match.");
  const m=fields(strictMeta(mb),["schema","source_authorization","timezone","interval","calendar","price_basis","volume_basis","availability_basis","grid_start_utc","grid_end_exclusive_utc","captured_at_utc","instruments"]);
  need(m.schema==="quantai-private-ohlcv-v1"&&m.source_authorization==="user_owned_or_authorized"&&m.timezone==="UTC"&&m.availability_basis==="user_declared_row_availability_not_authenticated"&&m.volume_basis==="source_reported_nonnegative_units","Unsupported source, clock or volume declaration.");
  need(typeof m.interval==="string"&&Object.prototype.hasOwnProperty.call(INTERVALS,m.interval)&&(m.calendar==="utc_calendar_grid"||m.calendar==="utc_weekday_daily_grid"),"Unsupported interval/calendar.");
  need(m.calendar!=="utc_weekday_daily_grid"||m.interval==="1d","Weekday grid is nominal daily only.");
  need(["raw_unadjusted","split_adjusted_capture_vintage","total_return_adjusted_capture_vintage"].includes(m.price_basis as string),"Unsupported price basis.");
  need(clock==="capture_only"||m.price_basis==="raw_unadjusted","Adjusted historical bars allowed only under capture-only clock.");
  const start=stamp(m.grid_start_utc),end=stamp(m.grid_end_exclusive_utc),captured=stamp(m.captured_at_utc),cutoff=stamp(asOf),step=INTERVALS[m.interval];
  need(start<end&&end<=captured&&start%step===0&&end%step===0,"Invalid aligned grid or capture.");
  const slots=(end-start)/step;need(slots>0&&slots<=50000,"Grid slot bound exceeded.");
  need(Array.isArray(m.instruments)&&m.instruments.length>0&&m.instruments.length<=128,"Invalid universe.");
  const instruments=new Map<string,string>();
  for(const item of m.instruments){const row=fields(item,["instrument","price_currency","volume_unit"]),symbol=id(row.instrument),c=row.price_currency,u=row.volume_unit;need(!instruments.has(symbol)&&typeof c==="string"&&/^[A-Z]{3}$/.exec(c)?.[0]===c&&(u==="shares"||u==="base_asset_units"||u==="contracts"),"Duplicate instrument or invalid units.");instruments.set(symbol,c+":"+u);}
  const grid:number[]=[];for(let t=start;t<end;t+=step){const day=new Date(t).getUTCDay();if(m.calendar==="utc_calendar_grid"||(day>=1&&day<=5))grid.push(t);}
  const count=instruments.size,gridCells=grid.length*count;need(gridCells>0&&gridCells<=2000000,"Empty or oversized support grid.");const gridSet=new Set(grid);
  let previousTime=-Infinity,previousSymbol="",observed=0,completeObserved=0,available=0,zeroVolume=0,zeroAvailable=0;
  const support=new Map(Array.from(instruments.keys(),k=>[k,0])),availableCounts=new Map<number,number>();
  for(const line of csvLines(cb)){
   const cells=line.split(",");need(cells.length===9,"Malformed CSV row.");const symbol=id(cells[0]),s=stamp(cells[1]),e=stamp(cells[2]),a=stamp(cells[3]);
   need(instruments.has(symbol)&&gridSet.has(s)&&e===s+step,"Unknown instrument or bar outside declared grid.");
   need(s>previousTime||s===previousTime&&symbol>previousSymbol,"Duplicate or noncanonical time/instrument order.");previousTime=s;previousSymbol=symbol;
   need(e<=a&&a<=captured,"Availability precedes completion or exceeds capture.");
   const [o,h,l,c,v]=cells.slice(4).map(dec);need(o>0n&&h>0n&&l>0n&&c>0n&&l<=o&&l<=c&&h>=o&&h>=c,"Inconsistent or nonpositive OHLC.");
   observed++;zeroVolume+=Number(v===0n);if(e<=cutoff)completeObserved++;
   if((clock==="capture_only"?captured:a)<=cutoff){available++;support.set(symbol,support.get(symbol)!+1);availableCounts.set(s,(availableCounts.get(s)||0)+1);zeroAvailable+=Number(v===0n);}
  }
  const completed=grid.filter(t=>t+step<=cutoff).length,eligible=completed*count,counts=Array.from(availableCounts.values()),supportValues=Array.from(support.values());
  const body={schema:"quantai-private-ohlcv-support-v1",scope:"private_local_declared_grid_and_availability_audit_only",inputs:{csv:{bytes:cb.length,sha256:ch},metadata:{bytes:mb.length,sha256:mh}},declarations:{interval:m.interval,calendar:m.calendar,timezone:"UTC",price_basis:m.price_basis,volume_basis:m.volume_basis,source_authorization:"user_declared_not_verified",currency_and_unit_pairs:new Set(instruments.values()).size},clock:{mode:clock,as_of_utc:asOf,capture_utc:m.captured_at_utc,actual_as_issued_verified:false},
  coverage:{instrument_count:count,grid_slots:grid.length,grid_cells:gridCells,observed_cells:observed,missing_cells_in_capture:gridCells-observed,completed_grid_slots_as_of:completed,completed_grid_cells_as_of:eligible,completed_observed_cells_as_of:completeObserved,missing_completed_cells_in_capture:eligible-completeObserved,future_observed_cells_as_of:observed-completeObserved,completed_but_unavailable_cells_as_of:completeObserved-available,available_cells_as_of:available,fully_matched_slots_as_of:counts.filter(n=>n===count).length,partially_matched_slots_as_of:counts.filter(n=>n>0&&n<count).length,no_available_instrument_slots_as_of:completed-availableCounts.size,zero_volume_observed_cells:zeroVolume,zero_volume_available_cells_as_of:zeroAvailable,min_available_cells_per_instrument:Math.min(...supportValues),max_available_cells_per_instrument:Math.max(...supportValues),instruments_without_available_rows:supportValues.filter(n=>n===0).length},limitations};
  const receipt={...body,body_sha256:await sha256(new TextEncoder().encode(deskCanonical(body)))};
  return {receipt,pinStatus:pin.mode==="supplied"?"supplied_pins_match" as const:"locally_computed_pins" as const};
 }finally{cb.fill(0);mb.fill(0);}
}
export const marketDemo=(clock:MarketClock="retrospective_declared_row_availability",asOf="2026-01-03T12:00:00Z")=>{const b=marketDemoBytes();return validateMarketIntake(b.csv,b.metadata,{mode:"supplied",csv:MARKET_CSV_PIN,metadata:MARKET_META_PIN},clock,asOf);};
export type MarketResult=Awaited<ReturnType<typeof validateMarketIntake>>;
export type MarketOrigin="generated_demo"|"local_files";
export function redactedMarketSummary(r:MarketResult,origin:MarketOrigin){return {schema:"quantai-private-browser-market-support-v1",origin,pin_status:r.pinStatus,clock_mode:r.receipt.clock.mode,available_status:r.receipt.coverage.available_cells_as_of===0?"no_available_rows":"declared_support_present",actual_as_issued_verified:false,coverage:r.receipt.coverage,authorization:{trading:false,commercial_release:false,financial_recommendation:false,redistribution:false},limitations:["Counts only: no price, volume amount, instrument, currency, date, source hash, or raw row exported.","Counts and support status can still be sensitive.","Local or supplied pins identify bytes only; row availability and rights are unverified.","Nominal UTC grid is not a verified exchange calendar. No imputation or market prediction."]};}
export async function redactedMarketReceipt(r:MarketResult,origin:MarketOrigin){const body=redactedMarketSummary(r,origin);return deskCanonical({schema:"quantai-private-browser-market-envelope-v1",body,content_sha256:await sha256(new TextEncoder().encode(deskCanonical(body)))})+"\n";}
