"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { EChartsCoreOption } from "echarts/core";
import EChart from "@/components/EChart";
import EvidenceVersion from "@/components/EvidenceVersion";
import TvTailWitness from "@/components/TvTailWitness";
import NestedTailWitness from "@/components/NestedTailWitness";
import EsAttributionWitness from "@/components/EsAttributionWitness";
import MissingTailWitness from "@/components/MissingTailWitness";
import TwoAssetCovarianceWorkbench from "@/components/TwoAssetCovarianceWorkbench";
import ReturnOrderWorkbench from "@/components/ReturnOrderWorkbench";
import RiskForecastDiagnostics from "@/components/RiskForecastDiagnostics";
import ExecutionCapacityWorkbench from "@/components/ExecutionCapacityWorkbench";
import {
  Badge,
  ErrorPanel,
  EvidenceTable,
  LoadingBlock,
  PageIntro,
  Panel,
  Select,
  StatTile,
  SnapshotNotice,
} from "@/components/Ui";
import { API_BASE, loadIndex, loadRisk } from "@/lib/data";
import type { IndexData, RiskPayload } from "@/lib/data";
import {
  COLORS,
  escapeChartHtml,
  PALETTE,
  TOOLTIP,
  axisLabel,
  baseGrid,
  baseLegend,
  xCategory,
  yValue,
} from "@/lib/charts";
import { METHOD_LABELS, fmtNum, fmtPct, fmtSigned } from "@/lib/format";

const STATIC_METHODS = ["hrp", "mean_variance", "equal_weight", "min_cvar"];
const METHOD_ORDER = ["hrp", "mean_variance", "equal_weight", "min_cvar", "min_variance"];
const ALPHAS = [0.9, 0.95];
const METHOD_COLORS: Record<string, string> = {
  hrp: COLORS.teal,
  mean_variance: COLORS.amber,
  equal_weight: "#60a5fa",
  min_cvar: "#f472b6",
  min_variance: "#a78bfa",
};

