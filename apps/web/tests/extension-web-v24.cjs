// M831-M836: analytic two-asset certificate, exact panel source and parity.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const ts=require("typescript"),Module=require("node:module"),{execFileSync}=require("node:child_process");
const {webcrypto}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),rootRepo=path.resolve(web,"../.."),cache=new Map();
function load(name){if(cache.has(name))return cache.get(name);const file=path.join(web,"src","lib",name+".ts"),js=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(js,file);cache.set(name,m.exports);return m.exports;}
const model=load("esAttributionWitness"),recipe=load("executionRecipe");
const index=JSON.parse(fs.readFileSync(path.join(web,"public","data","index.json"),"utf8"));
async function main(){
 assert.equal(model.ES_REVISION,"44ac2f7cb9d79ddeb53ec5d79173000c72db0bab");
 assert(execFileSync("git",["show",model.ES_REVISION+":src/quantai/portfolio/es_attribution.py"],{cwd:rootRepo,encoding:"utf8"}).includes("tail_face_nonunique"));
 const oracle=model.tieOracle(),a=oracle.attribution;
 assert(a.tail_face_nonunique);assert.equal(a.tail_mass,1);assert.deepEqual(a.asset_contributions.a.sharp_range,[0,.2]);assert.deepEqual(a.group_contributions.all_assets.sharp_range,[.2,.2]);assert.equal(oracle.transfer.right_derivative,.4);assert.equal(oracle.transfer.left_derivative,-.4);
 const f=model.activeTailFace([.5,.2,.2,0],.625);assert.equal(f.mass,1.5);assert.deepEqual(f.weights,[2/3,1/6,1/6,0]);
 const gain=model.esAttribution([[.2,.1],[.2,.1]],[.5,.5],["a","b"],.95);assert(gain.signed_portfolio_es<0);assert.equal(gain.asset_contributions.a.share_of_positive_es,null);
 assert.throws(()=>model.esTransfer([[-.4,0],[0,-.4]],[.5,.5],2/3,0,1,.6,1),/Infeasible/);
 const rows=[];
 for(const expected of index.risk.sets){
  const panel=await recipe.verifyPanelBytes(fs.readFileSync(path.join(web,"public","data","returns",expected.id+".json")),expected.id);
  for(const block of [0,1,2,3])for(const alpha of model.ALPHAS){
   const r=model.evaluateEsWitness(panel,expected,block,alpha,expected.assets[0],expected.assets[1]);
   assert(r.training.additivity_error<1e-10&&r.heldout_hindsight.additivity_error<1e-10&&r.training_transfer.supporting_line_slack>=-1e-10);
   const altered=structuredClone(panel);for(const asset of expected.assets){for(let i=panel.n_obs-120+30*block;i<panel.n_obs-90+30*block;i++)altered.returns[asset][i]=.4;}
   const changed=model.evaluateEsWitness(altered,expected,block,alpha,expected.assets[0],expected.assets[1]);
   assert.deepEqual(changed.training,r.training);assert.deepEqual(changed.training_transfer,r.training_transfer);
   const text=model.esWitnessText(r);assert.equal(text,model.esWitnessText(r));assert(!text.includes('"returns"'));
   rows.push(r);
  }
 }
 assert.equal(rows.length,24);
 if(process.argv.includes("--parity"))console.log(JSON.stringify({rows,oracle}));else console.log("24 fixed cases, exact tie/fractional mass, nonpositive shares, invalid transfers and heldout mutation isolation passed.");
}
async function browserSmoke() {
  const http = require("node:http");
  const os = require("node:os");
  const {spawn} = require("node:child_process");
  const root = path.resolve(web,"out");
  const base = "/quantai/app/";
  const chrome = process.env.QUANTAI_CHROME_PATH || "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
  const profile = fs.mkdtempSync(path.join(os.tmpdir(),"quantai-es-v24-"));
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
    await call("Page.navigate",{url:origin+base+"risk/#es-attribution-witness"});
    const block='document.querySelector("#es-attribution-witness")';
    await until(()=>evaluate(block+'?.innerText.includes("SHA-256 mismatch")'),"corrupted panel rejection");
    assert(await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download")).disabled'));
    corrupt=false;
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.toLowerCase().includes("retry")).click()');
    await until(()=>evaluate(block+'?.innerText.includes("Training ES")'),"verified panel retry");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    assert(await evaluate('window.innerWidth <= 400'));
    assert(await evaluate(block+'.innerText.includes("Both upper bounds cannot occur together")'));
    const panelId=await evaluate('('+JSON.stringify(index.risk.sets.map(x=>x.id))+').find(id=>'+block+'.innerText.includes("Verified "+id+":"))');
    const set=index.risk.sets.find(p=>p.id===panelId);assert(set);
    const panel=JSON.parse(fs.readFileSync(path.join(web,"public","data","returns",set.id+".json"),"utf8"));
    await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
    for(let j=0;j<5;j++){
      await evaluate(block+'.querySelectorAll("select")['+j+'].focus()');
      await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
      await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
    }
    await until(()=>evaluate(block+'.querySelectorAll("select")[0].value==="3" && '+block+'.querySelectorAll("select")[1].value==="0.93" && '+block+'.innerText.includes("Held-out hindsight ES")'),"keyboard controls");
    const donor=await evaluate(block+'.querySelectorAll("select")[3].value'),recipient=await evaluate(block+'.querySelectorAll("select")[4].value');
    assert.notEqual(donor,recipient);assert.notEqual(donor,set.assets[0]);assert.notEqual(recipient,set.assets[1]);
    const downloadDir=path.join(profile,"downloads");fs.mkdirSync(downloadDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
    const download=path.join(downloadDir,"quantai-es-attribution-witness.json");
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download ES")).click()');
    await until(()=>fs.existsSync(download),"offline aggregate download");
    const first=fs.readFileSync(download,"utf8"),expectedText=model.esWitnessText(model.evaluateEsWitness(panel,set,3,.93,donor,recipient));
    function compare(a,b){
      if(typeof a==="number"&&typeof b==="number"){assert(Math.abs(a-b)<=1e-11*Math.max(Math.abs(a),Math.abs(b),1));return;}
      if(a&&b&&typeof a==="object"&&typeof b==="object"){assert.deepEqual(Object.keys(a),Object.keys(b));for(const k of Object.keys(a))compare(a[k],b[k]);return;}
      assert.equal(a,b);
    }
    compare(JSON.parse(first),JSON.parse(expectedText));
    fs.renameSync(download,path.join(downloadDir,"first.json"));
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download ES")).click()');
    await until(()=>fs.existsSync(download),"repeat offline download");assert.equal(fs.readFileSync(download,"utf8"),first);
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Reset ES")).click()');
    await until(()=>evaluate(block+'.querySelector("select").value==="0" && '+block+'.querySelectorAll("select")[1].value==="0.95"'),"reset");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    console.log("Mobile offline keyboard block/confidence/phase/donor/recipient, corrupt-panel retry, exact repeated export, numerical Node parity and reset passed.");
    await call("Browser.close").catch(()=>{});
  } finally {
    if(ws) ws.close();
    if(child && child.exitCode===null) child.kill();
    server.close();
    // The profile is newly created and checked to be inside the system temp directory.
    await pause(500);
    if(path.resolve(profile).startsWith(path.resolve(os.tmpdir())+path.sep+"quantai-es-v24-")) {
      try { fs.rmSync(profile,{recursive:true,force:true,maxRetries:2,retryDelay:200}); } catch {}
    }
  }
}


main().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1});
