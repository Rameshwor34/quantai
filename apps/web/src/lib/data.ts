// Data access: static JSON from /data in the public demo; optional FastAPI base via NEXT_PUBLIC_API_BASE.

export const API_BASE = (process.env.NEXT_PUBLIC_API_BASE || "").replace(/\/+$/, "");

// Same rule as next.config.mjs: fetch() does not add the base path by itself.
const base = (process.env.NEXT_PUBLIC_BASE_PATH || "").replace(/^\/+|\/+$/g, "");
export const BASE_PATH = base ? `/${base}` : "";

export function dataUrl(path: string): string {
  return `${BASE_PATH}/data/${path.replace(/^\/+/, "")}`;
}

/** Bound waits and reject non-JSON or scalar payloads before rendering. */
export async function fetchJson<T>(url: string, init?: RequestInit, timeoutMs = 30000): Promise<T> {
  const controller = new AbortController();
  const external = init?.signal;
  const abort = () => controller.abort();
  if (external?.aborted) abort();
  else external?.addEventListener("abort", abort, { once: true });
  let timedOut = false;
  const timer = setTimeout(() => { timedOut = true; abort(); }, timeoutMs);
  try {
    const res = await fetch(url, { cache: "force-cache", ...init, signal: controller.signal });
    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      try {
        const body = await res.json();
        if (body?.detail) detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
      } catch {
        // Preserve HTTP status when no JSON error is available.
      }
      throw new Error(detail);
    }
    let body: unknown;
    try {
      body = await res.json();
    } catch (e) {
      if (controller.signal.aborted) throw e;
      throw new Error("Response is not valid JSON.");
    }
    if (body === null || typeof body !== "object" || Array.isArray(body)) {
      throw new Error("Response is not a data record.");
    }
    return body as T;
  } catch (e) {
    if (timedOut) throw new Error("Request timed out. Please retry.");
    throw e;
  } finally {
    clearTimeout(timer);
    external?.removeEventListener("abort", abort);
  }
}

export function sameRunConfig(a: RunConfig | undefined, b: RunConfig): boolean {
  return Boolean(a && a.universe === b.universe && a.model === b.model &&
    a.splitter === b.splitter && a.cost_bps === b.cost_bps && a.seed === b.seed);
}

const orderedDates=(dates:unknown):dates is string[]=>Array.isArray(dates)&&dates.length>0&&dates.every((d,i)=>
  typeof d==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(d)&&Number.isFinite(Date.parse(d))&&new Date(d).toISOString().slice(0,10)===d&&(i===0||dates[i-1]<d));
const finiteFields=(row:unknown,keys:string[])=>row!==null&&typeof row==="object"&&keys.every(k=>Number.isFinite((row as Record<string,unknown>)[k]));

const CHART_SCHEMA = "cashflow_free_nav_path_v1";
const CHART_KEYS = ["gross", "net", "benchmark"] as const;
const FIRST_GAP = new Set(["missing_return", "rejected_return", "unsupported_return", "numerical_range"]);
type ChartStatus = "validated" | "missing_return" | "rejected_return" | "unsupported_return" |
  "numerical_range" | "prior_gap" | "after_ruin";
type ChartPath = {schema: typeof CHART_SCHEMA; status: Record<typeof CHART_KEYS[number], ChartStatus[]>;
  validated_net_max_drawdown: number | null};

