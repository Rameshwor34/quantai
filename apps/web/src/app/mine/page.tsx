"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import type { EChartsCoreOption } from "echarts/core";
import EChart from "@/components/EChart";
import MineScenarioComparison from "@/components/MineScenarioComparison";
import {
  Badge,
  Button,
  ErrorPanel,
  LoadingBlock,
  PageIntro,
  Panel,
  StatTile,
  SnapshotNotice,
} from "@/components/Ui";
import { dataUrl, fetchJson } from "@/lib/data";
import type { ReadingsData } from "@/lib/data";
import { COLORS, PALETTE, TOOLTIP, axisLabel, baseGrid, baseLegend, yValue } from "@/lib/charts";
import { fmtNum, fmtPct, fmtProbability, fmtSigned, fmtUsd } from "@/lib/format";
import {
  DEFAULTS,
  RIGS,
  getRig,
  halvingScenario,
  kwhPerThsDay,
  minerMargin,
  revenuePerThsDay,
  simulate,
} from "@/lib/mine";

const RIG_IDS = ["s19j_pro", "s21_pro", "s21_xp"];
const RIG_SHORT: Record<string, string> = {
  s19j_pro: "S19j Pro",
  s21_pro: "S21 Pro",
  s21_xp: "S21 XP",
};
const RIG_COLORS: Record<string, string> = {
  s19j_pro: COLORS.muted,
  s21_pro: COLORS.teal,
  s21_xp: COLORS.amber,
};

function Slider({
  label,
  value,
  min,
  max,
  step,
  display,
  onChange,
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  display: string;
  onChange: (v: number) => void;
}) {
  return (
    <label className="block">
      <div className="mb-1.5 flex items-center justify-between">
        <span className="text-[10px] font-medium uppercase tracking-[0.14em] text-muted">{label}</span>
        <span className="num text-[12px] text-money">{display}</span>
      </div>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full"
      />
      <div className="num mt-1 flex justify-between text-[9px] text-faint">
        <span>{min.toLocaleString("en-US")}</span>
        <span>{max.toLocaleString("en-US")}</span>
      </div>
    </label>
  );
}

