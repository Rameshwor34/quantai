// NRB-format daily reference observations. Private local file only; never a stream or quote.
import {exactKeys} from "./recipeJson";
import {strictPortfolioJson} from "./privatePortfolioIntake";
export const NRB_MAX_BYTES=128*1024, NRB_DOCS="https://www.nrb.org.np/api-docs-v1/",NRB_TABLE="https://www.nrb.org.np/forex/";
export const NRB_UNITS:Readonly<Record<string,number>>=Object.freeze({INR:100,USD:1,EUR:1,GBP:1,CHF:1,AUD:1,CAD:1,SGD:1,JPY:10,CNY:1,SAR:1,QAR:1,THB:1,AED:1,MYR:1,KRW:100,SEK:1,DKK:1,HKD:1,KWD:1,BHD:1,OMR:1});
type Quote={unit:number,buy:string,sell:string,buy_ticks:number,sell_ticks:number};
export type NRBRow={day:string,published:string,modified:string,quotes:Record<string,Quote>};
export type NRBView={from:string,to:string,rows:NRBRow[],quote_count:number,missing_days:string[]};
export type NRBReview=NRBView&{sha256:string,bytes:number};
const DAY=86400000;
function need(x:unknown,msg:string):asserts x{if(!x)throw Error(msg);}
const fields=(v:unknown,keys:string)=>exactKeys(v,keys.split(" "),"NRB response");
function dateLabel(v:unknown):string{
 need(typeof v==="string"&&/^20\d{2}-\d{2}-\d{2}$/.test(v),"Invalid NRB date label.");
 const t=new Date(v+"T00:00:00Z");need(Number.isFinite(t.getTime())&&t.toISOString().slice(0,10)===v,"Invalid NRB calendar date.");return v;
}
function civil(v:unknown,today:string):string{
 need(typeof v==="string"&&/^20\d{2}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$/.test(v),"Invalid source civil clock.");
 const iso=v.replace(" ","T")+"Z",t=new Date(iso);
 need(Number.isFinite(t.getTime())&&t.toISOString()===iso.slice(0,-1)+".000Z"&&v.slice(0,10)<=today,"Invalid or future source civil clock.");
 return v; // Labels only: no timezone/availability inferred.
}
function integer(v:unknown,lo:number,hi:number):number{
 need(typeof v==="number"&&Number.isSafeInteger(v)&&v>=lo&&v<=hi,"Invalid bounded NRB integer.");return v;
}
function price(v:unknown):number{
 need(typeof v==="string"&&/^(?:0|[1-9]\d{0,6})\.\d{2}$/.exec(v)?.[0]===v,"Invalid exact NRB decimal price.");return Number(v.replace(".",""));
}
export function kathmanduDay(now:Date):string{
 need(Number.isFinite(now.getTime()),"Invalid review clock.");
 const parts=new Intl.DateTimeFormat("en-GB",{timeZone:"Asia/Kathmandu",year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(now);
 const p=Object.fromEntries(parts.map(({type,value})=>[type,value]));return dateLabel(p.year+"-"+p.month+"-"+p.day);
}
export function parseNRB(raw:Uint8Array,now:Date):NRBView{
 need(raw.length>0&&raw.length<=NRB_MAX_BYTES,"NRB response outside 128 KiB bounds.");
 const today=kathmanduDay(now),o=fields(strictPortfolioJson(raw),"status errors params data pagination");
 need(fields(o.status,"code").code===200&&fields(o.errors,"validation").validation===null,"NRB success response required.");
 const p=fields(o.params,"date from to post_type per_page page slug q");
 need(["date","post_type","slug","q"].every(k=>p[k]===null)&&p.page==="1"&&typeof p.per_page==="string"&&/^(?:[1-9]\d?|100)$/.exec(p.per_page)?.[0]===p.per_page,"Unexpected NRB request parameters.");
 const from=dateLabel(p.from),to=dateLabel(p.to);
 const start=Date.parse(from+"T00:00:00Z"),span=(Date.parse(to+"T00:00:00Z")-start)/DAY+1;
 need(span>=1&&span<=31&&to<=today&&Number(p.per_page)>=span,"Invalid or future NRB request range.");
 const payload=fields(o.data,"payload").payload;
 need(Array.isArray(payload)&&payload.length>=1&&payload.length<=span,"Invalid NRB payload size.");
 const pg=fields(o.pagination,"page pages per_page total links"),links=fields(pg.links,"prev next");
 need(integer(pg.page,1,1)===integer(pg.pages,1,1)&&integer(pg.per_page,1,100)===Number(p.per_page)&&integer(pg.total,1,span)===payload.length&&links.prev===null&&links.next===null,"Incomplete or inconsistent NRB pagination.");
 let prior="",count=0;
 const rows:NRBRow[]=payload.map(v=>{
  const item=fields(v,"date published_on modified_on rates"),day=dateLabel(item.date);
  need(day>=from&&day<=to&&day>prior,"Duplicate, disordered or out-of-range NRB date.");prior=day;
  const published=civil(item.published_on,today),modified=civil(item.modified_on,today);
  need(Array.isArray(item.rates)&&item.rates.length>=1&&item.rates.length<=Object.keys(NRB_UNITS).length,"Invalid NRB rate count.");
  const quotes:Record<string,Quote>=Object.create(null);
  for(const value of item.rates){
   const rate=fields(value,"currency buy sell"),curr=fields(rate.currency,"iso3 name unit"),code=curr.iso3;
   need(typeof code==="string"&&Object.prototype.hasOwnProperty.call(NRB_UNITS,code)&&!Object.prototype.hasOwnProperty.call(quotes,code),"Unknown or duplicate currency.");
   const unit=integer(curr.unit,1,100);need(unit===NRB_UNITS[code],"Unexpected currency quote unit.");
   need(typeof curr.name==="string"&&/^[A-Za-z][A-Za-z .()'-]{0,63}$/.exec(curr.name)?.[0]===curr.name,"Unexpected currency name format.");
   const buy=price(rate.buy),sell=price(rate.sell);need(buy>0&&buy<=sell,"Nonpositive or crossed NRB rates.");
   quotes[code]={unit,buy:rate.buy as string,sell:rate.sell as string,buy_ticks:buy*(100/unit),sell_ticks:sell*(100/unit)};
   count++;
  }
  return {day,published,modified,quotes};
 });
 const observed=new Set(rows.map(r=>r.day)),missing_days=[];
 for(let i=0;i<span;i++){const day=new Date(start+i*DAY).toISOString().slice(0,10);if(!observed.has(day))missing_days.push(day);}
 return {from,to,rows,quote_count:count,missing_days};
}
export function formatNRBTicks(ticks:number):string{
 need(Number.isSafeInteger(ticks),"Invalid normalized tick value.");
 const s=String(Math.abs(ticks)).padStart(5,"0");return (ticks<0?"-":"")+s.slice(0,-4)+"."+s.slice(-4);
}
export async function reviewNRB(raw:Uint8Array,pin:string,now=new Date()):Promise<NRBReview>{
 need(raw.length>0&&raw.length<=NRB_MAX_BYTES&&pin.length===64&&/^[a-f0-9]{64}$/.test(pin),"Bounded file and independent SHA-256 required.");
 need(globalThis.crypto?.subtle,"Secure context needed for SHA-256.");
 const sha256=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",new Uint8Array(raw)))).map(v=>v.toString(16).padStart(2,"0")).join("");
 need(sha256===pin,"Local NRB JSON digest mismatch.");
 return {...parseNRB(raw,now),sha256,bytes:raw.length};
}
