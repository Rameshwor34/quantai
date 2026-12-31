// Bounded private source review. A matching supplied digest never authenticates origin.
export const TREASURY_MAX_BYTES = 512 * 1024;
export const TREASURY_DOCS = "https://home.treasury.gov/developer-notice-xml-changes";
export const TREASURY_POLICY = "https://home.treasury.gov/subfooter/site-policies-and-notices";
export const TREASURY_TABLE = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve";
const BASE = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml";
const ID = BASE+"-item?data=daily_treasury_yield_curve";
export const treasuryYearUrl = (year:number) => BASE+"?data=daily_treasury_yield_curve&field_tdr_date_value="+year;
const A="http://www.w3.org/2005/Atom", D="http://schemas.microsoft.com/ado/2007/08/dataservices", M="http://schemas.microsoft.com/ado/2007/08/dataservices/metadata";
export const TENORS = [
 ["BC_1MONTH","1 mo",1],["BC_1_5MONTH","1.5 mo",1.5],["BC_2MONTH","2 mo",2],["BC_3MONTH","3 mo",3],["BC_4MONTH","4 mo",4],["BC_6MONTH","6 mo",6],["BC_1YEAR","1 yr",12],["BC_2YEAR","2 yr",24],["BC_3YEAR","3 yr",36],["BC_5YEAR","5 yr",60],["BC_7YEAR","7 yr",84],["BC_10YEAR","10 yr",120],["BC_20YEAR","20 yr",240],["BC_30YEAR","30 yr",360],
] as const;
type Key=typeof TENORS[number][0];
export type CurveRow={day:string; ticks:Record<Key,number|null>};
export type CurveReview={year:number;rows:CurveRow[];sha256:string;bytes:number};
const requireThat=(condition:unknown,message:string)=>{if(!condition)throw Error(message);};
function children(e:Element,ns:string,local:string){return Array.from(e.children).filter(x=>x.namespaceURI===ns&&x.localName===local);}
function one(e:Element,ns:string,local:string){const a=children(e,ns,local);requireThat(a.length===1,"Invalid Treasury XML structure: "+local);return a[0];}
function scalar(e:Element){requireThat(e.children.length===0,"Nested value rejected.");return e.textContent??"";}
function dateLabel(raw:string,year:number,today:string){requireThat(/^\d{4}-\d{2}-\d{2}T00:00:00$/.test(raw),"Invalid quote date format.");const day=raw.slice(0,10),stamp=new Date(day+"T00:00:00Z");requireThat(Number.isFinite(+stamp)&&stamp.toISOString().slice(0,10)===day&&day.startsWith(year+"-")&&day<=today&&![0,6].includes(stamp.getUTCDay()),"Invalid, future, weekend or wrong-year quote date.");return day;}
function tick(e:Element){requireThat(e.getAttributeNS(M,"type")==="Edm.Double"&&!e.hasAttributeNS(M,"null"),"Unexpected or null yield type.");const v=scalar(e);requireThat(/^(?:0|[1-9]\d?)(?:\.\d{1,2})?$/.test(v),"Invalid annual yield precision or range.");const [w,f=""]=v.split(".");return Number(w)*100+Number(f.padEnd(2,"0"));}
export function tenYearTwoYear(row:CurveRow){const a=row.ticks.BC_10YEAR,b=row.ticks.BC_2YEAR;return a===null||b===null?null:a-b;}
export function formatYield(value:number|null){return value===null?"Missing":(value/100).toFixed(2)+"%";}
export async function reviewTreasuryCurve(raw:Uint8Array,pin:string,year:number,now=new Date()):Promise<CurveReview>{
 requireThat(raw.length>0&&raw.length<=TREASURY_MAX_BYTES&&/^[a-f0-9]{64}$/.test(pin),"Bounded XML and independent SHA-256 required.");
 const hash=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",new Uint8Array(raw)))).map(x=>x.toString(16).padStart(2,"0")).join("");
 requireThat(hash===pin,"Independent SHA-256 digest mismatch.");
 const text=new TextDecoder("utf-8",{fatal:true}).decode(raw);
 requireThat(!/<!|<\?(?!xml\s)/i.test(text),"DTD, comments, entities and processing instructions rejected.");
 const doc=new DOMParser().parseFromString(text,"application/xml"),root=doc.documentElement;
 requireThat(root.namespaceURI===A&&root.localName==="feed"&&!doc.getElementsByTagName("parsererror").length,"Expected Treasury Atom XML feed.");
 requireThat(scalar(one(root,A,"title"))==="DailyTreasuryYieldCurveRateData"&&scalar(one(root,A,"id"))===ID,"Wrong Treasury source series.");
 const entries=children(root,A,"entry");
 requireThat(entries.length>0&&entries.length<=262&&Array.from(root.children).every(e=>e.namespaceURI===A&&["title","id","updated","link","entry"].includes(e.localName)),"Unexpected or oversized Treasury feed.");
 requireThat(children(root,A,"link").length===1&&one(root,A,"link").getAttribute("rel")==="self","Paged or unexpected link rejected.");
 const today=new Intl.DateTimeFormat("en-CA",{timeZone:"America/New_York",year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(now);
 const part=(key:string)=>today.find(p=>p.type===key)?.value;
 const maxDay=part("year")+"-"+part("month")+"-"+part("day");
 requireThat(Number.isInteger(year)&&year>=2025&&year<=Number(part("year")),"Only supported 2025-or-later observed years.");
 const ids=new Set<string>(),days=new Set<string>(),allowed=new Set<string>(["Id","NEW_DATE","BC_30YEARDISPLAY",...TENORS.map(t=>t[0])]);
 const rows=entries.map(entry=>{
  const content=one(entry,A,"content"),props=one(content,M,"properties");
  requireThat(content.getAttribute("type")==="application/xml"&&content.children.length===1,"Invalid Treasury content structure.");
  const fields=Array.from(props.children);
  requireThat(fields.every(e=>e.namespaceURI===D&&allowed.has(e.localName))&&new Set(fields.map(e=>e.localName)).size===fields.length,"Unexpected or duplicate quote field.");
  const id=one(props,D,"Id"),idText=scalar(id),date=one(props,D,"NEW_DATE");
  requireThat(id.getAttributeNS(M,"type")==="Edm.Int32"&&/^[1-9]\d{0,9}$/.test(idText)&&!ids.has(idText)&&scalar(one(entry,A,"id"))===ID+"&id="+idText,"Invalid or duplicate entry identity.");
  requireThat(date.getAttributeNS(M,"type")==="Edm.DateTime","Invalid date field type.");
  const day=dateLabel(scalar(date),year,maxDay);requireThat(!days.has(day),"Duplicate quote date.");ids.add(idText);days.add(day);
  const ticks=Object.fromEntries(TENORS.map(([key])=>{const list=children(props,D,key);return [key,list.length?tick(list[0]):null];})) as Record<Key,number|null>;
  const disp=children(props,D,"BC_30YEARDISPLAY");
  requireThat(disp.length?(ticks.BC_30YEAR!==null&&tick(disp[0])===ticks.BC_30YEAR):ticks.BC_30YEAR===null,"30-year display discrepancy.");
  requireThat(Object.values(ticks).some(x=>x!==null),"Empty yield row.");
  return {day,ticks};
 }).sort((a,b)=>a.day.localeCompare(b.day));
 return {rows,sha256:hash,bytes:raw.length,year};
}
