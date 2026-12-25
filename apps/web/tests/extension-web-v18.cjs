// M711-M716 exhaustive fixed overlap witness and offline mobile controls.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const ts=require("typescript"),Module=require("node:module"),{execFileSync}=require("node:child_process");
const web=path.resolve(__dirname,".."),rootRepo=path.resolve(web,"../..");
const file=path.join(web,"src","lib","pairedPolicyWitness.ts"),js=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
const m=new Module(file,module);m.filename=file;m.paths=module.paths;m._compile(js,file);const model=m.exports;
const close=(a,b)=>assert(Math.abs(a-b)<1e-12,a+" != "+b);
function choose8(n){return [1,8,28,56,70,56,28,8,1][n];}
function parityRows(){const rows=[];for(let lo=0;lo<=8;lo++)for(let hi=lo;hi<=8;hi++){const r=model.evaluatePairedPolicy(lo,hi);const metrics={};for(const [key,e] of Object.entries(r.metrics)){metrics[key]={};for(const name of ["pooled_a","pooled_b","paired_delta","macro_paired_delta"]){const x=e[name];metrics[key][name]={min:x.min,max:x.max,defined_assignments:x.defined_assignments,undefined_assignments:x.undefined_assignments};}metrics[key].naive=e.naive_independent_difference;}rows.push({lo,hi,feasible:r.feasible_assignments,configs:r.feasible_pooled_count_configurations,metrics});}return rows;}
function contract(){
 assert.equal(model.PAIRED_REVISION,"5b7fc2014c80706a5cd532f3ef6e3a76bdd6352d");
 const report=execFileSync("git",["show",model.PAIRED_REVISION+":reports/extension_600_milestones.md"],{cwd:rootRepo,encoding:"utf8",windowsHide:true});
 assert(report.includes("182 individual assignments")&&report.includes("51 pooled count configurations")&&report.includes("[-.44755245,+.25174825]"));
 const r=model.evaluatePairedPolicy(3,5);assert.equal(r.feasible_assignments,182);assert.equal(r.feasible_pooled_count_configurations,51);
 assert.equal(r.fixed_predicted_positive_a,6);assert.equal(r.fixed_predicted_positive_b,8);assert.equal(r.decision_valid,false);
 const f=r.metrics.f1,mcc=r.metrics.mcc;
 close(f.paired_delta.min,-.4475524475524475);close(f.paired_delta.max,.2517482517482518);
 close(f.naive_independent_difference[0],-.7142857142857143);close(f.naive_independent_difference[1],.5238095238095237);
 close(f.macro_paired_delta.min,-.4476190476190477);close(f.macro_paired_delta.max,.2523809523809524);
 close(mcc.paired_delta.min,-1.1047068575043069);close(mcc.paired_delta.max,.4285834537214935);
 assert.equal(f.direction,"both signs feasible");
 const all=parityRows();assert.equal(all.length,45);
 for(const row of all){assert.equal(row.feasible,Array.from({length:row.hi-row.lo+1},(_,i)=>choose8(i+row.lo)).reduce((a,b)=>a+b,0));for(const metric of Object.values(row.metrics)){for(const name of ["pooled_a","pooled_b","paired_delta","macro_paired_delta"]){assert.equal(metric[name].defined_assignments+metric[name].undefined_assignments,row.feasible);assert(metric[name].min<=metric[name].max);}}}
 assert.equal(model.evaluatePairedPolicy(0,8).feasible_assignments,256);
 const zero=model.confusionMetrics({tp:0,fp:0,fn:0,tn:1});assert.equal(zero.precision,null);assert.equal(zero.recall,null);assert.equal(zero.f1,null);assert.equal(zero.mcc,null);assert.equal(zero.specificity,1);
 for(const [lo,hi] of [[-1,2],[3,2],[0,9],[.5,5],[0,NaN],["0",8]])assert.throws(()=>model.evaluatePairedPolicy(lo,hi),/range/);
 assert.throws(()=>model.metricResult(r,"constructor"),/Unknown metric/);
 assert.equal(model.pairedWitnessText(r,"f1"),model.pairedWitnessText(r,"f1"));
 assert(!model.pairedWitnessText(r,"f1").includes("mask"));
 console.log("All 45 integer ranges, exact shared/naive/macro bounds, defined support and fixed generated overlap/deterministic export passed.");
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
  const profile = fs.mkdtempSync(path.join(os.tmpdir(),"quantai-paired-v18-"));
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
    await call("Page.navigate",{url:origin+base+"btcx/#paired-policy-workbench"});
    const block='document.querySelector("#paired-policy-workbench")';
    await until(()=>evaluate(block+'?.innerText.includes("182 feasible individual assignments") && document.body.innerText.toLowerCase().includes("historical synthetic h3")'),"hydrated paired witness");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    assert(await evaluate('window.innerWidth <= 400'));
    assert(await evaluate(block+'.innerText.includes("[-0.44755245, +0.25174825]") && '+block+'.innerText.includes("[-0.71428571, +0.52380952]")'));
    await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
    await evaluate(block+'.querySelector("select").focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
    await until(()=>evaluate(block+'.querySelector("select").value==="8" && '+block+'.innerText.includes("Invalid range")'),"keyboard invalid range");
    assert(await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Apply shared")).disabled'));
    assert(await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download paired")).disabled'));
    assert(await evaluate('!'+block+'.innerText.includes("Exact pooled B minus A")'));
    await evaluate(block+'.querySelectorAll("select")[1].focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
    await until(()=>evaluate(block+'.querySelectorAll("select")[1].value==="8"'),"keyboard maximum");
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Apply shared")).focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",text:" ",windowsVirtualKeyCode:32});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
    await until(()=>evaluate(block+'.innerText.includes("Applied [8, 8]: 1 feasible individual assignments")'),"keyboard apply exact count");
    await evaluate(block+'.querySelectorAll("select")[2].focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
    await until(()=>evaluate(block+'.querySelectorAll("select")[2].value==="fnr"'),"keyboard metric");
    const downloadDir=path.join(profile,"downloads");fs.mkdirSync(downloadDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download paired")).click()');
    const download=path.join(downloadDir,"quantai-generated-paired-policy-witness.json");
    await until(()=>fs.existsSync(download),"offline aggregate witness download");
    assert.equal(fs.readFileSync(download,"utf8"),model.pairedWitnessText(model.evaluatePairedPolicy(8,8),"fnr"));
    await evaluate(block+'.querySelector("summary").focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",text:" ",windowsVirtualKeyCode:32});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
    await until(()=>evaluate(block+'.querySelector("details").open && '+block+'.innerText.includes("early [1, 1, 1, 1]")'),"endpoint count witness");
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Reset paired")).click()');
    await until(()=>evaluate(block+'.innerText.includes("182 feasible individual assignments") && '+block+'.querySelectorAll("select")[2].value==="f1"'),"reset generated default");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    assert(await evaluate('document.querySelector("#corrected-graph-evidence")!==null'));
    console.log("Offline mobile paired-label witness, invalid range and blocked export, keyboard apply/metric, exact download, endpoint disclosure, reset and corrected graph separation passed.");
    await call("Browser.close").catch(()=>{});
  } finally {
    if(ws) ws.close();
    if(child && child.exitCode===null) child.kill();
    server.close();
    // The profile is newly created and checked to be inside the system temp directory.
    await pause(500);
    if(path.resolve(profile).startsWith(path.resolve(os.tmpdir())+path.sep+"quantai-paired-v18-")) {
      try { fs.rmSync(profile,{recursive:true,force:true,maxRetries:2,retryDelay:200}); } catch {}
    }
  }
}
if(process.argv.includes("--parity"))process.stdout.write(JSON.stringify(parityRows()));else {contract();if(process.argv.includes("--browser"))browserSmoke().catch(e=>{console.error(e);process.exitCode=1;});}
