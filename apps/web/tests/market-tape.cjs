const assert=require("node:assert/strict");
const fs=require("node:fs"), path=require("node:path"), ts=require("typescript"),Module=require("node:module");
const cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name).exports;
 const f=path.resolve(__dirname,"../src/lib",name+".ts"),m=new Module(f,module);
 cache.set(name,m);m.filename=f;m.paths=module.paths;
 const original=m.require.bind(m);m.require=(p)=>p.startsWith("./")?load(p.slice(2)):original(p);
 m._compile(ts.transpileModule(fs.readFileSync(f,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020}}).outputText,f);
 return m.exports;
}
const {parseTape,generatedTape,tapeSnapshot,tapeCutoffs,formatTicks,utcMillis,TAPE_MAX_BYTES}=load("marketTape");
const t=generatedTape();
const c=tapeCutoffs(t);
assert.equal(t.events.length,30);
assert.equal(c.length,9);
assert.deepEqual(tapeSnapshot(t,"2026-01-02T12:00:01Z").map(x=>x.status),Array(4).fill("no_observation"));
assert.deepEqual(tapeSnapshot(t,c[0]).map(x=>x.accepted.length),[1,1,1,1]);
assert.deepEqual(tapeSnapshot(t,c[7]).map(x=>[x.status,x.accepted.length,x.duplicates,x.withheld]),[
 ["within_declared_age",8,1,0],["sequence_gap",5,0,3],["stale",5,0,0],["within_declared_age",8,0,0]]);
assert.deepEqual(tapeSnapshot(t,c[8]).map(x=>x.status),["stale","sequence_gap","stale","stale"]);
assert.equal(tapeSnapshot(t,c[7])[1].missingMinimum,1);
assert.equal(tapeSnapshot(t,"2026-01-02T12:00:25Z")[0].accepted.length,3);
assert.equal(tapeSnapshot(t,"2026-01-02T12:00:25Z")[0].ageSeconds,5);
for(const cutoff of c)for(const v of tapeSnapshot(t,cutoff)){
 assert.equal(v.eligible,v.accepted.length+v.duplicates+v.withheld);
 assert(v.accepted.every(x=>utcMillis(x.eventUtc)<=utcMillis(x.receivedUtc)&&utcMillis(x.receivedUtc)<=utcMillis(cutoff)));
}
assert.equal(formatTicks("1",8),"0.00000001");assert.equal(formatTicks("123456789012345",2),"1234567890123.45");
assert.equal(formatTicks("100",0),"100");
const check=(mutate,re)=>{const x=structuredClone(t);mutate(x);assert.throws(()=>parseTape(JSON.stringify(x)),re)};
for(const [mutate,re] of [
 [x=>x.schema="bad",/schema/],[x=>x.extra=1,/unknown/],[x=>x.instruments.push(x.instruments[0]),/Duplicate/],
 [x=>x.instruments[0].market="forex",/market class/],[x=>x.instruments[0].kind="index_value",/observation kind/],[x=>x.instruments[0].source="",/source ID/],[x=>x.instruments[0].decimals=9,/decimals/],
 [x=>x.instruments[0].firstSequence=0,/sequence/],[x=>x.instruments[0].unit="NaN",/price unit/],
 [x=>x.events[0].instrument="absent",/undeclared/],[x=>x.events[0].priceTicks="0",/price ticks/],
 [x=>x.events[0].priceTicks=123,/price ticks/],[x=>x.events[0].priceTicks="9999999999999999",/price ticks/],
 [x=>x.events[0].sequence=1.2,/sequence/],[x=>x.events[0].eventUtc="2026-02-30T00:00:00Z",/calendar/],
 [x=>x.events[0].eventUtc="2026-01-02T12:01:00Z",/after/],
 [x=>{x.events[4].eventUtc="2026-01-02T12:00:00Z";x.events[4].receivedUtc="2026-01-02T12:00:01Z";},/reverses/],
 [x=>x.declaredMaxAgeSeconds=0,/age limit/],[x=>x.instruments[0].display="<script>",/display/],
 [x=>x.events=Array.from({length:1601},()=>x.events[0]),/1,600/],
])check(mutate,re);
assert.throws(()=>parseTape(JSON.stringify(t).replace('"schema":','"schema":"other","schema":')),/duplicate/);
assert.throws(()=>parseTape(" ".repeat(TAPE_MAX_BYTES+1)),/384 KiB/);
const conflict=structuredClone(t);const dup=conflict.events.filter(x=>x.instrument==="DEMO-BTC"&&x.sequence===4)[1];dup.priceTicks="999";assert.equal(tapeSnapshot(parseTape(JSON.stringify(conflict)),c[7])[0].status,"conflicting_duplicate");
const reversed=structuredClone(t);const row=reversed.events.find(x=>x.instrument==="DEMO-BTC"&&x.sequence===2);row.eventUtc="2026-01-02T11:59:59Z";assert.equal(tapeSnapshot(parseTape(JSON.stringify(reversed)),c[7])[0].status,"out_of_order");
const early=structuredClone(t);early.instruments[0].firstSequence=2;assert.equal(tapeSnapshot(parseTape(JSON.stringify(early)),c[0])[0].status,"out_of_order");
assert.equal(tapeSnapshot(t,c[2])[1].status,"within_declared_age"); // future gap must not contaminate prior views
assert.deepEqual(tapeSnapshot(t,c[0]),tapeSnapshot(t,c[0]));
console.log("Market tape: four-stream replay, exact clocks, accounting invariants, stale/gap/duplicate/conflict/order gates and 22 invalid-input controls passed.");

const {observedBars}=load("marketObservedBars");
const snapshot=tapeSnapshot(t,c[7])[0];
let w=observedBars(snapshot,c[7],30);
assert.equal(w.bars.length,24);
assert.equal(w.bars.reduce((s,b)=>s+b.count,0)+w.olderAccepted,8);
assert.deepEqual(w.bars.slice(-3).map(b=>[b.count,b.open,b.high,b.low,b.close]),[
 [3,"9100000","9101400","9098800","9098800"],[3,"9103000","9104900","9102000","9102000"],[2,"9107000","9109000","9107000","9109000"]]);
assert.equal(w.bars[0].open,null);
assert.equal(w.bars[23].cutoffInside,true);
assert.equal(w.bars[22].cutoffInside,false);
const delayed=tapeSnapshot(t,"2026-01-02T12:00:30Z")[0];
assert.equal(observedBars(delayed,"2026-01-02T12:00:30Z",30).bars[23].count,0);
assert.throws(()=>observedBars(snapshot,c[0],30),/evidence clock/);
assert.throws(()=>observedBars(snapshot,c[7],10),/interval/);
assert.equal(observedBars(snapshot,"2026-01-03T00:00:00Z",30).olderAccepted,8);
assert.equal(observedBars({...snapshot,accepted:[]},"0001-01-01T00:00:00Z",30).bars.length,24);
assert.equal(observedBars({...snapshot,accepted:[]},"9999-12-31T23:59:59Z",30).bars.length,24);
console.log("Observed bars: exact first/high/low/last, no gap fill, late receipt, duplicate and bounded clock controls passed.");
