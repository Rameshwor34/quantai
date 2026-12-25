import {exactKeys,strictAggregateJson} from "./recipeJson";
import {parseRecipe,recipeText,recipeDifferences,type ExecutionRecipe} from "./executionRecipe";
import {parseMineRecipe,mineRecipeText,mineRecipeDifferences,type MineRecipe} from "./mineRecipe";
import {BROWSER_MODEL,type Scenario} from "./mineScenario";
import {RIGS} from "./mine";

const EXECUTION_SCHEMA="quantai.hypothetical-execution-capacity.v1",MINE_SCHEMA="quantai.mine-operating-comparison.v1";
const PANEL_META={
  equity_sectors:{id:"equity_sectors",synthetic:true,start:"2023-02-21",end:"2026-12-31",assets:["Technology","Health Care","Financials","Industrials","Consumer","Energy","Materials","Utilities"],note:"Equal-weight returns of 8 synthetic sector groups (30 synthetic stocks each). Not real market data."},
  crypto_majors:{id:"crypto_majors",synthetic:true,start:"2024-03-29",end:"2026-12-31",assets:["CRY00","CRY01","CRY02","CRY03","CRY04","CRY05","CRY06","CRY07","CRY08","CRY09"],note:"Daily returns of 10 synthetic crypto pairs (365-day year). Not real market data."},
  multi_asset:{id:"multi_asset",synthetic:true,start:"2023-02-21",end:"2026-12-31",assets:["Technology","Health Care","Financials","Industrials","Consumer","Energy","CRY00","CRY01","CRY02","CRY03"],note:"Six synthetic equity sector indices plus four synthetic crypto pairs. Not real market data."},
} as const;
/** SHA-256 of compact JSON date array from each pinned public synthetic panel. */
export const CALENDAR_SHA256={
  crypto_majors:"d550ec26dc2ac8044be78cf1612d6a00372e154531803a82c42eee9c15a7ba59",
  equity_sectors:"2622fc0446d02c731576e42e1eeb1df650441f310e0fd5c2c6f8cbc01d852cc9",
  multi_asset:"2622fc0446d02c731576e42e1eeb1df650441f310e0fd5c2c6f8cbc01d852cc9",
} as const;
const EXECUTION_ASSUMPTIONS={
  allocation:"Fixed equal weights with specified risky allocation; rest target cash.",
  schedule:"End of every K-th observation starting at first; executes before next observation return, then expires.",
  capacity:"Constant assumed dollar ADV and per-observation sigma for each asset, not observed market liquidity.",
  cost:"Fee and half-spread proportional to gross filled dollars; impact = kappa × sigma × |filled| × sqrt(|filled|/ADV).",
  limitations:"All assets eligible, no missing returns, no order-book, intrabar pricing, market feedback, fees beyond assumptions or broker link.",
};
const MINE_RESULT_ASSUMPTIONS={...BROWSER_MODEL,
  uptime:"Idle rig draws zero power; revenue scales by uptime; fixed costs accrue each day.",
  exclusions:"No capital expense, taxes, depreciation, idle power, site-specific cooling/maintenance or live data. Auxiliary power and fixed daily cost are scenario inputs.",
  historical:"Browser recomputation only; does not rerun or alter stored historical Monte Carlo/H4 snapshots."};
