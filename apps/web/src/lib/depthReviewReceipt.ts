/** Separate ladder evidence; the nested v1 ticket receipt remains unchanged. */
import {MAX_DEPTH_LEVELS,sweepDeclaredDepth,type DepthLevel} from "./depthSweep";
import {simulateDisplayedMatch} from "./ticketMatch";
import {makeTicketReceipt,verifyTicketReceipt,type ReceiptInput} from "./tradeReviewReceipt";

export const MAX_DEPTH_RECEIPT_BYTES=32_768;
const SCHEMA="quantai.local-depth-comparison.v1";
const SCOPE="Declared local price ladder only; neither market evidence nor an order, fill, or account record.";
export type DepthReceiptInput={review:ReceiptInput;levels:readonly DepthLevel[]};
function exact(v:unknown,keys:readonly string[]):v is Record<string,unknown>{
  return v!==null&&typeof v==="object"&&!Array.isArray(v)&&Object.keys(v).length===keys.length&&keys.every(k=>Object.prototype.hasOwnProperty.call(v,k));
}
function checkedLevels(raw:unknown):DepthLevel[]{
  if(!Array.isArray(raw)||raw.length<1||raw.length>MAX_DEPTH_LEVELS)throw Error("Invalid number of ladder levels.");
  return raw.map(x=>{
    if(!exact(x,["price","units"])||typeof x.price!=="string"||typeof x.units!=="string"||
      x.price.length>13||x.units.length>12||/[\x00-\x1f\x7f]/.test(x.price+x.units))throw Error("Invalid ladder level.");
    return {price:x.price,units:x.units};
  });
}
const decimal=(v:bigint|null)=>v===null?null:v.toString();
async function digest(text:string){
  if(!globalThis.crypto?.subtle)throw Error("SHA-256 is unavailable in this browser context.");
  const bytes=await globalThis.crypto.subtle.digest("SHA-256",new TextEncoder().encode(text));
  return Array.from(new Uint8Array(bytes)).map(x=>x.toString(16).padStart(2,"0")).join("");
}
async function bodyFor(ticketReceipt:string,rawLevels:unknown){
  const levels=checkedLevels(rawLevels);
  const verified=await verifyTicketReceipt(ticketReceipt);
  const {ticket,depth,reviewedAtMs}=verified.body.input;
  if(depth!==levels[0].units)throw Error("The top depth differs from the nested ticket receipt.");
  const result=sweepDeclaredDepth(ticket,levels,reviewedAtMs);
  const top=simulateDisplayedMatch(ticket,depth,reviewedAtMs);
  const comparable=result.state!=="blocked"&&top.state!=="blocked";
  const body={schema:SCHEMA,ticketReceipt,levels,outcome:{
    state:result.state,reason:result.reason,filledUnits:result.filledUnits.toString(),
    remainingUnits:decimal(result.remainingUnits),principalCents:decimal(result.principalCents),
    feeCents:decimal(result.feeCents),settledCashAfterCents:decimal(result.settledCashAfterCents),
    availableUnitsAfter:decimal(result.availableUnitsAfter),improvementCents:decimal(result.improvementCents),
    fills:result.fills.map(f=>({priceCents:f.priceCents.toString(),units:f.units.toString(),principalCents:f.principalCents.toString()})),
    topOnlyUnits:comparable?top.filledUnits.toString():null,
    additionalUnits:comparable?(result.filledUnits-top.filledUnits).toString():null,
  },scope:SCOPE};
  return {body,review:verified.body.input};
}
export async function makeDepthReceipt(input:DepthReceiptInput):Promise<string>{
  const levels=checkedLevels(input.levels);
  // Snapshot inputs before the first asynchronous operation; the nested depth is the actual ladder top.
  const ticketReceipt=await makeTicketReceipt({...input.review,depth:levels[0].units});
  const {body}=await bodyFor(ticketReceipt,levels);
  const text=JSON.stringify({body,sha256:await digest(JSON.stringify(body))});
  if(new TextEncoder().encode(text).length>MAX_DEPTH_RECEIPT_BYTES)throw Error("Ladder receipt exceeds size limit.");
  return text;
}
export async function verifyDepthReceipt(text:string){
  if(typeof text!=="string"||new TextEncoder().encode(text).length>MAX_DEPTH_RECEIPT_BYTES)throw Error("Ladder receipt exceeds size limit.");
  const parsed:unknown=JSON.parse(text);
  if(!exact(parsed,["body","sha256"])||typeof parsed.sha256!=="string"||!/^[a-f0-9]{64}$/.test(parsed.sha256)||
    !exact(parsed.body,["schema","ticketReceipt","levels","outcome","scope"])||parsed.body.schema!==SCHEMA||
    typeof parsed.body.ticketReceipt!=="string")throw Error("Unsupported ladder receipt envelope.");
  const {body,review}=await bodyFor(parsed.body.ticketReceipt,parsed.body.levels);
  const sha256=await digest(JSON.stringify(body));
  if(sha256!==parsed.sha256||JSON.stringify({body,sha256})!==text)throw Error("Ladder receipt content or derived replay differs.");
  return {body,sha256,review};
}
