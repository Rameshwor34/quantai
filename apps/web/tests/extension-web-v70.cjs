// M1217–1224: private browser Evidence Desk, strict family, digest, semantic checks and redacted report.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_DESK_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("privateEvidenceDesk"),s=load("externalStrategyValidation"),f=load("externalForecastValidation"),p=load("privatePortfolioIntake"),paper=load("paperReceipt");
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex");
async function receipts(){
 const sd={basis:"gross",calendar:"business_daily"};
 const strat=await s.browserReceipt(await s.validateExternalCsv(enc(s.DEMO_CSV),sd));
 const fc=await f.forecastBrowserReceipt(await f.validateForecastCsv(f.demoForecastBytes(),f.DEMO_FORECAST_DECLARATION));
 const port=await p.portfolioBrowserReceipt(await p.validatePortfolioJson(p.demoPortfolioBytes()));
 const pp=new TextDecoder().decode(paper.demoPaperBytes());
 const missing=JSON.parse(new TextDecoder().decode(p.demoPortfolioBytes()));missing.positions[0].mark=null;
 const incomplete=await p.portfolioBrowserReceipt(await p.validatePortfolioJson(enc(JSON.stringify(missing))));
 const blank=f.FORECAST_HEADER+"\nSYN_A,2024-01-01T00:00:00Z,2024-01-01T01:00:00Z,,,0.4,\n";
 const noPair=await f.forecastBrowserReceipt(await f.validateForecastCsv(enc(blank),{horizon_minutes:60,as_of_utc:"2024-01-01T02:00:00Z",block_length_issue_clusters:2}));
 return {strategy:strat,forecast:fc,portfolio:port,paper:pp,incomplete,noPair};
}
function reseal(text,mutate){const e=JSON.parse(text);mutate(e.body);e.content_sha256=hash(v.deskCanonical(e.body));return v.deskCanonical(e)+"\n";}
async function run(){
 const rx=await receipts(),demo=await v.demoDeskReceipts(),view=load("deskInterpretation").deskView;
 const prior=await v.deskSummaryReceipt(demo);
 const all=view(v.deskSummary(demo),"all","all");assert.deepEqual(all.counts,{descriptive:3,withheld:0,halted:1});
 assert.equal(all.rows[1].paired,27);assert.equal(all.rows[1].count,33);assert.equal(all.rows[2].paired,null);
 assert.equal(view(v.deskSummary(demo),"forecast","halted").visible.length,0);
 assert.equal(view(v.deskSummary(demo),"paper","halted").visible[0].ordinal,4);
 assert(all.rows[3].origin.includes("never live-account evidence"));
 const items=[...demo.slice(0,1),await v.admitDeskReceipt(enc(rx.incomplete),"portfolio",hash(rx.incomplete)),await v.admitDeskReceipt(enc(rx.noPair),"forecast",hash(rx.noPair)),await v.admitDeskReceipt(enc(rx.paper),"paper",hash(rx.paper))];
 const mixed=view(v.deskSummary(items),"all","withheld");assert.deepEqual(mixed.visible.map(r=>r.ordinal),[2,3]);assert.equal(mixed.visible[0].paired,null);assert.equal(mixed.visible[1].paired,0);
 assert(mixed.visible[0].meaning.includes("not interpret missing values as zero"));assert(mixed.visible[1].meaning.includes("not zero performance"));
 assert(mixed.rows[3].origin.includes("synthetic fixture"));assert(mixed.rows[0].origin.includes("not independent"));
 assert.equal(view(v.deskSummary([]),"all","all").visible.length,0);
 assert.equal(await v.deskSummaryReceipt(demo),prior);
 assert(!JSON.stringify(mixed).includes(items[0].fileSha));assert(!JSON.stringify(mixed).includes("2024-"));
 assert.throws(()=>v.deskSummary([...demo,demo[0]]),/duplicate/i);
 console.log("Evidence desk exact receipt outcomes, zero vs unavailable, intersected filters, paper scope, immutable summary and no source identifiers passed.");
}

