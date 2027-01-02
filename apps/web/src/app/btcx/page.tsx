"use client";

import PairedPolicyWorkbench from "@/components/PairedPolicyWorkbench";
import CorrectedGraphEvidence from "@/components/CorrectedGraphEvidence";
import { useCallback, useEffect, useMemo, useState } from "react";
import dynamic from "next/dynamic";
import type { EChartsCoreOption } from "echarts/core";
import EChart from "@/components/EChart";
import {
  Badge,
  ErrorPanel,
  LoadingBlock,
  PageIntro,
  Panel,
  Pill,
  Select,
  StatTile,
  SnapshotNotice,
} from "@/components/Ui";
import { loadBtcxMetrics, loadExampleGraph } from "@/lib/data";
import type { BtcxMetrics, ExampleGraph, LeaderboardRow } from "@/lib/data";
import { COLORS, PALETTE, TOOLTIP, axisLabel, baseGrid, baseLegend, yValue } from "@/lib/charts";
import { FAMILY_LABELS, fmtNum } from "@/lib/format";

const GraphView = dynamic(() => import("@/components/GraphView"), {
  ssr: false,
  loading: () => (
    <div className="p-4">
      <LoadingBlock height={440} />
    </div>
  ),
});

const LABEL_FILTERS = [
  { id: "all", label: "All nodes" },
  { id: "illicit", label: "Illicit" },
  { id: "licit", label: "Licit" },
  { id: "unknown", label: "Unknown" },
];

const LABEL_TONE: Record<string, string> = {
  illicit: "border-alert/50 bg-alert/10 text-red-300",
  licit: "border-risk/40 bg-risk/10 text-risk",
  unknown: "border-white/10 bg-white/[0.03] text-muted",
};