export default function MinePage() {
  const [readings, setReadings] = useState<ReadingsData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [rigId, setRigId] = useState("s21_pro");
  const [price, setPrice] = useState(DEFAULTS.price);
  const [difficultyT, setDifficultyT] = useState(134.68);
  const [tariff, setTariff] = useState(DEFAULTS.tariff);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    setError(null);
    fetchJson<ReadingsData>(dataUrl("readings.json"))
      .then((r) => {
        if (!alive) return;
        setReadings(r);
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
  const reset = () => {
    setPrice(DEFAULTS.price);
    setDifficultyT(134.68);
    setTariff(DEFAULTS.tariff);
  };

  const rig = getRig(rigId);
  const difficulty = difficultyT * 1e12;

  const margin = useMemo(() => minerMargin(price, difficulty, tariff, rig), [price, difficulty, tariff, rig]);
  const halving = useMemo(() => halvingScenario(price, difficulty, tariff, rig), [price, difficulty, tariff, rig]);
  const sim = useMemo(
    () => simulate(price, difficulty, tariff, rig, { nPaths: 1200, horizonMonths: DEFAULTS.horizonMonths, seed: 42 }),
    [price, difficulty, tariff, rig],
  );

  const tariffCurve = useMemo(() => {
    const ts = Array.from({ length: 27 }, (_, i) => Number((0.02 + i * 0.005).toFixed(3)));
    return {
      ts,
      series: RIGS.map((r) => ({
        rig: r,
        values: ts.map((t) => Number(minerMargin(price, difficulty, t, r).marginUsdDay.toFixed(2))),
      })),
    };
  }, [price, difficulty]);

  const marginOption = useMemo(
    () => ({
      animation: false,
      grid: baseGrid({ top: 36, bottom: 34, left: 58, right: 20 }),
      legend: baseLegend({ data: RIGS.map((r) => r.name) }),
      tooltip: {
        trigger: "axis",
        ...TOOLTIP,
        valueFormatter: (v: number) => (v === null || v === undefined ? "—" : fmtUsd(Number(v), 1)),
      },
      xAxis: yValue({
        type: "value",
        min: 0.02,
        max: 0.15,
        name: "$/kWh",
        nameLocation: "middle",
        nameGap: 22,
        nameTextStyle: { color: COLORS.muted, fontSize: 10 },
        axisLabel: axisLabel({ formatter: (v: number) => `$${v.toFixed(2)}` }),
      }),
      yAxis: yValue({
        axisLabel: axisLabel({ formatter: (v: number) => `$${Math.round(v)}` }),
      }),
      series: tariffCurve.series.map((s) => ({
        name: s.rig.name,
        type: "line",
        data: s.values.map((value,i)=>[tariffCurve.ts[i],value]),
        showSymbol: false,
        smooth: false,
        lineStyle: {
          color: RIG_COLORS[s.rig.id] || COLORS.muted,
          width: s.rig.id === rigId ? 2.6 : 1.3,
          opacity: s.rig.id === rigId ? 1 : 0.55,
        },
        itemStyle: { color: RIG_COLORS[s.rig.id] || COLORS.muted },
        ...(s.rig.id === rigId
          ? {
              markLine: {
                silent: true,
                symbol: "none",
                lineStyle: { color: COLORS.amber, type: "dashed", width: 1 },
                label: { formatter: `tariff $${tariff.toFixed(3)}`, color: COLORS.amberSoft, fontSize: 10, position: "insideEndTop" },
                data: [{ xAxis: tariff }, { yAxis: 0, lineStyle: { color: COLORS.red, type: "dotted", width: 1 }, label: { formatter: "break-even", color: "#fca5a5", fontSize: 9, position: "insideStartTop" } }],
              },
            }
          : {}),
      })),
    }),
    [tariffCurve, rigId, tariff],
  );

  const fanOption = useMemo(() => {
    const labels = sim.months.map((m) => `M${m}`);
    const p10 = sim.p10.map((v) => Number(v.toFixed(2)));
    const p50 = sim.p50.map((v) => Number(v.toFixed(2)));
    const p90 = sim.p90.map((v) => Number(v.toFixed(2)));
    const band = p90.map((v, i) => Number((v - p10[i]).toFixed(2)));
    const hIdx = `M${DEFAULTS.halvingMonth}`;
    return {
      animation: false,
      grid: baseGrid({ top: 36, bottom: 32, left: 62, right: 20 }),
      legend: baseLegend({ data: ["Median (p50)", "p10 – p90 band"] }),
      tooltip: {
        trigger: "axis",
        ...TOOLTIP,
        formatter: (params: { dataIndex?: number }[]) => {
          const i = params?.[0]?.dataIndex ?? 0;
          return `Month ${i + 1}<br/>p90 ${fmtUsd(sim.p90[i], 1)}<br/>p50 ${fmtUsd(sim.p50[i], 1)}<br/>p10 ${fmtUsd(sim.p10[i], 1)}`;
        },
      },
      xAxis: {
        type: "category",
        data: labels,
        boundaryGap: false,
        axisLine: { lineStyle: { color: COLORS.axis } },
        axisTick: { show: false },
        axisLabel: axisLabel({ interval: 1 }),
      },
      yAxis: yValue({ axisLabel: axisLabel({ formatter: (v: number) => `$${Math.round(v)}` }) }),
      series: [
        {
          name: "_p10",
          type: "line",
          stack: "fan",
          data: p10,
          symbol: "none",
          silent: true,
          lineStyle: { opacity: 0 },
          areaStyle: { opacity: 0 },
          tooltip: { show: false },
        },
        {
          name: "p10 – p90 band",
          type: "line",
          stack: "fan",
          data: band,
          symbol: "none",
          silent: true,
          lineStyle: { opacity: 0 },
          areaStyle: { color: "rgba(45,212,191,0.13)" },
          itemStyle: { color: COLORS.teal },
        },
        {
          name: "p10",
          type: "line",
          data: p10,
          symbol: "none",
          lineStyle: { color: "rgba(45,212,191,0.55)", width: 1, type: "dashed" },
          itemStyle: { color: COLORS.teal },
        },
        {
          name: "p90",
          type: "line",
          data: p90,
          symbol: "none",
          lineStyle: { color: "rgba(45,212,191,0.55)", width: 1, type: "dashed" },
          itemStyle: { color: COLORS.teal },
        },
        {
          name: "Median (p50)",
          type: "line",
          data: p50,
          symbol: "none",
          lineStyle: { color: COLORS.amber, width: 2.2 },
          itemStyle: { color: COLORS.amber },
          markLine: {
            silent: true,
            symbol: "none",
            data: [
              {
                yAxis: 0,
                lineStyle: { color: COLORS.red, type: "dotted", width: 1 },
                label: { formatter: "zero", color: "#fca5a5", fontSize: 9, position: "insideStartTop" },
              },
              {
                xAxis: hIdx,
                lineStyle: { color: COLORS.amber, type: "dashed", width: 1 },
                label: { formatter: `halving (M${DEFAULTS.halvingMonth})`, color: COLORS.amberSoft, fontSize: 9, position: "insideEndTop" },
              },
            ],
          },
        },
      ],
    };
  }, [sim]);

  const halvingOption = useMemo(
    () => ({
      animation: false,
      grid: baseGrid({ top: 22, bottom: 28, left: 58, right: 18 }),
      tooltip: { trigger: "axis", ...TOOLTIP, valueFormatter: (v: number) => fmtUsd(Number(v), 1) },
      xAxis: {
        type: "category",
        data: ["Before halving", "After halving"],
        axisLine: { lineStyle: { color: COLORS.axis } },
        axisTick: { show: false },
        axisLabel: axisLabel({ fontSize: 10 }),
      },
      yAxis: yValue({ axisLabel: axisLabel({ formatter: (v: number) => `$${Math.round(v)}` }) }),
      series: [
        {
          name: "Margin / day",
          type: "bar",
          barWidth: "38%",
          data: [
            { value: Number(halving.before.toFixed(2)), itemStyle: { color: COLORS.amber, borderRadius: [3, 3, 0, 0] } },
            { value: Number(halving.after.toFixed(2)), itemStyle: { color: halving.after < 0 ? COLORS.red : COLORS.teal, borderRadius: [3, 3, 0, 0] } },
          ],
          label: {
            show: true,
            position: "top",
            color: COLORS.textBright,
            fontSize: 10,
            formatter: (p: { value?: number }) => (p.value === undefined ? "" : fmtUsd(Number(p.value), 1)),
          },
        },
      ],
    }),
    [halving],
  );

  const lossOption = useMemo(() => {
    const grid = readings?.readings_ab?.tariff_grid;
    if (!grid) return null;
    return {
      animation: false,
      grid: baseGrid({ top: 36, bottom: 34, left: 52, right: 20 }),
      legend: baseLegend({ data: RIG_IDS.map((r) => RIG_SHORT[r]) }),
      tooltip: { trigger: "axis", ...TOOLTIP, valueFormatter: (v: number) => fmtPct(Number(v), 0) },
      xAxis: yValue({
        type: "value",
        min: 0.02,
        max: 0.14,
        name: "$/kWh",
        nameLocation: "middle",
        nameGap: 22,
        nameTextStyle: { color: COLORS.muted, fontSize: 10 },
        axisLabel: axisLabel({ formatter: (v: number) => `$${v.toFixed(2)}` }),
      }),
      yAxis: yValue({
        min: 0,
        max: 1,
        axisLabel: axisLabel({ formatter: (v: number) => `${Math.round(v * 100)}%` }),
      }),
      series: RIG_IDS.map((r) => ({
        name: RIG_SHORT[r],
        type: "line",
        data: (grid.by_rig[r] || []).map((row) => [row.tariff, Number(row.loss_probability.toFixed(4))]),
        showSymbol: false,
        lineStyle: { color: RIG_COLORS[r], width: r === rigId ? 2.4 : 1.4, opacity: r === rigId ? 1 : 0.6 },
        itemStyle: { color: RIG_COLORS[r] },
      })),
    };
  }, [readings, rigId]);

  const ab = readings?.readings_ab;
  const rc = readings?.reading_c;
  const rd = readings?.reading_d;
  const h4 = readings?.h4;
  const kwhThs = kwhPerThsDay(rig.efficiency_j_th);

  const slice: [number, number] = [0.015, 0.09];
  const slicePos = ((Math.min(Math.max(tariff, slice[0]), slice[1]) - slice[0]) / (slice[1] - slice[0])) * 100;
  void slicePos;

  return (
    <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
      <PageIntro
        eyebrow="04 · MineAI Desk"
        title="MineAI Desk"
        right={
          <>
            <Badge tone="amber">simulation only</Badge>
            <Badge tone="muted">no mining code</Badge>
          </>
        }
      >
        Pick a rig and move price, difficulty and electricity tariff. The desk shows miner margin per day, the
        break-even tariff and a 24-month Monte Carlo fan chart with the halving at month {DEFAULTS.halvingMonth}.
      </PageIntro>
      <SnapshotNotice>Stored mining readings and H4 results predate milestones M01-M40 and have not been rerun using corrected research code. Interactive browser scenarios remain hypothetical calculations, not live forecasts.</SnapshotNotice>

      <p className="mb-4 text-xs"><a href="#mine-scenario-comparison" className="text-money underline">Compare operating costs and common-seed scenarios</a></p>
      {error ? <ErrorPanel message={error} onRetry={retry} hint="Run scripts/run_mine.py and scripts/export_web_data.py." /> : null}

      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-12">
        {/* controls */}
        <aside className="lg:col-span-3">
          <div className="space-y-4 lg:sticky lg:top-20">
            <Panel title="Rig & assumptions" subtitle="Deterministic margin plus seeded Monte Carlo in your browser.">
              <div className="space-y-4">
                <div>
                  <span className="mb-1.5 block text-[10px] font-medium uppercase tracking-[0.14em] text-muted">Rig</span>
                  <div className="grid grid-cols-3 gap-1.5">
                    {RIGS.map((r) => (
                      <button
                        key={r.id}
                        type="button"
                        onClick={() => setRigId(r.id)}
                        className={`rounded-md border px-2 py-2 text-[11px] font-medium transition ${
                          r.id === rigId
                            ? "border-money/60 bg-money/15 text-money"
                            : "border-white/10 bg-white/[0.02] text-muted hover:border-white/20 hover:text-mist"
                        }`}
                      >
                        {RIG_SHORT[r.id]}
                      </button>
                    ))}
                  </div>
                  <div className="num mt-2 flex justify-between text-[10px] text-faint">
                    <span>{rig.hashrate_ths} TH/s</span>
                    <span>{rig.efficiency_j_th} J/TH</span>
                  </div>
                </div>

                <Slider
                  label="BTC price"
                  value={price}
                  min={20000}
                  max={150000}
                  step={500}
                  display={`$${price.toLocaleString("en-US")}`}
                  onChange={setPrice}
                />
                <Slider
                  label="Network difficulty"
                  value={difficultyT}
                  min={60}
                  max={250}
                  step={0.01}
                  display={`${difficultyT.toFixed(2)} T`}
                  onChange={setDifficultyT}
                />
                <Slider
                  label="Electricity tariff"
                  value={tariff}
                  min={0.02}
                  max={0.15}
                  step={0.005}
                  display={`$${tariff.toFixed(3)} / kWh`}
                  onChange={setTariff}
                />
                <Button variant="ghost" onClick={reset} className="w-full">
                  Reset to guide base case
                </Button>
                <p className="text-[10px] leading-relaxed text-faint">
                  Base case: $47,400 · 134.68 T · $0.060/kWh, block subsidy {DEFAULTS.subsidy} BTC, fees{" "}
                  {fmtPct(DEFAULTS.feeShare, 1)} of subsidy, pool fee {fmtPct(DEFAULTS.poolFee, 0)}.
                </p>
              </div>
            </Panel>
          </div>
        </aside>

        {/* results */}
        <div className="min-w-0 space-y-4 lg:col-span-9">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <StatTile
              label="Margin / day"
              value={fmtUsd(margin.marginUsdDay, 2)}
              tone={margin.marginUsdDay > 0 ? "amber" : "red"}
              hint={`${fmtSigned(margin.marginPerThsDay, 4)} $/TH/s/day · ${margin.profitable ? "profitable" : "loss-making"}`}
            />
            <StatTile
              label="Break-even tariff"
              value={`$${fmtNum(margin.breakevenTariff, 4)}`}
              tone={tariff <= margin.breakevenTariff ? "teal" : "red"}
              hint={`per kWh · current tariff $${tariff.toFixed(3)} · before hardware & cooling`}
            />
            <StatTile
              label="Revenue / TH/s / day"
              value={`$${fmtNum(margin.revenuePerThsDay, 4)}`}
              tone="teal"
              hint={`${fmtUsd(margin.revenueUsdDay, 2)} / day for ${rig.hashrate_ths} TH/s`}
            />
            <StatTile
              label="Negative-margin path-months"
              value={fmtPct(sim.lossProbability, 1)}
              tone={sim.lossProbability > 0.2 ? "red" : "teal"}
              hint={`paths with any loss ${fmtPct(sim.probAnyMonthLoss,1)} · final month ${fmtPct(sim.probLossFinalMonth, 1)} · 1,200 paths`}
            />
          </div>

          <div className="grid grid-cols-2 gap-3 rounded-xl border border-white/[0.07] bg-ink-850/60 px-4 py-3 text-[11px] sm:grid-cols-3 lg:grid-cols-6">
            <div>
              <div className="text-[10px] uppercase tracking-[0.12em] text-faint">Hashrate</div>
              <div className="num mt-0.5 text-mist">{rig.hashrate_ths} TH/s</div>
            </div>
            <div>
              <div className="text-[10px] uppercase tracking-[0.12em] text-faint">Efficiency</div>
              <div className="num mt-0.5 text-mist">{rig.efficiency_j_th} J/TH</div>
            </div>
            <div>
              <div className="text-[10px] uppercase tracking-[0.12em] text-faint">Energy / day</div>
              <div className="num mt-0.5 text-mist">{fmtNum(margin.kwhDay, 2)} kWh</div>
            </div>
            <div>
              <div className="text-[10px] uppercase tracking-[0.12em] text-faint">Power cost / day</div>
              <div className="num mt-0.5 text-mist">{fmtUsd(margin.powerCostUsdDay, 2)}</div>
            </div>
            <div>
              <div className="text-[10px] uppercase tracking-[0.12em] text-faint">kWh / TH/s / day</div>
              <div className="num mt-0.5 text-mist">{fmtNum(kwhThs, 4)}</div>
            </div>
            <div>
              <div className="text-[10px] uppercase tracking-[0.12em] text-faint">Subsidy</div>
              <div className="num mt-0.5 text-mist">{DEFAULTS.subsidy} BTC</div>
            </div>
          </div>

          <Panel
            title="Margin per day vs electricity tariff"
            subtitle={`${rig.name} highlighted · current price $${price.toLocaleString("en-US")} and difficulty ${difficultyT.toFixed(2)} T`}
          >
            <EChart label="Line chart of miner margin per day against electricity tariff" option={marginOption as EChartsCoreOption} height={280} />
          </Panel>

          <Panel
            title="24-month margin fan chart"
            subtitle={`${rig.name} · Monte Carlo 1,200 paths · seed 42 · monthly lognormal BTC price (55% vol), difficulty +1%/mo + 0.35 × price return + N(0, 3%), halving at month ${DEFAULTS.halvingMonth} (subsidy halves, −10% difficulty)`}
            right={<Badge tone={sim.lossProbability > 0.2 ? "red" : "teal"}>negative path-months {fmtPct(sim.lossProbability, 1)}</Badge>}
          >
            <EChart label="Fan chart of simulated miner margin over 24 months" option={fanOption as EChartsCoreOption} height={300} />
            <p className="mt-2 text-[10px] text-faint">
              Fresh browser calculations use the lagged-difficulty-v2 recurrence, including an exact fractional difficulty reduction, with a browser-specific seeded PRNG. All values are simulated. This is a scenario tool, not a forecast. Research and education only. Not financial
              advice. No live trading or mining.
            </p>
          </Panel>

          <div className="grid gap-4 xl:grid-cols-2">
            <Panel title="Halving scenario — margin per day" subtitle={`Immediate effect at constant price and tariff: subsidy halved, difficulty −10%.`}>
              <EChart label="Bar chart of margin per day before and after the halving" option={halvingOption as EChartsCoreOption} height={220} />
              <div className="mt-2 grid grid-cols-2 gap-2 text-[11px] text-muted">
                <div className="flex justify-between rounded border border-white/[0.06] bg-ink-900/50 px-2.5 py-1.5">
                  <span>Change in margin / day</span>
                  <span className={`num ${halving.change < 0 ? "text-red-300" : "text-risk"}`}>{fmtUsd(halving.change, 2)}</span>
                </div>
                <div className="flex justify-between rounded border border-white/[0.06] bg-ink-900/50 px-2.5 py-1.5">
                  <span>Break-even tariff after</span>
                  <span className="num text-mist">${fmtNum(halving.breakevenAfter, 4)}</span>
                </div>
              </div>
            </Panel>

            <Panel
              title="Loss probability vs tariff (reading B)"
              subtitle="Precomputed at the guide base case ($47.4k, 134.68 T) · 1,000 paths per point · 24 months"
            >
              {lossOption ? <EChart label="Line chart of loss probability against electricity tariff" option={lossOption as EChartsCoreOption} height={220} /> : <LoadingBlock height={200} />}
            </Panel>
          </div>

          <Panel
            title="Readings A–B — precomputed base case"
            subtitle="scripts/run_mine.py · 2,000 paths · seed 42 · horizon 24 months"
          >
            {loading && !ab ? (
              <LoadingBlock lines={4} />
            ) : ab ? (
              <>
                <p className="text-[13px] leading-relaxed text-mist">{ab.reading_text}</p>
                <div className="mt-3 overflow-x-auto" role="region" aria-label="Precomputed mining base-case readings" tabIndex={0}>
                  <table className="data">
                    <thead>
                      <tr>
                        <th>Rig</th>
                        <th className="num">TH/s</th>
                        <th className="num">Margin / day</th>
                        <th className="num">Break-even $/kWh</th>
                        <th className="num">Loss probability</th>
                        <th className="num">Loss in final month</th>
                        <th className="num">p10 end</th>
                        <th className="num">p50 end</th>
                        <th className="num">p90 end</th>
                      </tr>
                    </thead>
                    <tbody>
                      {RIG_IDS.map((rid) => {
                        const base = ab.simulation_base?.[rid];
                        if (!base) return null;
                        const q = base.quantiles;
                        return (
                          <tr key={rid} className={rid === rigId ? "bg-money/[0.06]" : ""}>
                            <td>{RIG_SHORT[rid]}</td>
                            <td className="num">{fmtNum(base.margin.rig.hashrate_ths, 0)}</td>
                            <td className={`num ${base.margin.margin_usd_day < 0 ? "text-red-300" : ""}`}>
                              {fmtUsd(base.margin.margin_usd_day, 2)}
                            </td>
                            <td className="num">${fmtNum(base.breakeven, 4)}</td>
                            <td className="num">{fmtPct(base.loss_probability, 1)}</td>
                            <td className="num">{fmtPct(base.prob_loss_final_month, 1)}</td>
                            <td className="num">{fmtUsd(q.p10[q.p10.length - 1], 1)}</td>
                            <td className="num">{fmtUsd(q.p50[q.p50.length - 1], 1)}</td>
                            <td className="num">{fmtUsd(q.p90[q.p90.length - 1], 1)}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
                <div className="mt-3 grid gap-2 text-[11px] text-muted sm:grid-cols-2">
                  <div className="rounded border border-white/[0.06] bg-ink-900/50 px-3 py-2">
                    <span className="text-faint">S19j Pro / S21 Pro / S21 XP break-even:</span>{" "}
                    <span className="num text-mist">
                      ${fmtNum(ab.breakeven.s19j_pro, 4)} · ${fmtNum(ab.breakeven.s21_pro, 4)} · ${fmtNum(ab.breakeven.s21_xp, 4)}
                    </span>{" "}
                    per kWh
                  </div>
                  <div className="rounded border border-white/[0.06] bg-ink-900/50 px-3 py-2">
                    <span className="text-faint">Revenue per TH/s per day:</span>{" "}
                    <span className="num text-mist">${fmtNum(ab.revenue_per_ths_day, 5)}</span>
                  </div>
                </div>
                <p className="mt-3 text-[10px] leading-relaxed text-faint">
                  Assumptions: lognormal price with 55% annual volatility and zero drift, difficulty change = 1% + 0.35 ×
                  previous price return + N(0, 3%), fees 1.1% of subsidy, pool fee 1%, halving at month 16 with a −10%
                  difficulty drop. Excludes hardware, cooling, labour and network latency. Simulated numbers, not forecasts.
                </p>
              </>
            ) : (
              <p className="text-xs text-muted">Readings not available.</p>
            )}
          </Panel>

          <div className="grid gap-4 xl:grid-cols-3">
            <Panel title="Reading C — luck of many tries" right={rc ? <Badge tone="amber">analytical</Badge> : null}>
              {rc ? (
                <>
                  <div className="num text-2xl font-semibold text-money">{fmtNum(Number(rc.analytical_expected_max_sharpe), 2)}</div>
                  <p className="mt-1 text-[11px] text-muted">
                    expected best annualised Sharpe from {String(rc.n_strategies)} zero-skill strategies over {String(rc.T_days)} days
                  </p>
                  <div className="mt-3 space-y-1.5 text-[11px] text-muted">
                    <div className="flex justify-between">
                      <span>Monte Carlo mean (500 reps)</span>
                      <span className="num text-mist">{fmtNum(Number(rc.mc_mean_max_sharpe), 2)}</span>
                    </div>
                    <div className="flex justify-between">
                      <span>5% – 95% range</span>
                      <span className="num text-mist">
                        {fmtNum(Number(rc.mc_p05), 2)} – {fmtNum(Number(rc.mc_p95), 2)}
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span>Reps with best Sharpe ≥ 1.0</span>
                      <span className="num text-mist">{fmtPct(Number(rc.share_reps_max_above_1), 0)}</span>
                    </div>
                  </div>
                </>
              ) : (
                <LoadingBlock lines={3} />
              )}
            </Panel>

            <Panel title="Reading D — noise with overlapping labels" right={rd ? <Badge tone="red">random walk</Badge> : null}>
              {rd ? (
                <>
                  <div className="space-y-1.5 text-[12px]">
                    <div className="flex justify-between gap-2">
                      <span className="text-muted">Shuffled K-fold AUC</span>
                      <span className="num text-red-300">{fmtNum(rd.summary.shuffled_kfold_auc.mean, 3)}</span>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span className="text-muted">Chronological AUC</span>
                      <span className="num text-mist">
                        {fmtNum(rd.summary.chronological_auc.mean, 3)} [{fmtNum(rd.summary.chronological_auc.ci_low, 3)},{" "}
                        {fmtNum(rd.summary.chronological_auc.ci_high, 3)}]
                      </span>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span className="text-muted">Purged + embargo AUC</span>
                      <span className="num text-risk">
                        {fmtNum(rd.summary.purged_auc.mean, 3)} [{fmtNum(rd.summary.purged_auc.ci_low, 3)}, {fmtNum(rd.summary.purged_auc.ci_high, 3)}]
                      </span>
                    </div>
                  </div>
                  <p className="mt-2.5 text-[11px] leading-relaxed text-muted">{rd.reading_text}</p>
                </>
              ) : (
                <LoadingBlock lines={3} />
              )}
            </Panel>

            <Panel title="H4 — difficulty forecast" right={h4 ? <Badge tone={h4.rejected ? "red" : "muted"}>{h4.rejected ? "rejected" : "not rejected"}</Badge> : null}>
              {h4 ? (
                <>
                  <p className="text-[12px] leading-relaxed text-mist">{h4.verdict}</p>
                  <div className="mt-3 space-y-1.5 text-[11px] text-muted">
                    <div className="flex justify-between">
                      <span>Diebold–Mariano (one-sided)</span>
                      <span className="num text-mist">{fmtNum(h4.dm_statistic, 2)} · p = {fmtProbability(h4.p_value, 4)}</span>
                    </div>
                    <div className="flex justify-between">
                      <span>OOS R² vs naive trend</span>
                      <span className="num text-mist">{fmtNum(h4.oos_r2_vs_naive, 3)}</span>
                    </div>
                    <div className="flex justify-between">
                      <span>Forecasts</span>
                      <span className="num text-mist">{fmtNum(Number(h4.design?.n_forecasts ?? 0), 0)} months</span>
                    </div>
                  </div>
                  <p className="mt-2.5 text-[10px] leading-relaxed text-faint">
                    Synthetic BTC monthly series (120 months). Replace with mempool.space / blockchain.com data for a real
                    test.
                  </p>
                </>
              ) : (
                <LoadingBlock lines={3} />
              )}
            </Panel>
          </div>
        </div>
      </div>
      <div className="mt-4"><MineScenarioComparison/></div>
    </main>
  );
}
