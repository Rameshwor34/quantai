/** One-snapshot, hypothetical displayed-depth match. No order book or queue model. */
import {reviewTicket,type TicketInput} from "./tradeTicket";
export type MatchScenario = {
  state:"blocked"|"no_cross"|"no_depth"|"partial"|"full";
  reason:string; filledUnits:bigint; remainingUnits:bigint|null;
  modeledPriceCents:bigint|null; modeledPrincipalCents:bigint|null;
};
const MAX=999999999999n;
function parseUnits(s:string):bigint|null{
  if(!/^(0|[1-9]\d{0,11})$/.test(s))return null;
  const n=BigInt(s);return n<=MAX?n:null;
}
function priceCents(s:string):bigint{
  // Only reached after the local ticket validator has admitted the quote.
  const [whole,frac=""]=s.split(".");return BigInt(whole)*100n+BigInt(frac.padEnd(2,"0"));
}
export function simulateDisplayedMatch(ticket:TicketInput,depth:string,nowMs:number):MatchScenario {
  const qty=parseUnits(ticket.quantity),lot=parseUnits(ticket.lot),available=parseUnits(depth);
  const blank={filledUnits:0n,remainingUnits:qty,modeledPriceCents:null,modeledPrincipalCents:null};
  const review=reviewTicket(ticket,nowMs);
  if(review.blockers.length||qty===null||lot===null||lot<=0n)
    return {...blank,state:"blocked",reason:"Ticket review has unresolved blockers."};
  if(available===null)return {...blank,state:"blocked",reason:"Enter a declared whole-unit opposing displayed depth (zero allowed)."};
  if(review.marketable!==true)return {...blank,state:"no_cross",reason:"Limit does not cross the declared opposing price; no immediate match is modeled."};
  const usable=(available/lot)*lot;
  const filled=qty<usable?qty:usable;
  if(filled===0n)return {...blank,state:"no_depth",reason:"Not enough declared opposing displayed depth for one whole lot."};
  const price=priceCents(ticket.side==="buy"?ticket.ask:ticket.bid);
  const principal=filled*price;
  if(principal>MAX)return {...blank,state:"blocked",reason:"Modeled principal exceeds the supported arithmetic bound."};
  return {
    state:filled===qty?"full":"partial",
    reason:filled===qty?"Full quantity fits in the declared single-price depth.":"Only the modeled portion fits; the remainder is not matched at this snapshot.",
    filledUnits:filled,remainingUnits:qty-filled,modeledPriceCents:price,modeledPrincipalCents:principal,
  };
}
