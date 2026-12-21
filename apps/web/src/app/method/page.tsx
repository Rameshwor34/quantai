"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Badge, ErrorPanel, LoadingBlock, PageIntro, Panel } from "@/components/Ui";
import { dataUrl, fetchJson, loadIndex } from "@/lib/data";
import type { IndexData, ReadingsData } from "@/lib/data";
import { fmtNum, fmtPct, fmtSigned } from "@/lib/format";

/* eslint-disable @typescript-eslint/no-explicit-any */
type AnyRec = Record<string, any>;

const REFERENCES: { n: number; text: string; tag: string }[] = [
  { n: 1, text: "White (2000). A reality check for data snooping. Econometrica 68(5).", tag: "data-snooping test" },
  { n: 2, text: "Hansen (2005). A test for superior predictive ability. J. Bus. Econ. Stat. 23(4).", tag: "SPA gate" },
  { n: 3, text: "Harvey, Liu, Zhu (2016). …and the cross-section of expected returns. Rev. Fin. Stud. 29(1).", tag: "multiple testing" },
  { n: 4, text: "Kapoor, Narayanan (2023). Leakage and the reproducibility crisis in ML-based science. Patterns 4(9).", tag: "leak taxonomy" },
  { n: 5, text: "Gu, Kelly, Xiu (2020). Empirical asset pricing via machine learning. Rev. Fin. Stud. 33(5).", tag: "ML protocol" },
  { n: 6, text: "Fischer, Krauss (2018). Deep learning with LSTM for financial market predictions. Eur. J. Oper. Res. 270(2).", tag: "LSTM baseline" },
  { n: 7, text: "Ke et al. (2017). LightGBM: a highly efficient gradient boosting decision tree. NeurIPS.", tag: "main model" },
  { n: 8, text: "Grinsztajn, Oyallon, Varoquaux (2022). Why do tree-based models still outperform deep learning on tabular data? NeurIPS.", tag: "model choice" },
  { n: 9, text: "DeMiguel, Garlappi, Uppal (2009). Optimal versus naive diversification. Rev. Fin. Stud. 22(5).", tag: "1/N baseline" },
  { n: 10, text: "Ledoit, Wolf (2017). Nonlinear shrinkage of the covariance matrix for portfolio selection. Rev. Fin. Stud. 30(12).", tag: "covariance" },
  { n: 11, text: "Rockafellar, Uryasev (2002). Conditional value-at-risk for general loss distributions. J. Bank. Fin. 26(7).", tag: "CVaR" },
  { n: 12, text: "Novy-Marx, Velikov (2016). A taxonomy of anomalies and their trading costs. Rev. Fin. Stud. 29(1).", tag: "cost model" },
  { n: 13, text: "Liu, Tsyvinski, Wu (2022). Common risk factors in cryptocurrency. J. Finance 77(2).", tag: "crypto factors" },
  { n: 14, text: "Makarov, Schoar (2020). Trading and arbitrage in cryptocurrency markets. J. Fin. Econ. 135(2).", tag: "venue frictions" },
  { n: 15, text: "Elmougy, Liu (2023). Demystifying fraudulent transactions and illicit nodes in the Bitcoin network. ACM KDD.", tag: "Elliptic++" },
  { n: 16, text: "Pareja et al. (2020). EvolveGCN: evolving graph convolutional networks for dynamic graphs. AAAI.", tag: "temporal GNN" },
  { n: 17, text: "Kipf, Welling (2017). Semi-supervised classification with graph convolutional networks. ICLR.", tag: "GCN" },
  { n: 18, text: "Prat, Walter (2021). An equilibrium model of the market for Bitcoin mining. J. Polit. Econ. 129(8).", tag: "mining entry" },
  { n: 19, text: "Cong, He, Li (2021). Decentralized mining in centralized pools. Rev. Fin. Stud. 34(3).", tag: "pool risk" },
  { n: 20, text: "Stoll, Klaaßen, Gallersdörfer (2019). The carbon footprint of Bitcoin. Joule 3(7).", tag: "energy panel" },
];

const THREATS = [
  ["Survivorship", "Failed firms and delisted coins vanish", "Point-in-time membership; coverage %; negative control (survivors-only universe)."],
  ["Look-ahead", "Revised or same-bar data enters features", "Truncation test; one-bar delay; cross-sectional z-scores and label winsorisation fit on training rows only."],
  ["Selection bias", "Many runs, best one reported", "Append-only hash-chained trial log; DSR and SPA count every configuration tried."],
  ["Regime dependence", "One bull market explains the result", "Yearly breakdown; high and low volatility periods."],
  ["Label uncertainty", "Elliptic labels are partial, features anonymised", "Report unknown share; no claims about individuals."],
  ["Vendor error", "Splits, gaps, bad ticks", "Schema checks; cross-source sample audit."],
];

