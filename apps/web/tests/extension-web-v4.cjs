// MineAI M151-M156 offline contracts, parity witness, optional local browser smoke.
const assert=require("node:assert/strict");
const fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 const file=path.join(web,"src","lib",name+".ts");
 if(cache.has(name))return cache.get(name);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;
 const original=m.require.bind(m);m.require=id=>id==="./mine"?load("mine"):original(id);
 m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const mine=load("mine"),s=load("mineScenario");
const A=s.BASELINE,B=s.STRESS;
function near(a,b,tol=1e-10){assert(Math.abs(a-b)<=tol,`${a} != ${b}`);}
const scenarios=[A,B,{...A,rigId:"s19j_pro",uptime:0,fixedCostUsdDay:3},{...A,priceUsdPerBtc:1000,fixedCostUsdDay:100},{...A,subsidyBtc:0,poolFee:1,tariffUsdKwh:0}];
const determinism={price:47400,difficulty:134.68e12,tariff:.06,rig:"s21_pro",opts:{nPaths:3,horizonMonths:4,seed:42,
 volatility:0,drift:.02,diffTrend:.01,diffPriceBeta:.35,diffShockVol:0,initialPriceLogReturn:.04,halvingMonth:2,halvingDiffDrop:-.10}};
const deterministic=mine.simulate(determinism.price,determinism.difficulty,determinism.tariff,mine.getRig(determinism.rig),determinism.opts);
if(process.argv.includes("--parity")){console.log(JSON.stringify({scenarios:scenarios.map(input=>({input,result:s.operatingCost(input)})),determinism,deterministic}));process.exit(0);}
for(const scenario of scenarios){
 assert.deepEqual(s.parseDraft(s.toDraft(scenario)),scenario);
 const c=s.operatingCost(scenario);
 near(c.kwh_day,c.rig_kwh_day+c.auxiliary_kwh_day);
 near(c.margin_usd_day,c.revenue_usd_day-c.power_cost_usd_day-c.fixed_cost_usd_day);
 if(c.breakeven_tariff_usd_kwh!==null){near(c.revenue_usd_day-c.fixed_cost_usd_day,c.kwh_day*c.breakeven_tariff_usd_kwh);}
}
assert.equal(s.operatingCost(scenarios[2]).breakeven_tariff_usd_kwh,null);
assert.equal(s.operatingCost(scenarios[2]).margin_usd_day,-3);
assert.equal(s.operatingCost(scenarios[3]).breakeven_tariff_usd_kwh,null);
assert.equal(s.operatingCost(scenarios[4]).breakeven_tariff_usd_kwh,0);
assert.throws(()=>s.validateScenario({...A,rigId:"unknown"}),/listed/);
for(const [key,value] of [["priceUsdPerBtc",0],["uptime",1.1],["tariffUsdKwh",-1],["difficultyTrillions",Infinity],["auxiliaryPowerFraction",3],["poolFee",NaN]]){
 assert.throws(()=>s.validateScenario({...A,[key]:value}),/between/);
}
assert.throws(()=>s.parseDraft({...s.toDraft(A),uptime:""}),/decimal/);
assert.throws(()=>s.parseDraft({...s.toDraft(A),uptime:"0x1"}),/decimal/);
const r=s.reconcile(A,B);
near(r.residual,0);
const sweep=s.tariffSensitivity(A,B);
assert(sweep.length<=23);
assert.equal(sweep[0].tariff_usd_kwh,0);assert.equal(sweep.at(-1).tariff_usd_kwh,1);
for(let i=1;i<sweep.length;i++){
 near(sweep[i].a_margin_usd_day-sweep[i-1].a_margin_usd_day,
 -(sweep[i].tariff_usd_kwh-sweep[i-1].tariff_usd_kwh)*r.a.kwh_day);
}
const identical=s.compareScenarios(A,A);assert.deepEqual(identical.simulation.a,identical.simulation.b);assert.equal(identical.simulation.loss_fraction_delta,0);
const comparison=s.compareScenarios(A,B);assert.equal(comparison.schema,"quantai.mine-operating-comparison.v1");
assert.equal(comparison.assumptions.seed,42);assert.equal(comparison.simulation.a.months.length,24);
assert(comparison.simulation.a.probAnyMonthLoss>=comparison.simulation.a.lossProbability);
assert.deepEqual(s.compareScenarios(A,B),comparison);
const lossShift=s.compareScenarios(A,{...A,fixedCostUsdDay:1});
for(let i=0;i<24;i++)near(lossShift.simulation.a.p50[i]-lossShift.simulation.b.p50[i],1);
assert.throws(()=>mine.simulate(47400,134.68e12,.06,mine.getRig("s21_pro"),{nPaths:1e8}),/size/);
assert.throws(()=>mine.simulate(47400,134.68e12,.06,mine.getRig("s21_pro"),{horizonMonths:0}),/size/);
assert(deterministic.p50.every((v,i)=>v===deterministic.p10[i]&&v===deterministic.p90[i]));
console.log("Validated five operating scenarios, break-even edge cases, bounded input and tariff sweep, reconciliation, common-seed repeatability and deterministic lagged-model witness.");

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
  const server = http.createServer((request,response)=>{
    const url = new URL(request.url,"http://localhost");
    if (!url.pathname.startsWith(base)) {response.writeHead(404); return response.end();}
    let target = path.resolve(root,decodeURIComponent(url.pathname.slice(base.length)));
    if (target!==root && !target.startsWith(root+path.sep)) {response.writeHead(403); return response.end();}
    if (fs.existsSync(target) && fs.statSync(target).isDirectory()) target=path.join(target,"index.html");
    if (!fs.existsSync(target)) {response.writeHead(404); return response.end();}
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
    await call("Page.navigate",{url:origin+base+"mine/#mine-scenario-comparison"});
    const block='document.querySelector("#mine-scenario-comparison")';
    await until(()=>evaluate(block+'?.innerText.includes("A minus") || '+block+'?.innerText.includes("B minus A")'),"MineAI comparison hydration");
    const button=label=>'Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes('+JSON.stringify(label)+'))';
    // The default comparison is server rendered; wait for actual React events before keyboard edit.
    await until(async()=>{await evaluate(button("Copy A into B")+".click()");return evaluate(button("Download scenario JSON")+".disabled");},"comparison hydration");
    await evaluate(button("Reset comparison")+".click()");
    await until(()=>evaluate('!'+button("Download scenario JSON")+".disabled"),"reset before edit");
    async function input(index,value){
      await evaluate(`(()=>{const el=${block}.querySelectorAll("fieldset")[1].querySelectorAll("input")[${index}];el.focus();el.select();})()`);
      await call("Input.dispatchKeyEvent",{type:"rawKeyDown",key:"a",code:"KeyA",modifiers:2,windowsVirtualKeyCode:65});
      await call("Input.dispatchKeyEvent",{type:"keyUp",key:"a",code:"KeyA",modifiers:2,windowsVirtualKeyCode:65});
      await call("Input.insertText",{text:String(value)});
    }
    await input(3,0);
    await until(()=>evaluate(button("Download scenario JSON")+".disabled"),"stale export disabled");
    await evaluate(button("Compare scenarios")+".click()");
    await until(()=>evaluate(block+'?.innerText.includes("Undefined: No active energy use")'),"undefined break-even rendering");
    const downloadDir=path.join(profile,"downloads");
    fs.mkdirSync(downloadDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
    await evaluate(button("Download scenario JSON")+".click()");
    const download=path.join(downloadDir,"quantai-mine-scenarios.json");
    await until(()=>fs.existsSync(download),"scenario download");
    const received=JSON.parse(fs.readFileSync(download,"utf8"));
    assert.equal(received.inputs.b.uptime,0);
    assert.equal(received.reconciliation.b.breakeven_tariff_usd_kwh,null);
    assert.equal(received.assumptions.seed,42);
    await input(0,0);
    await evaluate(button("Compare scenarios")+".click()");
    await until(()=>evaluate(block+'?.innerText.includes("must be between")'),"invalid scenario rejected");
    assert(await evaluate(button("Download scenario JSON")+".disabled"));
    await evaluate(button("Reset comparison")+".click()");
    await until(()=>evaluate('!'+button("Download scenario JSON")+".disabled"),"reset and export ready");
    console.log("Headless Chrome verified MineAI form editing, stale export block, undefined break-even, actual downloaded JSON, invalid input refusal and reset.");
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
if (process.argv.includes("--browser")) browserSmoke().catch(e=>{console.error(e);process.exitCode=1;});
