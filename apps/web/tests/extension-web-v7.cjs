// M271-M276 source-value, response-shape, chart data and mobile interaction contracts.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const ts=require("typescript"),Module=require("node:module"),{execFileSync}=require("node:child_process");
const web=path.resolve(__dirname,".."),root=path.resolve(web,"../..");
function load(name){
 const file=path.join(web,"src","lib",name+".ts");
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;m._compile(code,file);return m.exports;
}
const data=load("data"),audit=load("evidenceAudit"),chart=load("chartData");
const read=name=>JSON.parse(fs.readFileSync(path.join(web,"public","data",name),"utf8"));
const git=(...args)=>execFileSync("git",args,{cwd:root,encoding:"utf8",windowsHide:true});
const source=git("show",audit.AUDIT_REVISION+":reports/extension_240_milestones.md");
for(const r of audit.CRYPTO_REPLAY_ROWS)assert(source.includes("| "+r.join(" | ")+" |"),r[0]);
for(const token of [audit.CRYPTO_REPLAY_REVISION,audit.CRYPTO_REPLAY_RECEIPT,"1,071 dates","864 including","548 simulated observations","487.922 seconds"])assert(source.includes(token),token);
assert(audit.filterAudit("real_heuristic").some(row=>row.summary.includes("not verified stablecoin")));
assert(audit.reproductionText().includes(audit.CRYPTO_REPLAY_RECEIPT));
assert(audit.reproductionText().includes("--markets crypto --prior-trials 648"));
assert(audit.reproductionText().includes("520 milestones"));
const catalog=read("index.json");assert.equal(data.validateIndex(catalog),catalog);
assert.throws(()=>data.validateIndex({}),/catalog/);
assert.throws(()=>data.validateIndex({...catalog,runs:[catalog.runs[0],catalog.runs[0]],n_runs:2}),/duplicate/);
assert.throws(()=>data.validateIndex({...catalog,runs:[{...catalog.runs[0],run_id:"../../bad"}],n_runs:1}),/identities/);
const graph=read("example_graph.json");assert.equal(data.validateExampleGraph(graph),graph);
const badGraph=structuredClone(graph);badGraph.edges[0].source="missing";
assert.throws(()=>data.validateExampleGraph(badGraph),/identities/);
const bench=read("btcx_metrics.json");assert.equal(data.validateBtcxMetrics(bench),bench);
const badBench=structuredClone(bench);badBench.per_step.models.logistic.f1_mean=[];
assert.throws(()=>data.validateBtcxMetrics(badBench),/observations/);
const run=read("runs/"+catalog.runs[0].run_id+".json"),badRun=structuredClone(run);
badRun.equity.dates[1]=badRun.equity.dates[0];
assert.throws(()=>data.validateRunResponse(badRun,run.config,run.run_id),/observations/);
const ladder=structuredClone(run);ladder.ladder.path=[];
assert.throws(()=>data.validateRunResponse(ladder,run.config,run.run_id),/ladder/);
const risk=read("risk/equity_sectors__hrp__95.json"),badRisk=structuredClone(risk);badRisk.heatmap.values[0]=[];
assert.throws(()=>data.validateRiskResponse(badRisk,"equity_sectors","hrp",.95),/observations/);
assert.deepEqual(chart.chartValueRows({xAxis:{data:["2025-01-01","2025-01-02"]},series:[
 {name:"Net",data:[1,{value:2}]},{name:"_helper",data:[0,0]},{name:"Scatter",data:[[.1,.2],null]}]}),
 [["Net","2025-01-01","1"],["Net","2025-01-02","2"],["Scatter","1","[0.1, 0.2]"],["Scatter","2025-01-02","missing"]]);
