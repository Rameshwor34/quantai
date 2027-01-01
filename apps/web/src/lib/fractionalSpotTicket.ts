/** Separate declared spot limit review. No broker, custody, quotes, FX or order transmission. */
import {atoms,ceilDiv,grossQuoteRatio,MAX_ATOMS,precision} from "./spotPrecision";
import {checkObservationClock} from "./tradingMarketContext";
export type SpotTicket={
  base:string;quote:string;side:"buy"|"sell";basePlaces:string;pricePlaces:string;quotePlaces:string;
  quantity:string;step:string;limit:string;tick:string;bid:string;ask:string;
  minNotional:string;maxNotional:string;availableQuote:string;availableBase:string;feeBps:string;fixedFee:string;
  observedAt:string;maxAgeSeconds:string;halted:boolean;
};
export const EMPTY_SPOT:SpotTicket={base:"",quote:"",side:"buy",basePlaces:"",pricePlaces:"",quotePlaces:"",
  quantity:"",step:"",limit:"",tick:"",bid:"",ask:"",minNotional:"",maxNotional:"",availableQuote:"",
  availableBase:"",feeBps:"",fixedFee:"",observedAt:"",maxAgeSeconds:"",halted:false};
export const DEMO_SPOT:SpotTicket={base:"XCOIN",quote:"EUR",side:"buy",basePlaces:"8",pricePlaces:"4",quotePlaces:"2",
  quantity:"0.025",step:"0.0001",limit:"1234.5678",tick:"0.0001",bid:"1234.5677",ask:"1234.5678",minNotional:"5",
  maxNotional:"100",availableQuote:"100",availableBase:"0.05",feeBps:"10",fixedFee:"0.01",observedAt:"",maxAgeSeconds:"60",halted:false};
export function reviewSpot(t:SpotTicket,nowMs:number){
  const blockers:string[]=[];
  const bp=precision(t.basePlaces),pp=precision(t.pricePlaces),qp=precision(t.quotePlaces);
  const parse=(v:string,p:number|null)=>p===null?null:atoms(v,p);
  const qty=parse(t.quantity,bp),step=parse(t.step,bp),limit=parse(t.limit,pp),tick=parse(t.tick,pp);
  const bid=parse(t.bid,pp),ask=parse(t.ask,pp),min=parse(t.minNotional,qp),max=parse(t.maxNotional,qp);
  const cash=parse(t.availableQuote,qp),inventory=parse(t.availableBase,bp),fixed=parse(t.fixedFee,qp);
  const bps=atoms(t.feeBps,0);
  const clock=checkObservationClock(t.observedAt,t.maxAgeSeconds,nowMs);
  if(clock.problem)blockers.push(clock.problem);
  if(!/^[A-Z][A-Z0-9]{0,11}$/.test(t.base)||!/^[A-Z][A-Z0-9]{0,11}$/.test(t.quote)||t.base===t.quote)
    blockers.push("Declare distinct base and quote asset labels.");
  if(t.side!=="buy"&&t.side!=="sell")blockers.push("Unknown side.");
  if(bp===null||pp===null||qp===null)blockers.push("Declare each base, price and settlement precision from 0 to 12 decimals.");
  if(t.halted!==false)blockers.push("Declared market halt.");
  if(qty===null||qty===0n||step===null||step===0n||qty%step!==0n)blockers.push("Quantity must be positive and on the declared base-unit step.");
  if(limit===null||limit===0n||tick===null||tick===0n||limit%tick!==0n)blockers.push("Limit must be positive and on the declared price tick.");
  if(bid===null||ask===null||bid===0n||ask===0n||bid>ask||tick===null||tick===0n||bid%tick!==0n||ask%tick!==0n)blockers.push("Declare a positive, noncrossed quote on the price grid.");
  if(min===null||max===null||max===0n||min>max)blockers.push("Declare an ordered notional range in quote settlement units.");
  if(cash===null||inventory===null)blockers.push("Declare nonnegative settled available quote and base units.");
  if(bps===null||bps>10000n||fixed===null)blockers.push("Declare bounded whole fee basis points and nonnegative fixed quote fee.");
  let floor:bigint|null=null,ceiling:bigint|null=null,fee:bigint|null=null,modeledCash:bigint|null=null,modeledBase:bigint|null=null,marketable:boolean|null=null;
  if(bid!==null&&ask!==null&&bid>0n&&ask>=bid&&limit!==null&&limit>0n&&(t.side==="buy"||t.side==="sell"))
    marketable=t.side==="buy"?limit>=ask:limit<=bid;
  if(qty!==null&&qty>0n&&limit!==null&&limit>0n&&bp!==null&&pp!==null&&qp!==null){
    const {numerator,denominator}=grossQuoteRatio(qty,limit,bp,pp,qp);
    const lo=numerator/denominator,hi=ceilDiv(numerator,denominator);
    if(hi>MAX_ATOMS)blockers.push("Quote notional exceeds supported atomic bound.");
    else{
      floor=lo;ceiling=hi;
      if(min!==null&&numerator<min*denominator)blockers.push("Exact limit notional is below the declared minimum.");
      if(max!==null&&numerator>max*denominator)blockers.push("Exact limit notional exceeds the declared maximum.");
      if(lo===0n)blockers.push("Limit notional is below one quote settlement atom.");
      if(bps!==null&&bps<=10000n&&fixed!==null){
        const f=ceilDiv(numerator*bps,denominator*10000n)+fixed;
        if(f>MAX_ATOMS)blockers.push("Modeled fee exceeds supported atomic bound.");
        else{
          fee=f;
          if(cash!==null&&(t.side==="buy"||t.side==="sell")){
            modeledCash=t.side==="buy"?cash-hi-f:cash-f;
            if(modeledCash<0n)blockers.push("Insufficient settled quote resources under the stipulated limit and fee.");
          }
        }
      }
      if(inventory!==null&&(t.side==="buy"||t.side==="sell")){
        modeledBase=t.side==="sell"?inventory-qty:inventory;
        if(modeledBase<0n)blockers.push("Insufficient available base units; borrowing and shorting unsupported.");
      }
    }
  }
  return {blockers,basePlaces:bp,quotePlaces:qp,pricePlaces:pp,notionalFloor:floor,notionalCeiling:ceiling,fee,
    modeledQuoteAfter:modeledCash,modeledBaseAfter:modeledBase,marketable,ageSeconds:clock.age,executionAuthorized:false as const};
}
