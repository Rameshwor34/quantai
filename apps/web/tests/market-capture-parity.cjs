/* Cross-runtime contract: generate fictional tapes in TypeScript, ask Python to archive
 * and export them, then independently compare both the selected events and replay states. */
const assert=require("node:assert/strict");
const fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {createHash}=require("node:crypto");
const cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name).exports;
 const f=path.resolve(__dirname,"../src/lib",name+".ts"),m=new Module(f,module);
 cache.set(name,m);m.filename=f;m.paths=module.paths;
 const original=m.require.bind(m);m.require=p=>p.startsWith("./")?load(p.slice(2)):original(p);
 m._compile(ts.transpileModule(fs.readFileSync(f,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020}}).outputText,f);
 return m.exports;
}
const {parseTape,generatedTape,tapeSnapshot}=load("marketTape");
const {BAR_INTERVALS,observedBars}=load("marketObservedBars");
const canonical=value=>Array.isArray(value)?value.map(canonical):value&&typeof value==="object"?Object.fromEntries(Object.keys(value).sort().map(k=>[k,canonical(value[k])])):value;
const hashBars=value=>createHash("sha256").update(JSON.stringify(canonical(value)),"utf8").digest("hex");
const [action,file]=process.argv.slice(2);
if(action==="--generate"){
 const baseline=generatedTape(),conflict=structuredClone(baseline),reverse=structuredClone(baseline),outOfOrder=structuredClone(baseline);
 conflict.events.filter(r=>r.instrument==="DEMO-BTC"&&r.sequence===4)[1].priceTicks="999";
 reverse.events.find(r=>r.instrument==="DEMO-BTC"&&r.sequence===2).eventUtc="2026-01-02T11:59:59Z";
 outOfOrder.instruments[0].firstSequence=2;
 fs.writeFileSync(file,JSON.stringify([baseline,conflict,reverse,outOfOrder]));
}else if(action==="--check"){
 const records=JSON.parse(fs.readFileSync(file,"utf8"));
 assert.equal(records.length,4);
 let cases=0,available=0,withheld=0,states=0,barWindows=0,barBins=0,recoveredCases=0;
 for(const record of records){
  const source=parseTape(JSON.stringify(record.original)),split=record.split;
  const batches=[source.events.slice(0,split),source.events.slice(split)];
  // Independently reconstruct the portable backup, including exact raw bytes and chain metadata.
  let head="0".repeat(64),rawBytes=0;
  const backupRows=batches.map((events,i)=>{
   const raw=Buffer.from(JSON.stringify(canonical({...source,events})),"ascii");
   const raw_sha256=createHash("sha256").update(raw).digest("hex"),previous_head=head;
   const chain={schema:"quantai-market-capture-chain-v1",batch_no:i+1,previous_head,raw_sha256,
    rights_scope:"generated_fictional",captured_at_utc:record.captures[i]};
   head=hashBars(chain);rawBytes+=raw.length;
   const {schema,...metadata}=chain;
   return {...metadata,head_sha256:head,raw_base64:raw.toString("base64")};
  });
  const payload=JSON.stringify(canonical({schema:"quantai-market-capture-backup-v1",head_sha256:head,batches:backupRows}));
  const receipt=record.recovery.backup;
  assert.equal(receipt.head_sha256,head);assert.equal(receipt.backup_sha256,createHash("sha256").update(payload).digest("hex"));
  assert.equal(receipt.backup_bytes,Buffer.byteLength(payload));assert.equal(receipt.raw_bytes,rawBytes);assert.equal(receipt.batch_count,2);
  assert.equal(record.recovery.compared_cutoff_clock_cases,record.cases.length);
  recoveredCases+=record.recovery.compared_cutoff_clock_cases;
  for(const c of record.cases){
   assert.equal(c.receipt.head_sha256,head);
   cases++;
   const admitted=batches.filter((_,i)=>c.clock==="retrospective_declared_receipt"||record.captures[i]<=c.cutoff);
   assert.equal(c.receipt.admitted_batches,admitted.length);
   if(!admitted.length){
    assert.equal(c.raw,null);assert.equal(c.state,null);assert.equal(c.observed_bar_digests,null);assert.equal(c.receipt.status,"no_admitted_capture");withheld++;continue;
   }
   assert.equal(c.receipt.status,"local_replay_available");
   assert.equal(createHash("sha256").update(c.raw,"utf8").digest("hex"),c.receipt.export_sha256);
   const actual=parseTape(c.raw),expectedRows=admitted.flat().filter(r=>r.receivedUtc<=c.cutoff);
   assert.deepEqual(actual,{...source,events:expectedRows});
   assert.equal(c.receipt.rows_withheld,source.events.length-expectedRows.length);
   const browser=tapeSnapshot(actual,c.cutoff);
   assert.deepEqual(browser,c.state);
   for(const interval of BAR_INTERVALS){
    const bars=browser.map(v=>observedBars(v,c.cutoff,interval));
    assert.equal(hashBars(bars),c.observed_bar_digests[String(interval)]);
    barWindows+=bars.length;barBins+=bars.reduce((n,w)=>n+w.bars.length,0);
   }
   const counts={};
   for(const s of c.state){counts[s.status]=(counts[s.status]||0)+1;states++;}
   assert.deepEqual(counts,c.receipt.state_counts);
   available++;
  }
 }
 assert(cases>=80);assert(available>0&&withheld>0);
 console.log(JSON.stringify({schema:"quantai-market-capture-parity-v1",tapes:4,cutoff_clock_cases:cases,available,withheld,instrument_states:states,bar_windows:barWindows,bar_bins:barBins,recovered_archives:4,recovered_cutoff_clock_cases:recoveredCases,scope:"generated only, Python restored SQLite export vs independent TS backup commitment, browser parser and replay"}));
}else throw Error("Use --generate or --check with a fixture path.");
