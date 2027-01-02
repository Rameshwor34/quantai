"use client";

import { useEffect, useMemo, useState } from "react";
import EChart from "@/components/EChart";
import { Button, ErrorPanel, EvidenceTable, LoadingBlock, Panel, Select } from "@/components/Ui";
import { dataUrl, fetchJson, validateRunResponse } from "@/lib/data";
import type { IndexData, RunRecord, RunSummary } from "@/lib/data";
import { COLORS, baseGrid, baseLegend, xCategory, yValue, TOOLTIP } from "@/lib/charts";
import { fmtNum, fmtPct, fmtSigned } from "@/lib/format";
import { comparisonScope, comparisonExport, metricRows, savedSelection, seedSensitivity, shareComparisonUrl } from "@/lib/research";

const EMPTY_RUNS: RunSummary[] = [];

export default function SavedComparison({ index }: { index: IndexData }) {
  const runs = index.runs || EMPTY_RUNS;
  const [selection, setSelection] = useState<{a: string; b: string} | null>(null);
  const [result, setResult] = useState<{a: RunRecord; b: RunRecord} | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [invalid, setInvalid] = useState(false);
  const [share, setShare] = useState("");
  const [copied, setCopied] = useState("");
  useEffect(() => {
    const restore = () => {
      const next = savedSelection(window.location.search, runs);
      setSelection({a: next.a, b: next.b});
      setInvalid(Boolean(next.invalid));
      setShare(""); setCopied("");
    };
    restore();
    window.addEventListener("popstate", restore);
    return () => window.removeEventListener("popstate", restore);
  }, [runs]);

  useEffect(() => {
    if (!selection || !runs.length) return;
    const controller = new AbortController();
    let alive = true;
    setResult(null);
    setError(null);
    const get = async (id: string) => {
      const summary = runs.find(r => r.run_id === id);
      if (!summary) throw new Error("Saved run is not listed in the catalog.");
      const rec = await fetchJson<RunRecord>(dataUrl(`runs/${encodeURIComponent(id)}.json`), {signal: controller.signal});
      return validateRunResponse(rec, summary.config, id);
    };
    Promise.all([get(selection.a), get(selection.b)])
      .then(([a,b]) => {
        if (!alive) return;
        comparisonScope(a,b);
        setResult({a,b});
      }).catch((e: Error) => {
        if (alive) setError(e.message || "Saved comparison unavailable.");
      });
    return () => { alive = false; controller.abort(); };
  }, [selection, runs, attempt]);
  const current = result && result.a.run_id === selection?.a && result.b.run_id === selection?.b ? result : null;
  const scope = useMemo(() => current ? comparisonScope(current.a, current.b) : null, [current]);
  const metrics = useMemo(() => current ? metricRows(current.a, current.b) : [], [current]);
  const anchor = runs.find(r => r.run_id === selection?.a);
  const seeds = anchor ? seedSensitivity(runs, anchor) : null;
  function change(key: "a" | "b", value: string) {
    setSelection(prev => prev ? {...prev, [key]: value} : null);
    setShare(""); setCopied(""); setInvalid(false);
  }
  function reset() {
    const next = savedSelection("", runs);
    const href = new URL(window.location.href);
    href.searchParams.delete("compareA"); href.searchParams.delete("compareB");
    window.history.replaceState(null, "", href.toString());
    setSelection({a: next.a, b: next.b});
    setShare(""); setCopied(""); setInvalid(false);
  }
  function makeLink() {
    if (!selection) return;
    const href = shareComparisonUrl(window.location.href, selection.a, selection.b);
    window.history.replaceState(null, "", href);
    setShare(href); setCopied("");
  }
  function download() {
    if (!current) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify(comparisonExport(current.a, current.b, index), null, 2)], {type: "application/json"}));
    const link = document.createElement("a");
    link.href = url;
    link.download = "quantai-saved-comparison.json";
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  const values = (r: RunSummary) => ({value: r.run_id, label: r.run_id});
  const options = runs.map(values);
  return <div id="saved-run-comparison" className="space-y-4 scroll-mt-24">
    <Panel title="Saved run comparison" subtitle="Select two public historical snapshots. This uses the static catalog even when a connected API is enabled.">
      {!selection || !runs.length ? <p role="status" className="text-sm text-muted">No saved runs available yet.</p> : <>
        <div className="grid gap-3 sm:grid-cols-2">
          <Select label="Run A (reference)" value={selection.a} options={options} onChange={v => change("a", v)}/>
          <Select label="Run B (comparison)" value={selection.b} options={options} onChange={v => change("b", v)}/>
        </div>
        {invalid ? <p role="alert" className="mt-2 text-xs text-money">An unlisted shared run was ignored; showing a catalog default.</p> : null}
        <div className="mt-3 flex flex-wrap gap-2">
          <Button variant="ghost" onClick={makeLink}>Create share link</Button>
          <Button variant="ghost" onClick={reset}>Reset comparison</Button>
          <Button onClick={download} disabled={!current}>Download aggregate JSON</Button>
        </div>
        {share ? <div className="mt-3 space-y-2">
          <label className="block text-xs text-muted">Share URL <input className="mt-1 w-full rounded border border-white/10 bg-ink-900 p-2 text-mist" readOnly value={share} onFocus={e => e.target.select()}/></label>
          <Button variant="ghost" onClick={() => navigator.clipboard?.writeText(share).then(() => setCopied("Link copied."), () => setCopied("Select and copy the URL manually.")) ?? setCopied("Select and copy the URL manually.")}>Copy link</Button>
          <p role="status" className="text-xs text-muted">{copied}</p>
        </div> : null}
        {error ? <ErrorPanel message={error} onRetry={() => setAttempt(n => n + 1)} /> : !current || !scope ? <LoadingBlock lines={3}/> : <>
          <p className="mt-4 text-xs text-muted">Changed configuration factors: {scope.differences.join(", ") || "none (identical selection)"}. A difference is descriptive, not a causal or significance estimate.</p>
          <p className="mt-2 text-xs text-muted">Aligned exact sampled dates: {scope.alignment.rows.length}. Only in A: {scope.alignment.onlyA}; only in B: {scope.alignment.onlyB}. Stored cumulative levels keep their original run origins; unmatched dates are excluded, never interpolated.</p>
          <p className="mt-2 text-xs text-muted">{scope.comparable ? "Full-window metrics below share market, data source, source commit, dates, observation count and annualization. B minus A is displayed." : "Full-window B minus A metrics withheld because market, data source, version, calendar, observation count or annualization do not match."}</p>
          <div tabIndex={0} role="region" aria-label="Scrollable full-window stored metrics, B minus A" className="overflow-x-auto mt-3 rounded focus-visible:outline focus-visible:outline-2 focus-visible:outline-money"><table className="data"><caption className="sr-only">Full-window stored metrics, B minus A</caption><thead><tr>{["Metric", "Run A", "Run B", "B minus A"].map(s => <th scope="col" key={s}>{s}</th>)}</tr></thead><tbody>
            {metrics.map(m => <tr key={m.key}><th scope="row">{m.label}</th><td className="num">{m.unit === "proportion" ? fmtPct(m.left,2) : fmtNum(m.left,3)}</td><td className="num">{m.unit === "proportion" ? fmtPct(m.right,2) : fmtNum(m.right,3)}</td><td className="num">{m.difference === null ? "not comparable" : m.unit === "proportion" ? fmtSigned(m.difference * 100,2) + " pp" : fmtSigned(m.difference,3)}</td></tr>)}
          </tbody></table></div>
          {scope.alignment.rows.length ? <>
            <EChart label="Saved net equity A and B over common sampled dates" height={240} option={{animation:false,grid:baseGrid({top:35}),legend:baseLegend(),tooltip:{trigger:"axis",...TOOLTIP},xAxis:xCategory(scope.alignment.rows.map(r=>r.date)),yAxis:yValue({scale:true}),series:[{type:"line",name:"A (net equity)",data:scope.alignment.rows.map(r=>r.equityA),showSymbol:false,itemStyle:{color:COLORS.amber}},{type:"line",name:"B (net equity)",data:scope.alignment.rows.map(r=>r.equityB),showSymbol:false,itemStyle:{color:COLORS.teal}}]}}/>
            <EvidenceTable title="common-date stored equity levels" columns={["Date","A","B","B minus A"]} rows={scope.alignment.rows.map(r=>[r.date,r.equityA,r.equityB,r.difference])}/>
          </> : <p role="status" className="mt-3 text-xs text-money">No common sampled dates; comparison chart unavailable.</p>}
        </>}
      </>}
    </Panel>
    {seeds ? <Panel title="Seed sensitivity for run A" subtitle="All published seeds for the same universe, model, splitter and costs. Descriptive spread, not a confidence interval.">
      <p className="text-xs text-muted">Mean net Sharpe {fmtNum(seeds.mean,3)} | range {fmtNum(seeds.min,3)} to {fmtNum(seeds.max,3)} | {seeds.points.length} finite observations; {seeds.missing} unavailable.</p>
      <EChart label="Net Sharpe by seed for the fixed configuration" height={180} option={{animation:false,grid:baseGrid({top:12}),tooltip:{trigger:"axis",...TOOLTIP},xAxis:xCategory(seeds.points.map(p=>String(p.seed))),yAxis:yValue(),series:[{type:"bar",name:"Net Sharpe",data:seeds.points.map(p=>p.sharpe),itemStyle:{color:COLORS.teal}}]}}/>
      <EvidenceTable title="seed sensitivity" columns={["Seed", "Net Sharpe"]} rows={seeds.points.map(p=>[p.seed,p.sharpe])}/>
    </Panel> : null}
  </div>;
}