const REGISTER = [
  ["ellipticco/elliptic-data-set", "BTC-X core: 203,769 tx, 234,355 edges, 49 steps; about 690 MB", "CC BY-NC-ND 4.0", "Non-commercial. Do not republish raw or modified data."],
  ["Elliptic++ (GitHub git-disl/EllipticPlusPlus)", "Wallet-level graph: 822,942 addresses [15]", "check repo", "Large; load only needed files."],
  ["mczielinski/bitcoin-historical-data", "BTC 1-minute bars: regimes, costs, mining revenue", "check page", "One venue; audit gaps and zero-volume bars."],
  ["jorijnsmit/binance-full-history", "Cross-section of crypto; take 50 pairs or fewer", "check page", "Full set is about 12 GB. Listing and delisting bias."],
  ["devaangbarthwal/s-and-p-500-holdings-and-weights-spy-2000-2024", "Point-in-time S&P 500 membership", "CC0", "Annual snapshots. Patch intra-year changes with GitHub fja05680/sp500."],
  ["borismarjanovic/price-volume-data-for-all-us-stocks-etfs", "Long equity price history to 2017", "check page", "Measure how many past members are missing."],
  ["rodas86/arandkei-historical-delisted-assets-archive", "Fill prices of delisted names", "CC BY 4.0", "Partial archive; report coverage per year."],
  ["andrewmvd/sp-500-stocks †", "Recent out-of-time check", "check page", "Never use today's members as a past universe."],
  ["camnugent/sandp500 †", "Negative control: quantify survivorship bias, 2013–2018", "check page", "Biased by design here; never a headline result."],
  ["G-Research Crypto Forecasting (competition)", "Optional external validation of crypto signals", "competition rules", "Local only. Read rules before any use."],
];

function RealDataPanel({ real }: { real: AnyRec }) {
  const cr: AnyRec = real.crypto || {};
  const mk: AnyRec = cr.market || {};
  const uni: AnyRec = cr.universe || {};
  const h1: AnyRec = cr.H1 || {};
  const h2: AnyRec = cr.H2_lightgbm || {};
  const gate: AnyRec = cr.gate || {};
  const hold: AnyRec = cr.holdout || {};
  const h4: AnyRec = real.H4 || {};
  const surv: AnyRec = real.sp500_survivorship || {};
  return (
    <Panel title="Real data results" subtitle="Same code, protocol and decision rules, run on real public data. Aggregates only.">
      <div className="grid gap-3 lg:grid-cols-3">
        {mk.eval_start ? (
          <div className="rounded-lg border border-white/[0.07] bg-ink-900/60 p-3.5 text-[11px] text-muted">
            <div className="text-[10px] uppercase tracking-[0.14em] text-money/80">Crypto, point-in-time top {uni.top_n ?? "—"}</div>
            <div className="num mt-1.5">
              {uni.n_ever_members ?? "—"} assets ever in the universe · {(uni.ended_before_last_date || []).length} stopped trading · dev{" "}
              {mk.eval_start} → {mk.eval_end} · {cr.trials ?? "—"} trials
            </div>
            <div className="num mt-1.5">
              H1 gap LightGBM − ridge {fmtSigned(h1.gap, 2)} [{fmtSigned(h1.ci_low, 2)}, {fmtSigned(h1.ci_high, 2)}] ·{" "}
              <Badge tone={h1.rejected ? "red" : "teal"}>{h1.rejected ? "rejected" : "not rejected"}</Badge>
            </div>
            <div className="num mt-1.5">
              H2 LightGBM inflation {fmtSigned(h2.mean_inflation, 2)} [{fmtSigned(h2.ci_low, 2)}, {fmtSigned(h2.ci_high, 2)}] ·{" "}
              <Badge tone={h2.rejected ? "red" : "teal"}>{h2.rejected ? "rejected" : "not rejected"}</Badge>
            </div>
            <div className="num mt-1.5">
              Verdict gate <Badge tone={gate.passed ? "teal" : "red"}>{gate.passed ? "pass" : "fail"}</Badge> · best honest{" "}
              {gate.best_honest_model ?? "—"} net Sharpe {fmtSigned(gate.honest_net_sharpe_mean, 2)} · DSR {fmtNum(gate.dsr, 3)} · SPA p{" "}
              {fmtNum(gate.spa_p_consistent, 3)}
            </div>
            {hold.start ? (
              <div className="num mt-1.5">
                Holdout {hold.start} → {hold.end}: best {hold.best_model} net Sharpe{" "}
                {fmtSigned(hold.models?.[hold.best_model]?.net_sharpe, 2)}
              </div>
            ) : null}
          </div>
        ) : null}
        {h4.verdict ? (
          <div className="rounded-lg border border-white/[0.07] bg-ink-900/60 p-3.5 text-[11px] text-muted">
            <div className="text-[10px] uppercase tracking-[0.14em] text-money/80">H4 on real BTC difficulty</div>
            <div className="num mt-1.5">
              {fmtNum(Number(h4.design?.n_forecasts ?? 0), 0)} monthly forecasts {h4.design?.oos_start} → {h4.design?.oos_end}
            </div>
            <div className="num mt-1.5">
              DM {fmtNum(h4.dm_statistic, 2)} · one-sided p {fmtNum(h4.p_value, 3)} · OOS R² {fmtNum(h4.oos_r2_vs_naive, 3)}
            </div>
            <div className="mt-1.5">
              <Badge tone={h4.rejected ? "red" : "teal"}>{h4.rejected ? "rejected" : "not rejected"}</Badge> {h4.verdict}
            </div>
            <div className="num mt-1.5 text-faint">
              Not pre-registered: vs drift-only trend DM {fmtNum(h4.robustness_drift_trend?.dm_statistic, 2)}, p{" "}
              {fmtNum(h4.robustness_drift_trend?.p_value, 3)}
            </div>
          </div>
        ) : null}
        {surv.reading ? (
          <div className="rounded-lg border border-white/[0.07] bg-ink-900/60 p-3.5 text-[11px] text-muted">
            <div className="text-[10px] uppercase tracking-[0.14em] text-money/80">S&amp;P 500 survivorship</div>
            <p className="mt-1.5 leading-relaxed">{surv.reading}</p>
            <div className="num mt-1.5">
              {(surv.todays_members_cover_each_year || [])
                .map((c: AnyRec) => `${c.year}: ${c.coverage_pct}%`)
                .join(" · ")}
            </div>
          </div>
        ) : null}
      </div>
      <p className="mt-2 text-[10px] text-faint">{real.attribution}</p>
    </Panel>
  );
}

