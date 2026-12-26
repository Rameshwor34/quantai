import type { DeskSummary, DeskKind } from "./privateEvidenceDesk";
type Item=DeskSummary["items"][number];
export type DeskOutcome="descriptive"|"withheld"|"halted";
export const DESK_OUTCOMES=["descriptive","withheld","halted"] as const;
export function deskOutcome(r:Item):DeskOutcome{
 if(r.status==="whole_nav_withheld"||r.status==="no_paired_forecast_support")return "withheld";
 if(r.status==="pinned_offline_halted_fixture")return "halted";
 return "descriptive";
}
export function deskMeaning(r:Item){
 switch(r.status){
 case "descriptive_paired_returns":return "Paired return observations admitted; no independent price or execution check.";
 case "paired_forecast_support":return "Some issued rows have both forecasts and eligible labels; the paired count is not model accuracy.";
 case "no_paired_forecast_support":return "No eligible paired forecast rows; score comparison unavailable, not zero performance.";
 case "complete_snapshot_arithmetic":return "Whole snapshot arithmetic available; original marks and positions remain unverified.";
 case "whole_nav_withheld":return "Whole NAV unavailable; do not interpret missing values as zero or partial valuation.";
 case "pinned_offline_halted_fixture":return "Exact synthetic paper fixture; halt is observed in that rehearsal, not in a live account.";
 }
}
export function deskOrigin(r:Item){
 if(r.kind==="paper")return "Exact pinned synthetic fixture; never live-account evidence.";
 return r.pin_status==="generated_demo_pin_matches"?"Generated demo; locally computed pin, not independent.":"Supplied pin matches; source identity/independence unknown.";
}
export function deskView(summary:DeskSummary,family:DeskKind|"all",outcome:DeskOutcome|"all"){
 const rows=summary.items.map(r=>({ordinal:r.ordinal,kind:r.kind,outcome:deskOutcome(r),unit:r.reported_unit,count:r.reported_units,paired:r.paired_support_count,meaning:deskMeaning(r),origin:deskOrigin(r)}));
 const visible=rows.filter(r=>(family==="all"||r.kind===family)&&(outcome==="all"||r.outcome===outcome));
 return {rows,visible,counts:Object.fromEntries(DESK_OUTCOMES.map(k=>[k,rows.filter(r=>r.outcome===k).length])) as Record<DeskOutcome,number>};
}
