/** Local binary forecast validation, matching the Python M1097–1104 decoded contract. */
import { sha256 } from "./externalStrategyValidation";
export const FORECAST_MAX_BYTES=512*1024,FORECAST_MAX_ROWS=4096;
export const FORECAST_HEADER="instrument,issue_utc,target_utc,label_available_utc,label,model_probability,baseline_probability";
export const FORECAST_EPSILON=1e-6,FORECAST_BOOTSTRAP_DRAWS=1000,FORECAST_BOOTSTRAP_SEED=271828;
export const DEMO_FORECAST_PIN="2f4e3253997e649729b2e9a40439a7fbce8de4eaeac094094a06026bca0940a4";
const DEMO_BASE64="aW5zdHJ1bWVudCxpc3N1ZV91dGMsdGFyZ2V0X3V0YyxsYWJlbF9hdmFpbGFibGVfdXRjLGxhYmVsLG1vZGVsX3Byb2JhYmlsaXR5LGJhc2VsaW5lX3Byb2JhYmlsaXR5ClNZTjAsMjAyNC0wMS0wMVQwMDowMDowMFosMjAyNC0wMS0wMVQwMTowMDowMFosMjAyNC0wMS0wMVQwMToxNTowMFosMCwwLjg1LDAuNDUKU1lOMSwyMDI0LTAxLTAxVDAwOjAwOjAwWiwyMDI0LTAxLTAxVDAxOjAwOjAwWiwyMDI0LTAxLTAxVDAxOjE1OjAwWiwxLDAuMzUsMC41NQpTWU4wLDIwMjQtMDEtMDJUMDA6MDA6MDBaLDIwMjQtMDEtMDJUMDE6MDA6MDBaLDIwMjQtMDEtMDJUMDE6MTU6MDBaLDEsMC4zNSwwLjQ1ClNZTjEsMjAyNC0wMS0wMlQwMDowMDowMFosMjAyNC0wMS0wMlQwMTowMDowMFosMjAyNC0wMS0wMlQwMToxNTowMFosMCwwLjQ1LDAuNTUKU1lOMCwyMDI0LTAxLTAzVDAwOjAwOjAwWiwyMDI0LTAxLTAzVDAxOjAwOjAwWiwyMDI0LTAxLTAzVDAxOjE1OjAwWiwwLCwwLjQ1ClNZTjEsMjAyNC0wMS0wM1QwMDowMDowMFosMjAyNC0wMS0wM1QwMTowMDowMFosMjAyNC0wMS0wM1QwMToxNTowMFosMSwsMC41NQpTWU4wLDIwMjQtMDEtMDRUMDA6MDA6MDBaLDIwMjQtMDEtMDRUMDE6MDA6MDBaLDIwMjQtMDEtMDRUMDE6MTU6MDBaLDEsMC43NSwwLjQ1ClNZTjEsMjAyNC0wMS0wNFQwMDowMDowMFosMjAyNC0wMS0wNFQwMTowMDowMFosMjAyNC0wMS0wNFQwMToxNTowMFosMCwwLjg1LDAuNTUKU1lOMCwyMDI0LTAxLTA1VDAwOjAwOjAwWiwyMDI0LTAxLTA1VDAxOjAwOjAwWiwyMDI0LTAxLTA1VDAxOjE1OjAwWiwwLDAuODUsMC40NQpTWU4xLDIwMjQtMDEtMDVUMDA6MDA6MDBaLDIwMjQtMDEtMDVUMDE6MDA6MDBaLDIwMjQtMDEtMDVUMDE6MTU6MDBaLDEsMC4zNSwKU1lOMCwyMDI0LTAxLTA2VDAwOjAwOjAwWiwyMDI0LTAxLTA2VDAxOjAwOjAwWiwyMDI0LTAxLTA2VDAxOjE1OjAwWiwxLDAuMzUsMC40NQpTWU4xLDIwMjQtMDEtMDZUMDA6MDA6MDBaLDIwMjQtMDEtMDZUMDE6MDA6MDBaLDIwMjQtMDEtMDZUMDE6MTU6MDBaLDAsMC40NSwwLjU1ClNZTjAsMjAyNC0wMS0wN1QwMDowMDowMFosMjAyNC0wMS0wN1QwMTowMDowMFosMjAyNC0wMS0wN1QwMToxNTowMFosMCwwLjQ1LDAuNDUKU1lOMSwyMDI0LTAxLTA3VDAwOjAwOjAwWiwyMDI0LTAxLTA3VDAxOjAwOjAwWiwyMDI0LTAxLTA3VDAxOjE1OjAwWiwxLDAuNzUsMC41NQpTWU4wLDIwMjQtMDEtMDhUMDA6MDA6MDBaLDIwMjQtMDEtMDhUMDE6MDA6MDBaLDIwMjQtMDEtMDhUMDE6MTU6MDBaLDEsMC43NSwwLjQ1ClNZTjEsMjAyNC0wMS0wOFQwMDowMDowMFosMjAyNC0wMS0wOFQwMTowMDowMFosMjAyNC0wMS0wOFQwMToxNTowMFosMCwwLjg1LDAuNTUKU1lOMCwyMDI0LTAxLTA5VDAwOjAwOjAwWiwyMDI0LTAxLTA5VDAxOjAwOjAwWiwyMDI0LTAxLTIxVDAwOjAwOjAwWiwwLDAuODUsMC40NQpTWU4xLDIwMjQtMDEtMDlUMDA6MDA6MDBaLDIwMjQtMDEtMDlUMDE6MDA6MDBaLDIwMjQtMDEtMDlUMDE6MTU6MDBaLDEsMC4zNSwwLjU1ClNZTjAsMjAyNC0wMS0xMFQwMDowMDowMFosMjAyNC0wMS0xMFQwMTowMDowMFosMjAyNC0wMS0xMFQwMToxNTowMFosMSwwLjM1LDAuNDUKU1lOMSwyMDI0LTAxLTEwVDAwOjAwOjAwWiwyMDI0LTAxLTEwVDAxOjAwOjAwWiwyMDI0LTAxLTEwVDAxOjE1OjAwWiwwLDAuNDUsMC41NQpTWU4wLDIwMjQtMDEtMTFUMDA6MDA6MDBaLDIwMjQtMDEtMTFUMDE6MDA6MDBaLDIwMjQtMDEtMTFUMDE6MTU6MDBaLDAsMC40NSwwLjQ1ClNZTjEsMjAyNC0wMS0xMVQwMDowMDowMFosMjAyNC0wMS0xMVQwMTowMDowMFosLCwwLjc1LDAuNTUKU1lOMCwyMDI0LTAxLTEyVDAwOjAwOjAwWiwyMDI0LTAxLTEyVDAxOjAwOjAwWiwyMDI0LTAxLTEyVDAxOjE1OjAwWiwxLDAuNzUsMC40NQpTWU4xLDIwMjQtMDEtMTJUMDA6MDA6MDBaLDIwMjQtMDEtMTJUMDE6MDA6MDBaLDIwMjQtMDEtMTJUMDE6MTU6MDBaLDAsMC44NSwwLjU1ClNZTjAsMjAyNC0wMS0xM1QwMDowMDowMFosMjAyNC0wMS0xM1QwMTowMDowMFosMjAyNC0wMS0xM1QwMToxNTowMFosMCwwLjg1LDAuNDUKU1lOMSwyMDI0LTAxLTEzVDAwOjAwOjAwWiwyMDI0LTAxLTEzVDAxOjAwOjAwWiwyMDI0LTAxLTEzVDAxOjE1OjAwWiwxLDAuMzUsMC41NQpTWU4wLDIwMjQtMDEtMTRUMDA6MDA6MDBaLDIwMjQtMDEtMTRUMDE6MDA6MDBaLDIwMjQtMDEtMTRUMDE6MTU6MDBaLDEsMC4zNSwwLjQ1ClNZTjEsMjAyNC0wMS0xNFQwMDowMDowMFosMjAyNC0wMS0xNFQwMTowMDowMFosMjAyNC0wMS0xNFQwMToxNTowMFosMCwwLjQ1LDAuNTUKU1lOMCwyMDI0LTAxLTE1VDAwOjAwOjAwWiwyMDI0LTAxLTE1VDAxOjAwOjAwWiwyMDI0LTAxLTE1VDAxOjE1OjAwWiwwLDAuNDUsMC40NQpTWU4xLDIwMjQtMDEtMTVUMDA6MDA6MDBaLDIwMjQtMDEtMTVUMDE6MDA6MDBaLDIwMjQtMDEtMTVUMDE6MTU6MDBaLDEsMC43NSwwLjU1ClNZTjAsMjAyNC0wMS0xNlQwMDowMDowMFosMjAyNC0wMS0xNlQwMTowMDowMFosMjAyNC0wMS0xNlQwMToxNTowMFosMSwwLjc1LDAuNDUKU1lOMSwyMDI0LTAxLTE2VDAwOjAwOjAwWiwyMDI0LTAxLTE2VDAxOjAwOjAwWiwyMDI0LTAxLTE2VDAxOjE1OjAwWiwwLDAuODUsMC41NQpTWU4wLDIwMjQtMDEtMTdUMDI6MDA6MDBaLDIwMjQtMDEtMTdUMDM6MDA6MDBaLCwsMC42LDAuNQo=";
export type ForecastDeclaration={horizon_minutes:number;as_of_utc:string;block_length_issue_clusters:number};
export const DEMO_FORECAST_DECLARATION:ForecastDeclaration={horizon_minutes:60,as_of_utc:"2024-01-17T02:00:00Z",block_length_issue_clusters:3};
export const demoForecastBytes=()=>Uint8Array.from(atob(DEMO_BASE64),c=>c.charCodeAt(0));
const NUM=/^-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?$/,UTC=/^(?:19|20|21)\d{2}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/,INSTR=/^[A-Za-z0-9][A-Za-z0-9._-]{0,31}$/;
const EDGES=Array.from({length:11},(_,i)=>i/10);
export type ForecastRow={instrument:string;issue:string;target:string;available:string|null;label:number|null;model:number|null;baseline:number|null};
function fail(message:string):never{throw Error(message);}
function parseUtc(value:string):number{
 if(typeof value!=="string"||!UTC.test(value))fail("Expected canonical UTC timestamp (1900–2199, second precision).");
 const t=Date.parse(value);
 if(!Number.isFinite(t)||new Date(t).toISOString().replace(".000Z","Z")!==value)fail("Invalid UTC timestamp.");
 return t;
}
function declaration(d:ForecastDeclaration):number{
 if(!d||!Number.isInteger(d.horizon_minutes)||d.horizon_minutes<1||d.horizon_minutes>10080)
  fail("Horizon must be an explicit integer from 1 to 10,080 minutes.");
 if(!Number.isInteger(d.block_length_issue_clusters)||d.block_length_issue_clusters<1||d.block_length_issue_clusters>32)
  fail("Block length must be an explicit integer from 1 to 32 issue clusters.");
 return parseUtc(d.as_of_utc);
}
/** Exact decimal admission before conversion to binary64, including rounded-to-one aliases. */
function probability(cell:string):number|null{
 if(cell==="")return null;
 if(cell.length>48||!NUM.test(cell))fail("Invalid probability cell.");
 const [mantissa,exponent="0"]=cell.split(/[eE]/),digits=mantissa.replace("-","").split(".");
 const coefficient=(digits[0]+(digits[1]||"")).replace(/^0+/,"");
 const exp=BigInt(exponent)-BigInt((digits[1]||"").length);
 if(exp < -1999999999999999997n || exp>999999999999999999n)fail("Probability decimal exponent outside admitted domain.");
 if(coefficient){
  const power=exp+BigInt(coefficient.length-1);
  if(mantissa.startsWith("-")||power>0n||(power===0n&&!/^10*$/.test(coefficient)))
   fail("Probability outside exact unit interval.");
 }
 const p=Number(cell);
 if(!Number.isFinite(p)||p<0||p>1)fail("Probability outside finite unit interval.");
 if(p===0&&coefficient)fail("Probability underflow.");
 return p===0?0:p;
}
export function parseForecastCsv(bytes:Uint8Array,d:ForecastDeclaration):ForecastRow[]{
 declaration(d);
 if(!(bytes instanceof Uint8Array)||!bytes.length||bytes.length>FORECAST_MAX_BYTES)fail("Forecast CSV outside 512 KiB byte bound.");
 for(const b of bytes)if(b!==10&&b!==13&&(b<32||b>126))fail("Forecast CSV requires ASCII text.");
 const text=new TextDecoder("utf-8",{fatal:true}).decode(bytes);
 if(text.includes("\r")&&/[\n\r]/.test(text.replace(/\r\n/g,"")))fail("Use consistent LF or CRLF.");
 const lines=text.replace(/\r\n/g,"\n").split("\n");if(lines[lines.length-1]==="")lines.pop();
 if(lines[0]!==FORECAST_HEADER)fail("Unexpected forecast CSV header.");
 if(lines.length<2||lines.length>FORECAST_MAX_ROWS+1)fail("Forecast CSV must contain 1–4,096 rows.");
 const rows:ForecastRow[]=[];
 for(const line of lines.slice(1)){
  const c=line.split(",");if(c.length!==7)fail("Malformed forecast CSV row.");
  const [instrument,issue,target,available,label,model,baseline]=c;
  if(!INSTR.test(instrument))fail("Invalid instrument key.");
  const start=parseUtc(issue),end=parseUtc(target);
  if(issue>d.as_of_utc)fail("Issue after cutoff.");
  if(end-start!==d.horizon_minutes*60000)fail("Target inconsistent with declared horizon.");
  const previous=rows[rows.length-1];
  if(previous&&(issue<previous.issue||(issue===previous.issue&&instrument<=previous.instrument)))fail("Forecast keys must be strictly ordered and unique.");
  if(Boolean(available)!==Boolean(label))fail("Label and availability must be both present or both empty.");
  if(available&&(parseUtc(available)<end||available<=issue))fail("Label availability precedes target or issue.");
  if(label&&label!=="0"&&label!=="1")fail("Labels must be literal zero or one.");
  rows.push({instrument,issue,target,available:available||null,label:label?Number(label):null,model:probability(model),baseline:probability(baseline)});
 }
 return rows;
}
const observed=(r:ForecastRow,cutoff:string)=>r.label!==null&&r.available!==null&&r.available<=cutoff;
const ratio=(a:number,b:number)=>b?a/b:null;
/** Compensated sum for near-cancelling loss differences, within stated numeric parity tolerance. */
function fsum(xs:number[]):number{
 let s=0,c=0;
 for(const x of xs){const t=s+x;c+=Math.abs(s)>=Math.abs(x)?(s-t)+x:(x-t)+s;s=t;}
 return s+c;
}
function supports(rows:ForecastRow[]){
 const model=rows.filter(r=>r.model!==null).length,baseline=rows.filter(r=>r.baseline!==null).length,
       joint=rows.filter(r=>r.model!==null&&r.baseline!==null).length;
 return {model,baseline,joint,model_coverage:ratio(model,rows.length),baseline_coverage:ratio(baseline,rows.length),joint_coverage:ratio(joint,rows.length)};
}
function coverage(rows:ForecastRow[],cutoff:string){
 const eligible=rows.filter(r=>observed(r,cutoff)),n=eligible.length,matured=rows.filter(r=>r.target<=cutoff).length,
 support=supports(eligible);
 return {issued_rows:rows.length,instrument_count:new Set(rows.map(r=>r.instrument)).size,
  issue_cluster_count:new Set(rows.map(r=>r.issue)).size,first_issue_utc:rows[0].issue,last_issue_utc:rows[rows.length-1].issue,
  matured_targets:matured,future_targets:rows.length-matured,label_observed_by_cutoff:n,
  label_available_after_cutoff:rows.filter(r=>r.available!==null&&r.available>cutoff).length,
  missing_label_and_availability:rows.filter(r=>r.label===null).length,matured_target_no_eligible_label:matured-n,
  all_issued_support:supports(rows),eligible_label_support:{...support,
   model_only:support.model-support.joint,baseline_only:support.baseline-support.joint,both_abstain:n-support.model-support.baseline+support.joint}};
}
function loss(p:number,y:number):[number,number,boolean]{
 const clipped=Math.max(FORECAST_EPSILON,Math.min(1-FORECAST_EPSILON,p));
 return [(p-y)*(p-y),y?-Math.log(clipped):-Math.log1p(-clipped),clipped!==p];
}
export type Bin={lower:number;upper:number;upper_inclusive:boolean;count:number;mean_probability:number|null;observed_frequency:number|null;small_sample:boolean};
export type Score={paired_count:number;brier:number|null;clipped_log_loss:number|null;clipped_probability_count:number;calibration_bins:Bin[];calibration_ece_fixed_bins:number|null};
function score(ps:number[],ys:number[]){
 const losses=ps.map((p,i)=>loss(p,ys[i])),brier=losses.map(l=>l[0]),logs=losses.map(l=>l[1]),n=losses.length;
 const groups:Array<Array<[number,number]>>=Array.from({length:10},()=>[]);
 ps.forEach((p,i)=>{let index=0;while(index<9&&p>=EDGES[index+1])index++;groups[index].push([p,ys[i]]);});
 let ece=0;
 const bins:Bin[]=groups.map((group,i)=>{
  const cnt=group.length,mean=cnt?fsum(group.map(x=>x[0]))/cnt:null,event=cnt?fsum(group.map(x=>x[1]))/cnt:null;
  if(mean!==null&&event!==null)ece+=cnt*Math.abs(mean-event);
  return {lower:EDGES[i],upper:EDGES[i+1],upper_inclusive:i===9,count:cnt,mean_probability:mean,observed_frequency:event,small_sample:cnt<20};
 });
 const metrics:Score={paired_count:n,brier:n?fsum(brier)/n:null,clipped_log_loss:n?fsum(logs)/n:null,
  clipped_probability_count:losses.filter(x=>x[2]).length,calibration_bins:bins,calibration_ece_fixed_bins:n?ece/n:null};
 return {metrics,brier,logs};
}
/** Reproduce CPython Random(integer seed) MT19937 getrandbits and rejection randrange for bounded draws. */
export class PythonSeededMt {
 private mt=new Uint32Array(624);
 private index=624;
 constructor(seed:number){
  if(!Number.isInteger(seed)||seed<0||seed>0xffffffff)fail("Expected uint32 seed.");
  const mt=this.mt;
  mt[0]=19650218;
  for(let i=1;i<624;i++)mt[i]=(Math.imul(1812433253,mt[i-1]^(mt[i-1]>>>30))+i)>>>0;
  let i=1;
  for(let k=624;k>0;k--){
   mt[i]=((mt[i]^Math.imul(mt[i-1]^(mt[i-1]>>>30),1664525))+seed)>>>0;
   i++;if(i>=624){mt[0]=mt[623];i=1;}
  }
  for(let k=623;k>0;k--){
   mt[i]=((mt[i]^Math.imul(mt[i-1]^(mt[i-1]>>>30),1566083941))-i)>>>0;
   i++;if(i>=624){mt[0]=mt[623];i=1;}
  }
  mt[0]=0x80000000;
 }
 uint32():number{
  if(this.index>=624){
   const mt=this.mt;
   for(let i=0;i<624;i++){
    const y=(mt[i]&0x80000000)|(mt[(i+1)%624]&0x7fffffff);
    mt[i]=(mt[(i+397)%624]^(y>>>1)^((y&1)?0x9908b0df:0))>>>0;
   }
   this.index=0;
  }
  let y=this.mt[this.index++];y^=y>>>11;y^=(y<<7)&0x9d2c5680;y^=(y<<15)&0xefc60000;y^=y>>>18;return y>>>0;
 }
 randrange(n:number):number{
  if(!Number.isInteger(n)||n<1||n>FORECAST_MAX_ROWS)fail("Invalid bootstrap range.");
  const k=32-Math.clz32(n);let r=0;
  do{r=this.uint32()>>>(32-k);}while(r>=n);
  return r;
 }
}
export type Uncertainty={
 method:"noncircular_moving_contiguous_issue_cluster_percentile";seed:number;planned_draws:number;block_length_issue_clusters:number;
 issue_clusters:number;paired_issue_clusters:number;retains_zero_paired_issue_clusters:true;valid_draws:number;
 status:"withheld_small_sample"|"withheld_insufficient_valid_draws"|"descriptive_percentile_only";
 brier_gap_interval:[number,number]|null;clipped_log_gap_interval:[number,number]|null
};
function percentile(v:number[],q:number):number{const pos=q*(v.length-1),k=Math.floor(pos),f=pos-k;return k+1===v.length?v[k]:v[k]+f*(v[k+1]-v[k]);}
export function clusterBootstrap(clusters:ReadonlyArray<readonly [number,number,number]>,block:number):Uncertainty{
 const n=clusters.length,observed=clusters.filter(c=>c[0]>0).length;
 const res:Uncertainty={method:"noncircular_moving_contiguous_issue_cluster_percentile",seed:FORECAST_BOOTSTRAP_SEED,planned_draws:FORECAST_BOOTSTRAP_DRAWS,
  block_length_issue_clusters:block,issue_clusters:n,paired_issue_clusters:observed,retains_zero_paired_issue_clusters:true,
  valid_draws:0,status:"withheld_small_sample",brier_gap_interval:null,clipped_log_gap_interval:null};
 if(n<Math.max(12,4*block)||observed<12)return res;
 const counts=[0],briers=[0],logs=[0];
 for(const [count,brier,log] of clusters){counts.push(counts[counts.length-1]+count);briers.push(briers[briers.length-1]+brier);logs.push(logs[logs.length-1]+log);}
 const rng=new PythonSeededMt(FORECAST_BOOTSTRAP_SEED),bd:number[]=[],ld:number[]=[];
 for(let j=0;j<FORECAST_BOOTSTRAP_DRAWS;j++){
  let count=0,brier=0,log=0,remaining=n;
  while(remaining){
   const start=rng.randrange(n-block+1),take=Math.min(remaining,block),end=start+take;
   count+=counts[end]-counts[start];brier+=briers[end]-briers[start];log+=logs[end]-logs[start];remaining-=take;
  }
  if(count){bd.push(brier/count);ld.push(log/count);}
 }
 res.valid_draws=bd.length;
 if(bd.length<.95*FORECAST_BOOTSTRAP_DRAWS){res.status="withheld_insufficient_valid_draws";return res;}
 res.status="descriptive_percentile_only";
 bd.sort((a,b)=>a-b);ld.sort((a,b)=>a-b);
 res.brier_gap_interval=[percentile(bd,.025),percentile(bd,.975)];res.clipped_log_gap_interval=[percentile(ld,.025),percentile(ld,.975)];
 return res;
}
export async function validateForecastCsv(bytes:Uint8Array,d:ForecastDeclaration){
 const rows=parseForecastCsv(bytes,d),paired=rows.filter(r=>observed(r,d.as_of_utc)&&r.model!==null&&r.baseline!==null);
 const labels=paired.map(r=>r.label!),m=score(paired.map(r=>r.model!),labels),b=score(paired.map(r=>r.baseline!),labels);
 const bd=m.brier.map((x,i)=>x-b.brier[i]),ld=m.logs.map((x,i)=>x-b.logs[i]);
 const byIssue=new Map<string,{count:number;b:number[];l:number[]}>();
 rows.forEach(r=>{if(!byIssue.has(r.issue))byIssue.set(r.issue,{count:0,b:[],l:[]});});
 paired.forEach((r,i)=>{const g=byIssue.get(r.issue)!;g.count++;g.b.push(bd[i]);g.l.push(ld[i]);});
 const clusters=Array.from(byIssue.values(),g=>[g.count,fsum(g.b),fsum(g.l)] as const),n=paired.length;
 let skill:number|null=null,skill_status="withheld_no_paired_support";
 if(n){
  if(b.metrics.brier!<=0)skill_status="withheld_zero_or_rounded_zero_baseline";
  else{const c=1-m.metrics.brier!/b.metrics.brier!;if(Number.isFinite(c)){skill=c;skill_status="defined";}else skill_status="withheld_nonfinite_ratio";}
 }
 return {
  schema:"quantai-external-forecast-validation-v1" as const,scope:"descriptive_only" as const,
  input:{sha256:await sha256(bytes),bytes:bytes.length},
  declarations:{horizon_minutes:d.horizon_minutes,as_of_utc:d.as_of_utc,block_length_issue_clusters:d.block_length_issue_clusters,probability_units:"binary_event_probability"},
  coverage:coverage(rows,d.as_of_utc),model:m.metrics,baseline:b.metrics,
  paired:{count:n,positive_labels:fsum(labels),brier_gap_model_minus_baseline:n?fsum(bd)/n:null,brier_skill_over_baseline:skill,brier_skill_status:skill_status,
   clipped_log_gap_model_minus_baseline:n?fsum(ld)/n:null},
  uncertainty:clusterBootstrap(clusters,d.block_length_issue_clusters),
  provenance:{timing_and_labels:"externally_asserted_not_independently_verified",unknown:["actual_issue_and_label_publication_clocks","data_lineage_and_rights",
   "target_definition_and_label_accuracy","training_holdout_and_selection","missing_forecasts_and_label_selection_mechanism","deployment_distribution"]},
  limitations:{numeric_semantics:"Binary64 arithmetic; tiny positive squared losses can round to zero. Nonfinite skill withheld.",
   clipped_log_epsilon:FORECAST_EPSILON,clipped_log_semantics:"Diagnostic on clipped probabilities; not full strict log score for original probabilities.",
   abstention:"Scores only paired available forecasts and labels; omitted support may change ranking.",
   calibration:"Fixed probability bins, descriptive ECE; small bins are not evidence of calibration.",
   timing:"Logical clocks checked; input alone cannot establish real as-issued availability or prevent training leakage.",
   bootstrap:"Contiguous supplied issue groups, not equal elapsed time; row-weighted percentile sensitivity, no coverage guarantee.",
   prespecification:"Horizon, cutoff and block length declared by caller; prior registration is not established.",
   decision:"No research certification, deployment guarantee, financial advice or trading instruction."}
 };
}
export type ForecastValidationBody=Awaited<ReturnType<typeof validateForecastCsv>>;
function canonical(v:unknown):string{
 if(v===null||typeof v==="boolean"||typeof v==="string")return JSON.stringify(v);
 if(typeof v==="number"){if(!Number.isFinite(v))fail("Invalid aggregate number.");return JSON.stringify(v);}
 if(Array.isArray(v))return "["+v.map(canonical).join(",")+"]";
 if(v&&typeof v==="object"){const o=v as Record<string,unknown>;return "{"+Object.keys(o).sort().map(k=>JSON.stringify(k)+":"+canonical(o[k])).join(",")+"}";}
 return fail("Invalid aggregate value.");
}
export async function forecastBrowserReceipt(body:ForecastValidationBody){
 const content_sha256=await sha256(new TextEncoder().encode(canonical(body)));
 return canonical({schema:"quantai-external-forecast-validation-browser-envelope-v1",encoding:"sorted_keys_ecmascript_json_utf8",body,content_sha256})+"\n";
}
