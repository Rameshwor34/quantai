/** Portable local review evidence. Integrity is not authentication or execution authorization. */
import {EMPTY_TICKET,reviewTicket,type TicketInput} from "./tradeTicket";
import {simulateDisplayedMatch} from "./ticketMatch";

export const MAX_TICKET_RECEIPT_BYTES=16_384;
const SCHEMA="quantai.local-ticket-review.v1";
export type SourceKind="fictional_demo"|"user_declared";
type ReviewSource={kind:SourceKind; venue:string; sourceLabel:string};
export type ReceiptInput={
  ticket:TicketInput; depth:string; reviewedAtMs:number; source:ReviewSource;
};
const keys=Object.keys(EMPTY_TICKET) as (keyof TicketInput)[];
const allowed=(s:unknown,max:number):s is string=>typeof s==="string"&&s.length<=max&&!/[\x00-\x1f\x7f]/.test(s);
function exactRecord(v:unknown,fields:readonly string[]):v is Record<string,unknown>{
  return v!==null&&typeof v==="object"&&!Array.isArray(v)&&Object.keys(v).length===fields.length&&fields.every(k=>Object.prototype.hasOwnProperty.call(v,k));
}
function checkedInput(input:unknown):ReceiptInput{
  if(!exactRecord(input,["ticket","depth","reviewedAtMs","source"]))throw Error("Receipt input schema mismatch.");
  const {ticket,source,depth,reviewedAtMs}=input;
  if(!exactRecord(ticket,keys)||!exactRecord(source,["kind","venue","sourceLabel"]))throw Error("Receipt fields do not match the supported schema.");
  if(ticket.side!=="buy"&&ticket.side!=="sell"||typeof ticket.halted!=="boolean")throw Error("Invalid ticket side or halt input.");
  for(const k of keys){if(k!=="side"&&k!=="halted"&&!allowed(ticket[k],32))throw Error("Invalid ticket field.");}
  if(!allowed(depth,12)||!allowed(source.venue,32)||!allowed(source.sourceLabel,64)||
     (source.kind!=="fictional_demo"&&source.kind!=="user_declared"))throw Error("Invalid source or depth.");
  if(typeof reviewedAtMs!=="number"||!Number.isSafeInteger(reviewedAtMs)||reviewedAtMs<0||reviewedAtMs>8_640_000_000_000_000)throw Error("Invalid review timestamp.");
  return {ticket:Object.fromEntries(keys.map(k=>[k,ticket[k]])) as TicketInput,
    depth,reviewedAtMs,source:{kind:source.kind,venue:source.venue,sourceLabel:source.sourceLabel}};
}
function monetary(v:bigint|null):string|null{return v===null?null:v.toString();}
function payload(input:ReceiptInput){
  const review=reviewTicket(input.ticket,input.reviewedAtMs);
  const match=simulateDisplayedMatch(input.ticket,input.depth,input.reviewedAtMs);
  return {
    schema:SCHEMA,input,
    outcome:{blockers:review.blockers,cautions:review.cautions,notionalCents:monetary(review.notionalCents),
      feeCents:monetary(review.feeCents),cashAfterCents:monetary(review.cashAfterCents),
      unitsAfter:monetary(review.unitsAfter),quoteAgeSeconds:review.quoteAgeSeconds,captureLagSeconds:review.captureLagSeconds,marketable:review.marketable},
    match:{state:match.state,reason:match.reason,filledUnits:match.filledUnits.toString(),
      remainingUnits:monetary(match.remainingUnits),modeledPriceCents:monetary(match.modeledPriceCents),
      modeledPrincipalCents:monetary(match.modeledPrincipalCents)},
    scope:"Local hypothetical evidence only. Not an order, broker acceptance, authenticated quote, or investment recommendation.",
  };
}
async function hash(s:string):Promise<string>{
  if(!globalThis.crypto?.subtle)throw Error("SHA-256 is unavailable in this browser context.");
  const bytes=await globalThis.crypto.subtle.digest("SHA-256",new TextEncoder().encode(s));
  return Array.from(new Uint8Array(bytes)).map(v=>v.toString(16).padStart(2,"0")).join("");
}
export async function makeTicketReceipt(raw:ReceiptInput):Promise<string>{
  const body=payload(checkedInput(raw));
  const result=JSON.stringify({body,sha256:await hash(JSON.stringify(body))});
  if(new TextEncoder().encode(result).length>MAX_TICKET_RECEIPT_BYTES)throw Error("Receipt exceeds size limit.");
  return result;
}
export async function verifyTicketReceipt(text:string){
  if(typeof text!=="string"||new TextEncoder().encode(text).length>MAX_TICKET_RECEIPT_BYTES)throw Error("Receipt exceeds size limit.");
  const parsed:unknown=JSON.parse(text);
  if(!exactRecord(parsed,["body","sha256"])||typeof parsed.sha256!=="string"||!/^[a-f0-9]{64}$/.test(parsed.sha256))throw Error("Unsupported receipt envelope.");
  if(!exactRecord(parsed.body,["schema","input","outcome","match","scope"])||parsed.body.schema!==SCHEMA)throw Error("Unsupported receipt version.");
  const body=payload(checkedInput(parsed.body.input));
  const digest=await hash(JSON.stringify(body));
  // Exact canonical bytes reject duplicate keys, extra fields, and altered derived values.
  if(digest!==parsed.sha256||JSON.stringify({body,sha256:digest})!==text)throw Error("Receipt content or derived review differs.");
  return {digest,body};
}
