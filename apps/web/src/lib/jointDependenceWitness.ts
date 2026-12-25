/** Population-known Gaussian dependence witness; no ensemble or market observations. */
export const JOINT_REVISION="99157942d3a76a435b659b1dd82efc937dfa0730";
const root="https://github.com/Rameshwor34/quantai/blob/"+JOINT_REVISION+"/";
export const JOINT_SOURCE=root+"src/quantai/validate/joint_forecast_dependence.py";
export const JOINT_REPORT=root+"reports/extension_840_milestones.md";
export const TRUE_RHOS=[0,.6] as const, FORECAST_RHOS=[0,.6,.9] as const;
export type TrueRho=typeof TRUE_RHOS[number];
export type ForecastRho=typeof FORECAST_RHOS[number];
export const PORTFOLIOS=[
  {value:"equal_weight",label:"Equal-weight",weights:[.25,.25,.25,.25]},
  {value:"zero_net_contrast",label:"Zero-net contrast (not executable trade)",weights:[.5,-.5,0,0]},
] as const;
export type PortfolioId=typeof PORTFOLIOS[number]["value"];
export const DIM=4,TAIL=.05,MARGINAL_COVERAGE=.9;
const normalPdf=(x:number)=>Math.exp(-x*x/2)/Math.sqrt(2*Math.PI);
/** Adaptive Simpson integration over [x,12]; omitted normal tail beyond 12 < 2e-33. */
export function normalSurvival(x:number):number{
  if(!Number.isFinite(x)||Math.abs(x)>8)throw new Error("Normal tail argument outside bounded analytic domain [-8,8].");
  if(x<0)return 1-normalSurvival(-x);
  if(x===0)return .5;
  const simpson=(a:number,b:number,fa:number,fm:number,fb:number)=>(b-a)*(fa+4*fm+fb)/6;
  function integrate(a:number,b:number,fa:number,fm:number,fb:number,whole:number,eps:number,depth:number):number{
    const m=(a+b)/2,l=(a+m)/2,r=(m+b)/2,fl=normalPdf(l),fr=normalPdf(r);
    const left=simpson(a,m,fa,fl,fm),right=simpson(m,b,fm,fr,fb),difference=left+right-whole;
    if(Math.abs(difference)<=15*eps)return left+right+difference/15;
    if(depth===0)throw new Error("Normal tail quadrature did not converge.");
    return integrate(a,m,fa,fl,fm,left,eps/2,depth-1)+integrate(m,b,fm,fr,fb,right,eps/2,depth-1);
  }
  const a=x,b=12,m=(a+b)/2,fa=normalPdf(a),fm=normalPdf(m),fb=normalPdf(b);
  return integrate(a,b,fa,fm,fb,simpson(a,b,fa,fm,fb),1e-14,22);
}
export function normalQuantile95(){
  let lo=0,hi=8;
  for(let i=0;i<52;i++){const mid=(lo+hi)/2;if(normalSurvival(mid)>TAIL)lo=mid;else hi=mid;}
  return (lo+hi)/2;
}
const Z95=normalQuantile95();
function covariance(rho:number){
  if(!Number.isFinite(rho)||rho<=-1/3||rho>=1)throw new Error("Equicorrelation must be strictly positive definite.");
  const orthogonal=1-rho,common=1+3*rho;
  return {matrix:Array.from({length:DIM},(_,i)=>Array.from({length:DIM},(_,j)=>i===j?1:rho)),eigenvalues:{common,orthogonal,orthogonal_multiplicity:3},log_determinant:Math.log(common)+3*Math.log(orthogonal)};
}
export function jointDependence(trueRho:TrueRho,forecastRho:ForecastRho,portfolioId:PortfolioId){
  if(!TRUE_RHOS.includes(trueRho)||!FORECAST_RHOS.includes(forecastRho))throw new Error("Unknown fixed true or forecast correlation.");
  const portfolio=PORTFOLIOS.find(p=>p.value===portfolioId);
  if(!portfolio)throw new Error("Unknown fixed synthetic portfolio.");
  const t=covariance(trueRho),f=covariance(forecastRho);
  const traceRatio=t.eigenvalues.common/f.eigenvalues.common+3*t.eigenvalues.orthogonal/f.eigenvalues.orthogonal;
  const kl=Math.max(0,.5*(traceRatio-DIM+f.log_determinant-t.log_determinant));
  const spreadMoment=(rho:number)=>Math.sqrt(2/Math.PI)*Math.sqrt(2*(1-rho));
  const variogram=(spreadMoment(trueRho)-spreadMoment(forecastRho))**2;
  const w:number[]=Array.from(portfolio.weights),sum=w.reduce((a,b)=>a+b,0),squares=w.reduce((a,b)=>a+b*b,0);
  const variance=(rho:number)=>(1-rho)*squares+rho*sum*sum;
  const trueVariance=variance(trueRho),forecastVariance=variance(forecastRho);
  if(trueVariance<=0||forecastVariance<=0)throw new Error("Fixed portfolio variance must be positive.");
  const trueSigma=Math.sqrt(trueVariance),forecastSigma=Math.sqrt(forecastVariance),esMultiplier=normalPdf(Z95)/TAIL;
  const trueVar=trueSigma*Z95,forecastVar=forecastSigma*Z95,trueEs=trueSigma*esMultiplier,forecastEs=forecastSigma*esMultiplier;
  return {true_rho:trueRho,forecast_rho:forecastRho,portfolio:portfolio.value,weights:w,marginal_coverage:MARGINAL_COVERAGE,
    true_covariance:t,forecast_covariance:f,known_kl_regret:kl,known_variogram_regret:variogram,true_spread_moment:spreadMoment(trueRho),forecast_spread_moment:spreadMoment(forecastRho),
    tail:{true_variance:trueVariance,forecast_variance:forecastVariance,true_sigma:trueSigma,forecast_sigma:forecastSigma,normal_quantile:Z95,normal_es_multiplier:esMultiplier,true_var:trueVar,forecast_var:forecastVar,true_es:trueEs,forecast_es:forecastEs,var_error:forecastVar-trueVar,es_error:forecastEs-trueEs,known_breach_probability:normalSurvival(forecastVar/trueSigma),nominal_breach:TAIL}};
}
export function jointWitnessText(trueRho:TrueRho,forecastRho:ForecastRho,portfolio:PortfolioId){
  const selected=jointDependence(trueRho,forecastRho,portfolio);
  return JSON.stringify({schema:"quantai-analytic-joint-gaussian-witness-v1",source_revision:JOINT_REVISION,source_implementation:JOINT_SOURCE,source_study:JOINT_REPORT,numeric_export_significant_digits:12,
    settings:{dimension:DIM,unit_marginal_variance:1,zero_marginal_mean:true,marginal_nominal_coverage:MARGINAL_COVERAGE,tail_probability:TAIL,true_rho:trueRho,forecast_rho:forecastRho,portfolio},
    selected,forecasts:FORECAST_RHOS.map(r=>jointDependence(trueRho,r,portfolio)),other_portfolio:PORTFOLIOS.filter(p=>p.value!==portfolio).map(p=>jointDependence(trueRho,forecastRho,p.value)),
    scope:"Population-known analytic Gaussian equicorrelation witness, no generated observation sample or finite ensemble calculation. Loss is negative fixed weighted Gaussian outcome; standardized synthetic units only. No real market/return forecast, trading, model selection or registered validation."},(_key,value)=>typeof value==="number"&&!Number.isInteger(value)?Number(value.toPrecision(12)):value,2)+"\n";
}
