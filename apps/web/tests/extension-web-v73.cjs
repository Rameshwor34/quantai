// M1401–1408 exact browser/native OHLCV support parity with generated fixtures only.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){if(cache.has(name))return cache.get(name);const f=path.join(web,"src","lib",name+".ts"),code=ts.transpileModule(fs.readFileSync(f,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText,m=new Module(f,module);m.filename=f;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,f);cache.set(name,m.exports);return m.exports;}
const v=load("privateMarketIntake"),canon=load("privateEvidenceDesk").deskCanonical,hash=x=>createHash("sha256").update(x).digest("hex"),enc=x=>new TextEncoder().encode(x),decode=x=>new TextDecoder().decode(x),meta=x=>JSON.parse(decode(x)),encode=x=>enc(JSON.stringify(x)),local={mode:"local_computed"},retro="retrospective_declared_row_availability",cap="capture_only",cut="2026-01-03T12:00:00Z",capture="2026-01-06T00:00:00Z";
async function run(){
 const h=load("marketClockProvenance");
 for(const x of ["2026-01-03T12:00:00Z","2024-02-29T23:59:59Z","0001-01-01T00:00:00Z","9999-12-31T23:59:59Z"])assert(h.validMarketCutoff(x),x);
 for(const x of ["2026-02-30T00:00:00Z","2026-01-01T24:00:00Z","0000-01-01T00:00:00Z","2025-02-29T00:00:00Z","2026-01-01T00:00:60Z","2026-01-01T00:00:00+00:00","2026-01-01T00:00:00Z\n",""])assert(!h.validMarketCutoff(x),x);
 assert.deepEqual(h.marketDemoDeclarations("",""),{clock:retro,cutoff:cut,clockDefault:true,cutoffDefault:true});
 assert.deepEqual(h.marketDemoDeclarations("capture_only",cut),{clock:"capture_only",cutoff:cut,clockDefault:false,cutoffDefault:false});
 const generated=await v.marketDemo(),before=await v.redactedMarketReceipt(generated,"generated_demo");
 assert.equal(h.marketFixtureState(generated),"both_exact_fixture");
 const d=v.marketDemoBytes(),mixed=await v.validateMarketIntake(d.csv,enc(decode(d.metadata)+"\n"),local,retro,cut);
 assert.equal(h.marketFixtureState(mixed),"one_exact_fixture");
 const changed=await v.validateMarketIntake(enc(decode(d.csv).replace(/\n/g,"\r\n")),enc(decode(d.metadata)+"\n"),local,retro,cut);
 assert.equal(h.marketFixtureState(changed),"neither_exact_fixture");
 const x=h.marketSupportPartition(generated);assert.equal(x.total,4);assert.deepEqual(x.parts.map(p=>p.count),[2,1,1]);assert.deepEqual(x.parts.map(p=>p.share),[.5,.25,.25]);
 const c=h.marketSupportPartition(await v.marketDemo("capture_only",cut));assert.deepEqual(c.parts.map(p=>p.count),[0,3,1]);
 assert(h.marketSupportPartition(await v.marketDemo(retro,"2025-12-31T00:00:00Z")).parts.every(p=>p.share===null));
 assert.equal(await v.redactedMarketReceipt(generated,"generated_demo"),before);
 const bad=structuredClone(generated);bad.receipt.coverage.available_cells_as_of++;assert.throws(()=>h.marketSupportPartition(bad),/reconcile/);
 console.log("Strict Gregorian UTC readiness, explicit demo defaults, exact dual-fixture matching, mutually exclusive support partition, zero denominator and immutable receipt passed.");
}

