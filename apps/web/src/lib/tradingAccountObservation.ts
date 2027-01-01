/** Aggregate, local account observation reconciliation. Never requests account IDs or access. */
import type {TicketInput} from "./tradeTicket";
import {checkObservationClock} from "./tradingMarketContext";
export type AccountObservation={
  observedAt:string;maxAgeSeconds:string;symbol:string;
  settledCash:string;reservedCash:string;restrictedCash:string;unsettledCash:string;
  settledUnits:string;reservedUnits:string;restrictedUnits:string;unsettledUnits:string;
  disjointReservations:boolean;
};
export const EMPTY_ACCOUNT:AccountObservation={observedAt:"",maxAgeSeconds:"",symbol:"",
  settledCash:"",reservedCash:"",restrictedCash:"",unsettledCash:"",
  settledUnits:"",reservedUnits:"",restrictedUnits:"",unsettledUnits:"",disjointReservations:false};
function cents(s:string):bigint|null{
  if(!/^(0|[1-9]\d{0,9})(\.\d{1,2})?$/.test(s))return null;
  const [w,f=""]=s.split(".");return BigInt(w)*100n+BigInt(f.padEnd(2,"0"));
}
function units(s:string):bigint|null{return /^(0|[1-9]\d{0,11})$/.test(s)?BigInt(s):null;}
export function reviewAccountObservation(ticket:TicketInput,obs:AccountObservation,fictional:boolean,nowMs:number){
  const gaps:string[]=[];
  const clock=checkObservationClock(obs.observedAt,obs.maxAgeSeconds,nowMs);
  if(clock.problem)gaps.push(clock.problem);
  if(!/^[A-Z0-9][A-Z0-9.-]{0,15}$/.test(obs.symbol)||obs.symbol!==ticket.symbol)gaps.push("Position label must match the ticket instrument.");
  if(obs.disjointReservations!==true)gaps.push("Confirm reservations and restrictions are disjoint amounts included in settled totals.");
  const [cash,reservedCash,restrictedCash,unsettledCash]=[obs.settledCash,obs.reservedCash,obs.restrictedCash,obs.unsettledCash].map(cents);
  const [inventory,reservedUnits,restrictedUnits,unsettledUnits]=[obs.settledUnits,obs.reservedUnits,obs.restrictedUnits,obs.unsettledUnits].map(units);
  let availableCash:bigint|null=null,availableUnits:bigint|null=null;
  if(cash===null||reservedCash===null||restrictedCash===null||unsettledCash===null)gaps.push("Declare every nonnegative USD cash bucket; unknown is not zero.");
  else if(reservedCash+restrictedCash>cash)gaps.push("Cash reservations and restrictions exceed settled total.");
  else if(obs.disjointReservations===true)availableCash=cash-reservedCash-restrictedCash;
  if(inventory===null||reservedUnits===null||restrictedUnits===null||unsettledUnits===null)gaps.push("Declare every whole-unit inventory bucket; unknown is not zero.");
  else if(reservedUnits+restrictedUnits>inventory)gaps.push("Inventory reservations and restrictions exceed settled total.");
  else if(obs.disjointReservations===true)availableUnits=inventory-reservedUnits-restrictedUnits;
  const tc=cents(ticket.cash),tu=units(ticket.availableUnits);
  const cashDifference=availableCash===null||tc===null?null:availableCash-tc;
  const unitDifference=availableUnits===null||tu===null?null:availableUnits-tu;
  if(cashDifference===null||cashDifference!==0n)gaps.push("Settled available cash is not reconciled to the ticket.");
  if(unitDifference===null||unitDifference!==0n)gaps.push("Settled available units are not reconciled to the ticket.");
  if(fictional)gaps.push("Fictional ticket cannot establish current account evidence.");
  return {state:gaps.length?"withheld" as const:"self_declared_consistent" as const,gaps,ageSeconds:clock.age,
    availableCash,availableUnits,cashDifference,unitDifference,executionAuthorized:false as const,accountAuthenticated:false as const};
}
