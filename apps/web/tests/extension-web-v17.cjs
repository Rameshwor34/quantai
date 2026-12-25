// M671-M676: exact public panel, path-order arithmetic, invariant and parity contract.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const ts=require("typescript"),Module=require("node:module"),{execFileSync}=require("node:child_process");
const {webcrypto}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),rootRepo=path.resolve(web,"../.."),cache=new Map();
function load(name){if(cache.has(name))return cache.get(name);const file=path.join(web,"src","lib",name+".ts"),js=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(js,file);cache.set(name,m.exports);return m.exports;}
const model=load("returnOrderWitness"),recipe=load("executionRecipe");
const index=JSON.parse(fs.readFileSync(path.join(web,"public","data","index.json"),"utf8"));
const close=(a,b)=>assert(Math.abs(a-b)<1e-12,a+" != "+b);
// Independently computed by Python order_risk_metrics on frictionless equal-weight last 120 rows.
const parity={
 crypto_majors:[.5627287049636372,.5816637883850436,.5816637883850435,.6226831414082732,.9082816736492851,.0762341,.09730528333333333],
 equity_sectors:[1.1037366405959292,.05592092745712551,.05592092745712529,.055920927457125735,.3094263069798713,.013009,.018464687499999997],
 multi_asset:[.9614688872996752,.25855338821071017,.2585533882107103,.25395264056485733,.6238860435986304,.033541100000000004,.04954771666666665]
};
function permutations(values){if(!values.length)return [[]];return values.flatMap((v,i)=>permutations(values.filter((_,j)=>j!==i)).map(t=>[v,...t]));}
async function contract(){
 assert.equal(model.ORDER_SOURCE_REVISION,"8864f559d0917a9b36efa428c5119e7454697f35");
 const source=execFileSync("git",["show",model.ORDER_SOURCE_REVISION+":src/quantai/portfolio/path_order_risk.py"],{cwd:rootRepo,encoding:"utf8",windowsHide:true});
 assert(source.includes("all loss factors placed contiguously")&&source.includes("No claim that the floor is attainable"));
 for(const values of [[.1,-.2,.3,-.1],[0,.2,0],[0,-.1,-.2],[-1,.5,-.1],[0]]) {
  const r=model.evaluateOrderWitness(values);
  const depths=permutations(values).map(p=>model.pathMetrics(p).summary.max_drawdown_depth);
  close(Math.max(...depths),r.bounds.exact_maximum_possible_drawdown);
  assert(Math.min(...depths)>=r.bounds.universal_lower_floor-1e-12);
  close(r.cases.worst_constructive.summary.max_drawdown_depth,r.bounds.exact_maximum_possible_drawdown);
  assert(r.invariants.same_multiset);
 }
 assert(model.evaluateOrderWitness([-1,.5]).cases.original.summary.ruined);
 for(const bad of [[],[-1.1],[Infinity],[NaN],Array(241).fill(0)])assert.throws(()=>model.evaluateOrderWitness(bad),/finite simple returns/);
 for(const expected of index.risk.sets){
  const bytes=fs.readFileSync(path.join(web,"public","data","returns",expected.id+".json"));
  const panel=await recipe.verifyPanelBytes(bytes,expected.id);
  for(const n of model.WINDOWS){const r=model.evaluatePanelOrder(panel,expected,n);assert.equal(r.window,n);assert.equal(r.observations,n);assert(r.invariants.same_multiset);assert.equal(r.invariants.marginal_var_max_residual,0);assert.equal(r.invariants.marginal_es_max_residual,0);assert(r.invariants.terminal_nav_max_residual<1e-12);assert(Math.abs(r.invariants.constructive_error)<1e-12);}
  const r=model.evaluatePanelOrder(panel,expected,120),want=parity[expected.id],a=r.cases.original.summary;
  [a.terminal_nav,a.max_drawdown_depth,r.cases.reverse.summary.max_drawdown_depth,r.cases.rotate_half.summary.max_drawdown_depth,r.bounds.exact_maximum_possible_drawdown,a.signed_one_observation_var,a.signed_one_observation_es].forEach((v,i)=>close(v,want[i]));
  assert.throws(()=>model.evaluatePanelOrder(panel,expected,31),/Unknown bounded/);
  const changed=structuredClone(panel);changed.dates[1]=changed.dates[0];assert.throws(()=>model.evaluatePanelOrder(changed,expected,120),/finite, unique/);
  const text=model.orderWitnessText(r,"reverse");assert.equal(text,model.orderWitnessText(r,"reverse"));assert(!JSON.parse(text).scenarios.original.rows);
 }
 console.log("Three exact panels × four windows; order multiset/terminal/VaR/ES invariants, exhaustive hand bounds incl ruin, Python parity and deterministic aggregate export passed.");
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
  const profile = fs.mkdtempSync(path.join(os.tmpdir(),"quantai-order-v17-"));
  const types = {".html":"text/html",".js":"application/javascript",".css":"text/css",".json":"application/json",".svg":"image/svg+xml",".woff2":"font/woff2"};
  let corruptPanel=false;
  const server = http.createServer((request,response)=>{
    const url = new URL(request.url,"http://localhost");
    if (!url.pathname.startsWith(base)) {response.writeHead(404); return response.end();}
    let target = path.resolve(root,decodeURIComponent(url.pathname.slice(base.length)));
    if (target!==root && !target.startsWith(root+path.sep)) {response.writeHead(403); return response.end();}
    if (fs.existsSync(target) && fs.statSync(target).isDirectory()) target=path.join(target,"index.html");
    if (!fs.existsSync(target)) {response.writeHead(404); return response.end();}
    response.setHeader("Content-Type",types[path.extname(target)] || "application/octet-stream");
    if(corruptPanel&&url.pathname.endsWith("/data/returns/equity_sectors.json")){const bytes=fs.readFileSync(target);bytes[0]^=1;return response.end(bytes);}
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
    await call("Page.navigate",{url:origin+base+"risk/#return-order-workbench"});
    const block='document.querySelector("#return-order-workbench")';
    await until(()=>evaluate(block+'?.innerText.includes("Verified 120 observations")'),"verified default synthetic panel");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    assert(await evaluate('window.innerWidth <= 400'));
    assert(await evaluate(block+'.innerText.includes("30.9426%") && '+block+'.innerText.includes("1.10373664")'));
    await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
    await evaluate(block+'.querySelector("select").focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"Home",code:"Home",windowsVirtualKeyCode:36});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"Home",code:"Home",windowsVirtualKeyCode:36});
    await until(()=>evaluate(block+'.querySelector("select").value==="30" && '+block+'.innerText.includes("Verified 30 observations")'),"keyboard window");
    await evaluate(block+'.querySelectorAll("select")[1].focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"Home",code:"Home",windowsVirtualKeyCode:36});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"Home",code:"Home",windowsVirtualKeyCode:36});
    await until(()=>evaluate(block+'.querySelectorAll("select")[1].value==="reverse"'),"keyboard alternate order");
    assert(await evaluate(block+'.innerText.includes("Multiset exact: yes") && '+block+'.innerText.includes("observation ordinals")'));
    assert(await evaluate(block+'.querySelectorAll("[role=img]").length>=2'));
    const downloadDir=path.join(profile,"downloads");fs.mkdirSync(downloadDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download return-order")).click()');
    const download=path.join(downloadDir,"quantai-synthetic-return-order-witness.json");
    await until(()=>fs.existsSync(download),"offline aggregate download");
    const expected=index.risk.sets.find(s=>s.id==="equity_sectors"),panel=JSON.parse(fs.readFileSync(path.join(web,"public","data","returns",expected.id+".json"),"utf8"));
    assert.equal(fs.readFileSync(download,"utf8"),model.orderWitnessText(model.evaluatePanelOrder(panel,expected,30),"reverse"));
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Reset return-order")).click()');
    await until(()=>evaluate(block+'.innerText.includes("Verified 120 observations") && '+block+'.querySelectorAll("select")[1].value==="worst_constructive"'),"offline reset");
    await call("Network.emulateNetworkConditions",{offline:false,latency:0,downloadThroughput:-1,uploadThroughput:-1});
    await call("Network.setCacheDisabled",{cacheDisabled:true});
    corruptPanel=true;await call("Page.reload",{ignoreCache:true});
    await until(()=>evaluate(block+'?.innerText.includes("SHA-256 mismatch")'),"same-length corrupt panel refused");
    assert(await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download return-order")).disabled'));
    assert(await evaluate('!'+block+'.innerText.includes("Multiset exact")'));
    corruptPanel=false;
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent==="Retry").click()');
    await until(()=>evaluate(block+'?.innerText.includes("Verified 120 observations")'),"valid source retry");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    console.log("Mobile offline verified panel, keyboard window/order, ordinal charts and exact aggregate download, same-length corrupt source refusal and retry passed.");
    await call("Browser.close").catch(()=>{});
  } finally {
    if(ws) ws.close();
    if(child && child.exitCode===null) child.kill();
    server.close();
    // The profile is newly created and checked to be inside the system temp directory.
    await pause(500);
    if(path.resolve(profile).startsWith(path.resolve(os.tmpdir())+path.sep+"quantai-order-v17-")) {
      try { fs.rmSync(profile,{recursive:true,force:true,maxRetries:2,retryDelay:200}); } catch {}
    }
  }
}
contract().then(()=>process.argv.includes("--browser")?browserSmoke():undefined).catch(e=>{console.error(e);process.exitCode=1;});
