import {exactKeys,strictAggregateJson} from "./recipeJson";

/** Bounded local, read-only trade-tick replay. Not quote, execution or source authentication. */
export const TAPE_MAX_BYTES=384*1024;
export const TAPE_MAX_EVENTS=1600;
export type MarketGroup="crypto"|"us_equity"|"nepal_equity"|"index_reference";
type Instrument={id:string;market:MarketGroup;display:string;venue:string;source:string;kind:"trade"|"index_value";unit:string;decimals:number;firstSequence:number};
export type Tick={instrument:string;sequence:number;eventUtc:string;receivedUtc:string;priceTicks:string};
export type Tape={schema:"quantai.market-tape.v1";session:string;declaredMaxAgeSeconds:number;instruments:Instrument[];events:Tick[]};
export type TapeStatus="no_observation"|"within_declared_age"|"stale"|"sequence_gap"|"conflicting_duplicate"|"out_of_order";
export type TapeView={instrument:Instrument;status:TapeStatus;accepted:Tick[];eligible:number;duplicates:number;withheld:number;missingMinimum:number;ageSeconds:number|null};
const schema="quantai.market-tape.v1";
const markets=["crypto","us_equity","nepal_equity","index_reference"] as const;
function str(x:unknown,label:string,pattern:RegExp):string {
 if(typeof x!=="string"||!pattern.test(x)||x!==x.trim())throw Error("Invalid "+label+".");
 return x;
}
function integer(x:unknown,min:number,max:number,label:string):number {
 if(typeof x!=="number"||!Number.isSafeInteger(x)||x<min||x>max)throw Error("Invalid "+label+".");
 return x;
}
export function utcMillis(x:unknown):number {
 if(typeof x!=="string"||!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(x)||x.startsWith("0000"))throw Error("Canonical UTC seconds required.");
 const n=Date.parse(x);
 if(!Number.isFinite(n)||new Date(n).toISOString()!==x.slice(0,-1)+".000Z")throw Error("Invalid calendar timestamp.");
 return n;
}
const short=/^[A-Za-z0-9][A-Za-z0-9 &._:/()-]{0,63}$/;
const idPattern=/^[A-Za-z0-9][A-Za-z0-9._:-]{0,47}$/;
export function parseTape(raw:string):Tape {
 if(new TextEncoder().encode(raw).length>TAPE_MAX_BYTES)throw Error("Tape exceeds 384 KiB.");
 const obj=exactKeys(strictAggregateJson(raw),["schema","session","declaredMaxAgeSeconds","instruments","events"],"Tape");
 if(obj.schema!==schema)throw Error("Unsupported tape schema.");
 const session=str(obj.session,"session",idPattern);
 const age=integer(obj.declaredMaxAgeSeconds,1,86400,"declared age limit");
 if(!Array.isArray(obj.instruments)||!obj.instruments.length||obj.instruments.length>32)throw Error("Expected 1–32 instruments.");
 const seen=new Set<string>();
 const instruments=obj.instruments.map((value):Instrument=>{
  const r=exactKeys(value,["id","market","display","venue","source","kind","unit","decimals","firstSequence"],"Instrument");
  const id=str(r.id,"instrument ID",idPattern);
  if(seen.has(id))throw Error("Duplicate instrument ID."); seen.add(id);
  if(!markets.includes(r.market as MarketGroup))throw Error("Unsupported market class.");
  if(r.kind!==(r.market==="index_reference"?"index_value":"trade"))throw Error("Incompatible observation kind.");
  return {id,market:r.market as MarketGroup,display:str(r.display,"instrument display name",short),
   venue:str(r.venue,"venue",short),source:str(r.source,"source ID",idPattern),kind:r.kind as Instrument["kind"],unit:str(r.unit,"price unit",/^[A-Z][A-Z0-9]{1,11}$/),
   decimals:integer(r.decimals,0,8,"price decimals"),firstSequence:integer(r.firstSequence,1,Number.MAX_SAFE_INTEGER-1,"initial sequence")};
 });
 if(!Array.isArray(obj.events)||obj.events.length>TAPE_MAX_EVENTS)throw Error("Expected no more than 1,600 events.");
 let lastReceipt=-Infinity;
 const events=obj.events.map((value):Tick=>{
  const r=exactKeys(value,["instrument","sequence","eventUtc","receivedUtc","priceTicks"],"Event");
  const instrument=str(r.instrument,"instrument ID",idPattern);
  if(!seen.has(instrument))throw Error("Event references undeclared instrument.");
  const sequence=integer(r.sequence,1,Number.MAX_SAFE_INTEGER-1,"sequence");
  const event=utcMillis(r.eventUtc),receipt=utcMillis(r.receivedUtc);
  if(event>receipt)throw Error("Event occurs after its receipt.");
  if(receipt<lastReceipt)throw Error("Tape receipt clock reverses.");
  lastReceipt=receipt;
  const priceTicks=str(r.priceTicks,"price ticks",/^[1-9][0-9]{0,14}$/);
  return {instrument,sequence,eventUtc:r.eventUtc as string,receivedUtc:r.receivedUtc as string,priceTicks};
 });
 return {schema,session,declaredMaxAgeSeconds:age,instruments,events};
}
export function tapeSnapshot(tape:Tape,cutoffUtc:string):TapeView[] {
 const cutoff=utcMillis(cutoffUtc);
 return tape.instruments.map(instrument=>{
  const accepted:Tick[]=[],seen=new Map<number,Tick>();
  let status:TapeStatus="no_observation",duplicates=0,eligible=0,withheld=0,missingMinimum=0;
  let expected=instrument.firstSequence;
  for(const tick of tape.events){
   if(utcMillis(tick.receivedUtc)>cutoff)break;
   if(tick.instrument!==instrument.id)continue;
   eligible++;
   if(status==="sequence_gap"||status==="conflicting_duplicate"||status==="out_of_order"){withheld++;continue;}
   const known=seen.get(tick.sequence);
   if(known){
    if(known.eventUtc===tick.eventUtc&&known.priceTicks===tick.priceTicks){duplicates++;continue;}
    status="conflicting_duplicate";withheld++;continue;
   }
   if(tick.sequence!==expected){
    status=tick.sequence>expected?"sequence_gap":"out_of_order";
    missingMinimum=tick.sequence>expected?tick.sequence-expected:0;
    withheld++;continue;
   }
   if(accepted.length&&utcMillis(tick.eventUtc)<utcMillis(accepted[accepted.length-1].eventUtc)){
    status="out_of_order";withheld++;continue;
   }
   accepted.push(tick);seen.set(tick.sequence,tick);expected++;status="within_declared_age";
  }
  const ageSeconds=accepted.length?(cutoff-utcMillis(accepted[accepted.length-1].eventUtc))/1000:null;
  if(status==="within_declared_age"&&ageSeconds!==null&&ageSeconds>tape.declaredMaxAgeSeconds)status="stale";
  return {instrument,status,accepted,eligible,duplicates,withheld,missingMinimum,ageSeconds};
 });
}
export function formatTicks(ticks:string,decimals:number):string {
 const s=ticks.padStart(decimals+1,"0");
 return decimals?s.slice(0,-decimals)+"."+s.slice(-decimals):s;
}
const base=Date.UTC(2026,0,2,12,0);
const utc=(s:number)=>new Date(base+s*1000).toISOString().replace(".000Z","Z");
export function generatedTape():Tape {
 const instruments:Instrument[]=[
  {id:"DEMO-BTC",market:"crypto",display:"Bitcoin-style demo",venue:"FICTIONAL-A",source:"GENERATED",kind:"trade",unit:"USD",decimals:2,firstSequence:1},
  {id:"DEMO-US",market:"us_equity",display:"US equity demo",venue:"FICTIONAL-B",source:"GENERATED",kind:"trade",unit:"USD",decimals:2,firstSequence:1},
  {id:"DEMO-NP",market:"nepal_equity",display:"Nepal equity demo",venue:"FICTIONAL-C",source:"GENERATED",kind:"trade",unit:"NPR",decimals:2,firstSequence:1},
  {id:"DEMO-IDX",market:"index_reference",display:"S&P-style index demo",venue:"FICTIONAL-D",source:"GENERATED",kind:"index_value",unit:"POINTS",decimals:2,firstSequence:1},
 ];
 const paths=[[9100000,9101400,9098800,9103000,9104900,9102000,9107000,9109000],
 [21100,21125,21070,21180,21120,21250,21230,21290],
 [53000,53100,52900,53200,53300],[603000,603030,602900,603120,603200,603250,603190,603310]];
 const events:Tick[]=[];
 for(let i=0;i<8;i++)for(let j=0;j<instruments.length;j++){
  if(i>=paths[j].length)continue;
  const tick={instrument:instruments[j].id,sequence:i+1+(j===1&&i>=5?1:0),eventUtc:utc(i*10),receivedUtc:utc(i*10+2),priceTicks:String(paths[j][i])};
  events.push(tick);
  if(i===3&&j===0)events.push({...tick,receivedUtc:utc(i*10+2)});
 }
 return parseTape(JSON.stringify({schema,session:"generated-replay",declaredMaxAgeSeconds:25,instruments,events}));
}
export function tapeCutoffs(tape:Tape):string[] {
 const receipts=Array.from(new Set(tape.events.map(e=>e.receivedUtc)));
 if(!receipts.length)return [];
 const last=utcMillis(receipts[receipts.length-1]);
 const stale=new Date(last+tape.declaredMaxAgeSeconds*1000+1000);
 // Avoid manufacturing a timestamp outside the canonical four-digit year.
 if(stale.getUTCFullYear()<=9999)receipts.push(stale.toISOString().replace(".000Z","Z"));
 return receipts;
}
