/** Source-reported aggregates, not new model outputs or public JSON. */
export const GRAPH_REPORT_REVISION="ec4935e4669810d223c974dbe6b530d330e93031";
const root="https://github.com/Rameshwor34/quantai/blob/"+GRAPH_REPORT_REVISION+"/";
export const GRAPH_REPORT_URL=root+"reports/extension_280_milestones.md#m280-completed-independently-reconciled-registered-real-replay";
export const GRAPH_REGISTER_URL=root+"reports/extension_520_milestones.md";
export const GRAPH_RUNNER_REVISION="fc6c9ae7f56e6997e812358a7307bef104fe29dd";
export const GRAPH_RECEIPTS={
  checkpoint:"10a72ecf10dc5100309c0c2fc6a01d9ff396eba7066a03e8dbbd5e32d989e59a",
  runner:"4fc5f715a2cd408e4bc33b7d0b4ca1760431fde23894aeb152660c439912e80d",
  aggregate_audit:"8cd88ec8cda82ad47ecf10a505fa1d4661a4375a1f06dd7929526a3a12f1139c",
  family_audit:"04a92550f90df11fd13ca7445b97ffd2561177606aebb25d6f44f4bdd220686b",
} as const;
export const WINDOWS=[
  {window:"Pooled 35-49",historical:-.308565,corrected:-.299000,lo:-.318116,hi:-.279884,historicalDecision:"Not rejected",correctedDecision:"Not rejected"},
  {window:"Post-drift 43-49",historical:.006205,corrected:.000080,lo:-.006939,hi:.007099,historicalDecision:"Rejected",correctedDecision:"Not rejected"},
] as const;
export const SUPPORT={nodes:203769,edges:234355,features:165,unknown:157205,known:16670,illicit:1083,pre_known:9983,pre_illicit:914,post_known:6687,post_illicit:169,work_units:30,models:6,seeds:5,threshold:.5,train_steps:[1,34],test_steps:[35,49],marker:43};
export const MODELS=[
  {name:"LightGBM",family:"tree",pooled:.772699,post:null},
  {name:"Random forest",family:"tree",pooled:.770985,post:null},
  {name:"GraphSAGE",family:"GNN",pooled:.613447,post:null},
  {name:"GCN",family:"GNN",pooled:.569649,post:null},
  {name:"Logistic",family:"linear",pooled:.306677,post:.105360},
  {name:"EvolveGCN",family:"GNN",pooled:.235430,post:.048453},
] as const;
export const INFLUENCE={omit_GCN:.009474,omit_EvolveGCN:-.010275,macro_step:.013051,known_weighted:.005056,positive_weighted:.025669,sign_change_steps:["47-48","48-49"]};
export const LIMITS=[
  "Historical matched graph, seeds, threshold and pooled/post support; descriptive differences cannot be attributed to a single correction.",
  "Seed-paired intervals measure conditional model-training variability, not independent time-period or population uncertainty. Failure to reject is not equivalence.",
  "157,205 unknown labels (77.15%); causal edge handling and degrees do not establish temporal provenance of anonymous supplied features. No prospective holdout or operational AML inference.",
  "Influence and alternative macro/weighted step measures are post-hoc, distinct from registered pooled F1. Do not select a post-hoc family as an alternative registered conclusion.",
  "Published source report contains aggregate numbers only; full checkpoint, raw rows and audit file bytes remain local. Digests identify reported local files, not independently downloadable receipts.",
  "Stored BTC-X public JSON is a separate historical synthetic graph; stored Real Evidence JSON is historical real data. Neither is overwritten or presented as this corrected real result.",
] as const;
export function signed6(value:number){return (value>=0?"+":"")+value.toFixed(6);}
export function modelValueRows(window:"pooled"|"post"){
  if(window!=="pooled"&&window!=="post")throw new Error("Unknown model metric window.");
  return MODELS.map(m=>({name:m.name,family:m.family,value:m[window]}));
}
export function correctedGraphText(){
  return JSON.stringify({schema:"quantai-corrected-graph-report-excerpt-v1",source_revision:GRAPH_REPORT_REVISION,report:GRAPH_REPORT_URL,register:GRAPH_REGISTER_URL,runner_revision:GRAPH_RUNNER_REVISION,reported_local_file_sha256:GRAPH_RECEIPTS,scope:"Transcribed source-reported corrected real Elliptic aggregates, not rerun or authenticated raw results.",support:SUPPORT,registered_windows:WINDOWS.map(w=>({...w,descriptive_change:Number((w.corrected-w.historical).toFixed(6))})),pooled_and_reported_post_models:MODELS,post_hoc:INFLUENCE,limits:LIMITS},null,2)+"\n";
}
