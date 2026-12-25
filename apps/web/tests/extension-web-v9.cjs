// M351-M356 shared strict parser, model identity and portable MineAI recipe contracts.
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
const r=load("mineRecipe"),mine=load("mineScenario"),shared=load("recipeJson"),execution=load("executionRecipe");
const a={...mine.BASELINE,rigId:"s21_xp"},b={...mine.STRESS,uptime:0};
const good=r.createMineRecipe(a,b),text=r.mineRecipeText(good);
function contracts(){
 for(const [source,sha] of [[r.MINE_MODEL.simulation_source,r.MINE_MODEL.simulation_sha256],[r.MINE_MODEL.scenario_source,r.MINE_MODEL.scenario_sha256]]){
  const canonical=fs.readFileSync(path.join(root,source),"utf8").replace(/\r\n/g,"\n");
  assert.equal(crypto.createHash("sha256").update(canonical).digest("hex"),sha);
 }
 assert.equal(crypto.createHash("sha256").update(JSON.stringify({model:r.MINE_MODEL,assumptions:r.MINE_ASSUMPTIONS})).digest("hex"),r.MINE_MODEL_FINGERPRINT);
 assert.deepEqual(r.parseMineRecipe(text),good);
 assert.equal(r.mineRecipeText(r.parseMineRecipe(" \n"+text+" \t")),text);
 assert.deepEqual(r.mineRecipeDifferences({a:mine.BASELINE,b:mine.STRESS},good),[
  {side:"a",key:"rigId",from:"s21_pro",to:"s21_xp"},{side:"b",key:"uptime",from:.9,to:0}]);
 const restored=r.parseMineRecipe(text),result=mine.compareScenarios(a,b),replayed=mine.compareScenarios(restored.scenarios.a,restored.scenarios.b);
 assert.equal(JSON.stringify({...result,recipe:good}),JSON.stringify({...replayed,recipe:restored}));
 assert.equal(replayed.reconciliation.b.breakeven_tariff_usd_kwh,null);
 assert(!("simulation" in good)&&!("reconciliation" in good)&&!("inputs" in good));
 assert.throws(()=>r.parseMineRecipe(JSON.stringify({...good,schema:"quantai.mine-operating-recipe.v2"})),/schema/);
 assert.throws(()=>r.parseMineRecipe(JSON.stringify({...good,model_fingerprint:"0".repeat(64)})),/fingerprint mismatch/);
 assert.throws(()=>r.parseMineRecipe(JSON.stringify({...good,model:{...good.model,seed:43}})),/model or source fingerprint mismatch/);
 assert.throws(()=>r.parseMineRecipe(JSON.stringify({...good,model:{...good.model,simulation_sha256:"0".repeat(64)}})),/fingerprint mismatch/);
 assert.throws(()=>r.parseMineRecipe(JSON.stringify({...good,assumptions:{...good.assumptions,units:"unknown"}})),/assumptions mismatch/);
 assert.throws(()=>r.parseMineRecipe(JSON.stringify({...good,scenarios:{a,b,c:a}})),/unknown/);
 assert.throws(()=>r.parseMineRecipe(JSON.stringify({...good,scenarios:{a:{...a,uptime:2},b}})),/between/);
 assert.throws(()=>r.parseMineRecipe(JSON.stringify({...good,scenarios:{a:{...a,rigId:"arbitrary"},b}})),/listed reference rig/);
 assert.throws(()=>r.parseMineRecipe(JSON.stringify({...good,scenarios:{a:{...a,priceUsdPerBtc:"100"},b}})),/finite JSON number/);
 assert.throws(()=>r.parseMineRecipe(JSON.stringify({...good,scenarios:{a:{...a,foo:1},b}})),/unknown/);
 assert.throws(()=>r.parseMineRecipe(text.replace('"schema":','"schema":"bad","schema":')),/duplicate/);
 assert.throws(()=>r.parseMineRecipe(text.replace('"rigId":','"r\\u0069gId":"bad","rigId":')),/duplicate/);
 assert.throws(()=>r.parseMineRecipe(text.replace('"rigId":','"\\u005f\\u005fproto__":{},"rigId":')),/forbidden/);
 assert.throws(()=>r.parseMineRecipe(text.replace('"rigId":','"constructor":{},"rigId":')),/forbidden/);
 assert.throws(()=>r.parseMineRecipe(text.replace('"uptime": 0','"uptime": 1e999')),/nonfinite/);
 assert.throws(()=>r.parseMineRecipe(text+"{}"),/Trailing/);
 assert.throws(()=>r.parseMineRecipe(" ".repeat(8193)),/8 KiB/);
 const other=execution.createRecipe("equity_sectors",load("executionCapacity").DEFAULT_CAPACITY);
 assert.throws(()=>r.parseMineRecipe(execution.recipeText(other)),/unknown/);
 assert.throws(()=>execution.parseRecipe(text),/unknown/);
 assert(shared.PORTABLE_RECIPE_GUIDE.includes("Risk Studio")&&shared.PORTABLE_RECIPE_GUIDE.includes("MineAI"));
 console.log("Verified both Mine engine Git source hashes, canonical model/assumption fingerprint, exact A/B deterministic replay, strict hostile-key and schema/shape/model rejection, and shared portable-workbench guide.");
}
contracts();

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
  const missingAssets=[];
  const server = http.createServer((request,response)=>{
    const url = new URL(request.url,"http://localhost");
    if (!url.pathname.startsWith(base)) {response.writeHead(404); return response.end();}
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
    await call("Page.navigate",{url:origin+base+"mine/#mine-scenario-comparison"});
    const block='document.querySelector("#mine-scenario-comparison")';
    const button=label=>'Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes('+JSON.stringify(label)+'))';
    async function input(index,value){
      await evaluate(`(()=>{const el=${block}.querySelectorAll("fieldset")[1].querySelectorAll("input[type=number]")[${index}];el.focus();el.select();})()`);
      await call("Input.dispatchKeyEvent",{type:"rawKeyDown",key:"a",code:"KeyA",modifiers:2,windowsVirtualKeyCode:65});
      await call("Input.dispatchKeyEvent",{type:"keyUp",key:"a",code:"KeyA",modifiers:2,windowsVirtualKeyCode:65});
      await call("Input.insertText",{text:String(value)});
    }
    async function fileImport(filename){
      await call("DOM.enable");
      const doc=await call("DOM.getDocument");
      const input=await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#mine-scenario-comparison input[type=file]"});
      await call("DOM.setFileInputFiles",{nodeId:input.nodeId,files:[filename]});
      await until(()=>evaluate(block+'?.innerText.includes("Mine recipe file loaded locally")'),"local Mine file loaded");
    }
    await until(()=>evaluate(block+'?.innerText.includes("Portable MineAI research recipe") || '+block+'?.innerText.toLowerCase().includes("portable mineai research recipe")'),"Mine recipe hydration");
    // Confirm native React interaction before deterministic edits; the comparison is initially server-rendered.
    await until(async()=>{await evaluate(button("Copy A into B")+".click()");return evaluate(button("Download Mine recipe")+".disabled");},"Mine controls hydrated");
    await evaluate(button("Reset comparison")+".click()");
    await until(()=>evaluate('!'+button("Download Mine recipe")+".disabled"),"reset before edits");
    await evaluate(`(()=>{const el=${block}.querySelector("fieldset select");el.value="s21_xp";el.dispatchEvent(new Event("change",{bubbles:true}));})()`);
    await input(3,0);
    await until(()=>evaluate(button("Download Mine recipe")+".disabled"),"unapplied Mine recipe export blocked");
    await evaluate(button("Compare scenarios")+".click()");
    await until(()=>evaluate(block+'?.innerText.includes("Undefined: No active energy use")'),"zero-uptime scenario applied");
    assert(await evaluate('window.innerWidth<=400 && document.documentElement.scrollWidth<=window.innerWidth+2'));
    await evaluate(button("Copy Mine recipe")+".click()");
    await until(()=>evaluate(block+'?.innerText.includes("Current Mine recipe copied") || '+block+'?.innerText.includes("Clipboard unavailable")'),"clipboard success or fallback");
    const downloadDir=path.join(profile,"downloads");fs.mkdirSync(downloadDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
    await evaluate(button("Download Mine recipe")+".click()");
    const recipeFile=path.join(downloadDir,"quantai-mine-operating-recipe.json");
    await until(()=>fs.existsSync(recipeFile),"Mine recipe download");
    const saved=r.parseMineRecipe(fs.readFileSync(recipeFile,"utf8"));
    assert.equal(saved.scenarios.a.rigId,"s21_xp");assert.equal(saved.scenarios.b.uptime,0);
    await evaluate(button("Download scenario JSON")+".click()");
    const reportFile=path.join(downloadDir,"quantai-mine-scenarios.json");
    await until(()=>fs.existsSync(reportFile),"Mine aggregate download");
    const original=JSON.parse(fs.readFileSync(reportFile,"utf8"));
    assert.deepEqual(original.recipe,saved);
    await evaluate(button("Download portable recipe guide")+".click()");
    const guide=path.join(downloadDir,"quantai-portable-recipe-guide.txt");
    await until(()=>fs.existsSync(guide),"portable guide download");
    assert.equal(fs.readFileSync(guide,"utf8"),shared.PORTABLE_RECIPE_GUIDE);
    await evaluate(button("Reset comparison")+".click()");
    await until(()=>evaluate('!'+block+'.innerText.includes("Undefined: No active energy use")'),"default Mine scenario reset");
    await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
    await fileImport(recipeFile);
    await evaluate(button("Review imported Mine recipe")+".click()");
    await until(()=>evaluate(block+'?.innerText.includes("Review Mine recipe (2 changed settings)")'),"two-scenario Mine diff preview");
    assert(await evaluate('!'+block+'.innerText.includes("Undefined: No active energy use")'));
    assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
    await evaluate(button("Apply reviewed Mine recipe")+".focus()");
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",text:" ",windowsVirtualKeyCode:32});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
    await until(()=>evaluate(block+'?.innerText.includes("Mine recipe applied") && '+block+'?.innerText.includes("Undefined: No active energy use")'),"offline Mine recipe applied");
    const secondDir=path.join(profile,"again");fs.mkdirSync(secondDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:secondDir});
    await evaluate(button("Download scenario JSON")+".click()");
    const secondReport=path.join(secondDir,"quantai-mine-scenarios.json");
    await until(()=>fs.existsSync(secondReport),"replayed Mine aggregate download");
    assert.equal(fs.readFileSync(secondReport,"utf8"),fs.readFileSync(reportFile,"utf8"));
    const badFiles=[
      [path.join(profile,"bad-model.json"),{...saved,model_fingerprint:"0".repeat(64)},"Mine recipe model fingerprint mismatch"],
      [path.join(profile,"bad-version.json"),{...saved,schema:"quantai.mine-operating-recipe.v2"},"Unsupported Mine recipe schema"],
      [path.join(profile,"bad-shape.json"),{...saved,scenarios:{a:{...saved.scenarios.a,unknown:1},b:saved.scenarios.b}},"missing or unknown fields"],
    ];
    for(const [filename,bad,reason] of badFiles){
      fs.writeFileSync(filename,JSON.stringify(bad));
      await fileImport(filename);
      await evaluate(button("Review imported Mine recipe")+".click()");
      await until(()=>evaluate(block+'?.innerText.includes('+JSON.stringify(reason)+')'),"reject "+reason);
      assert(await evaluate(button("Apply reviewed Mine recipe")+".disabled"));
      assert(await evaluate(block+'.innerText.includes("Undefined: No active energy use")'));
    }
    await fileImport(recipeFile);
    await evaluate(button("Review imported Mine recipe")+".click()");
    await until(()=>evaluate(block+'?.innerText.includes("Review Mine recipe (0 changed settings)")'),"same-recipe review");
    await input(2,.11);
    await until(()=>evaluate(button("Review imported Mine recipe")+".disabled && "+button("Apply reviewed Mine recipe")+".disabled && "+button("Download Mine recipe")+".disabled"),"stale review blocked after edit");
    await evaluate(button("Reset comparison")+".click()");
    await until(()=>evaluate(block+'.querySelector("textarea:not([readonly])").value === "" && !'+button("Download Mine recipe")+".disabled"),"reset clears import");
    await call("Network.emulateNetworkConditions",{offline:false,latency:0,downloadThroughput:-1,uploadThroughput:-1});
    assert.equal(missingAssets.length,0,JSON.stringify(missingAssets));
    console.log("Mobile Chrome verified actual Mine recipe/guide download, local file import, offline keyboard A/B apply, byte-identical aggregate replay, model/version/shape refusal, stale review gating and reset.");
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


if(process.argv.includes("--browser"))browserSmoke().catch(e=>{console.error(e);process.exitCode=1;});
