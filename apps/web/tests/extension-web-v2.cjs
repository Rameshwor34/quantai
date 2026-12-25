// Runtime contract for M71-M76. Run with node apps/web/tests/extension-web-v2.cjs.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const ts = require("typescript");
const Module = require("node:module");
const web = path.resolve(__dirname, "..");
const dataDir = path.join(web, "public", "data");
const file = path.join(web, "src", "lib", "research.ts");
const js = ts.transpileModule(fs.readFileSync(file,"utf8"), {compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020}}).outputText;
const m = new Module(file,module); m.filename=file; m.paths=module.paths; m._compile(js,file);
const research = m.exports;
const index = JSON.parse(fs.readFileSync(path.join(dataDir,"index.json"),"utf8"));
const get = id => JSON.parse(fs.readFileSync(path.join(dataDir,"runs",id+".json"),"utf8"));
const {a,b} = research.savedSelection("", index.runs);
assert(a && b && a !== b);
const A = get(a), B = get(b);
const scope = research.comparisonScope(A,B);
assert(scope.comparable && scope.alignment.onlyA === 0 && scope.alignment.onlyB === 0);
assert.deepEqual(scope.differences, ["model"]);
assert.equal(scope.alignment.rows[2].date, A.equity.dates[2]);
assert.equal(scope.alignment.rows[2].difference, B.equity.net[2] - A.equity.net[2]);
const unequal = structuredClone(B);
unequal.equity.dates.shift(); unequal.equity.net.shift();
const partial = research.comparisonScope(A,unequal);
assert(!partial.comparable);
assert.equal(partial.alignment.onlyA,1);
assert.equal(partial.alignment.rows[0].date,A.equity.dates[1]);
assert.equal(partial.alignment.rows[0].equityB,B.equity.net[1]);
assert(research.metricRows(A,unequal).every(row=>row.difference===null));
const duplicate = structuredClone(B); duplicate.equity.dates[1] = duplicate.equity.dates[0];
assert.throws(()=>research.alignSavedRuns(A,duplicate), /duplicate/);
const different = get(index.runs.find(r=>r.config.universe!==A.config.universe).run_id);
assert(!research.comparisonScope(A,different).comparable);
const oldCommit = structuredClone(B); oldCommit.meta.git_commit = "different";
assert(!research.comparisonScope(A,oldCommit).comparable);
const rows = research.metricRows(A,B);
assert.equal(rows.find(r=>r.key==="net_sharpe").difference,B.metrics.net_sharpe-A.metrics.net_sharpe);
const exported = JSON.parse(JSON.stringify(research.comparisonExport(A,B,index)));
assert.equal(exported.schema,"quantai.saved-comparison.v1");
assert.equal(exported.a.run_id,a); assert.equal(exported.b.run_id,b);
assert(exported.a.synthetic && exported.b.synthetic);
assert.equal(exported.common_sampled_equity.length,scope.alignment.rows.length);
assert.deepEqual(exported.metrics_full_window,rows);
assert(!("equity" in exported.a) && !("raw_data" in exported));
const share = research.shareComparisonUrl("https://example.com/quantai/app/?other=keep",a,b);
const url = new URL(share);
assert.equal(url.pathname,"/quantai/app/"); assert.equal(url.hash,"#saved-run-comparison");
assert.equal(url.searchParams.get("other"),"keep");
assert.deepEqual(research.savedSelection(url.search,index.runs),{a,b,invalid:false});
assert(research.savedSelection("?compareA=../../secret",index.runs).invalid);
assert.equal(research.savedSelection("?compareA=../../secret",index.runs).a,a);
const version = research.evidenceVersion(index,"risk");
assert.equal(version.status,index.evidence_status.risk.status);
assert.equal(version.note,index.evidence_status.risk.note);
assert.equal(research.evidenceVersion({...index,evidence_status:undefined},"risk").status,"unreported");
for (const r of index.runs) {
  const run = get(r.run_id);
  assert(research.comparisonScope(run,run).comparable);
  const seeds = research.seedSensitivity(index.runs,r);
  assert.deepEqual(seeds.points.map(p=>p.seed), [42,43,44]);
  assert(seeds.min <= seeds.mean + 1e-12 && seeds.mean <= seeds.max + 1e-12);
  assert(seeds.points.some(p=>p.seed===r.config.seed && p.sharpe===r.net_sharpe));
}
console.log("Verified saved comparisons, partial-date alignment, cross-source suppression, share URL allowlist, aggregate export, dynamic provenance and seed sensitivity across "+index.runs.length+" runs.");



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
    child=spawn(chrome,["--headless=new","--disable-gpu","--no-first-run","--no-default-browser-check","--remote-debugging-port=0","--user-data-dir="+profile,"about:blank"],{windowsHide:true,stdio:"ignore"});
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
    await call("Page.navigate",{url:origin+base+"?compareA="+encodeURIComponent(a)+"&compareB="+encodeURIComponent(b)+"#saved-run-comparison"});
    await until(()=>evaluate('document.body.innerText.includes("Changed configuration factors: model")'),"saved comparison hydration");
    const expected=await evaluate('document.querySelector("#saved-run-comparison").innerText.includes("Full-window metrics below share")');
    assert(expected);
    await evaluate(`(()=>{const p=document.querySelector("#saved-run-comparison");const s=p.querySelectorAll("select")[1];s.value=${JSON.stringify(a)};s.dispatchEvent(new Event("change",{bubbles:true}));})()`);
    await until(()=>evaluate('document.body.innerText.includes("none (identical selection)")'),"interactive pair change");
    await evaluate('Array.from(document.querySelectorAll("#saved-run-comparison button")).find(b=>b.innerText.includes("CREATE SHARE LINK")||b.textContent.includes("Create share link")).click()');
    assert.equal(await evaluate('new URL(location.href).searchParams.get("compareB")'),a);
    await evaluate('Array.from(document.querySelectorAll("#saved-run-comparison button")).find(b=>b.textContent.includes("Reset comparison")).click()');
    await until(()=>evaluate('document.body.innerText.includes("Changed configuration factors: model")'),"reset comparison");
    const downloadDir = path.join(profile,"downloads");
    fs.mkdirSync(downloadDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
    await evaluate('Array.from(document.querySelectorAll("#saved-run-comparison button")).find(b=>b.textContent.includes("Download aggregate JSON")).click()');
    const download = path.join(downloadDir,"quantai-saved-comparison.json");
    await until(()=>fs.existsSync(download),"aggregate download");
    const received = JSON.parse(fs.readFileSync(download,"utf8"));
    assert.equal(received.schema,"quantai.saved-comparison.v1");
    assert.equal(received.a.run_id,a);
    assert.equal(received.b.run_id,b);
    await call("Page.navigate",{url:origin+base+"method/"});
    await until(()=>evaluate('document.body.innerText.toLowerCase().includes("published evidence version") && document.body.innerText.toLowerCase().includes("recomputed synthetic snapshot")'),"published evidence versions").catch(async e=>{console.error(await evaluate("document.body.innerText.slice(0,3000)")); throw e;});
    console.log("Headless Chrome verified static-base-path hydration, pair selection, share URL, reset, aggregate JSON download and evidence metadata.");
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
