// M111-M116 offline runtime contracts and optional parity output.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const ts = require("typescript");
const Module = require("node:module");
const web=path.resolve(__dirname,".."),file=path.join(web,"src","lib","riskForecast.ts");
const js=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020}}).outputText;
const m=new Module(file,module);m.filename=file;m.paths=module.paths;m._compile(js,file);
const risk=m.exports;
const fixture={dates:Array.from({length:9},(_,i)=>"2025-01-0"+(i+1)),returns:[.02,-.03,.02,-.03,.01,-.10,.20,-.04,-.02]};
const alpha=.8,window=4;
const forecasts=risk.rollingForecast(fixture,window,alpha);
const parity={fixture,alpha,window,forecasts,coverage:risk.coverageDiagnostics(forecasts,alpha),
  scores:risk.forecastScores(forecasts,alpha),episodes:risk.drawdownEpisodes(fixture),
  tail:risk.historicalLossTail([.01,.02,.03],.8)};
if(process.argv.includes("--parity")){
  console.log(JSON.stringify(parity));
  process.exit(0);
}
assert.equal(forecasts.length,5);
assert.equal(forecasts[0].train_end,fixture.dates[3]);
assert.equal(forecasts[0].date,fixture.dates[4]);
assert.deepEqual(forecasts[0],{date:fixture.dates[4],train_end:fixture.dates[3],var:.03,es:.03,loss:-.01,exceedance:false,tie:false});
const changed=structuredClone(fixture);changed.returns[5]=-.8;
assert.deepEqual(risk.rollingForecast(changed,4,.8)[0],forecasts[0]);
assert.equal(risk.rollingForecast(changed,4,.8)[1].var,forecasts[1].var);
assert.equal(risk.rollingForecast(changed,4,.8)[1].es,forecasts[1].es);
assert.equal(risk.rollingForecast(changed,4,.8)[1].loss,.8);
assert.notEqual(risk.rollingForecast(changed,4,.8)[2].es,forecasts[2].es);
assert.equal(parity.tail.var,-.01);assert(Math.abs(parity.tail.es+.01)<1e-12);
const fractional=risk.historicalLossTail([-.1,-.2,-.4,-.8],.625);
assert.equal(fractional.var,.4);assert(Math.abs(fractional.es-(.8+.5*.4)/1.5)<1e-12);
const ties=risk.rollingForecast({dates:fixture.dates,returns:fixture.dates.map(()=>.01)},4,.95);
const tieResult=risk.coverageDiagnostics(ties,.95);
assert.equal(tieResult.strict_hits,0);assert.equal(tieResult.ties,5);
assert.equal(tieResult.weak_rate,1);assert.equal(tieResult.rate_after_hit,null);
assert.deepEqual(tieResult.transitions,{n00:4,n01:0,n10:0,n11:0});
assert.equal(risk.forecastScores(ties,.95).mean_pinball,0);
assert.equal(parity.episodes.at(-1).recovery,null);
assert(!parity.episodes.at(-1).recovered);
assert(parity.episodes.some(e=>e.recovered));
assert.throws(()=>risk.rollingForecast(fixture,9,.8),/window/);
assert.throws(()=>risk.rollingForecast(fixture,4,1),/Confidence/);
assert.throws(()=>risk.rollingForecast({...fixture,dates:fixture.dates.map(()=>fixture.dates[0])},4,.8),/ordered/);
const index=JSON.parse(fs.readFileSync(path.join(web,"public","data","index.json"),"utf8"));
for(const expected of index.risk.sets){
  const panel=JSON.parse(fs.readFileSync(path.join(web,"public","data","returns",expected.id+".json"),"utf8"));
  const series=risk.equalWeightSeries(panel,expected);
  assert.equal(series.returns.length,panel.n_obs);
  assert(Math.abs(series.returns[0]-panel.assets.reduce((s,a)=>s+panel.returns[a][0],0)/panel.assets.length)<1e-15);
  assert.throws(()=>risk.equalWeightSeries({...panel,id:"wrong"},expected),/catalog/);
  const bad=structuredClone(panel);bad.returns[panel.assets[0]][1]=null;
  assert.throws(()=>risk.equalWeightSeries(bad,expected),/finite/);
  for(const [w,a] of [[60,.9],[120,.95],[252,.99]]){
    const report=risk.diagnosticsExport(expected,a,w,series);
    assert.equal(report.schema,"quantai.synthetic-risk-forecast.v1");
    assert(report.source.synthetic && !report.allocation.uses_future_optimized_weights);
    assert.equal(report.forecasts.length,panel.n_obs-w);
    assert(report.forecasts.every(r=>r.train_end<r.date&&r.es>=r.var-1e-12));
    assert.equal(Object.values(report.coverage.transitions).reduce((s,v)=>s+v,0),report.coverage.n-1);
    assert(report.scores.mean_pinball>=0);
    assert(!("returns" in report) && !("asset_returns" in report));
  }
}
console.log("Validated three synthetic panels, nine rolling configurations, exact empirical tails, prior-only leakage witness, ties, clustering, scores, drawdown censoring and aggregate JSON schema.");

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
    await call("Page.navigate",{url:origin+base+"risk/#risk-forecast-diagnostics"});
    const block = 'document.querySelector("#risk-forecast-diagnostics")';
    await until(()=>evaluate(block+'?.innerText.includes("888 forecast observations")'),"forecast hydration");
    assert(await evaluate(block+'?.innerText.includes("strict hit rate") || '+block+'?.innerText.toLowerCase().includes("strict hit rate")'));
    await evaluate(`(()=>{const s=${block}.querySelectorAll("select")[0];s.value="0.99";s.dispatchEvent(new Event("change",{bubbles:true}));})()`);
    await evaluate(`(()=>{const s=${block}.querySelectorAll("select")[1];s.value="252";s.dispatchEvent(new Event("change",{bubbles:true}));})()`);
    await until(()=>evaluate(block+'?.innerText.includes("756 forecast observations")'),"interactive training window");
    const downloadDir = path.join(profile,"downloads");
    fs.mkdirSync(downloadDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download diagnostic JSON")).click()');
    const download = path.join(downloadDir,"quantai-risk-forecast-equity_sectors.json");
    await until(()=>fs.existsSync(download),"diagnostic download");
    const received=JSON.parse(fs.readFileSync(download,"utf8"));
    assert.equal(received.settings.alpha,.99);
    assert.equal(received.settings.window,252);
    assert.equal(received.forecasts.length,756);
    assert(received.forecasts.every(r=>r.train_end<r.date));
    await evaluate('(()=>{const s=Array.from(document.querySelectorAll("select")).find(e=>Array.from(e.options).some(o=>o.value==="crypto_majors"));s.value="crypto_majors";s.dispatchEvent(new Event("change",{bubbles:true}));})()');
    await until(()=>evaluate(block+'?.innerText.includes("Crypto majors") && '+block+'?.innerText.includes("756 forecast observations")'),"switch synthetic dataset");
    console.log("Headless Chrome verified static Risk Studio hydration, confidence/window changes, actual diagnostic JSON download and dataset switching.");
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
