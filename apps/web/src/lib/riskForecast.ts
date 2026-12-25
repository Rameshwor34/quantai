import type { RiskSet } from "./data";

export interface ReturnPanel extends RiskSet {
  dates: string[];
  returns: Record<string, number[]>;
}
export interface ReturnSeries { dates: string[]; returns: number[]; }

function validConfidence(alpha: number) {
  if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) throw new Error("Confidence must be strictly between zero and one.");
}
function validSeries(series: ReturnSeries) {
  if (!Array.isArray(series.dates) || !Array.isArray(series.returns) || !series.dates.length ||
    series.dates.length !== series.returns.length ||
    series.dates.some((v, i) => typeof v !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(v) || (i > 0 && v <= series.dates[i-1])) ||
    series.returns.some(v => !Number.isFinite(v) || v < -1)) throw new Error("Return observations must be finite, unique, ordered and aligned.");
}

/** Fixed, predeclared equal-weight allocation rebalanced each observation, before costs. */
export function equalWeightSeries(panel: ReturnPanel, expected: RiskSet): ReturnSeries {
  if (panel.id !== expected.id || !Array.isArray(panel.assets) || !panel.assets.length ||
    new Set(panel.assets).size !== panel.assets.length ||
    panel.assets.length !== expected.assets.length ||
    !panel.assets.every((asset, i) => asset === expected.assets[i]) ||
    panel.n_obs !== expected.n_obs || panel.periods_per_year !== expected.periods_per_year ||
    panel.start !== expected.start || panel.end !== expected.end ||
    !Array.isArray(panel.dates) || panel.dates.length !== panel.n_obs ||
    panel.dates[0] !== panel.start || panel.dates[panel.dates.length-1] !== panel.end ||
    !panel.returns || Object.keys(panel.returns).length !== panel.assets.length) {
    throw new Error("Return panel does not match the published synthetic catalog.");
  }
  for (const asset of panel.assets) validSeries({dates:panel.dates,returns:panel.returns[asset]});
  return {dates:panel.dates,returns:panel.dates.map((_, i) =>
    panel.assets.reduce((sum, asset) => sum + panel.returns[asset][i], 0) / panel.assets.length)};
}

/** Inverse empirical CDF, with exactly the requested upper-tail probability mass. */
export function historicalLossTail(returns: number[], alpha: number) {
  validConfidence(alpha);
  if (!returns.length || !returns.every(Number.isFinite)) throw new Error("Historical tail needs finite observations.");
  const losses = returns.map(r=>-r).sort((a,b)=>a-b);
  const n = losses.length, rank = Math.max(1, Math.min(Math.ceil(alpha*n), n));
  const mass = (1-alpha)*n, whole = Math.min(Math.floor(mass), n-1), fractional=mass-whole;
  const es = (losses.slice(n-whole).reduce((s,v)=>s+v,0) + fractional*losses[n-whole-1])/mass;
  return {var:losses[rank-1],es};
}

export interface ForecastRow {
  date:string; train_end:string; var:number; es:number; loss:number; exceedance:boolean; tie:boolean;
}
export function rollingForecast(series: ReturnSeries, window: number, alpha: number): ForecastRow[] {
  validSeries(series); validConfidence(alpha);
  if (!Number.isInteger(window) || window < 2 || window >= series.returns.length) throw new Error("Training window must leave at least one evaluation observation.");
  return series.returns.slice(window).map((r,j)=>{
    const i=j+window, tail=historicalLossTail(series.returns.slice(i-window,i),alpha), loss=-r;
    return {date:series.dates[i],train_end:series.dates[i-1],...tail,loss,exceedance:loss>tail.var,tie:loss===tail.var};
  });
}

