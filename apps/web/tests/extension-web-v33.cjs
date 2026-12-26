// M1297-1304: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_STRESS_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("privatePortfolioStress"),p=load("privatePortfolioIntake");
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex"),local={mode:"local_computed"};
const decode=x=>JSON.parse(new TextDecoder().decode(x)),encode=x=>enc(JSON.stringify(x));
async function run(){
 const {portfolio,scenario}=v.demoStressBytes(),r=await v.runStressDemo(),b=r.receipt;
 assert.equal(b.baseline.nav_base_minor.numerator,"20700");
 assert.deepEqual(b.scenarios.map(x=>x.stressed_nav_base_minor),[{numerator:"20700",denominator:"1"},{numerator:"203143",denominator:"10"},{numerator:"32350",denominator:"1"}]);
 assert.deepEqual(b.scenarios[1].total_change_base_minor,{numerator:"-3857",denominator:"10"});
 const localRun=await v.validatePrivateStress(portfolio,scenario,local);assert.deepEqual(localRun.receipt,b);
 const text=await v.redactedStressReceipt(r,"generated_demo"),summary=JSON.parse(text);
 assert.equal(summary.content_sha256,hash(JSON.stringify(summary.body)));assert(!Object.values(summary.body.authorization).some(Boolean));
 assert.equal(await v.redactedStressReceipt(r,"generated_demo"),text);
 for(const bad of ["USD","EUR","JPY","SYN-EU","2026-","20700","203143","nav_base_minor",p.PORTFOLIO_DEMO_PIN,v.STRESS_DEMO_PIN])assert(!text.includes(bad),bad);
 const admitted=[r.receipt],fixtures=[{portfolio:Buffer.from(portfolio).toString("base64"),scenario:Buffer.from(scenario).toString("base64")}];
 for(const kind of ["absent","stale","missingfx","stalefx","extra"]){
  const raw=decode(portfolio);
  if(kind==="absent")raw.positions[0].mark=null;
  if(kind==="stale")raw.positions[0].mark.event_at="2026-01-02T15:29:59Z";
  if(kind==="missingfx")raw.fx_quotes.pop(0);
  if(kind==="stalefx")raw.fx_quotes[0].event_at="2026-01-02T15:29:59Z";
  if(kind==="extra"){const extra=structuredClone(raw.positions[0]);extra.instrument="SYN-EXTRA";extra.quantity_units="2";extra.units_per_lot="1";extra.mark.price_major="3";raw.positions.push(extra);}
  const pv=encode(raw),x=await v.validatePrivateStress(pv,scenario,local);admitted.push(x.receipt);fixtures.push({portfolio:Buffer.from(pv).toString("base64"),scenario:Buffer.from(scenario).toString("base64")});
  if(kind!=="extra")assert(x.receipt.scenarios.every(y=>!y.complete&&v.AMOUNTS.every(k=>y[k]===null)&&y.currency_contributions.every(z=>v.AMOUNTS.every(k=>z[k]===null))));
 }
 const rejects=[];
 for(const pct of ["-100","501","1e2","01","+5","0.0000001","NaN",true,1.5,null,"-999",""]){const x=decode(scenario);x.scenarios[1].currency_price_shocks[0].percent=pct;rejects.push(encode(x));}
 for(const mut of [x=>x.base_currency="EUR",x=>x.scenarios[0].scenario_id=2,x=>x.scenarios=[],x=>x.scenarios[1].fx_shocks[0].currency="USD",x=>x.scenarios[1].fx_shocks[0].currency="CAD",x=>x.scenarios[1].instrument_price_shocks[0].instrument="FAKE",x=>x.scenarios[1].currency_price_shocks.push(x.scenarios[1].currency_price_shocks[0]),x=>x.scenarios[0].other=1,x=>x.local_overlay="additive"]){const x=decode(scenario);mut(x);rejects.push(encode(x));}
 rejects.push(enc(new TextDecoder().decode(scenario).replace('"mode":','"mode":null,"mode":')),new Uint8Array(v.STRESS_MAX_BYTES+1),new Uint8Array(0),enc("bad"));
 for(const x of rejects)await assert.rejects(v.validatePrivateStress(portfolio,x,local));
 await assert.rejects(v.validatePrivateStress(portfolio,scenario,{mode:"supplied",portfolio:"0".repeat(64),scenario:v.STRESS_DEMO_PIN}));
 await assert.rejects(v.validatePrivateStress(portfolio,portfolio,local));
 if(process.argv.includes("--parity")){console.log(JSON.stringify({admitted,fixtures}));return;}
 console.log("Exact base and stress oracles, 4 incomplete baseline variants, extra-position control, "+(rejects.length+2)+" hostile inputs, redacted deterministic export passed.");
}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-stress-v33-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#private-portfolio-stress button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"portfolio-stress/"});
 await until(()=>evaluate('document.querySelector("#stress-portfolio")&&typeof crypto.subtle.digest==="function"'),"initial page");
 await pause(1400);assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 const persistentBefore=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');
 await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 await evaluate('Array.from(document.querySelectorAll("#private-portfolio-stress button")).find(b=>b.textContent.includes("Run generated example")).focus()');
 await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",windowsVirtualKeyCode:32,text:" "});await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
 await until(()=>evaluate('document.querySelectorAll("#private-portfolio-stress article").length===3'),"offline demo");
 await evaluate('Array.from(document.querySelectorAll("select")).find(x=>x.getAttribute("aria-label")==="Selected scenario").focus()');
 await call("Input.dispatchKeyEvent",{type:"keyDown",key:"ArrowDown",code:"ArrowDown",windowsVirtualKeyCode:40});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"ArrowDown",code:"ArrowDown",windowsVirtualKeyCode:40});
 await until(()=>evaluate('document.querySelector("#private-portfolio-stress").innerText.includes("-3857/10")'),"exact negative scenario attribution");
 assert(await evaluate('document.querySelector("#private-portfolio-stress").innerText.includes("-3.8570")'));
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);
 await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
 const output=path.join(downloadDir,"quantai-portfolio-stress-private-summary.json");
 await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"redacted export");
 const first=fs.readFileSync(output,"utf8");assert.equal(first,await v.redactedStressReceipt(await v.runStressDemo(),"generated_demo"));fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"repeat export");assert.equal(fs.readFileSync(output,"utf8"),first);
 await call("Emulation.setEmulatedMedia",{media:"print"});assert(await evaluate('getComputedStyle(document.querySelector("#private-portfolio-stress table").closest(".print\\\\:hidden")).display==="none"'));await call("Emulation.setEmulatedMedia",{media:"screen"});
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('document.querySelectorAll("#private-portfolio-stress article").length===0'),"clear");
 const {portfolio,scenario}=v.demoStressBytes(),good=path.join(profile,"synthetic-portfolio.json");fs.writeFileSync(good,portfolio);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#stress-portfolio"})).nodeId;
 await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(new TextDecoder().decode(scenario))+'],"synthetic-scenario.json",{type:"application/json"}));document.querySelector("#stress-scenario").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');
 await evaluate('document.querySelector("#private-portfolio-stress select").focus()');
 await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
 await until(()=>evaluate('Array.from(document.querySelectorAll("input")).some(x=>x.getAttribute("aria-label")==="portfolio expected SHA-256")'),"supplied pins");
 async function enter(k,x){await evaluate('document.querySelector('+JSON.stringify('[aria-label="'+k+' expected SHA-256"]')+').focus()');await call("Input.insertText",{text:x});}
 await enter("portfolio","0".repeat(64));await enter("scenario",hash(scenario));
 await evaluate('document.querySelector("#private-portfolio-stress input[type=checkbox]").click()');
 await evaluate(button("Run hypothetical stress"));await until(()=>evaluate('document.querySelector("#private-portfolio-stress [role=alert]")?.innerText.includes("do not match")'),"incorrect pin");
 assert(await evaluate('document.querySelectorAll("#private-portfolio-stress article").length===0'));
 await evaluate('Array.from(document.querySelectorAll("input")).find(x=>x.getAttribute("aria-label")==="portfolio expected SHA-256").select()');await enter("portfolio",hash(portfolio));
 await evaluate(button("Run hypothetical stress"));await until(()=>evaluate('document.querySelectorAll("#private-portfolio-stress article").length===3'),"pin retry");
 await call("Emulation.setDeviceMetricsOverride",{width:1536,height:900,deviceScaleFactor:1,mobile:false});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('document.querySelectorAll("#private-portfolio-stress article").length===0'),"clear private inputs");
 assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),persistentBefore);
 assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390px/1536px offline Chrome: keyboard demo and scenario change, negative exact attribution, repeated redacted JSON, print redaction, file/drop, dual pin retry, clear, no HTTP/storage change passed.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
