/** Fractional displayed-depth scenario, with exact aggregate and alternate rounding. */
import {reviewSpot,type SpotTicket} from "./fractionalSpotTicket";
import {atoms,ceilDiv,grossQuoteRatio,MAX_ATOMS,scale} from "./spotPrecision";
export type SpotLevel={price:string;quantity:string};
export const MAX_SPOT_LEVELS=20;
export type SpotAllocation={priceAtoms:bigint;baseAtoms:bigint;grossFloor:bigint;grossCeiling:bigint};
export type SpotSweep={
  state:"blocked"|"no_cross"|"no_depth"|"partial"|"full";reason:string;
  fills:SpotAllocation[];filledBase:bigint|null;remainingBase:bigint|null;
  grossFloor:bigint|null;grossCeiling:bigint|null;fee:bigint|null;
  perLevelGross:bigint|null;perLevelFee:bigint|null;roundingCostDifference:bigint|null;
  baseAfter:bigint|null;quoteAfter:bigint|null;alternativeQuoteAfter:bigint|null;
  belowOrderMinimum:boolean|null;
};
export function sweepFractionalSpot(t:SpotTicket,levels:readonly SpotLevel[],nowMs:number):SpotSweep{
  const rev=reviewSpot(t,nowMs),bp=rev.basePlaces,pp=rev.pricePlaces,qp=rev.quotePlaces;
  const blank={fills:[],filledBase:null,remainingBase:null,grossFloor:null,grossCeiling:null,fee:null,perLevelGross:null,
    perLevelFee:null,roundingCostDifference:null,baseAfter:null,quoteAfter:null,alternativeQuoteAfter:null,belowOrderMinimum:null};
  const blocked=(reason:string):SpotSweep=>({...blank,state:"blocked",reason});
  if(rev.blockers.length||bp===null||pp===null||qp===null)return blocked("Resolve fractional ticket blockers first.");
  if(levels.length<1||levels.length>MAX_SPOT_LEVELS)return blocked("Declare 1–20 opposing levels.");
  const qty=atoms(t.quantity,bp)!,step=atoms(t.step,bp)!,tick=atoms(t.tick,pp)!,limit=atoms(t.limit,pp)!;
  const top=atoms(t.side==="buy"?t.ask:t.bid,pp)!,cash=atoms(t.availableQuote,qp)!,inventory=atoms(t.availableBase,bp)!;
  const min=atoms(t.minNotional,qp)!,max=atoms(t.maxNotional,qp)!,bps=atoms(t.feeBps,0)!,fixed=atoms(t.fixedFee,qp)!;
  const parsed:{price:bigint;quantity:bigint}[]=[];
  for(const [i,l] of levels.entries()){
    const p=atoms(l.price,pp),q=atoms(l.quantity,bp);
    if(p===null||p<=0n||p%tick!==0n||q===null)return blocked("Invalid price-grid or visible quantity at level "+(i+1)+".");
    if(i===0&&p!==top)return blocked("The first level must match the declared best opposing quote.");
    if(i>0&&(t.side==="buy"?p<=parsed[i-1].price:p>=parsed[i-1].price))return blocked("Levels must strictly worsen with no duplicates.");
    parsed.push({price:p,quantity:q});
  }
  const denominator=scale(bp)*scale(pp);
  let remaining=qty,numerator=0n,perGross=0n,perVariableFee=0n;
  const fills:SpotAllocation[]=[];
  for(const l of parsed){
    if(remaining===0n||(t.side==="buy"?l.price>limit:l.price<limit))break;
    const usable=(l.quantity/step)*step,take=remaining<usable?remaining:usable;
    if(take===0n)continue;
    const n=grossQuoteRatio(take,l.price,bp,pp,qp).numerator;
    const floor=n/denominator,ceiling=ceilDiv(n,denominator);
    numerator+=n;remaining-=take;
    perGross+=t.side==="buy"?ceiling:floor;
    perVariableFee+=ceilDiv(n*bps,denominator*10000n);
    fills.push({priceAtoms:l.price,baseAtoms:take,grossFloor:floor,grossCeiling:ceiling});
  }
  const filled=qty-remaining;
  if(filled===0n)return {...blank,state:rev.marketable?"no_depth":"no_cross",reason:"No declared in-limit quantity fits the step.",
    filledBase:0n,remainingBase:qty,grossFloor:0n,grossCeiling:0n,fee:0n,perLevelGross:0n,perLevelFee:0n,
    roundingCostDifference:0n,baseAfter:inventory,quoteAfter:cash,alternativeQuoteAfter:cash};
  const floor=numerator/denominator,ceiling=ceilDiv(numerator,denominator);
  const fee=ceilDiv(numerator*bps,denominator*10000n)+fixed,perFee=perVariableFee+fixed;
  if(floor===0n)return blocked("Matched gross is below one quote settlement atom; venue handling is unknown.");
  if(numerator>max*denominator)return blocked("Exact matched notional exceeds the declared maximum.");
  if([ceiling,fee,perGross,perFee].some(x=>x>MAX_ATOMS))return blocked("Modeled quote arithmetic exceeds supported bounds.");
  const quoteAfter=t.side==="buy"?cash-ceiling-fee:cash-fee;
  const alternativeQuoteAfter=t.side==="buy"?cash-perGross-perFee:cash-perFee;
  const baseAfter=t.side==="sell"?inventory-filled:inventory;
  if(quoteAfter<0n||baseAfter<0n)return blocked("Aggregate modeled outcome exceeds available settled resources.");
  const difference=t.side==="buy"?perGross+perFee-ceiling-fee:floor-fee-(perGross-perFee);
  return {state:remaining===0n?"full":"partial",reason:remaining===0n?"Declared in-limit levels cover the quantity.":"Unmatched remainder has no observed liquidity.",
    fills,filledBase:filled,remainingBase:remaining,grossFloor:floor,grossCeiling:ceiling,fee,perLevelGross:perGross,perLevelFee:perFee,
    roundingCostDifference:difference,baseAfter,quoteAfter,alternativeQuoteAfter,belowOrderMinimum:numerator<min*denominator};
}