export default function BtcxPage() {
  const [metrics, setMetrics] = useState<BtcxMetrics | null>(null);
  const [graphData, setGraphData] = useState<ExampleGraph | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState("all");
  const [selected, setSelected] = useState<string | null>(null);
  const [stepMetric, setStepMetric] = useState<"f1" | "pr">("f1");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    setError(null);
    setMetrics(null);setGraphData(null);
    Promise.all([loadBtcxMetrics(), loadExampleGraph()])
      .then(([m, g]) => {
        if (!alive) return;
        setMetrics(m);
        setGraphData(g);
        setLoading(false);
      })
      .catch((e: Error) => {
        if (!alive) return;
        setError(e.message || "Request failed");
        setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [attempt]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);

  const selectedNode = useMemo(() => {
    if (!selected || !graphData) return null;
    return graphData.nodes.find((n) => String(n.key) === selected) || null;
  }, [selected, graphData]);

  const visibleNodes = useMemo(() => (graphData?.nodes || []).filter(
    (node) => filter === "all" || node.label === filter), [graphData, filter]);

  const h3 = metrics?.h3;
  const proto = metrics?.protocol || {};
  const h3proto = (h3 as unknown as { protocol?: Record<string, unknown> } | undefined)?.protocol || {};
  const trainSteps = (proto.train_steps as number[] | undefined) || (h3proto.train_steps as number[] | undefined) || [1, 34];
  const testSteps = (proto.test_steps as number[] | undefined) || (h3proto.test_steps as number[] | undefined) || [35, 49];
  const driftStep = Number(proto.drift_step ?? h3proto.drift_step ?? metrics?.per_step?.drift_step ?? 43);
  const seeds = (metrics?.seeds as number[] | undefined) || (h3proto.seeds as number[] | undefined) || [];

  const stepOption = useMemo(() => {
    if (!metrics?.per_step) return null;
    const ps = metrics.per_step;
    const steps = ps.steps;
    const mk = (s: number) => (steps.includes(s) ? { xAxis: `t=${s}` } : undefined);
    const driftVisible = steps.includes(driftStep);
    const series = Object.entries(ps.models).map(([name, m], i) => {
      const values = (stepMetric === "f1" ? m.f1_mean : m.pr_auc_mean).map((v) => Number(v.toFixed(4)));
      return {
        name,
        type: "line",
        data: values,
        showSymbol: true,
        symbolSize: 3,
        lineStyle: { width: 1.7, color: PALETTE[i % PALETTE.length] },
        itemStyle: { color: PALETTE[i % PALETTE.length] },
        ...(i === 0 && driftVisible
          ? {
              markLine: {
                silent: true,
                symbol: "none",
                lineStyle: { color: COLORS.red, type: "dashed", width: 1 },
                label: {
                  formatter: `drift t=${driftStep}`,
                  color: "#fca5a5",
                  fontSize: 10,
                  position: "insideEndTop",
                },
                data: [mk(driftStep)].filter(Boolean),
              },
              markArea: {
                silent: true,
                itemStyle: { color: "rgba(239,68,68,0.06)" },
                data: [[{ xAxis: `t=${driftStep}` }, { xAxis: `t=${steps[steps.length - 1]}` }]],
              },
            }
          : {}),
      };
    });
    return {
      animation: false,
      grid: baseGrid({ top: 40, bottom: 34, left: 48 }),
      legend: baseLegend({ type: "scroll", data: Object.keys(ps.models) }),
      tooltip: {
        trigger: "axis",
        ...TOOLTIP,
        valueFormatter: (v: number) => (v === null || v === undefined ? "—" : Number(v).toFixed(3)),
      },
      xAxis: {
        type: "category",
        data: steps.map((s) => `t=${s}`),
        boundaryGap: false,
        axisLine: { lineStyle: { color: COLORS.axis } },
        axisTick: { show: false },
        axisLabel: axisLabel({ interval: 0, fontSize: 9 }),
      },
      yAxis: yValue({ scale: true, min: 0, max: 1 }),
      series,
    };
  }, [metrics, stepMetric, driftStep]);

  return (
    <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
      <PageIntro
        eyebrow="03 · BTC-X Chain Graph"
        title="BTC-X Chain Graph"
        right={
          <>
            <Badge tone="teal">synthetic Elliptic-like graph</Badge>
            <Badge tone="muted">no Elliptic rows</Badge>
          </>
        }
      >
        Node classification on the synthetic Elliptic-like transaction graph: illicit-class F1 and PR-AUC per model,
        five seeds, with a drift marker at t = {driftStep}. H3 asks whether GNN models keep a higher illicit F1 than
        tree models after the drift.
      </PageIntro>
      <SnapshotNotice>Stored graph benchmarks and example graph predate milestones M01-M40. These historical synthetic public snapshots have not been rerun to produce new JSON; they are not the separate completed corrected real M280 results.</SnapshotNotice>

      <CorrectedGraphEvidence/>
      <PairedPolicyWorkbench/>

      {error ? <ErrorPanel message={error} onRetry={retry} hint="Run scripts/export_web_data.py after scripts/run_btcx.py." /> : null}

      {loading && !metrics ? (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            {Array.from({ length: 5 }).map((_, i) => (
              <div key={i} className="h-[78px] rounded-lg border border-white/[0.07] bg-ink-900/60 p-4">
                <LoadingBlock lines={2} />
              </div>
            ))}
          </div>
          <Panel title="Leaderboard">
            <LoadingBlock height={240} />
          </Panel>
        </div>
      ) : null}

      {metrics ? (
        <div className="space-y-4">
          {/* protocol strip */}
          <div className="grid grid-cols-2 gap-3 rounded-xl border border-white/[0.07] bg-ink-850/70 px-4 py-3 text-[11px] sm:grid-cols-3 lg:grid-cols-5">
            <div>
              <div className="text-[10px] uppercase tracking-[0.12em] text-faint">Train steps</div>
              <div className="num mt-0.5 text-mist">
                t = {trainSteps[0]} – {trainSteps[1]}
              </div>
            </div>
            <div>
              <div className="text-[10px] uppercase tracking-[0.12em] text-faint">Test steps</div>
              <div className="num mt-0.5 text-mist">
                t = {testSteps[0]} – {testSteps[1]}
              </div>
            </div>
            <div>
              <div className="text-[10px] uppercase tracking-[0.12em] text-faint">Drift marker</div>
              <div className="num mt-0.5 text-red-300">t = {driftStep}</div>
            </div>
            <div>
              <div className="text-[10px] uppercase tracking-[0.12em] text-faint">Seeds</div>
              <div className="num mt-0.5 text-mist">{seeds.length ? seeds.join(", ") : "0–4"}</div>
            </div>
            <div>
              <div className="text-[10px] uppercase tracking-[0.12em] text-faint">Primary metric</div>
              <div className="num mt-0.5 text-mist">illicit F1 @ {fmtNum(metrics.threshold ?? 0.5, 2)}</div>
            </div>
          </div>

          {/* graph summary tiles */}
          {metrics.graph ? (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {(() => {
                const g = metrics.graph as Record<string, unknown>;
                const pick = (...keys: string[]): number | undefined => {
                  for (const k of keys) {
                    const v = g[k];
                    if (typeof v === "number") return v;
                  }
                  return undefined;
                };
                return (
                  <>
                    <StatTile label="Nodes" value={fmtNum(pick("n_nodes", "nodes"), 0)} hint="synthetic Elliptic-like graph" />
                    <StatTile label="Edges" value={fmtNum(pick("n_edges", "edges"), 0)} hint="directed payment edges" />
                    <StatTile label="Steps" value={fmtNum(pick("n_steps", "steps"), 0)} hint={`drift at t = ${driftStep}`} />
                    <StatTile
                      label="Illicit share"
                      value={
                        pick("illicit_share") !== undefined
                          ? `${(Number(pick("illicit_share")) * 100).toFixed(1)}%`
                          : pick("n_illicit") !== undefined && pick("n_nodes")
                            ? `${((Number(pick("n_illicit")) / Number(pick("n_nodes"))) * 100).toFixed(1)}%`
                            : "—"
                      }
                      tone="teal"
                      hint={`${fmtNum(pick("n_illicit"), 0)} illicit · ${fmtNum(pick("n_licit", "n_licits"), 0)} licit`}
                    />
                  </>
                );
              })()}
            </div>
          ) : null}

          <div className="grid gap-4 xl:grid-cols-3">
            {/* leaderboard */}
            <Panel
              title="Historical synthetic leaderboard"
              subtitle="Mean ± std over seeds · test period t 35–49"
              className="xl:col-span-2"
              right={<Badge tone="muted">{metrics.leaderboard.length} models</Badge>}
              bodyClassName="p-0 sm:p-0"
            >
              <div className="overflow-x-auto" role="region" aria-label="Historical synthetic leaderboard" tabIndex={0}>
                <table className="data">
                  <thead>
                    <tr>
                      <th className="w-9">#</th>
                      <th>Model</th>
                      <th className="num">Illicit F1</th>
                      <th className="num">PR-AUC</th>
                      <th className="num">Recall @ top-k</th>
                      <th className="num">F1 pre-drift</th>
                      <th className="num">F1 post-drift</th>
                    </tr>
                  </thead>
                  <tbody>
                    {metrics.leaderboard.map((row: LeaderboardRow) => (
                      <tr key={row.model} className={row.rank === 1 ? "bg-money/[0.06]" : ""}>
                        <td className="num text-faint">{row.rank}</td>
                        <td>
                          <span className={row.rank === 1 ? "font-medium text-money" : ""}>{row.model}</span>
                          <span className="ml-2 rounded border border-white/10 px-1.5 py-0.5 text-[9px] uppercase tracking-[0.1em] text-faint">
                            {FAMILY_LABELS[row.family] || row.family}
                          </span>
                        </td>
                        <td className="num">
                          {fmtNum(row.f1_illicit, 3)}
                          <span className="text-faint"> ± {fmtNum(row.f1_illicit_std, 3)}</span>
                        </td>
                        <td className="num">
                          {fmtNum(row.pr_auc_illicit, 3)}
                          <span className="text-faint"> ± {fmtNum(row.pr_auc_illicit_std, 3)}</span>
                        </td>
                        <td className="num">
                          {fmtNum(row.recall_at_top_k, 3)}
                          <span className="text-faint"> ± {fmtNum(row.recall_at_top_k_std, 3)}</span>
                        </td>
                        <td className="num">{fmtNum(row.f1_pre_drift, 3)}</td>
                        <td className="num">
                          {fmtNum(row.f1_post_drift, 3)}
                          <span className="text-faint"> ± {fmtNum(row.f1_post_drift_std, 3)}</span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Panel>

            {/* H3 card */}
            <Panel
              title="Historical synthetic H3 · Post-drift degradation"
              right={<Badge tone={typeof h3?.rejected !== "boolean" ? "muted" : h3.rejected ? "red" : "teal"}>{typeof h3?.rejected !== "boolean" ? "not run" : h3.rejected ? "rejected" : "not rejected"}</Badge>}
            >
              <p className="text-[13px] leading-relaxed text-mist">
                {typeof h3?.rejected !== "boolean" ? "No H3 decision was supplied."
                  : h3.rejected ? "Historical synthetic H3 rejected: GNN models keep a significantly higher illicit F1 than tree models after the drift (gap CI above 0)."
                  : "Historical synthetic H3 not rejected: the post-drift GNN − tree illicit F1 gap is not significantly above zero."}
              </p>
              {h3 ? (
                <div className="mt-3 space-y-2.5 text-[12px] text-muted">
                  <div className="flex items-center justify-between gap-2">
                    <span>Post-drift F1 gap (GNN − tree)</span>
                    <span className="num text-mist">
                      {fmtNum(h3.post_drift.gap_mean, 3)} [{fmtNum(h3.post_drift.ci_low, 3)}, {fmtNum(h3.post_drift.ci_high, 3)}]
                    </span>
                  </div>
                  <div className="flex items-center justify-between gap-2">
                    <span>Pooled gap</span>
                    <span className="num text-mist">
                      {fmtNum(h3.pooled.gap_mean, 3)} [{fmtNum(h3.pooled.ci_low, 3)}, {fmtNum(h3.pooled.ci_high, 3)}]
                    </span>
                  </div>
                  <div className="flex items-center justify-between gap-2">
                    <span>Seeds / bootstrap</span>
                    <span className="num text-mist">{h3.post_drift.n_seeds}</span>
                  </div>
                  <div className="flex items-center justify-between gap-2">
                    <span>Decision window</span>
                    <span className="num text-mist">{h3.decision_window || `t ${testSteps[0]}–${testSteps[1]}, post-drift ≥ ${driftStep}`}</span>
                  </div>
                </div>
              ) : null}
              <p className="mt-3 border-t border-white/[0.06] pt-2.5 text-[10px] leading-relaxed text-faint">
                {h3?.rule ||
                  "Rule: H3 rejected if the 95% CI of the mean GNN − tree illicit F1 gap (paired by seed) is above 0 in the post-drift window."}
              </p>
            </Panel>
          </div>

          {/* per-step chart */}
          <Panel
            title="Per-step performance (test steps)"
            subtitle={`Mean over seeds · drift marker at t = ${driftStep} · shaded band = post-drift window`}
            right={
              <>
                <Pill active={stepMetric === "f1"} onClick={() => setStepMetric("f1")}>
                  Illicit F1
                </Pill>
                <Pill active={stepMetric === "pr"} onClick={() => setStepMetric("pr")}>
                  PR-AUC
                </Pill>
              </>
            }
          >
            {stepOption ? <EChart label={`Line chart of ${stepMetric === "f1" ? "illicit F1" : "PR-AUC"} per time step, drift at step ${driftStep}`} option={stepOption as EChartsCoreOption} height={310} /> : null}
          </Panel>

          {/* graph explorer */}
          <Panel
            title="Example graph explorer"
            subtitle={
              graphData?.meta?.note ||
              "Licence-safe synthetic example graph (a 320-node subgraph of the synthetic graph). Contains no Elliptic rows."
            }
            right={
              <>
                {LABEL_FILTERS.map((f) => (
                  <Pill
                    key={f.id}
                    active={filter === f.id}
                    onClick={() => {
                      setFilter(f.id);
                      setSelected(null);
                    }}
                  >
                    {f.label}
                  </Pill>
                ))}
              </>
            }
          >
            <div className="grid gap-4 lg:grid-cols-12">
              <div className="lg:col-span-8">
                <div className="h-[430px] overflow-hidden rounded-lg border border-white/[0.07] sm:h-[520px]">
                  {graphData ? (
                    <GraphView data={graphData} filter={filter} selected={selected} onSelect={setSelected} />
                  ) : (
                    <LoadingBlock height={480} />
                  )}
                </div>
                <p className="mt-2 text-[10px] text-faint">
                  Scroll to zoom · drag to pan · click a node to see its neighbours. Red = illicit, teal = licit, grey =
                  unknown. Synthetic example only.
                </p>
              </div>
              <div className="space-y-3 lg:col-span-4">
                <div className="rounded-lg border border-white/[0.07] bg-ink-900/60 p-3.5">
                  <Select
                    label="Inspect node (keyboard and mouse)"
                    value={selected ?? ""}
                    onChange={(value) => setSelected(value || null)}
                    options={[{ value: "", label: "No node selected" }, ...visibleNodes.map((node) => ({
                      value: String(node.key), label: `#${node.key} · ${node.label} · t=${node.step}`,
                    }))]}
                    hint={`${visibleNodes.length} matching synthetic nodes; selection synchronises with the graph.`}
                  />
                  <div aria-live="polite" className="mt-3 text-[10px] uppercase tracking-[0.12em] text-faint">Selected node</div>
                  {selectedNode ? (
                    <>
                      <div className="num mt-1.5 text-lg font-semibold text-money">#{selectedNode.key}</div>
                      <div className="mt-2 flex flex-wrap items-center gap-2">
                        <span
                          className={`inline-flex rounded-full border px-2 py-0.5 text-[10px] uppercase tracking-[0.1em] ${
                            LABEL_TONE[selectedNode.label] || LABEL_TONE.unknown
                          }`}
                        >
                          {selectedNode.label}
                        </span>
                      </div>
                      <dl className="mt-3 grid grid-cols-2 gap-2 text-[12px]">
                        <dt className="text-muted">Time step</dt>
                        <dd className="num text-right text-mist">t = {selectedNode.step}</dd>
                        <dt className="text-muted">Degree</dt>
                        <dd className="num text-right text-mist">{selectedNode.degree}</dd>
                        <dt className="text-muted">Label source</dt>
                        <dd className="text-right text-mist">synthetic</dd>
                      </dl>
                    </>
                  ) : (
                    <p className="mt-1.5 text-[12px] leading-relaxed text-muted">
                      Click any node in the graph to inspect its label, time step and degree. The full graph and its 23
                      features are in the Method &amp; data register.
                    </p>
                  )}
                </div>
                <div className="rounded-lg border border-white/[0.07] bg-ink-900/60 p-3.5 text-[12px] text-muted">
                  <div className="text-[10px] uppercase tracking-[0.12em] text-faint">Legend</div>
                  <div className="mt-2 space-y-1.5">
                    <div className="flex items-center gap-2">
                      <span className="inline-block h-2.5 w-2.5 rounded-full bg-alert" /> Illicit
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="inline-block h-2.5 w-2.5 rounded-full bg-risk" /> Licit
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="inline-block h-2.5 w-2.5 rounded-full bg-slate-500" /> Unknown
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="inline-block h-2.5 w-2.5 rounded-full bg-money" /> Selected
                    </div>
                  </div>
                  <p className="mt-3 border-t border-white/[0.06] pt-2.5 text-[10px] leading-relaxed text-faint">
                    The public demo never uploads or publishes raw graph rows. Only this synthetic sample and aggregate
                    metrics are shipped.
                  </p>
                </div>
              </div>
            </div>
          </Panel>

          <p className="text-[10px] leading-relaxed text-faint">{metrics.data_note}</p>
        </div>
      ) : null}
    </main>
  );
}
