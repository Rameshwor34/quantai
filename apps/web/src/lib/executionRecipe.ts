import {dataUrl} from "./data";
import {CAPACITY_FIELDS,validateSettings,type CapacitySettings} from "./executionCapacity";
import type {ReturnPanel} from "./riskForecast";

/** Exact public return-panel bytes from reports/public_artifact_receipt.json. */
export const PANEL_PINS={
  crypto_majors:{bytes:151566,sha256:"f3864f7d95d1e4d0217dbb9e64f32830d7c2fb0c412be35b2bf3732cd44800e9"},
  equity_sectors:{bytes:124501,sha256:"94700a9478c21ccc959544774de32b658dff8b920cbdad38b258033b4d03ff6c"},
  multi_asset:{bytes:151474,sha256:"9dfc09efc7759e42fec3b4a77ff336715d6dc1b23e56ffd1ced1d6ba7efac70c"},
} as const;
export const RECIPE_SCHEMA="quantai.execution-recipe.v1";
export const RECIPE_MAX_BYTES=8192;
export const RECIPE_PROTOCOL={
  version:"cash-funded-long-only-1bar-v1",
  engine_source:"apps/web/src/lib/executionCapacity.ts at e9c2ca3e89215822c20244c117201de2eb1e3e2d",
  engine_sha256:"a0b92b57c1ed728b1aa6e03058fcfaecf8868fa2724bc9f10071eef706416cd8",
  allocation:"Fixed equal risky weights; target cash remainder.",
  timing:"End-of-observation schedule; fill before next observation return; expires after that observation.",
  liquidity:"Constant assumed dollar ADV and decimal volatility per asset per observation; all assets eligible.",
  costs:"Fee and half-spread bps plus square-root impact on actual filled dollars.",
  funding:"Long-only cash-funded fills; sell proceeds finance buys and costs; no leverage.",
  evidence:"Synthetic research only, no live liquidity or market validation.",
} as const;
type PanelId=keyof typeof PANEL_PINS;
type Pin={id:PanelId;bytes:number;sha256:string};
export interface ExecutionRecipe {schema:typeof RECIPE_SCHEMA;panel:Pin;protocol:typeof RECIPE_PROTOCOL;settings:CapacitySettings;}
export function panelPin(id:string):Pin {
  if(!Object.prototype.hasOwnProperty.call(PANEL_PINS,id))throw new Error("Dataset is not in the pinned synthetic panel catalog.");
  const name=id as PanelId;return {id:name,...PANEL_PINS[name]};
}
export async function verifyPanelBytes(bytes:Uint8Array,id:string):Promise<ReturnPanel>{
  const pin=panelPin(id);
  if(bytes.byteLength!==pin.bytes)throw new Error("Synthetic panel byte count mismatch.");
  if(!globalThis.crypto?.subtle)throw new Error("Secure browser SHA-256 is unavailable; capacity recipe cannot verify this panel.");
  const digest=await crypto.subtle.digest("SHA-256",Uint8Array.from(bytes).buffer);
  const hex=Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,"0")).join("");
  if(hex!==pin.sha256)throw new Error("Synthetic panel SHA-256 mismatch; results and recipes withheld.");
  const parsed=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(bytes));
  if(!parsed||typeof parsed!=="object"||parsed.id!==pin.id)throw new Error("Synthetic panel identity mismatch.");
  return parsed as ReturnPanel;
}
/** Fetch only an allowlisted local static asset; bound decoded bytes and network wait. */
export async function fetchVerifiedReturnPanel(id:string,signal?:AbortSignal):Promise<ReturnPanel>{
  const pin=panelPin(id),controller=new AbortController();
  const abort=()=>controller.abort();
  if(signal?.aborted)abort();else signal?.addEventListener("abort",abort,{once:true});
  let timedOut=false;
  const timer=setTimeout(()=>{timedOut=true;abort();},30000);
  try{
    const response=await fetch(dataUrl(`returns/${pin.id}.json`),{signal:controller.signal,cache:"force-cache",credentials:"omit",redirect:"error"});
    if(!response.ok)throw new Error("Static synthetic panel unavailable (HTTP "+response.status+").");
    if(!response.body)throw new Error("Synthetic panel response is empty.");
    const reader=response.body.getReader(),bytes=new Uint8Array(pin.bytes);
    let used=0;
    try{
      for(;;){
        const {value,done}=await reader.read();
        if(done)break;
        if(used+value.length>pin.bytes){await reader.cancel();throw new Error("Synthetic panel exceeds pinned byte count.");}
        bytes.set(value,used);used+=value.length;
      }
    }finally{reader.releaseLock();}
    if(used!==pin.bytes)throw new Error("Synthetic panel byte count mismatch.");
    return await verifyPanelBytes(bytes,id);
  }catch(e){if(timedOut)throw new Error("Synthetic panel verification timed out; retry.");throw e;}
  finally{clearTimeout(timer);signal?.removeEventListener("abort",abort);}
}

