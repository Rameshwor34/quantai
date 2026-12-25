// M831-M836: analytic two-asset certificate, exact panel source and parity.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const ts=require("typescript"),Module=require("node:module"),{execFileSync}=require("node:child_process");
const {webcrypto}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),rootRepo=path.resolve(web,"../.."),cache=new Map();
function load(name){if(cache.has(name))return cache.get(name);const file=path.join(web,"src","lib",name+".ts"),js=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(js,file);cache.set(name,m.exports);return m.exports;}
const model=load("tvTailWitness"),recipe=load("executionRecipe");
const index=JSON.parse(fs.readFileSync(path.join(web,"public","data","index.json"),"utf8"));
async function main(){
 assert.equal(model.TV_REVISION,"f6e470cb90f73ebb40be9904e78c19390bcf71e2");
 assert(execFileSync("git",["show",model.TV_REVISION+":src/quantai/portfolio/tv_tail_ambiguity.py"],{cwd:rootRepo,encoding:"utf8"}).includes("no unobserved loss extrapolation"));
 const oracle=model.tvOracle();assert(Math.abs(oracle.signed_es_bounds[1]-8.4)<1e-12);
 assert.deepEqual(model.transferMass([0,2,10],[5,4,1],2,true).q,[3,4,3]);
 assert.deepEqual(model.transferMass([0,2,10],[5,4,1],2,false).q,[7,3,0]);
 assert.deepEqual(model.tvBounds([2,2],[3,7],5,95).signed_es_bounds,[2,2]);
 assert.equal(model.tvBounds([-3,-1,-1,4],[50,40,10,0],5,95).signed_es_bounds[1],4);
 assert.throws(()=>model.transferMass([0,1],[1,1],-1,true),/Invalid/);
 const rows=[];let violations=0;
 for(const expected of index.risk.sets){
  const panel=await recipe.verifyPanelBytes(fs.readFileSync(path.join(web,"public","data","returns",expected.id+".json")),expected.id);
  for(const block of [0,1,2,3]){
   const r=model.evaluateTvWitness(panel,expected,block);violations+=r.heldout_loss_above_training_max_count;
   for(const phase of [r.training,r.heldout_hindsight]){
    const b=phase.bounds;assert.equal(b.length,3);assert.equal(b[0].nominal_es,b[0].signed_es_bounds[0]);assert.equal(b[0].nominal_es,b[0].signed_es_bounds[1]);
    assert(b[0].signed_es_bounds[0]>=b[1].signed_es_bounds[0]&&b[1].signed_es_bounds[0]>=b[2].signed_es_bounds[0]);assert(b[0].signed_es_bounds[1]<=b[1].signed_es_bounds[1]&&b[1].signed_es_bounds[1]<=b[2].signed_es_bounds[1]);
    assert(b[2].saturated);assert(Math.abs(b[2].signed_es_bounds[1]-phase.support_max)<1e-12);
    for(const x of b)assert(x.formula_error<1e-12&&x.upper_certificate.cdf_certificate_max_error===0&&x.lower_certificate.cdf_certificate_max_error===0);
   }
   const altered=structuredClone(panel);for(const asset of expected.assets)for(let i=panel.n_obs-120+block*30;i<panel.n_obs-90+block*30;i++)altered.returns[asset][i]=-.5;
   const changed=model.evaluateTvWitness(altered,expected,block);
   assert.deepEqual(changed.training,r.training);assert.equal(changed.heldout_loss_above_training_max_count,30);
   const text=model.tvWitnessText(r,"training",1);assert.equal(text,model.tvWitnessText(r,"training",1));assert(!text.includes('"losses"')&&!text.includes('"q"'));
   rows.push(r);
  }
 }
 assert.equal(rows.length,12);assert(violations>0);
 if(process.argv.includes("--parity"))console.log(JSON.stringify({rows,oracle,violations}));else console.log("72 TV bounds, exact CDF, saturation, ties, zero-mass support, mutation isolation and "+violations+" real synthetic heldout violations passed.");
}
async function browserSmoke() {
  const http = require("node:http");
  const os = require("node:os");
  const {spawn} = require("node:child_process");
  const root = path.resolve(web,"out");
  const base = "/quantai/app/";
  const chrome = process.env.QUANTAI_CHROME_PATH || "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
  const profile = fs.mkdtempSync(path.join(os.tmpdir(),"quantai-tv-v26-"));
  const types = {".html":"text/html",".js":"application/javascript",".css":"text/css",".json":"application/json",".svg":"image/svg+xml",".woff2":"font/woff2"};
  let corrupt=true;
  const server = http.createServer((request,response)=>{
    const url = new URL(request.url,"http://localhost");
    if (!url.pathname.startsWith(base)) {response.writeHead(404); return response.end();}
    let target = path.resolve(root,decodeURIComponent(url.pathname.slice(base.length)));
    if (target!==root && !target.startsWith(root+path.sep)) {response.writeHead(403); return response.end();}
    if (fs.existsSync(target) && fs.statSync(target).isDirectory()) target=path.join(target,"index.html");
    if (!fs.existsSync(target)) {response.writeHead(404); return response.end();}
    response.setHeader("Content-Type",types[path.extname(target)] || "application/octet-stream");
    if(corrupt && url.pathname.includes("/data/returns/")) { const bytes=fs.readFileSync(target);bytes[0]^=1;return response.end(bytes); }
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
    await call("Page.navigate",{url:origin+base+"risk/#tv-tail-witness"});
    const block='document.querySelector("#tv-tail-witness")';
    await until(()=>evaluate(block+'?.innerText.includes("SHA-256 mismatch")'),"corrupted panel rejection");
    assert(await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download")).disabled'));
    corrupt=false;
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.toLowerCase().includes("retry")).click()');
    await until(()=>evaluate(block+'?.innerText.includes("Nominal VaR")'),"verified panel retry");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    assert(await evaluate('window.innerWidth <= 400'));
    assert(await evaluate(block+'.innerText.includes("No extrapolation beyond loss 10.")'));
    const panelId=await evaluate('('+JSON.stringify(index.risk.sets.map(x=>x.id))+').find(id=>'+block+'.innerText.includes("Verified "+id+":"))');
    const set=index.risk.sets.find(p=>p.id===panelId);assert(set);
    const panel=JSON.parse(fs.readFileSync(path.join(web,"public","data","returns",set.id+".json"),"utf8"));
    await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
    for(let j=0;j<3;j++){
      await evaluate(block+'.querySelectorAll("select")['+j+'].focus()');
      await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
      await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
    }
    await until(()=>evaluate(block+'.querySelectorAll("select")[0].value==="3" && '+block+'.querySelectorAll("select")[1].value==="heldout_hindsight" && '+block+'.querySelectorAll("select")[2].value==="2"'),"keyboard controls");
    const downloadDir=path.join(profile,"downloads");fs.mkdirSync(downloadDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
    const download=path.join(downloadDir,"quantai-tv-tail-witness.json");
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download TV")).click()');
    await until(()=>fs.existsSync(download),"offline aggregate download");
    const first=fs.readFileSync(download,"utf8"),expectedText=model.tvWitnessText(model.evaluateTvWitness(panel,set,3),"heldout_hindsight",2);
    function compare(a,b){
      if(typeof a==="number"&&typeof b==="number"){assert(Math.abs(a-b)<=1e-11*Math.max(Math.abs(a),Math.abs(b),1));return;}
      if(a&&b&&typeof a==="object"&&typeof b==="object"){assert.deepEqual(Object.keys(a),Object.keys(b));for(const k of Object.keys(a))compare(a[k],b[k]);return;}
      assert.equal(a,b);
    }
    compare(JSON.parse(first),JSON.parse(expectedText));
    fs.renameSync(download,path.join(downloadDir,"first.json"));
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download TV")).click()');
    await until(()=>fs.existsSync(download),"repeat offline download");assert.equal(fs.readFileSync(download,"utf8"),first);
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Reset TV")).click()');
    await until(()=>evaluate(block+'.querySelector("select").value==="0" && '+block+'.querySelectorAll("select")[1].value==="training"'),"reset");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    console.log("Mobile offline keyboard window/period/radius, corrupt-panel retry, exact repeated export, numerical Node parity and reset passed.");
    await call("Browser.close").catch(()=>{});
  } finally {
    if(ws) ws.close();
    if(child && child.exitCode===null) child.kill();
    server.close();
    // The profile is newly created and checked to be inside the system temp directory.
    await pause(500);
    if(path.resolve(profile).startsWith(path.resolve(os.tmpdir())+path.sep+"quantai-tv-v26-")) {
      try { fs.rmSync(profile,{recursive:true,force:true,maxRetries:2,retryDelay:200}); } catch {}
    }
  }
}




main().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1});