export default function RiskStudioPage() {
  const [index, setIndex] = useState<IndexData | null>(null);
  const [indexError, setIndexError] = useState<string | null>(null);
  const [setId, setSetId] = useState("equity_sectors");
  const [method, setMethod] = useState("hrp");
  const [alpha, setAlpha] = useState(0.95);
  const [payload, setPayload] = useState<RiskPayload | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const seq = useRef(0);

  const loadIdx = useCallback(() => {
    setIndexError(null);
    loadIndex()
      .then((idx) => setIndex(idx))
      .catch((e: Error) => setIndexError(e.message || "Request failed"));
  }, []);

  useEffect(() => {
    loadIdx();
  }, [loadIdx]);

  const load = useCallback((s: string, m: string, a: number) => {
    const my = ++seq.current;
    setLoading(true);
    setError(null);
    loadRisk(s, m, a)
      .then((p) => {
        if (my !== seq.current) return;
        setPayload(p);
        setLoading(false);
      })
      .catch((e: Error) => {
        if (my !== seq.current) return;
        setError(e.message || "Request failed");
        setLoading(false);
      });
  }, []);

  useEffect(() => {
    load("equity_sectors", "hrp", 0.95);
  }, [load]);

  const onSelect = (s: string, m: string, a: number) => {
    setSetId(s);
    setMethod(m);
    setAlpha(a);
    load(s, m, a);
  };

  const sets = index?.risk?.sets || [];
  const currentSet = sets.find((s) => s.id === setId);
  const methods = API_BASE ? METHOD_ORDER : STATIC_METHODS;
  const stale = payload && (loading || error !== null || payload.config.returns_set !== setId ||
    payload.config.method !== method || payload.config.alpha !== alpha);

  // ---------------- charts ----------------
  const weightsOption = useMemo(() => {
    if (!payload) return null;
    const entries = Object.entries(payload.weights).sort((a, b) => b[1] - a[1]);
    return {
      animation: false,
      grid: baseGrid({ left: 96, right: 46, top: 8, bottom: 24 }),
      tooltip: {
        trigger: "axis",
        ...TOOLTIP,
        valueFormatter: (v: number) => `${(Number(v) * 100).toFixed(2)}%`,
      },
      xAxis: yValue({ axisLabel: axisLabel({ formatter: (v: number) => `${(v * 100).toFixed(0)}%` }) }),
      yAxis: {
        type: "category",
        inverse: true,
        data: entries.map(([k]) => k),
        axisLine: { lineStyle: { color: COLORS.axis } },
        axisTick: { show: false },
        axisLabel: axisLabel({ fontSize: 10 }),
      },
      series: [
        {
          name: "Weight",
          type: "bar",
          barWidth: "58%",
          data: entries.map(([, v], i) => ({
            value: Number(v.toFixed(5)),
            itemStyle: {
              color: i === 0 ? COLORS.amber : "rgba(45,212,191,0.75)",
              borderRadius: [0, 3, 3, 0],
            },
          })),
          label: {
            show: true,
            position: "right",
            color: COLORS.textBright,
            fontSize: 10,
            fontFamily: "ui-monospace, Menlo, Consolas, monospace",
            formatter: (p: { value?: number }) => (p.value === undefined ? "" : `${(Number(p.value) * 100).toFixed(1)}%`),
          },
        },
      ],
    };
  }, [payload]);

  const frontierOption = useMemo(() => {
    if (!payload) return null;
    const frontier = payload.frontier.map((p) => [Number((p.volatility * 100).toFixed(2)), Number((p.target_return * 100).toFixed(2))]);
    const markers = Object.entries(payload.markers).map(([m, v]) => ({
      name: METHOD_LABELS[m] || m,
      value: [Number((v.ann_vol * 100).toFixed(2)), Number((v.ann_return * 100).toFixed(2)), m],
    }));
    return {
      animation: false,
      grid: baseGrid({ top: 36, bottom: 38, left: 58, right: 24 }),
      legend: baseLegend({ data: ["Efficient frontier"] }),
      tooltip: {
        trigger: "item",
        ...TOOLTIP,
        formatter: (p: { seriesName?: string; value?: number[]; name?: string }) => {
          const v = p.value || [];
          if (p.seriesName === "Efficient frontier") {
            return `Efficient frontier<br/>vol ${Number(v[0]).toFixed(1)}% · return ${Number(v[1]).toFixed(1)}%`;
          }
          return `${escapeChartHtml(p.name)}<br/>vol ${Number(v[0]).toFixed(1)}% · return ${Number(v[1]).toFixed(1)}%`;
        },
      },
      xAxis: yValue({
        name: "Volatility (% / yr)",
        nameLocation: "middle",
        nameGap: 24,
        nameTextStyle: { color: COLORS.muted, fontSize: 10 },
        axisLabel: axisLabel({ formatter: (v: number) => `${v}%` }),
      }),
      yAxis: yValue({
        name: "Return (% / yr)",
        nameLocation: "middle",
        nameGap: 42,
        nameTextStyle: { color: COLORS.muted, fontSize: 10 },
        axisLabel: axisLabel({ formatter: (v: number) => `${v}%` }),
      }),
      series: [
        {
          name: "Efficient frontier",
          type: "line",
          data: frontier,
          showSymbol: false,
          smooth: true,
          lineStyle: { color: COLORS.teal, width: 1.8 },
          itemStyle: { color: COLORS.teal },
          z: 1,
        },
        {
          name: "Methods",
          type: "scatter",
          data: markers,
          symbolSize: 11,
          z: 3,
          itemStyle: {
            color: (p: { data?: { value?: (string | number)[]; name?: string } }) => {
              const m = String(p.data?.value?.[2] ?? "");
              return METHOD_COLORS[m] || COLORS.muted;
            },
            borderColor: "#05090c",
            borderWidth: 2,
          },
          label: {
            show: true,
            position: "right",
            color: COLORS.textBright,
            fontSize: 10,
            formatter: (p: { name?: string }) => p.name || "",
          },
        },
      ],
    };
  }, [payload]);

  const rollingOption = useMemo(() => {
    if (!payload || !payload.rolling.length) return null;
    const dates = payload.rolling.map((r) => r.date);
    return {
      animation: false,
      grid: baseGrid({ top: 34, bottom: 28, left: 50 }),
      legend: baseLegend(),
      tooltip: {
        trigger: "axis",
        ...TOOLTIP,
        valueFormatter: (v: number) => `${Number(v).toFixed(2)}%`,
      },
      xAxis: xCategory(dates),
      yAxis: yValue({ axisLabel: axisLabel({ formatter: (v: number) => `${v}%` }) }),
      series: [
        {
          name: "Rolling VaR 95% (60d)",
          type: "line",
          data: payload.rolling.map((r) => Number((r.var * 100).toFixed(3))),
          showSymbol: false,
          lineStyle: { color: COLORS.teal, width: 1.4 },
          itemStyle: { color: COLORS.teal },
        },
        {
          name: "Rolling CVaR 95% (60d)",
          type: "line",
          data: payload.rolling.map((r) => Number((r.cvar * 100).toFixed(3))),
          showSymbol: false,
          lineStyle: { color: COLORS.amber, width: 1.4 },
          itemStyle: { color: COLORS.amber },
          areaStyle: { color: "rgba(245,182,66,0.06)" },
        },
      ],
    };
  }, [payload]);

  const heatmapOption = useMemo(() => {
    if (!payload || !payload.heatmap.dates.length) return null;
    const { dates, assets, values } = payload.heatmap;
    const data: [number, number, number][] = [];
    let maxVal = 0;
    values.forEach((row, i) => {
      row.forEach((v, j) => {
        data.push([i, j, Number((v * 100).toFixed(2))]);
        if (v > maxVal) maxVal = v;
      });
    });
    return {
      animation: false,
      grid: baseGrid({ left: 96, right: 20, top: 10, bottom: 52 }),
      tooltip: {
        trigger: "item",
        ...TOOLTIP,
        formatter: (p: { value?: number[] }) => {
          const v = p.value || [];
          return `${escapeChartHtml(assets[v[1]])} · ${escapeChartHtml(typeof dates[v[0]] === "string" ? dates[v[0]].slice(0, 7) : "")}<br/>weight ${Number(v[2]).toFixed(2)}%`;
        },
      },
      xAxis: {
        type: "category",
        data: dates.map((d) => d.slice(0, 7)),
        axisLine: { lineStyle: { color: COLORS.axis } },
        axisTick: { show: false },
        axisLabel: axisLabel({ fontSize: 9, rotate: 30, interval: "auto" }),
        splitArea: { show: false },
      },
      yAxis: {
        type: "category",
        data: assets,
        inverse: true,
        axisLine: { lineStyle: { color: COLORS.axis } },
        axisTick: { show: false },
        axisLabel: axisLabel({ fontSize: 10 }),
      },
      visualMap: {
        min: 0,
        max: Math.max(0.0001, Number((maxVal * 100).toFixed(2))),
        calculable: false,
        orient: "horizontal",
        left: "center",
        bottom: 0,
        itemHeight: 120,
        itemWidth: 10,
        textStyle: { color: COLORS.muted, fontSize: 10 },
        inRange: { color: ["#0b1319", "#134e4a", "#1b9a8b", "#2dd4bf", "#f5b642"] },
      },
      series: [
        {
          name: "Weight",
          type: "heatmap",
          data,
          emphasis: { itemStyle: { borderColor: "#d9e4ea", borderWidth: 1 } },
        },
      ],
    };
  }, [payload]);

  return (
    <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
      <PageIntro
        eyebrow="02 · Risk Studio"
        title="Risk Studio"
        right={
          <>
            <Badge tone="teal">synthetic returns</Badge>
            <Badge tone="muted">{API_BASE ? "connected API" : "static demo"}</Badge>
          </>
        }
      >
        HRP vs mean-variance vs 1/N vs min-CVaR. Efficient frontier, rolling VaR/CVaR, turnover, stress windows and
        weight heat-map. HRP links assets by √((1−ρ)/2) and splits capital by inverse cluster variance; min-CVaR solves
        the Rockafellar–Uryasev linear programme.
      </PageIntro>
      <SnapshotNotice>Static Risk Studio results use synthetic return-set snapshots. The fitted portfolio, frontier, risk, Sharpe and stress-window metrics below use the same full return sample as weight selection. They are in-sample descriptions, not held-out investment performance or live forecasts. A separate prior-only allocation replay is documented in the local research guide.</SnapshotNotice>

      <p className="mb-4 text-xs"><a className="text-money underline" href="https://github.com/Rameshwor34/quantai/blob/main/reports/financial_fit_vs_prior_allocation.md">Read the separate, local prior-only allocation methodology and synthetic replay</a></p>

      {index ? <div className="mb-4"><EvidenceVersion index={index} section="risk"/></div> : null}
      {currentSet ? <p className="mb-4 text-xs"><a href="#risk-forecast-diagnostics" className="text-money underline">Explore separate prior-only equal-weight risk forecasts</a></p> : null}
      {currentSet ? <p className="mb-4 text-xs"><a href="#execution-capacity-workbench" className="text-money underline">Explore hypothetical execution capacity</a></p> : null}
      {indexError ? (
        <div className="mb-4">
          <ErrorPanel message={indexError} onRetry={loadIdx} hint="Run scripts/export_web_data.py to build the public data." />
        </div>
      ) : null}

      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-12">
        <aside className="lg:col-span-3">
          <div className="space-y-4 lg:sticky lg:top-20">
            <Panel title="Portfolio settings" subtitle="Long-only by default (bounds [0, 1]).">
              <div className="space-y-3">
                <Select
                  label="Returns set"
                  value={setId}
                  onChange={(v) => onSelect(v, method, alpha)}
                  options={(sets.length ? sets : [{ id: "equity_sectors", title: "Equity sector indices (synthetic)" } as never]).map(
                    (s) => ({ value: s.id, label: s.title.replace(" (synthetic)", "") }),
                  )}
                  hint={currentSet ? `${currentSet.assets.length} assets · ${currentSet.start} → ${currentSet.end} · ${currentSet.n_obs} days` : undefined}
                />
                <Select
                  label="Method"
                  value={method}
                  onChange={(v) => onSelect(setId, v, alpha)}
                  options={methods.map((m) => ({ value: m, label: METHOD_LABELS[m] || m }))}
                />
                <Select
                  label="Confidence α"
                  value={alpha}
                  onChange={(v) => onSelect(setId, method, v)}
                  options={ALPHAS.map((a) => ({ value: a, label: `${a.toFixed(2)}` }))}
                  hint={API_BASE ? "API: request the selected confidence level." : "Static demo: precomputed for 0.90 and 0.95."}
                />
                <div className="rounded-md border border-white/[0.07] bg-ink-900/60 px-3 py-2 text-[11px] text-muted">
                  <div className="flex items-center justify-between">
                    <span>Bounds</span>
                    <span className="num text-mist">[0.00, 1.00]</span>
                  </div>
                  <div className="mt-1.5 flex items-center justify-between">
                    <span>Periods / year</span>
                    <span className="num text-mist">{currentSet?.periods_per_year ?? 252}</span>
                  </div>
                </div>
                {currentSet ? <p className="text-[10px] leading-relaxed text-faint">{currentSet.note}</p> : null}
              </div>
            </Panel>
          </div>
        </aside>

        <div className="min-w-0 space-y-4 lg:col-span-9">
          {error ? <ErrorPanel message={error} onRetry={() => load(setId, method, alpha)} /> : null}

          {!payload && loading ? (
            <>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {Array.from({ length: 4 }).map((_, i) => (
                  <div key={i} className="h-[104px] rounded-lg border border-white/[0.07] bg-ink-900/60 p-4">
                    <LoadingBlock lines={2} />
                  </div>
                ))}
              </div>
              <Panel title="Efficient frontier">
                <LoadingBlock height={280} />
              </Panel>
            </>
          ) : null}

          {payload ? (
            <>
              {stale ? <div role="status" aria-live="polite" className="rounded-lg border border-money/30 bg-money/[0.06] p-3 text-xs text-money/90">
                Showing previous result: {payload.title || payload.config.returns_set} - {METHOD_LABELS[payload.config.method] || payload.config.method} - confidence {payload.config.alpha.toFixed(2)}.
                {loading ? " Updating requested settings." : error ? " Latest request failed; retry to update." : " Results do not match selected settings."}
              </div> : null}
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6">
                <StatTile label="Fit mean / yr" value={fmtPct(payload.metrics.ann_return, 1, true)} tone="amber" hint={`${METHOD_LABELS[payload.config.method] || payload.config.method} · α ${payload.config.alpha.toFixed(2)}`} />
                <StatTile label="Fit vol / yr" value={fmtPct(payload.metrics.ann_vol, 1)} tone="teal" hint={`${payload.n_obs} observations`} />
                <StatTile label="Fit Sharpe" value={fmtNum(payload.metrics.sharpe, 2)} tone="amber" hint={`Max drawdown ${fmtPct(-payload.metrics.max_drawdown, 1)}`} />
                <StatTile label={`VaR ${Math.round(payload.config.alpha * 100)}%`} value={fmtPct(payload.VaR, 2)} tone="teal" hint={`VaR 95% ${fmtPct(payload.var_95, 2)}`} />
                <StatTile label={`CVaR ${Math.round(payload.config.alpha * 100)}%`} value={fmtPct(payload.CVaR, 2)} tone="teal" hint={`CVaR 95% ${fmtPct(payload.cvar_95, 2)} · daily`} />
                <StatTile
                  label="Effective N"
                  value={fmtNum(payload.metrics.effective_n, 1)}
                  hint={`Avg turnover ${fmtNum(payload.turnover.avg_one_way, 3)} / rebalance · ${payload.turnover.rebalances} rebalances`}
                />
              </div>

              <div className="grid gap-4 xl:grid-cols-2">
                <Panel title="Weights" subtitle={`${METHOD_LABELS[payload.config.method] || payload.config.method} · ${payload.title || payload.returns_set}`}>
                  {weightsOption ? <EChart label="Bar chart of portfolio weights" option={weightsOption as EChartsCoreOption} height={Math.max(200, 34 + 30 * Object.keys(payload.weights).length)} /> : null}
                  <EvidenceTable title="portfolio weight values" columns={["Asset", "Weight"]}
                    rows={Object.entries(payload.weights).sort((a, b) => b[1] - a[1]).map(([asset, value]) => [asset, fmtPct(value, 4)])} />
                </Panel>
                <Panel title="Efficient frontier" subtitle="Min volatility for a grid of target returns (Ledoit–Wolf covariance); dots are the four methods.">
                  {frontierOption ? <EChart label="Efficient frontier with the four portfolio methods marked" option={frontierOption as EChartsCoreOption} height={Math.max(260, 34 + 30 * Object.keys(payload.weights).length)} /> : null}
                </Panel>
              </div>

              <Panel title="Fitted method comparison" subtitle="Same full fit sample, same bounds and α. Highlighted row = current method.">
                <div className="overflow-x-auto" role="region" aria-label="Fitted portfolio-risk method comparison" tabIndex={0}>
                  <table className="data">
                    <thead>
                      <tr>
                        <th>Method</th>
                        <th className="num">Ann. return</th>
                        <th className="num">Ann. vol</th>
                        <th className="num">Sharpe</th>
                        <th className="num">VaR</th>
                        <th className="num">CVaR</th>
                        <th className="num">Max DD</th>
                        <th className="num">Effective N</th>
                      </tr>
                    </thead>
                    <tbody>
                      {payload.comparison.map((row) => (
                        <tr key={row.method} className={row.method === payload.config.method ? "bg-money/[0.06]" : ""}>
                          <td className="flex items-center gap-2">
                            <span className="inline-block h-2 w-2 rounded-full" style={{ background: METHOD_COLORS[row.method] || COLORS.muted }} />
                            {METHOD_LABELS[row.method] || row.method}
                          </td>
                          <td className="num">{fmtPct(row.ann_return, 1, true)}</td>
                          <td className="num">{fmtPct(row.ann_vol, 1)}</td>
                          <td className="num">{fmtNum(row.sharpe, 2)}</td>
                          <td className="num">{fmtPct(row.var, 2)}</td>
                          <td className="num">{fmtPct(row.cvar, 2)}</td>
                          <td className="num">{fmtPct(-row.max_drawdown, 1)}</td>
                          <td className="num">{fmtNum(row.effective_n, 1)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Panel>

              <div className="grid gap-4 xl:grid-cols-2">
                <Panel title="Rolling VaR / CVaR" subtitle={`60-day trailing historical window · ${Math.round(payload.config.alpha * 100)}% confidence`}>
                  {rollingOption ? <EChart label="Line chart of rolling VaR and CVaR" option={rollingOption as EChartsCoreOption} height={250} /> : <p className="text-xs text-muted">Not enough observations.</p>}
                </Panel>
                <Panel title="Stress windows" subtitle="Worst non-overlapping 20-day windows of the full-sample fitted portfolio (descriptive, not forward risk).">
                  <div className="grid gap-2.5 sm:grid-cols-2">
                    {payload.stress.length === 0 ? <p className="text-xs text-muted">Not enough observations.</p> : null}
                    {payload.stress.map((s, i) => (
                      <div key={i} className="rounded-lg border border-white/[0.07] bg-ink-900/60 p-3">
                        <div className="flex items-center justify-between text-[10px] uppercase tracking-[0.1em] text-faint">
                          <span>window {i + 1}</span>
                          <span className="num">
                            {s.start} → {s.end}
                          </span>
                        </div>
                        <div className="num mt-1.5 text-lg font-semibold text-red-300">{fmtPct(s.portfolio_return, 1, true)}</div>
                        <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-muted">
                          <span>
                            VaR <span className="num text-mist">{fmtPct(s.var_95, 2)}</span>
                          </span>
                          <span>
                            CVaR <span className="num text-mist">{fmtPct(s.cvar_95, 2)}</span>
                          </span>
                          <span>
                            worst day <span className="num text-mist">{fmtPct(s.worst_day, 2)}</span>
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                </Panel>
              </div>

              <Panel
                title="Weight heat-map"
                subtitle="Weights re-optimised monthly on a trailing 252-day window to show drift over time."
                right={<Badge tone="muted">{payload.heatmap.dates.length} rebalances</Badge>}
              >
                {heatmapOption ? (
                  <EChart label="Heat map of portfolio weights by month and asset" option={heatmapOption as EChartsCoreOption} height={Math.max(240, 110 + 26 * payload.heatmap.assets.length)} />
                ) : (
                  <p className="text-xs text-muted">Heat-map not available for this combination.</p>
                )}
                <p className="mt-2 text-[10px] text-faint">
                  Synthetic returns only. Research and education only. Not financial advice. Past simulated performance does
                  not predict future results.
                </p>
              </Panel>
            </>
          ) : null}
        </div>
      </div>
      {currentSet ? <div className="mt-4"><RiskForecastDiagnostics selected={currentSet}/></div> : null}
      {currentSet ? <div className="mt-4"><ReturnOrderWorkbench selected={currentSet}/></div> : null}
      {currentSet ? <div className="mt-4"><TwoAssetCovarianceWorkbench key={currentSet.id} selected={currentSet}/></div> : null}
      {currentSet ? <div className="mt-4"><TvTailWitness key={currentSet.id} selected={currentSet}/></div> : null}
      {currentSet ? <div className="mt-4"><NestedTailWitness key={currentSet.id} selected={currentSet}/></div> : null}
      {currentSet ? <div className="mt-4"><EsAttributionWitness key={currentSet.id} selected={currentSet}/></div> : null}
      {currentSet ? <div className="mt-4"><MissingTailWitness key={currentSet.id} selected={currentSet}/></div> : null}
      {currentSet ? <div className="mt-4"><ExecutionCapacityWorkbench selected={currentSet}/></div> : null}
    </main>
  );
}
