// M391-M396 local aggregate comparison, bounded import and immutable recipe bindings.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const ts=require("typescript"),Module=require("node:module"),crypto=require("node:crypto");
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 const file=path.join(web,"src","lib",name+".ts");
 if(cache.has(name))return cache.get(name);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;
 const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);
 m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const agg=load("aggregateComparison"),shared=load("recipeJson"),execution=load("executionCapacity"),er=load("executionRecipe"),mine=load("mineScenario"),mr=load("mineRecipe");
const index=JSON.parse(fs.readFileSync(path.join(web,"public","data","index.json"),"utf8"));
function executionExport(id,settings){
 const panel=JSON.parse(fs.readFileSync(path.join(web,"public","data","returns",id+".json"),"utf8"));
 const expected=index.risk.sets.find(s=>s.id===id);
 return {...execution.capacityComparison(panel,expected,settings),recipe:er.createRecipe(id,settings)};
}
const mineExport=(a,b)=>({...mine.compareScenarios(a,b),recipe:mr.createMineRecipe(a,b)});
const asText=o=>JSON.stringify(o,null,2);
async function contracts(){
 for(const s of index.risk.sets){
  const dates=JSON.parse(fs.readFileSync(path.join(web,"public","data","returns",s.id+".json"),"utf8")).dates;
  assert.equal(crypto.createHash("sha256").update(JSON.stringify(dates)).digest("hex"),agg.CALENDAR_SHA256[s.id]);
 }
 const execA=executionExport("equity_sectors",execution.DEFAULT_CAPACITY);
 const execB=executionExport("equity_sectors",{...execution.DEFAULT_CAPACITY,participation_a:0});
 const otherPanel=executionExport("multi_asset",execution.DEFAULT_CAPACITY);
 const mineA=mineExport(mine.BASELINE,mine.STRESS),mineB=mineExport(mine.BASELINE,{...mine.STRESS,uptime:0});
 const EA=await agg.admitAggregate(asText(execA)),EB=await agg.admitAggregate(asText(execB));
 const MA=await agg.admitAggregate(asText(mineA)),MB=await agg.admitAggregate(asText(mineB));
 const e=agg.compareAggregates(EA,EB),m=agg.compareAggregates(MA,MB);
 assert(e.compatible&&m.compatible);
 assert.deepEqual(e.changed_assumption_keys,["participation_a"]);
 assert.deepEqual(m.changed_assumption_keys,["B:uptime"]);
 const row=e.rows.find(r=>r.scenario==="A"&&r.metric==="filled_notional");
 assert.equal(row.right,0);assert.equal(row.delta,-row.left);
 const be=m.rows.find(r=>r.scenario==="B"&&r.metric==="breakeven");
 assert.equal(be.right,null);assert.equal(be.delta,null);
 assert(e.reconciliation.left.every(r=>r.passed));assert(m.reconciliation.right.every(r=>r.passed));
 assert.equal(e.imports.left.sha256,crypto.createHash("sha256").update(asText(execA)).digest("hex"));
 assert(agg.compareAggregates(EA,EA).classification.includes("Same recipe"));
 const alteredOutcome=structuredClone(mineA),sim=alteredOutcome.simulation;
 const step=Math.min(.1,(sim.a.p90.at(-1)-sim.a.p50.at(-1))/2);
 assert(step>0);sim.a.p50[23]+=step;sim.final_median_delta=sim.b.p50[23]-sim.a.p50[23];
 assert(agg.compareAggregates(MA,await agg.admitAggregate(asText(alteredOutcome))).classification.includes("metrics differ"));
 assert(!agg.compareAggregates(EA,MA).compatible);
 const different=agg.compareAggregates(EA,await agg.admitAggregate(asText(otherPanel)));
 assert(!different.compatible&&different.rows.length===0);
 const output=JSON.stringify(e);
 assert(!output.includes('"ledger"')&&!output.includes('"settings"')&&!output.includes('"recipe"')&&!output.includes('"inputs"'));
 assert(!("ledger" in EA)&&!("scenarios" in EA));
 assert.equal(JSON.stringify(agg.compareAggregates(EA,EB)),output);
 async function rejected(mutator,pattern,record=execA){
  const altered=structuredClone(record);mutator(altered);await assert.rejects(agg.admitAggregate(asText(altered)),pattern);
 }
 await rejected(v=>v.recipe.panel.sha256="0".repeat(64),/digest/);
 await rejected(v=>v.settings.participation_a=.5,/settings/);
 await rejected(v=>v.source.synthetic=false,/metadata/);
 await rejected(v=>v.scenarios.a.policy.participation_limit=.1,/policy/);
 await rejected(v=>v.scenarios.a.ledger[1].end_nav+=1,/identity|reconciliation/);
 await rejected(v=>v.scenarios.a.summary.total_cost+=1,/Summary/);
 await rejected(v=>v.scenarios.a.summary.decisions+=1,/count mismatch/);
 await rejected(v=>v.scenarios.a.ledger[3].extra=1,/unknown/);
 await rejected(v=>v.scenarios.a.ledger[1].date="2023-02-20",/calendar/);
 await rejected(v=>{
  const dates=v.scenarios.a.ledger.map(r=>r.date);
  const i=dates.findIndex((d,i)=>i>1&&i%20!==0&&i+1<dates.length&&Date.parse(dates[i+1])-Date.parse(d)>86400000);
  assert(i>1);v.scenarios.a.ledger[i].date=new Date(Date.parse(dates[i])+86400000).toISOString().slice(0,10);
 },/calendar fingerprint/);
 await rejected(v=>v.recipe.model_fingerprint="0".repeat(64),/fingerprint/,mineA);
 await rejected(v=>v.inputs.a.uptime=0,/input settings/,mineA);
 await rejected(v=>v.reconciliation.a.margin_usd_day+=1,/margin/,mineA);
 await rejected(v=>v.simulation.a.p10[0]=v.simulation.a.p90[0]+1,/ordered/,mineA);
 await rejected(v=>v.simulation.b.probAnyMonthLoss=1.1,/probability/,mineA);
 await rejected(v=>v.sensitivity[3].a_margin_usd_day+=1,/sensitivity/,mineA);
 await assert.rejects(agg.admitAggregate(asText(er.createRecipe("equity_sectors",execution.DEFAULT_CAPACITY))),/Unsupported aggregate schema/);
 await assert.rejects(agg.admitAggregate(asText({...mineA,raw_returns:[1]})),/unknown/);
 await assert.rejects(agg.admitAggregate(asText(mineA).replace('"schema":','"\\u005f\\u005fproto__":{},"schema":')),/forbidden/);
 await assert.rejects(agg.admitAggregate(asText(mineA).replace('"schema":','"schema":"bad","schema":')),/duplicate/);
 await assert.rejects(agg.admitAggregate(" ".repeat(shared.AGGREGATE_MAX_BYTES+1)),/4 MiB/);
 assert.throws(()=>shared.strictAggregateJson('{"a":['+"0,".repeat(2000)+"0]}"),/2,000/);
 console.log("Verified execution and Mine aggregate shapes, exact recipe/calendar identity, internal reconciliation, compatible metrics, null semantics, deterministic compact export, hostile inputs and cross-family/panel refusal.");
}


