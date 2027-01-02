/**
 * Local, user-declared limit-ticket arithmetic. No broker, transport, storage
 * or market-feed integration. Integer units/cents avoid floating-point money.
 */
export type TicketInput = {
  symbol: string; side: "buy" | "sell"; quantity: string; lot: string;
  limit: string; tick: string; bid: string; ask: string;
  quotedAt: string; capturedAt: string; cash: string; availableUnits: string;
  feeBps: string; fixedFee: string; maxNotional: string;
  maxAgeSeconds: string; maxDeviationBps: string; halted: boolean;
};
export type TicketReview = {
  blockers: string[]; cautions: string[];
  notionalCents: bigint | null; feeCents: bigint | null;
  cashAfterCents: bigint | null; unitsAfter: bigint | null;
  quoteAgeSeconds: number | null; captureLagSeconds: number | null; marketable: boolean | null;
};
const MAX = 999999999999n;
export const EMPTY_TICKET: TicketInput = {
  symbol:"",side:"buy",quantity:"",lot:"",limit:"",tick:"",bid:"",ask:"",
  quotedAt:"",capturedAt:"",cash:"",availableUnits:"",feeBps:"",fixedFee:"",
  maxNotional:"",maxAgeSeconds:"",maxDeviationBps:"",halted:false,
};
export const EXAMPLE_TICKET: TicketInput = {
  symbol:"DEMO",side:"buy",quantity:"12",lot:"1",limit:"10.05",tick:"0.01",
  bid:"10.00",ask:"10.05",quotedAt:"",capturedAt:"",cash:"500.00",availableUnits:"20",
  feeBps:"10",fixedFee:"0.25",maxNotional:"200.00",maxAgeSeconds:"60",
  maxDeviationBps:"200",halted:false,
};
function integer(s: string): bigint | null {
  if (!/^(0|[1-9]\d{0,11})$/.test(s)) return null;
  const x=BigInt(s); return x<=MAX?x:null;
}
function cents(s: string): bigint | null {
  if (!/^(0|[1-9]\d{0,9})(\.\d{1,2})?$/.test(s)) return null;
  const [whole,fraction=""]=s.split(".");
  const x=BigInt(whole)*100n+BigInt(fraction.padEnd(2,"0"));
  return x<=MAX?x:null;
}
function utcMs(s:string):number|null {
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(s)) return null;
  const t=Date.parse(s);
  if(!Number.isFinite(t)||new Date(t).toISOString().replace(".000Z","Z")!==s) return null;
  return t;
}
export function money(value:bigint|null):string {
  if(value===null)return "Unavailable";
  const abs=value<0n?-value:value;
  return (value<0n?"-":"")+"$"+(abs/100n).toString()+"."+(abs%100n).toString().padStart(2,"0");
}
export function reviewTicket(t:TicketInput,nowMs:number):TicketReview {
  const blockers:string[]=[],cautions:string[]=[];
  const result:TicketReview={blockers,cautions,notionalCents:null,feeCents:null,cashAfterCents:null,
    unitsAfter:null,quoteAgeSeconds:null,captureLagSeconds:null,marketable:null};
  if(!/^[A-Z0-9][A-Z0-9.-]{0,15}$/.test(t.symbol))blockers.push("Use a declared instrument label (1–16 uppercase letters, digits, dots or hyphens).");
  if(t.side!=="buy"&&t.side!=="sell")blockers.push("Select a supported side.");
  if(t.halted!==false)blockers.push("Declared market halt: do not proceed.");
  const qty=integer(t.quantity),lot=integer(t.lot),available=integer(t.availableUnits);
  const limit=cents(t.limit),tick=cents(t.tick),bid=cents(t.bid),ask=cents(t.ask);
  const cash=cents(t.cash),fixed=cents(t.fixedFee),cap=cents(t.maxNotional);
  const bps=integer(t.feeBps),age=integer(t.maxAgeSeconds),deviation=integer(t.maxDeviationBps);
  if(qty===null||qty===0n)blockers.push("Quantity must be a positive whole number of units.");
  if(lot===null||lot===0n)blockers.push("Declare a positive whole-unit lot size.");
  if(qty!==null&&lot!==null&&lot>0n&&qty%lot!==0n)blockers.push("Quantity is not a multiple of lot size.");
  if(available===null)blockers.push("Declare available, unreserved units (zero is valid).");
  if(limit===null||limit===0n)blockers.push("Limit must be a positive USD amount with up to two decimal places.");
  if(tick===null||tick===0n)blockers.push("Declare a positive USD tick of at least one cent.");
  if(limit!==null&&tick!==null&&tick>0n&&limit%tick!==0n)blockers.push("Limit is not on the declared price grid.");
  if(bid===null||ask===null||bid===0n||ask===0n||bid>ask)blockers.push("Declare a positive, non-crossed bid and ask.");
  if(tick!==null&&tick>0n&&bid!==null&&ask!==null&&(bid%tick!==0n||ask%tick!==0n))blockers.push("Quote is not on the declared price grid.");
  if(cash===null)blockers.push("Declare settled, unreserved USD cash (zero is valid).");
  if(fixed===null||bps===null||bps>10000n)blockers.push("Declare nonnegative fixed fee and 0–10,000 whole fee basis points.");
  if(cap===null||cap===0n)blockers.push("Declare a positive maximum ticket notional.");
  if(age===null||age===0n||age>3600n)blockers.push("Declare maximum quote age from 1 to 3,600 seconds.");
  if(deviation===null||deviation>10000n)blockers.push("Declare maximum adverse limit deviation from 0 to 10,000 basis points.");
  const stamp=utcMs(t.quotedAt);
  if(stamp===null||!Number.isSafeInteger(nowMs))blockers.push("Quote timestamp must be a real UTC time (YYYY-MM-DDTHH:MM:SSZ).");
  else if(stamp>nowMs)blockers.push("Quote timestamp is in the future.");
  else {
    result.quoteAgeSeconds=(nowMs-stamp)/1000;
    if(age!==null&&result.quoteAgeSeconds>Number(age))blockers.push("Quote is stale under your declared age limit.");
  }
  if(t.capturedAt==="")cautions.push("Quote capture time is unknown; event-to-observation delay is not established.");
  else {
    const captured=utcMs(t.capturedAt);
    if(captured===null||!Number.isSafeInteger(nowMs))blockers.push("Capture timestamp must be a real UTC time.");
    else if(captured>nowMs)blockers.push("Quote capture timestamp is in the future.");
    else if(stamp!==null&&captured<stamp)blockers.push("Quote capture predates the declared quote event.");
    else if(stamp!==null)result.captureLagSeconds=(captured-stamp)/1000;
  }
  if(bid!==null&&ask!==null&&bid>0n&&ask>=bid&&limit!==null&&limit>0n&&(t.side==="buy"||t.side==="sell")){
    const reference=t.side==="buy"?ask:bid;
    result.marketable=t.side==="buy"?limit>=ask:limit<=bid;
    const adverse=t.side==="buy"?limit-reference:reference-limit;
    if(deviation!==null&&adverse>0n&&adverse*10000n>reference*deviation)
      blockers.push("Limit exceeds your declared adverse-price deviation.");
    if(!result.marketable)cautions.push("This limit is not marketable at the declared quote; filling is unknown.");
    else cautions.push("The limit crosses or matches the declared opposing quote; execution and depth are unknown.");
  }
  if(qty!==null&&qty>0n&&limit!==null&&limit>0n){
    const notional=qty*limit;
    if(notional>MAX)blockers.push("Quantity times limit exceeds the supported arithmetic bound.");
    else {
      result.notionalCents=notional;
      if(cap!==null&&notional>cap)blockers.push("Limit-price notional exceeds your declared cap (not a broker-executed value).");
      if(bps!==null&&bps<=10000n&&fixed!==null){
        const fee=(notional*bps+9999n)/10000n+fixed; // round modeled percentage fee upward
        if(fee>MAX)blockers.push("Modeled fee exceeds the supported bound.");
        else {
          result.feeCents=fee;
          if(cash!==null&&(t.side==="buy"||t.side==="sell")){
            if(t.side==="buy"){
              result.cashAfterCents=cash-notional-fee;
              if(result.cashAfterCents<0n)blockers.push("Insufficient declared settled cash at the limit plus modeled fees.");
            } else {
              // Proceeds are not treated as immediately settled or available.
              if(cash<fee)blockers.push("Insufficient declared cash to cover the modeled sell fee without unsettled proceeds.");
              result.cashAfterCents=cash-fee;
              cautions.push("Sale proceeds remain unsettled; no credit to settled cash is modeled.");
            }
          }
        }
      }
    }
    if(available!==null){
      if(t.side==="buy"){result.unitsAfter=available; cautions.push("Purchased units remain unsettled; no credit to available units is modeled.");}
      else if(t.side==="sell"){
        result.unitsAfter=available-qty;
        if(result.unitsAfter<0n)blockers.push("Sell quantity exceeds declared available units; short selling is unsupported.");
      }
    }
  }
  cautions.push("Inputs, venue rules, cash, units and timestamps are self-declared, not verified.");
  cautions.push("This is a one-ticket hypothetical full fill at the limit; no liquidity, tax, borrow, settlement schedule or actual trade is established.");
  return result;
}
