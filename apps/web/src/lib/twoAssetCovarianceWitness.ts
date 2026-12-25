/** Independent analytic two-asset certificate on verified synthetic panels only. */
import {equalWeightSeries,type ReturnPanel} from "./riskForecast";
import {panelPin} from "./executionRecipe";
import type {RiskSet} from "./data";
export const COV_REVISION="421b261aa935204d34f65821219171085def2ae9";
const root="https://github.com/Rameshwor34/quantai/blob/"+COV_REVISION+"/";
export const COV_SOURCE=root+"src/quantai/portfolio/covariance_stability.py";
export const COV_REPORT=root+"reports/extension_800_milestones.md";
export const ESTIMATORS=[{value:"sample_ddof1",label:"Sample (ddof 1)"},{value:"diagonal",label:"Diagonal (sample variances)"},{value:"eigenfloor",label:"1% mean-eigenvalue floor"}] as const;
export type Estimator=typeof ESTIMATORS[number]["value"];
export const BOUNDS=[{value:"long_only",label:"Long-only [0,1]",lo:0,hi:1},{value:"bounded",label:"Both weights [0.3,0.7]",lo:.3,hi:.7}] as const;
export type BoundId=typeof BOUNDS[number]["value"];
export type Matrix={aa:number;ab:number;bb:number};
type Pair=[number,number];
function quad(c:Matrix,w:Pair){return c.aa*w[0]**2+2*c.ab*w[0]*w[1]+c.bb*w[1]**2;}
function matrixProduct(c:Matrix,w:Pair):Pair{return [c.aa*w[0]+c.ab*w[1],c.ab*w[0]+c.bb*w[1]];}
function boundFor(id:BoundId){const b=BOUNDS.find(b=>b.value===id);if(!b)throw new Error("Unknown two-asset bound.");return b;}
function eig(c:Matrix){
  if(![c.aa,c.ab,c.bb].every(Number.isFinite))throw new Error("Nonfinite symmetric covariance.");
  const center=(c.aa+c.bb)/2,radius=Math.hypot((c.aa-c.bb)/2,c.ab);
  let low=center-radius,high=center+radius;
  const scale=Math.max(Math.abs(low),Math.abs(high),1e-30);
  if(low< -1e-10*scale)throw new Error("Materially non-PSD covariance.");
  let matrix={...c};
  if(low<0){
    if(high<=0){matrix={aa:0,ab:0,bb:0};high=0;}
    else{
      const gap=high-low,p={aa:(high-c.aa)/gap,ab:-c.ab/gap,bb:(high-c.bb)/gap};
      matrix={aa:c.aa-low*p.aa,ab:c.ab-low*p.ab,bb:c.bb-low*p.bb};
    }
    low=0;
  }
  const gap=high-low;
  const projectorLow=gap>0?{aa:(high-matrix.aa)/gap,ab:-matrix.ab/gap,bb:(high-matrix.bb)/gap}:null;
  return {matrix,low,high,projectorLow};
}
export function covarianceDiagnostics(c:Matrix){
  const {matrix,low,high}=eig(c),trace=low+high,tol=1e-10*high;
  const rank=high>0?Number(low>tol)+Number(high>tol):0;
  const shares=trace>0?[low,high].filter(v=>v>0).map(v=>v/trace):[];
  return {trace,min_eigenvalue:low,max_eigenvalue:high,numerical_rank:rank,effective_rank_entropy:shares.length?Math.exp(-shares.reduce((s,v)=>s+v*Math.log(v),0)):null,
    condition_number:rank===2?high/low:null,singular_at_relative_tolerance:rank<2,frobenius_norm:Math.hypot(matrix.aa,matrix.bb,Math.SQRT2*matrix.ab)};
}
export function sampleCovariance(a:readonly number[],b:readonly number[]):Matrix{
  if(!Array.isArray(a)||!Array.isArray(b)||a.length!==b.length||a.length<2||a.length>150||a.some(v=>!Number.isFinite(v))||b.some(v=>!Number.isFinite(v)))throw new Error("Finite aligned covariance observations required (2–150).");
  const n=a.length,am=a.reduce((s,v)=>s+v,0)/n,bm=b.reduce((s,v)=>s+v,0)/n;
  let aa=0,ab=0,bb=0;
  for(let i=0;i<n;i++){const x=a[i]-am,y=b[i]-bm;aa+=x*x;ab+=x*y;bb+=y*y;}
  return eig({aa:aa/(n-1),ab:ab/(n-1),bb:bb/(n-1)}).matrix;
}
export function covarianceEstimates(c:Matrix):Record<Estimator,Matrix>{
  const e=eig(c),m=e.matrix,floor=.01*(e.low+e.high)/2;
  let floored={...m};
  if(e.low<floor&&e.projectorLow){const bump=floor-e.low,p=e.projectorLow;floored={aa:m.aa+bump*p.aa,ab:m.ab+bump*p.ab,bb:m.bb+bump*p.bb};}
  return {sample_ddof1:m,diagonal:{aa:m.aa,ab:0,bb:m.bb},eigenfloor:eig(floored).matrix};
}
export function certifiedTwoAsset(c:Matrix,boundId:BoundId){
  const {matrix,low,high}=eig(c),{lo,hi}=boundFor(boundId),scale=(low+high)/2;
  if(scale===0)return {weights:[.5,.5] as Pair,variance:0,supporting_plane_lower_bound:0,absolute_gap:0,scaled_gap:0,max_weight_residual:0,scale_mean_eigenvalue:0,status:"zero covariance; any feasible weight optimal"};
  const s={aa:matrix.aa/scale,ab:matrix.ab/scale,bb:matrix.bb/scale},curvature=s.aa+s.bb-2*s.ab;
  if(curvature< -1e-10)throw new Error("Materially negative variance curvature.");
  const candidates=curvature>0?[(s.bb-s.ab)/curvature]:[.5,lo,hi];
  const weights=candidates.map(a=>{const w=Math.max(lo,Math.min(hi,a));return [w,1-w] as Pair;}).sort((a,b)=>quad(s,a)-quad(s,b))[0];
  const [a,b]=weights,f=quad(s,weights),g=matrixProduct(s,weights).map(x=>2*x) as Pair;
  const linear=(w:number)=>g[0]*w+g[1]*(1-w);
  const lower=f+Math.min(linear(lo),linear(hi))-linear(a),gap=f-lower;
  const residual=Math.max(Math.abs(a+b-1),lo-a,lo-b,a-hi,b-hi,0);
  if(residual>1e-8||gap< -1e-10||gap>1e-7||!Number.isFinite(f))throw new Error("Two-asset analytic target failed supporting-plane certificate.");
  return {weights,variance:f*scale,supporting_plane_lower_bound:lower*scale,absolute_gap:gap*scale,scaled_gap:gap,max_weight_residual:residual,scale_mean_eigenvalue:scale,status:"certified numerical optimum (analytic two-asset)"};
}
export function varianceAttribution(c:Matrix,w:Pair){
  const {matrix,low,high,projectorLow}=eig(c);
  if(w.some(v=>!Number.isFinite(v)||v<0)||Math.abs(w[0]+w[1]-1)>1e-8)throw new Error("Long-only unit-sum weights required.");
  const cw=matrixProduct(matrix,w),variance=quad(matrix,w),asset=[w[0]*cw[0],w[1]*cw[1]],scale=Math.max(high,1e-30);
  let groups:{multiplicity:number;eigenvalue_min:number;eigenvalue_max:number;variance_contribution:number;variance_share:number|null}[];
  if(high-low<=1e-10*scale||!projectorLow)groups=[{multiplicity:2,eigenvalue_min:low,eigenvalue_max:high,variance_contribution:variance,variance_share:variance>0?1:null}];
  else{
    const norm=w[0]**2+w[1]**2,lowProjection=quad(projectorLow,w),lowContribution=low*Math.max(0,Math.min(norm,lowProjection)),highContribution=high*Math.max(0,norm-lowProjection);
    groups=[{multiplicity:1,eigenvalue_min:low,eigenvalue_max:low,variance_contribution:lowContribution,variance_share:variance>0?lowContribution/variance:null},{multiplicity:1,eigenvalue_min:high,eigenvalue_max:high,variance_contribution:highContribution,variance_share:variance>0?highContribution/variance:null}];
  }
  const asset_error=Math.abs(asset[0]+asset[1]-variance),spectral_error=Math.abs(groups.reduce((s,g)=>s+g.variance_contribution,0)-variance);
  if(Math.max(asset_error,spectral_error)>1e-10*scale)throw new Error("Euler or grouped spectral variance failed reconciliation.");
  return {variance,asset_variance_contributions:asset,asset_variance_shares:variance>0?asset.map(v=>v/variance):null,negative_asset_contribution_count:asset.filter(v=>v<0).length,spectral_groups:groups,asset_reconciliation_error:asset_error,spectral_reconciliation_error:spectral_error};
}
function heldoutDiagnostic(c:Matrix,w:Pair,a:number[],b:number[]){
  const scalar=a.map((x,i)=>w[0]*x+w[1]*b[i]),mean=scalar.reduce((s,v)=>s+v,0)/scalar.length;
  const actual=scalar.reduce((s,v)=>s+(v-mean)**2,0)/(scalar.length-1);
  const matrixVar=quad(sampleCovariance(a,b),w),forecast=quad(c,w),residual=Math.abs(actual-matrixVar);
  if(residual>Math.max(1e-15,1e-10*Math.abs(actual)))throw new Error("Held-out scalar and quadratic variance mismatch.");
  return {observations:scalar.length,forecast_variance:forecast,heldout_sample_variance:actual,heldout_quadratic_variance:matrixVar,scalar_matrix_residual:residual,signed_forecast_minus_heldout:forecast-actual,heldout_over_forecast:forecast>0?actual/forecast:null,hindsight_only:true};
}
export function evaluateTwoAssetCovariance(panel:ReturnPanel,expected:RiskSet,assetA:string,assetB:string,bound:BoundId){
  const pin=panelPin(expected.id);equalWeightSeries(panel,expected); // verifies aligned dates/assets and finite returns
  boundFor(bound);
  if(assetA===assetB||!expected.assets.includes(assetA)||!expected.assets.includes(assetB))throw new Error("Select two distinct labels from the verified synthetic panel.");
  if(panel.dates.length<150)throw new Error("Need 120 prior plus 30 held-out observations.");
  const a=panel.returns[assetA].slice(-150),b=panel.returns[assetB].slice(-150);
  const matrices=covarianceEstimates(sampleCovariance(a.slice(0,120),b.slice(0,120)));
  const estimates=Object.fromEntries(ESTIMATORS.map(e=>{
    const covariance=matrices[e.value],diagnostics=covarianceDiagnostics(covariance),certificate=certifiedTwoAsset(covariance,bound);
    return [e.value,{covariance,diagnostics,certificate,attribution:varianceAttribution(covariance,certificate.weights),heldout:heldoutDiagnostic(covariance,certificate.weights,a.slice(120),b.slice(120))}];
  })) as Record<Estimator,{covariance:Matrix;diagnostics:ReturnType<typeof covarianceDiagnostics>;certificate:ReturnType<typeof certifiedTwoAsset>;attribution:ReturnType<typeof varianceAttribution>;heldout:ReturnType<typeof heldoutDiagnostic>}>;
  const d=panel.dates.slice(-150);
  return {source:{panel:pin,assets:[assetA,assetB],train_start:d[0],train_end:d[119],heldout_start:d[120],heldout_end:d[149],training_observations:120,heldout_observations:30},bounds:boundFor(bound),estimates};
}
export type CovarianceResult=ReturnType<typeof evaluateTwoAssetCovariance>;
export function covarianceWitnessText(result:CovarianceResult,estimator:Estimator){
  if(!ESTIMATORS.some(e=>e.value===estimator))throw new Error("Unknown estimator.");
  return JSON.stringify({schema:"quantai-two-asset-covariance-witness-v1",source_revision:COV_REVISION,source_implementation:COV_SOURCE,source_study:COV_REPORT,numeric_export_significant_digits:12,selected_estimator:estimator,...result,
    scope:"Analytic two-asset fixed-target synthetic diagnostic; sample/diagonal/eigenfloor only, not the full M800 SLSQP/Ledoit-Wolf study. Prior-only covariance and held-out hindsight sample variance in squared-return per-observation units. No raw returns, trading, return forecast, real investment or method-selection claim."},(_key,v)=>typeof v==="number"&&!Number.isInteger(v)?Number(v.toPrecision(12)):v,2)+"\n";
}
