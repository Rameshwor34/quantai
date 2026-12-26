/** Single source of route labels, groups and evidence scopes. No data access. */
export const GROUPS=["Research","Data","Validation","Risk","Paper","Evaluation"] as const;
export type Group=typeof GROUPS[number];
export type EvidenceMode="stored_snapshot"|"historical_evidence"|"reference_method"|"local_validation"|"synthetic_replay"|"local_review";
type Route={href:string;label:string;group:Group;mode:EvidenceMode;detail:string;keywords:string};
export const ROUTES:readonly Route[]=[
 {href:"/",label:"Backtest Lab",group:"Research",mode:"stored_snapshot",detail:"Stored trading experiments, leakage safeguards and cost comparisons; inspect each run's provenance.",keywords:"returns alpha equity crypto strategy benchmark"},
 {href:"/evidence/",label:"Real evidence",group:"Research",mode:"historical_evidence",detail:"Historical evidence and its coverage; not live prices or independently rerun current results.",keywords:"actual observed market results historical dataset"},
 {href:"/model-evidence/",label:"Model Evidence Review",group:"Research",mode:"local_review",detail:"Pinned retrospective CFTC open-interest ridge aggregate: paired error, support, suppression and limits; no trading or source replay.",keywords:"ridge model forecast open interest cftc paired mae diagnostics"},
 {href:"/btcx/",label:"BTC-X Chain Graph",group:"Research",mode:"stored_snapshot",detail:"Graph research snapshots and provenance; not real-time transaction monitoring.",keywords:"bitcoin blockchain crypto graph nodes"},
 {href:"/mine/",label:"MineAI Desk",group:"Research",mode:"stored_snapshot",detail:"Hypothetical mining economics and scenarios; no active mining or profit promise.",keywords:"bitcoin hardware electricity economics scenarios"},
 {href:"/market-intake/",label:"Market data intake",group:"Data",mode:"local_validation",detail:"Private local bar/quote receipt checks and generated evidence; data rights unverified.",keywords:"market data prices quote bars csv source timing"},
 {href:"/session-ledger/",label:"Declared Session Ledger",group:"Data",mode:"local_validation",detail:"Caller-declared UTC sessions, gap and availability support; no official exchange calendar or live feed.",keywords:"calendar session trading market ohlcv holiday overnight capture"},
 {href:"/source-coverage/",label:"Source Coverage Explorer",group:"Data",mode:"local_review",detail:"Pinned local CFTC aggregate coverage, retrospective source labels and capture/refresh boundary; no live feed.",keywords:"cftc futures positions historical coverage source labels macro data refresh"},
 {href:"/method/",label:"Method & data",group:"Data",mode:"reference_method",detail:"Methods, source boundaries and evidence provenance.",keywords:"documentation sources methodology research license"},
 {href:"/validate/",label:"Validate strategy",group:"Validation",mode:"local_validation",detail:"Local paired strategy and benchmark return calculations; not performance certification.",keywords:"csv backtest returns benchmark costs sharpe"},
 {href:"/forecast/",label:"Validate forecasts",group:"Validation",mode:"local_validation",detail:"Local binary probability, paired support and calibration checks.",keywords:"ai machine learning probability labels brier calibration"},
 {href:"/ledger/",label:"Executed fill ledger",group:"Validation",mode:"local_validation",detail:"Local declared cash and inventory reconciliation; not broker authentication.",keywords:"executed fill trading ledger reconciliation"},
 {href:"/risk/",label:"Risk Studio",group:"Risk",mode:"stored_snapshot",detail:"Stored portfolio-risk experiments; distinguish corrected code from historical artifacts.",keywords:"risk allocation optimization covariance portfolio"},
 {href:"/portfolio/",label:"Validate portfolio",group:"Risk",mode:"local_validation",detail:"Exact local fixed-basket mark and FX snapshot; missing or stale inputs withheld.",keywords:"valuation cash holdings currency fx nav"},
 {href:"/portfolio-tables/",label:"Portfolio Table Intake",group:"Risk",mode:"local_validation",detail:"Neutral authorized portfolio tables or exact native JSON; incomplete valuation withheld.",keywords:"portfolio table csv holdings cash marks fx normalization"},
 {href:"/portfolio-stress/",label:"Portfolio Stress Lab",group:"Risk",mode:"local_validation",detail:"Hypothetical local price and FX shock arithmetic, not forecast or liquidation.",keywords:"stress scenario fx shocks sensitivity"},
 {href:"/stress-review/",label:"Stress Evidence Review",group:"Risk",mode:"local_review",detail:"Pinned native aggregate pairing; visible arithmetic checks, not original-source replay.",keywords:"stress receipt review evidence native"},
 {href:"/paper/",label:"Paper Lab",group:"Paper",mode:"synthetic_replay",detail:"Pinned generated offline replay; no order entry or broker connection.",keywords:"paper trading synthetic replay order fills"},
 {href:"/paper-risk/",label:"Paper Risk Review",group:"Paper",mode:"local_review",detail:"Native shadow diagnostics, unknown NAV and prospective status; unchanged baseline fills.",keywords:"shadow risk breaker recovery paper receipt"},
 {href:"/demo-tour/",label:"Guided Rehearsal",group:"Evaluation",mode:"synthetic_replay",detail:"Run the generated local workflows and negative controls; not a customer pilot.",keywords:"demo walkthrough onboarding start design partner"},
 {href:"/project-launcher/",label:"Project Launcher",group:"Evaluation",mode:"local_validation",detail:"Compose separate local validation families without pooled financial scores.",keywords:"project workflow local files strategy forecast portfolio"},
 {href:"/evidence-desk/",label:"Evidence Desk",group:"Evaluation",mode:"local_review",detail:"Review local aggregate receipts; no original-source replay.",keywords:"receipt review evidence aggregate file"},
 {href:"/buyer-readiness/",label:"Buyer Readiness Review",group:"Evaluation",mode:"local_review",detail:"Private checklist of native reported checks and missing external gates; no valuation or pricing.",keywords:"buyer design partner readiness commercial checklist"},
];
export const MODE_LABEL:Record<EvidenceMode,string>={stored_snapshot:"Stored snapshot / inspect provenance",historical_evidence:"Historical recorded evidence",reference_method:"Methods and provenance",local_validation:"Local calculation / user-asserted inputs",synthetic_replay:"Generated synthetic only",local_review:"Local receipt review / no source replay"};
export function normalizeRoute(path:string|null){return !path||path==="/"?"/":path.endsWith("/")?path:path+"/";}
export function currentRoute(path:string|null){return ROUTES.find(r=>r.href===normalizeRoute(path));}
export function searchRoutes(query:string,group:Group|null=null){
 const terms=query.trim().toLocaleLowerCase("en").split(/\s+/).filter(Boolean).slice(0,8);
 return ROUTES.filter(r=>terms.length?terms.every(t=>(r.label+" "+r.group+" "+r.detail+" "+r.keywords+" "+MODE_LABEL[r.mode]).toLocaleLowerCase("en").includes(t)):group===null||r.group===group);
}
export const BUYER_PATH=[{route:"/demo-tour/",title:"1. Rehearse with synthetic fixtures",summary:"Run the generated local sequence and see failure boundaries before using private files."},{route:"/project-launcher/",title:"2. Validate separate local sources",summary:"Choose authorized files and explicit clocks; local arithmetic is descriptive, not source certification."},{route:"/buyer-readiness/",title:"3. Review missing buyer evidence",summary:"Review native checklists and external gates. No buyer adoption, pricing or release is inferred."}] as const;
