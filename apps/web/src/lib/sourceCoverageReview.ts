/** Source-free review of the fixed native CFTC current bridge aggregate, not the raw archives. */
import {sha256} from "./externalStrategyValidation";
import {deskCanonical} from "./privateEvidenceDesk";
export const COVERAGE_MAX_BYTES=128*1024;
export const COVERAGE_SCHEMA="quantai-cftc-current-capture-2026-bridge-v1";
export const NATIVE_WITNESS_PIN="6d26279ad7e2857cc6f0fd1461423800294b8077d452c32669d8a26ae60bf81d";
export const CATEGORY={ "099741":"Euro FX futures","133741":"Bitcoin futures","133742":"Micro Bitcoin futures","13874A":"E-mini S&P 500 futures"} as const;
export type Code=keyof typeof CATEGORY;
export const CODES=Object.keys(CATEGORY) as Code[];
export const YEARS=["2019","2020","2021","2022","2023","2024","2025","2026"] as const;
export const NEXT_DUE="2026-12-30T20:30:00+00:00";
export const SOURCE_FIXED={official_index:"https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalCompressed/index.htm",terms:"https://www.cftc.gov/WebPolicy/index.htm",schedule:"https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm",schedule_change:"https://www.cftc.gov/PressRoom/PressReleases/9336-26",receipt_sha256:"7a302e262b2481ee3023d7ebf9384bcfdc94ff33e2bd72c8a63df009afe8c122",historical_reference_aggregate_sha256:"d74b9fb2752acca5d6e57bc37fcbd7ec1847dfc15a5cb7ff83d626a3e9674087",rights:"conditional-review; acknowledge CFTC and assess possible third-party rights"};
export const PROTOCOL={actual_source:"futures-only TFF 2025/2026 history archive captured 2026-12-26",current_coverage_is_not_verified_real_time_feed:true,historical_reference:"exact 2019\u201324 local recomputation; no historical availability emulation in this bridge",capture_gate:"before exact response completion, not observed; at/after completion, observed snapshot only",schedule_note:"published tentative calendar, not original release receipt; December 16 transition to Monday/Wednesday labels, next scheduled December 30 no inferred as-of label",schedule_expected_mapping_assumption:"December release dates inferred as-of labels under stated weekly/semiweekly cadence and compared to captured labels",weekly_vs_semiweekly:"exact adjacent original source-label changes stratified by interval and phase, neither annualized nor treated as seven-day changes",units:"provider contract units per code, no pooling/notional/price/return",scope:"latest-label code coverage/reconciliation only; no raw open interest snapshot or trading signal"};
export const CLAIMS={historical_as_issued:false,actual_release_times_verified:false,source_late_verified:false,live_feed:false,forecast_or_edge:false,orders_authorized:false,commercial_clearance:false,raw_rows_exported:false};
export const ARCHIVES={
 "2025":{bytes:627068,sha256:"2ea0cda6395f7dd6501c27422be3763e1f2f5b41b768cfd36b871f092a07d438",payload_sha256:"ba2d986c65b5ebcf47af9ee7139e99f16353426994157be14529228192b1b645",source_rows:3686,contract_codes:92,first_label:"2025-01-07",latest_label:"2025-12-30",non_tuesday_label_count:1,source_interval_day_counts:{"6":1,"7":49,"8":1}},
 "2026":{bytes:753605,sha256:"6764523977fba58b2ac186812642a372f00f3d21053d30413a6c0a6e655de4ab",payload_sha256:"f2ec11dca423d38ffea6f204fdeb0615948932812f1bbe79e58bffb44c74e2da",source_rows:4680,contract_codes:112,first_label:"2026-01-06",latest_label:"2026-12-21",non_tuesday_label_count:3,source_interval_day_counts:{"2":1,"5":1,"6":1,"7":48}}
};
const HEADER="d06466b76647943cebbdab425b2a661d53f0ab7a60f890cf1aa581d167dfd05d";
const enc=(x:string)=>new TextEncoder().encode(x);
type O=Record<string,unknown>;
function need(x:unknown,m:string):asserts x{if(!x)throw Error(m);}
function fields(x:unknown,k:readonly string[]):O{need(x&&typeof x==="object"&&!Array.isArray(x),"Expected native coverage object.");const o=x as O;need(Object.keys(o).length===k.length&&k.every(z=>Object.prototype.hasOwnProperty.call(o,z)),"Unexpected or missing native coverage fields.");return o;}
function integer(x:unknown,lo:number,hi:number){need(typeof x==="number"&&Number.isSafeInteger(x)&&x>=lo&&x<=hi,"Coverage integer outside bounds.");return x;}
function pin(x:unknown){need(typeof x==="string"&&x.length===64&&/^[0-9a-f]{64}$/.test(x),"Lowercase SHA-256 pin required.");return x;}
function exact(x:unknown,y:unknown,m:string){need(deskCanonical(x)===deskCanonical(y),m);}
/** Python ensure_ascii=True normal form, including the native en dash in protocol text. */
export function nativeCoverageCanonical(value:unknown){return deskCanonical(value).replace(/[^\x00-\x7f]/g,c=>"\\u"+c.charCodeAt(0).toString(16).padStart(4,"0"));}
function clock(x:unknown):bigint{
 need(typeof x==="string"&&/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{6})?\+00:00$/.test(x),"Canonical UTC timestamp required.");
 const time=Date.parse(x.slice(0,19)+"Z");need(Number.isFinite(time)&&new Date(time).toISOString().slice(0,19)===x.slice(0,19),"Invalid UTC timestamp.");
 return BigInt(time)*1000n+BigInt(x.length===32?x.slice(20,26):"0");
}
function labels(x:unknown,n:number){need(Array.isArray(x)&&x.length<=(n||0)&&((x.length===0)===(n===0)),"Invalid provider label count.");let previous="";return x.map(s=>{need(typeof s==="string"&&s.length>0&&s.length<=250&&/^[\x20-\x7e]+$/.test(s)&&s.trim()===s&&s>previous,"Invalid/sorted provider label.");previous=s;return s;});}
type Counts={observed_labels:number;reconciled_labels:number;unit_labels:string[];identity_triplet_count:number};
function codeCounts(raw:unknown,n:number):Counts{
 const o=fields(raw,["observed_labels","reconciled_labels","unit_labels","identity_triplet_count"]),obs=integer(o.observed_labels,0,n),rec=integer(o.reconciled_labels,0,obs);
 return {observed_labels:obs,reconciled_labels:rec,unit_labels:labels(o.unit_labels,obs),identity_triplet_count:integer(o.identity_triplet_count,obs?1:0,obs)};
}
function commonCheck(n:number,codes:Record<Code,Counts>,common:unknown){const r=CODES.map(c=>codes[c].reconciled_labels);return integer(common,Math.max(0,r.reduce((a,b)=>a+b,0)-3*n),Math.min(...r));}
function comparison(raw:unknown){
 const o=fields(raw,["report_labels","contract_codes","quarantine_rows","all_four_common_reconciled_labels","selected_codes"]),n=integer(o.report_labels,50,54),contracts=integer(o.contract_codes,3,512),quarantine=integer(o.quarantine_rows,0,n*contracts),c=fields(o.selected_codes,CODES);
 const codes=Object.fromEntries(CODES.map(k=>[k,codeCounts(c[k],n)])) as Record<Code,Counts>;
 need(quarantine>=CODES.reduce((a,k)=>a+codes[k].observed_labels-codes[k].reconciled_labels,0),"Selected quarantines exceed annual quarantine.");
 return {report_labels:n,contract_codes:contracts,quarantine_rows:quarantine,all_four_common_reconciled_labels:commonCheck(n,codes,o.all_four_common_reconciled_labels),selected_codes:codes};
}
const INTERVAL_KEYS=["candidate","missing_source_label_between","noncomparable_or_unreconciled","published_change_missing","compared_exact_adjacent_source_label","published_oi_change_mismatch"];
function intervals(x:unknown,observations:number){
 need(x&&typeof x==="object"&&!Array.isArray(x),"Invalid interval group object.");const o=x as O,groups=Object.entries(o);need(groups.length<=Math.max(0,observations-1),"Too many interval groups.");
 let total=0;
 const result=Object.fromEntries(groups.map(([key,v])=>{
  need(/^(pre_transition|transition|semiweekly)\|[1-9][0-9]{0,2}d$/.test(key),"Invalid interval regime/date length.");
  need(v&&typeof v==="object"&&!Array.isArray(v),"Invalid interval count object.");const r=v as O;
  need(Object.hasOwnProperty.call(r,"candidate")&&Object.keys(r).every(k=>INTERVAL_KEYS.includes(k)),"Unknown interval diagnostic field.");
  const candidate=integer(r.candidate,1,Math.max(1,observations-1));const values=Object.fromEntries(Object.entries(r).map(([k,x])=>[k,integer(x,k==="published_oi_change_mismatch"?0:1,candidate)]));
  const get=(k:string)=>values[k]??0;
  need(get("missing_source_label_between")+get("noncomparable_or_unreconciled")+get("published_change_missing")+get("compared_exact_adjacent_source_label")===candidate&&get("published_oi_change_mismatch")<=get("compared_exact_adjacent_source_label"),"Interval candidate disposition mismatch.");
  total+=candidate;return [key,values];
 }));
 need(total===Math.max(0,observations-1),"Interval candidates must cover consecutive observed labels exactly.");return result;
}
function currentYear(raw:unknown,year:"2025"|"2026"){
 const o=fields(raw,["year","source_rows","report_labels","contract_codes","first_label","latest_label","non_tuesday_label_count","source_interval_day_counts","quarantine_rows","quarantine_by_code","max_abs_identity_residual_contracts","selected_codes","all_four_common_reconciled_labels"]),spec=ARCHIVES[year];
 need(o.year===Number(year)&&o.source_rows===spec.source_rows&&o.report_labels===52&&o.contract_codes===spec.contract_codes&&o.first_label===spec.first_label&&o.latest_label===spec.latest_label&&o.non_tuesday_label_count===spec.non_tuesday_label_count,"Registered current-year coverage differs.");
 exact(o.source_interval_day_counts,spec.source_interval_day_counts,"Current source-label axis differs.");
 const total=integer(o.quarantine_rows,0,spec.source_rows),max=integer(o.max_abs_identity_residual_contracts,0,10**12),q=o.quarantine_by_code;
 need(q&&typeof q==="object"&&!Array.isArray(q),"Invalid quarantine map.");let qsum=0;
 for(const [code,v] of Object.entries(q)){need(/^[A-Z0-9+]{6}$/.test(code),"Invalid quarantine code.");qsum+=integer(v,1,52);}
 need(qsum===total&&(total===0)===(max===0),"Quarantine/identity residual summary mismatch.");
 const c=fields(o.selected_codes,CODES);
 const selected=Object.fromEntries(CODES.map(code=>{
  const r=fields(c[code],["observed_labels","reconciled_labels","missing_source_labels","unit_labels","identity_triplet_count","name_labels","latest_label_status","interval_diagnostics"]);
  const counts=codeCounts({observed_labels:r.observed_labels,reconciled_labels:r.reconciled_labels,unit_labels:r.unit_labels,identity_triplet_count:r.identity_triplet_count},52);
  const obs=counts.observed_labels,rec=counts.reconciled_labels,status=r.latest_label_status;need(obs>0&&r.missing_source_labels===52-obs&&obs-rec===((q as O)[code]??0),"Selected coverage/quarantine identity mismatch.");
  need(status==="absent"&&obs<52||status==="quarantined"&&obs>rec||status==="reconciled"&&rec>0,"Latest selected label status incompatible with counts.");
  const diagnostic=intervals(r.interval_diagnostics,obs);if(obs===52){const candidates=Object.fromEntries(Object.entries(diagnostic).map(([k,v])=>[k,v.candidate]));exact(candidates,year==="2025"?{"pre_transition|6d":1,"pre_transition|7d":49,"pre_transition|8d":1}:{"pre_transition|7d":48,"semiweekly|2d":1,"semiweekly|5d":1,"transition|6d":1},"Complete source-label interval regimes do not match registered axis.");}
  return [code,{...counts,missing_source_labels:52-obs,name_labels:labels(r.name_labels,obs),latest_label_status:status,interval_diagnostics:diagnostic}];
 })) as Record<Code,Counts&{missing_source_labels:number;name_labels:string[];latest_label_status:string;interval_diagnostics:Record<string,Record<string,number>>}>;
 const common=commonCheck(52,selected,o.all_four_common_reconciled_labels);
 return {year:Number(year),source_rows:spec.source_rows,first_label:spec.first_label,latest_label:spec.latest_label,report_labels:52,contract_codes:spec.contract_codes,quarantine_rows:total,all_four_common_reconciled_labels:common,non_tuesday_label_count:spec.non_tuesday_label_count,source_interval_day_counts:spec.source_interval_day_counts,selected_codes:selected};
}
const BASE_CHECK={status:"captured_snapshot_available",latest_observed_report_label:"2026-12-21",latest_schedule_due_as_of_capture:"2026-12-23T20:30:00+00:00",latest_schedule_expected_label_status:"expected_label_observed",schedule_expected_label:"2026-12-21",archive_observation_age_calendar_days_at_capture:5,newer_release_due_since_capture:false,source_lateness_verified:false,due_schedule_labels_present:5,due_schedule_labels_known:5};
export async function reviewCoverage(raw:Uint8Array,expectedPin:string){
 need(raw instanceof Uint8Array&&raw.length>0&&raw.length<=COVERAGE_MAX_BYTES,"Bounded nonempty native coverage receipt required.");const bytes=new Uint8Array(raw);
 try{
 const fileSha=await sha256(bytes);need(fileSha===pin(expectedPin),"Supplied native file SHA-256 does not match.");
 for(const b of bytes)need(b===10||b>=32&&b<=126,"ASCII canonical native receipt required.");
 const text=new TextDecoder("utf-8",{fatal:true}).decode(bytes);let rawJson:unknown;try{rawJson=JSON.parse(text);}catch{throw Error("Malformed native JSON.");}
 const stack:[unknown,number][]=[[rawJson,0]];let count=0;while(stack.length){const [v,d]=stack.pop()!;need(++count<=20000&&d<=12,"Receipt structure exceeds bounds.");if(typeof v==="number")need(Number.isSafeInteger(v),"Only exact integer JSON counts allowed.");if(typeof v==="string")need(v.length<=2048,"Receipt text exceeds bounds.");if(v&&typeof v==="object")for(const y of Object.values(v))stack.push([y,d+1]);}
 const o=fields(rawJson,["schema","status","sources","protocol","current_years","chronological_coverage","current_snapshot_clock_checks","claims","aggregate_sha256"]);
 need(nativeCoverageCanonical(o)+"\n"===text,"Noncanonical or duplicate native JSON frame.");
 const body=Object.fromEntries(Object.entries(o).filter(([k])=>k!=="aggregate_sha256")),internal=pin(o.aggregate_sha256);need(await sha256(enc(nativeCoverageCanonical(body)))===internal,"Native aggregate body digest mismatch.");
 need(o.schema===COVERAGE_SCHEMA&&o.status==="official archive captured now; local aggregate only, not a live feed","Native schema or capture-only scope mismatch.");exact(o.protocol,PROTOCOL,"Unexpected native protocol.");exact(o.claims,CLAIMS,"Every clearance/forecast/live claim must remain false.");
 const sources=fields(o.sources,[...Object.keys(SOURCE_FIXED),"current_archives"]);for(const [k,v] of Object.entries(SOURCE_FIXED))need(sources[k]===v,"Unregistered native source/rights declaration.");
 const archives=fields(sources.current_archives,["2025","2026"]),clocks=Object.fromEntries((["2025","2026"] as const).map(y=>{
  const a=fields(archives[y],["year","source","request_start_utc","response_complete_utc","status","bytes","sha256","payload_sha256","header_sha256"]),s=ARCHIVES[y];
  need(a.year===Number(y)&&a.source==="https://www.cftc.gov/files/dea/history/fut_fin_txt_"+y+".zip"&&a.status===200&&a.bytes===s.bytes&&a.sha256===s.sha256&&a.payload_sha256===s.payload_sha256&&a.header_sha256===HEADER,"Registered archive commitment differs.");
  const start=clock(a.request_start_utc),complete=clock(a.response_complete_utc);need(start<=complete&&String(a.request_start_utc).startsWith("2026-12-26")&&String(a.response_complete_utc).startsWith("2026-12-26"),"Registered capture clock differs.");
  return [y,{start:String(a.request_start_utc),complete:String(a.response_complete_utc)}];
 })) as Record<"2025"|"2026",{start:string;complete:string}>;
 const current=fields(o.current_years,["2025","2026"]),detail={"2025":currentYear(current["2025"],"2025"),"2026":currentYear(current["2026"],"2026")};
 const chronological=fields(o.chronological_coverage,YEARS),annual=Object.fromEntries(YEARS.map(y=>[y,comparison(chronological[y])])) as Record<typeof YEARS[number],ReturnType<typeof comparison>>;
 for(const y of ["2025","2026"] as const){
  const d=detail[y],selected=Object.fromEntries(CODES.map(c=>{const {observed_labels,reconciled_labels,unit_labels,identity_triplet_count}=d.selected_codes[c];return [c,{observed_labels,reconciled_labels,unit_labels,identity_triplet_count}];}));
  exact(annual[y],{report_labels:d.report_labels,contract_codes:d.contract_codes,quarantine_rows:d.quarantine_rows,all_four_common_reconciled_labels:d.all_four_common_reconciled_labels,selected_codes:selected},"Current-year and chronological coverage do not reconcile.");
 }
 const checks=fields(o.current_snapshot_clock_checks,["before_observation","at_observation","one_microsecond_after_observation","next_tentative_release_due_stale_snapshot"]);
 exact(checks.before_observation,{status:"capture_not_observed_yet"},"Before-capture gate leaked observations.");exact(checks.at_observation,BASE_CHECK,"At-capture schedule status differs.");exact(checks.one_microsecond_after_observation,BASE_CHECK,"Post-capture status differs.");exact(checks.next_tentative_release_due_stale_snapshot,{...BASE_CHECK,status:"captured_snapshot_refresh_required",newer_release_due_since_capture:true},"Due refresh or no-lateness status differs.");
 return {fileSha,internal,annual,detail,clocks,registeredWitness:fileSha===NATIVE_WITNESS_PIN};
 }finally{bytes.fill(0);}
}
export type CoverageReview=Awaited<ReturnType<typeof reviewCoverage>>;
export type CoverageView="before"|"at_capture"|"next_due";
export function coverageView(r:CoverageReview,view:CoverageView){
 need(["before","at_capture","next_due"].includes(view),"Unknown capture view.");
 return {view,status:view==="before"?"capture_not_observed_yet":view==="next_due"?"captured_snapshot_refresh_required":"captured_snapshot_available",
  source_lateness_verified:false,actual_release_times_verified:false,historical_as_issued:false,
  ...(view==="before"?{coverage_exposed:false as const}:{coverage_exposed:true as const,latest_observed_report_label:r.detail["2026"].latest_label,latest_capture_complete_utc:r.clocks["2026"].complete,next_tentative_release_due_utc:NEXT_DUE,next_expected_label:null,due_schedule_labels_present:5,due_schedule_labels_known:5})};
}
export function coverageSummary(r:CoverageReview,view:CoverageView){
 const status=coverageView(r,view);
 const annual=status.coverage_exposed?YEARS.map(y=>({year:Number(y),report_labels:r.annual[y].report_labels,contract_codes:r.annual[y].contract_codes,quarantine_rows:r.annual[y].quarantine_rows,all_four_common_reconciled_labels:r.annual[y].all_four_common_reconciled_labels,selected:CODES.map(code=>({contract_code:code,category:CATEGORY[code],observed_labels:r.annual[y].selected_codes[code].observed_labels,reconciled_labels:r.annual[y].selected_codes[code].reconciled_labels,identity_triplet_count:r.annual[y].selected_codes[code].identity_triplet_count}))})): [];
 return {schema:"quantai-private-browser-cftc-coverage-summary-v1",scope:"source-free native aggregate review only",receipt_pin_matches:true,registered_native_witness_pin_matches:r.registeredWitness,original_sources_recomputed:false,view:status,annual,rights:"conditional-review; acknowledge CFTC and assess possible third-party rights",claims:CLAIMS,limitations:["Aggregate CFTC futures-only TFF archive coverage, not spot data, prices, raw positions or live market evidence.","Historical counts are retrospective source-label support, never as-issued observations or release vintages.","The next tentative scheduled release means refresh required, not a missing report label or source lateness. No inferred future report label.","Separate contract-code units and observation clocks are not pooled, annualized or treated as returns.","Matching supplied receipt pins and semantic checks do not authenticate original archives or guarantee independent provenance. Only an exact registered witness pin establishes byte identity with that particular aggregate.","Redacted output includes only coverage counts and fixed code categories, capture status and rights caveats; no raw rows, provider name/unit strings, source digests, prices or order data. Keep local pending rights review."]};
}
export async function coverageReceipt(r:CoverageReview,view:CoverageView){const body=coverageSummary(r,view);return deskCanonical({schema:"quantai-private-browser-cftc-coverage-envelope-v1",encoding:"sorted_keys_ecmascript_json_utf8",body,content_sha256:await sha256(enc(deskCanonical(body)))})+"\n";}
