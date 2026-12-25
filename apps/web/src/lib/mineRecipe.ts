import {BROWSER_MODEL,FIELDS,validateScenario,type Scenario} from "./mineScenario";
import {exactKeys,strictRecipeJson} from "./recipeJson";

export const MINE_RECIPE_SCHEMA="quantai.mine-operating-recipe.v1";
/** Canonical Git object hashes for the actual browser scenario and simulation code. */
export const MINE_MODEL={
  ...BROWSER_MODEL,
  source_revision:"76215b3b67679c4d880c1eac63472cc634528046",
  simulation_source:"apps/web/src/lib/mine.ts",
  simulation_sha256:"5dd5f5bbddf4c15bf930d2415bfa91307a3a6064822af6ed0320107cb8acd023",
  scenario_source:"apps/web/src/lib/mineScenario.ts",
  scenario_sha256:"eb2bda5472d0d992bed7377c4d3c60524925256b6fed8b68e2677da6adf476ce",
};
export const MINE_ASSUMPTIONS={
  market:"All price, network difficulty, subsidy, fees and tariff inputs are hypothetical, not observations or forecasts.",
  units:"USD/BTC, difficulty trillions converted by 1e12, USD/kWh, fixed USD/day, fractional uptime and fees.",
  active_energy:"Hashrate TH/s × efficiency J/TH × 0.024 × uptime; auxiliary energy proportional to active rig load.",
  margin:"Net-of-pool revenue scales by uptime. Energy cost and other fixed USD/day costs subtracted; idle rig draws zero power.",
  breakeven:"Undefined when no active energy use or fixed costs exceed revenue even at zero tariff.",
  exclusions:"No capital expense, taxes, depreciation, idle power, site-specific cooling/maintenance or live data. Auxiliary power and fixed daily cost are scenario inputs.",
  historical:"Fresh browser recomputation only; does not rerun or alter stored historical Monte Carlo/H4 snapshots.",
  reproducibility:"Identical browser pseudo-random seed and model assumptions; not NumPy RNG parity or prospective performance.",
} as const;
/** SHA-256 of compact JSON.stringify({model:MINE_MODEL,assumptions:MINE_ASSUMPTIONS}), declared key order. */
export const MINE_MODEL_FINGERPRINT="04a0400e1f84a0f0f2df9d51c89bed00509779b8460297c92810b0387ac7a2ac";
export interface MineRecipe{schema:typeof MINE_RECIPE_SCHEMA;model_fingerprint:string;model:typeof MINE_MODEL;assumptions:typeof MINE_ASSUMPTIONS;scenarios:{a:Scenario;b:Scenario}}
const KEYS=["rigId",...FIELDS.map(f=>f.key)] as (keyof Scenario)[];
function canonicalScenario(raw:unknown):Scenario{
  const obj=exactKeys(raw,KEYS,"Mine scenario");
  if(typeof obj.rigId!=="string")throw new Error("Mine scenario rig must be a listed reference rig ID.");
  const s={rigId:obj.rigId} as Scenario;
  for(const f of FIELDS){
    const v=obj[f.key];
    if(typeof v!=="number"||!Number.isFinite(v))throw new Error(f.label+" must be a finite JSON number.");
    s[f.key]=v;
  }
  return validateScenario(s);
}
export function createMineRecipe(a:Scenario,b:Scenario):MineRecipe{
  return {schema:MINE_RECIPE_SCHEMA,model_fingerprint:MINE_MODEL_FINGERPRINT,
    model:{...MINE_MODEL},assumptions:{...MINE_ASSUMPTIONS},scenarios:{a:canonicalScenario(a),b:canonicalScenario(b)}};
}
function exactValues(raw:unknown,expected:Record<string,string|number>,label:string){
  const fields=exactKeys(raw,Object.keys(expected),label);
  for(const key of Object.keys(expected))if(fields[key]!==expected[key])throw new Error(label+" mismatch; no automatic migration.");
}
export function parseMineRecipe(text:string):MineRecipe{
  const root=exactKeys(strictRecipeJson(text),["schema","model_fingerprint","model","assumptions","scenarios"],"Mine recipe");
  if(root.schema!==MINE_RECIPE_SCHEMA)throw new Error("Unsupported Mine recipe schema; no automatic migration.");
  if(root.model_fingerprint!==MINE_MODEL_FINGERPRINT)throw new Error("Mine recipe model fingerprint mismatch.");
  exactValues(root.model,MINE_MODEL,"Mine model or source fingerprint");
  exactValues(root.assumptions,MINE_ASSUMPTIONS,"Mine model assumptions");
  const scenarios=exactKeys(root.scenarios,["a","b"],"Mine scenarios");
  return createMineRecipe(canonicalScenario(scenarios.a),canonicalScenario(scenarios.b));
}
export function mineRecipeText(recipe:MineRecipe):string{return JSON.stringify(recipe,null,2)+"\n";}
export function mineRecipeDifferences(current:{a:Scenario;b:Scenario},proposed:MineRecipe){
  return (["a","b"] as const).flatMap(side=>KEYS.filter(k=>current[side][k]!==proposed.scenarios[side][k])
    .map(key=>({side,key,from:current[side][key],to:proposed.scenarios[side][key]})));
}