export function validateGapAwareChart(run: RunRecord): void {
  const chart = run.chart_path, equity = run.equity, dd = run.drawdown, dates = equity?.dates;
  const bad = () => { throw new Error("Run response has invalid gap-aware chart observations."); };
  if (!chart || chart.schema !== CHART_SCHEMA || Object.keys(chart).sort().join(",") !==
      "schema,status,validated_net_max_drawdown" || !orderedDates(dates) || dates.length > 10000 || dates.some(d=>d.startsWith("0000-")) ||
      !Array.isArray(dd?.dates) || dd.dates.length !== dates.length || dd.dates.some((d,i)=>d!==dates[i]) ||
      run.meta.n_days !== dates.length || run.meta.eval_start !== dates[0] ||
      run.meta.eval_end !== dates[dates.length-1] || !chart.status ||
      Object.keys(chart.status).sort().join(",") !== "benchmark,gross,net" ||
      !Array.isArray(dd.net) || dd.net.length !== dates.length) return bad();
  const finite=(v:unknown):v is number=>typeof v==="number"&&Number.isFinite(v);
  for (const key of CHART_KEYS) {
    const values = equity[key], states = chart.status[key];
    if (!Array.isArray(values) || !Array.isArray(states) ||
        values.length !== dates.length || states.length !== dates.length) return bad();
    let stopped: ChartStatus | null = null, peak = 1;
    for (let i=0;i<dates.length;i++) {
      const value=values[i], state=states[i];
      if (stopped !== null) {
        if (state!==stopped || value!==null) return bad();
      } else if (state==="validated") {
        if (!finite(value)||value<0) return bad();
        peak=Math.max(peak,value);
        if(value===0) stopped="after_ruin";
      } else if (FIRST_GAP.has(state)&&value===null) stopped="prior_gap";
      else return bad();
      if (key==="net") {
        const depth=dd.net[i];
        if (value===null) {if(depth!==null) return bad();}
        else if (!finite(depth)||depth < -1||depth>0||Math.abs(depth-(value/peak-1))>1e-12) return bad();
      }
    }
  }
  const reported=chart.validated_net_max_drawdown;
  if (chart.status.net.every(s=>s==="validated")) {
    const magnitude=dd.net.reduce<number>((max,x)=>Math.max(max,-(x as number)),0);
    if (!finite(reported)||reported<0||reported>1||Math.abs(reported-magnitude)>1e-12||
        !finite(run.metrics?.max_drawdown)||Math.abs(run.metrics.max_drawdown-reported)>1e-12) return bad();
  } else if(reported!==null) return bad();
}

/** Preserve null; Number(null) would invent a zero drawdown. */
export function drawdownChartPercent(value: number | null): number | null {
  return value===null ? null : value*100;
}

export function displayedMaxDrawdown(run: RunRecord): number | null {
  return run.chart_path ? run.chart_path.validated_net_max_drawdown : run.metrics.max_drawdown;
}

export function validateRunResponse(run: RunRecord, cfg: RunConfig, runId: string): RunRecord {
  if (run.run_id !== runId || !sameRunConfig(run.config, cfg) || !run.meta || !run.metrics || !run.dsr || !run.ladder) {
    throw new Error("Run response does not match the requested configuration.");
  }
  const aligned = (dates: string[] | undefined, ...series: ((number | null)[] | undefined)[]) =>
    orderedDates(dates) && series.every((values) =>
      Array.isArray(values) && values.length === dates.length && values.every(Number.isFinite));
  if (run.chart_path !== undefined) validateGapAwareChart(run);
  else if (!aligned(run.equity?.dates, run.equity?.gross, run.equity?.net, run.equity?.benchmark) ||
      !aligned(run.drawdown?.dates, run.drawdown?.net) ||
      run.equity.dates.length !== run.drawdown.dates.length ||
      run.equity.dates.some((date,i)=>date!==run.drawdown.dates[i])) {
    throw new Error("Run response has incomplete or invalid chart observations.");
  }
  if (!Array.isArray(run.ladder.cells)||!run.ladder.cells.length||!Array.isArray(run.ladder.path)||
      !run.ladder.path.length||!run.ladder.decomposition?.shapley||
      !run.ladder.cells.every(c=>finiteFields(c,["sharpe"]))||
      !run.ladder.path.every(c=>finiteFields(c,["sharpe"]))||
      !finiteFields(run.ladder.decomposition.shapley,["split","universe","costs"])) {
    throw new Error("Run response has invalid ladder observations.");
  }
  return run;
}

