"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { EChartsCoreOption } from "echarts/core";
import EChart from "@/components/EChart";
import SavedComparison from "@/components/SavedComparison";
import EvidenceVersion from "@/components/EvidenceVersion";
import HomeWorkflow from "@/components/HomeWorkflow";
import {
  Badge,
  Button,
  ErrorPanel,
  EvidenceTable,
  LoadingBlock,
  PageIntro,
  Panel,
  Select,
  StatTile,
  SnapshotNotice,
} from "@/components/Ui";
import { API_BASE, displayedMaxDrawdown, drawdownChartPercent, loadIndex, runBacktest, sameRunConfig } from "@/lib/data";
import type { IndexData, LadderCell, RunConfig, RunRecord } from "@/lib/data";
import {
  COLORS,
  PALETTE,
  TOOLTIP,
  axisLabel,
  baseGrid,
  baseLegend,
  xCategory,
  yValue,
} from "@/lib/charts";
import {
  MODEL_LABELS,
  SPLITTER_LABELS,
  UNIVERSE_LABELS,
  fmtNum,
  fmtProbability,
  fmtPct,
  fmtSigned,
} from "@/lib/format";

const MODELS = ["buy_and_hold", "one_over_n", "momentum", "ridge", "lightgbm", "lstm"];
const COSTS = [0, 5, 10, 20];
const SEEDS = [42, 43, 44];

const DEFAULT_CONFIG: RunConfig = {
  universe: "equities",
  model: "lightgbm",
  splitter: "pwf",
  cost_bps: 5,
  seed: 42,
};

function cellLabel(c: LadderCell): string {
  const s = c.split_on ? "PWF" : "K-fold";
  const u = c.universe_on ? "PIT" : "Survivors";
  const k = c.costs_on ? "Costs" : "Zero cost";
  return `${s} · ${u} · ${k}`;
}

