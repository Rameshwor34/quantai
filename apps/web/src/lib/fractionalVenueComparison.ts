/** Comparative what-if only: no venue selection or routing. */
import {sweepFractionalSpot,type SpotLevel,type SpotSweep} from "./fractionalSpotDepth";
import type {SpotTicket} from "./fractionalSpotTicket";
import {strictUtc} from "./tradingMarketContext";
export type VenueScenario={label:string;ticket:SpotTicket;levels:readonly SpotLevel[];reviewRightsDeclared:boolean};
export type Comparison={
 state:"withheld"|"comparable";reasons:string[];skewSeconds:number|null;
 a:SpotSweep;b:SpotSweep;netA:bigint|null;netB:bigint|null;differenceAminusB:bigint|null;
};
const shared=["base","quote","side","basePlaces","pricePlaces","quotePlaces","quantity","limit"] as const;
export function compareVenueScenarios(a:VenueScenario,b:VenueScenario,nowMs:number,maxSkewSeconds:string,
  identityConventionDeclared:boolean,fictional:boolean):Comparison{
 const reasons:string[]=[];
 const scenarioA=sweepFractionalSpot(a.ticket,a.levels,nowMs),scenarioB=sweepFractionalSpot(b.ticket,b.levels,nowMs);
 const label=(s:string)=>/^[A-Z0-9][A-Z0-9.-]{0,31}$/.test(s);
 if(!label(a.label)||!label(b.label)||a.label===b.label)reasons.push("Declare two distinct venue labels.");
 // Exact shared string convention is deliberately narrower than semantic decimal equivalence.
 if(shared.some(k=>a.ticket[k]!==b.ticket[k]))reasons.push("The declared instrument pair, denomination/precision, side, quantity and limit must be identical.");
 if(!identityConventionDeclared)reasons.push("Declare identical economic instrument and settlement denomination conventions; ticker equality alone is not enough.");
 if(!fictional&&(!a.reviewRightsDeclared||!b.reviewRightsDeclared))reasons.push("Both sources require explicit review-use rights declarations.");
 const ta=strictUtc(a.ticket.observedAt),tb=strictUtc(b.ticket.observedAt);
 const skew=ta===null||tb===null?null:Math.abs(ta-tb)/1000;
 if(!/^(0|[1-9]\d{0,2})$/.test(maxSkewSeconds)||Number(maxSkewSeconds)>300)reasons.push("Declare a maximum inter-venue observation skew from 0 to 300 seconds.");
 else if(skew===null||skew>Number(maxSkewSeconds))reasons.push("Observation skew is unknown or exceeds the declared bound.");
 if(scenarioA.state!=="full"||scenarioB.state!=="full"||scenarioA.filledBase!==scenarioB.filledBase)
   reasons.push("Equivalent full matched quantity is not established at both declared venues; cost ranking is withheld.");
 if(scenarioA.belowOrderMinimum||scenarioB.belowOrderMinimum)reasons.push("At least one matched notional is below its declared order minimum.");
 let netA:bigint|null=null,netB:bigint|null=null;
 if(!reasons.length&&scenarioA.fee!==null&&scenarioB.fee!==null&&scenarioA.grossFloor!==null&&scenarioB.grossFloor!==null&&
    scenarioA.grossCeiling!==null&&scenarioB.grossCeiling!==null){
   netA=a.ticket.side==="buy"?scenarioA.grossCeiling+scenarioA.fee:scenarioA.grossFloor-scenarioA.fee;
   netB=b.ticket.side==="buy"?scenarioB.grossCeiling+scenarioB.fee:scenarioB.grossFloor-scenarioB.fee;
 }
 return {state:reasons.length||netA===null||netB===null?"withheld":"comparable",reasons,skewSeconds:skew,a:scenarioA,b:scenarioB,
   netA,netB,differenceAminusB:netA===null||netB===null?null:netA-netB};
}