export function validateRiskResponse(payload: RiskPayload, setId: string, method: string, alpha: number): RiskPayload {
  if (!payload.config || payload.config.returns_set !== setId || payload.config.method !== method ||
      Math.abs(payload.config.alpha - alpha) > 1e-12 || !Number.isFinite(payload.config.alpha) ||
      !payload.metrics || !payload.weights || !payload.turnover || !Array.isArray(payload.comparison)) {
    throw new Error("Risk response does not match the requested configuration.");
  }
  const weights = Object.values(payload.weights);
  if (!weights.length || weights.some((value) => !Number.isFinite(value) || value < -1e-8) ||
      Math.abs(weights.reduce((total, v) => total + v, 0) - 1) > 1e-5) {
    throw new Error("Risk response has invalid portfolio weights.");
  }
  if(!Array.isArray(payload.frontier)||!payload.frontier.every(p=>finiteFields(p,["target_return","volatility","sharpe"]))||
     !payload.markers||typeof payload.markers!=="object"||!Object.values(payload.markers).every(p=>finiteFields(p,["ann_return","ann_vol","sharpe"]))||
     !Array.isArray(payload.rolling)||!payload.rolling.every(r=>finiteFields(r,["var","cvar"])&&typeof r.date==="string")||
     !Array.isArray(payload.stress)||!payload.heatmap||!Array.isArray(payload.heatmap.dates)||
     !Array.isArray(payload.heatmap.assets)||!Array.isArray(payload.heatmap.values)||
     payload.heatmap.dates.length!==payload.heatmap.values.length||
     !payload.heatmap.values.every(row=>Array.isArray(row)&&row.length===payload.heatmap.assets.length&&row.every(Number.isFinite))) {
    throw new Error("Risk response has invalid chart observations.");
  }
  return payload;
}

export function validateIndex(index:IndexData):IndexData{
  if(!Array.isArray(index.runs)||!index.runs.length||index.n_runs!==index.runs.length||
    !Array.isArray(index.leakage_tests)||!index.markets||typeof index.markets!=="object"||
    !index.risk||!Array.isArray(index.risk.sets)||!index.risk.sets.length||!Array.isArray(index.risk.methods)||
    !index.risk.methods.every(m=>typeof m==="string")||!Array.isArray(index.risk.alphas)||!index.risk.alphas.every(Number.isFinite))
    throw new Error("Public catalog is incomplete or invalid.");
  const ids=new Set<string>();
  for(const row of index.runs){
    const c=row?.config;
    if(!c||!["equities","crypto"].includes(c.universe)||typeof c.model!=="string"||
      !["pwf","kfold"].includes(c.splitter)||!Number.isFinite(c.cost_bps)||!Number.isInteger(c.seed)||
      !/^[a-zA-Z0-9_-]+$/.test(row.run_id)||row.run_id!==makeRunId(c.universe,c.model,c.splitter,c.cost_bps,c.seed)||ids.has(row.run_id))
      throw new Error("Public catalog has invalid or duplicate run identities.");
    ids.add(row.run_id);
  }
  const sets=new Set<string>();
  for(const set of index.risk.sets){
    if(!set||!["equity_sectors","crypto_majors","multi_asset"].includes(set.id)||sets.has(set.id)||
      !Array.isArray(set.assets)||!set.assets.length||new Set(set.assets).size!==set.assets.length||
      !set.assets.every(a=>typeof a==="string"&&a.length>0)||!Number.isInteger(set.n_obs)||set.n_obs<1)
      throw new Error("Public catalog has invalid return-set identity.");
    sets.add(set.id);
  }
  return index;
}
export async function loadIndex(init?:RequestInit):Promise<IndexData>{
  return validateIndex(await fetchJson<IndexData>(dataUrl("index.json"),init));
}

export function makeRunId(universe: string, model: string, splitter: string, costBps: number, seed: number): string {
  const prefix = universe === "equities" ? "eq" : "cr";
  const cost = String(costBps).padStart(2, "0");
  return `${prefix}-${model}-${splitter}-c${cost}-s${seed}`;
}

export async function runBacktest(cfg: RunConfig): Promise<RunRecord> {
  if (API_BASE) {
    const created = await fetchJson<{ run_id: string }>(`${API_BASE}/runs`, {
      method: "POST",
      cache: "no-store",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(cfg),
    });
    if (typeof created.run_id !== "string" || !created.run_id) throw new Error("API did not return a run identifier.");
    const record = await fetchJson<RunRecord>(`${API_BASE}/runs/${encodeURIComponent(created.run_id)}`, { cache: "no-store" });
    return validateRunResponse(record, cfg, created.run_id);
  }
  const runId = makeRunId(cfg.universe, cfg.model, cfg.splitter, cfg.cost_bps, cfg.seed);
  const record = await fetchJson<RunRecord>(dataUrl(`runs/${runId}.json`));
  return validateRunResponse(record, cfg, runId);
}