export function coverageDiagnostics(rows: ForecastRow[], alpha: number) {
  validConfidence(alpha);
  if (!rows.length || rows.some(r=>![r.var,r.es,r.loss].every(Number.isFinite)||r.es<r.var-1e-12)) throw new Error("Invalid forecast rows.");
  const hits=rows.map(r=>r.loss>r.var), ties=rows.filter(r=>r.loss===r.var).length;
  const strict_hits=hits.filter(Boolean).length, transitions={n00:0,n01:0,n10:0,n11:0};
  let current=0,longest_hit_run=0;
  for(let i=0;i<hits.length;i++){
    current=hits[i]?current+1:0; longest_hit_run=Math.max(longest_hit_run,current);
    if(i>0) transitions[`n${Number(hits[i-1])}${Number(hits[i])}` as keyof typeof transitions]++;
  }
  const {n00,n01,n10,n11}=transitions,n=rows.length;
  return {n,nominal_rate:1-alpha,strict_hits,ties,strict_rate:strict_hits/n,weak_rate:(strict_hits+ties)/n,transitions,
    rate_after_no_hit:n00+n01?n01/(n00+n01):null,rate_after_hit:n10+n11?n11/(n10+n11):null,
    expected_iid_hits:n*(1-alpha),longest_hit_run};
}

export function forecastScores(rows: ForecastRow[], alpha: number) {
  // Apply the same validation as coverage.
  coverageDiagnostics(rows,alpha);
  const n=rows.length;
  let pinball=0,residual=0,excesses=0;
  for(const row of rows){
    const error=row.loss-row.var,excess=Math.max(error,0);
    pinball += error>=0 ? alpha*error : (alpha-1)*error;
    residual += row.es-row.var-excess/(1-alpha);
    excesses += excess;
  }
  return {n,mean_pinball:pinball/n,mean_es_residual:residual/n,mean_upper_excess:excesses/n};
}

export interface DrawdownEpisode {
  peak:string|null; start:string; trough:string; recovery:string|null; depth:number;
  duration_observations:number; recovered:boolean;
}
export function drawdownEpisodes(series: ReturnSeries): DrawdownEpisode[] {
  validSeries(series);
  let nav=1,peak=1,peakPos=-1,start=-1,trough=-1,min=0;
  const episodes:DrawdownEpisode[]=[];
  function record(end:number|null) {
    episodes.push({peak:peakPos>=0?series.dates[peakPos]:null,start:series.dates[start],trough:series.dates[trough],
      recovery:end===null?null:series.dates[end],depth:min,duration_observations:(end??(series.dates.length-1))-peakPos,recovered:end!==null});
  }
  series.returns.forEach((r,i)=>{
    nav*=1+r;
    if(!Number.isFinite(nav)) throw new Error("NAV overflow.");
    if(nav>=peak){
      if(start>=0)record(i);
      peak=nav;peakPos=i;start=-1;trough=-1;min=0;
    }else{
      const dd=nav/peak-1;
      if(start<0)start=i;
      if(dd<min){min=dd;trough=i;}
    }
  });
  if(start>=0)record(null);
  return episodes;
}

export function diagnosticsExport(panel: RiskSet, alpha:number, window:number, series:ReturnSeries) {
  const forecasts=rollingForecast(series,window,alpha);
  return {schema:"quantai.synthetic-risk-forecast.v1",purpose:"Exploratory research only; not investment advice.",
    source:{id:panel.id,note:panel.note,synthetic:true,start:panel.start,end:panel.end,observations:panel.n_obs},
    allocation:{method:"fixed equal weight",assets:panel.assets,weight_each:1/panel.assets.length,
      rebalance:"each observation",costs:"omitted",uses_future_optimized_weights:false},
    settings:{alpha,window,horizon_observations:1,loss_sign:"positive = loss",quantile:"inverse empirical CDF",expected_shortfall:"fractional upper-tail mass"},
    coverage:coverageDiagnostics(forecasts,alpha),scores:forecastScores(forecasts,alpha),
    forecasts,drawdown_range:"entire synthetic panel, including training",drawdown_episodes:drawdownEpisodes(series)};
}
