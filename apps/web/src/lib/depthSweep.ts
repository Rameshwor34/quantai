/** Declared opposing price ladder, independent of any actual venue or order. */
import {reviewTicket,type TicketInput} from "./tradeTicket";
export type DepthLevel={price:string;units:string};
export type DepthFill={priceCents:bigint;units:bigint;principalCents:bigint};
export type DepthSweep={
  state:"blocked"|"no_cross"|"no_depth"|"partial"|"full";
  reason:string; fills:DepthFill[]; filledUnits:bigint; remainingUnits:bigint|null;
  principalCents:bigint|null; feeCents:bigint|null; settledCashAfterCents:bigint|null;
  availableUnitsAfter:bigint|null; improvementCents:bigint|null;
};
export const MAX_DEPTH_LEVELS=20;
const MAX=999999999999n;
function units(s:string):bigint|null{
  return /^(0|[1-9]\d{0,11})$/.test(s)?BigInt(s):null;
}
function cents(s:string):bigint|null{
  if(!/^(0|[1-9]\d{0,9})(\.\d{1,2})?$/.test(s))return null;
  const [w,f=""]=s.split(".");
  return BigInt(w)*100n+BigInt(f.padEnd(2,"0"));
}
export function sweepDeclaredDepth(ticket:TicketInput,levels:readonly DepthLevel[],nowMs:number):DepthSweep{
  const qty=units(ticket.quantity),lot=units(ticket.lot),limit=cents(ticket.limit),tick=cents(ticket.tick);
  const blank={fills:[],filledUnits:0n,remainingUnits:qty,principalCents:null,feeCents:null,
    settledCashAfterCents:null,availableUnitsAfter:null,improvementCents:null};
  const blocked=(reason:string):DepthSweep=>({...blank,state:"blocked",reason});
  const review=reviewTicket(ticket,nowMs);
  if(review.blockers.length||qty===null||lot===null||lot<=0n||limit===null||tick===null||tick<=0n)
    return blocked("Resolve the ticket review blockers first.");
  if(levels.length<1||levels.length>MAX_DEPTH_LEVELS)return blocked("Declare 1 to 20 opposing price levels.");
  const side=ticket.side;
  const best=cents(side==="buy"?ticket.ask:ticket.bid);
  const parsed:{price:bigint;size:bigint}[]=[];
  for(const [i,level] of levels.entries()){
    const price=cents(level.price),size=units(level.units);
    if(price===null||price<=0n||price%tick!==0n||size===null)
      return blocked("Level "+(i+1)+" has invalid price-grid or whole-unit depth.");
    if(i===0&&price!==best)return blocked("First level must equal the declared opposing quote.");
    if(i>0){
      const prev=parsed[i-1].price;
      if(side==="buy"?price<=prev:price>=prev)return blocked("Prices must be strictly ordered from best to worse; duplicate levels are not permitted.");
    }
    parsed.push({price,size});
  }
  let remaining=qty,principal=0n;
  const fills:DepthFill[]=[];
  for(const {price,size} of parsed){
    if(remaining===0n||(side==="buy"?price>limit:price<limit))break;
    const usable=(size/lot)*lot;
    const take=remaining<usable?remaining:usable;
    if(take===0n)continue;
    const value=take*price;
    principal+=value;remaining-=take;
    if(principal>MAX)return blocked("Modeled principal exceeds supported arithmetic.");
    fills.push({priceCents:price,units:take,principalCents:value});
  }
  const filled=qty-remaining;
  if(filled===0n)return {...blank,state:review.marketable?"no_depth":"no_cross",
    reason:review.marketable?"No declared in-limit depth fits a whole lot.":"The limit does not cross the declared opposing book.",
    principalCents:0n,feeCents:0n,settledCashAfterCents:cents(ticket.cash),
    availableUnitsAfter:units(ticket.availableUnits),improvementCents:0n};
  const bps=units(ticket.feeBps)!,fixed=cents(ticket.fixedFee)!;
  const fee=(principal*bps+9999n)/10000n+fixed;
  const cash=cents(ticket.cash)!,inventory=units(ticket.availableUnits)!;
  const cashAfter=side==="buy"?cash-principal-fee:cash-fee;
  const availableAfter=side==="sell"?inventory-filled:inventory;
  const improvement=side==="buy"?filled*limit-principal:principal-filled*limit;
  if(fee>MAX||cashAfter<0n||availableAfter<0n||improvement<0n)return blocked("Modeled result violates local arithmetic or available-resource constraints.");
  return {state:remaining===0n?"full":"partial",
    reason:remaining===0n?"Declared in-limit levels cover the quantity.":"Some quantity remains unmatched; deeper or later liquidity is unknown.",
    fills,filledUnits:filled,remainingUnits:remaining,principalCents:principal,feeCents:fee,
    settledCashAfterCents:cashAfter,availableUnitsAfter:availableAfter,improvementCents:improvement};
}
