import {panelPin} from "./executionRecipe";
import {equalWeightSeries,historicalLossTail,type ReturnPanel} from "./riskForecast";
import type {RiskSet} from "./data";

export const MISSING_REVISION="e4ef87a616287e380884b8195add51f40a999598";
export const MISSING_SOURCE="https://github.com/Rameshwor34/quantai/blob/"+MISSING_REVISION+"/src/quantai/portfolio/missing_tail_bounds.py";
export const MASKS=["intermittent_first_asset","all_asset_block","seeded_scattered"] as const;
export type Mask=typeof MASKS[number];
export const SUPPORTS={wide:[-1,1],narrow:[-.25,.25],tight_stress:[-.001,.001]} as const;
export type Support=keyof typeof SUPPORTS;
const ALPHA=.95;
type Pair=[number,number];
type LossRow={date:string;lo:number;hi:number;missing:number};
// Seed 42, NumPy default_rng choice without replacement. Ordinal indices only.
export const SCATTER:Record<number,readonly number[]>={
  8: [6, 29, 34, 38, 54, 58, 67, 70, 72, 74, 77, 78, 85, 87, 106, 107, 115, 128, 130, 134, 141, 144, 153, 166, 168, 183, 192, 202, 205, 218, 229, 236, 256, 262, 265, 282, 287, 289, 294, 304, 310, 316, 322, 327, 331, 339, 352, 355, 359, 361, 375, 376, 381, 384, 392, 394, 406, 411, 416, 417, 418, 424, 426, 427, 433, 435, 436, 442, 460, 470, 471, 477, 505, 516, 524, 530, 531, 532, 535, 536, 540, 542, 567, 574, 582, 586, 596, 598, 600, 601, 609, 611, 614, 623, 626, 631, 633, 650, 652, 653, 654, 657, 658, 674, 694, 701, 705, 706, 720, 722, 724, 725, 730, 732, 733, 739, 749, 754, 755, 763, 765, 771, 778, 799, 804, 807, 809, 818, 836, 843, 851, 874, 886, 887, 901, 904, 936, 938, 940, 944, 945, 950, 952, 959],
  10: [8, 27, 35, 40, 42, 47, 67, 68, 72, 83, 88, 90, 91, 97, 104, 107, 126, 130, 132, 142, 148, 156, 159, 166, 175, 177, 190, 193, 198, 206, 207, 208, 224, 239, 249, 267, 273, 279, 293, 313, 321, 329, 344, 346, 351, 353, 362, 377, 381, 386, 390, 397, 402, 403, 421, 431, 443, 445, 449, 465, 468, 473, 475, 481, 483, 484, 495, 501, 505, 506, 510, 511, 520, 521, 532, 535, 538, 542, 552, 572, 573, 584, 588, 595, 601, 620, 629, 637, 645, 646, 647, 650, 656, 660, 669, 673, 695, 697, 712, 716, 724, 729, 736, 737, 742, 744, 748, 749, 751, 760, 763, 774, 778, 785, 787, 790, 796, 802, 805, 813, 814, 816, 832, 851, 858, 862, 868, 872, 875, 878, 879, 880, 883, 886, 894, 896, 903, 907, 918, 919, 920, 923, 924, 933, 936, 953, 960, 965, 967, 979, 984, 995, 997, 1001, 1006, 1034, 1035, 1048, 1052, 1059, 1076, 1079, 1081, 1112, 1128, 1133, 1140, 1141, 1156, 1160, 1161, 1162, 1163, 1170, 1176, 1183, 1188, 1191, 1193, 1194],

};
export function maskRows(n:number,mask:Mask){
  if(![8,10].includes(n)||!MASKS.includes(mask))throw Error("Unknown fixed missingness protocol.");
  const scatter=new Set(SCATTER[n]);
  return Array.from({length:120},(_,i)=>Array.from({length:n},(_,j)=>mask==="intermittent_first_asset"?i%4===0&&j===0:mask==="all_asset_block"?i>=36&&i<48:scatter.has(i*n+j)));
}
function mean(x:number[]){return x.reduce((s,v)=>s+v,0)/x.length;}
export function lossBounds(observed:(number|null)[][],dates:string[],support:Pair):LossRow[]{
  const [a,b]=support;
  if(!Number.isFinite(a)||!Number.isFinite(b)||a< -1||a>b||!observed.length||dates.length!==observed.length||!observed[0].length)throw Error("Invalid partial return support or shape.");
  const n=observed[0].length;
  return observed.map((row,i)=>{
    if(row.length!==n||row.some(v=>v!==null&&(!Number.isFinite(v)||v< -1)))throw Error("Invalid observed return.");
    const lo=-mean(row.map(v=>v??b)),hi=-mean(row.map(v=>v??a));
    if(!Number.isFinite(lo)||!Number.isFinite(hi)||lo>hi)throw Error("Invalid loss intervals.");
    return {date:dates[i],lo,hi,missing:row.filter(v=>v===null).length};
  });
}
export function summarizeBounds(rows:LossRow[],v:number,e:number,alpha=ALPHA){
  if(!rows.length||!Number.isFinite(v)||!Number.isFinite(e)||e<v||!(alpha>0&&alpha<1)||rows.some(r=>!Number.isFinite(r.lo)||!Number.isFinite(r.hi)||r.lo>r.hi))throw Error("Invalid fixed forecast or loss intervals.");
  const lower=historicalLossTail(rows.map(r=>-r.lo),alpha),upper=historicalLossTail(rows.map(r=>-r.hi),alpha);
  const pin=(l:number)=>Math.max(alpha*(l-v),(alpha-1)*(l-v));
  const moment=(l:number)=>e-v-Math.max(l-v,0)/(1-alpha);
  const fz=(l:number)=>Math.max(l-v,0)/((1-alpha)*e)+v/e+Math.log(e)-1;
  const count=(test:(r:LossRow)=>boolean)=>rows.filter(test).length;
  const avg=(f:(r:LossRow)=>number)=>mean(rows.map(f));
  return {signed_var_bounds:[lower.var,upper.var] as Pair,signed_es_bounds:[lower.es,upper.es] as Pair,
    var_identification_width:upper.var-lower.var,es_identification_width:upper.es-lower.es,
    strict_exceedance_count_bounds:[count(r=>r.lo>v),count(r=>r.hi>v)] as Pair,
    weak_exceedance_count_bounds:[count(r=>r.lo>=v),count(r=>r.hi>=v)] as Pair,
    tie_count_bounds:[count(r=>r.lo===v&&r.hi===v),count(r=>r.lo<=v&&r.hi>=v)] as Pair,
    mean_pinball_bounds:[avg(r=>pin(Math.max(r.lo,Math.min(v,r.hi)))),avg(r=>Math.max(pin(r.lo),pin(r.hi)))] as Pair,
    mean_es_identification_moment_bounds:[avg(r=>moment(r.hi)),avg(r=>moment(r.lo))] as Pair,
    mean_fz0_bounds:e>0?[avg(r=>fz(r.lo)),avg(r=>fz(r.hi))] as Pair:null};
}
export function evaluateMissingTail(panel:ReturnPanel,expected:RiskSet,mask:Mask,support:Support,reveal=false){
  equalWeightSeries(panel,expected);
  if(!Object.prototype.hasOwnProperty.call(SUPPORTS,support)||panel.n_obs<240)throw Error("Unknown fixed support or insufficient observations.");
  const dates=panel.dates.slice(-240),assets=panel.assets,n=assets.length;
  const train=dates.slice(0,120).map((_,i)=>mean(assets.map(a=>panel.returns[a][panel.n_obs-240+i])));
  const prior=historicalLossTail(train,ALPHA),masks=maskRows(n,mask);
  const partial=masks.map((row,i)=>row.map((missing,j)=>missing?null:panel.returns[assets[j]][panel.n_obs-120+i]));
  const box:Pair=[...SUPPORTS[support]],rows=lossBounds(partial,dates.slice(120),box);
  const bounds=summarizeBounds(rows,prior.var,prior.es);
  const cc=rows.filter(r=>r.missing===0),complete_case=cc.length?{n:cc.length,...historicalLossTail(cc.map(r=>-r.lo),ALPHA)}:null;
  let truth=null;
  if(reveal){
    const full=masks.map((row,i)=>row.map((_,j)=>panel.returns[assets[j]][panel.n_obs-120+i]));
    const losses=full.map(row=>-mean(row)),actual=summarizeBounds(losses.map((l,i)=>({date:rows[i].date,lo:l,hi:l,missing:0})),prior.var,prior.es);
    const violations=full.reduce((sum,row,i)=>sum+row.filter((v,j)=>masks[i][j]&&(v<box[0]||v>box[1])).length,0);
    const outside=losses.filter((l,i)=>l<rows[i].lo-1e-10||l>rows[i].hi+1e-10).length;
    const scalars=Object.entries(actual).filter(([k])=>k.endsWith("_bounds")).map(([k,p])=>[p,bounds[k as keyof typeof bounds]] as const);
    const contained=scalars.every(([p,b])=>p===null?b===null:Array.isArray(p)&&Array.isArray(b)&&p[0]>=b[0]-1e-9&&p[0]<=b[1]+1e-9);
    if(!violations&&(outside||!contained))throw Error("Valid-support truth violates identification.");
    truth={support_valid:violations===0,missing_truth_outside_support_cells:violations,portfolio_loss_rows_outside_bounds:outside,all_scalar_metrics_contained:contained,containment_claim_applicable:violations===0,
      metrics:Object.fromEntries(Object.entries(actual).filter(([k])=>k.endsWith("_bounds")).map(([k,p])=>[k,Array.isArray(p)?p[0]:null]))};
  }
  const report={schema:"quantai.synthetic-missing-tail.v1",revision:MISSING_REVISION,source:{panel:panelPin(panel.id),train_start:dates[0],train_end:dates[119],heldout_start:dates[120],heldout_end:dates[239]},settings:{mask,support,missing_return_support:box,alpha:ALPHA,allocation:"fixed equal weight, before costs",support_assumption:"independent rectangular missing cells only; not learned",loss_sign:"positive loss",training_n:120,heldout_n:120},prior,
    masked_cells:rows.reduce((s,r)=>s+r.missing,0),rows_with_missing:rows.filter(r=>r.missing>0).length,all_assets_missing_rows:rows.filter(r=>r.missing===n).length,mean_daily_loss_interval_width:mean(rows.map(r=>r.hi-r.lo)),bounds,complete_case,truth};
  return {report,rows};
}
export function missingTailText(report:ReturnType<typeof evaluateMissingTail>["report"]){
  return JSON.stringify(report,(_,v)=>typeof v==="number"&&!Number.isInteger(v)?Number(v.toPrecision(12)):v,2)+"\n";
}
