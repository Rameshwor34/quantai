/** Pinned, transcribed aggregate evidence. Source documents are the authority; no public JSON is rewritten. */
export const AUDIT_REVISION="fc5dd11f95d67f8464f123e98f2dda0d04ae0962";
export const REPLAY_REVISION="0963a38233560b85348a9548a93c924a64b7d9aa";
export const CRYPTO_REPLAY_REVISION="c604ac54767d14fc8a225228a39ef8fad8f33f79";
export const CRYPTO_REPLAY_RECEIPT="4c14f1149e0ea349925e202f23b4e87bb4f749e2e3dd5ed729d053c7aec9ed8c";
export const REPLAY_RECEIPT="97c23455ac26dce7a9755f90ae40d3ac3b6010b03ebdddd0b68793a6e1453f2f";
export const PUBLIC_RECEIPT="ca394278b44105a1eedb839d0cbef6f64d702713a9831a4de28c9b13f5beb418";
export const DOCS=[
  {path:"reports/extension_40_milestones.md",title:"M001–M040"},
  {path:"reports/extension_80_milestones.md",title:"M041–M080"},
  {path:"reports/extension_120_milestones.md",title:"M081–M120 (completed replay)"},
  {path:"reports/extension_160_milestones.md",title:"M121–M160"},
  {path:"reports/extension_200_milestones.md",title:"M161–M200"},
  {path:"reports/extension_240_milestones.md",title:"M201–M240 (completed crypto replay)"},
  {path:"reports/preregistration.md",title:"Pre-registration"},
  {path:"reports/paper.md",title:"Research report"},
  {path:"reports/statistical_input_integrity.md",title:"Statistical input integrity"},
  {path:"reports/public_artifact_receipt.json",title:"323-file public artifact receipt"},
  {path:"DATASETS.md",title:"Data provenance, licence and coverage register"},
  {path:"README.md",title:"Project and local workflow guide"},
  {path:"scripts/verify_public_artifacts.py",title:"Public byte-identity verification"},
  {path:"scripts/replay_quantai.py",title:"Replay planner, runner and verifier"},
  {path:"scripts/audit_campaign_artifacts.py",title:"Campaign arithmetic audit"},
  {path:"scripts/build_evidence_bundle.py",title:"Documentation-only evidence bundle"},
  {path:"scripts/audit_btcx_campaign.py",title:"Bounded AML policy replay"},
  {path:"scripts/audit_crypto_admission.py",title:"Crypto admission audit"},
  {path:"scripts/audit_aggregate_risk.py",title:"Synthetic risk CLI"},
  {path:"scripts/run_execution_study.py",title:"Synthetic execution CLI"},
  {path:"scripts/verify_research_release.py",title:"Pinned release verification"},
  {path:"scripts/audit_crypto_peg_proxy.py",title:"Local crypto peg-proxy audit"},
] as const;
export type AuditPath=typeof DOCS[number]["path"];
export function auditUrl(path:AuditPath) {
  if(!DOCS.some(d=>d.path===path))throw new Error("Unlisted audit document.");
  return `https://github.com/Rameshwor34/quantai/blob/${AUDIT_REVISION}/${path}`;
}
export const REPLAY_ROWS=[
  ["H1 seed 42 net Sharpe difference (LightGBM minus ridge)","-2.03644","-2.01846"],
  ["H1 95% paired interval","[-2.96512, -1.15539]","[-2.93207, -1.14734]"],
  ["H2 mean LightGBM random-fold inflation","+2.09245","+1.80719"],
  ["H2 across-seed interval","[1.52473, 2.66017]","[1.09821, 2.51617]"],
  ["Best honest model","Momentum","Momentum"],
  ["Best honest mean net Sharpe","1.57157","1.55896"],
  ["SPA consistent p","1.0","1.0"],
  ["DSR","6.38478e-13","4.25837e-24"],
  ["DSR/SPA gate","FAIL","FAIL"],
] as const;
export const CRYPTO_REPLAY_ROWS=[
  ["H1 seed 42 LightGBM minus ridge Sharpe","+0.16401","-0.00666"],
  ["H1 interval","[-1.22513, 1.50810]","[-1.40529, 1.38096]"],
  ["H2 mean LightGBM random-fold inflation","+3.08112","+2.67525"],
  ["H2 across-seed interval","[2.37764, 3.78460]","[2.12146, 3.22905]"],
  ["Best honest model","1/N","1/N"],
  ["Best honest mean net Sharpe","0.17411","0.05146"],
  ["SPA consistent p","1.0","1.0"],
  ["DSR","8.72481e-23","8.96090e-12"],
  ["DSR/SPA gate","FAIL","FAIL"],
] as const;
export type EvidenceClass="historical"|"corrected_synthetic"|"bounded_real_graph"|"real_heuristic"|"prospective";
export const CLASS_OPTIONS:{value:"all"|EvidenceClass;label:string}[]=[
  {value:"all",label:"All evidence classes"},
  {value:"historical",label:"Historical snapshots"},
  {value:"corrected_synthetic",label:"Corrected synthetic experiments"},
  {value:"bounded_real_graph",label:"Bounded real graph"},
  {value:"real_heuristic",label:"Real-data heuristic audit"},
  {value:"prospective",label:"Prospective / unvalidated"},
];
interface EvidenceEntry{ id:string;category:EvidenceClass;title:string;status:string;summary:string;details:string[];source:AuditPath; }
export const ENTRIES:EvidenceEntry[]=[
  {id:"historical",category:"historical",title:"Published backtest, real evidence, graph and mining aggregates",status:"Historical snapshot",
    summary:"Stored campaigns predate the initial algorithm corrections. Their original values remain available, not a validation of the current implementation.",
    details:["Historical arithmetic was independently checked, not prospective model skill. M120 report records 432 logged synthetic trials / 576 saved configurations; each historical real equity and crypto campaign recorded 216 logged / 288 saved configurations.",
      "The receipt identifies 323 public JSON files (288 runs, 24 risk results, 3 synthetic return panels); it authenticates bytes, not the scientific validity of the study.",
      "Published Risk Studio snapshots were separately regenerated from the same committed synthetic return panels. They are not reruns of the real trading campaigns."],source:"reports/extension_120_milestones.md"},
  {id:"m120",category:"corrected_synthetic",title:"M120 full corrected synthetic equities replay",status:"Completed, reopened synthetic holdout",
    summary:"216 new trials; H1 difference remained negative, H2 inflation remained positive, best honest model remained Momentum, and the DSR/SPA gate still failed.",
    details:["Pinned runner 0963a38; 1,331.094 seconds, exit 0; 154 output files verified against original local receipt.",
      "648 penalized trials (432 prior + 216 new), 288 saved configurations, 144 lab runs and 1,158 evaluation days; maximum independently recomputed arithmetic error below 3.8e-8.",
      "Five development label starts at the holdout boundary excluded. Development evaluation: 2021-02-04 to 2025-07-14. Reopened synthetic holdout: 2025-07-22 to 2026-12-31. Not an untouched or real-world holdout; dates are synthetic.",
      "Matched-clock comparison: 1,156 dates (2021-02-08 to 2025-07-14), 216 distinct configurations, 72 duplicate aliases omitted. Largest absolute matched Sharpe change +0.72181 (LSTM survivor-universe random-fold zero-cost seed 44). Training boundaries and fitted models differed; not causal.",
      "The frozen runner's note calling holdout data real was incorrect; inputs and campaign summary confirm synthetic. Original bytes retained; subsequent code corrects the note. Receipt v1 lacks post-run source verification. Legacy bootstrap tail fraction is not a null-centered p-value."],source:"reports/extension_120_milestones.md"},
  {id:"m240",category:"corrected_synthetic",title:"M240 full corrected synthetic crypto replay",status:"Completed, reopened synthetic holdout",
    summary:"H1 estimate crossed zero but both intervals include zero; H2 inflation remains positive, best honest model remains 1/N, and the DSR/SPA gate fails before and after.",
    details:["Frozen runner c604ac5; 487.922 seconds, exit 0; 154 outputs verified, input bytes unchanged, post-run source revision and dependency lock unchanged (v2 receipt).",
      "216 new logged trials, 864 including 648 prior; 288 saved configurations, 144 lab runs; maximum absolute independently reconciled arithmetic error below 3.6e-8; no audit warnings.",
      "Development evaluation 1,073 days, 2022-07-20 to 2025-06-26; five boundary starts excluded. Reopened synthetic holdout 2025-07-02 to 2026-12-31 (548 simulated observations).",
      "Matched clock 1,071 dates, 2022-07-22 to 2025-06-26; 216 distinct configurations, 72 baseline aliases omitted. Largest absolute matched Sharpe change +1.11336, LSTM PIT random-fold zero-cost seed 44.",
      "Synthetic 50-pair panel, not real Coin Metrics or peg-proxy selection audit. Byte identity and accounting are not prospective validation."],source:"reports/extension_240_milestones.md"},
  {id:"synthetic-studies",category:"corrected_synthetic",title:"Synthetic risk and execution studies",status:"Completed bounded experiments",
    summary:"Three canonical synthetic panels; 18 execution paths and 12 forecast comparisons plus 27 allocation scenarios. These are hypothetical and not market performance estimates.",
    details:["Execution study uses two predetermined allocators and three caps, 1,008 bars per path; all 18 reconcile, with 21 aligned contrast bridges within 1e-6. ADV is hypothetical.",
      "Risk study has 888 evaluation observations per panel after warm-up; score comparisons and conditional bootstrap intervals do not establish a universal winning allocator. FZ0 suppressed outside its domain."],source:"reports/extension_200_milestones.md"},
  {id:"real-graph",category:"bounded_real_graph",title:"Repeated-seed bounded Elliptic policy replay",status:"Completed, exploratory real subset",
    summary:"Three real and three synthetic samples of 4,900 nodes each; real induced edges 151–180. At review budget 10, zero known positives after the marker in all six seeds.",
    details:["Fit steps 1–20, calibration 21–27, policy selection 28–34, test 35–49. Real calibrated-minus-raw mean Brier deltas pre/post -0.19508/-0.23534 and log loss -1.33094/-1.77065.",
      "Sparse induced graphs and partial labels cannot establish full-graph operational quality. Unknown reviews cannot establish true-positive yield; no full registered H3 rerun."],source:"reports/extension_200_milestones.md"},
  {id:"crypto-heuristic",category:"real_heuristic",title:"Real Coin Metrics price-peg eligibility sensitivity",status:"Completed local heuristic audit",
    summary:"2,258 existing local CSVs; 12,430 candidate-months. A cutoff-only USD-price proxy, not verified stablecoin issuer taxonomy or model performance.",
    details:["858 peg, 7,212 nonpeg, 285 ambiguous, 4,075 unknown. Strict 90 complete prior calendar days, within ±5% of USD 1, >=90% peg or <=10% nonpeg.",
      "Include all: 4,290 selected asset-months / 94 assets. Exclude peg proxy: 4,279 / 92. Conservative supported nonpeg: 4,242 / 83. Source-vintage uncertainty remains; registered defaults and public data unchanged.",
      "No claim of corrected real-trading benchmark or new skill; distinct from M240 synthetic campaign."],source:"reports/extension_240_milestones.md"},
  {id:"unvalidated",category:"prospective",title:"Corrected real campaigns and operational deployment",status:"Not independently validated",
    summary:"The pinned report register does not establish independently prospective trading performance, operational AML, or profitable mining.",
    details:["M120 and M240 are corrected synthetic campaigns. The pinned sixth register does not include completed corrected full real-market campaigns or a full registered graph replay; neither retrospective nor prospective validation is implied.",
      "Historical equity provenance includes a one-day price/membership endpoint discrepancy. No delisting returns; 53 of 773 historical members have no usable prices, vendor conflicts and missing coverage remain.",
      "A bounded local crypto rebuild used 2,258 existing files, 241,913 canonical rows and 110 candidates. Insufficient pre-study observations meant the frozen stablecoin filter dropped zero stablecoins; publication/revision latency unverified. No claim of new trading skill.",
      "No market order, broker, mining rig or personal AML classification. Future work needs licensed sources, frozen point-in-time windows, untouched evaluation and independent reproduction."],source:"reports/extension_240_milestones.md"},
];
export function filterAudit(category:"all"|EvidenceClass){
  if(!CLASS_OPTIONS.some(c=>c.value===category))throw new Error("Unknown evidence category.");
  return category==="all"?ENTRIES:ENTRIES.filter(e=>e.category===category);
}
export const LICENSES=[
  ["Coin Metrics community data","CC BY-NC 4.0; attribute Coin Metrics, Inc.","Non-commercial. Commercial use requires suitable separate permission or replacement."],
  ["Elliptic Bitcoin data","CC BY-NC-ND 4.0","Non-commercial, no derivatives. Raw or modified rows not republished."],
  ["Yahoo Finance prices","Provider terms; local research only","Public access does not permit unrestricted redistribution or commercial use."],
  ["Synthetic panels","CC0 (project-generated)","Not observations of real markets; results do not establish live profitability."],
  ["Project code licence","Metadata declares MIT; root LICENSE/COPYING absent at pinned release preflight","Do not infer an explicit grant from metadata alone. Verify code and source rights before reuse or commercialization."],
  ["Other listed sources","Dataset-specific terms / licence checks","Verify at the source before downloading, reproducing or reusing."],
] as const;
export const STEPS=[
  {title:"1. Verify the pinned public artefacts (read-only)",note:"Run from repository root at the pinned audit revision using a local installed Python environment. No data download or model retraining.",
    command:"python scripts/verify_public_artifacts.py --verify-receipt reports/public_artifact_receipt.json --summary",source:"scripts/verify_public_artifacts.py"},
  {title:"2. Reproduce the bounded synthetic CLI studies",note:"Run separately on the three committed synthetic return panels; output is aggregate JSON to stdout. Requires the project's installed Python dependencies.",
    command:"python scripts/run_execution_study.py\npython scripts/audit_aggregate_risk.py",source:"reports/extension_200_milestones.md"},
  {title:"3. Plan an intentional isolated M120-style replay",note:"Optional heavyweight local run; use a separate clean checkout at the original replay revision and compatible local inputs. Substitute quoted placeholders. The historical synthetic holdout is reopened, never independently validated.",
    command:`python scripts/replay_quantai.py plan --repo "REPLAY_CHECKOUT" --data-dir "LOCAL_DATA" --kind campaign --data synthetic --markets equities --prior-trials 432 --holdout-reason "Reopened synthetic holdout for label-safe replay"\npython scripts/replay_quantai.py run --repo "REPLAY_CHECKOUT" --data-dir "LOCAL_DATA" --kind campaign --data synthetic --markets equities --prior-trials 432 --holdout-reason "Reopened synthetic holdout for label-safe replay" --job-id NEW_JOB_ID --timeout-seconds 3600`,source:"scripts/replay_quantai.py"},
  {title:"4. Verify or compare an existing replay",note:"Verify the original M120 local receipt against the pinned digest; substitute the actual original replay folder and matching input root. Do not reuse this digest for a new run; independently retain that run's digest. Audit and compare require the actual results directory.",
    command:`python scripts/replay_quantai.py verify "ORIGINAL_M120_JOB_FOLDER" --expected-sha256 ${REPLAY_RECEIPT} --data-dir "MATCHING_LOCAL_DATA"\npython scripts/audit_campaign_artifacts.py "CAMPAIGN_RESULT_FOLDER"\npython scripts/replay_quantai.py compare "HISTORICAL_RESULTS" "NEW_RESULTS"`,source:"reports/extension_120_milestones.md"},
  {title:"5. Plan and optionally repeat M240 synthetic crypto",note:"Use a clean checkout at the original c604ac5 runner revision and matching synthetic data. 648 prior trials, reopened synthetic holdout; this is not the real Coin Metrics audit. A new run needs a fresh job ID.",
    command:`python scripts/replay_quantai.py plan --repo "CRYPTO_REPLAY_CHECKOUT" --data-dir "LOCAL_DATA" --kind campaign --data synthetic --markets crypto --prior-trials 648 --holdout-reason "Reopened synthetic crypto holdout for corrected replay"\npython scripts/replay_quantai.py run --repo "CRYPTO_REPLAY_CHECKOUT" --data-dir "LOCAL_DATA" --kind campaign --data synthetic --markets crypto --prior-trials 648 --holdout-reason "Reopened synthetic crypto holdout for corrected replay" --job-id NEW_CRYPTO_JOB_ID --timeout-seconds 3600`,source:"reports/extension_240_milestones.md"},
  {title:"6. Verify the original M240 receipt",note:"Use the recorded original local job folder and matching inputs. M240 v2 includes post-run clean source and dependency-lock checks. This digest cannot verify another run.",
    command:`python scripts/replay_quantai.py verify "ORIGINAL_M240_JOB_FOLDER" --expected-sha256 ${CRYPTO_REPLAY_RECEIPT} --data-dir "MATCHING_LOCAL_DATA"`,source:"scripts/replay_quantai.py"},
  {title:"7. Optional bounded real graph audit",note:"Only if licensed local Elliptic parquet already exists; otherwise the CLI reports unavailable. Never publish raw rows. Synthetic-only mode is also supported.",
    command:"python scripts/audit_btcx_campaign.py --dataset both --max-nodes-per-step 100 --budget 10",source:"scripts/audit_btcx_campaign.py"},
  {title:"8. Optional local Coin Metrics peg-proxy audit",note:"Read-only aggregate price behavior proxy from existing licensed CSVs; no issuer taxonomy, no training or public data rewrite.",
    command:"python scripts/audit_crypto_peg_proxy.py --csv-dir LOCAL_COIN_METRICS_CSV --start 2017-01-01 --end 2026-05-23 --top-n 40",source:"scripts/audit_crypto_peg_proxy.py"},
  {title:"9. Verify exact pinned research release",note:"Run from a clean checkout at the pinned documentation revision; --smoke checks documented help commands. Does not run campaigns.",
    command:`python scripts/verify_research_release.py --revision ${AUDIT_REVISION} --smoke`,source:"scripts/verify_research_release.py"},
  {title:"10. Rebuild the documentation-only bundle",note:"Use a fresh non-existing ZIP path; no data/weights included. Store the actual computed bundle digest separately, then substitute that value in verify.",
    command:`python scripts/build_evidence_bundle.py build --revision ${AUDIT_REVISION} --out "NEW_DOCUMENTATION_BUNDLE.zip"\npython scripts/build_evidence_bundle.py verify "NEW_DOCUMENTATION_BUNDLE.zip" --expected-sha256 INDEPENDENT_BUNDLE_DIGEST`,source:"scripts/build_evidence_bundle.py"},
] as const;
export function reproductionText(){
  return ["QuantAI pinned research reproduction plan","Documentation revision: "+AUDIT_REVISION,
    "Original synthetic M120 replay revision: "+REPLAY_REVISION,
    "Original synthetic M240 replay revision: "+CRYPTO_REPLAY_REVISION,
    "Public snapshot digest: "+PUBLIC_RECEIPT,
    "Original M120 receipt digest: "+REPLAY_RECEIPT,
    "Original M240 receipt digest: "+CRYPTO_REPLAY_RECEIPT,
    "Research and education only; no trading, operational AML or investment advice.",
    "Use the correct pinned worktree and dependencies; substitute placeholders, never overwrite original artifacts.",
    ...STEPS.flatMap(s=>["",s.title,s.note,s.command,"Source: "+auditUrl(s.source)]),
    "", "Pinned milestone documents (240 milestones):",...DOCS.map(d=>d.title+": "+auditUrl(d.path))].join("\n");
}
