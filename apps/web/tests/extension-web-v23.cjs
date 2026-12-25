// M831-M836: analytic two-asset certificate, exact panel source and parity.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const ts=require("typescript"),Module=require("node:module"),{execFileSync}=require("node:child_process");
const {webcrypto}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),rootRepo=path.resolve(web,"../.."),cache=new Map();
function load(name){if(cache.has(name))return cache.get(name);const file=path.join(web,"src","lib",name+".ts"),js=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(js,file);cache.set(name,m.exports);return m.exports;}
const model=load("missingTailWitness"),recipe=load("executionRecipe");
const index=JSON.parse(fs.readFileSync(path.join(web,"public","data","index.json"),"utf8"));
async function main(){
 assert.equal(model.MISSING_REVISION,"e4ef87a616287e380884b8195add51f40a999598");
 assert(execFileSync("git",["show",model.MISSING_REVISION+":src/quantai/portfolio/missing_tail_bounds.py"],{cwd:rootRepo,encoding:"utf8"}).includes("mask.ravel()[iid]=True"));
 const tie=model.summarizeBounds([[-.2,.3],[.1,.1],[.1,.5]].map(([lo,hi],i)=>({lo,hi,date:String(i),missing:0})),.1,.2,.8);
 assert.deepEqual(tie.strict_exceedance_count_bounds,[0,2]);assert.deepEqual(tie.weak_exceedance_count_bounds,[2,3]);assert.deepEqual(tie.tie_count_bounds,[1,3]);assert.equal(tie.mean_pinball_bounds[0],0);
 assert.equal(model.summarizeBounds([{lo:-.3,hi:-.1,date:"a",missing:1}],-.2,-.1).mean_fz0_bounds,null);
 const rows=[];
 for(const expected of index.risk.sets){
  const bytes=fs.readFileSync(path.join(web,"public","data","returns",expected.id+".json")),panel=await recipe.verifyPanelBytes(bytes,expected.id);
  for(const mask of model.MASKS)for(const support of Object.keys(model.SUPPORTS)){
   const r=model.evaluateMissingTail(panel,expected,mask,support,true),hidden=model.evaluateMissingTail(panel,expected,mask,support,false);
   assert.equal(hidden.report.truth,null);assert.deepEqual(hidden.report.bounds,r.report.bounds);
   assert.equal(r.report.truth.support_valid,support!=="tight_stress");
   const altered=structuredClone(panel),m=model.maskRows(expected.assets.length,mask);
   expected.assets.forEach((a,j)=>m.forEach((row,i)=>{if(row[j])altered.returns[a][panel.n_obs-120+i]=.9;}));
   assert.deepEqual(model.evaluateMissingTail(altered,expected,mask,support,false),hidden);
   const text=model.missingTailText(r.report);assert.equal(text,model.missingTailText(r.report));assert(!text.includes('"returns"'));
   rows.push(r);
  }
 }
 assert.equal(rows.length,27);
 if(process.argv.includes("--parity"))console.log(JSON.stringify({rows,scatter:model.SCATTER}));else console.log("27 cases, ties, invalid support and hidden truth isolation passed.");
}

async function browserSmoke() {
  const http = require("node:http");
  const os = require("node:os");
  const {spawn} = require("node:child_process");
  const root = path.resolve(web,"out");
  const base = "/quantai/app/";
  const chrome = process.env.QUANTAI_CHROME_PATH || "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
  const profile = fs.mkdtempSync(path.join(os.tmpdir(),"quantai-missing-v23-"));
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
    await call("Page.navigate",{url:origin+base+"risk/#missing-tail-witness"});
    const block='document.querySelector("#missing-tail-witness")';
    await until(()=>evaluate(block+'?.innerText.includes("SHA-256 mismatch")'),"corrupted panel rejection");
    assert(await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download")).disabled'));
    corrupt=false;
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.toLowerCase().includes("retry")).click()');
    await until(()=>evaluate(block+'?.innerText.includes("masked cells")'),"verified panel retry");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    assert(await evaluate('window.innerWidth <= 400'));
    const panelId=await evaluate('('+JSON.stringify(index.risk.sets.map(x=>x.id))+').find(id=>'+block+'.innerText.includes("Verified "+id+":"))');
    const set=index.risk.sets.find(p=>p.id===panelId);
    assert(set);
    const panel=JSON.parse(fs.readFileSync(path.join(web,"public","data","returns",set.id+".json"),"utf8"));
    await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
    await evaluate(block+'.querySelectorAll("select")[1].focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
    await until(()=>evaluate(block+'.querySelectorAll("select")[1].value==="tight_stress"'),"keyboard support");
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Reveal withheld")).click()');
    await until(()=>evaluate(block+'.innerText.includes("Invalid support: containment premise fails.")'),"explicit invalid support reveal");
    const downloadDir=path.join(profile,"downloads");fs.mkdirSync(downloadDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
    const download=path.join(downloadDir,"quantai-missing-tail-witness.json");
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download missing-tail")).click()');
    await until(()=>fs.existsSync(download),"offline aggregate download");
    const first=fs.readFileSync(download,"utf8"),expectedText=model.missingTailText(model.evaluateMissingTail(panel,set,"all_asset_block","tight_stress",true).report);
    function compare(a,b){
      if(typeof a==="number"&&typeof b==="number"){assert(Math.abs(a-b)<=1e-11*Math.max(Math.abs(a),Math.abs(b),1));return;}
      if(a&&b&&typeof a==="object"&&typeof b==="object"){assert.deepEqual(Object.keys(a),Object.keys(b));for(const k of Object.keys(a))compare(a[k],b[k]);return;}
      assert.equal(a,b);
    }
    compare(JSON.parse(first),JSON.parse(expectedText));
    fs.renameSync(download,path.join(downloadDir,"first.json"));
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download missing-tail")).click()');
    await until(()=>fs.existsSync(download),"repeat offline download");assert.equal(fs.readFileSync(download,"utf8"),first);
    await evaluate(block+'.querySelector("select").focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
    await until(()=>evaluate(block+'.querySelector("select").value==="seeded_scattered" && '+block+'.innerText.includes("Withheld truth not displayed")'),"keyboard mask clears reveal");
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Reset missing-tail")).click()');
    await until(()=>evaluate(block+'.querySelector("select").value==="all_asset_block" && '+block+'.querySelectorAll("select")[1].value==="wide"'),"reset");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    console.log("Mobile offline mask/support keyboard, corrupt-panel retry, explicit invalid-support truth reveal, exact repeated download, Node numeric parity and reset passed.");
    await call("Browser.close").catch(()=>{});
  } finally {
    if(ws) ws.close();
    if(child && child.exitCode===null) child.kill();
    server.close();
    // The profile is newly created and checked to be inside the system temp directory.
    await pause(500);
    if(path.resolve(profile).startsWith(path.resolve(os.tmpdir())+path.sep+"quantai-missing-v23-")) {
      try { fs.rmSync(profile,{recursive:true,force:true,maxRetries:2,retryDelay:200}); } catch {}
    }
  }
}

main().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1});