const EXEC_PURPOSE="Synthetic scenario research only. Not financial advice or an execution system.";
const MINE_PURPOSE="Hypothetical research only, not investment advice or a forecast.";
type Rec=Record<string,unknown>;
type Side="A"|"B";
type Metric={key:string;label:string;side:Side;unit:string;deltaUnit:string;value:number|null};
type Check={side:Side;scope:string;unit:string;maxResidual:number|null;reportedMaxResidual:number|null;passed:boolean};
interface Common{fileSha256:string;schema:string;classification:string;metrics:Metric[];checks:Check[];}
interface ExecutionAdmission extends Common{kind:"execution";recipe:ExecutionRecipe;calendarSha256:string;}
interface MineAdmission extends Common{kind:"mine";recipe:MineRecipe;}
export type AdmittedAggregate=ExecutionAdmission|MineAdmission;
const fail=(message:string):never=>{throw new Error(message);};
const check=(ok:boolean,message:string)=>{if(!ok)fail(message);};
function object(raw:unknown):Rec{
  if(!raw||typeof raw!=="object"||Array.isArray(raw))fail("Expected an aggregate JSON object.");
  return raw as Rec;
}
function same(a:unknown,b:unknown):boolean{
  if(a===b)return true;
  if(Array.isArray(a)&&Array.isArray(b))return a.length===b.length&&a.every((v,i)=>same(v,b[i]));
  if(a&&b&&typeof a==="object"&&typeof b==="object"&&!Array.isArray(a)&&!Array.isArray(b)){
    const x=a as Rec,y=b as Rec;return Object.keys(x).length===Object.keys(y).length&&Object.keys(x).every(k=>Object.prototype.hasOwnProperty.call(y,k)&&same(x[k],y[k]));
  }
  return false;
}
function exact(actual:unknown,expected:unknown,label:string){check(same(actual,expected),label+" does not match the embedded recipe or pinned protocol.");}
function finite(v:unknown,label:string,min=-1e15,max=1e15):number{
  if(typeof v!=="number"||!Number.isFinite(v)||v<min||v>max)fail(label+" is not a valid finite aggregate number.");
  return v as number;
}
function bool(v:unknown,label:string):boolean{if(typeof v!=="boolean")fail(label+" must be boolean.");return v as boolean;}
function array(v:unknown,size:number,label:string):unknown[]{if(!Array.isArray(v)||v.length!==size)fail(label+" has invalid shape.");return v as unknown[];}
const sum=(v:number[])=>v.reduce((a,b)=>a+b,0);
const CLOSE=1e-7;
function close(a:number,b:number,label:string):number{
  const residual=Math.abs(a-b);
  if(residual>CLOSE+1e-12*Math.max(Math.abs(a),Math.abs(b)))fail(label+" reconciliation failed.");
  return residual;
}
async function sha(text:string):Promise<string>{
  if(!globalThis.crypto?.subtle)fail("Secure browser SHA-256 unavailable; aggregate import withheld.");
  const bytes=new TextEncoder().encode(text);
  const digest=await crypto.subtle.digest("SHA-256",bytes);
  return Array.from(new Uint8Array(digest),v=>v.toString(16).padStart(2,"0")).join("");
}
function metric(key:string,label:string,side:Side,unit:string,value:number|null,deltaUnit=unit):Metric{return{key,label,side,unit,deltaUnit,value};}
const LEDGER_KEYS=["date","decision_date","start_nav","end_nav","cash","market_pnl","fees","spread","impact","total_cost","requested_notional","filled_notional","unfilled_notional","turnover","net_return","participation_bound","eligibility_bound","turnover_bound","cash_bound"];
const RESIDUAL_KEYS=["wealth","cash_positions","cost_components","filled_turnover","order_accounting","positions"];
const SUMMARY_KEYS=["terminal_nav","total_cost","fees","spread","impact","market_pnl","requested_notional","filled_notional","unfilled_notional","fill_fraction","minimum_cash","max_turnover","decisions","participation_binds","eligibility_binds","turnover_binds","cash_binds","reconciliation"];
type LedgerNum={start_nav:number;end_nav:number;cash:number;market_pnl:number;fees:number;spread:number;impact:number;total_cost:number;requested_notional:number;filled_notional:number;unfilled_notional:number;turnover:number;net_return:number;participation_bound:boolean;eligibility_bound:boolean;turnover_bound:boolean;cash_bound:boolean;decision_date:string|null;date:string};
async function verifyExecutionSide(raw:unknown,recipe:ExecutionRecipe,side:Side){
  const s=exactKeys(raw,["policy","summary","ledger"],"Execution scenario "+side),cfg=recipe.settings;
  const policy={initial_cash:cfg.initial_cash,participation_limit:side==="A"?cfg.participation_a:cfg.participation_b,turnover_limit:cfg.turnover_limit,fee_bps:cfg.fee_bps,half_spread_bps:cfg.half_spread_bps,impact_kappa:cfg.impact_kappa};
  exact(s.policy,policy,"Execution policy "+side);
  const rows=array(s.ledger,1008,"Execution ledger"),ledger:LedgerNum[]=[];
  const direct={wealth:0,cost_components:0,filled_turnover:0,order_accounting:0};
  for(let i=0;i<rows.length;i++){
    const row=exactKeys(rows[i],LEDGER_KEYS,"Execution ledger row"),date=row.date;
    check(typeof date==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(date)&&Number.isFinite(Date.parse(date))&&new Date(date).toISOString().slice(0,10)===date&&(i===0||ledger[i-1].date<date),"Invalid execution calendar.");
    const scheduled=i>0&&(i-1)%cfg.rebalance_every===0;
    check(row.decision_date===(scheduled?ledger[i-1].date:null),"Execution decision clock does not match the recipe.");
    const r:LedgerNum={date:date as string,decision_date:row.decision_date as string|null,
      start_nav:finite(row.start_nav,"Starting NAV",Number.MIN_VALUE),end_nav:finite(row.end_nav,"Ending NAV",Number.MIN_VALUE),
      cash:finite(row.cash,"Cash",-CLOSE),market_pnl:finite(row.market_pnl,"Market P&L"),
      fees:finite(row.fees,"Fees",0),spread:finite(row.spread,"Spread",0),impact:finite(row.impact,"Impact",0),
      total_cost:finite(row.total_cost,"Total cost",0),requested_notional:finite(row.requested_notional,"Requested notional",0),
      filled_notional:finite(row.filled_notional,"Filled notional",0),unfilled_notional:finite(row.unfilled_notional,"Unfilled notional",0),
      turnover:finite(row.turnover,"Turnover",0,2+CLOSE),net_return:finite(row.net_return,"Net return",-1),
      participation_bound:bool(row.participation_bound,"Participation bound"),eligibility_bound:bool(row.eligibility_bound,"Eligibility bound"),
      turnover_bound:bool(row.turnover_bound,"Turnover bound"),cash_bound:bool(row.cash_bound,"Cash bound")};
    close(r.start_nav,i===0?cfg.initial_cash:ledger[i-1].end_nav,"NAV continuity");
    check(r.cash<=r.end_nav+CLOSE&&r.turnover<=cfg.turnover_limit+CLOSE&&!r.eligibility_bound,"Execution cash, turnover or eligibility constraint violated.");
    if(!scheduled)check(r.requested_notional===0&&r.filled_notional===0&&r.unfilled_notional===0&&r.total_cost===0&&
      !r.participation_bound&&!r.turnover_bound&&!r.cash_bound,"Unscheduled execution activity.");
    else check(r.filled_notional<=PANEL_META[recipe.panel.id].assets.length*cfg.assumed_adv_usd*policy.participation_limit+CLOSE,"Aggregate participation cap violated.");
    direct.wealth=Math.max(direct.wealth,close(r.end_nav-r.start_nav-r.market_pnl+r.total_cost,0,"Wealth identity"));
    direct.cost_components=Math.max(direct.cost_components,close(r.total_cost-r.fees-r.spread-r.impact,0,"Cost components"));
    direct.filled_turnover=Math.max(direct.filled_turnover,close(r.filled_notional-r.start_nav*r.turnover,0,"Filled turnover"));
    direct.order_accounting=Math.max(direct.order_accounting,close(r.requested_notional-r.filled_notional-r.unfilled_notional,0,"Order accounting"));
    close(r.fees,r.filled_notional*policy.fee_bps/1e4,"Fee identity");
    close(r.spread,r.filled_notional*policy.half_spread_bps/1e4,"Spread identity");
    close(r.net_return,r.end_nav/r.start_nav-1,"Net return identity");
    ledger.push(r);
  }
  const calendarSha=await sha(JSON.stringify(ledger.map(r=>r.date)));
  check(calendarSha===CALENDAR_SHA256[recipe.panel.id],"Execution calendar fingerprint mismatch.");
  const summary=exactKeys(s.summary,SUMMARY_KEYS,"Execution summary");
  const totals=(key:"fees"|"spread"|"impact"|"total_cost"|"market_pnl"|"requested_notional"|"filled_notional"|"unfilled_notional")=>sum(ledger.map(r=>r[key]));
  const requested=totals("requested_notional"),filled=totals("filled_notional");
  const computed={terminal_nav:ledger.at(-1)!.end_nav,total_cost:totals("total_cost"),fees:totals("fees"),spread:totals("spread"),impact:totals("impact"),
    market_pnl:totals("market_pnl"),requested_notional:requested,filled_notional:filled,unfilled_notional:totals("unfilled_notional"),
    fill_fraction:requested>0?filled/requested:null,minimum_cash:Math.min(...ledger.map(r=>r.cash)),max_turnover:Math.max(...ledger.map(r=>r.turnover)),
    decisions:ledger.filter(r=>r.decision_date!==null).length,participation_binds:ledger.filter(r=>r.participation_bound).length,
    eligibility_binds:ledger.filter(r=>r.eligibility_bound).length,turnover_binds:ledger.filter(r=>r.turnover_bound).length,cash_binds:ledger.filter(r=>r.cash_bound).length};
  for(const [key,v] of Object.entries(computed)){
    if(v===null)check(summary[key]===null,"Undefined fill fraction was replaced.");
    else if(key==="decisions"||key.endsWith("_binds"))check(summary[key]===v,"Summary count mismatch: "+key);
    else close(finite(summary[key],"Summary "+key),v,"Summary "+key);
  }
  const recon=exactKeys(summary.reconciliation,["max_absolute_residuals","tolerance","passes"],"Execution reconciliation");
  check(recon.tolerance===CLOSE&&recon.passes===true,"Reported execution reconciliation did not pass.");
  const maxima=exactKeys(recon.max_absolute_residuals,RESIDUAL_KEYS,"Reported residuals");
  const reportedMax=Math.max(...Object.values(maxima).map(v=>finite(v,"Reported residual",0,CLOSE)));
  for(const [key,v] of Object.entries(direct))close(finite(maxima[key],"Reported residual"),v,"Reported "+key+" residual");
  const metrics=[
    metric("terminal_nav","Terminal NAV",side,"USD",computed.terminal_nav),
    metric("net_return","Return on initial cash",side,"%",(computed.terminal_nav/cfg.initial_cash-1)*100,"pp"),
    ...(["total_cost","fees","spread","impact","market_pnl","requested_notional","filled_notional","unfilled_notional","minimum_cash"] as const).map(k=>metric(k,k.replace(/_/g," "),side,"USD",computed[k])),
    metric("fill_fraction","Filled / requested",side,"%",computed.fill_fraction===null?null:computed.fill_fraction*100,"pp"),
    metric("max_turnover","Maximum gross turnover",side,"%",computed.max_turnover*100,"pp"),
    ...(["decisions","participation_binds","turnover_binds","cash_binds"] as const).map(k=>metric(k,k.replace(/_/g," "),side,"observations",computed[k]))
  ];
  return {metrics,check:{side,scope:"Maximum over four independently recomputed USD ledger identities: wealth, costs, filled turnover, order accounting. Continuity, fee/spread and summaries also checked; position residuals not independently reconstructible.",unit:"USD",maxResidual:Math.max(...Object.values(direct)),reportedMaxResidual:reportedMax,passed:true},calendarSha};
}
async function admitExecution(root:Rec,fileSha256:string):Promise<ExecutionAdmission>{
  exactKeys(root,["schema","purpose","source","settings","assumptions","scenarios","recipe"],"Execution aggregate");
  const recipe=parseRecipe(JSON.stringify(root.recipe));
  exact(root.purpose,EXEC_PURPOSE,"Execution purpose");exact(root.settings,recipe.settings,"Execution settings");
  exact(root.assumptions,EXECUTION_ASSUMPTIONS,"Execution assumptions");
  exact(root.source,PANEL_META[recipe.panel.id],"Execution source metadata");
  const scenarios=exactKeys(root.scenarios,["a","b"],"Execution scenarios");
  const a=await verifyExecutionSide(scenarios.a,recipe,"A"),b=await verifyExecutionSide(scenarios.b,recipe,"B");
  check(a.calendarSha===b.calendarSha,"Execution scenario calendars differ.");
  return{kind:"execution",schema:EXECUTION_SCHEMA,classification:"Hypothetical execution on pinned synthetic returns",fileSha256,recipe,calendarSha256:a.calendarSha,metrics:[...a.metrics,...b.metrics],checks:[a.check,b.check]};
}

