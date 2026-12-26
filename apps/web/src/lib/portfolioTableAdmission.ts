import {TABLE_MAX,TABLE_CONFIG_MAX,TABLE_TOTAL_MAX,inputNames,type TableFormat,type InputName,type PortfolioTableResult} from "./privatePortfolioTables";
export type Role=InputName|"config";
export const tableRoleCap=(r:Role)=>r==="config"?TABLE_CONFIG_MAX:r==="native_json"?TABLE_TOTAL_MAX:TABLE_MAX;
export function tableAdmission(format:TableFormat,sizes:Partial<Record<Role,number>>,mode:""|"local_computed"|"supplied",pins:Partial<Record<Role,string>>,declared:boolean){
 const roles:Role[]=["config",...inputNames(format)];
 const rows=roles.map(role=>{
  const size=sizes[role],fileReady=typeof size==="number"&&Number.isSafeInteger(size)&&size>0&&size<=tableRoleCap(role);
  const pinReady=mode==="local_computed"||mode==="supplied"&&typeof pins[role]==="string"&&/^[0-9a-f]{64}$/.test(pins[role]!);
  return {role,size:fileReady?size:null,fileReady,pinReady};
 });
 const total=rows.filter(x=>x.role!=="config").reduce((a,x)=>a+(x.size??0),0);
 return {rows,total,totalReady:total<=TABLE_TOTAL_MAX,ready:declared&&mode!==""&&rows.every(x=>x.fileReady&&x.pinReady)&&total<=TABLE_TOTAL_MAX};
}
export function valuationBlockers(result:PortfolioTableResult){
 const c=result.receipt.coverage;
 return [
  {name:"Absent position marks",count:c.absent_mark_count,remedy:"Provide authorized marks or preserve explicit absent status; do not estimate missing prices."},
  {name:"Stale position marks",count:c.stale_mark_count,remedy:"Review declared valuation and mark clocks; obtain independently justified fresh marks."},
  {name:"Active currencies without usable FX",count:c.active_missing_fx_currency_count,remedy:"Supply fresh directional FX routes for active currencies; no inferred rate or zero substitution."}
 ];
}
