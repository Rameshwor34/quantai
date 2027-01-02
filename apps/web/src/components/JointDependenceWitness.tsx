"use client";
import {useMemo,useState} from "react";
import {Badge,Button,Panel,Select} from "@/components/Ui";
import {TRUE_RHOS,FORECAST_RHOS,PORTFOLIOS,JOINT_REVISION,JOINT_SOURCE,JOINT_REPORT,jointDependence,jointWitnessText,type TrueRho,type ForecastRho,type PortfolioId} from "@/lib/jointDependenceWitness";

const n=(v:number)=>v.toFixed(6);
const pct=(v:number)=>(v*100).toFixed(4)+"%";
const signed=(v:number)=>(v>=0?"+":"")+v.toFixed(6);
export default function JointDependenceWitness(){
  const [truth,setTruth]=useState<TrueRho>(.6);
  const [forecast,setForecast]=useState<ForecastRho>(0);
  const [portfolio,setPortfolio]=useState<PortfolioId>("equal_weight");
  const selected=useMemo(()=>jointDependence(truth,forecast,portfolio),[truth,forecast,portfolio]);
  const rows=useMemo(()=>FORECAST_RHOS.map(r=>jointDependence(truth,r,portfolio)),[truth,portfolio]);
  const contrasts=useMemo(()=>PORTFOLIOS.map(p=>jointDependence(truth,forecast,p.value)),[truth,forecast]);
  function reset(){setTruth(.6);setForecast(0);setPortfolio("equal_weight");}
  function download(){const url=URL.createObjectURL(new Blob([jointWitnessText(truth,forecast,portfolio)],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="quantai-analytic-joint-gaussian-witness.json";a.click();globalThis.setTimeout(()=>URL.revokeObjectURL(url),1000);}
  const t=selected.tail;
  return <section id="joint-dependence-witness" className="mb-4 scroll-mt-24" aria-label="Analytic synthetic Gaussian joint dependence witness">
    <Panel title="Identical marginal forecasts, different joint portfolio tails" right={<Badge tone="amber">population-known synthetic</Badge>} subtitle="Four-dimensional zero-mean unit-variance Gaussian equicorrelation. Independent analytic witness, not the separate M840 finite-ensemble simulation. No market observations or trading.">
      <p className="text-xs text-muted">All true and forecast marginals are N(0,1), hence central marginal 90% coverage is the same by construction. Dependence alone changes portfolio variance, proper joint forecast regret and true breach probability. Loss is minus a fixed weighted Gaussian outcome, in standardized synthetic units.</p>
      <p className="mt-2 text-xs text-muted">Pinned revision <span className="num break-all">{JOINT_REVISION}</span> | <a href={JOINT_SOURCE} target="_blank" rel="noopener noreferrer" className="text-money underline">Source Gaussian covariance and tail methods</a> | <a href={JOINT_REPORT} target="_blank" rel="noopener noreferrer" className="text-money underline">Separate M840 multi-panel/ensemble study</a>.</p>
      <div className="mt-3 grid gap-3 sm:grid-cols-3"><Select label="Known true correlation" value={truth} options={TRUE_RHOS.map(v=>({value:v,label:String(v)}))} onChange={setTruth}/><Select label="Forecast correlation" value={forecast} options={FORECAST_RHOS.map(v=>({value:v,label:String(v)}))} onChange={setForecast}/><Select label="Fixed synthetic weight contrast" value={portfolio} options={PORTFOLIOS.map(p=>({value:p.value,label:p.label}))} onChange={setPortfolio}/></div>
      <p role="status" aria-live="polite" className="mt-2 text-xs text-muted">True rho {truth}, forecast rho {forecast}, fixed weights [{selected.weights.join(", ")}]. True breach probability {pct(t.known_breach_probability)} vs nominal 5%.</p>
      <h3 className="mt-4 text-sm font-medium text-mist">Selected analytic Gaussian comparison</h3>
      <div className="mt-2 overflow-x-auto" role="region" aria-label="True versus forecast joint covariance and risk" tabIndex={0}><table className="data"><caption className="sr-only">Known true and forecast analytic covariance eigenvalues and portfolio risk</caption><thead><tr><th scope="col">Quantity</th><th scope="col">True</th><th scope="col">Forecast</th></tr></thead><tbody>
        {([["Marginal variance","1","1"],["Common eigenvalue",n(selected.true_covariance.eigenvalues.common),n(selected.forecast_covariance.eigenvalues.common)],["Orthogonal eigenvalue (×3)",n(selected.true_covariance.eigenvalues.orthogonal),n(selected.forecast_covariance.eigenvalues.orthogonal)],["Portfolio variance",n(t.true_variance),n(t.forecast_variance)],["95% VaR",n(t.true_var),n(t.forecast_var)],["95% expected shortfall",n(t.true_es),n(t.forecast_es)]] as const).map(([label,a,b])=><tr key={label}><th scope="row">{label}</th><td className="num">{a}</td><td className="num">{b}</td></tr>)}
      </tbody></table></div>
      <p className="mt-3 text-xs text-muted">Equicorrelation eigenvalues: 1+3ρ and 1−ρ with multiplicity 3 (strict positive-definite here). Portfolio variance = (1−ρ)Σwᵢ²+ρ(Σwᵢ)². VaR = σΦ⁻¹(.95), ES = σφ(Φ⁻¹(.95))/.05. JS uses bounded normal-tail quadrature/inversion, not generated observations.</p>
      <h3 className="mt-4 text-sm font-medium text-mist">All fixed forecasts at the same true dependence</h3>
      <div className="mt-2 overflow-x-auto" role="region" aria-label="Joint regret and tail risk by forecast correlation" tabIndex={0}><table className="data"><caption className="sr-only">Population-known regret and tail risk, same marginal distributions for all candidates</caption><thead><tr>{["Forecast rho","Known KL regret","Known variogram regret","Forecast VaR","Forecast ES","VaR error","ES error","True breach probability"].map(v=><th scope="col" key={v}>{v}</th>)}</tr></thead><tbody>{rows.map(r=><tr key={r.forecast_rho}><th scope="row">{r.forecast_rho}{r.forecast_rho===forecast?" (selected)":""}</th><td className="num">{n(r.known_kl_regret)}</td><td className="num">{n(r.known_variogram_regret)}</td><td className="num">{n(r.tail.forecast_var)}</td><td className="num">{n(r.tail.forecast_es)}</td><td className="num">{signed(r.tail.var_error)}</td><td className="num">{signed(r.tail.es_error)}</td><td className="num">{pct(r.tail.known_breach_probability)}</td></tr>)}</tbody></table></div>
      <p className="mt-2 text-xs text-muted">Known KL is expected joint Gaussian log-score regret, true || forecast; known variogram regret is squared difference of E|Xi−Xj|, p=1. Matched dependence has zero regret. Not empirical log score, energy score, simulated breach counts or confidence intervals.</p>
      <h3 className="mt-4 text-sm font-medium text-mist">Same selected dependence, opposite weight geometry</h3>
      <div className="mt-2 overflow-x-auto" role="region" aria-label="Equal-weight versus zero-net contrast analytic risk" tabIndex={0}><table className="data"><caption className="sr-only">Selected correlation mismatch across two predeclared synthetic weight contrasts</caption><thead><tr>{["Fixed weights","True VaR","Forecast VaR","True ES","Forecast ES","True breach probability"].map(v=><th scope="col" key={v}>{v}</th>)}</tr></thead><tbody>{contrasts.map(r=><tr key={r.portfolio}><th scope="row">{PORTFOLIOS.find(p=>p.value===r.portfolio)?.label}</th><td className="num">{n(r.tail.true_var)}</td><td className="num">{n(r.tail.forecast_var)}</td><td className="num">{n(r.tail.true_es)}</td><td className="num">{n(r.tail.forecast_es)}</td><td className="num">{pct(r.tail.known_breach_probability)}</td></tr>)}</tbody></table></div>
      <div className="mt-3 space-y-2" role="group" aria-label="Selected true breach probability contrast">
        {contrasts.map(r=><div key={r.portfolio} className="rounded border border-white/10 p-2"><p className="text-xs text-muted">{PORTFOLIOS.find(p=>p.value===r.portfolio)?.label}: {pct(r.tail.known_breach_probability)}</p><div className="relative mt-2 h-3 rounded bg-white/5" aria-hidden="true"><span className="absolute inset-y-0 bg-money" style={{width:(r.tail.known_breach_probability*100)+"%"}}/><span className="absolute inset-y-0 w-px bg-white" style={{left:"5%"}}/></div></div>)}
        <p className="text-xs text-muted">Shared probability axis 0–100%; white line nominal 5%. Analytic probability under stipulated true covariance, not realized frequency.</p>
      </div>
      <div className="mt-3 flex flex-wrap gap-2"><Button variant="ghost" onClick={reset}>Reset joint dependence witness</Button><Button onClick={download}>Download analytic joint witness JSON</Button></div>
      <p className="mt-3 text-xs text-muted">Dependence misspecification can make one weight geometry understate tail risk and the other overstate it. No weight optimization, real return forecast, investment recommendation, finite-ensemble inference or market selection. Export contains analytic aggregate values only, with 12-significant-digit noninteger precision; numerical runtime last digits may differ.</p>
    </Panel>
  </section>;
}
