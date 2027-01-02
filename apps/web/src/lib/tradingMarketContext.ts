/** User-declared market context, not venue or legal eligibility verification. */
import type {TicketInput} from "./tradeTicket";
export const MARKET_STATES=["unknown","continuous","closed","auction","halted"] as const;
export const QUOTE_KINDS=["unknown","delayed","real_time_declared","historical","fictional"] as const;
export const RIGHTS_STATES=["unknown","review_only_declared","restricted"] as const;
export type MarketContext={
  session:typeof MARKET_STATES[number];quoteKind:typeof QUOTE_KINDS[number];
  rights:typeof RIGHTS_STATES[number];symbol:string;venue:string;observedAt:string;maxAgeSeconds:string;
};
export const EMPTY_CONTEXT:MarketContext={session:"unknown",quoteKind:"unknown",rights:"unknown",symbol:"",venue:"",observedAt:"",maxAgeSeconds:""};
export function strictUtc(s:string):number|null{
  if(!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(s))return null;
  const t=Date.parse(s);
  return Number.isFinite(t)&&new Date(t).toISOString().replace(".000Z","Z")===s?t:null;
}
export function checkObservationClock(stamp:string,maxAge:string,nowMs:number):{age:number|null;problem:string|null}{
  const t=strictUtc(stamp);
  if(t===null||!Number.isSafeInteger(nowMs))return {age:null,problem:"Observation time must be a real UTC timestamp."};
  if(t>nowMs)return {age:null,problem:"Observation time is in the future."};
  const age=(nowMs-t)/1000;
  if(!/^[1-9]\d{0,3}$/.test(maxAge)||Number(maxAge)>3600)return {age,problem:"Declare a maximum age of 1 to 3,600 seconds."};
  return {age,problem:age>Number(maxAge)?"Declared observation is stale.":null};
}
export function reviewMarketContext(ticket:TicketInput,venue:string,fictional:boolean,context:MarketContext,nowMs:number){
  const gaps:string[]=[];
  const clock=checkObservationClock(context.observedAt,context.maxAgeSeconds,nowMs);
  if(clock.problem)gaps.push(clock.problem);
  if(!/^[A-Z0-9][A-Z0-9.-]{0,15}$/.test(context.symbol)||context.symbol!==ticket.symbol)gaps.push("Market context instrument must exactly match the ticket label.");
  if(!/^[A-Z0-9][A-Z0-9.-]{0,31}$/.test(context.venue)||context.venue!==venue)gaps.push("Market context venue must exactly match a nonempty declared ticket venue.");
  if(context.session!=="continuous")gaps.push("Continuous session is not declared; closed, auction, halted and unknown states are not interchangeable.");
  if(ticket.halted!==false)gaps.push("Ticket declares the market halted.");
  if( context.quoteKind!=="real_time_declared")gaps.push("A current quote claim is absent: delayed, historical, fictional or unknown quotes are withheld from current-context checks.");
  if(context.rights!=="review_only_declared")gaps.push("Review-use permission not declared, or source is restricted.");
  const event=strictUtc(ticket.quotedAt),observed=strictUtc(context.observedAt);
  if(event===null||observed===null||event>observed)gaps.push("Market context observation must not predate the declared quote event.");
  if(fictional)gaps.push("Fictional ticket context cannot be promoted to a current market observation.");
  return {gaps,ageSeconds:clock.age,state:gaps.length?"withheld" as const:"self_declared_consistent" as const,
    executionAuthorized:false as const,sourceAuthenticated:false as const};
}