export async function loadRisk(setId: string, method: string, alpha: number): Promise<RiskPayload> {
  if (API_BASE) {
    const payload = await fetchJson<RiskPayload>(`${API_BASE}/portfolio/optimise`, {
      method: "POST",
      cache: "no-store",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ returns_set: setId, method, alpha, bounds: [0, 1] }),
    });
    return validateRiskResponse(payload, setId, method, alpha);
  }
  const key = `${setId}__${method}__${Math.round(alpha * 100)}`;
  const payload = await fetchJson<RiskPayload>(dataUrl(`risk/${key}.json`));
  return validateRiskResponse(payload, setId, method, alpha);
}

export function validateExampleGraph(graph:ExampleGraph):ExampleGraph{
  if(graph.meta?.synthetic!==true||!Array.isArray(graph.nodes)||!Array.isArray(graph.edges)||
     graph.nodes.length!==graph.meta.n_nodes||graph.edges.length!==graph.meta.n_edges||
     !graph.nodes.every(n=>n&&typeof n.key==="string"&&["licit","illicit","unknown"].includes(n.label)&&finiteFields(n,["step","degree","x","y","size"])))
    throw new Error("Synthetic graph catalog is malformed.");
  const ids=new Set(graph.nodes.map(n=>n.key));
  if(ids.size!==graph.nodes.length||!graph.edges.every(edge=>edge&&ids.has(edge.source)&&ids.has(edge.target)))
    throw new Error("Synthetic graph has invalid node or edge identities.");
  return graph;
}
export async function loadExampleGraph(): Promise<ExampleGraph> {
  return validateExampleGraph(await fetchJson<ExampleGraph>(dataUrl("example_graph.json")));
}

export function validateBtcxMetrics(metrics:BtcxMetrics):BtcxMetrics{
  const ps=metrics.per_step;
  if(!ps||!Array.isArray(ps.steps)||!ps.steps.length||ps.steps.some((s,i)=>!Number.isInteger(s)||(i>0&&s<=ps.steps[i-1]))||
    !ps.models||!Object.keys(ps.models).length||!Array.isArray(metrics.leaderboard)||
    !Object.values(ps.models).every(model=>[model.f1_mean,model.f1_std,model.pr_auc_mean].every(
      vs=>Array.isArray(vs)&&vs.length===ps.steps.length&&vs.every(Number.isFinite)))||
    !metrics.leaderboard.every(row=>row&&typeof row.model==="string"&&finiteFields(row,["f1_illicit","pr_auc_illicit","recall_at_top_k"])))
    throw new Error("Graph benchmark observations are incomplete or invalid.");
  return metrics;
}
export async function loadBtcxMetrics():Promise<BtcxMetrics>{
  return validateBtcxMetrics(await fetchJson<BtcxMetrics>(dataUrl("btcx_metrics.json")));
}

// ---------------------------------------------------------------------------
// Types (loose but useful)
// ---------------------------------------------------------------------------

export interface IndexData {
  generated_at: string;
  git_commit?: string | null;
  evidence_status?: Record<string, {status: string; note: string}>;
  disclaimer: string;
  data_note: string;
  protocol: Record<string, unknown>;
  markets: Record<string, MarketInfo>;
  runs: RunSummary[];
  n_runs: number;
  risk: {
    sets: RiskSet[];
    methods: string[];
    alphas: number[];
    bounds: number[];
  };
  leakage_tests: LeakageCheck[];
  hypotheses_summary: Record<string, unknown>;
  btcx_summary?: Record<string, unknown>;
  has_btcx?: boolean;
  has_readings?: boolean;
  real_data?: Record<string, unknown> | null;
}

export interface MarketInfo {
  title: string;
  short: string;
  periods_per_year: number;
  n_assets: number;
  n_survivors_only: number;
  eval_start: string;
  eval_end: string;
  eval_days: number;
  holdout_start: string;
  holdout_end: string;
  holdout_days: number;
  n_runs: number;
}

