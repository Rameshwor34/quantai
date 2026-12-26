/** Local all-or-nothing launcher. Browser protocol; not the native project runner. */
import {MAX_BYTES,DEMO_CSV,sha256,validateExternalCsv,browserReceipt,type Declaration} from "./externalStrategyValidation";
import {FORECAST_MAX_BYTES,DEMO_FORECAST_DECLARATION,DEMO_FORECAST_PIN,demoForecastBytes,validateForecastCsv,forecastBrowserReceipt,type ForecastDeclaration} from "./externalForecastValidation";
import {PORTFOLIO_MAX_BYTES,PORTFOLIO_DEMO_PIN,demoPortfolioBytes,validatePortfolioJson,portfolioBrowserReceipt} from "./privatePortfolioIntake";
import {deskCanonical} from "./privateEvidenceDesk";
export const PROJECT_KINDS=["strategy","forecast","portfolio"] as const;
export type ProjectKind=typeof PROJECT_KINDS[number];
export const PROJECT_CAPS={strategy:MAX_BYTES,forecast:FORECAST_MAX_BYTES,portfolio:PORTFOLIO_MAX_BYTES};
export class ProjectInputError extends Error {constructor(readonly kind:ProjectKind,readonly phase:"admission"|"calculation",message:string){super(message);this.name="ProjectInputError";}}
export type Pin={mode:"local_computed"}|{mode:"supplied";expected:string};
type Common={bytes:Uint8Array;pin:Pin};
export type ProjectInput=Common&({kind:"strategy";declaration:Declaration}|{kind:"forecast";declaration:ForecastDeclaration}|{kind:"portfolio";declaration:{holding_basis:"fixed_long_only_no_liabilities"}});
type Item={kind:ProjectKind;unit:"paired_return_observations"|"issued_forecast_rows"|"fixed_basket_snapshot";observations:number;paired:number|null;status:"descriptive_paired_returns"|"paired_forecast_support"|"no_paired_forecast_support"|"complete_snapshot_arithmetic"|"whole_nav_withheld";pin_status:"local_computed"|"supplied_pin_matches";input_identity_checked:true;source_recomputed:true;receipt:string};
function need(ok:unknown,message:string):asserts ok{if(!ok)throw Error(message);}
function fields(x:unknown,ks:string[]):boolean{return Boolean(x&&typeof x==="object"&&!Array.isArray(x)&&Object.keys(x).length===ks.length&&ks.every(k=>Object.prototype.hasOwnProperty.call(x,k)));}
export async function runLocalProject(inputs:ProjectInput[]){
 need(Array.isArray(inputs)&&inputs.length>=1&&inputs.length<=3,"Choose one to three distinct input families.");
 const kinds=new Set<ProjectKind>(),hashes=new Set<string>(),copies:Uint8Array[]=[],prepared:{input:ProjectInput;bytes:Uint8Array;pin_status:Item["pin_status"];hash:string}[]=[];
 let active:ProjectKind|null=null,phase:"admission"|"calculation"="admission";
 try{
  for(const input of inputs){
   active=null;
   need(fields(input,["kind","declaration","bytes","pin"])&&PROJECT_KINDS.includes(input.kind)&&!kinds.has(input.kind),"Invalid or duplicate input family.");kinds.add(input.kind);active=input.kind;
   need(input.bytes instanceof Uint8Array&&input.bytes.length>0&&input.bytes.length<=PROJECT_CAPS[input.kind],"Input outside family byte bound.");
   need(input.pin?.mode==="local_computed"?fields(input.pin,["mode"]):input.pin?.mode==="supplied"&&fields(input.pin,["mode","expected"])&&typeof input.pin.expected==="string"&&/^[0-9a-f]{64}$/.test(input.pin.expected),"Explicit local or lowercase supplied SHA-256 pin required.");
   if(input.kind==="strategy")need(fields(input.declaration,["basis","calendar"]),"Explicit return basis and clock required.");
   else if(input.kind==="forecast")need(fields(input.declaration,["horizon_minutes","as_of_utc","block_length_issue_clusters"]),"Explicit horizon, UTC cutoff and block required.");
   else need(fields(input.declaration,["holding_basis"])&&input.declaration.holding_basis==="fixed_long_only_no_liabilities","Explicit fixed long-only, no liabilities declaration required.");
   const bytes=new Uint8Array(input.bytes);copies.push(bytes);
   const snapshot={...input,declaration:{...input.declaration},pin:{...input.pin}} as ProjectInput;
   const hash=await sha256(bytes);
   need(!hashes.has(hash),"Duplicate source bytes across families.");hashes.add(hash);
   if(snapshot.pin.mode==="supplied")need(hash===snapshot.pin.expected,"Supplied file SHA-256 does not match.");
   prepared.push({input:snapshot,bytes,hash,pin_status:snapshot.pin.mode==="supplied"?"supplied_pin_matches":"local_computed"});
  }
  const result:Item[]=[];
  for(const {input,bytes,pin_status,hash} of prepared.sort((a,b)=>PROJECT_KINDS.indexOf(a.input.kind)-PROJECT_KINDS.indexOf(b.input.kind))){
   active=input.kind;phase="calculation";
   const common={pin_status,input_identity_checked:true as const,source_recomputed:true as const};
   if(input.kind==="strategy"){
    const b=await validateExternalCsv(bytes,input.declaration);need(b.input.sha256===hash,"Input identity changed.");
    result.push({...common,kind:"strategy",unit:"paired_return_observations",observations:b.coverage.observations,paired:b.coverage.observations,status:"descriptive_paired_returns",receipt:await browserReceipt(b)});
   }else if(input.kind==="forecast"){
    const b=await validateForecastCsv(bytes,input.declaration);need(b.input.sha256===hash,"Input identity changed.");
    result.push({...common,kind:"forecast",unit:"issued_forecast_rows",observations:b.coverage.issued_rows,paired:b.paired.count,status:b.paired.count?"paired_forecast_support":"no_paired_forecast_support",receipt:await forecastBrowserReceipt(b)});
   }else{
    const b=await validatePortfolioJson(bytes);need(b.input.sha256===hash,"Input identity changed.");
    result.push({...common,kind:"portfolio",unit:"fixed_basket_snapshot",observations:1,paired:null,status:b.complete_portfolio.nav_complete?"complete_snapshot_arithmetic":"whole_nav_withheld",receipt:await portfolioBrowserReceipt(b)});
   }
  }
  return result;
 }catch(e){if(active)throw new ProjectInputError(active,phase,e instanceof Error?e.message:"Local validation failed.");throw e;}finally{copies.forEach(b=>b.fill(0));}
}
export function demoProjectInputs():ProjectInput[]{
 return [{kind:"strategy",bytes:new TextEncoder().encode(DEMO_CSV),pin:{mode:"local_computed"},declaration:{basis:"gross",calendar:"business_daily"}},
 {kind:"forecast",bytes:demoForecastBytes(),pin:{mode:"supplied",expected:DEMO_FORECAST_PIN},declaration:DEMO_FORECAST_DECLARATION},
 {kind:"portfolio",bytes:demoPortfolioBytes(),pin:{mode:"supplied",expected:PORTFOLIO_DEMO_PIN},declaration:{holding_basis:"fixed_long_only_no_liabilities"}}];
}
export function projectManifest(items:Item[],origin:"local_files"|"generated_demo"){
 need(origin==="local_files"||origin==="generated_demo","Unknown project origin.");
 need(items.length>=1&&items.length<=3&&new Set(items.map(r=>r.kind)).size===items.length,"Invalid project result set.");
 for(const r of items){
  need(PROJECT_KINDS.includes(r.kind)&&r.source_recomputed===true&&r.input_identity_checked===true&&["local_computed","supplied_pin_matches"].includes(r.pin_status)&&Number.isSafeInteger(r.observations)&&r.observations>=1&&r.observations<=4096,"Invalid project summary facts.");
  if(r.kind==="strategy")need(r.unit==="paired_return_observations"&&r.observations>=2&&r.paired===r.observations&&r.status==="descriptive_paired_returns","Invalid strategy summary facts.");
  else if(r.kind==="forecast")need(r.unit==="issued_forecast_rows"&&r.paired!==null&&Number.isSafeInteger(r.paired)&&r.paired>=0&&r.paired<=r.observations&&r.status===(r.paired?"paired_forecast_support":"no_paired_forecast_support"),"Invalid forecast summary facts.");
  else need(r.unit==="fixed_basket_snapshot"&&r.observations===1&&r.paired===null&&["complete_snapshot_arithmetic","whole_nav_withheld"].includes(r.status),"Invalid portfolio summary facts.");
 }
 const rows=items.slice().sort((a,b)=>PROJECT_KINDS.indexOf(a.kind)-PROJECT_KINDS.indexOf(b.kind)).map(r=>({kind:r.kind,reported_unit:r.unit,reported_units:r.observations,paired_support_count:r.paired,status:r.status,pin_status:r.pin_status,input_identity_checked:true,source_recomputed:true}));
 return {schema:"quantai-private-browser-project-manifest-v1",scope:"local descriptive project; separate family calculations",origin,
 items:rows,missing_kinds:PROJECT_KINDS.filter(k=>!items.some(r=>r.kind===k)),unknown:["cross_family_data_provenance_and_license","actual_as_issued_information","input_authenticity","model_selection_and_prospective_skill","market_execution_quality","security_and_regulatory_eligibility"],
 limitations:["Observation units are not pooled or ranked.","Supplied pins matching input bytes do not prove independence or authenticity; locally computed pins are not attestation.","Bundled generated fixtures are synthetic and their built-in pins are not independent customer attestations.","Logical and arithmetic checks do not establish real-world validity.","Browser envelopes are distinct from native project receipts."],
 authorization:{commercial_release:false,data_redistribution:false,model_performance:false,valuation:false,actual_orders:false,security_clearance:false}};
}
export async function projectManifestReceipt(items:Item[],origin:"local_files"|"generated_demo"){
 const body=projectManifest(items,origin);return deskCanonical({schema:"quantai-private-browser-project-envelope-v1",encoding:"sorted_keys_ecmascript_json_utf8",body,content_sha256:await sha256(new TextEncoder().encode(deskCanonical(body)))})+"\n";
}
export type ProjectResult=Awaited<ReturnType<typeof runLocalProject>>;