async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-market-v73-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#private-market-intake button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"market-intake/"});
 await until(()=>evaluate('!!document.querySelector("#market-csv")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);
 assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 const persistentBefore=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');
 await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 await evaluate('Array.from(document.querySelectorAll("#private-market-intake button")).find(b=>b.textContent.includes("Run generated example")).focus()');
 await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",windowsVirtualKeyCode:32,text:" "});await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
 const cell=(label,expected)=>"Array.from(document.querySelectorAll('#private-market-intake table tbody tr')).some(r=>r.querySelector('th')?.textContent==="+JSON.stringify(label)+"&&r.querySelector('td')?.textContent==="+JSON.stringify(String(expected))+")";
 await until(()=>evaluate(cell("available cells as of",2)),"offline retrospective example");
 for(const width of [320,390,768,1280,1536]){
  await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width<768});await pause(180);assert(await evaluate("document.documentElement.scrollWidth<= "+(width+2)+" && window.innerWidth<= "+(width+2)));
 }
 assert(await evaluate('document.querySelector("#market-asof").value==="2026-01-03T12:00:00Z"&&document.querySelector("#market-clock").value==="retrospective_declared_row_availability"'));
 assert(await evaluate('document.querySelector("#private-market-intake").innerText.includes("Both files exactly match the bundled synthetic fixture")'));
 assert(await evaluate('document.querySelector("#private-market-intake").innerText.includes("Available by declared clock")'));

 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
 const output=path.join(downloadDir,"quantai-market-intake-redacted-summary.json");
 await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"redacted export");
 const first=fs.readFileSync(output,"utf8");assert.equal(first,await v.redactedMarketReceipt(await v.marketDemo(),"generated_demo"));fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"repeat export");assert.equal(fs.readFileSync(output,"utf8"),first);
 await call("Emulation.setEmulatedMedia",{media:"print"});assert(await evaluate('getComputedStyle(document.querySelector("#market-private-detail")).display==="none"'));await call("Emulation.setEmulatedMedia",{media:"screen"});
 async function select(selector,value){await evaluate('(()=>{const s=document.querySelector('+JSON.stringify(selector)+');s.value='+JSON.stringify(value)+';s.dispatchEvent(new Event("change",{bubbles:true}));return true})()');}
 await select("#market-clock","capture_only");await evaluate(button("Run generated example"));
 await until(()=>evaluate(cell("available cells as of",0)),"offline capture withheld");assert(await evaluate('document.querySelector("#private-market-intake article").innerText.includes("support withheld")'));
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('!document.querySelector("#market-private-detail")'),"clear");
 const {csv,metadata}=v.marketDemoBytes(),good=path.join(profile,"synthetic-market.csv");fs.writeFileSync(good,csv);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#market-csv"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(decode(metadata))+'],"synthetic-meta.json",{type:"application/json"}));document.querySelector("#market-metadata").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');
 await select("#private-market-intake select[aria-label='File identity mode']","supplied");await until(()=>evaluate('!!document.querySelector("#market-pin-csv")'),"dual pins");
 await select("#market-clock","retrospective_declared_row_availability");
 async function enter(selector,x){await evaluate('document.querySelector('+JSON.stringify(selector)+').focus()');await call("Input.insertText",{text:x});}
 await enter("#market-asof",cut);await enter("#market-pin-csv","0".repeat(64));await enter("#market-pin-metadata",hash(metadata));await evaluate('document.querySelector("#private-market-intake input[type=checkbox]").click()');
 await evaluate('document.querySelector("#market-asof").select()');await enter("#market-asof","2026-02-30T00:00:00Z");
 assert(await evaluate('document.querySelector("#market-asof").getAttribute("aria-invalid")==="true"&&Array.from(document.querySelectorAll("#private-market-intake button")).find(b=>b.textContent==="Audit market support").disabled'));
 await evaluate('document.querySelector("#market-asof").select()');await enter("#market-asof",cut);
 await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(decode(metadata))+'],"replacement-meta.json",{type:"application/json"}));document.querySelector("#market-metadata").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');
 await until(()=>evaluate('document.querySelector("#market-pin-metadata").value===""&&document.querySelector("#market-pin-csv").value.length===64'),"replacement clears only associated pin");
 await enter("#market-pin-metadata",hash(metadata));await evaluate(button("Audit market support"));

 await until(()=>evaluate('document.querySelector("#private-market-intake [role=alert]")?.innerText.includes("do not match")'),"bad pin");assert(await evaluate('!document.querySelector("#market-private-detail")'));
 await evaluate('document.querySelector("#market-pin-csv").select()');await enter("#market-pin-csv",hash(csv));await evaluate(button("Audit market support"));await until(()=>evaluate(cell("available cells as of",2)),"dual pin retry");
 await call("Emulation.setDeviceMetricsOverride",{width:1536,height:900,deviceScaleFactor:1,mobile:false});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 await evaluate(button("Clear / cancel"));assert(await evaluate('!document.querySelector("#market-private-detail")'));assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),persistentBefore);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390px/1536px offline Chrome: keyboard demo, clock withheld, dual file/drop, pin retry, repeat redacted JSON, print privacy, clear, zero HTTP/storage changes passed.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