function statusBadge(status: string) {
  if (status === "pass") return <Badge tone="teal">pass</Badge>;
  if (status === "fail") return <Badge tone="red">fail</Badge>;
  if (status === "not run") return <Badge tone="muted">not run</Badge>;
  return <Badge tone="amber">{status}</Badge>;
}

function Verdict({ ok, yes, no }: { ok: boolean | undefined | null; yes: string; no: string }) {
  if (ok === null || ok === undefined) return <Badge tone="muted">pending</Badge>;
  return <Badge tone={ok ? "red" : "teal"}>{ok ? yes : no}</Badge>;
}

export default function MethodPage() {
  const [index, setIndex] = useState<IndexData | null>(null);
  const [hyp, setHyp] = useState<AnyRec | null>(null);
  const [holdout, setHoldout] = useState<AnyRec | null>(null);
  const [manifest, setManifest] = useState<AnyRec | null>(null);
  const [readings, setReadings] = useState<ReadingsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    setError(null);
    const safe = async <T,>(p: Promise<T>): Promise<T | null> => {
      try {
        return await p;
      } catch {
        return null;
      }
    };
    Promise.all([
      loadIndex(),
      safe(fetchJson<AnyRec>(dataUrl("hypotheses.json"))),
      safe(fetchJson<AnyRec>(dataUrl("holdout.json"))),
      safe(fetchJson<AnyRec>(dataUrl("manifest_summary.json"))),
      safe(fetchJson<ReadingsData>(dataUrl("readings.json"))),
    ])
      .then(([idx, h, ho, mf, rd]) => {
        if (!alive) return;
        setIndex(idx);
        setHyp(h);
        setHoldout(ho);
        setManifest(mf);
        setReadings(rd);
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

  const H1: AnyRec = hyp?.H1 || {};
  const H2: AnyRec = hyp?.H2 || {};
  const H3: AnyRec = hyp?.H3 || {};
  const H4: AnyRec = hyp?.H4 || {};
  const gate: AnyRec = hyp?.verdict_gate || {};
  const leakage = index?.leakage_tests || [];
  const protocol = index?.protocol || {};
  const markets = index?.markets || {};

  return (
    <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
      <PageIntro eyebrow="05 · Method & data" title="Method & data">
        What goes in, what it is allowed to prove, and how leakage is caught. Everything on this site runs on{" "}
        <span className="text-mist">synthetic demo data</span> that follows the guide&apos;s schema and counts; real
        Kaggle sources are listed in the register and can be downloaded on your desktop.
      </PageIntro>

      {error ? <ErrorPanel message={error} onRetry={retry} hint="Run scripts/export_web_data.py to build the public data." /> : null}

      {loading && !index ? (
        <Panel title="Loading method record">
          <LoadingBlock lines={6} />
        </Panel>
      ) : null}

      {index ? (
        <div className="space-y-4">
          {/* 1. research question + verdict gate */}
          <div className="grid gap-4 lg:grid-cols-3">
            <Panel title="Research question" className="lg:col-span-2">
              <p className="text-[14px] leading-relaxed text-mist">
                How much of a machine-learning trading edge survives point-in-time data, purged validation, trading costs
                and multiple-testing correction, and does the answer differ between equities and crypto?
              </p>
              <p className="mt-2 text-[12px] leading-relaxed text-muted">
                The product is the instrument that answers it. A negative result is a valid, publishable-quality outcome.
                Hypotheses H1–H4 were fixed in <span className="num">reports/preregistration.md</span> before any backtest
                ran. Every run is appended to the trial log; DSR and SPA count all of them.
              </p>
              <div className="mt-3 flex flex-wrap gap-2 text-[11px]">
                <Badge tone="amber">data: synthetic demo panels</Badge>
                <Badge tone="muted">trials logged: {String(protocol.trials_logged ?? "—")}</Badge>
                <Badge tone="muted">seeds: {Array.isArray(protocol.seeds) ? protocol.seeds.join(", ") : "—"}</Badge>
                <Badge tone="muted">embargo: {protocol.embargo_frac !== undefined ? fmtPct(Number(protocol.embargo_frac), 0) : "1%"} of T</Badge>
                <Badge tone="muted">label horizon: {String(protocol.label_horizon_days ?? 5)} days</Badge>
                <Badge tone="muted">holdout: {String(protocol.holdout_months ?? 18)} months, opened once</Badge>
              </div>
            </Panel>
            <Panel
              title="Verdict gate"
              right={<Badge tone={gate?.overall?.passed ? "teal" : "red"}>{gate?.overall?.passed ? "pass" : "fail"}</Badge>}
            >
              <p className="text-[12px] leading-relaxed text-muted">
                The fully honest ladder cell must also pass DSR (≥ 0.95) and SPA (consistent p &lt; 0.05), counting every
                configuration tried.
              </p>
              <div className="mt-3 space-y-2 text-[12px]">
                {["equities", "crypto"].map((m) =>
                  gate?.[m] ? (
                    <div key={m} className="rounded-md border border-white/[0.07] bg-ink-900/60 px-3 py-2">
                      <div className="flex items-center justify-between">
                        <span className="capitalize text-mist">{m}</span>
                        <Badge tone={gate[m].gate?.passed ? "teal" : "red"}>{gate[m].gate?.passed ? "pass" : "fail"}</Badge>
                      </div>
                      <div className="num mt-1.5 text-[11px] text-muted">
                        best honest: {gate[m].best_honest_model} · mean net SR {fmtSigned(gate[m].honest_net_sharpe_mean, 2)} · DSR{" "}
                        {fmtNum(gate[m].dsr?.dsr, 3)} ({gate[m].dsr_pass ? "pass" : "fail"}) · SPA p{" "}
                        {fmtNum(gate[m].spa_p_consistent, 3)} ({gate[m].spa_pass ? "pass" : "fail"})
                      </div>
                    </div>
                  ) : null,
                )}
              </div>
              <Link href="/" className="mt-3 inline-block text-[11px] text-money underline-offset-2 hover:underline">
                Open the Alpha Survival Ladder in Backtest Lab →
              </Link>
            </Panel>
          </div>

          {/* 2. hypotheses */}
          <Panel title="Pre-registered hypotheses — verdicts" subtitle="Fixed before any backtest. Rejected only by the stated rule.">
            <div className="grid gap-3 md:grid-cols-2">
              {/* H1 */}
              <div className="rounded-lg border border-white/[0.07] bg-ink-900/60 p-3.5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-[10px] uppercase tracking-[0.14em] text-money/80">H1</div>
                    <h3 className="mt-0.5 text-[13px] font-medium text-mist">
                      LightGBM&apos;s edge over ridge shrinks to insignificance after costs
                    </h3>
                  </div>
                  <Verdict ok={H1.rejected_any_market} yes="rejected" no="not rejected" />
                </div>
                <div className="mt-2.5 space-y-1.5 text-[11px] text-muted">
                  {["equities", "crypto"].map((m) => {
                    const r = H1[m];
                    if (!r) return null;
                    return (
                      <div key={m} className="rounded border border-white/[0.06] bg-ink-950/40 px-2.5 py-2">
                        <div className="flex items-center justify-between">
                          <span className="capitalize text-mist">{m}</span>
                          <Badge tone={r.rejected ? "red" : "teal"}>{r.rejected ? "rejected" : "not rejected"}</Badge>
                        </div>
                        <div className="num mt-1">
                          net SR gap (LightGBM − ridge) {fmtSigned(r.gap, 2)} [{fmtSigned(r.ci_low, 2)}, {fmtSigned(r.ci_high, 2)}] · gross gap{" "}
                          {fmtSigned((r.lightgbm_gross_sharpe ?? 0) - (r.ridge_gross_sharpe ?? 0), 2)}
                        </div>
                        <div className="num mt-0.5">
                          LightGBM net {fmtSigned(r.lightgbm_net_sharpe, 2)} vs ridge net {fmtSigned(r.ridge_net_sharpe, 2)}
                        </div>
                      </div>
                    );
                  })}
                </div>
                <p className="mt-2 text-[10px] text-faint">
                  {H1.rule || "H1 rejected if the 95% paired block-bootstrap CI of net Sharpe(LightGBM) − net Sharpe(ridge) excludes 0."} SPA is
                  reported in the same test set (see verdict gate).
                </p>
              </div>

              {/* H2 */}
              <div className="rounded-lg border border-white/[0.07] bg-ink-900/60 p-3.5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-[10px] uppercase tracking-[0.14em] text-money/80">H2</div>
                    <h3 className="mt-0.5 text-[13px] font-medium text-mist">
                      Random K-fold overstates performance against purged walk-forward
                    </h3>
                  </div>
                  <Verdict ok={H2.rejected_any_market_lightgbm} yes="rejected (no inflation)" no="not rejected (K-fold overstates)" />
                </div>
                <div className="mt-2.5 space-y-1.5 text-[11px] text-muted">
                  {["equities", "crypto"].map((m) => {
                    const mm = H2[m];
                    if (!mm) return null;
                    return (
                      <div key={m} className="rounded border border-white/[0.06] bg-ink-950/40 px-2.5 py-2">
                        <div className="flex items-center justify-between">
                          <span className="capitalize text-mist">{m}</span>
                          <Badge tone={mm.lightgbm?.rejected ? "red" : "teal"}>
                            LightGBM {mm.lightgbm?.rejected ? "rejected" : "not rejected"}
                          </Badge>
                        </div>
                        <div className="num mt-1">
                          LightGBM inflation {fmtSigned(mm.lightgbm?.mean_inflation, 2)} [{fmtSigned(mm.lightgbm?.ci_low, 2)},{" "}
                          {fmtSigned(mm.lightgbm?.ci_high, 2)}]
                        </div>
                        <div className="num mt-0.5">
                          ridge {fmtSigned(mm.ridge?.mean_inflation, 2)} · lstm {fmtSigned(mm.lstm?.mean_inflation, 2)} (net Sharpe, K-fold − PWF)
                        </div>
                      </div>
                    );
                  })}
                </div>
                <p className="mt-2 text-[10px] text-faint">
                  {H2.rule ||
                    "Inflation = net Sharpe(random K-fold) − net Sharpe(purged walk-forward), same model, data and window. Per the pre-registered table, H2 is rejected if there is no significant inflation across seeds."}
                </p>
              </div>

              {/* H3 */}
              <div className="rounded-lg border border-white/[0.07] bg-ink-900/60 p-3.5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-[10px] uppercase tracking-[0.14em] text-money/80">H3</div>
                    <h3 className="mt-0.5 text-[13px] font-medium text-mist">
                      Graph models do not beat tree models on BTC-X after the regime shift
                    </h3>
                  </div>
                  <Verdict ok={H3.rejected} yes="rejected" no="not rejected" />
                </div>
                <div className="num mt-2.5 space-y-1 text-[11px] text-muted">
                  <div>
                    post-drift GNN − tree illicit F1: {fmtSigned(H3.post_drift?.gap_mean, 3)} [{fmtSigned(H3.post_drift?.ci_low, 3)},{" "}
                    {fmtSigned(H3.post_drift?.ci_high, 3)}]
                  </div>
                  <div>
                    pooled gap: {fmtSigned(H3.pooled?.gap_mean, 3)} [{fmtSigned(H3.pooled?.ci_low, 3)}, {fmtSigned(H3.pooled?.ci_high, 3)}]
                  </div>
                  <div>
                    window: {H3.decision_window || "post_drift (steps 43–49)"} · seeds: {H3.post_drift?.n_seeds ?? "—"}
                  </div>
                </div>
                <p className="mt-2 text-[10px] text-faint">
                  {H3.rule || "H3 rejected if the 95% CI of the mean GNN − tree illicit F1 gap is above 0."} Train t 1–34, test t 35–49,
                  drift marker t = 43. <Link href="/btcx/" className="text-money hover:underline">Open BTC-X Chain Graph →</Link>
                </p>
              </div>

              {/* H4 */}
              <div className="rounded-lg border border-white/[0.07] bg-ink-900/60 p-3.5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-[10px] uppercase tracking-[0.14em] text-money/80">H4</div>
                    <h3 className="mt-0.5 text-[13px] font-medium text-mist">
                      Price-driven entry forecasts difficulty better than a naive trend
                    </h3>
                  </div>
                  <Verdict ok={H4.rejected} yes="rejected (no error reduction)" no="not rejected" />
                </div>
                <div className="num mt-2.5 space-y-1 text-[11px] text-muted">
                  <div>Diebold–Mariano statistic {fmtNum(H4.dm_statistic, 2)} · one-sided p {fmtNum(H4.p_value, 4)}</div>
                  <div>
                    MSE price {fmtNum(H4.mse_price, 6)} vs naive {fmtNum(H4.mse_naive, 6)} · OOS R² {fmtNum(H4.oos_r2_vs_naive, 3)}
                  </div>
                  <div>forecasts: {fmtNum(Number(H4.design?.n_forecasts ?? 0), 0)} months · synthetic BTC monthly series (real-data result below)</div>
                </div>
                <p className="mt-2 text-[10px] text-faint">
                  {H4.verdict || "H4 rejected if the price-driven forecast gives no significant error reduction."} Target: monthly change in log
                  difficulty; candidate: expanding-window OLS on the previous-month price return; benchmark: driftless random walk.{" "}
                  <Link href="/mine/" className="text-money hover:underline">Open MineAI Desk →</Link>
                </p>
              </div>
            </div>
          </Panel>

          {index.real_data ? <RealDataPanel real={index.real_data as AnyRec} /> : null}

          {/* 3. ladder + maths */}
          <div className="grid gap-4 lg:grid-cols-2">
            <Panel title="The contribution: Alpha Survival Ladder" subtitle="Full 2×2×2 factorial per model and market; Sharpe loss attributed with Shapley values.">
              <div className="overflow-x-auto">
                <table className="data">
                  <thead>
                    <tr>
                      <th>Factor</th>
                      <th>Optimistic</th>
                      <th>Honest</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td>Split</td>
                      <td>random K-fold</td>
                      <td className="text-money">purged walk-forward</td>
                    </tr>
                    <tr>
                      <td>Universe</td>
                      <td>survivors only</td>
                      <td className="text-money">point-in-time + delisted</td>
                    </tr>
                    <tr>
                      <td>Costs</td>
                      <td>zero</td>
                      <td className="text-money">fee + spread + impact</td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <p className="mt-3 text-[12px] leading-relaxed text-muted">
                Each model gets 8 cells. The wireframe path adds safeguards one at a time (naive → + purge → + point-in-time →
                + costs). Shapley values split the total Sharpe loss fairly across the three factors:
              </p>
              <div className="formula mt-2">{"φ_k = Σ_{S ⊆ N\\{k}} |S|! (|N|−|S|−1)! / |N|! · [ v(S) − v(S ∪ {k}) ]\nΣ_k φ_k = Sharpe(naive) − Sharpe(honest)\n(φ_k > 0: safeguard k removes Sharpe; φ_k < 0: it adds Sharpe)"}</div>
              <p className="mt-2 text-[12px] leading-relaxed text-muted">
                Models: buy-and-hold, 1/N [9], 12–1 momentum, ridge, LightGBM [7], LSTM [6]. Report: net Sharpe, CAGR, max
                drawdown, CVaR, turnover, block-bootstrap intervals. Purged walk-forward is the only splitter allowed to
                report headline numbers; the last 18 months are frozen as a holdout and opened once.
              </p>
            </Panel>

            <Panel title="The mathematics to implement" subtitle="Exact forms used in src/quantai.">
              <div className="formula">
                {"Purge + embargo\n  drop train sample i if its label window [t0_i, t1_i] overlaps the\n  test window; also drop the next h (≈1% of T) after it.\n\nDeflated Sharpe\n  DSR = Φ[ (SR − SR*)·√(T−1) / √(1 − g3·SR + (g4−1)/4·SR²) ]\n  SR* = σ_SR [ (1−γ)Φ⁻¹(1−1/N) + γΦ⁻¹(1−1/(Ne)) ]\n  SR per period; g3 skew, g4 kurtosis, N trials, γ = 0.5772\n\nTrading cost\n  cost_t = Σ |Δw_i|·(fee + half-spread_i + κ·σ_i·√(|Δw_i|·Capital/ADV_i))\n\nCVaR programme (Rockafellar–Uryasev [11])\n  min_{w,z}  z + 1/((1−α)T) · Σ_t max(0, −wᵀr_t − z)\n\nHRP\n  d_ij = √((1−ρ_ij)/2) → cluster → reorder → split capital\n  by inverse cluster variance\n\nMiner margin / day\n  π = 86400·H·(S+f)·P·(1−fee_pool) / (D·2³²) − kWh·tariff\n  kWh = TH/s × J/TH × 0.024; H in hash/s, S subsidy, D difficulty"}
              </div>
              <p className="mt-2 text-[10px] leading-relaxed text-faint">
                Features are cross-sectionally z-scored each day and labels winsorised at the 1st/99th percentile on
                training rows only. Embargo = 1% of T. Models trade at t+1 on signals from t.
              </p>
            </Panel>
          </div>

          {/* 4. leakage tests */}
          <Panel
            title="Look-ahead tests (CI fails if any fail)"
            subtitle="Recorded by scripts/export_web_data.py running the leakage suite in tests/leakage."
            right={<Badge tone={leakage.length && leakage.every((c) => c.status === "pass") ? "teal" : "amber"}>{leakage.filter((c) => c.status === "pass").length} / {leakage.length || 6} pass</Badge>}
          >
            <div className="overflow-x-auto">
              <table className="data">
                <thead>
                  <tr>
                    <th>Test</th>
                    <th>What it proves</th>
                    <th>Status</th>
                    <th>Detail</th>
                  </tr>
                </thead>
                <tbody>
                  {leakage.map((c) => (
                    <tr key={c.id}>
                      <td className="text-mist">{c.name}</td>
                      <td className="whitespace-normal text-muted">{c.description}</td>
                      <td>{statusBadge(c.status)}</td>
                      <td className="num text-faint">{c.detail || "—"}</td>
                    </tr>
                  ))}
                  {leakage.length === 0 ? (
                    <tr>
                      <td colSpan={4} className="text-muted">No status record found. Run scripts/export_web_data.py.</td>
                    </tr>
                  ) : null}
                </tbody>
              </table>
            </div>
            <div className="formula mt-3">pytest tests/leakage -q</div>
          </Panel>

          {/* 5. BTC-X + MineAI summaries */}
          <div className="grid gap-4 lg:grid-cols-2">
            <Panel title="BTC-X protocol" subtitle="Synthetic Elliptic-like graph; no Elliptic rows exist on this site.">
              <ul className="space-y-1.5 text-[12px] leading-relaxed text-muted">
                <li>• Labelled nodes only for scoring; train t 1–34, test t 35–49; drift marker at t = 43.</li>
                <li>• Models: logistic, random forest, LightGBM, GCN [17], GraphSAGE, EvolveGCN [16]; five seeds minimum.</li>
                <li>• Metrics: illicit-class F1, PR-AUC, recall at top-k, per-step curve across the dark-market shutdown.</li>
                <li>• Graph: 203,769 nodes · 234,355 edges · 49 steps · 23 features (Elliptic public counts and schema only).</li>
                <li>• Interactive explorer on the BTC-X page shows a 320-node synthetic subgraph (licence-safe).</li>
              </ul>
            </Panel>
            <Panel title="MineAI readings A–D" subtitle="Simulated / synthetic. Scenario analysis, not forecasts or backtest results.">
              {readings ? (
                <div className="space-y-2.5 text-[12px] leading-relaxed text-muted">
                  <p>
                    <span className="text-mist">A–B.</span> {readings.readings_ab.reading_text}
                  </p>
                  <p>
                    <span className="text-mist">C.</span> Best of {String(readings.reading_c.n_strategies)} zero-skill strategies: analytical
                    expected max Sharpe {fmtNum(Number(readings.reading_c.analytical_expected_max_sharpe), 2)} · Monte Carlo mean{" "}
                    {fmtNum(Number(readings.reading_c.mc_mean_max_sharpe), 2)} over {String(readings.reading_c.T_days)} days.
                  </p>
                  <p>
                    <span className="text-mist">D.</span> {readings.reading_d.reading_text}
                  </p>
                  <p className="text-[11px] text-faint">
                    Model inputs: zero-drift lognormal price, 55% annual volatility; monthly log-difficulty = 1% + 0.35 × last price
                    return + N(0, 3%); −10% extra at the assumed halving; fees 1.1%, pool 1%. These are assumptions: vary them.
                  </p>
                </div>
              ) : (
                <LoadingBlock lines={4} />
              )}
            </Panel>
          </div>

          {/* 6. holdout */}
          <Panel title="Frozen holdout — opened once" subtitle="Train on development data only, evaluate the last 18 months at honest costs, seed 42.">
            {holdout?.markets ? (
              <div className="overflow-x-auto">
                <table className="data">
                  <thead>
                    <tr>
                      <th>Market</th>
                      <th>Model</th>
                      <th className="num">Net Sharpe</th>
                      <th className="num">Gross Sharpe</th>
                      <th className="num">CAGR</th>
                      <th className="num">Max DD</th>
                      <th className="num">CVaR 95%</th>
                      <th className="num">Cost drag</th>
                      <th>Window</th>
                    </tr>
                  </thead>
                  <tbody>
                    {["equities", "crypto"].flatMap((m) => {
                      const h = holdout.markets[m];
                      if (!h) return [];
                      const rows = Object.entries(h.models || {}) as [string, AnyRec][];
                      return rows.map(([model, mm]) => (
                        <tr key={`${m}-${model}`} className={h.best_model === model ? "bg-money/[0.06]" : ""}>
                          <td className="capitalize">{m}</td>
                          <td>
                            {model}
                            {h.best_model === model ? <span className="ml-2 text-[10px] text-money">best</span> : null}
                          </td>
                          <td className="num">{fmtSigned(mm.net_sharpe, 2)}</td>
                          <td className="num">{fmtSigned(mm.gross_sharpe, 2)}</td>
                          <td className="num">{fmtPct(mm.cagr, 1, true)}</td>
                          <td className="num">{fmtPct(-(mm.max_drawdown ?? 0), 1)}</td>
                          <td className="num">{fmtPct(mm.cvar_95, 2)}</td>
                          <td className="num">{fmtPct(mm.total_cost, 1)}</td>
                          <td className="num text-faint">
                            {h.start} → {h.end} · {h.n_days}d
                          </td>
                        </tr>
                      ));
                    })}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="text-xs text-muted">Holdout results not available yet.</p>
            )}
            <p className="mt-2 text-[10px] text-faint">
              All holdout numbers are synthetic demo results. The holdout is never used for tuning or model selection; each
              market opens it once with its pre-registered seed.
            </p>
          </Panel>

          {/* 7. data register */}
          <Panel
            title="Dataset register"
            subtitle="Planned real sources (Kaggle unless marked) and the local synthetic demo datasets recorded in data/manifest.yaml."
          >
            <div className="grid gap-4 xl:grid-cols-2">
              <div className="overflow-x-auto">
                <div className="mb-1.5 text-[10px] uppercase tracking-[0.14em] text-faint">Real sources (register)</div>
                <table className="data">
                  <thead>
                    <tr>
                      <th>Dataset</th>
                      <th>Job</th>
                      <th>Terms</th>
                      <th>Catch you must handle</th>
                    </tr>
                  </thead>
                  <tbody>
                    {REGISTER.map((r) => (
                      <tr key={r[0]}>
                        <td className="max-w-[220px] whitespace-normal text-mist">{r[0]}</td>
                        <td className="max-w-[220px] whitespace-normal text-muted">{r[1]}</td>
                        <td className="text-muted">{r[2]}</td>
                        <td className="max-w-[240px] whitespace-normal text-muted">{r[3]}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <p className="mt-2 text-[10px] leading-relaxed text-faint">
                  † Slug from the guide, confirm before use. Non-Kaggle essentials: Ken French factor library, mempool.space or
                  blockchain.com (difficulty, hashrate, fees), EIA or local tariff tables (power). Admission gate: named source,
                  usable licence, timestamps that allow point-in-time joins, measured coverage, SHA-256 in data/manifest.yaml.
                  Honest grade: Elliptic is a peer-reviewed benchmark; the Kaggle equity sets are prototype grade. Top finance
                  journals expect CRSP-class data.
                </p>
              </div>

              <div className="overflow-x-auto">
                <div className="mb-1.5 text-[10px] uppercase tracking-[0.14em] text-faint">Local manifest (demo build)</div>
                <table className="data">
                  <thead>
                    <tr>
                      <th>Dataset</th>
                      <th>Source</th>
                      <th className="num">Rows</th>
                      <th className="num">Bytes</th>
                      <th>Type</th>
                      <th>SHA-256</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(manifest?.datasets || []).map((d: AnyRec) => (
                      <tr key={d.name}>
                        <td className="text-mist">{d.name}</td>
                        <td className="max-w-[200px] whitespace-normal text-muted">{d.source}</td>
                        <td className="num">{d.rows !== null && d.rows !== undefined ? Number(d.rows).toLocaleString("en-US") : "—"}</td>
                        <td className="num">{d.bytes !== undefined && d.bytes !== null ? `${(Number(d.bytes) / 1e6).toFixed(1)} MB` : "—"}</td>
                        <td>{d.synthetic ? <Badge tone="amber">synthetic</Badge> : <Badge tone="teal">real</Badge>}</td>
                        <td className="num text-faint">{String(d.sha256 || "").slice(0, 14)}…</td>
                      </tr>
                    ))}
                    {(manifest?.datasets || []).length === 0 ? (
                      <tr>
                        <td colSpan={6} className="text-muted">Manifest summary not available.</td>
                      </tr>
                    ) : null}
                  </tbody>
                </table>
                <p className="mt-2 text-[10px] leading-relaxed text-faint">
                  Raw data never leaves the desktop and is never uploaded. Elliptic rows are never published. The manifest
                  records source, licence, coverage, timestamps and SHA-256 for every file; <span className="num">scripts/size_check.py</span>{" "}
                  prints the size footprint against the 10 GB budget.
                </p>
              </div>
            </div>
          </Panel>

          {/* 8. threats */}
          <Panel title="Threats to validity" subtitle="Each threat and the control that answers it.">
            <div className="overflow-x-auto">
              <table className="data">
                <thead>
                  <tr>
                    <th>Threat</th>
                    <th>Why it bites</th>
                    <th>Control</th>
                  </tr>
                </thead>
                <tbody>
                  {THREATS.map(([t, w, c]) => (
                    <tr key={t}>
                      <td className="text-mist">{t}</td>
                      <td className="whitespace-normal text-muted">{w}</td>
                      <td className="whitespace-normal text-muted">{c}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>

          {/* 9. reproduce + API */}
          <div className="grid gap-4 lg:grid-cols-2">
            <Panel title="Reproducibility" subtitle="One command rebuilds every figure. The same seeds, the same numbers.">
              <div className="formula">
                {"python scripts/build_demo_data.py     # synthetic panels + manifest\npython scripts/run_campaign.py        # 432 trials, 288 Lab runs\npython scripts/run_btcx.py            # BTC-X leaderboard + H3\npython scripts/run_mine.py            # readings A–D + H4\npython scripts/export_web_data.py     # public web JSON + leakage status\npytest tests/leakage -q               # six look-ahead checks\nnpm --prefix apps/web run build       # static site -> apps/web/out"}
              </div>
              <p className="mt-2 text-[10px] leading-relaxed text-faint">
                Local data are seeded synthetic panels; they reproduce every number on this site. To use real data, place
                Kaggle tokens in .env, run scripts/download_data.py, then rebuild the manifest and campaigns.
              </p>
            </Panel>
            <Panel title="API contract" subtitle="Static demo: precomputed runs. With NEXT_PUBLIC_API_BASE set, the FastAPI service answers live.">
              <div className="overflow-x-auto">
                <table className="data">
                  <thead>
                    <tr>
                      <th>Endpoint</th>
                      <th>Request → response</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td className="num text-money">POST /runs</td>
                      <td className="whitespace-normal text-muted">{"{universe, model, splitter, cost_bps, seed} → {run_id}; public demo serves precomputed runs only"}</td>
                    </tr>
                    <tr>
                      <td className="num text-money">GET /runs/&#123;id&#125;</td>
                      <td className="whitespace-normal text-muted">metrics, confidence intervals, equity series, data hashes, git commit</td>
                    </tr>
                    <tr>
                      <td className="num text-money">POST /portfolio/optimise</td>
                      <td className="whitespace-normal text-muted">{"{returns_set, method, alpha, bounds} → {weights, VaR, CVaR}"}</td>
                    </tr>
                    <tr>
                      <td className="num text-money">POST /mine/simulate</td>
                      <td className="whitespace-normal text-muted">{"{price, difficulty, tariff, rig} → {margin, breakeven, loss_probability}"}</td>
                    </tr>
                    <tr>
                      <td className="num text-money">GET /btcx/metrics</td>
                      <td className="whitespace-normal text-muted">leaderboard, per-step curves, H3 test</td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <p className="mt-2 text-[10px] leading-relaxed text-faint">
                API: FastAPI, Pydantic, Mangum. AWS plan: CloudFront → S3 (static site) and CloudFront → Lambda container (ECR),
                two private S3 buckets, OIDC deploy role, US$5 budget alert, ap-south-1. No EC2, NAT, RDS or SageMaker. No
                long-lived AWS keys.
              </p>
            </Panel>
          </div>

          {/* 10. references */}
          <Panel title="References" subtitle="20 core references (journals: Q1; conferences: A*) plus method sources outside the 20.">
            <ol className="grid gap-x-6 gap-y-1.5 text-[12px] leading-relaxed text-muted md:grid-cols-2">
              {REFERENCES.map((r) => (
                <li key={r.n} className="flex gap-2">
                  <span className="num w-5 shrink-0 text-right text-faint">{r.n}</span>
                  <span>
                    {r.text} <span className="text-risk/80">→ {r.tag}</span>
                  </span>
                </li>
              ))}
            </ol>
            <p className="mt-3 border-t border-white/[0.06] pt-2.5 text-[11px] leading-relaxed text-muted">
              Method sources, outside the 20 (rank not claimed): Bailey &amp; López de Prado (2014, J. Portfolio Mgmt, deflated
              Sharpe); López de Prado (2016, same journal, HRP; 2018 book, purged CV); Weber et al. (2019, KDD workshop, Elliptic).
            </p>
            <p className="mt-1.5 text-[10px] leading-relaxed text-faint">
              Before citing: open each paper, and confirm ranks for its year on SCImago and the CORE portal. Most entries are
              cited from model knowledge and were not re-checked online.
            </p>
          </Panel>

          {/* 11. legal */}
          <Panel title="Legal line for Nepal" subtitle="Nepal Rastra Bank prohibits cryptocurrency trading and mining.">
            <p className="text-[12px] leading-relaxed text-muted">
              Keep BTC-X and MineAI as analysis and simulation: no exchange account, wallet, order routing or rig. Do not
              market the site as trading or investment advice. This site is research and education only; it is not financial
              advice; it has no live trading or mining.
            </p>
            <p className="mt-2 text-[10px] leading-relaxed text-faint">Data note: {index.data_note}</p>
          </Panel>
        </div>
      ) : null}
    </main>
  );
}
