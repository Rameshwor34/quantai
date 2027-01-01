/** Explicitly fictional, reproducible examples. Never fill fields for declared observations. */
import {EXAMPLE_TICKET,type TicketInput} from "./tradeTicket";
import {DEMO_SPOT,type SpotTicket} from "./fractionalSpotTicket";
import type {DepthLevel} from "./depthSweep";
import type {SpotLevel} from "./fractionalSpotDepth";

export function usdDemoDepth(ticket:TicketInput,fictional:boolean):DepthLevel[]|null {
  if(!fictional||!(Object.keys(EXAMPLE_TICKET) as (keyof TicketInput)[]).every(
    k=>k==="quotedAt"||k==="capturedAt"||ticket[k]===EXAMPLE_TICKET[k]))return null;
  return [{price:"10.05",units:"8"},{price:"10.06",units:"4"}];
}
export function spotDemoDepth(ticket:SpotTicket,fictional:boolean):SpotLevel[]|null {
  if(!fictional||!(Object.keys(DEMO_SPOT) as (keyof SpotTicket)[]).every(
    k=>k==="observedAt"||ticket[k]===DEMO_SPOT[k]))return null;
  return [{price:"1234.5678",quantity:"0.025"}];
}
export function spotDemoVenueB(ticket:SpotTicket,levels:readonly SpotLevel[],fictional:boolean) {
  const a=spotDemoDepth(ticket,fictional);
  if(!a||levels.length!==a.length||levels.some((l,i)=>l.price!==a[i].price||l.quantity!==a[i].quantity))return null;
  return {labelA:"A-DEMO",labelB:"B-DEMO",maxSkew:"0",fields:{
    step:"0.0001",tick:"0.0001",bid:"1234.5676",ask:"1234.5677",minNotional:"5",maxNotional:"100",
    availableQuote:"100",availableBase:"0.05",feeBps:"20",fixedFee:"0.01",observedAt:ticket.observedAt,maxAgeSeconds:"60"
  },levels:[{price:"1234.5677",quantity:"0.025"}]};
}
