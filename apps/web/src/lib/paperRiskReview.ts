/** Native M1369 shadow audit aggregate receipt review. Never replays original quote/intent sources. */
import {sha256} from "./externalStrategyValidation";
import {deskCanonical} from "./privateEvidenceDesk";
export const RISK_RECEIPT_CAP=128*1024;
export const RISK_DEMO_PIN="00e32fe9a6a9be0cb8ac03f91d804999da240a8e53b8f3c1efe664541157f446";
const DEMO="eyJjYXVzYWxfc2hhZG93X3ByZWZpeF9lcXVhbCI6dHJ1ZSwiY3V0b2ZmX2F0IjoiMjAyNi0wMS0wMVQwOTowMDoxMC4wMDAwMDAwMDBaIiwiZGFpbHlfcmVmZXJlbmNlIjoiZmlyc3QgY29tcGxldGUgcG9zaXRpdmUgTkFWIG9ic2VydmVkIGVhY2ggVVRDIGRheSwgbm90IG1pZG5pZ2h0IHNldHRsZW1lbnQiLCJmdWxsIjp7ImJhc2VsaW5lX2ZlZXNfY2VudHMiOjE4LCJiYXNlbGluZV9maWxsX2V2ZW50c19kdXJpbmdfc2hhZG93X2Jsb2NrIjo0LCJiYXNlbGluZV9sZWRnZXJfcmVjb25jaWxlZCI6dHJ1ZSwiYmFzZWxpbmVfcmVjZWlwdF9zaGEyNTYiOiIzYjE0ODhlYWI2YWY0MzhkYjg2ZGNjYTA5NzdkMDAyYjdmYTkxOGJjZDc3ZTY3Y2RmYjIyZTIzNjBiZTQ4MDlhIiwiZW5kaW5nX2Jhc2VsaW5lX2Nhc2hfY2VudHMiOjM0NjcsImVuZGluZ19iYXNlbGluZV9ob2xkaW5nc19sb3RzIjp7IkFMUEhBIjoyLCJCRVRBIjoxfSwiZmluYWxfbmF2X2NlbnRzIjpudWxsLCJmbGFnX2NvdW50cyI6eyJkYWlseV9sb3NzIjoxMCwibWlzc2luZ19tYXJrcyI6NywicGVha19kcmF3ZG93biI6Niwid2l0aGluX2xpbWl0cyI6OH0sImtub3duX25hdl9zYW1wbGVzIjoxOCwibGFzdF9nYXRlX2FsbG93c19uZXh0X2ludGVudCI6ZmFsc2UsIm1pbl9rbm93bl9uYXZfY2VudHMiOjU5MzcsIm5hdGl2ZV9zdWJtaXRfc2hhZG93X2J5X2Jhc2VsaW5lX3Jlc3VsdCI6eyJ3b3VsZF9hbGxvdzpvcGVuIjoyLCJ3b3VsZF9hbGxvdzpyZWplY3RlZCI6Miwid291bGRfYmxvY2s6b3BlbiI6Miwid291bGRfYmxvY2s6cmVqZWN0ZWQiOjJ9LCJuYXRpdmVfc3VibWl0X3NoYWRvd19jb3VudHMiOnsid291bGRfYWxsb3ciOjQsIndvdWxkX2Jsb2NrIjo0fSwib2JzZXJ2YXRpb25zIjoyNSwic2hhZG93X3RyYWNlX3NoYTI1NiI6ImFiNmMwMTk5MDE1MGYwMjA0MWQ4OWMwMTVjM2E1MWUwMWVlMzQxZGRmNzIyODI0M2YzYWU2YzJiNjFkOWI1ZDIiLCJ1bmtub3duX25hdl9zYW1wbGVzIjo3fSwiZ2F0ZV9zY29wZSI6ImFsbCBuYXRpdmUgc3VibWl0cywgYW5kIGJhc2VsaW5lIGZpbGxzIGR1cmluZyBibG9ja2VkIGNsb2NrOyBubyBzaW11bGF0ZWQgbGlxdWlkYXRpb24gb3IgYWx0ZXJlZCBiYXNlbGluZSIsIm1hcmtfZGVmaW5pdGlvbiI6ImxhdGVzdCBjb21wYXJhYmxlIGFwcGxpZWQgc2FtZS1zb3VyY2UgZnJlc2ggcXVvdGUgYmlkIGZvciBlYWNoIGhlbGQgbG90LCBwbHVzIGNhc2giLCJvdmVycmlkZV9wZXJtaXR0ZWQiOmZhbHNlLCJwZWFrX3JlZmVyZW5jZSI6InJ1bm5pbmcgY29tcGxldGUgb2JzZXJ2ZWQgTkFWIGhpZ2gtd2F0ZXIgc2luY2UgcmVzZWFyY2ggcnVuIHN0YXJ0IiwicGxhbl9zaGEyNTYiOiJjNTE2M2Q2MzljZDRmMTE5YjUyMmZlZWQ3OWUxNWRkNThiNGMyZTUxYTU4MjMxOTMxOWExNTZjNDc2ZmM1NzMwIiwicG9saWN5Ijp7ImRhaWx5X2xvc3NfYnBzIjo1MCwibWFya19hZ2Vfc2Vjb25kcyI6MTAsInBlYWtfZHJhd2Rvd25fYnBzIjoxMDAsInJlY292ZXJ5X3NhbXBsZXMiOjJ9LCJwcmVmaXgiOnsiYmFzZWxpbmVfZmVlc19jZW50cyI6MTIsImJhc2VsaW5lX2ZpbGxfZXZlbnRzX2R1cmluZ19zaGFkb3dfYmxvY2siOjIsImJhc2VsaW5lX2xlZGdlcl9yZWNvbmNpbGVkIjp0cnVlLCJiYXNlbGluZV9yZWNlaXB0X3NoYTI1NiI6IjQwNDA1ZTc0ZDRiNzgxMjg1YTI5NWE1MjY4NmE3ZjkxNDBmMTQ1ZGI5NDU5MjdiN2U5ZDNkMGViM2M0MGQ2OTciLCJlbmRpbmdfYmFzZWxpbmVfY2FzaF9jZW50cyI6OTg4LCJlbmRpbmdfYmFzZWxpbmVfaG9sZGluZ3NfbG90cyI6eyJBTFBIQSI6NCwiQkVUQSI6Mn0sImZpbmFsX25hdl9jZW50cyI6NTkzOCwiZmxhZ19jb3VudHMiOnsiZGFpbHlfbG9zcyI6MywicGVha19kcmF3ZG93biI6MSwid2l0aGluX2xpbWl0cyI6OH0sImtub3duX25hdl9zYW1wbGVzIjoxMSwibGFzdF9nYXRlX2FsbG93c19uZXh0X2ludGVudCI6ZmFsc2UsIm1pbl9rbm93bl9uYXZfY2VudHMiOjU5MzgsIm5hdGl2ZV9zdWJtaXRfc2hhZG93X2J5X2Jhc2VsaW5lX3Jlc3VsdCI6eyJ3b3VsZF9hbGxvdzpvcGVuIjoyLCJ3b3VsZF9hbGxvdzpyZWplY3RlZCI6Mn0sIm5hdGl2ZV9zdWJtaXRfc2hhZG93X2NvdW50cyI6eyJ3b3VsZF9hbGxvdyI6NH0sIm9ic2VydmF0aW9ucyI6MTEsInNoYWRvd190cmFjZV9zaGEyNTYiOiJjZmJkZjc4ZTMxYTQ3ZDAwZjZmNTAxNDRkMDQ5YTEyYWE2ZjlhYjYxMTUwOWZlOTdkYTBjZjA3OGIxNTNkMjdhIiwidW5rbm93bl9uYXZfc2FtcGxlcyI6MH0sInF1b3RlX2ZpbGVfc2hhMjU2IjoiM2UyYmI2YzM1ZTMyOWEzODMyNTBkZmNlOWY5ZmRiYjk4MzdjNTBhMTUxNGVlY2Q0Njg1NzBmMGE2YmQxNGNkMCIsInJlY2VpcHRfc2hhMjU2IjoiNDNkZmM1NWRjNzNmN2FiMWE5ZWVkNGMwOGZjOTgyN2QxMjEwOWIzMjNiMTZmZGYwZDUzYjQ1NzA3MTI5OTZlNyIsInJlY292ZXJ5X29yYWNsZSI6eyJhbGxvd2VkX3ZlY3RvciI6W3RydWUsZmFsc2UsZmFsc2UsZmFsc2UsZmFsc2UsdHJ1ZSxmYWxzZSxmYWxzZSx0cnVlXSwic2FtcGxlcyI6OSwic2NvcGUiOiJkaXJlY3QgaGFuZC1nZW5lcmF0ZWQgTkFWIHJlY292ZXJ5IG9yYWNsZSwgbm90IHNvdXJjZSBvciBiYXNlbGluZSBtYXJrZXQgb2JzZXJ2YXRpb25zIiwidHJhY2Vfc2hhMjU2IjoiOWU3NGQ1YmU4NjUzMzIzZWU1NzEyMGQwYzI2OTUyMjVjMWZkMTBhNjJlZWZkODk5NjJhNTdiMjMzOTgwMDcwOCJ9LCJzY2hlbWEiOiJxdWFudGFpLnBhcGVyLXJpc2stYXVkaXQucmVjZWlwdC52MSIsInNjb3BlIjoiSHlwb3RoZXRpY2FsIHNoYWRvdyBhdWRpdCBvbmx5OyBiYXNlbGluZSBmaWxscyB1bmNoYW5nZWQsIG5vIGV4ZWN1dGlvbiwgcmVjb3ZlcnkgYXV0aG9yaXR5LCBicm9rZXIgb3IgcmVjb21tZW5kYXRpb25zLiIsInNpZ25hbF9maWxlX3NoYTI1NiI6IjY3ZDBmMzYxMTU0Njk4OWVmYmNjY2YwZTg4YTE3ZTJiMmI4MDQ4MTFjN2RiYWI1NTY1MTZiMzExYzNkYzU4N2QifQo=";
export const demoRiskBytes=()=>Uint8Array.from(atob(DEMO),c=>c.charCodeAt(0));
const enc=(s:string)=>new TextEncoder().encode(s);
type O=Record<string,unknown>;
function need(x:unknown,m:string):asserts x{if(!x)throw Error(m);}
function fields(x:unknown,k:readonly string[]):O{need(x&&typeof x==="object"&&!Array.isArray(x),"Expected exact risk receipt object.");const o=x as O;need(Object.keys(o).length===k.length&&k.every(z=>Object.prototype.hasOwnProperty.call(o,z)),"Unexpected or missing risk receipt fields.");return o;}
function integer(x:unknown,lo:number,hi:number){need(typeof x==="number"&&Number.isSafeInteger(x)&&x>=lo&&x<=hi,"Bounded integer required.");return x;}
function flag(x:unknown){need(typeof x==="boolean","Explicit boolean required.");return x;}
function pin(x:unknown){need(typeof x==="string"&&x.length===64&&/^[0-9a-f]{64}$/.test(x),"Lowercase SHA-256 required.");return x;}
function canonicalClock(x:unknown){need(typeof x==="string"&&/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{9}Z$/.test(x)&&Number(x.slice(0,4))>=1970&&Number(x.slice(0,4))<=2100,"Canonical UTC nanosecond clock required.");const t=Date.parse(x.slice(0,19)+"Z");need(Number.isFinite(t)&&new Date(t).toISOString().slice(0,19)===x.slice(0,19),"Invalid UTC clock.");return x;}
const MONEY=10**12,MAX_OBS=10512,MAX_FILLS=1000000;
const FLAGS=["daily_loss","missing_marks","peak_drawdown","recovered","recovery_wait","same_day_latched","within_limits","zero_nav"] as const;
const GATE=["would_allow","would_block"] as const;
const RESULT=["would_allow:open","would_allow:rejected","would_block:open","would_block:rejected"] as const;
function counter(x:unknown,keys:readonly string[],bound:number){need(x&&typeof x==="object"&&!Array.isArray(x),"Expected bounded counter.");const o=x as O;need(Object.keys(o).every(k=>keys.includes(k)),"Unknown counter key.");return Object.fromEntries(Object.entries(o).map(([k,v])=>[k,integer(v,1,bound)]));}
const n=(c:Record<string,number>,key:string)=>c[key]??0,sum=(c:Record<string,number>)=>Object.values(c).reduce((a,b)=>a+b,0);
function amount(x:unknown){return x===null?null:integer(x,0,MONEY);}
function inspectSection(x:unknown){
 const r=fields(x,["baseline_receipt_sha256","shadow_trace_sha256","observations","known_nav_samples","unknown_nav_samples","min_known_nav_cents","final_nav_cents","last_gate_allows_next_intent","flag_counts","native_submit_shadow_counts","native_submit_shadow_by_baseline_result","baseline_fill_events_during_shadow_block","ending_baseline_cash_cents","ending_baseline_holdings_lots","baseline_fees_cents","baseline_ledger_reconciled"]);
 const observations=integer(r.observations,1,MAX_OBS),known=integer(r.known_nav_samples,0,observations),unknown=integer(r.unknown_nav_samples,0,observations),min=amount(r.min_known_nav_cents),final=amount(r.final_nav_cents),allows=flag(r.last_gate_allows_next_intent);
 need(known+unknown===observations&&((min===null)===(known===0))&&(final===null?unknown>0:known>0&&min!==null&&min<=final)&&(!allows||final!==null&&final>0),"Known/unknown NAV identity or prospective gate mismatch.");
 const flags=counter(r.flag_counts,FLAGS,observations),gates=counter(r.native_submit_shadow_counts,GATE,Math.min(observations,512)),outcomes=counter(r.native_submit_shadow_by_baseline_result,RESULT,Math.min(observations,512));
 need(sum(flags)>=observations&&n(flags,"missing_marks")>=unknown&&(min!==0||n(flags,"zero_nav")>0),"Flag coverage cannot reconcile with NAV sample availability.");
 const exclusive=["recovered","recovery_wait","same_day_latched","within_limits"].reduce((a,k)=>a+n(flags,k),0);
 need(exclusive<=observations&&["daily_loss","missing_marks","peak_drawdown","zero_nav"].every(k=>n(flags,k)<=observations-exclusive),"Mutually exclusive flag counts infeasible.");
 need(sum(gates)<=Math.min(observations,512)&&sum(outcomes)===sum(gates)&&GATE.every(g=>n(gates,g)===n(outcomes,g+":open")+n(outcomes,g+":rejected")),"Shadow native submit breakdown mismatch.");
 const holds=r.ending_baseline_holdings_lots;need(holds&&typeof holds==="object"&&!Array.isArray(holds),"Expected bounded baseline holding map.");
 const keys=Object.keys(holds);need(keys.length>=2&&keys.length<=3&&keys.every(k=>/^[A-Z][A-Z0-9_-]{0,15}$/.test(k)),"Invalid mapped holding names/count.");
 const positions=Object.fromEntries(Object.entries(holds).map(([k,v])=>[k,integer(v,0,MONEY)]));
 const cash=integer(r.ending_baseline_cash_cents,0,MONEY),fees=integer(r.baseline_fees_cents,0,Number.MAX_SAFE_INTEGER),fills=integer(r.baseline_fill_events_during_shadow_block,0,MAX_FILLS);
 need(r.baseline_ledger_reconciled===true&&(final===null||final>=cash)&&(!Object.values(positions).every(v=>v===0)||final===cash),"Baseline ledger/NAV declaration mismatch.");
 return {baselineReceiptPin:pin(r.baseline_receipt_sha256),tracePin:pin(r.shadow_trace_sha256),observations,known,unknown,min,final,allows,flags,gates,outcomes,positions,cash,fees,fills};
}
type Policy={daily_loss_bps:number;peak_drawdown_bps:number;mark_age_seconds:number;recovery_samples:number};
function readPolicy(x:unknown):Policy{
 const r=fields(x,["daily_loss_bps","peak_drawdown_bps","mark_age_seconds","recovery_samples"]);
 return {daily_loss_bps:integer(r.daily_loss_bps,1,10000),peak_drawdown_bps:integer(r.peak_drawdown_bps,1,10000),mark_age_seconds:integer(r.mark_age_seconds,1,3600),recovery_samples:integer(r.recovery_samples,2,32)};
}
function breach(ref:number,value:number,bps:number){return (ref-value)*10000>=ref*bps;}
/** Independent direct generated oracle, not baseline trace or source replay. */
async function oracle(policy:Policy){
 const values:Array<[string,number|null]>=[["2026-01-01T00:00:00Z",10000],["2026-01-01T00:00:01Z",9900],["2026-01-01T00:00:02Z",10000],["2026-01-02T00:00:00Z",null],["2026-01-02T00:00:01Z",10000],["2026-01-02T00:00:02Z",10000],["2026-01-02T00:00:03Z",null],["2026-01-02T00:00:04Z",10000],["2026-01-02T00:00:05Z",10000]];
 let day="",ref:number|null=null,peak:number|null=null,latch:string|null=null,paused=false,recovery=0;
 const states=values.map(([at,value])=>{
  const today=at.slice(0,10);if(today!==day){day=today;ref=null;recovery=0;}
  const flags:string[]=[];
  if(value===null)flags.push("missing_marks");else if(value===0)flags.push("zero_nav");else{
   if(ref===null)ref=value;if(peak===null||value>peak)peak=value;
   if(breach(ref,value,policy.daily_loss_bps))flags.push("daily_loss");
   if(breach(peak,value,policy.peak_drawdown_bps))flags.push("peak_drawdown");
  }
  if(flags.length){if(flags.some(f=>f!=="missing_marks"))latch=day;paused=true;recovery=0;}
  else if(latch===day){flags.push("same_day_latched");recovery=0;}
  else if(paused||latch!==null){recovery++;if(recovery>=policy.recovery_samples){paused=false;latch=null;recovery=0;flags.push("recovered");}else flags.push("recovery_wait");}
  else flags.push("within_limits");
  return {at_ns:String(BigInt(Date.parse(at))*1000000n),day,nav_cents:value,daily_reference_cents:ref,peak_nav_cents:peak,loss_latched_day:latch,recovery_count:recovery,allow_next_baseline_intent:!paused&&latch===null,flags:flags.sort()};
 });
 return {scope:"direct hand-generated NAV recovery oracle, not source or baseline market observations",samples:states.length,allowed_vector:states.map(x=>x.allow_next_baseline_intent),trace_sha256:await sha256(enc(deskCanonical(states)))};
}
const DECLARATIONS={schema:"quantai.paper-risk-audit.receipt.v1",scope:"Hypothetical shadow audit only; baseline fills unchanged, no execution, recovery authority, broker or recommendations.",mark_definition:"latest comparable applied same-source fresh quote bid for each held lot, plus cash",daily_reference:"first complete positive NAV observed each UTC day, not midnight settlement",peak_reference:"running complete observed NAV high-water since research run start",gate_scope:"all native submits, and baseline fills during blocked clock; no simulated liquidation or altered baseline",causal_shadow_prefix_equal:true,override_permitted:false};
export async function reviewPaperRisk(raw:Uint8Array,expectedPin:string){
 need(raw instanceof Uint8Array&&raw.length>0&&raw.length<=RISK_RECEIPT_CAP,"Bounded nonempty native risk receipt required.");
 const bytes=new Uint8Array(raw);
 try{
 const fileSha=await sha256(bytes);need(fileSha===pin(expectedPin),"Supplied native file SHA-256 does not match.");
 for(const b of bytes)need(b===10||b>=32&&b<=126,"Canonical ASCII JSON required.");
 const text=new TextDecoder("utf-8",{fatal:true}).decode(bytes);let parsed:unknown;try{parsed=JSON.parse(text);}catch{throw Error("Invalid native JSON.");}
 const stack:[unknown,number][]=[[parsed,0]];let count=0;
 while(stack.length){const [v,d]=stack.pop()!;need(++count<=10000&&d<=10,"Native receipt structure too large.");if(typeof v==="number")need(Number.isSafeInteger(v),"Exact integer JSON required.");if(typeof v==="string")need(v.length<=2048,"Native receipt text bound exceeded.");if(v&&typeof v==="object")for(const y of Object.values(v))stack.push([y,d+1]);}
 const o=fields(parsed,[...Object.keys(DECLARATIONS),"plan_sha256","signal_file_sha256","quote_file_sha256","policy","cutoff_at","prefix","full","recovery_oracle","receipt_sha256"]);
 need(deskCanonical(o)+"\n"===text,"Noncanonical or duplicate-key native receipt.");
 const internal=pin(o.receipt_sha256),body=Object.fromEntries(Object.entries(o).filter(([k])=>k!=="receipt_sha256"));need(await sha256(enc(deskCanonical(body)))===internal,"Native content digest mismatch.");
 need(Object.entries(DECLARATIONS).every(([k,v])=>o[k]===v),"Shadow scope or immutable policy claim mismatch.");
 const policy=readPolicy(o.policy),cutoff=canonicalClock(o.cutoff_at),planPin=pin(o.plan_sha256),signalPin=pin(o.signal_file_sha256),quotePin=pin(o.quote_file_sha256);
 // Plan commitment can be checked from visible fields, allowing original valid 0..9 fractional clock digits.
 const fraction=cutoff.slice(20,29);let planMatches=false;
 for(let digits=0;digits<=9;digits++){
  if(fraction.slice(digits).split("").some(c=>c!=="0"))continue;
  const stamp=cutoff.slice(0,19)+(digits?"."+fraction.slice(0,digits):"")+"Z";
  const candidate={schema:"quantai.paper-risk-audit.plan.v1",mode:"offline-generated-shadow-audit",signal_file_sha256:signalPin,quote_file_sha256:quotePin,cutoff_at:stamp,limits:policy};
  if(await sha256(enc(deskCanonical(candidate)))===planPin){planMatches=true;break;}
 }
 need(planMatches,"Visible policy declaration does not match plan commitment.");
 const prefix=inspectSection(o.prefix),full=inspectSection(o.full);
 need(full.observations>=prefix.observations&&full.known>=prefix.known&&full.unknown>=prefix.unknown&&full.fills>=prefix.fills&&full.fees>=prefix.fees&&Object.keys(prefix.positions).join("|")===Object.keys(full.positions).join("|"),"Prefix/full counts or universe disagree.");
 need(prefix.min===null||full.min!==null&&full.min<=prefix.min,"Running minimum cannot increase with appended samples.");
 for(const [a,b] of [[prefix.flags,full.flags],[prefix.gates,full.gates],[prefix.outcomes,full.outcomes]] as const)need(Object.entries(a).every(([k,v])=>n(b,k)>=v),"Prefix/full counter decreased.");
 if(full.observations===prefix.observations)need(deskCanonical(o.prefix)===deskCanonical(o.full),"Same-size prefix/full must match exactly.");
 const r=await oracle(policy);need(deskCanonical(o.recovery_oracle)===deskCanonical(r),"Direct generated recovery oracle mismatch.");
 return {policy,cutoff,planPin,signalPin,quotePin,fileSha,internal,prefix,full,oracle:r,scope:DECLARATIONS.scope,reportedPrefixEquality:true as const,sourceRecomputed:false as const};
 }finally{bytes.fill(0);}
}
export const reviewRiskDemo=()=>reviewPaperRisk(demoRiskBytes(),RISK_DEMO_PIN);
export type RiskReview=Awaited<ReturnType<typeof reviewPaperRisk>>;
function redact(s:RiskReview["full"]){
 return {observations:s.observations,known_nav_samples:s.known,unknown_nav_samples:s.unknown,final_nav_status:s.final===null?"unknown_withheld":"known",prospective_shadow_next_intent:s.allows?"would_allow":"would_block",flag_counts:s.flags,native_submit_shadow_counts:s.gates,native_submit_shadow_by_baseline_result:s.outcomes,baseline_fill_events_during_shadow_block:s.fills,baseline_ledger_reconciliation_reported:true};
}
export function riskReviewSummary(r:RiskReview,origin:"generated_demo"|"local_receipt"){
 return {schema:"quantai-private-browser-paper-risk-review-v1",scope:"native shadow audit aggregate review only",origin,receipt_identity_checked:true,visible_plan_commitment_checked:true,direct_generated_recovery_oracle_recomputed:true,original_sources_recomputed:false,causal_shadow_prefix_equality_reported_not_replayed:true,policy:r.policy,prefix:redact(r.prefix),full:redact(r.full),recovery_oracle:{samples:r.oracle.samples,allowed_vector:r.oracle.allowed_vector},authorization:{actual_orders:false,alternate_execution:false,avoided_loss_claim:false,market_performance:false,commercial_release:false,data_rights:false,recovery_authority:false,security_clearance:false},
 limitations:["This is a shadow audit. The baseline fills were not changed and no alternate execution, avoided loss, or counterfactual P&L was calculated.","Unknown NAV is withheld, never zero-filled. Historical intent and fill counts are not prospective instructions.","Receipt pin matching and visible aggregate consistency do not authenticate original sources or reconstruct baseline/shadow traces.","Generated direct recovery oracle is independently recomputed in browser; it is not market observations or source replay.","Matching externally supplied pin does not prove independence; bundled demo pin represents only a synthetic fixture.","Redacted report omits dates, source/receipt/trace commitments, holdings, monetary values and identifiers; declared thresholds and counts remain potentially sensitive."]};
}
export async function riskReviewReceipt(r:RiskReview,origin:"generated_demo"|"local_receipt"){
 const body=riskReviewSummary(r,origin);return deskCanonical({schema:"quantai-private-browser-paper-risk-review-envelope-v1",encoding:"sorted_keys_ecmascript_json_utf8",body,content_sha256:await sha256(enc(deskCanonical(body)))})+"\n";
}