// Optional end-to-end smoke test against the freshly exported static site.
// Requires locally installed Chrome (or QUANTAI_CHROME_PATH); no external services.
async function browserSmoke() {
  const http = require("node:http");
  const os = require("node:os");
  const {spawn} = require("node:child_process");
  const root = path.resolve(web,"out");
  const base = "/quantai/app/";
  const chrome = process.env.QUANTAI_CHROME_PATH || "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
  const profile = fs.mkdtempSync(path.join(os.tmpdir(),"quantai-smoke-"));
  const types = {".html":"text/html",".js":"application/javascript",".css":"text/css",".json":"application/json",".svg":"image/svg+xml",".woff2":"font/woff2"};
  const missingAssets=[];
  const server = http.createServer((request,response)=>{
    const url = new URL(request.url,"http://localhost");
    if (!url.pathname.startsWith(base)) {response.writeHead(404); return response.end();}
    let target = path.resolve(root,decodeURIComponent(url.pathname.slice(base.length)));
    if (target!==root && !target.startsWith(root+path.sep)) {response.writeHead(403); return response.end();}
    if (fs.existsSync(target) && fs.statSync(target).isDirectory()) target=path.join(target,"index.html");
    if (!fs.existsSync(target)) {if(url.pathname.includes("/_next/")||url.pathname.includes("/data/"))missingAssets.push(url.pathname);response.writeHead(404); return response.end();}
    response.setHeader("Content-Type",types[path.extname(target)] || "application/octet-stream");
    fs.createReadStream(target).pipe(response);
  });
  let child, ws, next = 0;
  const pending = new Map();
  const pause = ms => new Promise(r=>setTimeout(r,ms));
  async function until(fn, label, timeout=20000) {
    const end=Date.now()+timeout;
    while(Date.now()<end) {try {const v=await fn(); if(v) return v;}catch{} await pause(150);}
    throw Error("Timed out: "+label);
  }
  try {
    await new Promise((resolve,reject)=>{server.once("error",reject);server.listen(0,"127.0.0.1",resolve);});
    const origin="http://127.0.0.1:"+server.address().port;
    child=spawn(chrome,["--headless=new","--disable-gpu","--disable-background-networking","--no-first-run","--no-default-browser-check","--remote-debugging-port=0","--user-data-dir="+profile,"about:blank"],{windowsHide:true,stdio:"ignore"});
    let spawnError; child.on("error",e=>spawnError=e);
    const active=path.join(profile,"DevToolsActivePort");
    const port=await until(()=>fs.existsSync(active) && fs.readFileSync(active,"utf8").trim().split(/\r?\n/)[0],"Chrome startup");
    if (spawnError) throw spawnError;
    const page=await until(async()=>{const r=await fetch("http://127.0.0.1:"+port+"/json/list");return (await r.json()).find(p=>p.type==="page");},"CDP target");
    ws=new WebSocket(page.webSocketDebuggerUrl);
    await new Promise((resolve,reject)=>{ws.addEventListener("open",resolve,{once:true});ws.addEventListener("error",reject,{once:true});});
    ws.addEventListener("message",e=>{const msg=JSON.parse(e.data);const p=pending.get(msg.id);if(p){pending.delete(msg.id);clearTimeout(p.timer);msg.error?p.reject(Error(msg.error.message)):p.resolve(msg.result);}});
    function call(method,params={}) {
      return new Promise((resolve,reject)=>{const id=++next;const timer=setTimeout(()=>{pending.delete(id);reject(Error("CDP timeout: "+method));},15000);pending.set(id,{resolve,reject,timer});ws.send(JSON.stringify({id,method,params}));});
    }
    async function evaluate(expression){const result=await call("Runtime.evaluate",{expression,returnByValue:true}); if(result.exceptionDetails) throw Error("Evaluation failed");return result.result.value;}
    await call("Page.enable");
    await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
    await call("Network.enable");
    await call("Network.setCacheDisabled",{cacheDisabled:true});
    const press=async(key,code,vk,text)=>{await call("Input.dispatchKeyEvent",{type:"keyDown",key,code,text,windowsVirtualKeyCode:vk});await call("Input.dispatchKeyEvent",{type:"keyUp",key,code,windowsVirtualKeyCode:vk});};
    const btn=(block,label)=>'Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes('+JSON.stringify(label)+'))';
    async function exportFile(block,label,filename,dirName){
      const dir=path.join(profile,dirName);fs.mkdirSync(dir);
      await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:dir});
      await evaluate(btn(block,label)+".click()");
      const filenamePath=path.join(dir,filename);
      await until(()=>fs.existsSync(filenamePath),"download "+filename);
      return filenamePath;
    }
    async function input(expression,value){
      await evaluate(`(()=>{const el=${expression};el.focus();el.select();})()`);
      await call("Input.dispatchKeyEvent",{type:"rawKeyDown",key:"a",code:"KeyA",modifiers:2,windowsVirtualKeyCode:65});
      await call("Input.dispatchKeyEvent",{type:"keyUp",key:"a",code:"KeyA",modifiers:2,windowsVirtualKeyCode:65});
      await call("Input.insertText",{text:String(value)});
    }
    // Capture four actual previous exports via the product's existing browser export buttons.
    const execBlock='document.querySelector("#execution-capacity-workbench")';
    await call("Page.navigate",{url:origin+base+"risk/#execution-capacity-workbench"});
    await until(()=>evaluate(execBlock+'?.innerText.includes("Terminal NAV A")'),"execution ready");
    const execAFile=await exportFile(execBlock,"Download capacity JSON","quantai-execution-capacity-equity_sectors.json","exec-left");
    await input(execBlock+'.querySelectorAll("input[type=number]")[8]',0);
    await evaluate(btn(execBlock,"Run capacity comparison")+".click()");
    await until(()=>evaluate(execBlock+'?.innerText.includes("Applied participation limits 0.00%")'),"changed execution scenario");
    const execBFile=await exportFile(execBlock,"Download capacity JSON","quantai-execution-capacity-equity_sectors.json","exec-right");
    const mineBlock='document.querySelector("#mine-scenario-comparison")';
    await call("Page.navigate",{url:origin+base+"mine/#mine-scenario-comparison"});
    await until(()=>evaluate(mineBlock+'?.innerText.toLowerCase().includes("portable mineai research recipe")'),"Mine ready");
    await until(async()=>{await evaluate(btn(mineBlock,"Copy A into B")+".click()");return evaluate(btn(mineBlock,"Download scenario JSON")+".disabled");},"Mine controls hydrated");
    await evaluate(btn(mineBlock,"Reset comparison")+".click()");
    await until(()=>evaluate('!'+btn(mineBlock,"Download scenario JSON")+".disabled"),"default Mine ready");
    const mineAFile=await exportFile(mineBlock,"Download scenario JSON","quantai-mine-scenarios.json","mine-left");
    await input(mineBlock+'.querySelectorAll("fieldset")[1].querySelectorAll("input[type=number]")[3]',0);
    await evaluate(btn(mineBlock,"Compare scenarios")+".click()");
    await until(()=>evaluate(mineBlock+'?.innerText.includes("Undefined: No active energy use")'),"changed Mine scenario");
    const mineBFile=await exportFile(mineBlock,"Download scenario JSON","quantai-mine-scenarios.json","mine-right");
    // All subsequent imports and comparisons are performed with browser network disabled.
    const block='document.querySelector("#aggregate-comparison-workbench")';
    await call("Page.navigate",{url:origin+base+"method/#aggregate-comparison-workbench"});
    await until(()=>evaluate('document.body.innerText.toLowerCase().includes("published evidence version")'),"Method loaded");
    assert(await evaluate('window.innerWidth<=400 && document.documentElement.scrollWidth<=window.innerWidth+2'));
    await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
    async function selectFile(index,filename){
      await call("DOM.enable");
      const doc=await call("DOM.getDocument");
      const inputs=await call("DOM.querySelectorAll",{nodeId:doc.root.nodeId,selector:"#aggregate-comparison-workbench input[type=file]"});
      await call("DOM.setFileInputFiles",{nodeId:inputs.nodeIds[index],files:[filename]});
    }
    async function admitted(index,filename){
      await selectFile(index,filename);
      await until(()=>evaluate(block+'.querySelectorAll("input[type=file]")['+index+'].closest("label").parentElement.innerText.toLowerCase().includes("admitted, not authenticated")'),"admitted "+index);
    }
    await admitted(0,execAFile);await admitted(1,execBFile);
    await evaluate(btn(block,"Compare admitted results")+".focus()");
    await press(" ","Space",32," ");
    await until(()=>evaluate(block+'?.innerText.includes("Changed recipe assumptions")'),"execution comparison ready");
    assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
    const result1=await exportFile(block,"Download aggregate comparison","quantai-aggregate-comparison.json","compare-exec-1");
    const observed=JSON.parse(fs.readFileSync(result1,"utf8"));
    assert(observed.compatible);assert.deepEqual(observed.changed_assumption_keys,["participation_a"]);
    assert.equal(observed.rows.find(r=>r.scenario==="A"&&r.metric==="filled_notional").right,0);
    assert(!("recipe" in observed)&&!("ledger" in observed));
    await evaluate(btn(block,"Compare admitted results")+".click()");
    const result2=await exportFile(block,"Download aggregate comparison","quantai-aggregate-comparison.json","compare-exec-2");
    assert.equal(fs.readFileSync(result1,"utf8"),fs.readFileSync(result2,"utf8"));
    const altered=JSON.parse(fs.readFileSync(execBFile,"utf8"));altered.recipe.panel.sha256="0".repeat(64);
    const badFile=path.join(profile,"bad-result.json");fs.writeFileSync(badFile,JSON.stringify(altered));
    await selectFile(1,badFile);
    await until(()=>evaluate(block+'?.innerText.includes("Recipe dataset digest")'),"tampered embedded recipe refused");
    assert(await evaluate(btn(block,"Compare admitted results")+".disabled && "+btn(block,"Download aggregate comparison")+".disabled"));
    await admitted(1,mineAFile);
    await evaluate(btn(block,"Compare admitted results")+".click()");
    await until(()=>evaluate(block+'?.innerText.includes("Different experiment families")'),"cross-family mismatch visible");
    assert(await evaluate(btn(block,"Download aggregate comparison")+".disabled"));
    await admitted(0,mineAFile);await admitted(1,mineBFile);
    await evaluate(btn(block,"Compare admitted results")+".click()");
    await until(()=>evaluate(block+'?.innerText.includes("Changed recipe assumptions")'),"compatible Mine result pair");
    const result3=await exportFile(block,"Download aggregate comparison","quantai-aggregate-comparison.json","compare-mine");
    const mineResult=JSON.parse(fs.readFileSync(result3,"utf8"));
    assert.deepEqual(mineResult.changed_assumption_keys,["B:uptime"]);
    const be=mineResult.rows.find(r=>r.metric==="breakeven"&&r.scenario==="B");
    assert.equal(be.right,null);assert.equal(be.delta,null);
    const badMine=JSON.parse(fs.readFileSync(mineBFile,"utf8"));badMine.reconciliation.b.margin_usd_day+=1;
    const badMineFile=path.join(profile,"bad-mine.json");fs.writeFileSync(badMineFile,JSON.stringify(badMine));
    await selectFile(1,badMineFile);
    await until(()=>evaluate(block+'?.innerText.includes("Operating margin reconciliation failed")'),"tampered Mine accounting refused");
    assert(await evaluate(btn(block,"Download aggregate comparison")+".disabled"));
    await evaluate(btn(block,"Clear imported results")+".click()");
    await until(()=>evaluate(block+'?.innerText.includes("Both imported results cleared") && '+btn(block,"Compare admitted results")+".disabled"),"clear imported results");
    await call("Network.emulateNetworkConditions",{offline:false,latency:0,downloadThroughput:-1,uploadThroughput:-1});
    assert.equal(missingAssets.length,0,JSON.stringify(missingAssets));
    console.log("Mobile Chrome verified four real prior product exports, offline local two-file comparisons, keyboard apply, deterministic compact download, cross-family refusal, null break-even, tampered recipe/ledger rejection and stale/clear state.");
    await call("Browser.close").catch(()=>{});
  } finally {
    if(ws) ws.close();
    if(child && child.exitCode===null) child.kill();
    server.close();
    // The profile is newly created and checked to be inside the system temp directory.
    await pause(500);
    if(path.resolve(profile).startsWith(path.resolve(os.tmpdir())+path.sep+"quantai-smoke-")) {
      try { fs.rmSync(profile,{recursive:true,force:true,maxRetries:2,retryDelay:200}); } catch {}
    }
  }
}



contracts().then(()=>process.argv.includes("--browser")?browserSmoke():undefined).catch(e=>{console.error(e);process.exitCode=1;});
