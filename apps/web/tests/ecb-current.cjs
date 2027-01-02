const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const f=path.resolve(__dirname,"../src/lib/ecbCurrent.ts"),m=new Module(f,module);m.filename=f;m.paths=module.paths;
m._compile(ts.transpileModule(fs.readFileSync(f,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020}}).outputText,f);
const {parseECB,referenceAge,ecbHeadlineState,fetchECB,reviewECBFile,MAX_BYTES,ECB_URL}=m.exports;
const header="KEY,FREQ,CURRENCY,CURRENCY_DENOM,EXR_TYPE,EXR_SUFFIX,TIME_PERIOD,OBS_VALUE,OBS_STATUS,OBS_CONF,OBS_PRE_BREAK,OBS_COM,TIME_FORMAT,BREAKS,COLLECTION,COMPILING_ORG,DISS_ORG,DOM_SER_IDS,PUBL_ECB,PUBL_MU,PUBL_PUBLIC,UNIT_INDEX_BASE,COMPILATION,COVERAGE,DECIMALS,NAT_TITLE,SOURCE_AGENCY,SOURCE_PUB,TITLE,TITLE_COMPL,UNIT,UNIT_MULT";
const rows=["USD","GBP","JPY","CHF"].flatMap(cc=>["2025-12-28","2025-12-29"].map(date=>`EXR.D.${cc}.EUR.SP00.A,D,${cc},EUR,SP00,A,${date},1.2345,A,F,,,P1D,,A,,,,,,,99Q1=100,,,4,,4F0,,Generated fixture,"Fixture, quoted",${cc},0`));
const csv=[header,...rows].join("\r\n")+"\r\n", received=new Date("2025-12-31T10:00:00Z");
const enc=s=>new TextEncoder().encode(s);
assert.equal(parseECB(enc(csv),received).length,8);
assert.equal(parseECB(enc(csv),received)[0].rate,"1.2345");
assert.equal(referenceAge("2025-12-28",received),3);
const at=(day,now,receipt=now,mode="official_https")=>ecbHeadlineState(mode,receipt,day,new Date(now));
const calendarCases=[
 ["2026-12-31","2027-01-04T14:59:59Z","next_release_not_due"],
 ["2026-12-31","2027-01-04T15:00:00Z","publication_window"],
 ["2026-12-31","2027-01-04T15:29:59Z","publication_window"],
 ["2026-12-31","2027-01-04T15:30:00Z","scheduled_update_not_observed"],
 ["2027-01-04","2027-01-04T15:30:00Z","dated_reference"],
 ["2026-12-30","2027-01-04T14:59:59Z","scheduled_update_not_observed"],
 ["2026-12-31","2027-01-01T17:00:00Z","next_release_not_due"],
 ["2026-12-31","2027-01-03T23:10:00Z","next_release_not_due"],
 ["2027-01-01","2027-01-04T10:00:00Z","invalid_observation"],
 ["2027-01-05","2027-01-04T10:00:00Z","invalid_observation"],
 ["2027-03-25","2027-03-30T13:59:59Z","next_release_not_due"],
 ["2027-03-25","2027-03-30T14:30:00Z","scheduled_update_not_observed"],
 ["2027-03-25","2027-03-29T20:00:00Z","next_release_not_due"],
 ["2027-05-14","2027-05-17T14:30:00Z","scheduled_update_not_observed"], // whit Monday not TARGET closure
 ["2027-12-23","2027-12-24T15:30:00Z","scheduled_update_not_observed"], // Christmas Eve not TARGET closure
 ["2028-04-13","2028-04-18T13:59:59Z","next_release_not_due"],
 ["2028-12-29","2029-01-02T10:00:00Z","calendar_unverified"],
 ["2025-12-31","2026-01-01T10:00:00Z","calendar_unverified"],
];
for(const [d,t,expected] of calendarCases)assert.equal(at(d,t),expected,d+" "+t);
assert.equal(at("2026-12-31","2027-01-04T14:59:59Z","2027-01-04T14:44:59Z"),"next_release_not_due");
assert.equal(at("2026-12-31","2027-01-04T14:59:59Z","2027-01-04T14:44:58Z"),"capture_expired");
assert.equal(at("2026-12-31","2027-01-04T14:59:59Z","2027-01-04T15:00:00Z"),"capture_expired");
assert.equal(at("2026-12-31","2027-01-04T14:59:59Z","invalid"),"capture_expired");
assert.equal(at("2026-12-31","2027-01-04T14:59:59Z","2027-01-04T14:59:59Z","local_pinned_csv"),"local_historical");
console.log("23 deterministic TARGET calendar, cutoff, closure, DST and capture guards passed.");
for(const invalid of [
 csv.replace("KEY,","WRONG,"),csv.replace(",USD,EUR,",",USD,USD,"),csv.replace("2025-12-28","2026-02-30"),
 csv.replace("2025-12-28","2027-01-01"),csv.replace("1.2345","-1"),csv.replace("1.2345","0"),
 csv.replace("1.2345","1.23456"),csv.replace(",A,F,",",M,F,"),csv.replace(",A,F,",",A,C,"),
 csv.replace(",4F0,",",X,"),csv.replace('"Fixture, quoted"','"Fixture, quoted'),csv.replace(",USD,0",",USD,1"),
 [header,...rows,rows[0]].join("\n"),[header,...rows.filter(r=>!r.includes(".CHF."))].join("\n"),
 csv.replace("1.2345","1e2")," ".repeat(MAX_BYTES+1),csv.replace("Fixture","\u0000Fixture")
])assert.throws(()=>parseECB(enc(invalid),received));
async function networkChecks(){
 const {webcrypto}=require("node:crypto");if(!globalThis.crypto)globalThis.crypto=webcrypto;
 const original=globalThis.fetch;
 const fake=(data,options={})=>{const r=new Response(data,{headers:{"content-type":"text/csv",...options.headers},status:options.status??200});Object.defineProperty(r,"url",{value:options.url??ECB_URL});return r;};
 try{
   globalThis.fetch=async(url,options)=>{assert.equal(url,ECB_URL);assert.equal(options.method,"GET");assert.equal(options.credentials,"omit");assert.equal(options.redirect,"error");assert.equal(options.referrerPolicy,"no-referrer");assert.equal(options.cache,"no-store");return fake(csv);};
   const r=await fetchECB(new AbortController().signal);assert.equal(r.sha256,require("node:crypto").createHash("sha256").update(csv).digest("hex"));assert.equal(r.rows.length,8);assert.equal(Buffer.from(r.raw).toString(),csv);assert.equal(r.mode,"official_https");
   const local=await reviewECBFile(enc(csv),r.sha256);assert.equal(local.mode,"local_pinned_csv");assert.equal(local.sha256,r.sha256);await assert.rejects(reviewECBFile(enc(csv),"0".repeat(64)),/digest mismatch/);await assert.rejects(reviewECBFile(enc(csv),"bogus"),/Independent/);
   for(const response of [fake(csv,{status:503}),fake(csv,{url:"https://example.invalid"}),fake(csv,{headers:{"content-type":"text/html"}}),fake(csv,{headers:{"content-length":String(MAX_BYTES+1)}}),fake("z".repeat(MAX_BYTES+1))]){
     globalThis.fetch=async()=>response;await assert.rejects(fetchECB(new AbortController().signal));
   }
 }finally{globalThis.fetch=original;}
}
(async()=>{await networkChecks();if(process.argv[2]){const actual=fs.readFileSync(process.argv[2]);const data=parseECB(actual,new Date());console.log("Actual source:",data.length,"observations;",new Set(data.map(x=>x.currency)).size,"currencies.");}console.log("ECB reference parser, hostile source/control, exact export and network policy checks passed.");})().catch(e=>{console.error(e);process.exitCode=1;});
