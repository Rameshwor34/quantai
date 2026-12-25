// M311-M316 recipe identity, strict import and real roundtrip tests.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const ts=require("typescript"),Module=require("node:module"),crypto=require("node:crypto");
const web=path.resolve(__dirname,".."),root=path.resolve(web,"../.."),cache=new Map();
function load(name){
 const file=path.join(web,"src","lib",name+".ts");
 if(cache.has(name))return cache.get(name);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;
 const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);
 m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const recipe=load("executionRecipe"),capacity=load("executionCapacity");
const raw=id=>fs.readFileSync(path.join(web,"public","data","returns",id+".json"));
const receipt=JSON.parse(fs.readFileSync(path.join(root,"reports","public_artifact_receipt.json"),"utf8"));
const index=JSON.parse(fs.readFileSync(path.join(web,"public","data","index.json"),"utf8"));
const baseline=capacity.DEFAULT_CAPACITY,settings={...baseline,participation_a:0};
const good=recipe.createRecipe("equity_sectors",settings),text=recipe.recipeText(good);
const clone=v=>JSON.parse(JSON.stringify(v));
async function contracts(){
 const source=fs.readFileSync(path.join(web,"src","lib","executionCapacity.ts"),"utf8").replace(/\r\n/g,"\n");
 assert.equal(crypto.createHash("sha256").update(source).digest("hex"),recipe.RECIPE_PROTOCOL.engine_sha256);
 for(const set of index.risk.sets){
  const pin=recipe.panelPin(set.id),bytes=raw(set.id);
  assert.equal(pin.bytes,receipt.files["returns/"+set.id+".json"].bytes);
  assert.equal(pin.sha256,receipt.files["returns/"+set.id+".json"].sha256);
  const panel=await recipe.verifyPanelBytes(bytes,set.id);
  assert.equal(panel.id,set.id);
  const changed=Buffer.from(bytes);changed[10]^=1;
  await assert.rejects(recipe.verifyPanelBytes(changed,set.id),/SHA-256 mismatch/);
  await assert.rejects(recipe.verifyPanelBytes(bytes.subarray(0,bytes.length-1),set.id),/byte count/);
  const r=recipe.createRecipe(set.id,settings),restored=recipe.requireMatchingPanel(recipe.parseRecipe(recipe.recipeText(r)),set.id);
  assert.deepEqual(restored,r);
  assert.deepEqual(capacity.capacityComparison(panel,set,restored.settings),capacity.capacityComparison(panel,set,settings));
 }
 assert.deepEqual(recipe.parseRecipe(text),good);
 assert.equal(recipe.recipeText(recipe.parseRecipe(" \n"+text+" \t")),text);
 assert.deepEqual(recipe.recipeDifferences(baseline,settings),[{key:"participation_a",from:.01,to:0}]);
 assert.throws(()=>recipe.requireMatchingPanel(good,"crypto_majors"),/matching synthetic return panel/);
 assert.throws(()=>recipe.parseRecipe(JSON.stringify({...good,schema:"quantai.execution-recipe.v2"})),/schema/);
 assert.throws(()=>recipe.parseRecipe(JSON.stringify({...good,panel:{...good.panel,sha256:"0".repeat(64)}})),/digest/);
 assert.throws(()=>recipe.parseRecipe(JSON.stringify({...good,panel:{...good.panel,id:"https://example.org/file"}})),/catalog/);
 assert.throws(()=>recipe.parseRecipe(JSON.stringify({...good,protocol:{...good.protocol,version:"future"}})),/protocol mismatch/);
 assert.throws(()=>recipe.parseRecipe(JSON.stringify({...good,protocol:{...good.protocol,engine_sha256:"0".repeat(64)}})),/protocol mismatch/);
 assert.throws(()=>recipe.parseRecipe(JSON.stringify({...good,settings:{...settings,participation_a:2}})),/between/);
 assert.throws(()=>recipe.parseRecipe(JSON.stringify({...good,settings:{...settings,participation_a:"0"}})),/finite JSON number/);
 assert.throws(()=>recipe.parseRecipe(JSON.stringify({...good,settings:{...settings,extra:1}})),/unknown/);
 assert.throws(()=>recipe.parseRecipe(JSON.stringify({...good,credentials:"secret"})),/unknown/);
 assert.throws(()=>recipe.parseRecipe(text.replace('"schema":','"schema":"x","schema":')),/duplicate/);
 assert.throws(()=>recipe.parseRecipe(text.replace('"schema":','"sc\\u0068ema":"x","schema":')),/duplicate/);
 assert.throws(()=>recipe.parseRecipe(text.replace('"schema":','"\\u005f\\u005fproto__":{},"schema":')),/forbidden/);
 assert.throws(()=>recipe.parseRecipe(text.replace('"schema":','"constructor":{},"schema":')),/forbidden/);
 assert.throws(()=>recipe.parseRecipe(text+"{}"),/Trailing/);
 assert.throws(()=>recipe.parseRecipe(" ".repeat(8193)),/8 KiB/);
 assert.throws(()=>recipe.parseRecipe(text.replace('"participation_a": 0','"participation_a": 1e999')),/nonfinite/);
 let fetched=0;const oldFetch=global.fetch;
 try{
  global.fetch=async(url,opts)=>{fetched++;assert(url.endsWith("/data/returns/equity_sectors.json"));assert.equal(opts.credentials,"omit");assert.equal(opts.redirect,"error");return new Response(raw("equity_sectors"));};
  await recipe.fetchVerifiedReturnPanel("equity_sectors");
  await assert.rejects(recipe.fetchVerifiedReturnPanel("https://example.org/"),/catalog/);
  assert.equal(fetched,1);
  global.fetch=async()=>new Response(Buffer.concat([raw("equity_sectors"),Buffer.from("x")]));
  await assert.rejects(recipe.fetchVerifiedReturnPanel("equity_sectors"),/exceeds pinned byte count/);
 }finally{global.fetch=oldFetch;}
 assert(!("returns" in good)&&!("scenarios" in good));
 console.log("Verified 3 public panel pins and engine digest, deterministic recipe replays, strict field/version/dataset/protocol admission, duplicate/prototype rejection, input bounds, no arbitrary fetch, and mismatched bytes rejection.");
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
  const profile = fs.mkdtempSync(path.join(os.tmpdir(),"quantai-smoke-"));
  const types = {".html":"text/html",".js":"application/javascript",".css":"text/css",".json":"application/json",".svg":"image/svg+xml",".woff2":"font/woff2"};
  let tamperPanel=false; const missingAssets=[];
  const server = http.createServer((request,response)=>{
    const url = new URL(request.url,"http://localhost");
    if (!url.pathname.startsWith(base)) {response.writeHead(404); return response.end();}
    if(tamperPanel&&url.pathname===base+"data/returns/equity_sectors.json"){const bytes=Buffer.from(raw("equity_sectors"));bytes[10]^=1;response.setHeader("Content-Type","application/json");return response.end(bytes);}
    let target = path.resolve(root,decodeURIComponent(url.pathname.slice(base.length)));
    if (target!==root && !target.startsWith(root+path.sep)) {response.writeHead(403); return response.end();}
    if (fs.existsSync(target) && fs.statSync(target).isDirectory()) target=path.join(target,"index.html");
    if (!fs.existsSync(target)) {if(url.pathname.includes("/_next/")||url.pathname.includes("/data/"))missingAssets.push(url.pathname);response.writeHead(404); return response.end();}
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
    await call("Network.setCacheDisabled",{cacheDisabled:true});
    await call("Page.navigate",{url:origin+base+"risk/#execution-capacity-workbench"});
    const block='document.querySelector("#execution-capacity-workbench")';
    const button=label=>'Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes('+JSON.stringify(label)+'))';
    async function input(index,value){
      await evaluate(`(()=>{const el=${block}.querySelectorAll("input[type=number]")[${index}];el.focus();el.select();})()`);
      await call("Input.dispatchKeyEvent",{type:"rawKeyDown",key:"a",code:"KeyA",modifiers:2,windowsVirtualKeyCode:65});
      await call("Input.dispatchKeyEvent",{type:"keyUp",key:"a",code:"KeyA",modifiers:2,windowsVirtualKeyCode:65});
      await call("Input.insertText",{text:String(value)});
    }
    async function fileImport(filename){
      await call("DOM.enable");
      const doc=await call("DOM.getDocument");
      const input=await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#execution-capacity-workbench input[type=file]"});
      await call("DOM.setFileInputFiles",{nodeId:input.nodeId,files:[filename]});
      await until(()=>evaluate(block+'?.innerText.includes("File loaded locally")'),"local file loaded");
    }
    await until(()=>evaluate(block+'?.innerText.includes("Terminal NAV A") && '+block+'?.innerText.toLowerCase().includes("verified panel bytes")'),"verified capacity hydration");
    assert(await evaluate('window.innerWidth<=400 && document.documentElement.scrollWidth<=window.innerWidth+2'));
    await input(8,0);
    await until(()=>evaluate(button("Download execution recipe")+".disabled"),"stale recipe export blocked");
    await evaluate(button("Run capacity comparison")+".click()");
    await until(()=>evaluate(block+'?.innerText.includes("Applied participation limits 0.00%")'),"nondefault recipe applied");
    await evaluate(button("Copy execution recipe")+".click()");
    await until(()=>evaluate(block+'?.innerText.includes("Current recipe copied") || '+block+'?.innerText.includes("Clipboard unavailable")'),"clipboard success or manual fallback");
    const downloadDir=path.join(profile,"downloads");
    fs.mkdirSync(downloadDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
    await evaluate(button("Download execution recipe")+".click()");
    const recipeFile=path.join(downloadDir,"quantai-execution-recipe-equity_sectors.json");
    await until(()=>fs.existsSync(recipeFile),"recipe download");
    const savedText=fs.readFileSync(recipeFile,"utf8"),saved=recipe.parseRecipe(savedText);
    assert.equal(saved.settings.participation_a,0);
    await evaluate(button("Download capacity JSON")+".click()");
    const reportFile=path.join(downloadDir,"quantai-execution-capacity-equity_sectors.json");
    await until(()=>fs.existsSync(reportFile),"aggregate report download");
    const original=JSON.parse(fs.readFileSync(reportFile,"utf8"));
    assert.deepEqual(original.recipe,saved);assert.equal(original.scenarios.a.summary.filled_notional,0);
    await evaluate(button("Reset capacity assumptions")+".click()");
    await until(()=>evaluate(block+'?.innerText.includes("Applied participation limits 1.00%")'),"reset defaults");
    await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
    await fileImport(recipeFile);
    await evaluate(button("Review imported recipe")+".click()");
    await until(()=>evaluate(block+'?.innerText.includes("Review before applying (1 changed settings)")'),"recipe diff preview");
    assert(await evaluate(block+'.innerText.includes("Applied participation limits 1.00%")'));
    await evaluate(button("Apply reviewed recipe")+".focus()");
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",text:" ",windowsVirtualKeyCode:32});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
    await until(()=>evaluate(block+'?.innerText.includes("Recipe applied") && '+block+'?.innerText.includes("Applied participation limits 0.00%")'),"offline reviewed recipe applied");
    const secondDir=path.join(profile,"again");fs.mkdirSync(secondDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:secondDir});
    await evaluate(button("Download capacity JSON")+".click()");
    const secondReport=path.join(secondDir,"quantai-execution-capacity-equity_sectors.json");
    await until(()=>fs.existsSync(secondReport),"replayed aggregate download");
    assert.deepEqual(JSON.parse(fs.readFileSync(secondReport,"utf8")),original);
    assert.equal(fs.readFileSync(secondReport,"utf8"),fs.readFileSync(reportFile,"utf8"));
    await call("Network.emulateNetworkConditions",{offline:false,latency:0,downloadThroughput:-1,uploadThroughput:-1});
    await evaluate('(()=>{const s=Array.from(document.querySelectorAll("select")).find(e=>Array.from(e.options).some(o=>o.value==="crypto_majors"));s.value="crypto_majors";s.dispatchEvent(new Event("change",{bubbles:true}));})()');
    await until(()=>evaluate(block+'?.innerText.includes("Crypto majors") && '+block+'?.innerText.includes("Terminal NAV A")'),"switch verified dataset");
    await evaluate(button("Review imported recipe")+".click()");
    await until(()=>evaluate(block+'?.innerText.includes("select that matching synthetic return panel")'),"mismatched dataset rejected");
    assert(await evaluate(button("Apply reviewed recipe")+".disabled"));
    await evaluate('(()=>{const s=Array.from(document.querySelectorAll("select")).find(e=>Array.from(e.options).some(o=>o.value==="equity_sectors"));s.value="equity_sectors";s.dispatchEvent(new Event("change",{bubbles:true}));})()');
    await until(()=>evaluate(block+'?.innerText.includes("Equity sector") && '+block+'?.innerText.includes("Terminal NAV A")'),"restore verified dataset");
    const badFile=path.join(profile,"unsupported-recipe.json");
    fs.writeFileSync(badFile,JSON.stringify({...saved,schema:"quantai.execution-recipe.v2"}));
    await fileImport(badFile);
    await evaluate(button("Review imported recipe")+".click()");
    await until(()=>evaluate(block+'?.innerText.includes("Unsupported research recipe schema")'),"cross-version refusal");
    assert(await evaluate(button("Apply reviewed recipe")+".disabled"));
    await evaluate(button("Reset capacity assumptions")+".click()");
    await until(()=>evaluate(block+'?.innerText.includes("Applied participation limits 1.00%")'),"final reset");
    assert(await evaluate(block+'.querySelector("textarea:not([readonly])").value === ""'));
    tamperPanel=true;
    await call("Page.reload",{ignoreCache:true});
    await until(()=>evaluate(block+'?.innerText.includes("Synthetic panel SHA-256 mismatch")'),"tampered panel refused").catch(async e=>{console.error(await evaluate(block+'?.innerText.slice(0,2500)'));throw e;});
    assert(await evaluate(button("Download execution recipe")+".disabled"));
    assert(await evaluate(button("Download capacity JSON")+".disabled"));
    assert.equal(missingAssets.length,0,JSON.stringify(missingAssets));
    console.log("Mobile Chrome verified actual recipe file download/import, offline keyboard application, byte-identical aggregate replay, mismatched dataset/protocol rejection, reset and tampered panel fail-closed.");
    await call("Browser.close").catch(()=>{});
  } finally {
    if(ws) ws.close();
    if(child && child.exitCode===null) child.kill();
    server.close();
    // The profile is newly created and checked to be inside the system temp directory.
    await pause(500);
    if(path.resolve(profile).startsWith(path.resolve(os.tmpdir())+path.sep+"quantai-smoke-")) {
      try { fs.rmSync(profile,{recursive:true,force:true,maxRetries:2,retryDelay:200}); } catch {}
    }
  }
}


contracts().then(()=>process.argv.includes("--browser")?browserSmoke():undefined).catch(e=>{console.error(e);process.exitCode=1;});
