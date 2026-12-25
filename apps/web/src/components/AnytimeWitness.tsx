"use client";
import {useMemo,useState} from "react";
import {Badge,Button,EvidenceTable,Panel,Select} from "@/components/Ui";
import {ALPHA,ANYTIME_REVISION,ANYTIME_SOURCE,ANYTIME_REPORT,HORIZON,LOOKS,METHODS,REGIMES,prefixWitness,anytimeWitnessText,type Regime,type AnytimeResult} from "@/lib/anytimeWitness";

const fmt=(v:number|null)=>v===null?"unavailable":v.toPrecision(6);
function MonitoringChart({result}:{result:AnytimeResult}){
  const score=(p:number)=>-Math.log10(p);
  const max=Math.max(3,...result.rows.flatMap(r=>[score(r.mixture_anytime_p),score(r.adaptive_anytime_p),r.scheduled_look_p===null?0:score(r.scheduled_look_p)]));
  const x=(n:number)=>24+n/HORIZON*292,y=(v:number)=>164-v/max*144;
  const line=(key:"mixture_anytime_p"|"adaptive_anytime_p")=>result.rows.map(r=>x(r.ordinal)+","+y(score(r[key]))).join(" ");
  return <div className="mt-3 rounded border border-white/10 p-2">
    <p className="text-xs text-mist">Ordinal monitoring evidence (−log10 p)</p>
    <p className="mt-1 text-xs text-muted">Fixed x-axis 0–400; only revealed prefix is plotted. Larger score means smaller p. Circles are actual scheduled binomial looks, not intermediate tests.</p>
    <svg viewBox="0 0 340 194" className="mt-2 w-full" role="img" aria-label="Prefix-only anytime p and scheduled binomial p values on an ordinal axis">
      <path d="M24 20V164H316" fill="none" stroke="#8190a4" strokeWidth=".7"/>
      <line x1="24" x2="316" y1={y(score(ALPHA))} y2={y(score(ALPHA))} stroke="#a8b2c0" strokeDasharray="4 3"/>
      <line x1="24" x2="316" y1={y(score(ALPHA/LOOKS.length))} y2={y(score(ALPHA/LOOKS.length))} stroke="#a8b2c0" strokeDasharray="1 3"/>
      <polyline points={line("mixture_anytime_p")} fill="none" stroke="#49c5b6" strokeWidth="1.8"/>
      <polyline points={line("adaptive_anytime_p")} fill="none" stroke="#e6aa46" strokeWidth="1.5" strokeDasharray="4 2"/>
      {result.rows.filter(r=>r.scheduled_look_p!==null).map(r=><circle key={r.ordinal} cx={x(r.ordinal)} cy={y(score(r.scheduled_look_p!))} r="2.1" fill="#aab9fc"/>)}
      <text x="24" y="177" fontSize="9" fill="currentColor">0</text><text x="153" y="177" fontSize="9" fill="currentColor">200</text><text x="296" y="177" fontSize="9" fill="currentColor">400</text>
      <text x="2" y="164" fontSize="8" fill="currentColor">0</text><text x="2" y="20" fontSize="8" fill="currentColor">{max.toFixed(1)}</text>
    </svg>
    <p className="text-xs text-muted">Teal solid: fixed mixture; amber dashed: adaptive; pale dots: binomial looks; grey dashed/dotted: .05 and .05/16 thresholds respectively. Numeric table below provides displayed-precision values.</p>
  </div>;
}
export default function AnytimeWitness(){
  const [regime,setRegime]=useState<Regime>("iid_null");
  const [prefix,setPrefix]=useState(100);
  const result=useMemo(()=>prefixWitness(regime,prefix),[regime,prefix]);
  const s=result.summary;
  function download(){const url=URL.createObjectURL(new Blob([anytimeWitnessText(result)],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="quantai-synthetic-anytime-prefix.json";a.click();globalThis.setTimeout(()=>URL.revokeObjectURL(url),1000);}
  function advance(){setPrefix(p=>Math.min(HORIZON,(Math.floor(p/25)+1)*25));}
  function reset(){setRegime("iid_null");setPrefix(100);}
  const methodValue=(key:typeof METHODS[number]["key"])=>key==="terminal_binomial"?s.terminal_binomial_p:key==="naive_repeated_binomial"||key==="bonferroni_looks"?s.min_naive_look_p:key==="mixture_e_process"?s.mixture_anytime_p:s.adaptive_anytime_p;
  return <section id="anytime-witness" className="mb-4 scroll-mt-24" aria-label="Fixed synthetic anytime monitoring witness">
    <Panel title="Inspect sequential evidence one prefix at a time" right={<Badge tone="amber">synthetic replicate 0</Badge>} subtitle="One preselected generated path per regime, never a market series, registered result or estimate of empirical false-positive rate.">
      <p className="text-xs text-muted">Fixed 400 signs and 16 looks at 25,50,…,400. Exact one-sided binomial tail at scheduled looks; terminal test only at 400. Naive repeated tests compare every look to .05; Bonferroni uses .05/16. E-processes use predictable stakes and may monitor every ordinal under their conditional null.</p>
      <p className="mt-2 text-xs text-muted">Pinned revision <span className="num break-all">{ANYTIME_REVISION}</span> | <a href={ANYTIME_SOURCE} target="_blank" rel="noopener noreferrer" className="text-money underline">Seed and monitoring source</a> | <a href={ANYTIME_REPORT} target="_blank" rel="noopener noreferrer" className="text-money underline">Separate M680 512-path-per-regime study</a>.</p>
      <div className="mt-3 grid gap-3 sm:grid-cols-2"><Select label="Fixed synthetic regime" value={regime} options={REGIMES.map(r=>({value:r.value,label:r.label}))} onChange={setRegime}/><label className="block text-xs text-muted">Revealed prefix (observations): <span className="num text-mist">{prefix}</span><input type="range" min={0} max={400} step={1} value={prefix} onChange={e=>{const n=Number(e.target.value);if(Number.isSafeInteger(n)&&n>=0&&n<=400)setPrefix(n);}} className="mt-2 block w-full" aria-valuetext={prefix+" observations revealed"}/></label></div>
      <div className="mt-3 flex flex-wrap gap-2"><Button disabled={prefix===HORIZON} onClick={advance}>Advance to next planned look</Button><Button variant="ghost" onClick={reset}>Reset anytime witness</Button><Button onClick={download}>Download prefix evidence JSON</Button></div>
      <p role="status" aria-live="polite" className="mt-2 text-xs text-muted">Revealed {prefix} of 400; {s.positive_count} positive / {s.negative_count} negative signs. Last scheduled look {s.last_scheduled_look??"unavailable"}, p {fmt(s.last_scheduled_p)}. {prefix<400?"Terminal test unavailable until 400.":"Terminal test available at 400."}</p>
      <div className="mt-3 rounded border border-white/10 p-3 text-xs text-muted">
        <Badge tone={result.regime.valid?"teal":"amber"}>{result.regime.valid?"Conditional null holds by design":"Conditional null does not hold"}</Badge><p className="mt-2">{result.regime.description}</p>
        <p className="mt-2">E[X | past] ≤ 0 and predictable λ in [0,1] ensure E[1+λX | past] ≤ 1. Fixed mixture averages four products with λ .05/.10/.20/.40; adaptive λ is the previous mean clipped to [0,.5], first bet zero. Anytime p is exp(−running maximum log e), not simply reciprocal current e. Marginal zero alone is insufficient.</p>
      </div>
      <MonitoringChart result={result}/>
      <div className="mt-3 overflow-x-auto" role="region" aria-label="Prefix monitoring decision table" tabIndex={0}><table className="data"><caption className="sr-only">Prefix-only monitoring p values, thresholds and first crossing</caption><thead><tr><th scope="col">Fixed method</th><th scope="col">Prefix p summary</th><th scope="col">Threshold</th><th scope="col">First crossing</th></tr></thead><tbody>{METHODS.map(m=><tr key={m.key}><th scope="row">{m.label}</th><td className="num">{fmt(methodValue(m.key))}</td><td className="num">{fmt(m.threshold)}</td><td>{s.first_crossing[m.key]??(m.key==="terminal_binomial"&&prefix<400?"unavailable":"not crossed")}</td></tr>)}</tbody></table></div>
      <p className="mt-2 text-xs text-muted">For naive/Bonferroni rows, the p summary is the minimum of revealed scheduled looks, not an adjusted p-value. Current mixture e {fmt(Math.exp(s.mixture_log_e))}; current adaptive e {fmt(Math.exp(s.adaptive_log_e))}. These current products can decrease, while anytime p is monotone nonincreasing.</p>
      <EvidenceTable title="Reveal exact prefix quantities (no future signs)" columns={["Ordinal","Positive count","Scheduled p","Mixture log e","Adaptive log e","Mixture anytime p","Adaptive anytime p","Predictable adaptive bet"]} rows={result.rows.map(r=>[String(r.ordinal),String(r.positive_count),fmt(r.scheduled_look_p),fmt(r.mixture_log_e),fmt(r.adaptive_log_e),fmt(r.mixture_anytime_p),fmt(r.adaptive_anytime_p),fmt(r.adaptive_bet)])}/>
      <p className="mt-3 text-xs text-muted">Do not choose methods or change the planned looks after seeing the path. No crossing does not establish the null; a crossing in the deliberately invalid sticky Markov regime is not a valid conditional-null false-positive observation. The 512-path study was separate, with per-cell Monte Carlo uncertainty. This export rounds noninteger numeric values to 12 significant digits; last-digit differences between numerical runtimes remain possible and contains only revealed prefix aggregate quantities and no future signs or raw market data.</p>
    </Panel>
  </section>;
}
