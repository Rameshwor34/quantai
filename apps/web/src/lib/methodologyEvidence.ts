/** Source-transcribed controlled methodology witnesses, not new empirical results. */
export const METHODOLOGY_REVISION="2110c761b18f64cc2f819cd7f550f167c342684f";
const root="https://github.com/Rameshwor34/quantai/blob/"+METHODOLOGY_REVISION+"/";
export const METHODOLOGY_REGISTER=root+"reports/extension_600_milestones.md";
export const QUESTIONS=[
  {value:"inference",label:"Can inference and selection be trusted?"},
  {value:"estimands",label:"Does the estimand match the sampling unit?"},
  {value:"metadata",label:"What is known about real source availability?"},
  {value:"dependence",label:"What changes under dependence or return order?"},
  {value:"labels",label:"What is identifiable with missing labels?"},
] as const;
export type Question=typeof QUESTIONS[number]["value"];
type Study={id:string;question:Question;title:string;kind:"generated controlled fixture"|"synthetic panel experiment"|"actual local metadata audit";source:440|520|560|600;receipt:string;design:string;columns:readonly string[];rows:readonly (readonly string[])[];finding:string;limits:string;practice:string};
export const STUDIES:readonly Study[]=[
  {id:"prospective-fixture",question:"inference",title:"Issue-time lock and synthetic calibration",kind:"generated controlled fixture",source:440,receipt:"7d44ad984145dff73954ccdc49d8b633e2979155ce0f068123f774203a15749f",
    design:"Eight fixed null/planted fixtures; UTC two-day horizon, 80 train / 28 tune / 28 calibration / 52 test / 36 synthetic untouched holdout issues, two-day embargo plus label-horizon separation. Forecast SHA locked before test labels are generated.",
    columns:["Fixture","Mean MSE gain","Positive gain fixtures","Empirical interval coverage"],
    rows:[["Null","-0.01692","0/4","92.3%"],["Planted","+0.73634","4/4","92.3%"]],
    finding:"A synthetic phase lock separates training, tuning, calibration and test callbacks.",
    limits:"No actual prospective study, exchangeability or guaranteed calibration claim. Process owner can inspect synthetic seeds.",
    practice:"Lock forecasts and evaluation rules before opening an independent target; record empirical coverage separately."},
  {id:"finite-calibration",question:"inference",title:"Finite-sample family error under dependence",kind:"generated controlled fixture",source:520,receipt:"f3b19c40825abb95820287e4e50f88a1c2622c7d13b856f01c6133d5d6b8bd59",
    design:"16 frozen design cells, 768 panel realizations, four correlated hypotheses, four predeclared methods, B=199 bootstrap draws. Hard cell n=128, horizon=4, AR phi=.6; 48 independent panels per cell.",
    columns:["Method","Hard joint-null Holm family error (95% MC interval)","Hard mixed true-null family error","Hard mixed any planted detection","IID/no-overlap joint-null error (n128,h1,phi0)"],
    rows:[["IID t","85% [72,94]","69%","94%","6.25%"],["DM/HAC","29% [17,44]","12%","71%","4.17%"],["Block 4","27% [15,42]","19%","71%","4.17%"],["Block 12","17% [7,30]","8%","54%","8.33%"]],
    finding:"None of the tested dependence-aware families is calibrated to nominal 5% in this difficult witness.",
    limits:"Rounded per-cell exact Monte Carlo intervals, not simultaneous; shared random numbers across effect patterns. No method selected or universal inference.",
    practice:"Test inference under your exact horizon, dependence and cross-hypothesis design, not only IID fixtures."},
  {id:"adaptive-selection",question:"inference",title:"Adaptive selection and repeated evaluation",kind:"generated controlled fixture",source:560,receipt:"77609857ba4bf28527e893539e8e8b02bd148005cd87473baeb640be7be88ff2",
    design:"12 cells × 64 simulated panels = 768 design realizations; shared noise across nested candidate counts/effect/correlation. Null K64, rho0. Optimism = reported minus independent witness.",
    columns:["Selection arm","Mean optimism (MC interval)","Apparent skill > .1 (MC interval)"],
    rows:[["Honest tune-locked","+.02 [-.02,+.07]","28% [18,41]"],["Invalid test-selected","+.32 [+.29,+.36]","100% [94,100]"],["Invalid holdout-reselected","+.34 [+.29,+.38]","100% [94,100]"],["Invalid four cumulative looks","+.72 [+.67,+.77]","100% [94,100]"]],
    finding:"In a separate planted K64,rho.8 cell, honest true-model selection 84% vs repeated peeking 62%; regret .04 vs .09.",
    limits:"Threshold .1 is descriptive, not a p-test; per-cell MC intervals not simultaneous. No real or registered holdout used.",
    practice:"Freeze choice before the locked evaluation; do not reselect using test or repeatedly reopened holdout labels."},
  {id:"ragged-estimands",question:"estimands",title:"Ragged panels and duplicate seed rows",kind:"generated controlled fixture",source:600,receipt:"fcf388412694ec985e1d5311dddc5384f38b98a1a90c4ff15c97d03e122f1f73",
    design:"Eight fixed cells × 48 independent panels; 96 dates and three repeated seeds, balanced or 8/32 membership. True equal-date vs pooled target difference +.18 in ragged design.",
    columns:["Null condition","Naive row IID calendar coverage (MC interval)","Naive row own pooled target coverage","Equal-date block4 calendar coverage","Equal-date block12 calendar coverage"],
    rows:[["Ragged phi0","6% [1,17]","17%","98% [89,100]","96% [86,99]"],["Ragged phi.6","2% [0,11]","12%","81% [67,91]","88% [75,95]"],["Balanced phi0","21% [10,35]","Not separately reported","98%","92%"]],
    finding:"Ragged phi0 pooled estimator calendar bias +.17; naive IID width .04 vs block4 .35 and block12 .36. Duplicate complete seed rows leave date estimator/block CI unchanged but artificially shrink row IID CI.",
    limits:"Even when the estimands coincide, naive row coverage is poor in this fixture. Per-cell MC intervals not simultaneous; serial dependence still undermines universal coverage.",
    practice:"Declare equal-date or member-interval pooled estimand and keep repeated seed rows from masquerading as independent dates."},
  {id:"equity-missingness",question:"metadata",title:"Real equity reconstruction missing-interval bounds",kind:"actual local metadata audit",source:600,receipt:"038cf47e679ba6f77e5ac943067b78ccc322b6883e73cf282d5494e47e39ddeb",
    design:"1,396 source fingerprints verified; only 2018 and 2025 decoded. Broad unverified-basis start-cohort intervals, same-source/identity adjacent returns; pooled member-interval estimand here, not equal-session.",
    columns:["Year","Expected / known / unknown intervals","Observed-only mean (%)","Conditional lower / +20% cap upper (%)","Severe loss-rate bounds (%)"],
    rows:[["2018","126,246 / 108,675 / 17,571","-.029486","-13.94345 / +2.75823","[.08951,14.00757]"],["2025","125,249 / 120,739 / 4,510","+.05300","-3.54973 / +.77126","[.24591,3.84674]"]],
    finding:"2018 unknown: 17,561 both endpoints missing, 10 membership boundary; 2025: 4,499 both missing, 11 boundary. Strict provider-declared adjusted basis admits zero known both years.",
    limits:"Unbounded upper without stipulated cap; lower support -1 assumes positive initial value, nonnegative terminal proceeds and unlevered long-only arithmetic. Cap applies to missing returns only, not observed. Strict lower -100%, upper unbounded, event bounds [0,1]. No delisting inference, realized return verification or market performance.",
    practice:"Quantify missing start cohorts and report conditional bounds; acquire and authenticate adjusted-basis lineage before real backtesting."},
  {id:"archive-completion",question:"metadata",title:"Real Coin Metrics archive completion-time sensitivity",kind:"actual local metadata audit",source:560,receipt:"0e4a1708adb9331f909cb29819e8ee01f6df2104233cf3d4df6b8b23197baecb",
    design:"2,258 local CSVs, 111 complete source files, 110 canonical candidates, 113 monthly decisions (2017-01-01 to 2026-05-23). 276,433 complete bars, 274,514 valid EOD clocks, 1,919 missing. Same prior 30-day completion gate.",
    columns:["Fixed policy","Selected asset-months","Unique assets","Member-days","Zero-volume member-days","Mean monthly / member-day Jaccard"],
    rows:[["Date-only baseline","4,290","94","130,214","11","Not reported"],["Monthly 00 UTC completion","0","0","0","Not reported","Not reported"],["One-day lag","2,522","84","76,456","1",".42290 / .46563"],["Two-day lag","2,522","84","76,456","0",".42251 / .46527"]],
    finding:"Zero eligible across all 113 months under the stipulated gate; 8,381 late rank-window candidate-months. One-day lag had 49 empty months; two-day selected counts and member-days are unchanged where reported. Completion-clock disagreement 1,593, median delay 2.224h.",
    limits:"Single shallow local archive, not historical first publication or immutable vintage. No actual zero-availability claim, no registered campaign change or historical performance rerun.",
    practice:"Record actual vintage/availability timestamps and use causal cutoff admission; date-only eligibility is not issue-time evidence."},
  {id:"dependence-es",question:"dependence",title:"Conditional expected shortfall under fixed marginals",kind:"synthetic panel experiment",source:560,receipt:"fe63169dd61245551f3eac609483972b47bbb3e2617f4cc8f360417f7042a56d",
    design:"Long-only fixed empirical marginals: ES(-w'r) ≤ sum(w_i ES(-r_i)); comonotonic sorted-return coupling attains bound. 120 past training / 30 rebalance, three panels × four rebalances × three policies × seven couplings = 252 checks, 12 historical LPs.",
    columns:["Synthetic panel","Training marginal-bound optimizer reduction vs historical ES","Held-out ES difference","Training bound exceeded by held-out empirical ES"],
    rows:[["Crypto",".002797","+.001883","Not separately reported"],["Equity",".000243","+.000473","2/4 all policies"],["Multiasset",".002141","-.001090","2/4 marginal; 3/4 historical"]],
    finding:"Maximum comonotonic equality residual 2.776e-17; all couplings preserve column multisets.",
    limits:"Alternating coupling is not universal lower bound; permutations are not modeled independence. Changing marginals invalidate prospective interpretation; no VaR calibration or anticipated-return claim.",
    practice:"State empirical support and dependence assumptions; independently test held-out portfolio tail risk."},
  {id:"path-order",question:"dependence",title:"Fixed return multiset and drawdown order",kind:"synthetic panel experiment",source:600,receipt:"8e5515dbe84cdea231728745eb81dca59eb1fd05b15565169ad91e2f4582a5a7",
    design:"Nine causal synthetic paths × nine orders = 81 verified combinations. Equal/inverse-vol/HRP × three panels; last 240 obs, 120 past/120 held-out, four rebalances, 10bps. Reordering preserves marginal returns, one-period empirical VaR/ES and terminal wealth.",
    columns:["Equal-weight synthetic panel","Chronological drawdown depth","Worst constructive order depth","Unchanged terminal NAV"],
    rows:[["Crypto",".580232",".907472",".572486"],["Equity",".055943",".310207","1.102638"],["Multiasset",".247262",".625033",".970842"]],
    finding:"Exact maximal drawdown for a fixed simple-return multiset is 1 − product of all negative-return factors; gains-first/losses-last attain it. Maximum constructive error 6.6613e-16.",
    limits:"Lower floor max(single loss, terminal loss,0) not asserted attainable. Alternative orders are not executable trades or forecasts; no order probability assigned.",
    practice:"Report path-sensitive drawdown/recovery separately from marginal return risk and terminal wealth."},
  {id:"unknown-calibration",question:"labels",title:"Unknown-label calibration partial identification",kind:"generated controlled fixture",source:560,receipt:"d7b5aeaa89bac684b087e1f85493dfb20fb77dac7892aa6ec413a0b1cb10ae48",
    design:"11 generated scores: four known, seven unknown. All 128 assignments or fixed three unknown positives (35 assignments), binned ECE exact and relaxed Brier bounds.",
    columns:["Unknown condition","Exact binned ECE","Actual Brier extrema (when separately reported)","Relaxed Brier bounds"],
    rows:[["All 128 assignments","[.14545455,.65818182]","Not separately reported","[.18254545,.53890909]"],["Three unknown positives, 35 assignments","[.21090909,.50545455]","[.18254545,.50072727]","[.18254545,.50254545]"]],
    finding:"Fixed three unknown positives: prevalence 5/11, mean score .394545, signed bias -.06.",
    limits:"No missing-at-random or real prior-shift assumption. Unknown-score aggregates explicitly required; NOT applied to the known-only real H3 checkpoint.",
    practice:"When labels are incomplete, bound calibration under stated feasible assignments instead of assuming missing labels are negative."},
  {id:"paired-labels",question:"labels",title:"Shared unknown labels in A/B policy comparison",kind:"generated controlled fixture",source:600,receipt:"4d6a083b22d4493a6e42593d206b1c078d3b5050e9a4fbc667433d6c833b8a0d",
    design:"12 generated nodes, eight unknown; shared unknown-positive interval [3,5]; exhaustive 182 individual assignments, 51 pooled count configurations, 32 metric envelope checks, zero violations.",
    columns:["B minus A estimand","Envelope","Assignment restriction"],
    rows:[["F1","[-.44755245,+.25174825]","Exact shared unknown assignment"],["F1","[-.71428571,+.52380952]","Naive independent subtraction"],["Macro F1","[-.44761905,+.25238095]","Global-constrained shared assignment"],["MCC","[-1.10470686,+.42858345]","Global-constrained shared assignment"]],
    finding:"Sign reversal is feasible; B uses two more reviews.",
    limits:"Undefined support is distinct; fixture all F1 defined, separate undefined tests. No assignment probabilities, real graph data or operational decision.",
    practice:"Compare A/B on the same feasible label assignment, rather than subtracting unrelated marginal uncertainty intervals."},
];
export function studiesFor(question:Question){
  if(!QUESTIONS.some(q=>q.value===question))throw new Error("Unknown research question.");
  return STUDIES.filter(s=>s.question===question);
}
export function studyFor(id:string){
  const study=STUDIES.find(s=>s.id===id);if(!study)throw new Error("Unknown methodology study.");
  return study;
}
export function studySource(id:string){const s=studyFor(id);return root+"reports/extension_"+s.source+"_milestones.md";}
export function studyText(id:string){
  const s=studyFor(id);
  return JSON.stringify({schema:"quantai-methodology-evidence-excerpt-v1",revision:METHODOLOGY_REVISION,source_url:studySource(id),scope:"Pinned source-transcribed bounded witness; not a new simulation, market inference, pooled comparison or prospective validation.",...s},null,2)+"\n";
}
