/** Exact M1080 offline fixture receipt viewer; never accepts orders or unpinned data. */
import { sha256 } from "./externalStrategyValidation";

export const PAPER_PIN = "3f9c08adaa18c0218f03ce62f0974cfb08006a66d885691b45389bbe36276bcf";
export const PAPER_FIXTURE_FILE_PIN = "fb7d33f640822765698316d6fa080d3ca1e7ea7cefc819e7606229a9455e8e8a";
export const PAPER_FIXTURE_BODY_PIN = "431f08b6d7e748ef13367115a0a4aa99e106c0ddd48380de0ae6cfde9c536480";
export const PAPER_MAX_BYTES = 128*1024;
export const PAPER_SCOPE = "Offline fixture-only paper simulation; supplied quotes and capacities are not independently authenticated market data. No network, broker, live orders, actual fill quality or investment performance claims.";
// Exact aggregate receipt from the M1080 replay, including its terminal LF, not raw fixture or journal.
const EMBEDDED = "eyJmaXh0dXJlX3NoYTI1NiI6IjQzMWYwOGI2ZDdlNzQ4ZWYxMzM2NzExNWEwYTRhYTk5ZTEwNmMwZGRkNDgzODBkZTBhZTZjZmRlOWM1MzY0ODAiLCJtb2RlIjoib2ZmbGluZS1wYXBlciIsInJlY2VpcHRfc2hhMjU2IjoiNjA5ZjRlZjcyNDlmZjRiMDQ4YTc0OWM0YjY2MTc5MGM2MjczZWNkNTFlOWRlYTg0MjI1NDRmMzFkODM4MmEyMCIsInNjaGVtYSI6InF1YW50YWkucGFwZXIucmVjZWlwdC52MSIsInNjb3BlIjoiT2ZmbGluZSBmaXh0dXJlLW9ubHkgcGFwZXIgc2ltdWxhdGlvbjsgc3VwcGxpZWQgcXVvdGVzIGFuZCBjYXBhY2l0aWVzIGFyZSBub3QgaW5kZXBlbmRlbnRseSBhdXRoZW50aWNhdGVkIG1hcmtldCBkYXRhLiBObyBuZXR3b3JrLCBicm9rZXIsIGxpdmUgb3JkZXJzLCBhY3R1YWwgZmlsbCBxdWFsaXR5IG9yIGludmVzdG1lbnQgcGVyZm9ybWFuY2UgY2xhaW1zLiIsInN1bW1hcnkiOnsiYWxsX2hlbGRfbWFya3NfZnJlc2giOnRydWUsImNhbmNlbF9yZWplY3Rpb25zIjowLCJjYXNoX3Jlc2lkdWFsX2NlbnRzIjowLCJjbG9zZWRfdW5maWxsZWRfbG90cyI6NiwiZGlzdGluY3Rfb3JkZXJzIjo3LCJkdXBsaWNhdGVfY29tbWFuZHMiOjEsImVuZGluZ19iaWRfbmF2X2NlbnRzIjo5OTgwNywiZW5kaW5nX2Nhc2hfY2VudHMiOjk0OTU3LCJleHBpcmVkX29yZGVycyI6MSwiZmVlc19jZW50cyI6MzgsImZpbGxfZXZlbnRzIjo2LCJmaWxsZWRfbG90cyI6MTksImhhbHRlZCI6dHJ1ZSwiaGVsZF9pbnN0cnVtZW50X2NvdW50IjoxLCJpbml0aWFsX2Nhc2hfY2VudHMiOjEwMDAwMCwibWF4X3Bvc2l0aW9uX3Jlc2lkdWFsX2xvdHMiOjAsIm1heF9yZXNlcnZlZF9jYXNoX2NlbnRzIjoxNTAzMCwib2JzZXJ2YXRpb25zIjoxOCwib3Blbl91bmZpbGxlZF9sb3RzIjowLCJwcmluY2lwYWxfYnV5X2NlbnRzIjoxMTkwMCwicHJpbmNpcGFsX3NlbGxfY2VudHMiOjY4OTUsInJlamVjdGVkX2xvdHMiOjcsInJlcXVlc3RlZF9sb3RzIjozMiwicmVzZXJ2ZWRfY2FzaF9jZW50cyI6MCwicmlza19ibG9ja2VkX2J1eV9hdHRlbXB0cyI6MCwic3RhbGVfcXVvdGVzIjowLCJzdGF0ZXMiOnsiY2FuY2VsbGVkIjoyLCJleHBpcmVkIjoxLCJmaWxsZWQiOjIsIm9wZW4iOjAsInBhcnRpYWwiOjAsInJlamVjdGVkIjoyfX0sInRyYWplY3RvcnkiOlt7ImJpZF9uYXZfY2VudHMiOjEwMDAwMCwiY2FzaF9jZW50cyI6MTAwMDAwLCJldmVudF9vcmRpbmFsIjoxLCJmZWVzX2NlbnRzIjowLCJmaWxsZWRfbG90cyI6MCwiaGFsdGVkIjpmYWxzZSwib3Blbl9vcmRlcnMiOjAsInJlc2VydmVkX2Nhc2hfY2VudHMiOjB9LHsiYmlkX25hdl9jZW50cyI6MTAwMDAwLCJjYXNoX2NlbnRzIjoxMDAwMDAsImV2ZW50X29yZGluYWwiOjIsImZlZXNfY2VudHMiOjAsImZpbGxlZF9sb3RzIjowLCJoYWx0ZWQiOmZhbHNlLCJvcGVuX29yZGVycyI6MSwicmVzZXJ2ZWRfY2FzaF9jZW50cyI6MTAwMjB9LHsiYmlkX25hdl9jZW50cyI6MTAwMDAwLCJjYXNoX2NlbnRzIjoxMDAwMDAsImV2ZW50X29yZGluYWwiOjMsImZlZXNfY2VudHMiOjAsImZpbGxlZF9sb3RzIjowLCJoYWx0ZWQiOmZhbHNlLCJvcGVuX29yZGVycyI6MiwicmVzZXJ2ZWRfY2FzaF9jZW50cyI6MTUwMzB9LHsiYmlkX25hdl9jZW50cyI6OTk5NzYsImNhc2hfY2VudHMiOjk3OTk2LCJldmVudF9vcmRpbmFsIjo0LCJmZWVzX2NlbnRzIjo0LCJmaWxsZWRfbG90cyI6MiwiaGFsdGVkIjpmYWxzZSwib3Blbl9vcmRlcnMiOjIsInJlc2VydmVkX2Nhc2hfY2VudHMiOjEzMDI2fSx7ImJpZF9uYXZfY2VudHMiOjk5OTA4LCJjYXNoX2NlbnRzIjo5NDAyOCwiZXZlbnRfb3JkaW5hbCI6NSwiZmVlc19jZW50cyI6MTIsImZpbGxlZF9sb3RzIjo2LCJoYWx0ZWQiOmZhbHNlLCJvcGVuX29yZGVycyI6MiwicmVzZXJ2ZWRfY2FzaF9jZW50cyI6OTAxOH0seyJiaWRfbmF2X2NlbnRzIjo5OTgzNiwiY2FzaF9jZW50cyI6ODgwNzYsImV2ZW50X29yZGluYWwiOjYsImZlZXNfY2VudHMiOjI0LCJmaWxsZWRfbG90cyI6MTIsImhhbHRlZCI6ZmFsc2UsIm9wZW5fb3JkZXJzIjoxLCJyZXNlcnZlZF9jYXNoX2NlbnRzIjozMDA2fSx7ImJpZF9uYXZfY2VudHMiOjk5ODM2LCJjYXNoX2NlbnRzIjo4ODA3NiwiZXZlbnRfb3JkaW5hbCI6NywiZmVlc19jZW50cyI6MjQsImZpbGxlZF9sb3RzIjoxMiwiaGFsdGVkIjpmYWxzZSwib3Blbl9vcmRlcnMiOjAsInJlc2VydmVkX2Nhc2hfY2VudHMiOjB9LHsiYmlkX25hdl9jZW50cyI6OTk4MzYsImNhc2hfY2VudHMiOjg4MDc2LCJldmVudF9vcmRpbmFsIjo4LCJmZWVzX2NlbnRzIjoyNCwiZmlsbGVkX2xvdHMiOjEyLCJoYWx0ZWQiOmZhbHNlLCJvcGVuX29yZGVycyI6MSwicmVzZXJ2ZWRfY2FzaF9jZW50cyI6MH0seyJiaWRfbmF2X2NlbnRzIjo5OTg5MCwiY2FzaF9jZW50cyI6OTEwMjUsImV2ZW50X29yZGluYWwiOjksImZlZXNfY2VudHMiOjMwLCJmaWxsZWRfbG90cyI6MTUsImhhbHRlZCI6ZmFsc2UsIm9wZW5fb3JkZXJzIjoxLCJyZXNlcnZlZF9jYXNoX2NlbnRzIjowfSx7ImJpZF9uYXZfY2VudHMiOjk5ODkwLCJjYXNoX2NlbnRzIjo5MTAyNSwiZXZlbnRfb3JkaW5hbCI6MTAsImZlZXNfY2VudHMiOjMwLCJmaWxsZWRfbG90cyI6MTUsImhhbHRlZCI6ZmFsc2UsIm9wZW5fb3JkZXJzIjoxLCJyZXNlcnZlZF9jYXNoX2NlbnRzIjowfSx7ImJpZF9uYXZfY2VudHMiOjk5ODkwLCJjYXNoX2NlbnRzIjo5MTAyNSwiZXZlbnRfb3JkaW5hbCI6MTEsImZlZXNfY2VudHMiOjMwLCJmaWxsZWRfbG90cyI6MTUsImhhbHRlZCI6ZmFsc2UsIm9wZW5fb3JkZXJzIjoxLCJyZXNlcnZlZF9jYXNoX2NlbnRzIjowfSx7ImJpZF9uYXZfY2VudHMiOjk5ODgyLCJjYXNoX2NlbnRzIjo5NDk1NywiZXZlbnRfb3JkaW5hbCI6MTIsImZlZXNfY2VudHMiOjM4LCJmaWxsZWRfbG90cyI6MTksImhhbHRlZCI6ZmFsc2UsIm9wZW5fb3JkZXJzIjowLCJyZXNlcnZlZF9jYXNoX2NlbnRzIjowfSx7ImJpZF9uYXZfY2VudHMiOjk5ODgyLCJjYXNoX2NlbnRzIjo5NDk1NywiZXZlbnRfb3JkaW5hbCI6MTMsImZlZXNfY2VudHMiOjM4LCJmaWxsZWRfbG90cyI6MTksImhhbHRlZCI6ZmFsc2UsIm9wZW5fb3JkZXJzIjoxLCJyZXNlcnZlZF9jYXNoX2NlbnRzIjoyMDA0fSx7ImJpZF9uYXZfY2VudHMiOjk5ODA3LCJjYXNoX2NlbnRzIjo5NDk1NywiZXZlbnRfb3JkaW5hbCI6MTQsImZlZXNfY2VudHMiOjM4LCJmaWxsZWRfbG90cyI6MTksImhhbHRlZCI6ZmFsc2UsIm9wZW5fb3JkZXJzIjowLCJyZXNlcnZlZF9jYXNoX2NlbnRzIjowfSx7ImJpZF9uYXZfY2VudHMiOjk5ODA3LCJjYXNoX2NlbnRzIjo5NDk1NywiZXZlbnRfb3JkaW5hbCI6MTUsImZlZXNfY2VudHMiOjM4LCJmaWxsZWRfbG90cyI6MTksImhhbHRlZCI6ZmFsc2UsIm9wZW5fb3JkZXJzIjoxLCJyZXNlcnZlZF9jYXNoX2NlbnRzIjoxMDAyfSx7ImJpZF9uYXZfY2VudHMiOjk5ODA3LCJjYXNoX2NlbnRzIjo5NDk1NywiZXZlbnRfb3JkaW5hbCI6MTYsImZlZXNfY2VudHMiOjM4LCJmaWxsZWRfbG90cyI6MTksImhhbHRlZCI6dHJ1ZSwib3Blbl9vcmRlcnMiOjAsInJlc2VydmVkX2Nhc2hfY2VudHMiOjB9LHsiYmlkX25hdl9jZW50cyI6OTk4MDcsImNhc2hfY2VudHMiOjk0OTU3LCJldmVudF9vcmRpbmFsIjoxNywiZmVlc19jZW50cyI6MzgsImZpbGxlZF9sb3RzIjoxOSwiaGFsdGVkIjp0cnVlLCJvcGVuX29yZGVycyI6MCwicmVzZXJ2ZWRfY2FzaF9jZW50cyI6MH0seyJiaWRfbmF2X2NlbnRzIjo5OTgwNywiY2FzaF9jZW50cyI6OTQ5NTcsImV2ZW50X29yZGluYWwiOjE4LCJmZWVzX2NlbnRzIjozOCwiZmlsbGVkX2xvdHMiOjE5LCJoYWx0ZWQiOnRydWUsIm9wZW5fb3JkZXJzIjowLCJyZXNlcnZlZF9jYXNoX2NlbnRzIjowfV19Cg==";
export function demoPaperBytes():Uint8Array {return Uint8Array.from(atob(EMBEDDED),c=>c.charCodeAt(0));}
const SUMMARY_INTS = [
  "observations","distinct_orders","requested_lots","filled_lots","rejected_lots","closed_unfilled_lots","open_unfilled_lots",
  "fill_events","expired_orders","duplicate_commands","stale_quotes","risk_blocked_buy_attempts","cancel_rejections",
  "initial_cash_cents","ending_cash_cents","principal_buy_cents","principal_sell_cents","fees_cents","reserved_cash_cents",
  "max_reserved_cash_cents","held_instrument_count","cash_residual_cents","max_position_residual_lots"
] as const;
const STATES = ["cancelled","expired","filled","open","partial","rejected"] as const;
const TRAJECTORY_INTS = ["event_ordinal","cash_cents","reserved_cash_cents","filled_lots","fees_cents","open_orders"] as const;
type State = typeof STATES[number];
export type Summary = Record<typeof SUMMARY_INTS[number],number> & {
  states:Record<State,number>; halted:boolean; all_held_marks_fresh:boolean; ending_bid_nav_cents:number|null
};
export type Snapshot = Record<typeof TRAJECTORY_INTS[number],number> & {bid_nav_cents:number|null;halted:boolean};
export type PaperBody = {
  schema:"quantai.paper.receipt.v1";mode:"offline-paper";scope:string;fixture_sha256:string;summary:Summary;trajectory:Snapshot[];
};
export type PaperReceipt = PaperBody & {receipt_sha256:string};
export type VerifiedPaper = {receipt:PaperReceipt;file_sha256:string;byte_count:number;text:string};

