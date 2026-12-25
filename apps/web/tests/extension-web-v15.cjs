// M591-M596 independent arithmetic, strict public witness, and mobile offline import.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const ts=require("typescript"),Module=require("node:module"),{execFileSync}=require("node:child_process");
const {createHash,webcrypto}=require("node:crypto");
globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),rootRepo=path.resolve(web,"../..");
const cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const file=path.join(web,"src","lib",name+".ts"),js=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(js,file);cache.set(name,m.exports);return m.exports;
}
const verifier=load("registeredGraphSummary");
async function contract(){
 const bytes=execFileSync("git",["show",verifier.SUMMARY_REVISION+":reports/registered_graph_replay_summary.json"],{cwd:rootRepo,windowsHide:true});
 assert.equal(verifier.SUMMARY_REVISION,"dffd798471450d062b3f47c39b30758ead9b1b08");
 assert.equal(bytes.length,5790);
 assert.equal(createHash("sha256").update(bytes).digest("hex"),verifier.SUMMARY_SHA256);
 assert.deepEqual(bytes,fs.readFileSync(path.join(rootRepo,"reports","registered_graph_replay_summary.json")));
 const reference=JSON.parse(bytes),result=await verifier.admitSummaryBytes(bytes);
 assert.equal(result.registered_pairs,30);assert(result.max_residual<1e-14);
 for(const w of ["pooled","post_drift"]){
  assert.equal(result.h3[w].rejected_h3,false);
  assert.equal(result.h3[w].n_seeds,5);
  assert.equal(result.h3[w].gaps.length,5);
  for(const key of ["gap_mean","ci_low","ci_high"])assert(Math.abs(result.h3[w][key]-reference.h3[w][key])<1e-14);
 }
 for(const [i,row] of result.ranked_pooled_means.entries()){
  const want=reference.model_mean_f1_ranked_pooled[i];assert.equal(row.model,want.model);
  for(const key of ["pooled_mean_f1","post_drift_mean_f1"])assert(Math.abs(row[key]-want[key])<1e-14);
 }
 function tamper(change,pattern){const raw=structuredClone(reference);change(raw);assert.throws(()=>verifier.reconstructSummary(JSON.stringify(raw)),pattern);}
 tamper(r=>r.per_seed_f1.pooled.gcn["0"]=0,/H3 arithmetic mismatch/);
 tamper(r=>r.model_mean_f1_ranked_pooled[0].pooled_mean_f1=.5,/Ranked model arithmetic mismatch/);
 tamper(r=>r.model_mean_f1_ranked_pooled.reverse(),/identity\/order mismatch/);
 tamper(r=>r.per_seed_f1.post_drift.lightgbm["2"]=1.1,/Invalid seed F1/);
 tamper(r=>delete r.per_seed_f1.pooled.gcn["4"],/missing or unknown/);
 tamper(r=>r.h3.post_drift.rejected_h3=true,/H3 decision mismatch/);
 tamper(r=>r.known_support.pooled.n++,/support pooled mismatch/);
 tamper(r=>r.graph_counts.n_unknown--,/Known graph counts mismatch/);
 tamper(r=>r.protocol.completed_pairs=29,/Registered protocol mismatch/);
 tamper(r=>r.source_identity.graph_sha256="0".repeat(64),/Frozen source identity mismatch/);
 tamper(r=>r.scope="operational",/scope mismatch/);
 tamper(r=>r.caveats.pop(),/caveat mismatch/);
 tamper(r=>r.content_sha256="0".repeat(64),/content digest field mismatch/);
 tamper(r=>r.raw_predictions=[],/missing or unknown/);
 assert.throws(()=>verifier.reconstructSummary(bytes.toString().replace('"schema":','"schema":"x","schema":')),/duplicate/);
 assert.throws(()=>verifier.reconstructSummary(bytes.toString().replace('"schema":','"__proto__":{},"schema":')),/forbidden/);
 const changed=Buffer.from(bytes);changed[0]^=1;await assert.rejects(()=>verifier.admitSummaryBytes(changed),/SHA-256 mismatch/);
 await assert.rejects(()=>verifier.admitSummaryBytes(bytes.subarray(1)),/length mismatch/);
 const report=verifier.graphVerificationText(result);assert.equal(report,verifier.graphVerificationText(await verifier.admitSummaryBytes(bytes)));
 assert(!report.includes("per_seed_f1")&&!report.includes("private-name"));
 console.log("Pinned 5,790-byte summary, two independent H3 windows, all six means, strict re-sealed arithmetic tamper checks and deterministic audit passed.");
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
  const profile = fs.mkdtempSync(path.join(os.tmpdir(),"quantai-summary-v15-"));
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
    const block='document.querySelector("#registered-graph-summary-verifier")';
    await until(()=>evaluate(block+'?.innerText.includes("No summary selected")'),"summary verifier");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    assert(await evaluate('window.innerWidth <= 400'));
    assert.equal(await evaluate(block+'.querySelector("a").href'),verifier.SUMMARY_URL);
    await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
    const local=path.join(rootRepo,"reports","registered_graph_replay_summary.json");
    async function upload(filename){
      const doc=await call("DOM.getDocument");
      const input=await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#registered-graph-summary-verifier input[type=file]"});
      await call("DOM.setFileInputFiles",{nodeId:input.nodeId,files:[filename]});
    }
    await upload(local);
    await until(()=>evaluate(block+'.querySelector("[data-verified-summary]") && '+block+'.innerText.includes("independent registered arithmetic verified")'),"exact local aggregate verification");
    assert(await evaluate(block+'.innerText.includes("0.000079848") && '+block+'.innerText.includes("-0.298999806")'));
    await evaluate(block+'.querySelector("select").focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
    await until(()=>evaluate(block+'.querySelector("select").value==="post_drift"'),"keyboard post window");
    assert.equal(await evaluate(block+'.querySelectorAll("table")[0].querySelectorAll("tbody tr").length'),5);
    assert.equal(await evaluate(block+'.querySelectorAll("table")[1].querySelectorAll("tbody tr").length'),6);
    for(const value of ["0.033303416","0.022021901","0.025821267","0.008953585","0.105360444","0.048452668"])
      assert(await evaluate(block+'.innerText.includes("'+value+'")'),value);
    const downloadDir=path.join(profile,"downloads");fs.mkdirSync(downloadDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download reconstructed")).click()');
    const download=path.join(downloadDir,"quantai-registered-graph-verification.json");
    await until(()=>fs.existsSync(download),"offline arithmetic verification download");
    assert.equal(fs.readFileSync(download,"utf8"),verifier.graphVerificationText(await verifier.admitSummaryBytes(fs.readFileSync(local))));
    const bad=path.join(profile,"altered-private-name.json"),altered=fs.readFileSync(local);altered[0]^=1;fs.writeFileSync(bad,altered);
    await upload(bad);
    await until(()=>evaluate(block+'.innerText.includes("SHA-256 mismatch") && !'+block+'.querySelector("[data-verified-summary]")'),"same-length tamper and stale result rejection");
    assert(await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download reconstructed")).disabled'));
    await evaluate('(()=>{const original=File.prototype.arrayBuffer;File.prototype.arrayBuffer=function(){return new Promise((resolve,reject)=>setTimeout(()=>original.call(this).then(resolve,reject),1000));};})()');
    await upload(local);
    await until(()=>evaluate(block+'.innerText.includes("Checking exact published bytes")'),"delayed import");
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Clear graph summary")).click()');
    await pause(1500);
    assert(await evaluate(block+'.innerText.includes("Local summary cleared") && !'+block+'.querySelector("[data-verified-summary]")'));
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    console.log("Offline mobile exact summary arithmetic, keyboard post selection, six model means/five paired gaps, exact download, tamper and stale clear passed.");
    await call("Browser.close").catch(()=>{});
  } finally {
    if(ws) ws.close();
    if(child && child.exitCode===null) child.kill();
    server.close();
    // The profile is newly created and checked to be inside the system temp directory.
    await pause(500);
    if(path.resolve(profile).startsWith(path.resolve(os.tmpdir())+path.sep+"quantai-summary-v15-")) {
      try { fs.rmSync(profile,{recursive:true,force:true,maxRetries:2,retryDelay:200}); } catch {}
    }
  }
}
contract().then(()=>process.argv.includes("--browser")?browserSmoke():undefined).catch(e=>{console.error(e);process.exitCode=1;});