export interface RunSummary {
  run_id: string;
  config: RunConfig;
  net_sharpe: number;
  gross_sharpe: number;
  cagr: number;
  max_drawdown: number;
  cvar_95: number;
  dsr: number | null;
  dsr_pass: boolean | null;
}

export interface RunConfig {
  universe: string;
  model: string;
  splitter: string;
  cost_bps: number;
  seed: number;
}

export interface LeakageCheck {
  id: string;
  name: string;
  description: string;
  status: string;
  detail: string;
}

export interface RunRecord {
  run_id: string;
  config: RunConfig;
  meta: {
    universe_title: string;
    data: string;
    synthetic: boolean;
    data_note: string;
    label_horizon_days: number;
    embargo_frac: number;
    n_folds: number;
    periods_per_year: number;
    eval_start: string;
    eval_end: string;
    n_days: number;
    n_assets: number;
    cost_model: Record<string, number>;
    cost_label: string;
    holdout_sealed: string;
    git_commit?: string | null;
    disclaimer: string;
  };
  metrics: {
    net_sharpe: number;
    gross_sharpe: number;
    cagr: number;
    annual_volatility: number;
    max_drawdown: number;
    var_95: number;
    cvar_95: number;
    avg_turnover: number;
    total_cost: number;
    benchmark_sharpe: number;
    hit_rate: number;
    total_return: number;
    sharpe_per_period: number;
    n_obs: number;
  };
  dsr: {
    dsr: number;
    psr: number;
    sharpe: number;
    sharpe_annualized: number;
    sr_star: number;
    sr_std: number;
    n_trials: number;
    n_obs: number;
    skew: number;
    kurtosis: number;
    periods_per_year: number;
    pass: boolean;
  };
  equity: { dates: string[]; gross: (number | null)[]; net: (number | null)[]; benchmark: (number | null)[] };
  drawdown: { dates: string[]; net: (number | null)[] };
  chart_path?: ChartPath;
  ladder: {
    cells: LadderCell[];
    decomposition: {
      naive_sharpe: number;
      honest_sharpe: number;
      total_loss: number;
      shapley: Record<string, number>;
      shapley_sum: number;
      shapley_check: number;
      shares: Record<string, number>;
    };
    path: { key: string; label: string; sharpe: number; split_on: boolean; universe_on: boolean; costs_on: boolean }[];
    highlight_key: string;
    verdict_gate?: { passed: boolean; dsr_pass: boolean; spa_pass: boolean; verdict: string };
    spa?: { p_consistent: number; p_lower: number; p_upper: number; pass: boolean; best: string };
  };
}

export interface LadderCell {
  split: string;
  universe: string;
  costs: string;
  split_on: boolean;
  universe_on: boolean;
  costs_on: boolean;
  honest: boolean;
  naive: boolean;
  sharpe: number;
  key: string;
  metrics?: Record<string, number>;
}

export interface RiskSet {
  id: string;
  title: string;
  assets: string[];
  start: string;
  end: string;
  n_obs: number;
  periods_per_year: number;
  note: string;
}

export interface RiskPayload {
  config: { returns_set: string; method: string; alpha: number; bounds: number[]; periods_per_year: number };
  title?: string;
  returns_set: string;
  weights: Record<string, number>;
  VaR: number;
  CVaR: number;
  var_95: number;
  cvar_95: number;
  metrics: {
    ann_return: number;
    ann_vol: number;
    sharpe: number;
    max_drawdown: number;
    var: number;
    cvar: number;
    var_95: number;
    cvar_95: number;
    effective_n: number;
    n_obs: number;
    periods_per_year: number;
  };
  turnover: { avg_one_way: number; rebalances: number };
  frontier: { target_return: number; volatility: number; sharpe: number }[];
  markers: Record<string, { ann_return: number; ann_vol: number; sharpe: number; cvar: number; var: number }>;
  comparison: {
    method: string;
    ann_return: number;
    ann_vol: number;
    sharpe: number;
    var: number;
    cvar: number;
    max_drawdown: number;
    effective_n: number;
  }[];
  rolling: { date: string; var: number; cvar: number }[];
  stress: { start: string; end: string; portfolio_return: number; var_95: number; cvar_95: number; worst_day: number }[];
  heatmap: { dates: string[]; assets: string[]; values: number[][] };
  correlations: { assets: string[]; values: number[][] };
  start: string;
  end: string;
  n_obs: number;
}

