// M551-M556: exact pinned corrected real graph report, historical separation and portable excerpt.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const ts=require("typescript"),Module=require("node:module"),{execFileSync}=require("node:child_process");
const {createHash}=require("node:crypto");
const web=path.resolve(__dirname,".."),root=path.resolve(web,"../..");
const file=path.join(web,"src","lib","correctedGraphEvidence.ts");
const js=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
const m=new Module(file,module);m.filename=file;m.paths=module.paths;m._compile(js,file);
const graph=m.exports;
const show=p=>execFileSync("git",["show",graph.GRAPH_REPORT_REVISION+":"+p],{cwd:root,encoding:"utf8",windowsHide:true});
assert.equal(graph.GRAPH_REPORT_REVISION,"ec4935e4669810d223c974dbe6b530d330e93031");
const report=show("reports/extension_280_milestones.md");
for(const row of graph.WINDOWS){
 assert(report.includes("| "+row.window+" | "+graph.signed6(row.historical)+" | "+graph.signed6(row.corrected)+" | ["+graph.signed6(row.lo)+", "+graph.signed6(row.hi)+"] | "+row.correctedDecision+" |"),row.window);
}
for(const token of [graph.GRAPH_RUNNER_REVISION,...Object.values(graph.GRAPH_RECEIPTS),"203,769 nodes","234,355 edges","157,205 unknown","16,670 (1,083 illicit)","9,983 (914 illicit)","6,687 (169 illicit)","five seeds","30 planned model-seed","A failure to reject is not equivalence"])assert(report.includes(token),token);
for(const model of graph.MODELS)assert(report.includes(model.pooled.toFixed(6).slice(1)),model.name);
assert.equal(graph.modelValueRows("post").filter(x=>x.value===null).length,4);
for(const row of graph.modelValueRows("post").filter(x=>x.value!==null))assert(report.includes(row.value.toFixed(6).slice(1)),row.name);
for(const token of ["+.009474","-.010275",".013051",".005056",".025669","47-48","48-49"])assert(report.includes(token),token);
assert.throws(()=>graph.modelValueRows("other"),/Unknown/);
const receipt=JSON.parse(show("reports/public_artifact_receipt.json"));
const readHistorical=name=>{const bytes=fs.readFileSync(path.join(web,"public","data",name));assert.equal(createHash("sha256").update(bytes).digest("hex"),receipt.files[name].sha256);return JSON.parse(bytes);};
const actual=readHistorical("index.json").real_data.elliptic.H3,synthetic=readHistorical("btcx_metrics.json").h3;
for(const [i,k] of ["pooled","post_drift"].entries())assert.equal(Number(actual[k].gap_mean.toFixed(6)),graph.WINDOWS[i].historical);
assert(actual.post_drift.rejected_h3&&synthetic.post_drift.rejected_h3);
assert.notEqual(Number(synthetic.post_drift.gap_mean.toFixed(6)),graph.WINDOWS[1].historical);
const excerpt=JSON.parse(graph.correctedGraphText());
assert.equal(graph.correctedGraphText(),graph.correctedGraphText());
assert.equal(excerpt.registered_windows[0].descriptive_change,.009565);
assert.equal(excerpt.registered_windows[1].descriptive_change,-.006125);
assert(excerpt.limits.some(v=>v.includes("not equivalence")));
assert(excerpt.pooled_and_reported_post_models.filter(v=>v.post===null).length===4);
console.log("Pinned exact H3 report metrics, local receipts, source support, historical public byte identity and deterministic excerpt passed.");
// Optional end-to-end smoke test against the freshly exported static site.
// Requires locally installed Chrome (or QUANTAI_CHROME_PATH); no external services.
async function browserSmoke() {
  const http = require("node:http");
  const os = require("node:os");
  const {spawn} = require("node:child_process");
  const root = path.resolve(web,"out");
  const base = "/quantai/app/";
  const chrome = process.env.QUANTAI_CHROME_PATH || "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
  const profile = fs.mkdtempSync(path.join(os.tmpdir(),"quantai-graph-v14-"));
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
    await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
    await call("Network.enable");
    await call("Page.navigate",{url:origin+base+"method/#research-evidence-audit"});
    const block='document.querySelector("#corrected-graph-evidence")';
    await until(()=>evaluate(block+'?.innerText.toLowerCase().includes("30/30 completed")'),"corrected graph panel");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    assert(await evaluate('window.innerWidth <= 400'));
    assert.equal(await evaluate(block+'.querySelector("a").href'),graph.GRAPH_REPORT_URL);
    assert(await evaluate(block+'.innerText.includes("+0.000080") && '+block+'.innerText.includes("[-0.006939, +0.007099]")'));
    await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
    await evaluate(block+'.querySelector("select").focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
    await until(()=>evaluate(block+'.querySelector("select").value==="post" && '+block+'.innerText.includes("four are unreported")'),"keyboard post window");
    assert(await evaluate(block+'.innerText.includes("0.105360") && '+block+'.innerText.includes("0.048453")'));
    assert.equal(await evaluate('Array.from('+block+'.querySelectorAll("td")).filter(c=>c.textContent==="Unreported").length'),4);
    await evaluate(block+'.querySelectorAll("summary")[0].focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",text:" ",windowsVirtualKeyCode:32});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
    await until(()=>evaluate(block+'.querySelector("details").open && '+block+'.innerText.includes("+0.009474")'),"keyboard post hoc disclosure");
    const downloadDir=path.join(profile,"downloads");fs.mkdirSync(downloadDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download corrected graph")).click()');
    const download=path.join(downloadDir,"quantai-corrected-graph-report-excerpt.json");
    await until(()=>fs.existsSync(download),"offline corrected excerpt");
    assert.equal(fs.readFileSync(download,"utf8"),graph.correctedGraphText());
    await call("Network.emulateNetworkConditions",{offline:false,latency:0,downloadThroughput:-1,uploadThroughput:-1});
    await call("Page.navigate",{url:origin+base+"btcx/"});
    await until(()=>evaluate(block+' && document.body.innerText.toLowerCase().includes("historical synthetic h3")'),"BTC-X historical and corrected separation");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    await call("Page.navigate",{url:origin+base+"evidence/"});
    await until(()=>evaluate(block+' && document.body.innerText.toLowerCase().includes("historical real h3")'),"Real Evidence historical and corrected separation");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    console.log("Mobile offline corrected H3 values, keyboard window/limits, four unreported rows, exact excerpt download and synthetic/real historical route separation passed.");
    await call("Browser.close").catch(()=>{});
  } finally {
    if(ws) ws.close();
    if(child && child.exitCode===null) child.kill();
    server.close();
    // The profile is newly created and checked to be inside the system temp directory.
    await pause(500);
    if(path.resolve(profile).startsWith(path.resolve(os.tmpdir())+path.sep+"quantai-graph-v14-")) {
      try { fs.rmSync(profile,{recursive:true,force:true,maxRetries:2,retryDelay:200}); } catch {}
    }
  }
}
if(process.argv.includes("--browser"))browserSmoke().catch(e=>{console.error(e);process.exitCode=1;});
