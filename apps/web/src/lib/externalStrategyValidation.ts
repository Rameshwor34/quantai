/** Strict browser-only external strategy return validation. No source rows are exported. */
export const MAX_BYTES = 256 * 1024;
export const MAX_ROWS = 4096;
export const COST_BPS = [0, 5, 10, 25, 50] as const;
export type ReturnBasis = "gross" | "net";
export type Calendar = "business_daily" | "calendar_daily";
export type Declaration = { basis: ReturnBasis; calendar: Calendar };
export type ReturnRow = { date: string; strategy: number; benchmark: number; turnover: number | null };
export type Panel = { rows: ReturnRow[]; turnoverPresent: boolean; periodsPerYear: number };
const DECIMAL = /^-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?$/;
const HEADERS = ["date,strategy_return,benchmark_return", "date,strategy_return,benchmark_return,turnover"];
const MAX_LOG_NAV = 600;
export const DEMO_CSV = "date,strategy_return,benchmark_return,turnover\n2024-01-02,0.01,0.005,0.2\n2024-01-03,-0.02,-0.01,0.3\n2024-01-04,0.015,0.002,0.4\n2024-01-05,0.005,0.001,0.1\n2024-01-08,-0.002,0.003,0.25\n2024-01-09,0.014,0.004,0.15\n";
function fail(message: string): never { throw new Error(message); }
export function checkDeclaration(d: Declaration): void {
  if (!d || !["gross", "net"].includes(d.basis) || !["business_daily", "calendar_daily"].includes(d.calendar))
    fail("Choose a supported daily calendar and return basis.");
}
function dateDay(s: string): number {
  if (!/^(?:19|20|21)\d{2}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01])$/.test(s))
    fail("Dates must be valid ISO dates (1900–2199).");
  const [y,m,d] = s.split("-").map(Number), date = new Date(Date.UTC(y,m-1,d));
  if (date.getUTCFullYear()!==y || date.getUTCMonth()!==m-1 || date.getUTCDate()!==d)
    fail("Invalid Gregorian date.");
  return date.getUTCDay();
}
function numeric(s: string, turnover: boolean): number {
  if (s.length > 48 || !DECIMAL.test(s)) fail("Use finite literal decimal values, without extra whitespace or formula expressions.");
  const v=Number(s);
  if (v===0 && /[1-9]/.test(s.split(/[eE]/)[0])) fail("Numeric underflow.");
  if (!Number.isFinite(v) || (turnover ? v<0 || v>10 : v<=-1 || v>10))
    fail(turnover ? "Turnover outside [0,10]." : "Returns must be greater than -1 and at most 10.");
  return Object.is(v,-0) ? 0 : v;
}
export function readCsv(bytes: Uint8Array, d: Declaration): Panel {
  checkDeclaration(d);
  if (!(bytes instanceof Uint8Array) || bytes.length === 0 || bytes.length > MAX_BYTES)
    fail("CSV must be 1–256 KiB.");
  // Reject BOM, malformed UTF-8, binary, Unicode and control characters before decoding.
  for (const b of bytes) if (b!==10 && b!==13 && (b<32 || b>126)) fail("CSV must contain only ASCII text.");
  const text = new TextDecoder("utf-8",{fatal:true}).decode(bytes);
  const remainder=text.replace(/\r\n/g,"");
  if(text.includes("\r") && /[\r\n]/.test(remainder)) fail("Use consistent LF or CRLF newlines.");
  const normal=text.replace(/\r\n/g,"\n");
  const lines=normal.endsWith("\n") ? normal.slice(0,-1).split("\n") : normal.split("\n");
  const columns=HEADERS.indexOf(lines[0]);
  if(columns<0) fail("Header must match the documented CSV schema exactly.");
  if(lines.length<3 || lines.length>MAX_ROWS+1) fail("CSV must have 2–4,096 paired observations.");
  const rows: ReturnRow[]=[];
  for(let i=1;i<lines.length;i++){
    const fields=lines[i].split(",");
    if(fields.length!==3+columns) fail("Every row must have exactly the declared columns.");
    const [date,s,b,t]=fields;
    const day=dateDay(date);
    if(d.calendar==="business_daily" && (day===0||day===6)) fail("Business-daily observations cannot include weekends.");
    if(rows.length && rows[rows.length-1].date>=date) fail("Dates must be unique and strictly increasing.");
    rows.push({date,strategy:numeric(s,false),benchmark:numeric(b,false),turnover:columns ? numeric(t,true) : null});
  }
  return {rows,turnoverPresent:columns===1,periodsPerYear:d.calendar==="business_daily"?252:365};
}
export type Statistics = {
  total_return: number; annual_mean_return: number; annual_volatility: number; sharpe_zero_rf: number | null; max_drawdown: number
};
export type Paired = { annual_mean_difference: number; annual_tracking_error: number; information_ratio: number | null };
export type Scenario = { cost_bps: number; status: "ok" | "invalid_nonpositive_nav" | "invalid_numeric_domain"; strategy: Statistics | null; paired: Paired | null };
export type Coverage = {
  observations: number; first_date: string; last_date: string; calendar_span_days: number; nominal_daily_slots: number;
  unobserved_nominal_slots: number; coverage_note: string
};
export const UNKNOWN = [
  "data_provenance_and_licence",
  "point_in_time_information_availability",
  "unreported_missing_observations_and_exchange_holidays",
  "strategy_training_and_holdout_boundaries",
  "model_selection_and_multiple_testing",
  "cash_flows_corporate_actions_and_benchmark_identity",
  "turnover_authenticity_and_actual_execution_costs",
] as const;
function mean(xs:number[]):number { return xs.reduce((s,x)=>s+x,0)/xs.length; }
function sampleSd(xs:number[]):number {
  const m=mean(xs);
  return Math.sqrt(xs.reduce((s,x)=>s+(x-m)**2,0)/(xs.length-1));
}
function ratio(m:number,sd:number,p:number):number|null { return sd<=1e-15 ? null : (m/sd)*Math.sqrt(p); }
function stat(xs:number[],p:number):Statistics {
  let l=0,peak=0,drawdown=0;
  for(const x of xs){
    if(!Number.isFinite(x)||x<=-1||x>10) fail("Series outside positive NAV domain.");
    l+=Math.log1p(x);
    if(!Number.isFinite(l)||Math.abs(l)>MAX_LOG_NAV) fail("Compounded NAV exceeds numeric safety bounds.");
    peak=Math.max(peak,l);
    drawdown=Math.max(drawdown,-Math.expm1(l-peak));
  }
  const m=mean(xs),sd=sampleSd(xs);
  return {total_return:Math.expm1(l),annual_mean_return:m*p,annual_volatility:sd*Math.sqrt(p),sharpe_zero_rf:ratio(m,sd,p),max_drawdown:drawdown};
}
function pair(s:number[],b:number[],p:number):Paired {
  const active=s.map((x,i)=>x-b[i]),asd=sampleSd(active);
  return {annual_mean_difference:mean(active)*p,annual_tracking_error:asd*Math.sqrt(p),information_ratio:ratio(mean(active),asd,p)};
}
function coverage(panel:Panel,d:Declaration):Coverage {
  const first=panel.rows[0].date,last=panel.rows[panel.rows.length-1].date;
  const start=Date.parse(first+"T00:00:00Z"),end=Date.parse(last+"T00:00:00Z"),day=86400000;
  const span=(end-start)/day+1;
  let slots=span;
  if(d.calendar==="business_daily"){
    slots=0;
    for(let t=start;t<=end;t+=day){
      const w=new Date(t).getUTCDay(); if(w!==0&&w!==6) slots++;
    }
  }
  return {observations:panel.rows.length,first_date:first,last_date:last,calendar_span_days:span,nominal_daily_slots:slots,
    unobserved_nominal_slots:slots-panel.rows.length,coverage_note:"Nominal slots ignore exchange holidays, closures and unknown omitted observations."};
}
function costs(panel:Panel,d:Declaration,b:number[]): {status: "available"|"withheld_reported_net"|"withheld_missing_turnover";scenarios:Scenario[]} {
  if(d.basis==="net") return {status:"withheld_reported_net",scenarios:[]};
  if(!panel.turnoverPresent) return {status:"withheld_missing_turnover",scenarios:[]};
  return {status:"available",scenarios:COST_BPS.map(cost_bps=>{
    const adjusted=panel.rows.map(r=>r.strategy-r.turnover!*cost_bps/10000);
    if(adjusted.some(x=>x<=-1)) return {cost_bps,status:"invalid_nonpositive_nav",strategy:null,paired:null};
    let strategy:Statistics;
    try{strategy=stat(adjusted,panel.periodsPerYear);}
    catch{return {cost_bps,status:"invalid_numeric_domain",strategy:null,paired:null};}
    return {cost_bps,status:"ok",strategy,paired:pair(adjusted,b,panel.periodsPerYear)};
  })};
}
export async function sha256(bytes:Uint8Array):Promise<string> {
  if(typeof globalThis.crypto?.subtle?.digest!=="function") fail("SHA-256 unavailable. Use localhost or HTTPS; no unverified receipt will be generated.");
  const raw=new Uint8Array(bytes.length);raw.set(bytes);
  const value=await globalThis.crypto.subtle.digest("SHA-256",raw.buffer);
  return Array.from(new Uint8Array(value),x=>x.toString(16).padStart(2,"0")).join("");
}
export async function validateExternalCsv(bytes:Uint8Array,d:Declaration) {
  const panel=readCsv(bytes,d), p=panel.periodsPerYear,s=panel.rows.map(r=>r.strategy),b=panel.rows.map(r=>r.benchmark);
  return {
    schema:"quantai-external-strategy-validation-v1" as const,
    scope:"descriptive_only" as const,
    input:{sha256:await sha256(bytes),bytes:bytes.length},
    declarations:{basis:d.basis,clock:d.calendar,return_units:"daily_simple_fraction",periods_per_year:p,
      turnover_supplied:panel.turnoverPresent,turnover_units:panel.turnoverPresent?"one_way_notional_fraction_of_start_nav":null},
    coverage:coverage(panel,d),strategy:stat(s,p),benchmark:stat(b,p),paired:pair(s,b,p),cost_sensitivity:costs(panel,d,b),
    provenance:{byte_identity:"sha256_of_supplied_bytes",basis_and_clock:"user_declared_unverified",unknown:[...UNKNOWN],
      independent_validation:"not_established"},
    limitations:{
      metric_basis:"Observed paired slots only; arithmetic annualization, not CAGR or expected future return.",
      risk_free_rate:0,
      cost_model:"Hypothetical additive fee per start NAV; unchanged benchmark, no spread or market impact.",
      leakage:"Cannot detect training leakage, selection bias, or actual information availability from returns alone.",
      decision:"Not financial advice, independent research certification, or permission for any trade."
    }
  };
}
export type ValidationBody = Awaited<ReturnType<typeof validateExternalCsv>>;
/** Sort all object keys. JavaScript numeric JSON encoding intentionally differs from Python float encoding. */
function canonical(value:unknown):string {
  if(value===null||typeof value==="boolean"||typeof value==="string") return JSON.stringify(value);
  if(typeof value==="number"){
    if(!Number.isFinite(value)) fail("Non-finite aggregate value.");
    return JSON.stringify(value);
  }
  if(Array.isArray(value)) return "["+value.map(canonical).join(",")+"]";
  if(value&&typeof value==="object"){
    const record=value as Record<string,unknown>;
    return "{"+Object.keys(record).sort().map(key=>JSON.stringify(key)+":"+canonical(record[key])).join(",")+"}";
  }
  return fail("Invalid aggregate value.");
}
/** Browser envelope avoids pretending to satisfy the Python CLI's exact-byte serialization contract. */
export async function browserReceipt(body:ValidationBody):Promise<string> {
  const bodyCanonical=canonical(body);
  const content_sha256=await sha256(new TextEncoder().encode(bodyCanonical));
  return canonical({schema:"quantai-external-strategy-validation-browser-envelope-v1",
    encoding:"sorted_keys_ecmascript_json_utf8",body,content_sha256})+"\n";
}
