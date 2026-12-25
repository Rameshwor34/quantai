// M831-M836: analytic two-asset certificate, exact panel source and parity.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const ts=require("typescript"),Module=require("node:module"),{execFileSync}=require("node:child_process");
const {webcrypto}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),rootRepo=path.resolve(web,"../.."),cache=new Map();
function load(name){if(cache.has(name))return cache.get(name);const file=path.join(web,"src","lib",name+".ts"),js=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(js,file);cache.set(name,m.exports);return m.exports;}
const model=load("nestedTailWitness"),recipe=load("executionRecipe");
const index=JSON.parse(fs.readFileSync(path.join(web,"public","data","index.json"),"utf8"));
async function main(){
 assert.equal(model.NESTED_REVISION,"be7c159c4d64bb52eb2befd80932388e894fac15");
 assert(execFileSync("git",["show",model.NESTED_REVISION+":src/quantai/portfolio/nested_tail_risk.py"],{cwd:rootRepo,encoding:"utf8"}).includes("no general nested/static ordering claim"));
 const oracle=model.nestedOracle();assert(oracle.statewise_a_no_riskier&&oracle.static_reversal&&oracle.nested_respects);
 assert.equal(oracle.a.static_terminal_es,10);assert.equal(oracle.b.static_terminal_es,6);assert.equal(oracle.b.nested_root_es,11);
 const f=model.weightedTail([0,2,10,100],[5,4,1,0],80);assert.equal(f.signed_var,2);assert.equal(f.signed_es,6);assert.equal(f.zero_probability_atoms,1);
 const boundary=model.weightedTail([0,1,2,3,4],[1,1,1,1,1],80);assert.equal(boundary.signed_var,3);assert(boundary.exact_cdf_boundary);
 assert.throws(()=>model.weightedTail([1,2],[1,-1],90),/Invalid/);
 assert.equal(model.scenarioRisk([0,1],["lower_first","lower_first"],80,"equal").status,"unsupported_empty_branch");
 const a=model.pairedLosses([-.1,.5,.2,-.2],0),b=model.pairedLosses([-.1,-1,.2,-.2],0);
 assert.deepEqual(a.states,b.states);assert.equal(b.losses[0],1);assert.throws(()=>model.pairedLosses([0,1,2],0),/Invalid/);
 const rows=[];
 for(const expected of index.risk.sets){
  const panel=await recipe.verifyPanelBytes(fs.readFileSync(path.join(web,"public","data","returns",expected.id+".json")),expected.id);
  for(const rule of model.RULES)for(const alpha of [80,90]){
   const r=model.evaluateNestedWitness(panel,expected,rule,alpha);
   assert.equal(r.modes.length,3);assert.equal(r.settings.n_nonoverlapping_pairs,60);
   const first=r.modes[0].risk;for(const m of r.modes){assert(m.risk);assert.equal(m.risk.terminal_probability_sum,1);assert(m.risk.nested_root_es>=m.risk.root_expected_conditional_es-1e-10);assert.deepEqual(m.risk.branches.map(b=>b.conditional_signed_es),first.branches.map(b=>b.conditional_signed_es));}
   const altered=structuredClone(panel);for(const asset of expected.assets)for(let i=panel.n_obs-119;i<panel.n_obs;i+=2)altered.returns[asset][i]=.4;
   const changed=model.evaluateNestedWitness(altered,expected,rule,alpha);assert.equal(changed.settings.state_threshold,r.settings.state_threshold);assert.deepEqual(changed.modes[0].risk.branches.map(b=>[b.state,b.n_terminal_atoms]),first.branches.map(b=>[b.state,b.n_terminal_atoms]));
   const text=model.nestedWitnessText(r,"empirical");assert.equal(text,model.nestedWitnessText(r,"empirical"));assert(!text.includes('"losses"'));
   rows.push(r);
  }
 }
 assert.equal(rows.length,12);
 if(process.argv.includes("--parity"))console.log(JSON.stringify({rows,oracle}));else console.log("36 tree modes, exact mass boundary, zero mass, empty branch, reversal and state causality passed.");
}
async function browserSmoke() {
  const http = require("node:http");
  const os = require("node:os");
  const {spawn} = require("node:child_process");
  const root = path.resolve(web,"out");
  const base = "/quantai/app/";
  const chrome = process.env.QUANTAI_CHROME_PATH || "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
  const profile = fs.mkdtempSync(path.join(os.tmpdir(),"quantai-nested-v25-"));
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
    await call("Page.navigate",{url:origin+base+"risk/#nested-tail-witness"});
    const block='document.querySelector("#nested-tail-witness")';
    await until(()=>evaluate(block+'?.innerText.includes("SHA-256 mismatch")'),"corrupted panel rejection");
    assert(await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download")).disabled'));
    corrupt=false;
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.toLowerCase().includes("retry")).click()');
    await until(()=>evaluate(block+'?.innerText.includes("Static VaR")'),"verified panel retry");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    assert(await evaluate('window.innerWidth <= 400'));
    assert(await evaluate(block+'.innerText.includes("not a universal static/nested ordering")'));
    const panelId=await evaluate('('+JSON.stringify(index.risk.sets.map(x=>x.id))+').find(id=>'+block+'.innerText.includes("Verified "+id+":"))');
    const set=index.risk.sets.find(p=>p.id===panelId);assert(set);
    const panel=JSON.parse(fs.readFileSync(path.join(web,"public","data","returns",set.id+".json"),"utf8"));
    await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
    for(let j=0;j<3;j++){
      await evaluate(block+'.querySelectorAll("select")['+j+'].focus()');
      await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
      await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
    }
    await until(()=>evaluate(block+'.querySelectorAll("select")[0].value==="first_return_below_prior_median" && '+block+'.querySelectorAll("select")[1].value==="90" && '+block+'.querySelectorAll("select")[2].value==="tilt_lower_first_return"'),"keyboard controls");
    const downloadDir=path.join(profile,"downloads");fs.mkdirSync(downloadDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
    const download=path.join(downloadDir,"quantai-nested-tail-witness.json");
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download nested-tail")).click()');
    await until(()=>fs.existsSync(download),"offline aggregate download");
    const first=fs.readFileSync(download,"utf8"),expectedText=model.nestedWitnessText(model.evaluateNestedWitness(panel,set,"first_return_below_prior_median",90),"tilt_lower_first_return");
    function compare(a,b){
      if(typeof a==="number"&&typeof b==="number"){assert(Math.abs(a-b)<=1e-11*Math.max(Math.abs(a),Math.abs(b),1));return;}
      if(a&&b&&typeof a==="object"&&typeof b==="object"){assert.deepEqual(Object.keys(a),Object.keys(b));for(const k of Object.keys(a))compare(a[k],b[k]);return;}
      assert.equal(a,b);
    }
    compare(JSON.parse(first),JSON.parse(expectedText));
    fs.renameSync(download,path.join(downloadDir,"first.json"));
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download nested-tail")).click()');
    await until(()=>fs.existsSync(download),"repeat offline download");assert.equal(fs.readFileSync(download,"utf8"),first);
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Reset nested-tail")).click()');
    await until(()=>evaluate(block+'.querySelector("select").value==="first_return_nonpositive" && '+block+'.querySelectorAll("select")[1].value==="80"'),"reset");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    console.log("Mobile offline keyboard state/confidence/root, corrupt-panel retry, exact repeated export, numerical Node parity and reset passed.");
    await call("Browser.close").catch(()=>{});
  } finally {
    if(ws) ws.close();
    if(child && child.exitCode===null) child.kill();
    server.close();
    // The profile is newly created and checked to be inside the system temp directory.
    await pause(500);
    if(path.resolve(profile).startsWith(path.resolve(os.tmpdir())+path.sep+"quantai-nested-v25-")) {
      try { fs.rmSync(profile,{recursive:true,force:true,maxRetries:2,retryDelay:200}); } catch {}
    }
  }
}



main().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1});
