import type { IndexData, RunRecord, RunSummary } from "./data";

/** Match timestamps by identity, never by array offset. Reject ambiguous inputs. */
export function alignSavedRuns(a: RunRecord, b: RunRecord) {
  function dated(r: RunRecord) {
    const dates = r.equity.dates, values=r.equity.net;
    if (r.chart_path && Object.values(r.chart_path.status).some(states=>states.some(state=>state!=="validated")))
      throw new Error("Incomplete chart path; comparison metrics withheld.");
    if (dates.length !== values.length || dates.some((v, i) =>
      !/^\d{4}-\d{2}-\d{2}$/.test(v) || (i > 0 && dates[i - 1] >= v)) ||
      !values.every((x):x is number=>typeof x==="number"&&Number.isFinite(x))) throw new Error("Invalid or duplicate equity dates.");
    return new Map(dates.map((d, i) => [d, values[i]]));
  }
  if (Boolean(a.chart_path)!==Boolean(b.chart_path)) throw new Error("Legacy and validated chart paths have different evidence scope.");
  const left = dated(a), right = dated(b);
  const rows = [...left].filter(([date]) => right.has(date)).map(([date, equityA]) => {
    const equityB = right.get(date)!;
    return { date, equityA, equityB, difference: equityB - equityA };
  });
  return { rows, onlyA: left.size - rows.length, onlyB: right.size - rows.length };
}

export const comparisonMetrics = [
  ["net_sharpe", "Net Sharpe", "ratio"],
  ["gross_sharpe", "Gross Sharpe", "ratio"],
  ["cagr", "CAGR", "proportion"],
  ["annual_volatility", "Annual volatility", "proportion"],
  ["max_drawdown", "Max drawdown (magnitude)", "proportion"],
  ["cvar_95", "CVaR 95% (loss)", "proportion"],
  ["avg_turnover", "Average turnover", "proportion"],
  ["total_return", "Total return", "proportion"],
] as const;

export function comparisonScope(a: RunRecord, b: RunRecord) {
  const differences = [
    ["universe", a.config.universe, b.config.universe],
    ["model", a.config.model, b.config.model],
    ["splitter", a.config.splitter, b.config.splitter],
    ["cost bps", a.config.cost_bps, b.config.cost_bps],
    ["seed", a.config.seed, b.config.seed],
  ].filter(([, left, right]) => left !== right).map(([key]) => String(key));
  const alignment = alignSavedRuns(a, b);
  const comparable = a.config.universe === b.config.universe && a.meta.data === b.meta.data &&
    a.meta.synthetic === b.meta.synthetic && Boolean(a.meta.git_commit) && a.meta.git_commit === b.meta.git_commit &&
    a.meta.periods_per_year === b.meta.periods_per_year && a.meta.eval_start === b.meta.eval_start &&
    a.meta.eval_end === b.meta.eval_end && a.metrics.n_obs === b.metrics.n_obs &&
    alignment.rows.length > 0 && alignment.onlyA === 0 && alignment.onlyB === 0;
  return { differences, comparable, alignment };
}

export function metricRows(a: RunRecord, b: RunRecord) {
  const { comparable } = comparisonScope(a, b);
  return comparisonMetrics.map(([key, label, unit]) => {
    const left = Number.isFinite(a.metrics[key]) ? a.metrics[key] : null;
    const right = Number.isFinite(b.metrics[key]) ? b.metrics[key] : null;
    return { key, label, unit, left, right, difference: comparable && left !== null && right !== null ? right - left : null };
  });
}

/** Allow only IDs already present in the published manifest, never arbitrary paths. */
export function savedSelection(search: string, runs: RunSummary[]) {
  const params = new URLSearchParams(search);
  const valid = (id: string | null) => runs.find(r => r.run_id === id)?.run_id ?? null;
  const a = valid(params.get("compareA")) ?? runs.find(r => r.run_id === "eq-lightgbm-pwf-c05-s42")?.run_id ?? runs[0]?.run_id ?? "";
  const b = valid(params.get("compareB")) ?? runs.find(r => r.run_id === "eq-one_over_n-pwf-c05-s42")?.run_id ?? runs.find(r => r.run_id !== a)?.run_id ?? a;
  return { a, b, invalid: (params.has("compareA") && !valid(params.get("compareA"))) || (params.has("compareB") && !valid(params.get("compareB"))) };
}

export function shareComparisonUrl(url: string, a: string, b: string) {
  const result = new URL(url);
  result.searchParams.set("compareA", a);
  result.searchParams.set("compareB", b);
  result.hash = "saved-run-comparison";
  return result.toString();
}

export function seedSensitivity(runs: RunSummary[], anchor: RunSummary) {
  const c = anchor.config;
  const matched = runs.filter(r => r.config.universe === c.universe && r.config.model === c.model &&
    r.config.splitter === c.splitter && r.config.cost_bps === c.cost_bps)
    .sort((a, b) => a.config.seed - b.config.seed);
  const points = matched.filter(r => Number.isFinite(r.net_sharpe)).map(r => ({ seed: r.config.seed, sharpe: r.net_sharpe }));
  const values = points.map(p => p.sharpe);
  return { points, missing: matched.length - points.length, min: values.length ? Math.min(...values) : null,
    max: values.length ? Math.max(...values) : null, mean: values.length ? values.reduce((s, v) => s + v, 0) / values.length : null };
}

export function evidenceVersion(index: IndexData, key: string) {
  const entry = index.evidence_status?.[key];
  return { indexGeneratedAt: index.generated_at || null, indexCommit: index.git_commit || null,
    status: typeof entry?.status === "string" ? entry.status : "unreported",
    note: typeof entry?.note === "string" ? entry.note : "No item-specific status was published in this index." };
}

/** Export only public aggregates already visible in the comparison, not market rows. */
export function comparisonExport(a: RunRecord, b: RunRecord, index: IndexData) {
  const scope = comparisonScope(a, b);
  const summary = (r: RunRecord) => ({ run_id: r.run_id, config: r.config, source: r.meta.data, synthetic: r.meta.synthetic,
    data_note: r.meta.data_note, commit: r.meta.git_commit ?? null, evaluation_start: r.meta.eval_start,
    evaluation_end: r.meta.eval_end, annualization: r.meta.periods_per_year, observations: r.metrics.n_obs });
  return { schema: "quantai.saved-comparison.v1", purpose: "Research and education only; historical public aggregates, not financial advice.",
    provenance: evidenceVersion(index, "backtest_and_real_evidence"),
    a: summary(a), b: summary(b), changed_factors: scope.differences, comparable_full_window: scope.comparable,
    available_only_a: scope.alignment.onlyA, available_only_b: scope.alignment.onlyB,
    metrics_full_window: metricRows(a, b), common_sampled_equity: scope.alignment.rows };
}
