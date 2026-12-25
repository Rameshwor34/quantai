import {MANIFEST_LINES} from "./publicReceiptManifest";
export const RECEIPT_REVISION="5367ddc96fd95b76ecd31f46a4b28f58689f6ded";
export const SNAPSHOT_SHA256="ca394278b44105a1eedb839d0cbef6f64d702713a9831a4de28c9b13f5beb418";
const root="https://github.com/Rameshwor34/quantai/blob/"+RECEIPT_REVISION+"/";
export const RECEIPT_URL=root+"reports/public_artifact_receipt.json";
export const REGISTER_URL=root+"reports/extension_480_milestones.md";
export const MAX_ARTIFACT_BYTES=16*1024*1024;
export type Category="catalog"|"returns"|"risk"|"runs";
export const CATEGORY_OPTIONS:{value:Category|"all";label:string}[]=[{value:"all",label:"All published paths"},{value:"catalog",label:"Catalog and historical aggregate evidence"},{value:"returns",label:"Synthetic return panels"},{value:"risk",label:"Risk results and catalog"},{value:"runs",label:"Historical backtest runs"}];
export type ArtifactPin={path:string;bytes:number;sha256:string;category:Category};
const top=new Set(["index.json","manifest_summary.json","hypotheses.json","holdout.json","btcx_metrics.json","example_graph.json","readings.json"]);
function parseManifest():ArtifactPin[]{
  const entries=MANIFEST_LINES.trim().split("\n").map(line=>{
    const fields=line.split("|"),[path,count,sha256]=fields;
    const category=top.has(path)?"catalog":path.startsWith("returns/")?"returns":path.startsWith("risk/")?"risk":path.startsWith("runs/")?"runs":null;
    const bytes=Number(count);
    if(fields.length!==3||!category||!/^(?:[a-zA-Z0-9_-]+\/)?[a-zA-Z0-9_-]+\.json$/.test(path)||!/^\d+$/.test(count)||!Number.isSafeInteger(bytes)||bytes<1||bytes>MAX_ARTIFACT_BYTES||!/^[a-f0-9]{64}$/.test(sha256))throw new Error("Invalid embedded receipt manifest.");
    return {path,bytes,sha256,category} as ArtifactPin;
  });
  if(entries.length!==323||new Set(entries.map(e=>e.path)).size!==323||entries.some((e,i)=>i>0&&entries[i-1].path>=e.path))throw new Error("Invalid embedded receipt inventory.");
  const counts={catalog:7,returns:3,risk:25,runs:288};
  if(Object.entries(counts).some(([k,count])=>entries.filter(e=>e.category===k).length!==count))throw new Error("Unexpected receipt category counts.");
  return entries;
}
export const PINS=Object.freeze(parseManifest().map(e=>Object.freeze(e)));
const lookup=new Map(PINS.map(p=>[p.path,p]));
export function pinFor(path:string):ArtifactPin{
  const pin=lookup.get(path);if(!pin)throw new Error("Path is not in the pinned public receipt.");return pin;
}
export function artifactUrl(path:string){return root+"apps/web/public/data/"+pinFor(path).path;}
export function filterPins(category:Category|"all",query:string){
  if(!CATEGORY_OPTIONS.some(o=>o.value===category))throw new Error("Unknown artifact category.");
  if(typeof query!=="string"||query.length>80||!/^[a-zA-Z0-9_./-]*$/.test(query))throw new Error("Search up to 80 letters, digits, dots, slashes, hyphens or underscores.");
  const term=query.toLowerCase();
  return PINS.filter(p=>(category==="all"||p.category===category)&&p.path.toLowerCase().includes(term));
}
export function canonicalInventory():string{
  return JSON.stringify(Object.fromEntries(PINS.map(p=>[p.path,{bytes:p.bytes,sha256:p.sha256}])));
}
export async function sha256(bytes:Uint8Array):Promise<string>{
  if(!globalThis.crypto?.subtle)throw new Error("Secure SHA-256 unavailable; byte verification cannot proceed.");
  const digest=await globalThis.crypto.subtle.digest("SHA-256",Uint8Array.from(bytes).buffer);
  return Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,"0")).join("");
}
export async function verifyManifest(){
  if(await sha256(new TextEncoder().encode(canonicalInventory()))!==SNAPSHOT_SHA256)throw new Error("Embedded public receipt inventory digest mismatch.");
  return true;
}
export type AuditState="matched"|"length-mismatch"|"hash-mismatch";
export async function checkLocalArtifact(path:string,file:Pick<File,"size"|"arrayBuffer">):Promise<AuditState>{
  const pin=pinFor(path);
  if(!Number.isSafeInteger(file.size)||file.size<0||file.size>MAX_ARTIFACT_BYTES)throw new Error("Local file exceeds the 16 MiB bound or has invalid size.");
  if(file.size!==pin.bytes)return "length-mismatch";
  const bytes=new Uint8Array(await file.arrayBuffer());
  if(bytes.byteLength!==pin.bytes)return "length-mismatch";
  return await sha256(bytes)===pin.sha256?"matched":"hash-mismatch";
}
export type Ledger=Readonly<Record<string,AuditState>>;
export function summarize(ledger:Ledger){
  const rows=PINS.flatMap(p=>{
    const status=Object.prototype.hasOwnProperty.call(ledger,p.path)?ledger[p.path]:undefined;
    if(status===undefined)return [];
    if(!["matched","length-mismatch","hash-mismatch"].includes(status))throw new Error("Invalid local verification status.");
    return [{path:p.path,expected_bytes:p.bytes,expected_sha256:p.sha256,status}];
  });
  if(Object.keys(ledger).length!==rows.length)throw new Error("Unknown public receipt ledger identity.");
  const matched=rows.filter(r=>r.status==="matched").length;
  return {expected:323,checked:rows.length,matched,mismatched:rows.length-matched,not_checked:323-rows.length,rows};
}
export function auditText(ledger:Ledger){
  return JSON.stringify({schema:"quantai-public-byte-check-v1",revision:RECEIPT_REVISION,snapshot_sha256:SNAPSHOT_SHA256,scope:"User-selected local file checks against pinned public expected bytes; no directory inventory or scientific/authenticity verification.",...summarize(ledger)},null,2)+"\n";
}