async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-evidence-v70-"));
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
  const button=label=>"Array.from(document.querySelectorAll('#private-evidence-desk button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
  await call("Page.enable");await call("DOM.enable");await call("Network.enable");
  await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
  await call("Page.navigate",{url:origin+base+"evidence-desk/"});
  await until(()=>evaluate('document.querySelector("#desk-receipt")?.disabled===true&&typeof crypto.subtle.digest==="function"'),"initial declared receipt controls");
  await pause(1400);assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
  const persistentBefore=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');
  await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
  await evaluate('Array.from(document.querySelectorAll("#private-evidence-desk button")).find(b=>b.textContent.includes("Load four generated examples")).focus()');
  await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",windowsVirtualKeyCode:32,text:" "});
  await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
  await until(()=>evaluate('document.querySelectorAll("#desk-report article").length===4'),"offline keyboard generated examples");
  assert(await evaluate('document.querySelector("#desk-report").innerText.includes("33 issued forecast rows")'));
  assert(await evaluate('document.querySelector("#desk-report").innerText.includes("18 paper events")'));
  assert(await evaluate('document.querySelector("#desk-report").innerText.includes("Sources recomputed: 0")'));
  assert(await evaluate('document.querySelector("#desk-report").innerText.includes("not cleared")'));
  assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
  for(const width of [320,390,768,1280,1536]){
   await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width<768});await pause(180);
   assert(await evaluate("document.documentElement.scrollWidth<= "+(width+2)+" && window.innerWidth<= "+(width+2)));
  }
  await evaluate('document.querySelector("#desk-filter-family").focus()');
  await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
  await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
  await until(()=>evaluate('document.querySelector("#desk-filter-family").value==="paper"&&document.querySelectorAll("table[aria-label=\\"Receipt evidence cross-check\\"] tbody tr").length===1'),"keyboard family filter");
  assert(await evaluate('document.querySelector("#desk-report").innerText.includes("never live-account evidence")'));
  await evaluate('document.querySelector("#desk-filter-outcome").focus()');
  await call("Input.dispatchKeyEvent",{type:"keyDown",key:"ArrowDown",code:"ArrowDown",windowsVirtualKeyCode:40});
  await call("Input.dispatchKeyEvent",{type:"keyUp",key:"ArrowDown",code:"ArrowDown",windowsVirtualKeyCode:40});
  await until(()=>evaluate('document.querySelector("#desk-report").innerText.includes("No receipts match these filters")'),"intersected empty filter");
  assert(await evaluate('document.querySelectorAll("#desk-report article").length===4'));

  const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);
  await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
  const output=path.join(downloadDir,"quantai-private-evidence-desk-summary.json");
  await evaluate(button("Download private summary JSON"));await until(()=>fs.existsSync(output),"redacted summary export");
  const first=fs.readFileSync(output,"utf8"),expected=await v.deskSummaryReceipt(await v.demoDeskReceipts());
  assert.equal(first,expected);fs.renameSync(output,path.join(downloadDir,"first.json"));
  await evaluate(button("Download private summary JSON"));await until(()=>fs.existsSync(output),"repeat summary");assert.equal(fs.readFileSync(output,"utf8"),first);
  await call("Emulation.setEmulatedMedia",{media:"print"});
  assert(await evaluate('getComputedStyle(document.querySelector("#desk-receipt").closest(".print\\\\:hidden")).display==="none"'));
  assert(await evaluate('getComputedStyle(document.querySelector("#desk-report")).display!=="none"'));
  await call("Emulation.setEmulatedMedia",{media:"screen"});
  await evaluate(button("Reset review filters"));
  await evaluate(button("Remove receipt 2"));await until(()=>evaluate('document.querySelectorAll("#desk-report article").length===3&&document.querySelector("#desk-report").innerText.includes("Missing families: Binary forecasts")'),"remove and missing family");
  await evaluate(button("Clear all / cancel"));await until(()=>evaluate('document.querySelectorAll("#desk-report article").length===0'),"clear generated");
  await evaluate('document.querySelector("[aria-label=\\"Receipt family\\"]").focus()');
  await call("Input.dispatchKeyEvent",{type:"keyDown",key:"ArrowDown",code:"ArrowDown",windowsVirtualKeyCode:40});
  await call("Input.dispatchKeyEvent",{type:"keyUp",key:"ArrowDown",code:"ArrowDown",windowsVirtualKeyCode:40});
  await until(()=>evaluate('document.querySelector("[aria-label=\\"Receipt family\\"]").value==="strategy"'),"keyboard family declaration");
  async function enterPin(value){
   await evaluate('document.querySelector("[aria-label=\\"Expected file SHA-256\\"]").focus()');
   await call("Input.insertText",{text:value});
   await until(()=>evaluate('document.querySelector("#desk-receipt").disabled===false'),"keyboard supplied pin");
  }
  const rx=await receipts(),goodFile=path.join(profile,"generated-browser-strategy.json"),badFile=path.join(profile,"generated-resealed-strategy.json");
  fs.writeFileSync(goodFile,rx.strategy);const bad=reseal(rx.strategy,b=>b.coverage.observations++);fs.writeFileSync(badFile,bad);
  const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#desk-receipt"})).nodeId;
  await enterPin("0".repeat(64));await call("DOM.setFileInputFiles",{nodeId:input,files:[goodFile]});
  await until(()=>evaluate('document.querySelector("#private-evidence-desk [role=alert]")?.innerText.includes("does not match")'),"wrong full SHA rejection");
  assert(await evaluate('document.querySelectorAll("#desk-report article").length===0'));
  await enterPin(hash(bad));await call("DOM.setFileInputFiles",{nodeId:input,files:[badFile]});
  await until(()=>evaluate('document.querySelector("#private-evidence-desk [role=alert]")?.innerText.includes("Coverage arithmetic mismatch")'),"resealed inconsistent aggregate rejection");
  await enterPin(hash(rx.strategy));await call("DOM.setFileInputFiles",{nodeId:input,files:[goodFile]});
  await until(()=>evaluate('document.querySelectorAll("#desk-report article").length===1 && document.querySelector("#desk-report").innerText.includes("User-supplied pin matches")'),"native file receipt import");
  assert(await evaluate('document.querySelector("#desk-receipt").files.length===0'));
  assert(await evaluate('document.querySelector("[aria-label=\\"Expected file SHA-256\\"]").value===""'));
  await enterPin(hash(rx.strategy));await call("DOM.setFileInputFiles",{nodeId:input,files:[goodFile]});
  await until(()=>evaluate('document.querySelector("#private-evidence-desk [role=alert]")?.innerText.includes("Duplicate receipt")'),"duplicate import rejection");
  assert(await evaluate('document.querySelectorAll("#desk-report article").length===1'));
  await evaluate('document.querySelector("[aria-label=\\"Receipt family\\"]").focus()');
  await call("Input.dispatchKeyEvent",{type:"keyDown",key:"ArrowDown",code:"ArrowDown",windowsVirtualKeyCode:40});
  await call("Input.dispatchKeyEvent",{type:"keyUp",key:"ArrowDown",code:"ArrowDown",windowsVirtualKeyCode:40});
  await until(()=>evaluate('document.querySelector("[aria-label=\\"Receipt family\\"]").value==="forecast"'),"keyboard second family");
  await enterPin(hash(rx.forecast));
  await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(rx.forecast)+'],"generated-drop.json",{type:"application/json"}));document.querySelector("#desk-receipt").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');
  await until(()=>evaluate('document.querySelectorAll("#desk-report article").length===2'),"drop matched forecast");
  assert(await evaluate('!document.querySelector("#desk-report").innerText.includes("2024-")'));
  await call("Emulation.setDeviceMetricsOverride",{width:1536,height:900,deviceScaleFactor:1,mobile:false});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
  await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
  await evaluate(button("Clear all / cancel"));await until(()=>evaluate('document.querySelectorAll("#desk-report article").length===0'),"clear private desk");
  assert(await evaluate('document.querySelector("#desk-filter-family").value==="all"&&document.querySelector("#desk-filter-outcome").value==="all"'));
  await evaluate('document.querySelector("[aria-label=\\"Receipt family\\"]").focus()');
  await call("Input.dispatchKeyEvent",{type:"keyDown",key:"ArrowDown",code:"ArrowDown",windowsVirtualKeyCode:40});
  await call("Input.dispatchKeyEvent",{type:"keyUp",key:"ArrowDown",code:"ArrowDown",windowsVirtualKeyCode:40});
  await call("Input.dispatchKeyEvent",{type:"keyDown",key:"ArrowDown",code:"ArrowDown",windowsVirtualKeyCode:40});
  await call("Input.dispatchKeyEvent",{type:"keyUp",key:"ArrowDown",code:"ArrowDown",windowsVirtualKeyCode:40});
  await until(()=>evaluate('document.querySelector("[aria-label=\\"Receipt family\\"]").value==="forecast"'),"withheld family");
  await enterPin(hash(rx.noPair));
  await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(rx.noPair)+'],"generated-nopair.json",{type:"application/json"}));document.querySelector("#desk-receipt").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');
  await until(()=>evaluate('document.querySelector("#desk-report").innerText.includes("No eligible paired forecast rows")'),"withheld forecast interpretation");
  assert(await evaluate('document.querySelector("#desk-report").innerText.includes("not zero performance")'));
  await evaluate(button("Clear all / cancel"));

  assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),persistentBefore);
  assert.equal(requests.filter(r=>["Fetch","XHR"].includes(r.type)||r.method==="POST").length,0,JSON.stringify(requests));
  console.log("390px/1536px offline Chrome: keyboard generated demo, separate counts, print/exact repeat redacted export, remove/missing, wrong SHA and resealed mismatch rejection, native file retry/duplicate/drop, clear and no upload/fetch/storage change passed.");
  await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}



run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
