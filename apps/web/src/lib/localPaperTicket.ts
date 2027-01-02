/** Browser-only immediate-or-cancel rehearsal. No broker, transport, or account mutation. */
import {reviewTicket,type TicketInput} from "./tradeTicket";
import {sweepDeclaredDepth,type DepthLevel,type DepthSweep} from "./depthSweep";
export type PaperState="staged"|"filled"|"partial_closed"|"unfilled_closed"|"cancelled"|"expired";
export type PaperEvent={n:number;atMs:number;kind:"stage"|"match_and_close"|"cancel"|"expire";state:PaperState};
export type PaperTicket={
  ticket:Readonly<TicketInput>;levels:readonly Readonly<DepthLevel>[];fixture:boolean;
  stagedAtMs:number;expiresAtMs:number;state:PaperState;events:readonly PaperEvent[];
  initialCashReserve:bigint;initialUnitReserve:bigint;cashReserve:bigint;unitReserve:bigint;
  result:DepthSweep|null;releasedCash:bigint|null;releasedUnits:bigint|null;
};
type Transition={session:PaperTicket;error:string|null};
function cents(s:string):bigint{
  const [w,f=""]=s.split(".");return BigInt(w)*100n+BigInt(f.padEnd(2,"0"));
}
const MAX=999999999999n;
export function stagePaperTicket(ticket:TicketInput,levels:readonly DepthLevel[],fixture:boolean,nowMs:number,ttlSeconds:number):PaperTicket{
  if(!Number.isSafeInteger(nowMs)||nowMs<0||nowMs>8_640_000_000_000_000-300_000||!Number.isInteger(ttlSeconds)||ttlSeconds<1||ttlSeconds>300)
    throw Error("Declare a rehearsal lifetime from 1 to 300 seconds.");
  const review=reviewTicket(ticket,nowMs),match=sweepDeclaredDepth(ticket,levels,nowMs);
  if(review.blockers.length||match.state==="blocked"||review.notionalCents===null||review.feeCents===null)
    throw Error("Resolve local ticket and price-ladder blockers before staging.");
  const quantity=BigInt(ticket.quantity),bps=BigInt(ticket.feeBps),fixed=cents(ticket.fixedFee);
  const reservePrincipal=ticket.side==="buy"?review.notionalCents:0n;
  // On sells a better bid may increase the stipulated variable fee. Reserve at max(limit,best bid).
  const best=cents(ticket.bid),limit=cents(ticket.limit);
  const feeBasis=ticket.side==="sell"?quantity*(best>limit?best:limit):review.notionalCents;
  const reserve=reservePrincipal+(feeBasis*bps+9999n)/10000n+fixed;
  const unitReserve=ticket.side==="sell"?quantity:0n;
  if(reserve>MAX||reserve>cents(ticket.cash)||unitReserve>BigInt(ticket.availableUnits))throw Error("Declared resources cannot cover the conservative rehearsal reservation.");
  return {ticket:Object.freeze({...ticket}),levels:Object.freeze(levels.map(x=>Object.freeze({...x}))),fixture,stagedAtMs:nowMs,
    expiresAtMs:nowMs+ttlSeconds*1000,state:"staged",events:[{n:1,atMs:nowMs,kind:"stage",state:"staged"}],
    initialCashReserve:reserve,initialUnitReserve:unitReserve,cashReserve:reserve,unitReserve,
    result:null,releasedCash:null,releasedUnits:null};
}
export function advancePaperTicket(session:PaperTicket,command:"match"|"cancel"|"expire",nowMs:number):Transition{
  if(!Number.isSafeInteger(nowMs)||nowMs<session.events[session.events.length-1].atMs||nowMs>8_640_000_000_000_000)
    return {session,error:"Invalid or backward device clock; no transition."};
  if(session.state!=="staged")return {session,error:"This rehearsal is terminal; no repeated match or cancellation."};
  const close=(kind:PaperEvent["kind"],state:PaperState,result:DepthSweep|null):Transition=>{
    const spend=result===null?0n:(session.ticket.side==="buy"?result.principalCents??0n:0n)+(result.feeCents??0n);
    const sold=result!==null&&session.ticket.side==="sell"?result.filledUnits:0n;
    if(spend>session.cashReserve||sold>session.unitReserve)return {session,error:"Modeled allocation exceeds reserved resources; no transition."};
    return {session:{...session,state,result,cashReserve:0n,unitReserve:0n,releasedCash:session.cashReserve-spend,releasedUnits:session.unitReserve-sold,
      events:[...session.events,{n:session.events.length+1,atMs:nowMs,kind,state}]},error:null};
  };
  if(nowMs>=session.expiresAtMs)return close("expire","expired",null);
  if(command==="expire")return {session,error:"Rehearsal expiry has not been reached."};
  if(command==="cancel")return close("cancel","cancelled",null);
  const result=sweepDeclaredDepth(session.ticket,session.levels,nowMs);
  if(result.state==="blocked")return {session,error:"Frozen quote or ticket now fails local review; cancel or let the rehearsal expire."};
  return close("match_and_close",result.state==="full"?"filled":result.state==="partial"?"partial_closed":"unfilled_closed",result);
}
