// M1297-1304: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_STRESS_COMPARE_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("privatePortfolioStress"),c=load("stressComparison"),p=load("privatePortfolioIntake");
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex"),decode=x=>JSON.parse(new TextDecoder().decode(x));
async function run(){
 const r=await v.runStressDemo(),x=c.stressComparison(r);assert(x.complete);assert.deepEqual(x.rows.map(k=>k.direction),["No change","Decrease","Increase"]);assert.equal(x.rows[2].width,50);assert.equal(x.rows[0].width,0);assert.equal(c.percentRational(x.rows[1].fraction),"−1.86%");
 const pair=c.compareScenarios(r,1,2);assert.deepEqual(pair.delta,{numerator:"-3857",denominator:"10"});assert.deepEqual(c.compareScenarios(r,2,3).delta,{numerator:"120357",denominator:"10"});assert.deepEqual(c.compareScenarios(r,2,2).delta,{numerator:"0",denominator:"1"});assert.equal(c.compareScenarios(r,3,2).direction,"Decrease");
 for(const a of [[0,1],[1,4],[1,1.5]])assert.throws(()=>c.compareScenarios(r,...a));
 for(const mutate of [x=>x.receipt.scenarios[0].scenario_id=2,x=>x.receipt.scenarios[1].total_change_base_minor.numerator="1",x=>x.receipt.scenarios[1].cash_fx_effect_base_minor.numerator="1",x=>x.receipt.scenarios[1].total_change_fraction_of_baseline_nav.denominator="1",x=>x.receipt.baseline.absent_mark_count=1,x=>x.receipt.scenarios[0].total_change_base_minor.numerator="00",x=>x.receipt.scenarios[0].reconciliation_residual_base_minor.numerator="1"]){const copy=structuredClone(r);mutate(copy);assert.throws(()=>c.stressComparison(copy));}
 const {portfolio,scenario}=v.demoStressBytes();for(const mode of ["absent","stale","missingfx","stalefx"]){const a=decode(portfolio);if(mode==="absent")a.positions[0].mark=null;if(mode==="stale")a.positions[0].mark.event_at="2026-01-02T15:29:59Z";if(mode==="missingfx")a.fx_quotes.pop(0);if(mode==="stalefx")a.fx_quotes[0].event_at="2026-01-02T15:29:59Z";const b=await v.validatePrivateStress(enc(JSON.stringify(a)),scenario,{mode:"local_computed"}),z=c.stressComparison(b);assert(!z.complete);assert(z.rows.every(x=>x.direction==="Withheld"&&x.delta===null&&x.fraction===null&&x.width===0));assert.equal(c.compareScenarios(b,1,2),null);assert(z.blockers.some(x=>x.n>0));b.receipt.scenarios[0].total_change_base_minor={numerator:"0",denominator:"1"};assert.throws(()=>c.stressComparison(b));}
 const receipt=await v.redactedStressReceipt(r,"generated_demo");for(const k of ["3857","120357","20700","USD","pairwise","scenario comparison"])assert(!receipt.includes(k));
 console.log("v68 exact pairwise reconciliation, zero/opposite scenarios, 10 hostile mutations, 4 missing-evidence controls and unchanged redaction passed");
}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-stress-comparison-v68-"));
 const types={".html":"text/html",".js":"application/javascript",".css":"text/css",".json":"application/json",".svg":"image/svg+xml",".woff2":"font/woff2"};
 const server=http.createServer((req,res)=>{
  const url=new URL(req.url,"http://localhost");
  if(!url.pathname.startsWith(base)){res.writeHead(404);return res.end();}
  let target=path.resolve(root,decodeURIComponent(url.pathname.slice(base.length)));
  if(target!==root&&!target.startsWith(root+path.sep)){res.writeHead(403);return res.end();}
  if(fs.existsSync(target)&&fs.statSync(target).isDirectory())target=path.join(target,"index.html");
  if(!fs.existsSync(target)){res.writeHead(404);return res.end();}
  res.setHeader("Content-Type",types[path.extname(target)]||"application/octet-stream");fs.createReadStream(target).pipe(res);
 });
 let child,ws,next=0,watchNetwork=false,requests=[];
 const pending=new Map(),pause=ms=>new Promise(r=>setTimeout(r,ms));
 async function until(f,label,timeout=20000){const end=Date.now()+timeout;while(Date.now()<end){try{const v=await f();if(v)return v;}catch{}await pause(100);}throw Error("Timed out: "+label);}
 try{
  await new Promise((resolve,reject)=>{server.once("error",reject);server.listen(0,"127.0.0.1",resolve);});
  const origin="http://127.0.0.1:"+server.address().port;
  child=spawn(chrome,["--headless=new","--disable-gpu","--disable-background-networking","--no-first-run","--no-default-browser-check","--remote-debugging-port=0","--user-data-dir="+profile,"about:blank"],{windowsHide:true,stdio:"ignore"});
  let launchError;child.on("error",e=>launchError=e);
  const active=path.join(profile,"DevToolsActivePort"),port=await until(()=>fs.existsSync(active)&&fs.readFileSync(active,"utf8").trim().split(/\r?\n/)[0],"Chrome startup");
  if(launchError)throw launchError;
  const page=await until(async()=>{const r=await fetch("http://127.0.0.1:"+port+"/json/list");return(await r.json()).find(p=>p.type==="page");},"CDP target");
  ws=new WebSocket(page.webSocketDebuggerUrl);await new Promise((resolve,reject)=>{ws.addEventListener("open",resolve,{once:true});ws.addEventListener("error",reject,{once:true});});
  ws.addEventListener("message",e=>{
   const msg=JSON.parse(e.data);
   if(watchNetwork&&msg.method==="Network.requestWillBeSent"&&/^https?:/.test(msg.params.request.url))requests.push({url:msg.params.request.url,type:msg.params.type,method:msg.params.request.method});
   const p=pending.get(msg.id);if(p){pending.delete(msg.id);clearTimeout(p.timer);msg.error?p.reject(Error(msg.error.message)):p.resolve(msg.result);}
  });
  function call(method,params={}){return new Promise((resolve,reject)=>{const id=++next,timer=setTimeout(()=>{pending.delete(id);reject(Error("CDP timeout: "+method));},15000);pending.set(id,{resolve,reject,timer});ws.send(JSON.stringify({id,method,params}));});}
  async function evaluate(expression){const x=await call("Runtime.evaluate",{expression,returnByValue:true});if(x.exceptionDetails)throw Error("Evaluation failed");return x.result.value;}
 const button=label=>"Array.from(document.querySelectorAll('#private-portfolio-stress button')).find(b=>b.textContent.trim()==="+JSON.stringify(label)+").click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"portfolio-stress/"});await until(()=>evaluate('document.querySelector("#stress-portfolio")'),"initial route");await pause(1000);
 const storage=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 await evaluate(button("Run generated example"));await until(()=>evaluate('document.querySelector("#private-portfolio-stress").innerText.includes("Scenario 2 minus 1")'),"pair comparison");
 assert(await evaluate('document.querySelector("#private-portfolio-stress").innerText.includes("-3857/10")&&document.querySelector("#private-portfolio-stress").innerText.includes("−1.86%")'));
 const select=(name,value)=>evaluate('(()=>{const e=Array.from(document.querySelectorAll("select")).find(x=>x.getAttribute("aria-label")==='+JSON.stringify(name)+');e.value='+JSON.stringify(value)+';e.dispatchEvent(new Event("change",{bubbles:true}));return true;})()');
 await evaluate('Array.from(document.querySelectorAll("select")).find(x=>x.getAttribute("aria-label")==="Comparison scenario").focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});await until(()=>evaluate('document.querySelector("#private-portfolio-stress").innerText.includes("Scenario 3 minus 1: Increase")'),"keyboard comparison");
 await select("Reference scenario","3");await until(()=>evaluate('document.querySelector("#private-portfolio-stress").innerText.includes("Scenario 3 minus 3: No change")'),"identical scenario exact zero");
 await select("Comparison scenario","2");await until(()=>evaluate('document.querySelector("#private-portfolio-stress").innerText.includes("Scenario 2 minus 3: Decrease")'),"reverse pair exact negative");
 for(const width of [320,390,768,1280,1536]){await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width<768});assert(await evaluate("document.documentElement.scrollWidth<="+(width+2)+"&&window.innerWidth<="+(width+2)));}
 await call("Emulation.setEmulatedMedia",{media:"print"});assert(await evaluate('Array.from(document.querySelectorAll("#private-portfolio-stress table")).every(x=>getComputedStyle(x.closest(".print\\\\:hidden")).display==="none")'));await call("Emulation.setEmulatedMedia",{media:"screen"});
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});const output=path.join(downloadDir,"quantai-portfolio-stress-private-summary.json");
 await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"redacted export");assert.equal(fs.readFileSync(output,"utf8"),await v.redactedStressReceipt(await v.runStressDemo(),"generated_demo"));fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate('(()=>{window.__originalDigest=crypto.subtle.digest.bind(crypto.subtle);crypto.subtle.digest=(...args)=>new Promise(resolve=>setTimeout(()=>resolve(window.__originalDigest(...args)),600));return true})()');await evaluate(button("Download redacted JSON"));await select("File identity mode","local_computed");await pause(1000);assert(!fs.existsSync(output),"stale redacted export after changed input");await evaluate('(()=>{crypto.subtle.digest=window.__originalDigest;delete window.__originalDigest;return true})()');
 await evaluate(button("Clear / cancel"));const {portfolio,scenario}=v.demoStressBytes(),raw=decode(portfolio);raw.positions[0].mark=null;const missing=path.join(profile,"generated-missing-mark.json");fs.writeFileSync(missing,JSON.stringify(raw));const doc=await call("DOM.getDocument"),nodeId=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#stress-portfolio"})).nodeId;await call("DOM.setFileInputFiles",{nodeId,files:[missing]});
 await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(new TextDecoder().decode(scenario))+'],"generated-scenario.json",{type:"application/json"}));document.querySelector("#stress-scenario").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true})()');await select("File identity mode","local_computed");await evaluate('document.querySelector("#private-portfolio-stress input[type=checkbox]").click()');await evaluate(button("Run hypothetical stress"));await until(()=>evaluate('document.querySelector("#private-portfolio-stress").innerText.includes("Comparison withheld: whole baseline is unavailable")'),"withheld comparison");
 assert(await evaluate('!document.querySelector("[aria-label=\\"Exact scenario comparison table\\"]")&&!document.querySelector("[aria-label=\\"Reference scenario\\"]")&&document.querySelector("#private-portfolio-stress").innerText.includes("Missing active marks: 1")&&document.querySelector("#private-portfolio-stress").innerText.includes("never fabricate a zero mark")'));await evaluate(button("Clear / cancel"));assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),storage);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("v68 real Chrome 320/390/768/1280/1536: exact signed pair comparison, keyboard, same/reverse, print+JSON redaction, stale export cancellation, generated missing evidence withheld, zero HTTP/storage/overflow.");await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
