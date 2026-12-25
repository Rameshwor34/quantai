// M831-M836: analytic two-asset certificate, exact panel source and parity.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const ts=require("typescript"),Module=require("node:module"),{execFileSync}=require("node:child_process");
const {webcrypto}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),rootRepo=path.resolve(web,"../.."),cache=new Map();
function load(name){if(cache.has(name))return cache.get(name);const file=path.join(web,"src","lib",name+".ts"),js=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(js,file);cache.set(name,m.exports);return m.exports;}
const model=load("twoAssetCovarianceWitness"),recipe=load("executionRecipe");
const index=JSON.parse(fs.readFileSync(path.join(web,"public","data","index.json"),"utf8"));
const close=(a,b,tol=1e-12)=>assert(Math.abs(a-b)<=tol,a+" != "+b);
function parityRows(){
 const rows=[];
 for(const expected of index.risk.sets){
  const panel=JSON.parse(fs.readFileSync(path.join(web,"public","data","returns",expected.id+".json"),"utf8"));
  for(let i=0;i<expected.assets.length;i++)for(let j=i+1;j<expected.assets.length;j++)for(const bound of model.BOUNDS){rows.push(model.evaluateTwoAssetCovariance(panel,expected,expected.assets[i],expected.assets[j],bound.value));}
 }
 return rows;
}
async function contract(){
 assert.equal(model.COV_REVISION,"421b261aa935204d34f65821219171085def2ae9");
 const source=execFileSync("git",["show",model.COV_REVISION+":src/quantai/portfolio/covariance_stability.py"],{cwd:rootRepo,encoding:"utf8",windowsHide:true});
 assert(source.includes("supporting-plane lower bound")&&source.includes("eigenfloor_fraction_of_mean_eigenvalue"));
 const diagonal={aa:1,ab:0,bb:4};
 let c=model.certifiedTwoAsset(diagonal,"long_only");close(c.weights[0],.8);close(c.variance,.8);close(c.supporting_plane_lower_bound,.8);
 c=model.certifiedTwoAsset(diagonal,"bounded");close(c.weights[0],.7);close(c.variance,.85);close(c.supporting_plane_lower_bound,.85);
 const singular={aa:1,ab:1,bb:1},zero={aa:0,ab:0,bb:0};
 assert.equal(model.covarianceDiagnostics(singular).condition_number,null);assert.equal(model.covarianceDiagnostics(singular).numerical_rank,1);close(model.covarianceDiagnostics(singular).effective_rank_entropy,1);
 assert.equal(model.covarianceDiagnostics(zero).effective_rank_entropy,null);close(model.certifiedTwoAsset(zero,"bounded").variance,0);
 assert.throws(()=>model.certifiedTwoAsset({aa:1,ab:2,bb:1},"long_only"),/non-PSD/);
 const floor=model.covarianceEstimates(singular).eigenfloor;close(model.covarianceDiagnostics(floor).min_eigenvalue,.01);
 assert.equal(model.varianceAttribution({aa:1,ab:0,bb:1},[.5,.5]).spectral_groups[0].multiplicity,2);
 assert.equal(model.varianceAttribution({aa:1,ab:-.9,bb:1},[.9,.1]).negative_asset_contribution_count,1);
 assert.throws(()=>model.sampleCovariance([1,2],[1,NaN]),/Finite aligned/);
 for(const expected of index.risk.sets){
  const bytes=fs.readFileSync(path.join(web,"public","data","returns",expected.id+".json")),panel=await recipe.verifyPanelBytes(bytes,expected.id);
  const [a,b]=expected.assets,r=model.evaluateTwoAssetCovariance(panel,expected,a,b,"bounded");
  assert(r.source.train_end<r.source.heldout_start);
  const mutated=structuredClone(panel);mutated.returns[a]=mutated.returns[a].map((v,i)=>i>=mutated.dates.length-30?v+.5*(i%2):v);
  const altered=model.evaluateTwoAssetCovariance(mutated,expected,a,b,"bounded");
  for(const e of model.ESTIMATORS){assert.deepEqual(r.estimates[e.value].covariance,altered.estimates[e.value].covariance);assert.deepEqual(r.estimates[e.value].certificate,altered.estimates[e.value].certificate);}
  assert.throws(()=>model.evaluateTwoAssetCovariance(panel,expected,a,a,"bounded"),/distinct/);
  const text=model.covarianceWitnessText(r,"sample_ddof1");assert.equal(text,model.covarianceWitnessText(r,"sample_ddof1"));assert(!text.includes('"returns"'));
 }
 const rows=parityRows();assert.equal(rows.length,236);let count=0;
 for(const row of rows)for(const v of Object.values(row.estimates)){count++;assert(v.certificate.scaled_gap<=1e-7);assert(v.certificate.max_weight_residual<=1e-8);assert(v.attribution.asset_reconciliation_error<1e-10);assert(v.attribution.spectral_reconciliation_error<1e-10);assert(v.heldout.scalar_matrix_residual<1e-12);}
 assert.equal(count,708);
 console.log("All 118 asset pairs × two bounds × three estimators (708 certificates), analytic singular/zero/repeated/nonPSD and held-out mutation invariance passed.");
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
  const profile = fs.mkdtempSync(path.join(os.tmpdir(),"quantai-covariance-v21-"));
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
    await call("Page.navigate",{url:origin+base+"risk/#two-asset-covariance-workbench"});
    const block='document.querySelector("#two-asset-covariance-workbench")';
    await until(()=>evaluate(block+'?.innerText.includes("Verified Technology and Health Care")'),"verified default pair");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    assert(await evaluate('window.innerWidth <= 400'));
    assert(await evaluate(block+'.innerText.includes("certified numerical optimum") && '+block+'.innerText.includes("Held-out identity residual")'));
    await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
    await evaluate(block+'.querySelector("select").focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
    await until(()=>evaluate(block+'.querySelector("select").value==="Utilities" && '+block+'.innerText.includes("Verified Utilities and Health Care")'),"keyboard asset selection");
    await evaluate(block+'.querySelectorAll("select")[2].focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"Home",code:"Home",windowsVirtualKeyCode:36});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"Home",code:"Home",windowsVirtualKeyCode:36});
    await until(()=>evaluate(block+'.querySelectorAll("select")[2].value==="long_only"'),"keyboard bounds");
    await evaluate(block+'.querySelectorAll("select")[3].focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
    await until(()=>evaluate(block+'.querySelectorAll("select")[3].value==="eigenfloor"'),"keyboard estimator");
    assert(await evaluate(block+'.innerText.includes("Spectral residual") || '+block+'.innerText.includes("spectral residual")'));
    const downloadDir=path.join(profile,"downloads");fs.mkdirSync(downloadDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download covariance")).click()');
    const download=path.join(downloadDir,"quantai-two-asset-covariance-witness.json");
    await until(()=>fs.existsSync(download),"offline aggregate download");
    const expected=index.risk.sets.find(s=>s.id==="equity_sectors"),panel=JSON.parse(fs.readFileSync(path.join(web,"public","data","returns",expected.id+".json"),"utf8"));
    const first=fs.readFileSync(download,"utf8"),reference=model.covarianceWitnessText(model.evaluateTwoAssetCovariance(panel,expected,"Utilities","Health Care","long_only"),"eigenfloor");
    function compare(a,b){
      if(typeof a==="number"&&typeof b==="number"){assert(Math.abs(a-b)<=1e-10*Math.max(Math.abs(a),Math.abs(b),1));return;}
      if(a&&b&&typeof a==="object"&&typeof b==="object"){assert.deepEqual(Object.keys(a),Object.keys(b));for(const k of Object.keys(a))compare(a[k],b[k]);return;}
      assert.equal(a,b);
    }
    compare(JSON.parse(first),JSON.parse(reference));
    fs.renameSync(download,path.join(downloadDir,"first-covariance.json"));
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download covariance")).click()');
    await until(()=>fs.existsSync(download),"repeat same-browser download");assert.equal(fs.readFileSync(download,"utf8"),first);
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Reset covariance")).click()');
    await until(()=>evaluate(block+'.querySelector("select").value==="Technology" && '+block+'.querySelectorAll("select")[2].value==="bounded"'),"reset");
    await call("Network.emulateNetworkConditions",{offline:false,latency:0,downloadThroughput:-1,uploadThroughput:-1});
    await call("Network.setCacheDisabled",{cacheDisabled:true});corruptPanel=true;await call("Page.reload",{ignoreCache:true});
    await until(()=>evaluate(block+'?.innerText.includes("SHA-256 mismatch")'),"same-length corrupted panel refused");
    assert(await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download covariance")).disabled'));
    assert(await evaluate('!'+block+'.innerText.includes("Selected covariance matrix")'));
    corruptPanel=false;await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent==="Retry").click()');
    await until(()=>evaluate(block+'?.innerText.includes("Verified Technology and Health Care")'),"valid retry");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    console.log("Mobile offline verified covariance pair, keyboard bounds/estimator, native certificate/attribution, repeated exact download, corrupt source refusal and retry passed.");
    await call("Browser.close").catch(()=>{});
  } finally {
    if(ws) ws.close();
    if(child && child.exitCode===null) child.kill();
    server.close();
    // The profile is newly created and checked to be inside the system temp directory.
    await pause(500);
    if(path.resolve(profile).startsWith(path.resolve(os.tmpdir())+path.sep+"quantai-covariance-v21-")) {
      try { fs.rmSync(profile,{recursive:true,force:true,maxRetries:2,retryDelay:200}); } catch {}
    }
  }
}
if(process.argv.includes("--parity"))process.stdout.write(JSON.stringify(parityRows()));else contract().then(()=>process.argv.includes("--browser")?browserSmoke():undefined).catch(e=>{console.error(e);process.exitCode=1;});
