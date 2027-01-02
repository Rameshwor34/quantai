import {utcMillis,type TapeView} from "./marketTape";

/** Fixed UTC bins of the already-admitted prefix, not venue candles or volume. */
export const BAR_INTERVALS=[15,30,60,300,3600] as const;
export type BarInterval=typeof BAR_INTERVALS[number];
export const BAR_WINDOW=24;
export type ObservedBar={startMillis:number;endMillis:number;count:number;open:string|null;high:string|null;low:string|null;close:string|null;cutoffInside:boolean};
export type ObservedBarWindow={intervalSeconds:BarInterval;cutoffUtc:string;olderAccepted:number;bars:ObservedBar[]};
export function observedBars(view:TapeView,cutoffUtc:string,intervalSeconds:BarInterval):ObservedBarWindow{
 if(!BAR_INTERVALS.includes(intervalSeconds))throw Error("Unsupported interval.");
 const cut=utcMillis(cutoffUtc),step=intervalSeconds*1000,end=Math.floor(cut/step)*step+step;
 const start=end-BAR_WINDOW*step;
 // The canonical tape only permits years 0001–9999. The fixed grid may span
 // beyond a canonical source date at its extremes; do not synthesize observations.
 const bars=Array.from({length:BAR_WINDOW},(_,i):ObservedBar=>{
  const lo=start+i*step,hi=lo+step;
  return {startMillis:lo,endMillis:hi,count:0,open:null,high:null,low:null,close:null,cutoffInside:cut>=lo&&cut<hi};
 });
 let olderAccepted=0;
 for(const tick of view.accepted){
  const event=utcMillis(tick.eventUtc),received=utcMillis(tick.receivedUtc);
  if(received>cut||event>received)throw Error("Bar input exceeds the selected evidence clock.");
  if(event<start){olderAccepted++;continue;}
  const b=bars[Math.floor((event-start)/step)];
  if(!b)throw Error("Bar input beyond interval window.");
  // Tape ticks are at most fifteen digits; integral comparison is exact.
  const price=tick.priceTicks,n=Number(price);
  if(b.count===0){b.open=price;b.high=price;b.low=price;}
  else {if(n>Number(b.high))b.high=price;if(n<Number(b.low))b.low=price;}
  b.close=price;b.count++;
 }
 return {intervalSeconds,cutoffUtc,olderAccepted,bars};
}
