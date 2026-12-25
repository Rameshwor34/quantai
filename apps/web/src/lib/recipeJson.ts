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

/** Restricted JSON object grammar, with escaped key normalisation and duplicate-key rejection. */
export function strictRecipeJson(raw:string):unknown {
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
