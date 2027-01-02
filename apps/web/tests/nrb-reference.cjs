const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),crypto=require("node:crypto");
require.extensions[".ts"]=(module,filename)=>module._compile(ts.transpileModule(fs.readFileSync(filename,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020}}).outputText,filename);
const {parseNRB,reviewNRB,formatNRBTicks,kathmanduDay,NRB_MAX_BYTES}=require("../src/lib/nrbReferenceFx.ts");
const raw=fs.readFileSync(path.join(__dirname,"fixtures/nrb_reference_generated.json")),now=new Date("2026-12-31T18:15:00Z");
const out=parseNRB(raw,now);
assert.equal(out.quote_count,7);assert.deepEqual(out.missing_days,["2026-12-30"]);
assert.equal(out.rows[0].quotes.INR.buy_ticks,12001);assert.equal(out.rows[0].quotes.JPY.buy_ticks,7230);assert.equal(out.rows[0].quotes.USD.buy_ticks,481100);
assert.equal(out.rows[1].quotes.KRW,undefined);assert.equal(formatNRBTicks(12018-12001),"0.0017");
assert.equal(kathmanduDay(now),"2027-01-01");assert.equal(kathmanduDay(new Date(now-1)),"2026-12-31");
const obj=JSON.parse(raw);
const mutations=[
 [o=>o.status.code=400],[o=>o.status.code=true],[o=>o.errors.validation=[]],[o=>o.params.page="2"],[o=>o.params.per_page="2"],
 [o=>o.params.per_page="31\n"],[o=>o.params.from="2026-02-30"],[o=>o.params.to="2027-01-02"],[o=>o.params.to="2026-12-28"],[o=>o.params.from="2026-11-29"],
 [o=>o.pagination.total=3],[o=>o.pagination.pages=2],[o=>o.pagination.links.next="https://example.invalid"],[o=>o.pagination.per_page=10],
 [o=>o.data.payload[1].date="2026-12-29"],[o=>o.data.payload[0].published_on="2026-12-29 24:00:00"],[o=>o.data.payload[0].modified_on="2027-01-02 00:00:00"],
 [o=>o.data.payload[0].rates[1].currency.unit=1],[o=>o.data.payload[0].rates[1].currency.iso3="USD"],[o=>o.data.payload[0].rates[0].currency.iso3="BTC"],
 [o=>o.data.payload[0].rates[0].currency.name="Bad\n"],[o=>o.data.payload[0].rates[0].buy="0.00"],[o=>o.data.payload[0].rates[0].buy="48.151"],
 [o=>o.data.payload[0].rates[0].buy="49.00"],[o=>o.data.payload[0].rates[0].buy="48.11\n"],[o=>o.data.payload[0].rates[0].buy=48.11],
 [o=>o.data.payload[0].rates[0].buy="1e2"],[o=>o.data.payload[0].rates=[]],
];
for(const [change] of mutations){const o=structuredClone(obj);change(o);assert.throws(()=>parseNRB(Buffer.from(JSON.stringify(o)),now));}
for(const data of [Buffer.from(""),Buffer.alloc(NRB_MAX_BYTES+1,32),Buffer.concat([Buffer.from([239,187,191]),raw]),Buffer.from([255]),...[
 raw.toString().replace('"code": 200','"code": 200, "c\\u006fde": 200'),raw.toString().replace('"unit": 100','"unit": 1e2'),
 raw.toString().replace('"code": 200','"code": NaN'),raw.toString().replace('"status":','"constructor": {}, "status":'),raw+"[]"
].map(t=>Buffer.from(t))])assert.throws(()=>parseNRB(data,now));
(async()=>{
 const sha=crypto.createHash("sha256").update(raw).digest("hex");
 const result=await reviewNRB(raw,sha,now);assert.equal(result.sha256,sha);
 await assert.rejects(reviewNRB(raw,"0".repeat(64),now),/digest mismatch/);
 await assert.rejects(reviewNRB(raw,sha+"\n",now),/SHA-256/);
 // Matching canonical digest over normalized payload, independently calculated in Python.
 function canonical(v){return Array.isArray(v)?'['+v.map(canonical).join(',')+']':v&&typeof v==='object'?'{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+canonical(v[k])).join(',')+'}':JSON.stringify(v);}
 const digest=crypto.createHash("sha256").update(canonical(out)).digest("hex");
 assert.equal(digest,"8c3acc38c8d29695ff2cac5cbc513448f9d44a39716584c26cbdf0155df0e795");
 if(process.argv[2])assert.equal(digest,process.argv[2]);
 console.log("Generated normalized SHA-256",digest,"; 28 mutations, 9 hostile files and digest/clock guards passed.");
 if(process.argv[3]){const r=parseNRB(fs.readFileSync(process.argv[3]),new Date());console.log("Private actual format:",r.rows.length,"dates,",r.quote_count,"quotes; normalized SHA-256",crypto.createHash("sha256").update(canonical(r)).digest("hex"));}
})().catch(e=>{console.error(e);process.exitCode=1;});
