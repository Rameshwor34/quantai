// M1529-1536: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_COVERAGE_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("sourceCoverageReview");
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex"),decode=x=>JSON.parse(new TextDecoder().decode(x));
function seal(o){const body={...o};delete body.aggregate_sha256;return enc(v.nativeCoverageCanonical({...body,aggregate_sha256:hash(v.nativeCoverageCanonical(body))})+"\n");}
function mutate(bytes,fun){const x=decode(bytes);fun(x);return seal(x);}
// Invented contract-only fixture: uses the fixed registered metadata schema but never represents source data.
// No actual captured aggregate is bundled or emitted by the website. Positive native proof is optional local-only.
function synthetic(){
 const sources={...v.SOURCE_FIXED,current_archives:{}},chronological_coverage={},current_years={};
 for(const y of v.YEARS){
  const current=y==="2025"||y==="2026",a=current?v.ARCHIVES[y]:null,n=current?52:y==="2024"?53:52,observed=current?52:20,reconciled=current?52:19,selected_codes={};
  for(const c of v.CODES)selected_codes[c]={observed_labels:observed,reconciled_labels:reconciled,unit_labels:["SYNTHETIC TEST UNIT"],identity_triplet_count:1};
  chronological_coverage[y]={report_labels:n,contract_codes:current?a.contract_codes:12,quarantine_rows:current?0:4,all_four_common_reconciled_labels:current?52:5,selected_codes};
  if(current){
   sources.current_archives[y]={year:Number(y),source:"https://www.cftc.gov/files/dea/history/fut_fin_txt_"+y+".zip",request_start_utc:"2026-12-26T06:00:00.000001+00:00",response_complete_utc:"2026-12-26T06:00:00.000002+00:00",status:200,bytes:a.bytes,sha256:a.sha256,payload_sha256:a.payload_sha256,header_sha256:"d06466b76647943cebbdab425b2a661d53f0ab7a60f890cf1aa581d167dfd05d"};
   const candidates=y==="2025"?{"pre_transition|6d":1,"pre_transition|7d":49,"pre_transition|8d":1}:{"pre_transition|7d":48,"semiweekly|2d":1,"semiweekly|5d":1,"transition|6d":1};
   const interval_diagnostics=Object.fromEntries(Object.entries(candidates).map(([k,n])=>[k,{candidate:n,compared_exact_adjacent_source_label:n,published_oi_change_mismatch:0}]));
   current_years[y]={...chronological_coverage[y],year:Number(y),source_rows:a.source_rows,first_label:a.first_label,latest_label:a.latest_label,non_tuesday_label_count:a.non_tuesday_label_count,source_interval_day_counts:a.source_interval_day_counts,quarantine_by_code:{},max_abs_identity_residual_contracts:0,selected_codes:Object.fromEntries(v.CODES.map(c=>[c,{...selected_codes[c],missing_source_labels:0,name_labels:["SYNTHETIC TEST CONTRACT"],latest_label_status:"reconciled",interval_diagnostics}]))};
  }
 }
 const at={status:"captured_snapshot_available",latest_observed_report_label:"2026-12-21",latest_schedule_due_as_of_capture:"2026-12-23T20:30:00+00:00",latest_schedule_expected_label_status:"expected_label_observed",schedule_expected_label:"2026-12-21",archive_observation_age_calendar_days_at_capture:5,newer_release_due_since_capture:false,source_lateness_verified:false,due_schedule_labels_present:5,due_schedule_labels_known:5};
 return seal({schema:v.COVERAGE_SCHEMA,status:"official archive captured now; local aggregate only, not a live feed",sources,protocol:v.PROTOCOL,current_years,chronological_coverage,current_snapshot_clock_checks:{before_observation:{status:"capture_not_observed_yet"},at_observation:at,one_microsecond_after_observation:at,next_tentative_release_due_stale_snapshot:{...at,status:"captured_snapshot_refresh_required",newer_release_due_since_capture:true}},claims:v.CLAIMS});
}
async function run(){
 const bytes=synthetic(),r=await v.reviewCoverage(bytes,hash(bytes)),before=v.coverageSummary(r,"before"),at=v.coverageSummary(r,"at_capture"),due=v.coverageSummary(r,"next_due"),text=await v.coverageReceipt(r,"next_due");
 assert.equal(r.registeredWitness,false);assert.equal(before.annual.length,0);assert(!("latest_observed_report_label" in before.view));assert.equal(at.annual.length,8);assert.equal(due.view.status,"captured_snapshot_refresh_required");assert.equal(due.view.next_expected_label,null);assert(!due.view.source_lateness_verified);assert(!Object.values(due.claims).some(Boolean));assert.equal(text,await v.coverageReceipt(r,"next_due"));
 assert.equal(JSON.parse(text).content_sha256,hash(JSON.stringify(JSON.parse(text).body)));assert(!text.includes("SYNTHETIC TEST UNIT")&&!text.includes("SYNTHETIC TEST CONTRACT")&&!text.includes(r.fileSha));
 const rejects=[];
 for(const fn of [x=>x.claims.live_feed=true,x=>x.claims.commercial_clearance=true,x=>x.claims.raw_rows_exported=true,x=>x.protocol.units="notional",x=>x.sources.rights="free to redistribute",x=>delete x.chronological_coverage["2019"],x=>x.chronological_coverage["2026"].report_labels=53,x=>x.current_years["2025"].non_tuesday_label_count=0,x=>x.current_years["2026"].source_rows=4681,x=>x.current_years["2026"].source_interval_day_counts["7"]=49,x=>x.chronological_coverage["2020"].selected_codes["099741"].reconciled_labels=21,x=>x.chronological_coverage["2021"].all_four_common_reconciled_labels=22,x=>x.current_years["2026"].selected_codes["099741"].latest_label_status="absent",x=>x.current_years["2025"].selected_codes["133742"].interval_diagnostics["pre_transition|7d"].candidate=48,x=>x.current_years["2026"].selected_codes["099741"].interval_diagnostics["semiweekly|5d"].published_oi_change_mismatch=2,x=>x.current_years["2025"].quarantine_by_code.AAAAAA=1,x=>x.sources.current_archives["2026"].sha256="0".repeat(64),x=>x.sources.current_archives["2026"].request_start_utc="2026-12-26T06:00:01.000000+00:00",x=>x.current_snapshot_clock_checks.before_observation.report_labels=52,x=>x.current_snapshot_clock_checks.next_tentative_release_due_stale_snapshot.source_lateness_verified=true,x=>x.current_snapshot_clock_checks.next_tentative_release_due_stale_snapshot.status="missing_report",x=>x.current_snapshot_clock_checks.next_tentative_release_due_stale_snapshot.schedule_expected_label="2026-12-28"])rejects.push(mutate(bytes,fn));
 rejects.push(enc(new TextDecoder().decode(bytes).trim()),enc(new TextDecoder().decode(bytes).replace('"schema":','"schema":null,"schema":')),new Uint8Array(v.COVERAGE_MAX_BYTES+1),new Uint8Array(0));
 for(const x of rejects)await assert.rejects(v.reviewCoverage(x,hash(x)));
 await assert.rejects(v.reviewCoverage(bytes,"0".repeat(64)));
 let native=null;
 if(process.env.QUANTAI_CFTC_AGGREGATE_WITNESS){const b=new Uint8Array(fs.readFileSync(process.env.QUANTAI_CFTC_AGGREGATE_WITNESS)),w=await v.reviewCoverage(b,hash(b));assert.equal(w.registeredWitness,true);native=v.coverageSummary(w,"at_capture");assert.equal(native.annual.at(-1).report_labels,52);assert.equal(native.annual.at(-1).contract_codes,112);}
 if(process.argv.includes("--parity")){console.log(JSON.stringify({synthetic:{before,at,due},native}));return;}
 console.log("Synthetic-only contract fixture, exact ensure_ascii canonical form, 8 annual years, 3 capture states, "+(rejects.length+1)+" hostile controls; "+(native?"local actual native receipt proof passed.":"no local native receipt supplied."));
}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-coverage-v42-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#source-coverage button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"source-coverage/"});
 await until(()=>evaluate('document.querySelector("#coverage-file")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);
 assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));assert(await evaluate('document.querySelector("#source-coverage").innerText.includes("There is no default market-data result")'));
 const persistentBefore=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');
 await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 const actual=process.env.QUANTAI_CFTC_AGGREGATE_WITNESS,bytes=actual?new Uint8Array(fs.readFileSync(actual)):synthetic(),good=path.join(profile,"local-aggregate.json");fs.writeFileSync(good,bytes);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#coverage-file"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 async function enter(x){await evaluate('document.querySelector("#source-coverage input[maxlength]").focus()');await call("Input.insertText",{text:x});}
 await enter("0".repeat(64));await evaluate(button("Review native aggregate"));await until(()=>evaluate('document.querySelector("#source-coverage [role=alert]")?.innerText.includes("does not match")'),"wrong pin");
 await evaluate('document.querySelector("#source-coverage input[maxlength]").select()');await enter(hash(bytes));await evaluate('Array.from(document.querySelectorAll("#source-coverage button")).find(b=>b.textContent.includes("Review native aggregate")).focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",windowsVirtualKeyCode:32,text:" "});await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
 await until(()=>evaluate('document.querySelectorAll("#source-coverage article").length===4'),"native receipt pin retry");
 assert.equal(await evaluate('document.querySelectorAll("#source-coverage [aria-label=\\"Scrollable annual coverage table\\"] tbody tr").length'),8);
 await evaluate('Array.from(document.querySelectorAll("#source-coverage select")).find(x=>x.getAttribute("aria-label")==="Review clock").focus()');
 async function press(key,code,vk){await call("Input.dispatchKeyEvent",{type:"keyDown",key,code,windowsVirtualKeyCode:vk});await call("Input.dispatchKeyEvent",{type:"keyUp",key,code,windowsVirtualKeyCode:vk});}
 await press("Home","Home",36);await until(()=>evaluate('document.querySelector("#source-coverage").innerText.includes("capture not observed yet")&&document.querySelectorAll("#source-coverage tbody tr").length===0'),"before capture withhold");
 await press("End","End",35);await until(()=>evaluate('document.querySelector("#source-coverage").innerText.includes("Refresh required; original source lateness not verified")'),"next tentative due");
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});const output=path.join(downloadDir,"quantai-private-cftc-coverage-summary.json");
 await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"redacted export");const first=fs.readFileSync(output,"utf8");assert.equal(first,await v.coverageReceipt(await v.reviewCoverage(bytes,hash(bytes)),"next_due"));fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"repeat export");assert.equal(fs.readFileSync(output,"utf8"),first);
 await evaluate('document.querySelector("#source-coverage details summary").click()');assert(await evaluate('document.querySelector("#source-coverage details").innerText.includes("'+hash(bytes)+'")'));
 await call("Emulation.setEmulatedMedia",{media:"print"});assert(await evaluate('getComputedStyle(document.querySelector("#source-coverage details")).display==="none"'));await call("Emulation.setEmulatedMedia",{media:"screen"});
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('document.querySelectorAll("#source-coverage article").length===0'),"clear");
 await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(new TextDecoder().decode(bytes))+'],"local-drop.json",{type:"application/json"}));document.querySelector("#coverage-file").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');await enter(hash(bytes));await evaluate(button("Review native aggregate"));await until(()=>evaluate('document.querySelectorAll("#source-coverage article").length===4'),"local drop");
 await call("Emulation.setDeviceMetricsOverride",{width:1536,height:900,deviceScaleFactor:1,mobile:false});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('document.querySelectorAll("#source-coverage article").length===0'),"clear");
 assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),persistentBefore);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390px/1536px offline Chrome: "+(actual?"actual local native aggregate":"synthetic test-only contract")+", native pin retry via keyboard, before-capture withholding, due refresh, 8-year/4-code coverage, repeat redacted export, print omission, file/drop/clear, zero HTTP/storage change passed.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
