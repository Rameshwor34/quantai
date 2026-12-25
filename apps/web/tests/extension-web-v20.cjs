// M791-M796: fixed generated cohorts, independent exact CP and selective error arithmetic.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const ts=require("typescript"),Module=require("node:module"),{execFileSync}=require("node:child_process");
const web=path.resolve(__dirname,".."),rootRepo=path.resolve(web,"../.."),cache=new Map();
function load(name){if(cache.has(name))return cache.get(name);const file=path.join(web,"src","lib",name+".ts"),js=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(js,file);cache.set(name,m.exports);return m.exports;}
const model=load("selectiveWitness");
const close=(a,b)=>assert(Math.abs(a-b)<1e-12,a+" != "+b);
function parityRows(){return model.REGIMES.map(r=>model.evaluateSelective(r.value));}
function contract(){
 assert.equal(model.SELECTIVE_REVISION,"b692558ba10231ec07890809937d8a6b88c83cd1");
 const source=execFileSync("git",["show",model.SELECTIVE_REVISION+":src/quantai/validate/selective_abstention.py"],{cwd:rootRepo,encoding:"utf8",windowsHide:true});
 assert(source.includes("BASE_SEED=1727")&&source.includes("CONFIDENCE_CUTOFFS=(.5,.6,.7,.8,.9)")&&source.includes("RISK_TARGET=.15"));
 close(model.cpUpper(0,10,.01),1-.01**.1);close(model.cpUpper(10,10,.01),1);close(model.cpUpper(21,257,.01),.1301943460349674);
 assert.throws(()=>model.cpUpper(-1,10,.01),/Invalid/);assert.throws(()=>model.cpUpper(1,0,.01),/Invalid/);
 const cal=model.decodeFixture("calibration"),fit=model.fitThresholds(cal.map(({q,y})=>({q,y})));
 assert.equal(fit.thresholds.risk_calibration_control,.8);
 close(fit.thresholds.coverage_25,.918834121995639);close(fit.thresholds.coverage_50,.8006420108942433);close(fit.thresholds.coverage_75,.6695800319024034);
 assert.deepEqual(fit.risk_family.map(c=>[c.accepted,c.errors,c.qualifies]),[[512,102,false],[448,77,false],[356,45,false],[257,21,true],[145,4,true]]);
 assert.equal(model.fitThresholds([{q:.5,y:0}]).thresholds.risk_calibration_control,null);
 const toy=[{q:.8,p:.7,y:1,group:0},{q:.2,p:.4,y:1,group:1}];
 const none=model.selectiveMetrics(toy,model.acceptance(toy.map(r=>r.q),null));assert.equal(none.observed_accepted_risk,null);assert.equal(none.known_expected_accepted_risk,null);close(none.known_expected_selective_loss,.15);
 const m2=model.selectiveMetrics(toy,[true,false]);close(m2.known_expected_accepted_risk,.3);close(m2.observed_accepted_risk,0);close(m2.known_expected_selective_loss,.225);
 const test=model.decodeFixture("concept_ranking_shift"),testMutated=test.map(r=>({...r,y:1-r.y,p:1-r.p}));
 assert.deepEqual(model.acceptance(test.map(r=>r.q),.8),model.acceptance(testMutated.map(r=>r.q),.8));
 assert.deepEqual(model.fitThresholds(cal.map(r=>({...r,p:1-r.p}))),fit);
 const results=parityRows();assert.equal(results.length,3);assert(results.every(r=>JSON.stringify(r.fit)===JSON.stringify(fit)));
 for(const [i,r] of results.entries()){
  for(const p of model.POLICIES){const x=r.policies[p.value];assert.equal(x.confidence.overall.accepted,x.oracle_matched_count.overall.accepted);assert(Math.abs(x.confidence.overall.expected_loss_identity_error)<1e-12);}
  const s=r.policies.risk_calibration_control.confidence.overall;
  assert.equal(s.accepted,[507,653,507][i]);
  close(s.known_expected_accepted_risk,[.0919712570619071,.07223767089445014,.4018805890653921][i]);
  close(s.observed_accepted_risk,[.09467455621301775,.08269525267993874,.40631163708086787][i]);
  const text=model.selectiveWitnessText(r,"coverage_75");assert.equal(text,model.selectiveWitnessText(r,"coverage_75"));assert(!text.includes('"forecast"')&&!text.includes('"y":'));
 }
 assert.throws(()=>model.evaluateSelective("constructor"),/Unknown/);
 console.log("Exact CP, calibration-only cutoffs, shared fixture, three regimes/four policies, known vs observed errors, subgroup/oracle identities and deterministic aggregate export passed.");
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
  const profile = fs.mkdtempSync(path.join(os.tmpdir(),"quantai-selective-v20-"));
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
    await call("Page.navigate",{url:origin+base+"method/#selective-witness"});
    const block='document.querySelector("#selective-witness")';
    await until(()=>evaluate(block+'?.innerText.includes("507 of 1024 accepted") && document.body.innerText.toLowerCase().includes("published evidence version")'),"hydrated selective witness");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    assert(await evaluate('window.innerWidth <= 400'));
    assert(await evaluate(block+'.innerText.includes("13.0194%") && '+block+'.innerText.includes("9.1971%")'));
    await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
    await evaluate(block+'.querySelector("select").focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
    await until(()=>evaluate(block+'.querySelector("select").value==="concept_ranking_shift" && '+block+'.innerText.includes("40.1881%")'),"keyboard concept shift");
    assert(await evaluate(block+'.innerText.includes("507 of 1024 accepted") && '+block+'.innerText.includes("40.6312%")'));
    await evaluate(block+'.querySelectorAll("select")[1].focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
    await until(()=>evaluate(block+'.querySelectorAll("select")[1].value==="coverage_75" && '+block+'.innerText.includes("755 of 1024 accepted")'),"keyboard fixed policy");
    await evaluate(block+'.querySelector("summary").focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",text:" ",windowsVirtualKeyCode:32});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
    await until(()=>evaluate(block+'.querySelector("details").open && '+block+'.innerText.includes("infeasible diagnostic comparator")'),"oracle diagnostic disclosure");
    const downloadDir=path.join(profile,"downloads");fs.mkdirSync(downloadDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download selective")).click()');
    const download=path.join(downloadDir,"quantai-synthetic-selective-witness.json");
    await until(()=>fs.existsSync(download),"offline aggregate download");
    const first=fs.readFileSync(download,"utf8"),expected=model.selectiveWitnessText(model.evaluateSelective("concept_ranking_shift"),"coverage_75");
    function compare(a,b){
      if(typeof a==="number"&&typeof b==="number"){assert(Math.abs(a-b)<=1e-11*Math.max(Math.abs(a),Math.abs(b),1));return;}
      if(a&&b&&typeof a==="object"&&typeof b==="object"){assert.deepEqual(Object.keys(a),Object.keys(b));for(const k of Object.keys(a))compare(a[k],b[k]);return;}
      assert.equal(a,b);
    }
    compare(JSON.parse(first),JSON.parse(expected));
    fs.renameSync(download,path.join(downloadDir,"first-selective.json"));
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download selective")).click()');
    await until(()=>fs.existsSync(download),"repeat offline download");
    assert.equal(fs.readFileSync(download,"utf8"),first);
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Reset selective")).click()');
    await until(()=>evaluate(block+'.querySelector("select").value==="stationary" && '+block+'.querySelectorAll("select")[1].value==="risk_calibration_control"'),"reset");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    assert(await evaluate('document.querySelector("#anytime-witness")!==null'));
    console.log("Offline mobile concept shift and fixed policy keyboard, observed/known risk, oracle limits, repeated exact same-browser aggregate export and reset passed.");
    await call("Browser.close").catch(()=>{});
  } finally {
    if(ws) ws.close();
    if(child && child.exitCode===null) child.kill();
    server.close();
    // The profile is newly created and checked to be inside the system temp directory.
    await pause(500);
    if(path.resolve(profile).startsWith(path.resolve(os.tmpdir())+path.sep+"quantai-selective-v20-")) {
      try { fs.rmSync(profile,{recursive:true,force:true,maxRetries:2,retryDelay:200}); } catch {}
    }
  }
}
if(process.argv.includes("--parity"))process.stdout.write(JSON.stringify(parityRows()));else {contract();if(process.argv.includes("--browser"))browserSmoke().catch(e=>{console.error(e);process.exitCode=1;});}