const COST_KEYS=["rig","revenue_usd_day","rig_kwh_day","auxiliary_kwh_day","kwh_day","power_cost_usd_day","fixed_cost_usd_day","margin_usd_day","breakeven_tariff_usd_kwh","breakeven_reason"];
function mineCost(raw:unknown,input:Scenario,side:Side){
  const v=exactKeys(raw,COST_KEYS,"Mine operating ledger "+side),rig=RIGS.find(r=>r.id===input.rigId)!;
  exact(v.rig,rig,"Mine rig");
  const revenue=finite(v.revenue_usd_day,"Revenue",0),rigEnergy=finite(v.rig_kwh_day,"Rig energy",0),aux=finite(v.auxiliary_kwh_day,"Auxiliary energy",0),
    energy=finite(v.kwh_day,"Total energy",0),power=finite(v.power_cost_usd_day,"Power cost",0),fixed=finite(v.fixed_cost_usd_day,"Fixed cost",0),margin=finite(v.margin_usd_day,"Margin");
  const expectedRevenue=(86400*1e12*(input.subsidyBtc+input.feeShare*input.subsidyBtc)*input.priceUsdPerBtc*(1-input.poolFee))/
    (input.difficultyTrillions*1e12*4294967296)*rig.hashrate_ths*input.uptime;
  const moneyResidual=Math.max(close(revenue,expectedRevenue,"Revenue recipe arithmetic"),close(power,energy*input.tariffUsdKwh,"Power cost"),
    close(fixed,input.fixedCostUsdDay,"Fixed cost"),close(margin,revenue-power-fixed,"Operating margin"));
  const energyResidual=Math.max(close(rigEnergy,rig.hashrate_ths*rig.efficiency_j_th*0.024*input.uptime,"Rig energy"),
    close(aux,rigEnergy*input.auxiliaryPowerFraction,"Auxiliary energy"),close(energy,rigEnergy+aux,"Total energy"));
  let tariffResidual:number|null=null;
  const expectedBE=energy>0&&revenue>=fixed?(revenue-fixed)/energy:null;
  const breakeven=expectedBE===null?null:finite(v.breakeven_tariff_usd_kwh,"Break-even tariff",0);
  if(expectedBE===null)check(v.breakeven_tariff_usd_kwh===null,"Undefined break-even must remain null.");
  else tariffResidual=close(breakeven!,expectedBE,"Break-even tariff");
  const reason=energy===0?"No active energy use; tariff cannot determine break-even.":revenue<fixed?"Fixed cost exceeds revenue even at zero tariff.":null;
  exact(v.breakeven_reason,reason,"Break-even status");
  return{revenue,energy,power,fixed,margin,breakeven,moneyResidual,energyResidual,tariffResidual,metrics:[
    metric("revenue","Net-of-pool revenue",side,"USD/day",revenue),metric("energy","Total energy",side,"kWh/day",energy),
    metric("power","Power cost",side,"USD/day",power),metric("fixed","Fixed cost",side,"USD/day",fixed),
    metric("margin","Operating margin",side,"USD/day",margin),metric("breakeven","Break-even tariff",side,"USD/kWh",breakeven)]};
}
function mineSimulation(raw:unknown,side:Side){
  const s=exactKeys(raw,["months","p10","p50","p90","lossProbability","probLossFirstMonth","probLossFinalMonth","probAnyMonthLoss"],"Mine simulation "+side);
  exact(s.months,Array.from({length:BROWSER_MODEL.horizonMonths},(_,i)=>i+1),"Mine month clock");
  const quant=(v:unknown)=>array(v,BROWSER_MODEL.horizonMonths,"Mine quantile").map(x=>finite(x,"Mine quantile"));
  const lo=quant(s.p10),mid=quant(s.p50),hi=quant(s.p90);
  check(lo.every((v,i)=>v<=mid[i]+CLOSE&&mid[i]<=hi[i]+CLOSE),"Mine quantiles are not ordered.");
  const probability=(v:unknown,denominator:number)=>{
    const x=finite(v,"Mine probability",0,1);close(x*denominator,Math.round(x*denominator),"Probability count");return x;
  };
  const loss=probability(s.lossProbability,BROWSER_MODEL.nPaths*BROWSER_MODEL.horizonMonths),first=probability(s.probLossFirstMonth,BROWSER_MODEL.nPaths),
    final=probability(s.probLossFinalMonth,BROWSER_MODEL.nPaths),any=probability(s.probAnyMonthLoss,BROWSER_MODEL.nPaths);
  check(any+CLOSE>=Math.max(loss,first,final),"Any-loss probability is inconsistent with path/month probabilities.");
  return{loss,any,median:mid.at(-1)!,metrics:[
    metric("path_month_loss","Negative-margin path-month share",side,"%",loss*100,"pp"),
    metric("any_loss","Paths with a negative-margin month",side,"%",any*100,"pp"),
    metric("first_loss","First-month negative-margin paths",side,"%",first*100,"pp"),
    metric("last_loss","Final-month negative-margin paths",side,"%",final*100,"pp"),
    metric("final_p10","Final-month p10 daily margin",side,"USD/day",lo.at(-1)!),
    metric("final_p50","Final-month median daily margin",side,"USD/day",mid.at(-1)!),
    metric("final_p90","Final-month p90 daily margin",side,"USD/day",hi.at(-1)!)]};
}
function admitMine(root:Rec,fileSha256:string):MineAdmission{
  exactKeys(root,["schema","purpose","assumptions","inputs","reconciliation","sensitivity","simulation","recipe"],"Mine aggregate");
  const recipe=parseMineRecipe(JSON.stringify(root.recipe));
  exact(root.purpose,MINE_PURPOSE,"Mine purpose");exact(root.assumptions,MINE_RESULT_ASSUMPTIONS,"Mine result assumptions");
  exact(root.inputs,recipe.scenarios,"Mine result input settings");
  const recon=exactKeys(root.reconciliation,["a","b","components","observed_delta","reconciled_delta","residual"],"Mine operating reconciliation");
  const a=mineCost(recon.a,recipe.scenarios.a,"A"),b=mineCost(recon.b,recipe.scenarios.b,"B");
  const components=exactKeys(recon.components,["revenue","power_cost","fixed_cost"],"Mine bridge");
  const bridgeResidual=Math.max(close(finite(components.revenue,"Revenue bridge"),b.revenue-a.revenue,"Revenue bridge"),
    close(finite(components.power_cost,"Power cost bridge"),a.power-b.power,"Power cost bridge"),
    close(finite(components.fixed_cost,"Fixed cost bridge"),a.fixed-b.fixed,"Fixed cost bridge"),
    close(finite(recon.observed_delta,"Observed delta"),b.margin-a.margin,"Operating margin delta"),
    close(finite(recon.reconciled_delta,"Reconciled delta"),sum(Object.values(components).map(v=>finite(v,"Bridge"))),"Bridge sum"),
    close(finite(recon.residual,"Bridge residual"),0,"Bridge residual"),
    close(finite(recon.residual,"Bridge residual"),finite(recon.observed_delta,"Observed delta")-finite(recon.reconciled_delta,"Reconciled delta"),"Bridge accounting"));
  const grid=[...new Set([...Array.from({length:21},(_,i)=>i/20),recipe.scenarios.a.tariffUsdKwh,recipe.scenarios.b.tariffUsdKwh])].sort((x,y)=>x-y);
  let sensitivityResidual=0;
  for(const [i,raw] of array(root.sensitivity,grid.length,"Mine sensitivity").entries()){
    const point=exactKeys(raw,["tariff_usd_kwh","a_margin_usd_day","b_margin_usd_day"],"Mine sensitivity row");
    exact(point.tariff_usd_kwh,grid[i],"Tariff grid");
    sensitivityResidual=Math.max(sensitivityResidual,close(finite(point.a_margin_usd_day,"A sensitivity margin"),a.revenue-a.energy*grid[i]-a.fixed,"A sensitivity identity"),
      close(finite(point.b_margin_usd_day,"B sensitivity margin"),b.revenue-b.energy*grid[i]-b.fixed,"B sensitivity identity"));
  }
  const sim=exactKeys(root.simulation,["a","b","loss_fraction_delta","any_loss_delta","final_median_delta"],"Mine simulation");
  const sa=mineSimulation(sim.a,"A"),sb=mineSimulation(sim.b,"B");
  const probabilityResidual=Math.max(close(finite(sim.loss_fraction_delta,"Loss fraction delta"),sb.loss-sa.loss,"Loss fraction delta"),
    close(finite(sim.any_loss_delta,"Any loss delta"),sb.any-sa.any,"Any loss delta"));
  const medianResidual=close(finite(sim.final_median_delta,"Median delta"),sb.median-sa.median,"Final median delta");
  function checks(side:Side,cost:typeof a):Check[]{
    return [
      {side,scope:"Operating arithmetic, shared cost bridge, tariff-grid margin and reported median delta.",unit:"USD/day",maxResidual:Math.max(cost.moneyResidual,bridgeResidual,sensitivityResidual,medianResidual),reportedMaxResidual:Math.abs(finite(recon.residual,"Reported bridge residual")),passed:true},
      {side,scope:"Rig, auxiliary and total energy identities.",unit:"kWh/day",maxResidual:cost.energyResidual,reportedMaxResidual:null,passed:true},
      {side,scope:"Break-even tariff arithmetic, or explicitly undefined.",unit:"USD/kWh",maxResidual:cost.tariffResidual,reportedMaxResidual:null,passed:true},
      {side,scope:"Shared reported loss-probability deltas; simulation quantile/probability shape and bounds also checked, but no paths rerun or verified.",unit:"fraction",maxResidual:probabilityResidual,reportedMaxResidual:null,passed:true}
    ];
  }
  return {kind:"mine",schema:MINE_SCHEMA,classification:"Hypothetical common-seed browser mining scenario",fileSha256,recipe,
    metrics:[...a.metrics,...sa.metrics,...b.metrics,...sb.metrics],checks:[...checks("A",a),...checks("B",b)]};
}
export async function admitAggregate(text:string):Promise<AdmittedAggregate>{
  const root=object(strictAggregateJson(text));
  if(root.schema!==EXECUTION_SCHEMA&&root.schema!==MINE_SCHEMA)fail("Unsupported aggregate schema. Use a current recipe-bearing Execution or MineAI result JSON, not a recipe or historical snapshot.");
  const digest=await sha(text);
  return root.schema===EXECUTION_SCHEMA?admitExecution(root,digest):admitMine(root,digest);
}