export default function BacktestLabPage() {
  const [index, setIndex] = useState<IndexData | null>(null);
  const [indexError, setIndexError] = useState<string | null>(null);
  const [cfg, setCfg] = useState<RunConfig>(DEFAULT_CONFIG);
  const [run, setRun] = useState<RunRecord | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const reqSeq = useRef(0);

  const loadIndexOnce = useCallback(() => {
    setIndexError(null);
    loadIndex()
      .then((idx) => setIndex(idx))
      .catch((e: Error) => setIndexError(e.message || "Request failed"));
  }, []);

  useEffect(() => {
    loadIndexOnce();
  }, [loadIndexOnce]);

  const execute = useCallback((c: RunConfig) => {
    const seq = ++reqSeq.current;
    setLoading(true);
    setError(null);
    runBacktest(c)
      .then((rec) => {
        if (seq !== reqSeq.current) return;
        setRun(rec);
        setLoading(false);
      })
      .catch((e: Error) => {
        if (seq !== reqSeq.current) return;
        setError(e.message || "Request failed");
        setLoading(false);
      });
  }, []);

  useEffect(() => {
    execute(DEFAULT_CONFIG);
  }, [execute]);

  const market = index?.markets?.[cfg.universe];
  const leakage = index?.leakage_tests || [];
  const leakagePass = leakage.filter((c) => c.status === "pass").length;
  const trials = Number(index?.protocol?.trials_logged ?? 0);

  const onRun = () => execute(cfg);
  const maxDrawdown = run ? displayedMaxDrawdown(run) : null;

  // ---- chart options ----
  const equityOption = useMemo(() => {
    if (!run) return null;
    const d = run.equity.dates;
    return {
      animation: false,
      grid: baseGrid({ top: 36, bottom: 30, left: 48 }),
      legend: baseLegend(),
      tooltip: {
        trigger: "axis",
        ...TOOLTIP,
        valueFormatter: (v: number) => (v === null || v === undefined ? "—" : Number(v).toFixed(3)),
      },
      xAxis: xCategory(d),
      yAxis: yValue({
        scale: true,
        axisLabel: axisLabel({ formatter: (v: number) => Number(v).toFixed(2) }),
      }),
      series: [
        {
          name: "Net (after costs)",
          type: "line",
          data: run.equity.net,
          connectNulls: false,
          showSymbol: false,
          lineStyle: { width: 2, color: COLORS.amber },
          itemStyle: { color: COLORS.amber },
          areaStyle: { color: "rgba(245,182,66,0.07)" },
        },
        {
          name: "Gross (before costs)",
          type: "line",
          data: run.equity.gross,
          connectNulls: false,
          showSymbol: false,
          lineStyle: { width: 1.2, type: "dashed", color: COLORS.muted },
          itemStyle: { color: COLORS.muted },
        },
        {
          name: "Benchmark (equal-weight)",
          type: "line",
          data: run.equity.benchmark,
          connectNulls: false,
          showSymbol: false,
          lineStyle: { width: 1.3, color: COLORS.teal },
          itemStyle: { color: COLORS.teal },
        },
      ],
    };
  }, [run]);

  const drawdownOption = useMemo(() => {
    if (!run) return null;
    const dd = run.drawdown.net.map(drawdownChartPercent);
    return {
      animation: false,
      grid: baseGrid({ top: 18, bottom: 26, left: 48 }),
      tooltip: {
        trigger: "axis",
        ...TOOLTIP,
        valueFormatter: (v: number | null) => v==null ? "Unknown" : `${Number(v).toFixed(2)}%`,
      },
      xAxis: xCategory(run.drawdown.dates),
      yAxis: yValue({ axisLabel: axisLabel({ formatter: (v: number) => `${v}%` }) }),
      series: [
        {
          name: "Drawdown (net)",
          type: "line",
          data: dd,
          connectNulls: false,
          showSymbol: false,
          lineStyle: { width: 1.5, color: COLORS.teal },
          itemStyle: { color: COLORS.teal },
          areaStyle: { color: "rgba(45,212,191,0.14)" },
        },
      ],
    };
  }, [run]);

  const pathOption = useMemo(() => {
    if (!run) return null;
    const path = run.ladder.path;
    return {
      animation: false,
      grid: baseGrid({ top: 20, bottom: 30, left: 46 }),
      tooltip: { trigger: "axis", ...TOOLTIP, valueFormatter: (v: number) => Number(v).toFixed(2) },
      xAxis: {
        type: "category",
        data: ["Naive", "+ purge", "+ PIT", "+ costs"],
        axisLine: { lineStyle: { color: COLORS.axis } },
        axisTick: { show: false },
        axisLabel: axisLabel(),
      },
      yAxis: yValue(),
      series: [
        {
          name: "Net Sharpe (honest costs where on)",
          type: "bar",
          barWidth: "46%",
          data: path.map((p, i) => ({
            value: Number(p.sharpe.toFixed(3)),
            itemStyle: {
              color: i === 0 ? "rgba(130,152,164,0.55)" : i === path.length - 1 ? COLORS.amber : COLORS.teal,
              borderRadius: [3, 3, 0, 0],
            },
          })),
          label: {
            show: true,
            position: "top",
            color: COLORS.textBright,
            fontSize: 10,
            fontFamily: "ui-monospace, Menlo, Consolas, monospace",
            formatter: (p: { value?: number }) => (p.value === undefined ? "" : Number(p.value).toFixed(2)),
          },
        },
      ],
    };
  }, [run]);

  const factorialOption = useMemo(() => {
    if (!run) return null;
    const cells = [...run.ladder.cells].sort((a, b) => Number(a.honest) - Number(b.honest) || a.sharpe - b.sharpe);
    const highlight = run.ladder.highlight_key;
    return {
      animation: false,
      grid: baseGrid({ top: 16, bottom: 54, left: 46 }),
      tooltip: { trigger: "axis", ...TOOLTIP, valueFormatter: (v: number) => Number(v).toFixed(2) },
      xAxis: {
        type: "category",
        data: cells.map(cellLabel),
        axisLine: { lineStyle: { color: COLORS.axis } },
        axisTick: { show: false },
        axisLabel: axisLabel({ interval: 0, rotate: 28, fontSize: 9 }),
      },
      yAxis: yValue(),
      series: [
        {
          name: "Net Sharpe",
          type: "bar",
          barWidth: "52%",
          data: cells.map((c) => ({
            value: Number(c.sharpe.toFixed(3)),
            itemStyle: {
              color: c.honest
                ? COLORS.amber
                : c.key === highlight
                  ? COLORS.teal
                  : c.naive
                    ? "rgba(239,68,68,0.6)"
                    : "rgba(130,152,164,0.45)",
              borderRadius: [3, 3, 0, 0],
            },
          })),
        },
      ],
    };
  }, [run]);

  const shapleyOption = useMemo(() => {
    if (!run) return null;
    const order = ["split", "universe", "costs"];
    const names: Record<string, string> = {
      split: "Purged walk-forward",
      universe: "Point-in-time universe",
      costs: "Trading costs",
    };
    const vals = order.map((k) => Number((run.ladder.decomposition.shapley[k] ?? 0).toFixed(3)));
    return {
      animation: false,
      grid: baseGrid({ top: 8, bottom: 22, left: 130, right: 40 }),
      tooltip: { trigger: "axis", ...TOOLTIP, valueFormatter: (v: number) => Number(v).toFixed(2) },
      xAxis: yValue({ axisLabel: axisLabel() }),
      yAxis: {
        type: "category",
        data: order.map((k) => names[k]),
        axisLine: { lineStyle: { color: COLORS.axis } },
        axisTick: { show: false },
        axisLabel: axisLabel({ fontSize: 10 }),
      },
      series: [
        {
          name: "Shapley value (Sharpe points)",
          type: "bar",
          barWidth: "46%",
          data: vals.map((v) => ({
            value: v,
            itemStyle: { color: v > 0 ? COLORS.red : COLORS.teal, borderRadius: [0, 3, 3, 0] },
          })),
          label: {
            show: true,
            position: "right",
            color: COLORS.textBright,
            fontSize: 10,
            fontFamily: "ui-monospace, Menlo, Consolas, monospace",
            formatter: (p: { value?: number }) => (p.value === undefined ? "" : Number(p.value).toFixed(2)),
          },
        },
      ],
    };
  }, [run]);

  const dsrValue = run ? run.dsr.dsr : null;
  const stale = run && (!sameRunConfig(run.config, cfg) || loading || error !== null);

  return (
    <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
      <HomeWorkflow />
      <div id="backtest-workspace" className="scroll-mt-28" />
      <PageIntro
        eyebrow="01 · Backtest Lab"
        title="Backtest Lab"
        right={
          <>
            <Badge tone="amber">{run ? (run.meta.synthetic ? "synthetic demo data" : "non-synthetic run - inspect source") : "awaiting data"}</Badge>
            <Badge tone="muted">{API_BASE ? "API response" : "precomputed runs"}</Badge>
          </>
        }
      >
        Pick universe, model, costs and splitter. See the equity curve, drawdown and the Alpha Survival Ladder:
        Sharpe as each safeguard is switched on. Headline numbers come only from purged walk-forward.
      </PageIntro>
      <SnapshotNotice>Stored campaign snapshots predate milestones M01-M40 and have not been rerun using the corrected research code. API-served precomputed runs remain historical snapshots.</SnapshotNotice>

      {index ? <p className="mb-4 text-xs"><a href="#saved-run-comparison" className="text-money underline">Compare saved configurations and export evidence</a></p> : null}
      {indexError ? (
        <div className="mb-4">
          <ErrorPanel message={indexError} onRetry={loadIndexOnce} hint="The static demo data was not found. Run scripts/export_web_data.py." />
        </div>
      ) : null}

      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-12">
        {/* ---------------- configuration ---------------- */}
        <aside className="min-w-0 lg:col-span-3">
          <div className="space-y-4 lg:sticky lg:top-20">
            <Panel title="Run configuration" subtitle="Every configuration is in the trial log.">
              <div className="space-y-3">
                <Select
                  label="Universe"
                  value={cfg.universe}
                  onChange={(v) => setCfg({ ...cfg, universe: v })}
                  options={[
                    { value: "equities", label: "Equities · PIT (synthetic)" },
                    { value: "crypto", label: "Crypto top-50 (synthetic)" },
                  ]}
                  hint={market ? `${market.n_assets} assets · ${market.eval_days} evaluation days · 18-month holdout sealed` : undefined}
                />
                <Select
                  label="Model"
                  value={cfg.model}
                  onChange={(v) => setCfg({ ...cfg, model: v })}
                  options={MODELS.map((m) => ({ value: m, label: MODEL_LABELS[m] }))}
                />
                <Select
                  label="Splitter"
                  value={cfg.splitter}
                  onChange={(v) => setCfg({ ...cfg, splitter: v })}
                  options={[
                    { value: "pwf", label: "Purged walk-forward" },
                    { value: "kfold", label: "Random K-fold (optimistic)" },
                  ]}
                />
                <div className="flex items-center justify-between rounded-md border border-white/[0.07] bg-ink-900/60 px-3 py-2 text-[11px] text-muted">
                  <span>Embargo</span>
                  <span className="num text-mist">1% of T · 4 folds · 5-day labels</span>
                </div>
                <Select
                  label="Costs"
                  value={cfg.cost_bps}
                  onChange={(v) => setCfg({ ...cfg, cost_bps: v })}
                  options={COSTS.map((c) => ({
                    value: c,
                    label: c === 0 ? "0 bps · frictionless" : c === 5 ? "5 bps + impact · honest" : `${c} bps + impact`,
                  }))}
                />
                <Select
                  label="Seed"
                  value={cfg.seed}
                  onChange={(v) => setCfg({ ...cfg, seed: v })}
                  options={SEEDS.map((s) => ({ value: s, label: `seed ${s}` }))}
                />
                <div className="flex items-center justify-between border-t border-white/[0.06] pt-3 text-[11px] text-muted">
                  <span>Trials logged</span>
                  <span className="num text-money">{trials || "—"}</span>
                </div>
                <Button onClick={onRun} disabled={loading} className="w-full">
                  {loading ? "Running…" : "Run backtest"}
                </Button>
                <p className="text-[10px] leading-relaxed text-faint">
                  The public demo serves precomputed runs from the trial log; it never trains in the request path.
                </p>
              </div>
            </Panel>
          </div>
        </aside>

        {/* ---------------- results ---------------- */}
        <div className="min-w-0 space-y-4 lg:col-span-9">
          {error ? (
            <ErrorPanel message={error} onRetry={onRun} hint="Check the run configuration, or rebuild the public data." />
          ) : null}

          {!run && loading ? (
            <>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-5">
                {Array.from({ length: 5 }).map((_, i) => (
                  <div key={i} className="h-[104px] rounded-lg border border-white/[0.07] bg-ink-900/60 p-4">
                    <LoadingBlock lines={2} />
                  </div>
                ))}
              </div>
              <Panel title="Equity curve">
                <LoadingBlock height={260} />
              </Panel>
            </>
          ) : null}

          {run ? (
            <>
              {stale ? (
                <div role="status" aria-live="polite" className="rounded-md border border-money/30 bg-money/[0.06] px-3 py-2 text-[11px] text-money/90">
                  Showing the last completed run for {UNIVERSE_LABELS[run.config.universe]} · {MODEL_LABELS[run.config.model]} ·{" "}
                  {SPLITTER_LABELS[run.config.splitter]} · {run.config.cost_bps} bps · seed {run.config.seed}. Press
                  “Run backtest” to apply the new configuration. {loading ? "A request is pending." : error ? "The latest request failed." : ""}
                </div>
              ) : null}

              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-5">
                <StatTile
                  label="Net Sharpe"
                  value={fmtSigned(run.metrics.net_sharpe)}
                  tone={run.metrics.net_sharpe > 0 ? "amber" : "red"}
                  hint={`Gross ${fmtSigned(run.metrics.gross_sharpe)} · benchmark ${fmtSigned(run.metrics.benchmark_sharpe)}`}
                />
                <StatTile
                  label="Deflated Sharpe"
                  value={dsrValue === null ? "—" : fmtProbability(dsrValue, 3)}
                  tone={run.dsr.pass ? "teal" : "neutral"}
                  hint={
                    <>
                      SR* {fmtNum(run.dsr.sr_star * Math.sqrt(run.dsr.periods_per_year), 2)} after {run.dsr.n_trials} trials ·{" "}
                      <span className={run.dsr.pass ? "text-risk" : "text-red-300"}>
                        {run.dsr.pass ? "pass ≥ 0.95" : "fail < 0.95"}
                      </span>
                    </>
                  }
                />
                <StatTile
                  label="Max drawdown"
                  value={maxDrawdown===null ? "Withheld" : fmtPct(-maxDrawdown, 1)}
                  tone="teal"
                  hint={run.chart_path ? "Validated NAV path; incomplete maximum withheld" : `Historical metric · annual vol ${fmtPct(run.metrics.annual_volatility, 1)} · hit rate ${fmtPct(run.metrics.hit_rate, 0)}`}
                />
                <StatTile
                  label="CVaR 95%"
                  value={fmtPct(run.metrics.cvar_95, 2)}
                  tone="teal"
                  hint={`VaR 95% ${fmtPct(run.metrics.var_95, 2)} · daily loss tail`}
                />
                <StatTile
                  label="Leakage tests"
                  value={leakage.length ? `${leakagePass} / ${leakage.length}` : "6 checks"}
                  tone={leakage.length && leakagePass === leakage.length ? "teal" : "neutral"}
                  hint={
                    leakage.length
                      ? leakagePass === leakage.length
                        ? "All checks pass"
                        : "Some checks did not pass — see Method & data"
                      : "truncation · canary · shuffled labels · delay · costs · universe"
                  }
                />
              </div>

              <div className="grid grid-cols-2 gap-3 rounded-xl border border-white/[0.07] bg-ink-850/60 px-4 py-3 text-[11px] sm:grid-cols-4 lg:grid-cols-8">
                <div>
                  <div className="text-[10px] uppercase tracking-[0.12em] text-faint">CAGR</div>
                  <div className="num mt-0.5 text-mist">{fmtPct(run.metrics.cagr, 1, true)}</div>
                </div>
                <div>
                  <div className="text-[10px] uppercase tracking-[0.12em] text-faint">Ann. vol</div>
                  <div className="num mt-0.5 text-mist">{fmtPct(run.metrics.annual_volatility, 1)}</div>
                </div>
                <div>
                  <div className="text-[10px] uppercase tracking-[0.12em] text-faint">Avg turnover</div>
                  <div className="num mt-0.5 text-mist">{fmtNum(run.metrics.avg_turnover, 2)}</div>
                </div>
                <div>
                  <div className="text-[10px] uppercase tracking-[0.12em] text-faint">Total cost</div>
                  <div className="num mt-0.5 text-mist">{fmtPct(run.metrics.total_cost, 1)}</div>
                </div>
                <div>
                  <div className="text-[10px] uppercase tracking-[0.12em] text-faint">Total return</div>
                  <div className="num mt-0.5 text-mist">{fmtPct(run.metrics.total_return, 1, true)}</div>
                </div>
                <div>
                  <div className="text-[10px] uppercase tracking-[0.12em] text-faint">SR per day</div>
                  <div className="num mt-0.5 text-mist">{fmtNum(run.metrics.sharpe_per_period, 3)}</div>
                </div>
                <div>
                  <div className="text-[10px] uppercase tracking-[0.12em] text-faint">Eval window</div>
                  <div className="num mt-0.5 text-mist">
                    {run.meta.eval_start} → {run.meta.eval_end}
                  </div>
                </div>
                <div>
                  <div className="text-[10px] uppercase tracking-[0.12em] text-faint">Assets</div>
                  <div className="num mt-0.5 text-mist">{run.meta.n_assets}</div>
                </div>
              </div>

              <Panel
                title="Equity curve — gross vs net vs benchmark"
                subtitle={`Growth of 1 · ${run.meta.universe_title} · weights decided at t trade at t+1 · ${run.meta.cost_label}`}
                right={<Badge tone="muted">{run.chart_path ? "all expected observations" : "historical weekly points"}</Badge>}
              >
                {run.chart_path ? <p className="mb-2 text-xs text-muted">
                  Net, gross and benchmark NAV stop at the first unsupported observation or after total loss.
                  Missing wealth and drawdown are unknown, not zero; legacy summary metrics are not re-certified by this chart.
                  {Object.entries(run.chart_path.status).map(([name, states])=>{
                    const i=states.findIndex(state=>state!=="validated");
                    return i<0 ? null : <span key={name} className="block capitalize">{name}: unknown from {run.equity.dates[i]} ({states[i].replace(/_/g," ")}).</span>;
                  })}
                </p> : <p className="mb-2 text-xs text-muted">Frozen legacy chart: weekly display points and historical return imputation may hide gaps or troughs; not a validated full NAV path.</p>}
                {equityOption ? <EChart label="Line chart of gross, net and benchmark equity curves" option={equityOption as EChartsCoreOption} height={300} /> : null}
                <EvidenceTable title="equity curve observations" columns={["Date", "Net", "Gross", "Benchmark", ...(run.chart_path ? ["Net status", "Gross status", "Benchmark status"] : [])]}
                  rows={run.equity.dates.map((date, i) => [date, fmtNum(run.equity.net[i], 6), fmtNum(run.equity.gross[i], 6), fmtNum(run.equity.benchmark[i], 6), ...(run.chart_path ? [run.chart_path.status.net[i], run.chart_path.status.gross[i], run.chart_path.status.benchmark[i]] : [])])} />
                <div className="mt-2 border-t border-white/[0.06] pt-3">
                  <div className="mb-1 text-[10px] uppercase tracking-[0.12em] text-faint">Drawdown (net)</div>
                  {drawdownOption ? <EChart label="Area chart of net drawdown" option={drawdownOption as EChartsCoreOption} height={150} /> : null}
                  <EvidenceTable title="drawdown observations" columns={["Date", "Net drawdown", ...(run.chart_path ? ["Status"] : [])]}
                    rows={run.drawdown.dates.map((date, i) => [date, fmtPct(run.drawdown.net[i], 4), ...(run.chart_path ? [run.chart_path.status.net[i]] : [])])} />
                </div>
              </Panel>

              <Panel
                title="Alpha Survival Ladder"
                subtitle={`2×2×2 factorial for ${MODEL_LABELS[run.config.model]} · seed ${run.config.seed} · net Sharpe per cell`}
                right={
                  <Badge tone={typeof run.ladder.verdict_gate?.passed !== "boolean" ? "muted" : run.ladder.verdict_gate.passed ? "teal" : "red"}>
                    {typeof run.ladder.verdict_gate?.passed !== "boolean" ? "verdict gate: not run" : run.ladder.verdict_gate.passed ? "verdict gate: pass" : "verdict gate: fail"}
                  </Badge>
                }
              >
                <div className="grid grid-cols-[minmax(0,1fr)] gap-5 lg:grid-cols-2 [&>*]:min-w-0">
                  <div>
                    <div className="mb-1 text-[11px] text-muted">
                      Safeguards switched on one at a time (wireframe path)
                    </div>
                    {pathOption ? <EChart label="Chart of net Sharpe from the naive to the honest cell" option={pathOption as EChartsCoreOption} height={230} /> : null}
                  </div>
                  <div>
                    <div className="mb-1 text-[11px] text-muted">
                      Shapley attribution of the Sharpe loss ({fmtSigned(run.ladder.decomposition.total_loss, 2)} from naive{" "}
                      {fmtSigned(run.ladder.decomposition.naive_sharpe, 2)} to honest{" "}
                      {fmtSigned(run.ladder.decomposition.honest_sharpe, 2)})
                    </div>
                    {shapleyOption ? <EChart label="Bar chart of the Sharpe loss attributed to each safeguard" option={shapleyOption as EChartsCoreOption} height={230} /> : null}
                  </div>
                </div>

                <div className="mt-4">
                  <div className="mb-1 flex flex-wrap items-center gap-2 text-[11px] text-muted">
                    <span>Full 2×2×2 factorial (8 cells)</span>
                    <span className="text-faint">·</span>
                    <span className="inline-flex items-center gap-1">
                      <span className="inline-block h-2 w-2 rounded-sm" style={{ background: COLORS.amber }} /> honest cell
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <span className="inline-block h-2 w-2 rounded-sm" style={{ background: COLORS.teal }} /> selected split/cost
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <span className="inline-block h-2 w-2 rounded-sm bg-alert/70" /> naive cell
                    </span>
                  </div>
                  {factorialOption ? <EChart label="Chart of net Sharpe in all eight cells of the ladder" option={factorialOption as EChartsCoreOption} height={250} /> : null}
                </div>

                <div className="mt-4 grid gap-3 md:grid-cols-3">
                  <div className="rounded-lg border border-white/[0.07] bg-ink-900/60 p-3">
                    <div className="text-[10px] uppercase tracking-[0.12em] text-faint">Verdict gate</div>
                    <p className="mt-1 text-[12px] leading-relaxed text-mist">
                      {run.ladder.verdict_gate?.verdict ?? "—"}
                    </p>
                    <p className="mt-2 text-[11px] text-muted">
                      The fully honest cell must also pass DSR (≥ 0.95) and SPA (consistent p &lt; 0.05), counting every
                      configuration tried.
                    </p>
                  </div>
                  <div className="rounded-lg border border-white/[0.07] bg-ink-900/60 p-3">
                    <div className="text-[10px] uppercase tracking-[0.12em] text-faint">Deflated Sharpe</div>
                    <p className="num mt-1 text-[13px] text-mist">
                      DSR {fmtProbability(run.dsr.dsr, 3)} · SR* {fmtNum(run.dsr.sr_star * Math.sqrt(run.dsr.periods_per_year), 2)} / yr
                    </p>
                    <p className="mt-1 text-[11px] text-muted">
                      N = {run.dsr.n_trials} trials · σ_SR = {fmtNum(run.dsr.sr_std, 3)} per day · T = {run.dsr.n_obs}
                    </p>
                  </div>
                  <div className="rounded-lg border border-white/[0.07] bg-ink-900/60 p-3">
                    <div className="text-[10px] uppercase tracking-[0.12em] text-faint">SPA test (honest model set)</div>
                    <p className="num mt-1 text-[13px] text-mist">
                      p consistent {run.ladder.spa ? fmtProbability(run.ladder.spa.p_consistent, 3) : "—"} ·{" "}
                      {typeof run.ladder.spa?.pass !== "boolean" ? "not run" : run.ladder.spa.pass ? "pass" : "fail"}
                    </p>
                    <p className="mt-1 text-[11px] text-muted">
                      Lower {run.ladder.spa ? fmtProbability(run.ladder.spa.p_lower, 3) : "—"} · upper{" "}
                      {run.ladder.spa ? fmtProbability(run.ladder.spa.p_upper, 3) : "—"} · best{" "}
                      {run.ladder.spa ? MODEL_LABELS[run.ladder.spa.best] || run.ladder.spa.best : "—"}
                    </p>
                  </div>
                </div>

                <details className="mt-4 rounded-lg border border-white/[0.07] bg-ink-900/50">
                  <summary className="cursor-pointer px-3 py-2 text-[11px] uppercase tracking-[0.12em] text-muted hover:text-mist">
                    Cell table · all 8 cells
                  </summary>
                  <div className="overflow-x-auto px-3 pb-3">
                    <table className="data">
                      <thead>
                        <tr>
                          <th>Split</th>
                          <th>Universe</th>
                          <th>Costs</th>
                          <th className="num">Net Sharpe</th>
                          <th className="num">Gross Sharpe</th>
                          <th className="num">CAGR</th>
                          <th className="num">Max DD</th>
                          <th className="num">Turnover</th>
                        </tr>
                      </thead>
                      <tbody>
                        {run.ladder.cells.map((c, i) => (
                          <tr key={i} className={c.honest ? "bg-money/[0.05]" : c.naive ? "bg-alert/[0.04]" : ""}>
                            <td>{SPLITTER_LABELS[c.split] || c.split}</td>
                            <td>{c.universe === "pit" ? "Point-in-time + delisted" : "Survivors only"}</td>
                            <td>{c.costs === "zero" ? "Zero" : "Fee + spread + impact"}</td>
                            <td className="num">{fmtSigned(c.sharpe, 2)}</td>
                            <td className="num">{fmtSigned(c.metrics?.gross_sharpe, 2)}</td>
                            <td className="num">{fmtPct(c.metrics?.cagr, 1, true)}</td>
                            <td className="num">{fmtPct(c.metrics?.max_drawdown == null ? null : -c.metrics.max_drawdown, 1)}</td>
                            <td className="num">{fmtNum(c.metrics?.avg_turnover, 2)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </details>

                <p className="mt-3 text-[10px] leading-relaxed text-faint">
                  Shapley values sum to naive − honest Sharpe (check |Σφ − loss| ={" "}
                  {fmtNum(run.ladder.decomposition.shapley_check, 4)}). Positive = the safeguard removes Sharpe (its share
                  of the loss); negative = the safeguard adds Sharpe. {run.ladder.decomposition.shares
                    ? `Shares: split ${fmtPct(run.ladder.decomposition.shares.split, 0)}, universe ${fmtPct(
                        run.ladder.decomposition.shares.universe,
                        0,
                      )}, costs ${fmtPct(run.ladder.decomposition.shares.costs, 0)}.`
                    : ""}
                </p>
              </Panel>

              <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-white/[0.06] bg-ink-900/40 px-3 py-2 text-[10px] text-faint">
                <span className="num">
                  run {run.run_id} · {run.meta.data_note}
                </span>
                <span className="num">commit {run.meta.git_commit || "uncommitted"} · holdout sealed {run.meta.holdout_sealed}</span>
              </div>
            </>
          ) : null}

          {!run && !loading && !error ? (
            <Panel title="Results">
              <p className="text-sm text-muted">Choose a configuration and press “Run backtest”.</p>
            </Panel>
          ) : null}
        </div>
      </div>
      {index ? <div className="mt-4 space-y-4"><SavedComparison index={index}/><EvidenceVersion index={index} section="backtest_and_real_evidence"/></div> : null}
    </main>
  );
}
