export const RECIPE_MAX_BYTES=8192;
const FORBIDDEN=new Set(["__proto__","prototype","constructor"]);
export function exactKeys(raw:unknown,expected:readonly string[],name:string):Record<string,unknown>{
  if(raw===null||typeof raw!=="object"||Array.isArray(raw))throw new Error(name+" must be a JSON object.");
  const proto=Object.getPrototypeOf(raw);
  if(proto!==Object.prototype&&proto!==null)throw new Error(name+" has an invalid prototype.");
  const keys=Object.keys(raw);
  if(keys.length!==expected.length||keys.some(k=>FORBIDDEN.has(k)||!expected.includes(k)))throw new Error(name+" has missing or unknown fields.");
  return raw as Record<string,unknown>;
}

/** Shared bounded JSON parser. Rejects duplicate/escaped prototype keys before values enter state. */
export const AGGREGATE_MAX_BYTES=4*1024*1024;
function parseBoundedJson(raw:string,aggregate:boolean):unknown {
  const label=aggregate?"Aggregate result":"Recipe",max=aggregate?AGGREGATE_MAX_BYTES:RECIPE_MAX_BYTES;
  if(typeof raw!=="string"||new TextEncoder().encode(raw).length>max)
    throw new Error(label+(aggregate?" exceeds the 4 MiB input limit.":" exceeds the 8 KiB input limit."));
  let i=0,nodes=0;
  const ws=()=>{while(i<raw.length&&" \n\r\t".includes(raw[i]))i++;};
  const numberPattern=/-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?/y;
  function string():string {
    ws();if(raw[i]!=='"')throw new Error("Expected a JSON string.");
    const start=i++;let escaped=false;
    while(i<raw.length){
      const c=raw[i++];
      if(c==='"'&&!escaped){
        if(i-start>4096)throw new Error(label+" string exceeds the allowed length.");
        try{return JSON.parse(raw.slice(start,i));}catch{throw new Error("Invalid "+label.toLowerCase()+" JSON string.");}
      }
      if(c==="\\")escaped=!escaped;else escaped=false;
    }
    throw new Error("Unterminated "+label.toLowerCase()+" JSON string.");
  }
  function value(depth:number):unknown{
    if(++nodes>(aggregate?100000:256)||depth>(aggregate?8:3))throw new Error(label+" exceeds the allowed JSON structure.");
    ws();
    if(raw[i]==="{")return obj(depth);
    if(raw[i]==='"')return string();
    if(aggregate&&raw[i]==="["){
      const result:unknown[]=[];i++;ws();if(raw[i]==="]"){i++;return result;}
      for(;;){
        if(result.length>=2000)throw new Error(label+" array exceeds 2,000 entries.");
        result.push(value(depth+1));ws();const next=raw[i++];
        if(next==="]")return result;
        if(next!==",")throw new Error("Invalid aggregate JSON array.");
      }
    }
    if(aggregate){
      for(const [token,parsed] of [["true",true],["false",false],["null",null]] as const){
        if(raw.startsWith(token,i)){i+=token.length;return parsed;}
      }
    }
    numberPattern.lastIndex=i;
    const match=numberPattern.exec(raw);
    if(!match)throw new Error(label+" values must be permitted JSON primitives or objects.");
    const n=Number(match[0]);if(!Number.isFinite(n))throw new Error(label+" contains a nonfinite number.");
    i+=match[0].length;return n;
  }
  function obj(depth:number):Record<string,unknown>{
    if(depth>(aggregate?8:2))throw new Error(label+" JSON nesting exceeds the allowed structure.");
    ws();if(raw[i++]!=="{")throw new Error("Expected a JSON object.");
    const result:Record<string,unknown>=Object.create(null),seen=new Set<string>();
    ws();if(raw[i]==="}"){i++;return result;}
    for(;;){
      const key=string();
      if(FORBIDDEN.has(key)||seen.has(key))throw new Error(label+" contains a duplicate or forbidden key.");
      if(seen.size>=64)throw new Error(label+" object exceeds 64 keys.");
      seen.add(key);ws();if(raw[i++]!==":")throw new Error("Invalid "+label.toLowerCase()+" JSON separator.");
      result[key]=value(depth+1);
      ws();const next=raw[i++];
      if(next==="}")return result;
      if(next!==",")throw new Error("Invalid "+label.toLowerCase()+" JSON object.");
    }
  }
  ws();const result=obj(0);ws();if(i!==raw.length)throw new Error("Trailing "+label.toLowerCase()+" JSON content.");
  return result;
}
export function strictRecipeJson(raw:string):unknown{return parseBoundedJson(raw,false);}
export function strictAggregateJson(raw:string):unknown{return parseBoundedJson(raw,true);}

/** Concise local workflow for both portable recipe screens. Not a script to execute. */
export const PORTABLE_RECIPE_GUIDE=[
  "QuantAI portable local research recipes",
  "Hypothetical research only; not investment advice or live execution.",
  "",
  "Risk Studio: open Execution Capacity Workbench and select one committed synthetic panel.",
  "Wait for verification of the exact panel bytes. Set assumptions and run the capacity comparison.",
  "Download the execution recipe and optionally the capacity result JSON.",
  "To reproduce: select the same panel and wait for SHA-256 verification before working offline.",
  "Reset, import the recipe-only JSON (or paste it), review differences, and explicitly apply.",
  "Download the result again and compare the files from the same browser/model.",
  "",
  "MineAI: open Compare operating-cost scenarios. Set A/B assumptions and run the comparison.",
  "Download the Mine operating recipe and optionally the scenario result JSON.",
  "Reset, import or paste the recipe-only JSON, review both A/B differences and apply.",
  "The fixed browser model, seed and source fingerprint must match. No market feed is needed.",
  "Compare aggregate results in the same browser/model; cross-runtime bit parity is not promised.",
  "",
  "Recipes contain settings only, not raw data or credentials. A full result ledger is not an import recipe.",
  "Reject mismatched versions, model fingerprints or datasets; never silently migrate or overwrite historical evidence.",
].join("\n")+"\n";
export function downloadPortableRecipeGuide(){
  const url=URL.createObjectURL(new Blob([PORTABLE_RECIPE_GUIDE],{type:"text/plain;charset=utf-8"}));
  const link=document.createElement("a");link.href=url;link.download="quantai-portable-recipe-guide.txt";link.click();
  window.setTimeout(()=>URL.revokeObjectURL(url),1000);
}
