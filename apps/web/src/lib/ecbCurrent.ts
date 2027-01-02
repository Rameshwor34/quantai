// Official ECB SDMX daily reference observations, NOT a live FX trading feed.
export const ECB_URL = "https://data-api.ecb.europa.eu/service/data/EXR/D.USD+GBP+JPY+CHF.EUR.SP00.A?format=csvdata&lastNObservations=5";
export const ECB_POLICY = "https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html";
export const ECB_REFERENCE = "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html";
export const CURRENCIES = ["USD","GBP","JPY","CHF"] as const;
export type Currency = typeof CURRENCIES[number];
export const MAX_BYTES = 32768;
const HEADER = "KEY,FREQ,CURRENCY,CURRENCY_DENOM,EXR_TYPE,EXR_SUFFIX,TIME_PERIOD,OBS_VALUE,OBS_STATUS,OBS_CONF,OBS_PRE_BREAK,OBS_COM,TIME_FORMAT,BREAKS,COLLECTION,COMPILING_ORG,DISS_ORG,DOM_SER_IDS,PUBL_ECB,PUBL_MU,PUBL_PUBLIC,UNIT_INDEX_BASE,COMPILATION,COVERAGE,DECIMALS,NAT_TITLE,SOURCE_AGENCY,SOURCE_PUB,TITLE,TITLE_COMPL,UNIT,UNIT_MULT".split(",");
const DAY = 86400000;
const fail = (s: string): never => { throw Error(s); };
export type ECBObservation = {currency:Currency, day:string, rate:string, sourceStatus:string};
export type ECBSnapshot = {mode:"official_https"|"local_pinned_csv",retrievedUtc:string, sha256:string, raw:Uint8Array, rows:ECBObservation[]};

