// M751-M756: exact finite synthetic prefix and predictable monitoring arithmetic.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const ts=require("typescript"),Module=require("node:module"),{execFileSync}=require("node:child_process");
const web=path.resolve(__dirname,".."),rootRepo=path.resolve(web,"../.."),cache=new Map();
function load(name){if(cache.has(name))return cache.get(name);const file=path.join(web,"src","lib",name+".ts"),js=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(js,file);cache.set(name,m.exports);return m.exports;}
const model=load("anytimeWitness");
const close=(a,b)=>assert(Math.abs(a-b)<1e-12,a+" != "+b);
function parityRows(){return model.REGIMES.map(r=>({regime:r.value,...model.prefixWitness(r.value,400)}));}
function contract(){
 assert.equal(model.ANYTIME_REVISION,"5bc6aad0c30eabfcf41c934a78f47fdb72b794a7");
 const source=execFileSync("git",["show",model.ANYTIME_REVISION+":src/quantai/validate/anytime_monitoring.py"],{cwd:rootRepo,encoding:"utf8",windowsHide:true});
 assert(source.includes("BASE_SEED=1647")&&source.includes("BET_GRID=(.05,.10,.20,.40)")&&source.includes("ADAPTIVE_CAP=.5"));
 close(model.exactBinomialTail(4,3),5/16);close(model.exactBinomialTail(4,4),1/16);close(model.exactBinomialTail(4,0),1);
 const hand=model.monitorPrefix([1,1,-1]);close(hand.rows[1].adaptive_bet,0);close(hand.rows[2].adaptive_bet,.5);close(hand.rows[3].adaptive_bet,.5);
 close(hand.rows[3].adaptive_log_e,Math.log(.75));
 close(hand.rows[1].mixture_log_e,Math.log((1.05+1.10+1.20+1.40)/4));
 assert.equal(hand.summary.last_scheduled_look,null);
 assert.equal(model.monitorPrefix([]).summary.mixture_anytime_p,1);
 for(const bad of [[0],[1.1],[Infinity],Array(401).fill(1)])assert.throws(()=>model.monitorPrefix(bad),/bounded prefix/);
 const expected={
  iid_null:[null,125,null,null,null],
  iid_alt55:[400,75,175,151,171],
  iid_alt60:[400,75,125,103,107],
  conditional_null:[null,null,null,null,null],
  markov_marginal_null_violation:[400,50,50,48,47]};
 for(const r of parityRows()){
  assert.equal(r.rows.length,401);
  assert.deepEqual(Object.values(r.summary.first_crossing),expected[r.regime.value]);
  assert.equal(r.rows.filter(x=>x.scheduled_look_p!==null).length,16);
  for(let i=1;i<r.rows.length;i++){assert(r.rows[i].mixture_anytime_p<=r.rows[i-1].mixture_anytime_p);assert(r.rows[i].adaptive_anytime_p<=r.rows[i-1].adaptive_anytime_p);}
  const partial=model.prefixWitness(r.regime.value,126);
  assert.deepEqual(partial.rows,r.rows.slice(0,127));assert.equal(partial.summary.terminal_binomial_p,null);assert.equal(partial.summary.last_scheduled_look,125);
  const mutated=r.rows.slice(1).map(x=>x.last_sign);for(let i=126;i<mutated.length;i++)mutated[i]*=-1;
  assert.deepEqual(model.monitorPrefix(mutated).rows.slice(0,127),partial.rows);
  const exportText=model.anytimeWitnessText(partial);
  assert.equal(exportText,model.anytimeWitnessText(partial));assert(!exportText.includes("last_sign")&&!exportText.includes("rows"));
 }
 for(const p of [-1,401,1.5,NaN])assert.throws(()=>model.prefixWitness("iid_null",p),/prefix/);
 assert.throws(()=>model.prefixWitness("constructor",0),/Unknown/);
 console.log("Five fixed replicate-zero paths, exact tail/mixture/adaptive hand math, prefix invariance, monotone p, scheduled crossing parity and deterministic aggregate export passed.");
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
  const profile = fs.mkdtempSync(path.join(os.tmpdir(),"quantai-anytime-v19-"));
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
    await call("Page.navigate",{url:origin+base+"method/#anytime-witness"});
    const block='document.querySelector("#anytime-witness")';
    await until(()=>evaluate(block+'?.innerText.includes("Revealed 100 of 400") && document.body.innerText.toLowerCase().includes("published evidence version")'),"hydrated anytime witness");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    assert(await evaluate('window.innerWidth <= 400'));
    assert(await evaluate(block+'.innerText.includes("Terminal test unavailable until 400")'));
    await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
    await evaluate(block+'.querySelector("select").focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
    await until(()=>evaluate(block+'.querySelector("select").value==="markov_marginal_null_violation" && '+block+'.innerText.includes("Marginal zero alone is insufficient")'),"keyboard invalid conditional-null regime");
    await evaluate(block+'.querySelector("input[type=range]").focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"Home",code:"Home",windowsVirtualKeyCode:36});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"Home",code:"Home",windowsVirtualKeyCode:36});
    await until(()=>evaluate(block+'.innerText.includes("Revealed 0 of 400")'),"keyboard prefix reset");
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"ArrowRight",code:"ArrowRight",windowsVirtualKeyCode:39});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"ArrowRight",code:"ArrowRight",windowsVirtualKeyCode:39});
    await until(()=>evaluate(block+'.innerText.includes("Revealed 1 of 400") && '+block+'.innerText.includes("Last scheduled look unavailable")'),"unscheduled prefix");
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Advance to next")).click()');
    await until(()=>evaluate(block+'.innerText.includes("Revealed 25 of 400") && '+block+'.innerText.includes("Last scheduled look 25")'),"planned look advance");
    assert(await evaluate(block+'.querySelector("svg[role=img]")!==null'));
    const downloadDir=path.join(profile,"downloads");fs.mkdirSync(downloadDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download prefix")).click()');
    const download=path.join(downloadDir,"quantai-synthetic-anytime-prefix.json");
    await until(()=>fs.existsSync(download),"offline prefix JSON");
    const first=fs.readFileSync(download,"utf8"),expected=model.anytimeWitnessText(model.prefixWitness("markov_marginal_null_violation",25));
    function compare(a,b){
      if(typeof a==="number"&&typeof b==="number"){assert(Math.abs(a-b)<=1e-11*Math.max(Math.abs(a),Math.abs(b),1e-12));return;}
      if(a&&b&&typeof a==="object"&&typeof b==="object"){assert.deepEqual(Object.keys(a),Object.keys(b));for(const k of Object.keys(a))compare(a[k],b[k]);return;}
      assert.equal(a,b);
    }
    compare(JSON.parse(first),JSON.parse(expected));
    // Deterministic within the same browser; cross-runtime log/exp last-bit rounding is not bit-identical.
    fs.renameSync(download,path.join(downloadDir,"first-prefix.json"));
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download prefix")).click()');
    await until(()=>fs.existsSync(download),"repeat prefix JSON");
    assert.equal(fs.readFileSync(download,"utf8"),first);
    await evaluate(block+'.querySelector("input[type=range]").focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
    await until(()=>evaluate(block+'.innerText.includes("Revealed 400 of 400") && '+block+'.innerText.includes("Terminal test available at 400")'),"terminal-only look");
    assert(await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Advance to next")).disabled'));
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Reset anytime")).click()');
    await until(()=>evaluate(block+'.innerText.includes("Revealed 100 of 400") && '+block+'.querySelector("select").value==="iid_null"'),"offline reset");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    assert(await evaluate('document.querySelector("#methodology-evidence")!==null'));
    console.log("Offline mobile keyboard regime/prefix, conditional-null violation, unscheduled/terminal look gating, ordinal chart, exact prefix download and reset passed.");
    await call("Browser.close").catch(()=>{});
  } finally {
    if(ws) ws.close();
    if(child && child.exitCode===null) child.kill();
    server.close();
    // The profile is newly created and checked to be inside the system temp directory.
    await pause(500);
    if(path.resolve(profile).startsWith(path.resolve(os.tmpdir())+path.sep+"quantai-anytime-v19-")) {
      try { fs.rmSync(profile,{recursive:true,force:true,maxRetries:2,retryDelay:200}); } catch {}
    }
  }
}
if(process.argv.includes("--parity"))process.stdout.write(JSON.stringify(parityRows()));else {contract();if(process.argv.includes("--browser"))browserSmoke().catch(e=>{console.error(e);process.exitCode=1;});}