const SETTINGS_KEYS=[...CAPACITY_FIELDS.map(f=>f.key),"rebalance_every"] as (keyof CapacitySettings)[];
const FORBIDDEN=new Set(["__proto__","prototype","constructor"]);
function exactKeys(raw:unknown,expected:readonly string[],name:string):Record<string,unknown>{
  if(raw===null||typeof raw!=="object"||Array.isArray(raw))throw new Error(name+" must be a JSON object.");
  const proto=Object.getPrototypeOf(raw);
  if(proto!==Object.prototype&&proto!==null)throw new Error(name+" has an invalid prototype.");
  const keys=Object.keys(raw);
  if(keys.length!==expected.length||keys.some(k=>FORBIDDEN.has(k)||!expected.includes(k)))throw new Error(name+" has missing or unknown fields.");
  return raw as Record<string,unknown>;
}
function canonicalSettings(raw:unknown):CapacitySettings{
  const obj=exactKeys(raw,SETTINGS_KEYS,"Recipe settings");
  const result={} as CapacitySettings;
  for(const key of SETTINGS_KEYS){
    const value=obj[key];
    if(typeof value!=="number"||!Number.isFinite(value))throw new Error("Recipe setting "+key+" must be a finite JSON number.");
    result[key]=value;
  }
  return validateSettings(result);
}
/** Restricted JSON object grammar, with escaped key normalisation and duplicate-key rejection. */
function strictRecipeJson(raw:string):unknown {
  if(typeof raw!=="string"||new TextEncoder().encode(raw).length>RECIPE_MAX_BYTES)throw new Error("Recipe exceeds the 8 KiB input limit.");
  let i=0;
  const ws=()=>{while(i<raw.length&&" \n\r\t".includes(raw[i]))i++;};
  function string():string {
    ws();if(raw[i]!=='"')throw new Error("Expected a JSON string.");
    const start=i++;let escaped=false;
    while(i<raw.length){
      const c=raw[i++];
      if(c==='"'&&!escaped){try{return JSON.parse(raw.slice(start,i));}catch{throw new Error("Invalid recipe JSON string.");}}
      if(c==="\\")escaped=!escaped;else escaped=false;
    }
    throw new Error("Unterminated recipe JSON string.");
  }
  function obj(depth:number):Record<string,unknown>{
    if(depth>2)throw new Error("Recipe JSON nesting exceeds the allowed structure.");
    ws();if(raw[i++]!=="{")throw new Error("Expected a JSON object.");
    const result:Record<string,unknown>=Object.create(null),seen=new Set<string>();
    ws();if(raw[i]==="}"){i++;return result;}
    for(;;){
      const key=string();
      if(FORBIDDEN.has(key)||seen.has(key))throw new Error("Recipe contains a duplicate or forbidden key.");
      seen.add(key);ws();if(raw[i++]!==":")throw new Error("Invalid recipe JSON separator.");
      ws();
      if(raw[i]==="{")result[key]=obj(depth+1);
      else if(raw[i]==='"')result[key]=string();
      else{
        const match=raw.slice(i).match(/^-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?/);
        if(!match)throw new Error("Recipe values must be objects, strings or finite numbers.");
        const value=Number(match[0]);if(!Number.isFinite(value))throw new Error("Recipe contains a nonfinite number.");
        result[key]=value;i+=match[0].length;
      }
      ws();const next=raw[i++];
      if(next==="}")return result;
      if(next!==",")throw new Error("Invalid recipe JSON object.");
    }
  }
  ws();const result=obj(0);ws();if(i!==raw.length)throw new Error("Trailing recipe JSON content.");
  return result;
}

export function createRecipe(id:string,settings:CapacitySettings):ExecutionRecipe{
  return {schema:RECIPE_SCHEMA,panel:panelPin(id),protocol:{...RECIPE_PROTOCOL},settings:canonicalSettings(settings)};
}
export function parseRecipe(text:string):ExecutionRecipe{
  const root=exactKeys(strictRecipeJson(text),["schema","panel","protocol","settings"],"Recipe");
  if(root.schema!==RECIPE_SCHEMA)throw new Error("Unsupported research recipe schema; no automatic migration.");
  const panel=exactKeys(root.panel,["id","bytes","sha256"],"Recipe panel");
  if(typeof panel.id!=="string")throw new Error("Recipe has invalid dataset identity.");
  const pin=panelPin(panel.id);
  if(panel.bytes!==pin.bytes||panel.sha256!==pin.sha256)throw new Error("Recipe dataset digest or byte count does not match the current pinned catalog.");
  const protocol=exactKeys(root.protocol,Object.keys(RECIPE_PROTOCOL),"Recipe protocol");
  for(const key of Object.keys(RECIPE_PROTOCOL) as (keyof typeof RECIPE_PROTOCOL)[])
    if(protocol[key]!==RECIPE_PROTOCOL[key])throw new Error("Recipe protocol mismatch; no automatic migration.");
  return createRecipe(pin.id,canonicalSettings(root.settings));
}
export function requireMatchingPanel(recipe:ExecutionRecipe,panelId:string):ExecutionRecipe{
  const verified=panelPin(panelId);
  if(recipe.panel.id!==verified.id||recipe.panel.sha256!==verified.sha256||recipe.panel.bytes!==verified.bytes)
    throw new Error("Recipe is for "+recipe.panel.id+"; select that matching synthetic return panel before reviewing or applying.");
  return recipe;
}
export function recipeText(recipe:ExecutionRecipe):string{return JSON.stringify(recipe,null,2)+"\n";}
export function recipeDifferences(current:CapacitySettings,proposed:CapacitySettings){
  return SETTINGS_KEYS.filter(k=>current[k]!==proposed[k]).map(key=>({key,from:current[key],to:proposed[key]}));
}