export interface ExampleGraph {
  nodes: { key: string; label: string; step: number; degree: number; x: number; y: number; size: number }[];
  edges: { source: string; target: string }[];
  meta: { synthetic: boolean; note: string; n_nodes: number; n_edges: number };
}

export interface LeaderboardRow {
  rank: number;
  model: string;
  family: string;
  f1_illicit: number;
  f1_illicit_std: number;
  pr_auc_illicit: number;
  pr_auc_illicit_std: number;
  recall_at_top_k: number;
  recall_at_top_k_std: number;
  f1_pre_drift: number | null;
  f1_post_drift: number | null;
  f1_post_drift_std: number;
}

export interface BtcxMetrics {
  generated_at?: string;
  data_note?: string;
  protocol: Record<string, unknown>;
  graph: Record<string, unknown>;
  seeds: number[];
  threshold: number;
  leaderboard: LeaderboardRow[];
  per_step: {
    steps: number[];
    drift_step: number;
    models: Record<string, { f1_mean: number[]; f1_std: number[]; pr_auc_mean: number[] }>;
  };
  h3: {
    post_drift: { gap_mean: number; ci_low: number; ci_high: number; n_seeds: number; rejected_h3: boolean };
    pooled: { gap_mean: number; ci_low: number; ci_high: number; n_seeds: number; rejected_h3: boolean };
    rejected: boolean;
    decision_window: string;
    rule: string;
  };
}

export interface ReadingsData {
  generated_at: string;
  data_note: string;
  disclaimer: string;
  readings_ab: {
    base: { price: number; difficulty: number; tariff: number };
    revenue_per_ths_day: number;
    breakeven: Record<string, number>;
    margins_at_base: Record<string, MineMargin>;
    simulation_base: Record<string, MineSim>;
    tariff_grid: { tariffs: number[]; by_rig: Record<string, { tariff: number; loss_probability: number; p10_end: number; p50_end: number; p90_end: number }[]> };
    rigs: { id: string; name: string; hashrate_ths: number; efficiency_j_th: number }[];
    reading_text: string;
  };
  reading_c: Record<string, number | string>;
  reading_d: {
    per_seed: { seed: number; shuffled_kfold_auc: number; chronological_auc: number; purged_auc: number }[];
    summary: Record<string, { mean: number; ci_low: number; ci_high: number }>;
    purged_minus_chronological: { mean: number; ci_low: number; ci_high: number };
    reading_text: string;
    design: Record<string, string>;
    note: string;
  };
  h4: {
    hypothesis: string;
    dm_statistic: number;
    p_value: number;
    p_two_sided: number;
    mean_loss_diff: number;
    mse_price: number;
    mse_naive: number;
    oos_r2_vs_naive: number;
    better: string;
    rejected: boolean;
    verdict: string;
    design: Record<string, string | number | null>;
    series_tail?: { month: string; actual: number; forecast_price: number; forecast_naive: number }[];
  };
}

export interface MineMargin {
  rig: { id: string; name: string; hashrate_ths: number; efficiency_j_th: number };
  price: number;
  difficulty: number;
  tariff: number;
  subsidy: number;
  revenue_per_ths_day: number;
  revenue_usd_day: number;
  kwh_day: number;
  kwh_per_ths_day: number;
  power_cost_usd_day: number;
  margin_usd_day: number;
  margin_per_ths_day: number;
  breakeven_tariff: number;
  margin_at_breakeven_ratio: number;
  profitable: boolean;
}

export interface MineSim {
  assumptions: Record<string, number | string>;
  margin: MineMargin;
  breakeven: number;
  loss_probability: number;
  prob_loss_first_month: number;
  prob_loss_final_month: number;
  halving: { before: MineMargin; after: MineMargin; margin_change: number; breakeven_before: number; breakeven_after: number };
  months: number[];
  quantiles: { p10: number[]; p50: number[]; p90: number[] };
  breakeven_by_rig: Record<string, number>;
  note: string;
}
