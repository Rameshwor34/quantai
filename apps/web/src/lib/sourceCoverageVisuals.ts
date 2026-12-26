/** Exact display-only derivations from an admitted aggregate receipt. No raw-source processing. */
import {CATEGORY,CODES,YEARS,coverageSummary,type CoverageReview,type CoverageView,type Code} from "./sourceCoverageReview";
export type CoverageYear=typeof YEARS[number];
export type CoverageCell={year:CoverageYear;code:Code;category:string;total:number;observed:number;reconciled:number;quarantined:number;notObserved:number;intensity:0|1|2|3|4};
function requireThat(x:unknown,m:string):asserts x{if(!x)throw Error(m);}
function count(x:number,lo:number,hi:number){requireThat(Number.isSafeInteger(x)&&x>=lo&&x<=hi,"Invalid coverage display count.");return x;}
export function intensity(reconciled:number,total:number):CoverageCell["intensity"]{
 count(total,1,54);count(reconciled,0,total);
 return reconciled===0?0:reconciled===total?4:reconciled*4>=total*3?3:reconciled*2>=total?2:1;
}
export function cellText(c:CoverageCell){
 return c.year+" "+c.category+": "+c.reconciled+" of "+c.total+" source labels reconciled; "+c.quarantined+" observed quarantined; "+c.notObserved+" not observed for this contract.";
}
export function coverageVisualModel(r:CoverageReview,view:CoverageView,selectedYear:CoverageYear){
 requireThat(YEARS.includes(selectedYear),"Invalid coverage display year.");
 const summary=coverageSummary(r,view),visible=summary.view.coverage_exposed;
 const timeline=[
 {id:"before",label:"Before response completion",state:"Withhold captured coverage",stamp:null,active:view==="before"},
 {id:"at_capture",label:"Recorded capture",state:"Observed snapshot only",stamp:visible?summary.view.latest_capture_complete_utc:null,active:view==="at_capture"},
 {id:"next_due",label:"Next tentative release due",state:"Refresh required; no inferred report label",stamp:visible?summary.view.next_tentative_release_due_utc:null,active:view==="next_due"}
 ] as const;
 const cells:CoverageCell[]=visible?YEARS.flatMap(year=>{
  const a=r.annual[year],total=count(a.report_labels,1,54);
  return CODES.map(code=>{
   const o=a.selected_codes[code],observed=count(o.observed_labels,0,total),reconciled=count(o.reconciled_labels,0,observed);
   return {year,code,category:CATEGORY[code],total,observed,reconciled,quarantined:observed-reconciled,notObserved:total-observed,intensity:intensity(reconciled,total)};
  });
 }):[];
 const breakdown=cells.filter(c=>c.year===selectedYear);
 let currentAllSource:null|{total:number;quarantined:number;nonQuarantined:number}=null;
 if(visible&&(selectedYear==="2025"||selectedYear==="2026")){
  const d=r.detail[selectedYear],total=count(d.source_rows,1,100000),quarantined=count(d.quarantine_rows,0,total);
  currentAllSource={total,quarantined,nonQuarantined:total-quarantined};
 }
 return {visible,timeline,cells,breakdown,currentAllSource};
}