// Bounded strict RFC-style single-line CSV fields; reject quote/row/schema drift.
function fields(line:string):string[] {
  const result:string[]=[]; let i=0;
  while(true){
    let value="";
    if(line[i]==='"'){
      i++; let closed=false;
      while(i<line.length){
        if(line[i]==='"'){if(line[i+1]==='"'){value+='"';i+=2;}else{i++;closed=true;break;}}
        else value+=line[i++];
      }
      if(!closed || (i<line.length&&line[i]!==","))fail("Malformed ECB CSV quote.");
    }else{
      while(i<line.length&&line[i]!==","){if(line[i]==='"')fail("Unexpected ECB CSV quote.");value+=line[i++];}
    }
    result.push(value);
    if(i===line.length)return result;
    i++;
  }
}
export function parseECB(raw:Uint8Array, received:Date):ECBObservation[]{
  if(!Number.isFinite(received.getTime())||raw.length<1||raw.length>MAX_BYTES)fail("Invalid receipt clock or source size.");
  const text=new TextDecoder("utf-8",{fatal:true}).decode(raw);
  if(/[^\x20-\x7e\r\n]/.test(text))fail("Unexpected ECB source encoding or control character.");
  const lines=text.replace(/\r\n/g,"\n").replace(/\n$/,"").split("\n");
  const header=fields(lines[0]);
  if(lines.length<2||lines.length>21||header.length!==HEADER.length||HEADER.some((name,i)=>header[i]!==name))fail("ECB CSV header or row count changed.");
  const today=received.toISOString().slice(0,10), rows:ECBObservation[]=[], seen=new Set<string>();
  const counts=new Map<Currency,number>();
  for(const line of lines.slice(1)){
    const f=fields(line);
    if(f.length!==HEADER.length)fail("ECB CSV row width changed.");
    const [key,freq,cc,denom,kind,suffix,day,rate,status,conf]=f;
    const currency=cc as Currency;
    if(!CURRENCIES.includes(currency)||key!==`EXR.D.${cc}.EUR.SP00.A`||freq!=="D"||denom!=="EUR"||kind!=="SP00"||suffix!=="A"||conf!=="F"||f[12]!=="P1D"||f[26]!=="4F0"||f[30]!==cc||f[31]!=="0")fail("Unexpected ECB series identity, units or confidentiality.");
    const parsed=new Date(day+"T00:00:00Z");
    if(!/^\d{4}-\d{2}-\d{2}$/.test(day)||!Number.isFinite(parsed.getTime())||parsed.toISOString().slice(0,10)!==day||day>today)fail("Invalid or future ECB observation date.");
    if(status!=="A"||! /^(?:0|[1-9]\d{0,7})(?:\.\d{1,8})?$/.test(rate)||Number(rate)<=0)fail("Missing or non-normal ECB observation; no substituted value.");
    if(!/^\d$/.test(f[24])||(rate.split(".")[1]?.length??0)>Number(f[24]))fail("ECB rate precision differs from metadata.");
    const identity=currency+day;
    if(seen.has(identity))fail("Duplicate ECB observation.");
    seen.add(identity);counts.set(currency,(counts.get(currency)||0)+1);
    if(counts.get(currency)!>5)fail("ECB series exceeds requested row count.");
    rows.push({currency,day,rate,sourceStatus:status});
  }
  if(CURRENCIES.some(c=>!counts.has(c)))fail("ECB response missing a requested currency.");
  return rows.sort((a,b)=>CURRENCIES.indexOf(a.currency)-CURRENCIES.indexOf(b.currency)||a.day.localeCompare(b.day));
}
export function referenceAge(day:string, now:Date):number {
  return Math.floor((Date.parse(now.toISOString().slice(0,10)+"T00:00:00Z")-Date.parse(day+"T00:00:00Z"))/DAY);
}
// Verified dates from the ECB's published TARGET closure calendar, reviewed
// 2026-12-31. Out-of-range years deliberately do not imply a current observation.
export const ECB_CALENDAR = "https://www.ecb.europa.eu/ecb/contacts/working-hours/html/index.en.html";
const CLOSURES:Record<string,readonly string[]> = {
  "2026":["01-01","04-03","04-06","05-01","12-25","12-26"],
  "2027":["01-01","03-26","03-29","05-01","12-25","12-26"],
  "2028":["01-01","04-14","04-17","05-01","12-25","12-26"],
};
const PUBLICATION_MINUTE=16*60, GRACE_MINUTE=16*60+30; // Frankfurt civil time; grace is app policy, not an ECB assurance.
function targetOpen(day:string):boolean|null {
  const time=Date.parse(day+"T00:00:00Z"), year=day.slice(0,4);
  if(!/^\d{4}-\d{2}-\d{2}$/.test(day)||!Number.isFinite(time)||new Date(time).toISOString().slice(0,10)!==day||!Object.prototype.hasOwnProperty.call(CLOSURES,year))return null;
  const weekday=new Date(time).getUTCDay();
  return weekday!==0&&weekday!==6&&!CLOSURES[year].includes(day.slice(5));
}
function frankfurtClock(now:Date):{day:string,minute:number}|null{
  try{
    const parts=new Intl.DateTimeFormat("en-GB",{timeZone:"Europe/Berlin",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hourCycle:"h23"}).formatToParts(now);
    const p=Object.fromEntries(parts.map(({type,value})=>[type,value]));
    const minute=Number(p.hour)*60+Number(p.minute);
    if(!Number.isInteger(minute)||minute<0||minute>=1440)return null;
    return {day:`${p.year}-${p.month}-${p.day}`,minute};
  }catch{return null;}
}
export type ECBHeadlineState = "dated_reference"|"next_release_not_due"|"publication_window"|"scheduled_update_not_observed"|"calendar_unverified"|"invalid_observation"|"capture_expired"|"local_historical";
export function ecbHeadlineState(mode:ECBSnapshot["mode"],retrievedUtc:string,day:string,now:Date):ECBHeadlineState{
  if(mode!=="official_https")return "local_historical";
  const receipt=Date.parse(retrievedUtc),elapsed=now.getTime()-receipt;
  if(!Number.isFinite(elapsed)||elapsed<0||elapsed>15*60000)return "capture_expired";
  const clock=frankfurtClock(now), captured=frankfurtClock(new Date(receipt));
  if(!clock||!captured)return "calendar_unverified";
  const open=targetOpen(clock.day), observed=targetOpen(day);
  if(open===null||observed===null)return "calendar_unverified";
  // Never present a closed-day observation, a date beyond the capture, or
  // a future UTC date that the original decoder would have rejected.
  if(!observed||day>captured.day||day>new Date(receipt).toISOString().slice(0,10))return "invalid_observation";
  if(open&&day===clock.day)return "dated_reference";
  // Once today's normal window and explicit local grace have elapsed, a
  // missing expected observation must be withheld, not forward-filled.
  if(open&&clock.minute>=GRACE_MINUTE)return "scheduled_update_not_observed";
  let preceding=Date.parse(clock.day+"T00:00:00Z");
  for(let i=0;i<10;i++){
    preceding-=DAY;const prior=new Date(preceding).toISOString().slice(0,10), working=targetOpen(prior);
    if(working===null)return "calendar_unverified";
    if(working){
      if(day!==prior)return "scheduled_update_not_observed";
      return open&&clock.minute>=PUBLICATION_MINUTE?"publication_window":"next_release_not_due";
    }
  }
  return "calendar_unverified";
}
export async function fetchECB(signal:AbortSignal):Promise<ECBSnapshot>{
  const response=await fetch(ECB_URL,{method:"GET",credentials:"omit",cache:"no-store",referrerPolicy:"no-referrer",redirect:"error",signal});
  if(!response.ok||response.url!==ECB_URL||!/^text\/csv(?:\s*;|$)/i.test(response.headers.get("content-type")||""))fail("Official ECB endpoint unavailable or unexpected response.");
  const length=response.headers.get("content-length");
  if(length!==null&&(!/^\d+$/.test(length)||Number(length)>MAX_BYTES))fail("ECB response exceeds size limit.");
  if(!response.body)fail("ECB response stream unavailable.");
  const reader=response.body!.getReader(), chunks:Uint8Array[]=[];let size=0;
  try{
    while(true){const {value,done}=await reader.read();if(done)break;if(!value)continue;size+=value.length;if(size>MAX_BYTES)fail("ECB response exceeds size limit.");chunks.push(value);}
  }catch(e){await reader.cancel().catch(()=>undefined);throw e;}finally{reader.releaseLock();}
  const received=new Date(),raw=new Uint8Array(size);let offset=0;
  for(const chunk of chunks){raw.set(chunk,offset);offset+=chunk.length;}
  return snapshot(raw,received,"official_https");
}

async function snapshot(raw:Uint8Array,received:Date,mode:ECBSnapshot["mode"]):Promise<ECBSnapshot>{
  const rows=parseECB(raw,received);
  if(!globalThis.crypto?.subtle)fail("A secure context is required for source hashing.");
  const sha256=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",new Uint8Array(raw)))).map(x=>x.toString(16).padStart(2,"0")).join("");
  return {mode,retrievedUtc:received.toISOString(),sha256,raw,rows};
}
export async function reviewECBFile(raw:Uint8Array,expected:string):Promise<ECBSnapshot>{
  if(!/^[a-f0-9]{64}$/.test(expected))fail("Independent lowercase SHA-256 required.");
  const result=await snapshot(new Uint8Array(raw),new Date(),"local_pinned_csv");
  if(result.sha256!==expected)fail("Local ECB CSV digest mismatch.");
  return result;
}
