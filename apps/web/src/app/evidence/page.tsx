"use client";

import CorrectedGraphEvidence from "@/components/CorrectedGraphEvidence";
import { useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import type { EChartsCoreOption } from "echarts/core";
import EChart from "@/components/EChart";
import { Badge, ErrorPanel, LoadingBlock, PageIntro, Panel, Pill, StatTile, SnapshotNotice } from "@/components/Ui";
import { loadIndex } from "@/lib/data";
import ResearchAudit from "@/components/ResearchAudit";
import { COLORS, TOOLTIP, axisLabel, baseGrid, baseLegend, yValue } from "@/lib/charts";
import { MODEL_LABELS, decisionLabel, fmtNum, fmtPct, fmtProbability, fmtSigned } from "@/lib/format";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyRec = Record<string, any>;

// Dark-surface categorical steps, validated for colour-vision deficiency on the panel colour.
const SERIES: Record<string, string> = { lightgbm: "#c58f2b", ridge: "#1b9a8b", lstm: "#3987e5" };
const CONTEXT = "#4d6270";
const STEPS = ["Naive", "+ purged split", "+ point-in-time", "+ costs"];
const MARKET_LABEL: Record<string, string> = { equities: "S&P 500 equities", crypto: "Crypto top 40" };
const name = (m: string) => MODEL_LABELS[m] || m;

function Verdict({ ok, yes, no, detail }: { ok?: boolean; yes: string; no: string; detail?: string }) {
  if (typeof ok !== "boolean") return <span className="text-faint">not run</span>;
  return (
    <span className="inline-flex flex-wrap items-center gap-x-2 gap-y-1">
      <Badge tone={ok ? "teal" : "red"}>{ok ? `✓ ${yes}` : `✕ ${no}`}</Badge>
      {detail ? <span className="num text-[11px] text-muted">{detail}</span> : null}
    </span>
  );
}

const ci = (e?: number, l?: number, h?: number, d = 2) => `${fmtSigned(e, d)} [${fmtSigned(l, d)}, ${fmtSigned(h, d)}]`;
const flip = (v?: boolean) => (v === undefined || v === null ? undefined : !v);

/** Point estimates with 95% intervals on one shared axis. The numbers sit beside each row. */
function Intervals({
  rows,
  fmt,
}: {
  rows: { key: string; label: string; est: number; lo: number; hi: number }[];
  fmt: (x: number) => string;
}) {
  const lo = Math.min(0, ...rows.map((r) => r.lo));
  const hi = Math.max(0, ...rows.map((r) => r.hi));
  const pad = (hi - lo) * 0.04 || 1;
  const pos = (x: number) => ((x - lo + pad) / (hi - lo + 2 * pad)) * 100;
  return (
    <div className="space-y-2.5">
      {rows.map((r) => (
        <div
          key={r.key}
          className="grid grid-cols-[7.5rem_1fr] items-center gap-x-3 gap-y-0.5 sm:grid-cols-[9rem_1fr_13rem]"
          title={`${r.label}: ${fmt(r.est)} [${fmt(r.lo)}, ${fmt(r.hi)}]`}
        >
          <span className="text-[12px] text-mist">{r.label}</span>
          <div className="relative h-5">
            <span className="absolute inset-y-0 w-px bg-white/25" style={{ left: `${pos(0)}%` }} />
            <span
              className="absolute top-1/2 h-0.5 -translate-y-1/2 rounded bg-money-dim"
              style={{ left: `${pos(r.lo)}%`, width: `${pos(r.hi) - pos(r.lo)}%` }}
            />
            <span
              className="absolute top-1/2 h-2.5 w-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-money ring-2 ring-ink-850"
              style={{ left: `${pos(r.est)}%` }}
            />
          </div>
          <span className="num col-start-2 text-[11px] text-muted sm:col-start-3 sm:text-right">
            <span className="text-mist">{fmt(r.est)}</span> [{fmt(r.lo)}, {fmt(r.hi)}]
          </span>
        </div>
      ))}
      <p className="text-[10px] text-faint">Dot: estimate. Bar: 95% interval. Vertical line: zero.</p>
    </div>
  );
}

function Note({ children }: { children: ReactNode }) {
  return <p className="mt-3 max-w-3xl text-[12px] leading-relaxed text-muted">{children}</p>;
}

function ladderOption(ladder: AnyRec[]): EChartsCoreOption {
  return {
    animation: false,
    grid: baseGrid({ left: 40, right: 104, top: 18, bottom: 28 }),
    tooltip: {
      ...TOOLTIP,
      trigger: "axis",
      valueFormatter: (v: unknown) => fmtSigned(typeof v === "number" ? v : null),
    },
    xAxis: {
      type: "category",
      data: STEPS,
      boundaryGap: false,
      axisLine: { lineStyle: { color: COLORS.axis } },
      axisTick: { show: false },
      axisLabel: axisLabel({ interval: 0, hideOverlap: true }),
    },
    yAxis: yValue({ scale: true }),
    series: ladder.map((l) => {
      const color = SERIES[l.model as string];
      return {
        name: name(l.model),
        type: "line",
        data: l.path,
        symbol: "circle",
        symbolSize: color ? 8 : 4,
        lineStyle: { width: color ? 2 : 1, color: color || CONTEXT },
        itemStyle: { color: color || CONTEXT },
        z: color ? 3 : 1,
        endLabel: { show: true, formatter: "{a}", color: color ? COLORS.textBright : COLORS.muted, fontSize: 10, distance: 8 },
        labelLayout: { moveOverlap: "shiftY" },
      };
    }),
  };
}

function coverageOption(priced: AnyRec[], today: AnyRec[]): EChartsCoreOption {
  const byYear = new Map(today.map((c) => [String(c.year), c.coverage_pct]));
  const line = (label: string, color: string, data: unknown[]) => ({
    name: label,
    type: "line",
    data,
    symbol: "circle",
    symbolSize: 8,
    lineStyle: { width: 2, color },
    itemStyle: { color },
  });
  return {
    animation: false,
    grid: baseGrid({ left: 44, right: 16, top: 34, bottom: 28 }),
    legend: baseLegend({ left: 0, right: undefined }),
    tooltip: { ...TOOLTIP, trigger: "axis", valueFormatter: (v: unknown) => (typeof v === "number" ? `${v.toFixed(1)}%` : "—") },
    xAxis: {
      type: "category",
      data: priced.map((c) => String(c.year)),
      axisLine: { lineStyle: { color: COLORS.axis } },
      axisTick: { show: false },
      axisLabel: axisLabel(),
    },
    yAxis: yValue({ min: 50, max: 100, axisLabel: axisLabel({ formatter: "{value}%" }) }),
    series: [
      line("This panel", SERIES.ridge, priced.map((c) => c.coverage_pct)),
      line("Today's members only", SERIES.lightgbm, priced.map((c) => byYear.get(String(c.year)) ?? null)),
    ],
  };
}

function ellipticOption(perStep: AnyRec, picks: { model: string; color: string }[]): EChartsCoreOption {
  return {
    animation: false,
    grid: baseGrid({ left: 40, right: 16, top: 34, bottom: 40 }),
    legend: baseLegend({ left: 0, right: undefined }),
    tooltip: { ...TOOLTIP, trigger: "axis", valueFormatter: (v: unknown) => fmtNum(typeof v === "number" ? v : null, 3) },
    xAxis: {
      type: "category",
      data: (perStep.steps || []).map(String),
      name: "time step",
      nameLocation: "middle",
      nameGap: 24,
      nameTextStyle: { color: COLORS.muted, fontSize: 10 },
      axisLine: { lineStyle: { color: COLORS.axis } },
      axisTick: { show: false },
      axisLabel: axisLabel(),
    },
    yAxis: yValue({ min: 0, max: 1 }),
    series: picks.map((p, i) => ({
      name: name(p.model),
      type: "line",
      data: perStep.models?.[p.model]?.f1_mean || [],
      symbol: "circle",
      symbolSize: 8,
      lineStyle: { width: 2, color: p.color },
      itemStyle: { color: p.color },
      ...(i === 0
        ? {
            markLine: {
              silent: true,
              symbol: "none",
              lineStyle: { color: COLORS.muted, type: "solid", width: 1 },
              label: { formatter: "market shutdown", color: COLORS.muted, fontSize: 10, position: "insideEndTop" },
              data: [{ xAxis: String(perStep.drift_step) }],
            },
          }
        : {}),
    })),
  };
}

export default function EvidencePage() {
  const [real, setReal] = useState<AnyRec | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [market, setMarket] = useState("equities");
  const [attempt,setAttempt]=useState(0);

  useEffect(() => {
    const controller=new AbortController();let alive=true;
    setLoading(true);setError(null);setReal(null);
    loadIndex({signal:controller.signal})
      .then((d) => {
        if(!alive)return;
        const r = (d.real_data as AnyRec) || null;
        setReal(r);
        const available = Object.keys(r?.markets || {});
        if (available.length && !available.includes("equities")) setMarket(available[0]);
      })
      .catch((e: unknown) => {if(alive)setError(e instanceof Error ? e.message : String(e));})
      .finally(() => {if(alive)setLoading(false);});
    return ()=>{alive=false;controller.abort();};
  }, [attempt]);

  const markets: AnyRec = real?.markets || {};
  const m: AnyRec | undefined = markets[market];
  const ladder = useMemo(() => (m ? ladderOption(m.ladder_seed42 || []) : null), [m]);
  const coverage = useMemo(() => {
    const p = markets.equities?.data?.coverage_by_year;
    const t = real?.sp500_survivorship?.todays_members_cover_each_year;
    return p && t ? coverageOption(p, t) : null;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [real]);
  const ell: AnyRec | null = real?.elliptic || null;
  const authenticity: AnyRec | null = real?.authenticity || null;
  const elliptic = useMemo(() => {
    if (!ell?.per_step || !ell.leaderboard) return null;
    const best = (gnn: boolean) => (ell.leaderboard as AnyRec[]).find((r) => (r.family === "gnn") === gnn)?.model as string;
    return ellipticOption(ell.per_step, [
      { model: best(false), color: SERIES.lightgbm },
      { model: best(true), color: SERIES.ridge },
    ]);
  }, [ell]);

  if (loading)
    return (
      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        <PageIntro eyebrow="Real evidence" title="Historical real evidence"/>
        <LoadingBlock lines={8} />
      </main>
    );
  if (error || !real)
    return (
      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        <PageIntro eyebrow="Real evidence" title="Historical real evidence"/>
        <ErrorPanel message={error || "This build has no real-data results."} onRetry={()=>setAttempt(n=>n+1)} />
        <CorrectedGraphEvidence/>
      <ResearchAudit/>
      </main>
    );

  const lgb = m?.ladder_seed42?.find((l: AnyRec) => l.model === "lightgbm");
  const gate: AnyRec = m?.gate || {};
  const hold: AnyRec = m?.holdout || {};
  const diag: AnyRec = m?.diagnostics || {};
  const costDay: AnyRec | undefined = diag.holdout_costliest_day?.lightgbm;
  const h4: AnyRec = real.H4 || {};
  const data: AnyRec = markets.equities?.data || {};
  const factors = Object.entries((diag.factors as AnyRec) || {});
  const pboAll: AnyRec = diag.pbo?.all_configurations || {};
  const pboHonest: AnyRec = diag.pbo?.honest_cell_only || {};

  return (
    <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
      <PageIntro
        eyebrow="Real evidence"
        title="What survives on real data"
        right={<Badge tone="teal">historical real aggregates</Badge>}
      >
        The historical real-data studies report stored aggregates. The audit separately identifies corrected synthetic and bounded graph work. Only aggregates are published; no raw price, coin or transaction rows.
      </PageIntro>
      <SnapshotNotice>These historical real-data aggregates predate milestones M01-M40 and have not been rerun to produce new public JSON using the corrected research code. They are not validation of the latest implementation. The separate corrected real M280 report below does not replace these historical JSON values.</SnapshotNotice>

      <CorrectedGraphEvidence/>
      <ResearchAudit/>

      <Panel title="Historical pre-registered hypotheses" bodyClassName="px-4 py-1 sm:px-5">
        <div className="hidden gap-x-6 pt-3 text-[11px] uppercase tracking-[0.06em] text-muted lg:grid lg:grid-cols-[minmax(0,1.1fr)_1fr_1fr]">
          <span>Hypothesis</span>
          <span>Equities</span>
          <span>Crypto</span>
        </div>
        <div className="divide-y divide-white/[0.06]">
            <div className="grid gap-x-6 gap-y-2 py-3 lg:grid-cols-[minmax(0,1.1fr)_1fr_1fr] lg:items-center">
              <div className="text-[13px] text-mist">H1 · LightGBM&apos;s edge over ridge vanishes after costs</div>
              {["equities", "crypto"].map((k) => {
                const h: AnyRec = markets[k]?.H1 || {};
                return (
                  <div key={k} className="flex flex-wrap items-center gap-2">
                    <span className="w-14 text-[11px] text-muted lg:hidden">{k === "equities" ? "Equities" : "Crypto"}</span>
                    <Verdict ok={flip(h.rejected)} yes="not rejected" no="rejected" detail={`gap ${ci(h.gap, h.ci_low, h.ci_high)}`} />
                  </div>
                );
              })}
            </div>
            <div className="grid gap-x-6 gap-y-2 py-3 lg:grid-cols-[minmax(0,1.1fr)_1fr_1fr] lg:items-center">
              <div className="text-[13px] text-mist">H2 · Random K-fold overstates Sharpe (LightGBM)</div>
              {["equities", "crypto"].map((k) => {
                const h: AnyRec = markets[k]?.H2?.lightgbm || {};
                return (
                  <div key={k} className="flex flex-wrap items-center gap-2">
                    <span className="w-14 text-[11px] text-muted lg:hidden">{k === "equities" ? "Equities" : "Crypto"}</span>
                    <Verdict
                      ok={h.inflation_significant}
                      yes="supported"
                      no="not supported"
                      detail={`gap ${ci(h.mean_inflation, h.ci_low, h.ci_high)}`}
                    />
                  </div>
                );
              })}
            </div>
            <div className="grid gap-x-6 gap-y-2 py-3 lg:grid-cols-[minmax(0,1.1fr)_1fr_1fr] lg:items-center">
              <div className="text-[13px] text-mist">Verdict gate · honest cell passes DSR and SPA</div>
              {["equities", "crypto"].map((k) => (
                <div key={k} className="flex flex-wrap items-center gap-2">
                    <span className="w-14 text-[11px] text-muted lg:hidden">{k === "equities" ? "Equities" : "Crypto"}</span>
                  {typeof markets[k]?.gate?.passed === "boolean" ? (
                    <Badge tone={markets[k].gate?.passed ? "teal" : "red"}>{markets[k].gate?.passed ? "✓ pass" : "✕ fail"}</Badge>
                  ) : (
                    <span className="text-faint">not run</span>
                  )}
                </div>
              ))}
            </div>
            <div className="grid gap-x-6 gap-y-2 py-3 lg:grid-cols-[minmax(0,1.1fr)_1fr_1fr] lg:items-center">
              <div className="text-[13px] text-mist">Historical real H3 · Graph models do not beat trees after the drift</div>
              <div className="lg:col-span-2">
                {ell?.H3 ? (
                  <span className="inline-flex flex-wrap items-center gap-x-2 gap-y-1">
                    <Badge tone="amber">depends on window</Badge>
                    <span className="num text-[11px] text-muted">
                      steps 35–49: {decisionLabel(ell.H3.pooled?.rejected_h3, "rejected", "not rejected")} · steps 43–49:{" "}
                      {decisionLabel(ell.H3.post_drift?.rejected_h3, "rejected", "not rejected")}, by {fmtSigned(ell.H3.post_drift?.gap_mean, 3)} F1
                    </span>
                  </span>
                ) : (
                  <span className="text-faint">not run</span>
                )}
              </div>
            </div>
            <div className="grid gap-x-6 gap-y-2 py-3 lg:grid-cols-[minmax(0,1.1fr)_1fr_1fr] lg:items-center">
              <div className="text-[13px] text-mist">H4 · Price forecasts mining difficulty better than a naive trend</div>
              <div className="lg:col-span-2">
                <Verdict
                  ok={h4.error_reduction_significant}
                  yes="supported"
                  no="not supported"
                  detail={`${fmtNum(h4.design?.n_forecasts, 0)} months · DM ${fmtNum(h4.dm_statistic)} · p ${fmtProbability(h4.p_value, 3)}`}
                />
              </div>
            </div>
          </div>
      </Panel>

      <p className="my-3 text-xs text-muted">A confidence interval spanning zero does not establish equivalence or prove that an edge vanishes. These are historical research results, not deployment or investment recommendations.</p>

      {m ? (
        <>
          <div className="mb-3 mt-6 flex flex-wrap items-center gap-2">
            {Object.keys(markets).map((k) => (
              <Pill key={k} active={k === market} onClick={() => setMarket(k)}>
                {MARKET_LABEL[k] || k}
              </Pill>
            ))}
            <span className="num ml-1 text-[11px] text-muted">
              {m.market.eval_start} → {m.market.eval_end} · {m.market.n_assets} assets · {m.trials} trials
              {m.prior_trials ? ` + ${m.prior_trials} earlier` : ""}
            </span>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <StatTile label="LightGBM, naive" value={fmtSigned(lgb?.path?.[0])} hint="Net Sharpe: random split, survivors only, no costs" />
            <StatTile label="LightGBM, honest" value={fmtSigned(lgb?.path?.[3])} hint={`Net Sharpe: purged, point-in-time, with costs. Seed 42; mean of 3 seeds ${fmtSigned(gate.honest_net_sharpe_by_model_mean?.lightgbm)}`} />
            <StatTile
              label="Best honest model"
              value={fmtSigned(gate.honest_net_sharpe_mean)}
              hint={`${name(gate.best_honest_model)}, mean of 3 seeds. DSR ${fmtProbability(gate.dsr, 3)} (needs 0.95), SPA p ${fmtProbability(gate.spa_p_consistent, 3)}`}
            />
            <StatTile
              label="Holdout, same model"
              value={fmtSigned(hold.models?.[gate.best_honest_model]?.net_sharpe)}
              hint={`${hold.start} → ${hold.end}, ${hold.opened_once ? "opened once" : "second evaluation"}`}
            />
          </div>

          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            <Panel title="Alpha survival ladder" subtitle="Net Sharpe as each safeguard is switched on, seed 42">
              {ladder ? <EChart label="Chart of net Sharpe for each model as each safeguard is switched on" option={ladder} height={320} /> : null}
            </Panel>
            <Panel title="Sharpe removed by each safeguard" subtitle="Shapley values; a negative number means it raised the Sharpe" bodyClassName="overflow-x-auto p-2 sm:p-3" scrollRegionLabel="Sharpe removed by each safeguard">
              <table className="data">
                <thead>
                  <tr>
                    <th>Model</th>
                    <th className="num">Naive</th>
                    <th className="num">Honest</th>
                    <th className="num">Split</th>
                    <th className="num">Universe</th>
                    <th className="num">Costs</th>
                  </tr>
                </thead>
                <tbody>
                  {(m.ladder_seed42 || []).map((l: AnyRec) => (
                    <tr key={l.model}>
                      <td>{name(l.model)}</td>
                      <td className="num">{fmtSigned(l.path?.[0])}</td>
                      <td className="num">{fmtSigned(l.path?.[3])}</td>
                      <td className="num">{fmtSigned(l.shapley?.split)}</td>
                      <td className="num">{fmtSigned(l.shapley?.universe)}</td>
                      <td className="num">{fmtSigned(l.shapley?.costs)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Panel>
          </div>

          {market === "crypto" && hold.opened_once === false ? (
            <Panel className="mt-4" title="Correction">
              <p className="max-w-3xl text-[12px] leading-relaxed text-muted">
                The first published crypto result ranked and trained on coins outside the monthly top 40 and removed them only
                afterwards. The numbers here are the corrected rerun. Its holdout has now been evaluated twice, and the earlier
                trials still count against it.
              </p>
              {costDay && costDay.cost > 0.05 ? (
                <p className="mt-2 max-w-3xl text-[12px] leading-relaxed text-muted">
                  In that holdout LightGBM loses {fmtNum(costDay.cost * 100, 0)}% of its capital to modelled costs on one day (
                  {costDay.day}), trading a coin that had almost no volume left. Its net Sharpe is {fmtSigned(costDay.net_sharpe)} with
                  that day and {fmtSigned(costDay.net_sharpe_without_day)} without it.
                </p>
              ) : null}
            </Panel>
          ) : null}

          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            {factors.length ? (
              <Panel title="Alpha after known factors" subtitle="Per year, net of costs, after Fama–French five factors and momentum. Exploratory.">
                <Intervals
                  rows={factors.map(([k, v]) => ({
                    key: k,
                    label: name(k),
                    est: (v as AnyRec).alpha_annual,
                    lo: (v as AnyRec).alpha_ci[0],
                    hi: (v as AnyRec).alpha_ci[1],
                  }))}
                  fmt={(x) => fmtPct(x, 1, true)}
                />
              </Panel>
            ) : null}
            <Panel className={factors.length ? "" : "lg:col-span-2"} title="Robustness" subtitle="Exploratory. Not pre-registered and never used for a verdict.">
              <div className="overflow-x-auto" role="region" aria-label="Exploratory robustness comparisons" tabIndex={0}>
                <table className="data">
                  <thead>
                    <tr>
                      <th>Model</th>
                      <th className="num">Break-even cost</th>
                      <th className="num">Turnover / year</th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries((diag.break_even_bps as AnyRec) || {}).map(([k, v]) => (
                      <tr key={k}>
                        <td>{name(k)}</td>
                        <td className="num">{(v as AnyRec).bps === null ? "loses before costs" : (v as AnyRec).bps > 1000 ? "> 1,000 bps" : `${fmtNum((v as AnyRec).bps, 1)} bps`}</td>
                        <td className="num">{fmtNum((v as AnyRec).annual_turnover, 0)}×</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Note>
                Break-even is the total cost per unit of turnover that wipes out the gross return. The honest cost model charges
                5 bps plus market impact for US$1 billion of capital, so a book can lose money above 5 bps.
              </Note>
              {pboAll.n_configs ? (
                <Note>
                  Probability of backtest overfitting: {fmtNum(pboHonest.pbo)} when choosing among {pboHonest.n_configs} honest
                  configurations, {fmtNum(pboAll.pbo)} among all {pboAll.n_configs}. A low value with leaky runs included is not
                  good news, because a leak persists out of sample too.
                </Note>
              ) : null}
            </Panel>
          </div>
        </>
      ) : null}

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        {coverage ? (
          <Panel title="How much of the index is in the data" subtitle="S&P 500 members with prices, by year. Axis starts at 50%.">
            <EChart label="Chart of the share of S&P 500 members with prices, by year" option={coverage} height={280} />
            <Note>
              {data.priced} of the {data.candidates} companies that were members since 2016 have usable prices, including{" "}
              {data.priced_that_left_index} that have since left. Companies acquired or failed after 2017 are the main gap, so some
              survivorship bias remains.
            </Note>
          </Panel>
        ) : null}
        {elliptic && ell ? (
          <Panel title="Historical real illicit transactions after the drift" subtitle="Illicit-class F1 per step: best tabular model and best graph model, 5 seeds">
            <EChart label="Line chart of illicit F1 per step for the best tabular and best graph model" option={elliptic} height={280} />
            <Note>
              The registered rule names steps 35–49, where graph models trail trees by{" "}
              {fmtNum(Math.abs(ell.H3?.pooled?.gap_mean ?? 0), 2)} F1. The hypothesis says &ldquo;after the shift&rdquo;, and on steps 43–49
              graph models lead by {fmtNum(ell.H3?.post_drift?.gap_mean, 3)}, but no model is usable there. Both historical readings are reported; the separate corrected real replay no longer rejects either window.
            </Note>
          </Panel>
        ) : null}
      </div>

      {authenticity?.checks?.length ? (
        <Panel
          className="mt-4"
          title="Is the data genuine?"
          subtitle={`Every real dataset compared with an independent source on ${authenticity.checked_on}. Thresholds were fixed before the script first ran.`}
        >
          <div className="overflow-x-auto" role="region" aria-label="Independent source data checks" tabIndex={0}>
            <table className="data">
              <thead>
                <tr>
                  <th>Dataset</th>
                  <th>Checked against</th>
                  <th>Status</th>
                  <th className="num">Result</th>
                  <th className="num">Needed</th>
                  <th>Measure</th>
                </tr>
              </thead>
              <tbody>
                {(authenticity.checks as AnyRec[]).map((c) => (
                  <tr key={c.id}>
                    <td>{c.dataset}</td>
                    <td>{c.against}</td>
                    <td className={c.status === "pass" ? "text-risk" : "text-red-300"}>{c.status}</td>
                    <td className="num">{fmtNum(c.value, 3)}</td>
                    <td className="num">{c.threshold}</td>
                    <td className="text-muted">{c.measure}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {(authenticity.checks as AnyRec[])
            .filter((c) => c.status !== "pass")
            .map((c) => (
              <Note key={c.id}>
                <strong>{c.against}:</strong> {c.detail}
              </Note>
            ))}
        </Panel>
      ) : null}

      <p className="mt-5 text-[11px] leading-relaxed text-muted">{real.attribution}</p>
    </main>
  );
}
