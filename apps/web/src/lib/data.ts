// Data access: static JSON from /data in the public demo; optional FastAPI base via NEXT_PUBLIC_API_BASE.

export const API_BASE = (process.env.NEXT_PUBLIC_API_BASE || "").replace(/\/+$/, "");

// Same rule as next.config.mjs: fetch() does not add the base path by itself.
const base = (process.env.NEXT_PUBLIC_BASE_PATH || "").replace(/^\/+|\/+$/g, "");
export const BASE_PATH = base ? `/${base}` : "";

export function dataUrl(path: string): string {
  return `${BASE_PATH}/data/${path.replace(/^\/+/, "")}`;
}

export async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, { cache: "force-cache", ...init });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      if (body?.detail) detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export function loadIndex(): Promise<IndexData> {
  return fetchJson<IndexData>(dataUrl("index.json"));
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
    return fetchJson<RunRecord>(`${API_BASE}/runs/${created.run_id}`, { cache: "no-store" });
  }
  const runId = makeRunId(cfg.universe, cfg.model, cfg.splitter, cfg.cost_bps, cfg.seed);
  return fetchJson<RunRecord>(dataUrl(`runs/${runId}.json`));
}

export async function loadRisk(setId: string, method: string, alpha: number): Promise<RiskPayload> {
  if (API_BASE) {
    const payload = await fetchJson<RiskPayload>(`${API_BASE}/portfolio/optimise`, {
      method: "POST",
      cache: "no-store",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ returns_set: setId, method, alpha, bounds: [0, 1] }),
    });
    return payload;
  }
  const key = `${setId}__${method}__${Math.round(alpha * 100)}`;
  return fetchJson<RiskPayload>(dataUrl(`risk/${key}.json`));
}

export async function loadExampleGraph(): Promise<ExampleGraph> {
  return fetchJson<ExampleGraph>(dataUrl("example_graph.json"));
}

// ---------------------------------------------------------------------------
// Types (loose but useful)
// ---------------------------------------------------------------------------

export interface IndexData {
  generated_at: string;
  git_commit?: string | null;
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
  equity: { dates: string[]; gross: number[]; net: number[]; benchmark: number[] };
  drawdown: { dates: string[]; net: number[] };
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
