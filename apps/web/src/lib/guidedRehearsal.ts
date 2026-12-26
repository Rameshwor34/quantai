/** Guided local synthetic rehearsal. No user file admission, network or storage. */
import {DEMO_CSV,sha256,validateExternalCsv} from "./externalStrategyValidation";
import {DEMO_FORECAST_DECLARATION,DEMO_FORECAST_PIN,demoForecastBytes,validateForecastCsv} from "./externalForecastValidation";
import {demoPortfolioBytes,PORTFOLIO_DEMO_PIN,validatePortfolioJson} from "./privatePortfolioIntake";
import {demoStressBytes,runStressDemo,validatePrivateStress} from "./privatePortfolioStress";
import {demoReview} from "./privateStressReview";
import {demoProjectInputs,runLocalProject,projectManifest} from "./privateProjectLauncher";
import {demoDeskReceipts,deskSummary,deskCanonical} from "./privateEvidenceDesk";
import {demoPaperBytes,verifyPaperReceipt,PAPER_PIN} from "./paperReceipt";
import {runFillDemo,demoFillBytes,validatePrivateFills} from "./privateExecutedFills";
export const TOUR_STEPS=[
 {id:"strategy",title:"Validate strategy returns",route:"/validate/",scope:"Paired return observations, declared daily clock and gross/net basis. Local descriptive validation.",unit:"paired_return_observations"},
 {id:"forecast",title:"Evaluate binary forecasts",route:"/forecast/",scope:"As-of cutoff, paired availability and calibration; no as-issued market proof.",unit:"issued_forecast_rows"},
 {id:"portfolio",title:"Check a fixed basket",route:"/portfolio/",scope:"Exact cash/position/FX snapshot; stale and absent marks withheld.",unit:"fixed_basket_snapshots"},
 {id:"stress",title:"Stress hypothetical prices and FX",route:"/portfolio-stress/",scope:"Exact stipulated scenario arithmetic, not a forecast or probability.",unit:"hypothetical_scenarios"},
 {id:"review",title:"Review paired native receipts",route:"/stress-review/",scope:"Pinned aggregate pairing and visible identities; source-free review.",unit:"reviewed_scenarios"},
 {id:"project",title:"Compose a local validation project",route:"/project-launcher/",scope:"One consistent workflow, distinct source families, no pooled financial scores.",unit:"distinct_source_families"},
 {id:"desk",title:"Inspect an evidence desk",route:"/evidence-desk/",scope:"Structural aggregate receipt review; originals not recomputed by the desk.",unit:"aggregate_receipts"},
 {id:"paper",title:"Inspect the offline paper replay",route:"/paper/",scope:"Only pinned synthetic replay; no order entry or broker connection.",unit:"synthetic_paper_events"},
 {id:"ledger",title:"Reconcile a reported-fill ledger",route:"/ledger/",scope:"Synthetic fills and declared snapshots; no broker attestation.",unit:"synthetic_reported_fills"},
 {id:"controls",title:"Exercise failure boundaries",route:"/portfolio-stress/",scope:"Synthetic stale/missing evidence and rejected pin, no private source replay.",unit:"negative_controls"},
] as const;
type Step=typeof TOUR_STEPS[number];export type TourId=Step["id"];
type Facts={strategy:{unit:"paired_return_observations";count:6;paired:6},forecast:{unit:"issued_forecast_rows";count:33;paired:27},portfolio:{unit:"fixed_basket_snapshots";count:1;paired:null},stress:{unit:"hypothetical_scenarios";count:3;paired:null},review:{unit:"reviewed_scenarios";count:3;paired:null},project:{unit:"distinct_source_families";count:3;paired:null},desk:{unit:"aggregate_receipts";count:4;paired:null},paper:{unit:"synthetic_paper_events";count:18;paired:null},ledger:{unit:"synthetic_reported_fills";count:3;paired:null},controls:{unit:"negative_controls";count:3;paired:null}};
const FACTS:Facts={strategy:{unit:"paired_return_observations",count:6,paired:6},forecast:{unit:"issued_forecast_rows",count:33,paired:27},portfolio:{unit:"fixed_basket_snapshots",count:1,paired:null},stress:{unit:"hypothetical_scenarios",count:3,paired:null},review:{unit:"reviewed_scenarios",count:3,paired:null},project:{unit:"distinct_source_families",count:3,paired:null},desk:{unit:"aggregate_receipts",count:4,paired:null},paper:{unit:"synthetic_paper_events",count:18,paired:null},ledger:{unit:"synthetic_reported_fills",count:3,paired:null},controls:{unit:"negative_controls",count:3,paired:null}};
const OUTCOMES={strategy:"paired_descriptive_returns",forecast:"paired_forecast_availability",portfolio:"complete_snapshot_arithmetic",stress:"exact_hypothetical_sensitivity",review:"source_free_aggregate_review",project:"distinct_families_validated",desk:"aggregate_structure_only",paper:"pinned_halted_fixture",ledger:"matched_declared_snapshots",controls:"expected_rejection_and_withheld_states"} as const;
const MODES={strategy:"source_calculation",forecast:"source_calculation",portfolio:"source_calculation",stress:"source_calculation",review:"aggregate_review",project:"source_calculation",desk:"aggregate_review",paper:"pinned_receipt_review",ledger:"source_calculation",controls:"negative_synthetic_controls"} as const;
export type TourRow={id:TourId;unit:Step["unit"];count:number;paired:number|null;outcome:typeof OUTCOMES[TourId];evidence_mode:typeof MODES[TourId]};
function need(x:unknown,m:string):asserts x{if(!x)throw Error(m);}
const enc=(x:string)=>new TextEncoder().encode(x);
function row(id:TourId,count:number,paired:number|null):TourRow{
 const f=FACTS[id];need(count===f.count&&paired===f.paired,"Synthetic fixture support changed; rehearsal withheld.");
 return {id,unit:f.unit,count,paired,outcome:OUTCOMES[id],evidence_mode:MODES[id]};
}
/** The only public progression operation runs the next registered module. No arbitrary files or callbacks. */
export async function runTourStep(id:TourId):Promise<TourRow>{
 need(TOUR_STEPS.some(s=>s.id===id),"Unknown guided rehearsal step.");
 switch(id){
 case "strategy":{const r=await validateExternalCsv(enc(DEMO_CSV),{basis:"gross",calendar:"business_daily"});need(r.scope==="descriptive_only"&&r.cost_sensitivity.status==="available","Synthetic strategy check changed.");return row(id,r.coverage.observations,r.coverage.observations);}
 case "forecast":{const r=await validateForecastCsv(demoForecastBytes(),DEMO_FORECAST_DECLARATION);need(r.input.sha256===DEMO_FORECAST_PIN&&r.scope==="descriptive_only","Synthetic forecast pin/scope mismatch.");return row(id,r.coverage.issued_rows,r.paired.count);}
 case "portfolio":{const r=await validatePortfolioJson(demoPortfolioBytes());need(r.input.sha256===PORTFOLIO_DEMO_PIN&&r.complete_portfolio.nav_complete,"Synthetic portfolio snapshot withheld.");return row(id,1,null);}
 case "stress":{const r=await runStressDemo();need(r.receipt.scenarios.every(x=>x.complete&&x.native_currency_only_reconciled),"Synthetic scenario reconciliation withheld.");return row(id,r.receipt.scenarios.length,null);}
 case "review":{const r=await demoReview();need(r.mode==="aggregate_only_summary_review"&&r.scenario_reviews.every(x=>x.aggregate_identity_reviewed)&&!Object.values(r.authorization).some(Boolean),"Synthetic review scope or reconciliation changed.");return row(id,r.scenario_count,null);}
 case "project":{const x=await runLocalProject(demoProjectInputs()),r=projectManifest(x,"generated_demo");need(r.missing_kinds.length===0&&r.items.every(x=>x.source_recomputed)&&!Object.values(r.authorization).some(Boolean),"Synthetic project incomplete.");return row(id,r.items.length,null);}
 case "desk":{const x=await demoDeskReceipts(),r=deskSummary(x);need(r.missing_kinds.length===0&&r.sources_recomputed===0&&r.items.every(x=>x.body_and_frame_checked)&&!Object.values(r.authorization).some(Boolean),"Synthetic desk scope mismatch.");return row(id,r.items.length,null);}
 case "paper":{const r=await verifyPaperReceipt(demoPaperBytes());need(r.file_sha256===PAPER_PIN&&r.receipt.summary.halted&&r.receipt.mode==="offline-paper","Pinned halted replay check changed.");return row(id,r.receipt.summary.observations,null);}
 case "ledger":{const r=await runFillDemo();need(r.receipt.status==="matched_declared_snapshots"&&r.receipt.cash_conservation&&r.receipt.inventory.conservation,"Synthetic ledger mismatch.");return row(id,r.receipt.coverage.fill_count,null);}
 case "controls":{
  const p=JSON.parse(new TextDecoder().decode(demoPortfolioBytes()));p.positions[0].mark=null;
  const pb=enc(JSON.stringify(p)),scenario=demoStressBytes().scenario;
  const s=await validatePrivateStress(pb,scenario,{mode:"local_computed"});
  need(!s.receipt.baseline.nav_complete&&s.receipt.scenarios.every(x=>!x.complete&&x.stressed_nav_base_minor===null),"Missing-mark stress was not withheld.");
  let rejected=false;try{await validatePrivateFills(demoFillBytes(),{mode:"supplied",sha:"0".repeat(64)});}catch(e){rejected=e instanceof Error&&e.message.includes("does not match");}
  need(rejected,"Wrong ledger pin did not reject.");
  const f=JSON.parse(new TextDecoder().decode(demoFillBytes()));f.closing.cash="964.8";const mismatch=await validatePrivateFills(enc(JSON.stringify(f)),{mode:"local_computed"});
  need(mismatch.receipt.status==="snapshot_mismatch","Declared snapshot mismatch not detected.");
  return row(id,3,null);
 }
 }
}
function checkPrefix(rows:TourRow[]){
 need(Array.isArray(rows)&&rows.length<=TOUR_STEPS.length,"Invalid rehearsal state.");
 rows.forEach((r,i)=>{const id=TOUR_STEPS[i].id;need(r.id===id&&deskCanonical(r)===deskCanonical(row(id,FACTS[id].count,FACTS[id].paired)),"Rehearsal progression or summary mismatch.");});
}
export async function advanceTour(rows:TourRow[]){
 checkPrefix(rows);need(rows.length<TOUR_STEPS.length,"Rehearsal already complete.");return [...rows,await runTourStep(TOUR_STEPS[rows.length].id)];
}
export function tourSummary(rows:TourRow[]){
 checkPrefix(rows);
 return {schema:"quantai-guided-synthetic-rehearsal-v1",origin:"bundled_generated_synthetic_only",scope:"local workflow rehearsal, not a customer pilot",status:rows.length===TOUR_STEPS.length?"synthetic_rehearsal_complete":"rehearsal_incomplete",steps_completed:rows.length,steps_total:TOUR_STEPS.length,
 steps:rows.map(x=>({...x})),remaining_steps:TOUR_STEPS.slice(rows.length).map(x=>x.id),
 authorization:{customer_pilot:false,source_rights:false,commercial_release:false,data_redistribution:false,actual_orders:false,market_or_model_performance:false,valuation_certification:false,security_clearance:false,measured_customer_savings:false},
 limitations:["All inputs are bundled synthetic fixtures; no customer records or real market evidence are admitted.","The guided sequence invokes local browser calculations or aggregate/pinned receipt checks as explicitly reported; aggregate and paper review are not source recomputation.","The negative controls intentionally use mutated generated data; expected withheld and mismatch states are not real-world outcomes.","Observation units remain separate, repeated fixture families are not independent samples, and no pooled score is calculated.","Matching fixture pins are not independent customer attestation or a commercial license determination.","Route links navigate to separate tools; their private-source modes require deliberate local user admission and rights review.","The report is deterministic descriptive rehearsal evidence, not independent certification, product adoption, measured savings, or proof of deployment."]};
}
export async function tourReceipt(rows:TourRow[]){
 const body=tourSummary(rows);return deskCanonical({schema:"quantai-guided-synthetic-rehearsal-envelope-v1",encoding:"sorted_keys_ecmascript_json_utf8",body,content_sha256:await sha256(enc(deskCanonical(body)))})+"\n";
}