assert.deepEqual(chart.chartValueRows({yAxis:{data:["A"]},series:{name:"Weights",data:[{name:"Asset A",value:.25}]}}),[["Weights","Asset A","0.25"]]);
assert.deepEqual(chart.chartValueRows({series:[]}),[]);
console.log("M240 source values, updated receipts, explicit heuristic class, malformed-response rejection and raw chart-value extraction verified.");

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
  let corruptCatalog=false; const missingAssets=[];
  const server = http.createServer((request,response)=>{
    const url = new URL(request.url,"http://localhost");
    if (!url.pathname.startsWith(base)) {response.writeHead(404); return response.end();}
    if(corruptCatalog&&url.pathname===base+"data/index.json"){response.setHeader("Content-Type","application/json");return response.end(JSON.stringify({unexpected:true}));}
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
    const routes={"":"Compare saved configurations","evidence/":"M240 crypto","risk/":"Terminal NAV A","btcx/":"Inspect node (keyboard and mouse)","mine/":"Compare operating-cost scenarios","method/":"Published evidence version"};
    const observations=[];
    for(const route of Object.keys(routes)){
      await call("Page.navigate",{url:origin+base+route});
      await until(()=>evaluate('document.readyState==="complete" && !!document.querySelector("main h1")'),"page "+route);
      await until(()=>evaluate('document.body.innerText.toLowerCase().includes('+JSON.stringify(routes[route].toLowerCase())+')'),"interactive page "+route);
      await pause(500);
      const stats=await evaluate(`(()=>{const width=window.innerWidth;return {route:location.pathname,viewport:width,scrollWidth:document.documentElement.scrollWidth,h1:document.querySelectorAll("h1").length,
      unlabeled:Array.from(document.querySelectorAll("button,input,select,textarea")).filter(e=>e.getBoundingClientRect().width>0 && !(e.getAttribute("aria-label")||e.getAttribute("aria-labelledby")||e.labels?.length||e.title||e.tagName==="BUTTON"&&e.textContent.trim())).length,
      dormantRows:document.querySelectorAll("details:not([open]) tbody tr").length,elementCount:document.querySelectorAll("body *").length,chartCount:document.querySelectorAll('[role=img][aria-label]').length};})()`);
      assert(stats.viewport<=400&&stats.scrollWidth<=stats.viewport+2&&stats.h1===1&&stats.unlabeled===0,JSON.stringify(stats));
      observations.push(stats);
    }
    console.log("Mobile route measurements: "+JSON.stringify(observations));
    const risk=observations.find(s=>s.route.endsWith("/risk/"));assert(risk.dormantRows===0&&risk.elementCount<15000);
    const backtest=observations[0];assert(backtest.dormantRows<=20&&backtest.elementCount<3000);
    // Actual keyboard disclosure navigation, menu Escape/focus and route focus.
    const press=async(key,code,vk,text)=>{await call("Input.dispatchKeyEvent",{type:"keyDown",key,code,text,windowsVirtualKeyCode:vk});await call("Input.dispatchKeyEvent",{type:"keyUp",key,code,windowsVirtualKeyCode:vk});};
    await evaluate('document.querySelector("button[aria-controls=mobile-navigation]").focus()');
    await press(" ","Space",32," ");
    await until(()=>evaluate('document.querySelector("button[aria-controls=mobile-navigation]").getAttribute("aria-expanded")==="true"'),"mobile menu opens");
    await evaluate('document.querySelector("#mobile-navigation a").focus()');
    await press("Escape","Escape",27,"");
    assert(await evaluate('document.activeElement===document.querySelector("button[aria-controls=mobile-navigation]") && document.querySelector("#mobile-navigation").hidden'));
    await press(" ","Space",32," ");
    await evaluate('Array.from(document.querySelectorAll("#mobile-navigation a")).find(a=>a.href.endsWith("/risk/")).click()');
    await until(()=>evaluate('(location.pathname.endsWith("/risk")||location.pathname.endsWith("/risk/"))&&(document.activeElement.id==="content"||!!document.activeElement.closest("main"))'),"mobile route restores content focus").catch(async err=>{console.error(await evaluate('({location:location.pathname,tag:document.activeElement.tagName,id:document.activeElement.id,expanded:document.querySelector("button[aria-controls=mobile-navigation]")?.getAttribute("aria-expanded")})'));throw err;});
    await until(()=>evaluate('document.body.innerText.includes("Terminal NAV A")'),"risk hydration");
    await evaluate('Array.from(document.querySelectorAll("summary")).find(s=>s.textContent.includes("daily aggregate execution ledger A")).focus()');
    await press(" ","Space",32," ");
    await until(()=>evaluate('document.activeElement.closest("details").querySelectorAll("tbody tr").length===100'),"first 100 ledger rows");
    await evaluate('Array.from(document.activeElement.closest("details").querySelectorAll("button")).find(b=>b.textContent.includes("Next rows")).click()');
    await until(()=>evaluate('Array.from(document.querySelectorAll("details[open]")).some(d=>d.innerText.includes("Rows 101–200"))'),"next table page");
    const tableRows=await evaluate('Array.from(document.querySelectorAll("details[open]")).find(d=>d.innerText.includes("Rows 101–200")).querySelectorAll("tbody tr").length');
    assert.equal(tableRows,100);
    await evaluate('Array.from(document.querySelectorAll("details[open]")).find(d=>d.innerText.includes("Rows 101–200")).querySelector("summary").focus()');
    await press(" ","Space",32," ");
    await until(()=>evaluate('document.activeElement.closest("details").querySelectorAll("tbody tr").length===0'),"collapsed ledger unmounted");
    // Force a corrupt catalog and confirm error/retry + static audit.
    corruptCatalog=true;
    await call("Page.navigate",{url:origin+base+"evidence/"});
    await until(()=>evaluate('document.body.innerText.includes("Public catalog is incomplete or invalid")'),"malformed catalog fails closed");
    assert(await evaluate('!!document.querySelector("#research-evidence-audit") && document.querySelectorAll("h1").length===1'));
    const href=await evaluate('Array.from(document.querySelectorAll("#research-evidence-audit a")).find(a=>a.textContent.includes("M201")).href');
    assert.equal(href,audit.auditUrl("reports/extension_240_milestones.md"));
    corruptCatalog=false;
    await evaluate('Array.from(document.querySelectorAll("button")).find(b=>b.textContent==="Retry").click()');
    await until(()=>evaluate('document.body.innerText.includes("historical real-data aggregates predate")'),"valid data retry");
    // Force a renderer failure and verify the native data alternative remains usable.
    const injected=await call("Page.addScriptToEvaluateOnNewDocument",{source:'const original=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(kind,...args){if(kind==="2d")throw new Error("test canvas unavailable");return original.call(this,kind,...args);};'});
    await call("Page.navigate",{url:origin+base});
    await until(()=>evaluate('document.body.innerText.includes("Chart renderer is unavailable")'),"canvas failure fallback");
    await evaluate('Array.from(document.querySelectorAll("summary")).find(s=>s.textContent.includes("raw plotted values")).focus()');
    await press(" ","Space",32," ");
    await until(()=>evaluate('document.activeElement.closest("details").querySelectorAll("tbody tr").length>0'),"fallback plotted values");
    await call("Page.removeScriptToEvaluateOnNewDocument",{identifier:injected.identifier});
    assert.equal(missingAssets.length,0,JSON.stringify(missingAssets));
    console.log("Verified all mobile routes, keyboard menu/focus and paged evidence, malformed catalog recovery, exact pinned M240 href, forced Canvas fallback and static-base-path assets.");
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