export function compareAggregates(left:AdmittedAggregate,right:AdmittedAggregate){
  const base={schema:"quantai.aggregate-comparison.v1",purpose:"Local comparison of supplied hypothetical aggregate exports. Internal checks, not provenance authentication, model reruns or investment advice.",
    imports:{left:{schema:left.schema,sha256:left.fileSha256},right:{schema:right.schema,sha256:right.fileSha256}}};
  if(left.kind!==right.kind)return {...base,compatible:false,reason:"Different experiment families; execution and MineAI metrics are not comparable.",rows:[]};
  let identity:Rec,changes:string[],sameRecipe:boolean;
  if(left.kind==="execution"&&right.kind==="execution"){
    if(!same(left.recipe.panel,right.recipe.panel)||left.calendarSha256!==right.calendarSha256||!same(left.recipe.protocol,right.recipe.protocol))
      return {...base,compatible:false,reason:"Execution panel, calendar digest or protocol differs; no metric delta is computed.",rows:[]};
    identity={kind:"execution",panel:left.recipe.panel,calendar_sha256:left.calendarSha256,engine_sha256:left.recipe.protocol.engine_sha256,classification:left.classification};
    changes=recipeDifferences(left.recipe.settings,right.recipe.settings).map(d=>d.key);
    sameRecipe=recipeText(left.recipe)===recipeText(right.recipe);
  }else if(left.kind==="mine"&&right.kind==="mine"){
    if(left.recipe.model_fingerprint!==right.recipe.model_fingerprint)return {...base,compatible:false,reason:"Mine model fingerprints differ.",rows:[]};
    identity={kind:"mine",model_fingerprint:left.recipe.model_fingerprint,classification:left.classification};
    changes=mineRecipeDifferences(left.recipe.scenarios,right.recipe).map(d=>d.side.toUpperCase()+":"+d.key);
    sameRecipe=mineRecipeText(left.recipe)===mineRecipeText(right.recipe);
  }else return {...base,compatible:false,reason:"Experiment families differ.",rows:[]};
  const rows=left.metrics.map(l=>{
    const r=right.metrics.find(m=>m.key===l.key&&m.side===l.side&&m.unit===l.unit&&m.deltaUnit===l.deltaUnit);
    if(!r)fail("Compatible exports lack matching metric semantics.");
    return {scenario:l.side,metric:l.key,label:l.label,value_unit:l.unit,delta_unit:l.deltaUnit,left:l.value,right:r!.value,
      delta:l.value===null||r!.value===null?null:r!.value-l.value};
  });
  const selectedAgree=rows.every(r=>r.left===r.right||(r.delta!==null&&Math.abs(r.delta)<=CLOSE));
  const classification=sameRecipe?(selectedAgree?"Same recipe; selected reported metrics agree":"Same recipe; selected reported metrics differ — investigate"):"Changed recipe assumptions; descriptive differences only";
  return {...base,compatible:true,reason:null,classification,identity,changed_assumption_keys:changes,
    semantics:"Compare left export versus right export for the same internal scenario A or B. Null means undefined, not zero. Percent deltas are percentage points. Execution dollars are capital-dependent; return on initial cash is separately normalized. Mine economics are for one assumed rig per day, not facility or network totals. Same-model differences are descriptive, not statistical evidence or causal estimates.",
    reconciliation:{left:left.checks,right:right.checks},rows};
}
export type AggregateComparison=ReturnType<typeof compareAggregates>;
