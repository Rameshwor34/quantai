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
 const rx=await receipts(),demo=await v.demoDeskReceipts();
 assert.equal(demo.length,4);assert.deepEqual(demo.map(x=>[x.kind,x.reported_unit,x.reported_units,x.paired_support_count]),[
 ["strategy","paired_return_observations",6,6],["forecast","issued_forecast_rows",33,27],["portfolio","fixed_basket_snapshot",1,null],["paper","paper_events",18,null]]);
 let admitted=[];
 for(const kind of v.DESK_KINDS){const text=rx[kind],row=await v.admitDeskReceipt(enc(text),kind,hash(text));assert.equal(row.pinOrigin,"user_supplied_pin_matches");admitted=v.appendDeskReceipt(admitted,row);}
 assert.equal((await v.admitDeskReceipt(enc(rx.incomplete),"portfolio",hash(rx.incomplete))).status,"whole_nav_withheld");
 assert.equal((await v.admitDeskReceipt(enc(rx.noPair),"forecast",hash(rx.noPair))).status,"no_paired_forecast_support");
 const summary=v.deskSummary(admitted),text=await v.deskSummaryReceipt(admitted),e=JSON.parse(text);
 assert.equal(e.schema,"quantai-private-browser-evidence-desk-envelope-v1");assert.equal(e.content_sha256,hash(JSON.stringify(e.body)));
 assert.deepEqual(e.body.items.map(x=>x.reported_units),[6,33,1,18]);assert.equal(e.body.sources_recomputed,0);
 assert(!Object.values(e.body.authorization).some(Boolean));assert.deepEqual(e.body.missing_kinds,[]);
 assert.equal(await v.deskSummaryReceipt(admitted),text);
 for(const forbidden of [paper.PAPER_PIN,p.PORTFOLIO_DEMO_PIN,f.DEMO_FORECAST_PIN,"USD","EUR","2024-","2026-","total_return","brier","nav_base_minor","SYN0","SYN-EU","receipt_file_sha256","filename","path","fileSha"])assert(!text.includes(forbidden),forbidden);
 assert.deepEqual(v.deskSummary([]).missing_kinds,v.DESK_KINDS);
 assert.throws(()=>v.appendDeskReceipt(admitted,admitted[0]));
 const fifth=await v.admitDeskReceipt(enc(rx.incomplete),"portfolio",hash(rx.incomplete));
 admitted=v.appendDeskReceipt(admitted,fifth);assert.throws(()=>v.appendDeskReceipt(admitted,admitted[0]));
 assert.throws(()=>v.deskSummary([{...demo[0],status:"fake private customer name"}]));
 const rejects=[
  {kind:"strategy",text:rx.strategy,pin:"0".repeat(64)},
  {kind:"forecast",text:rx.strategy},{kind:"portfolio",text:rx.forecast},{kind:"paper",text:rx.portfolio},
  {kind:"strategy",text:JSON.stringify(JSON.parse(rx.strategy).body)},
  {kind:"strategy",text:rx.strategy.replace('"body":','"body":null,"body":')},
  {kind:"strategy",text:rx.strategy.replace('"body":','"\\u0062ody":null,"body":')},
  {kind:"strategy",text:rx.strategy.trim()},
  {kind:"strategy",text:JSON.stringify(JSON.parse(rx.strategy),null,2)},
  {kind:"strategy",text:rx.strategy.replace('"observations":6','"observations":7')},
  {kind:"strategy",text:reseal(rx.strategy,b=>b.coverage.observations=7)},
  {kind:"strategy",text:reseal(rx.strategy,b=>b.strategy.annual_volatility=-1)},
  {kind:"strategy",text:reseal(rx.strategy,b=>b.provenance.independent_validation="established")},
  {kind:"strategy",text:reseal(rx.strategy,b=>b.cost_sensitivity.scenarios[0].strategy.total_return=.5)},
  {kind:"strategy",text:reseal(rx.strategy,b=>b.raw_customer_input=["hidden identity"])},
  {kind:"forecast",text:reseal(rx.forecast,b=>b.coverage.future_targets++)},
  {kind:"forecast",text:reseal(rx.forecast,b=>b.paired.count++)},
  {kind:"forecast",text:reseal(rx.forecast,b=>b.model.calibration_bins[0].count++)},
  {kind:"forecast",text:reseal(rx.forecast,b=>b.uncertainty.valid_draws=1)},
  {kind:"forecast",text:reseal(rx.forecast,b=>b.uncertainty.brier_gap_interval=[1,-1])},
  {kind:"forecast",text:reseal(rx.forecast,b=>b.model.clipped_log_loss=999)},
  {kind:"portfolio",text:reseal(rx.portfolio,b=>b.complete_portfolio.nav_base_minor.numerator="20000")},
  {kind:"portfolio",text:reseal(rx.portfolio,b=>b.complete_portfolio.currency_value_hhi={numerator:"1",denominator:"1"})},
  {kind:"portfolio",text:reseal(rx.portfolio,b=>b.currency_exposures[0].cash_local_minor={numerator:"0",denominator:"2"})},
  {kind:"portfolio",text:reseal(rx.portfolio,b=>b.currency_exposures[1].complete_portfolio_weight={numerator:"1",denominator:"1"})},
  {kind:"portfolio",text:reseal(rx.incomplete,b=>b.complete_portfolio.nav_complete=true)},
  {kind:"portfolio",text:reseal(rx.portfolio,b=>b.currency_exposures[0].fx_route="direct")},
  {kind:"paper",text:rx.paper.replace('"cash_cents":100000','"cash_cents":100001')},
  {kind:"strategy",text:rx.strategy,pin:"A".repeat(64)},
 ];
 for(const r of rejects)await assert.rejects(()=>v.admitDeskReceipt(enc(r.text),r.kind,r.pin??hash(r.text)),undefined,r.kind);
 await assert.rejects(()=>v.admitDeskReceipt(new Uint8Array(65537),"strategy","0".repeat(64)));
 await assert.rejects(()=>v.admitDeskReceipt(new Uint8Array(131073),"paper","0".repeat(64)));
 await assert.rejects(()=>v.admitDeskReceipt(new Uint8Array(),"portfolio","0".repeat(64)));
 const page=fs.readFileSync(path.join(web,"src/app/evidence-desk/page.tsx"),"utf8");
 assert(!/\b(fetch|localStorage|sessionStorage|XMLHttpRequest|WebSocket)\b/.test(page));
 if(process.argv.includes("--parity"))console.log(JSON.stringify({receipts:rx,summary:v.deskSummary(demo)}));
 else console.log("Six admitted aggregate receipt variants, "+(rejects.length+3)+" hostile pin, frame, family and reseal controls, duplicate/max-count guard, exact repeat redacted export and no network/storage calls passed.");
}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-evidence-v31-"));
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
  assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),persistentBefore);
  assert.equal(requests.filter(r=>["Fetch","XHR"].includes(r.type)||r.method==="POST").length,0,JSON.stringify(requests));
  console.log("390px/1536px offline Chrome: keyboard generated demo, separate counts, print/exact repeat redacted export, remove/missing, wrong SHA and resealed mismatch rejection, native file retry/duplicate/drop, clear and no upload/fetch/storage change passed.");
  await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}



run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