function fail(msg:string):never {throw Error(msg);}
function exactKeys(x:unknown,keys:readonly string[]):Record<string,unknown> {
  if(!x||typeof x!=="object"||Array.isArray(x)) fail("Expected exact aggregate object.");
  const o=x as Record<string,unknown>,expected=[...keys].sort(),observed=Object.keys(o).sort();
  if(expected.length!==observed.length||expected.some((k,i)=>k!==observed[i])) fail("Unexpected aggregate fields.");
  return o;
}
function uint(x:unknown):number {
  if(typeof x!=="number"||!Number.isSafeInteger(x)||x<0) fail("Expected nonnegative exact integer.");
  return x;
}
function nullableUInt(x:unknown):number|null { return x===null?null:uint(x); }
function bool(x:unknown):boolean { if(typeof x!=="boolean") fail("Expected boolean.");return x; }
function hex(x:unknown):string{if(typeof x!=="string"||!/^[0-9a-f]{64}$/.test(x))fail("Invalid SHA-256 field.");return x;}
function sum(xs:number[]):bigint{return xs.reduce((s,v)=>s+BigInt(v),0n);}
function invariant(ok:boolean,msg:string):void{if(!ok)fail(msg);}
export function canonicalPaper(value:unknown):string {
  if(value===null||typeof value==="boolean"||typeof value==="string")return JSON.stringify(value);
  if(typeof value==="number")return JSON.stringify(uint(value));
  if(Array.isArray(value))return "["+value.map(canonicalPaper).join(",")+"]";
  if(value&&typeof value==="object"){
    const o=value as Record<string,unknown>;
    return "{"+Object.keys(o).sort().map(k=>JSON.stringify(k)+":"+canonicalPaper(o[k])).join(",")+"}";
  }
  return fail("Invalid aggregate JSON value.");
}
export function validatePaperObject(value:unknown):PaperReceipt{
  const r=exactKeys(value,["schema","mode","scope","fixture_sha256","summary","trajectory","receipt_sha256"]);
  invariant(r.schema==="quantai.paper.receipt.v1"&&r.mode==="offline-paper"&&r.scope===PAPER_SCOPE,"Unsupported synthetic receipt scope.");
  invariant(hex(r.fixture_sha256)===PAPER_FIXTURE_BODY_PIN,"Unknown fixture body commitment.");
  hex(r.receipt_sha256);
  const raw=exactKeys(r.summary,[...SUMMARY_INTS,"states","halted","all_held_marks_fresh","ending_bid_nav_cents"]);
  for(const key of SUMMARY_INTS)uint(raw[key]);
  bool(raw.halted);bool(raw.all_held_marks_fresh);nullableUInt(raw.ending_bid_nav_cents);
  const states=exactKeys(raw.states,STATES);for(const k of STATES)uint(states[k]);
  const s=raw as Summary;
  invariant(s.observations===18,"Expected all 18 pinned event snapshots.");
  invariant(sum(STATES.map(k=>s.states[k]))===BigInt(s.distinct_orders),"Order state count mismatch.");
  invariant(sum([s.filled_lots,s.rejected_lots,s.closed_unfilled_lots,s.open_unfilled_lots])===BigInt(s.requested_lots),"Lot partition mismatch.");
  invariant(BigInt(s.initial_cash_cents)-BigInt(s.principal_buy_cents)+BigInt(s.principal_sell_cents)-BigInt(s.fees_cents)===BigInt(s.ending_cash_cents),"Cash reconciliation failed.");
  invariant(s.cash_residual_cents===0&&s.max_position_residual_lots===0,"Nonzero reported accounting residual.");
  invariant(s.all_held_marks_fresh===(s.ending_bid_nav_cents!==null),"Fresh-mark NAV status mismatch.");
  invariant(s.reserved_cash_cents<=s.ending_cash_cents&&s.reserved_cash_cents<=s.max_reserved_cash_cents,"Reserved cash exceeds available cash or maximum.");
  invariant(s.expired_orders===s.states.expired&&s.fill_events<=s.filled_lots,"Fill or expiry count mismatch.");
  if(s.halted)invariant(s.states.open+s.states.partial===0&&s.open_unfilled_lots===0&&s.reserved_cash_cents===0,"Halted state retained open orders.");
  if(!Array.isArray(r.trajectory)||r.trajectory.length!==s.observations)fail("Expected bounded complete synthetic trajectory.");
  const trajectory:Snapshot[]=[];
  let previous:Snapshot|null=null,fillSteps=0;
  for(let i=0;i<r.trajectory.length;i++){
    const row=exactKeys(r.trajectory[i],[...TRAJECTORY_INTS,"bid_nav_cents","halted"]);
    for(const k of TRAJECTORY_INTS)uint(row[k]);
    nullableUInt(row.bid_nav_cents);bool(row.halted);
    const t=row as Snapshot;
    invariant(t.event_ordinal===i+1,"Nonconsecutive ordinal.");
    invariant(t.reserved_cash_cents<=t.cash_cents&&t.reserved_cash_cents<=s.max_reserved_cash_cents,"Invalid snapshot reservation.");
    if(t.bid_nav_cents!==null)invariant(t.bid_nav_cents>=t.cash_cents,"Long-only bid mark below cash.");
    if(t.halted)invariant(t.open_orders===0&&t.reserved_cash_cents===0,"Halted snapshot retained open orders.");
    if(previous){
      invariant(t.filled_lots>=previous.filled_lots&&t.fees_cents>=previous.fees_cents,"Cumulative fills or fees decreased.");
      invariant(!previous.halted||t.halted,"Unexpected restart after halt.");
      if(t.filled_lots>previous.filled_lots)fillSteps++;
      if(previous.halted)invariant(t.filled_lots===previous.filled_lots&&t.fees_cents===previous.fees_cents,"Post-halt fill or fee.");
    }
    trajectory.push(t);previous=t;
  }
  const last=trajectory[trajectory.length-1];
  invariant(trajectory[0].cash_cents===s.initial_cash_cents&&trajectory[0].filled_lots===0&&trajectory[0].fees_cents===0,"Initial snapshot mismatch.");
  invariant(Math.max(...trajectory.map(t=>t.reserved_cash_cents))===s.max_reserved_cash_cents,"Peak reservation mismatch.");
  invariant(fillSteps<=s.fill_events,"Fill event count below observed fill checkpoints.");
  invariant(last.cash_cents===s.ending_cash_cents&&last.reserved_cash_cents===s.reserved_cash_cents&&last.filled_lots===s.filled_lots&&last.fees_cents===s.fees_cents&&last.bid_nav_cents===s.ending_bid_nav_cents&&last.halted===s.halted&&last.open_orders===s.states.open+s.states.partial,"Final snapshot reconciliation failed.");
  return r as PaperReceipt;
}
export async function verifyPaperReceipt(bytes:Uint8Array):Promise<VerifiedPaper>{
  if(!(bytes instanceof Uint8Array)||bytes.length===0||bytes.length>PAPER_MAX_BYTES)fail("Receipt is empty or exceeds 128 KiB.");
  // Copy synchronously so the digest, parser and exported bytes bind exactly the same input.
  const exact=new Uint8Array(bytes);
  const pin=await sha256(exact);
  if(pin!==PAPER_PIN)fail("Receipt SHA-256 mismatch. Only the independently pinned M1080 synthetic receipt is accepted.");
  for(const b of exact)if(b!==10&&(b<32||b>126))fail("Unexpected receipt encoding.");
  const text=new TextDecoder("utf-8",{fatal:true}).decode(exact);
  const receipt=validatePaperObject(JSON.parse(text));
  invariant(canonicalPaper(receipt)+"\n"===text,"Noncanonical receipt bytes.");
  const {receipt_sha256,...body}=receipt;
  invariant(await sha256(new TextEncoder().encode(canonicalPaper(body)))===receipt_sha256,"Receipt body commitment mismatch.");
  return {receipt,file_sha256:pin,byte_count:exact.length,text};
}
