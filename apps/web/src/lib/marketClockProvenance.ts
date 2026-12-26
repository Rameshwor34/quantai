import {MARKET_CSV_PIN,MARKET_META_PIN,type MarketResult,type MarketClock} from "./privateMarketIntake";
export const MARKET_DEMO_CUTOFF="2026-01-03T12:00:00Z";
export const MARKET_DEMO_CLOCK:MarketClock="retrospective_declared_row_availability";
export function validMarketCutoff(value:string){
 if(!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(value)||value.startsWith("0000"))return false;
 const t=Date.parse(value);
 return Number.isFinite(t)&&new Date(t).toISOString().replace(".000Z","Z")===value;
}
export function marketDemoDeclarations(clock:MarketClock|"",cutoff:string){
 return {clock:clock||MARKET_DEMO_CLOCK,cutoff:cutoff||MARKET_DEMO_CUTOFF,clockDefault:!clock,cutoffDefault:!cutoff};
}
export function marketFixtureState(result:MarketResult){
 const c=result.receipt.inputs.csv.sha256===MARKET_CSV_PIN,m=result.receipt.inputs.metadata.sha256===MARKET_META_PIN;
 return c&&m?"both_exact_fixture":c||m?"one_exact_fixture":"neither_exact_fixture";
}
export function marketSupportPartition(result:MarketResult){
 const c=result.receipt.coverage;
 const parts=[{label:"Available by declared clock",count:c.available_cells_as_of},{label:"Completed observed but unavailable",count:c.completed_but_unavailable_cells_as_of},{label:"Completed but missing in capture",count:c.missing_completed_cells_in_capture}];
 const total=c.completed_grid_cells_as_of;
 if(parts.reduce((a,x)=>a+x.count,0)!==total)throw Error("Completed support does not reconcile.");
 return {total,parts:parts.map(p=>({...p,share:total?p.count/total:null}))};
}
