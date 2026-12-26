// M1561-1568: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_COVERAGE_VISUAL_CORE||web,rel);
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
const visual=load("sourceCoverageVisuals");
async function run(){
 const bytes=synthetic(),r=await v.reviewCoverage(bytes,hash(bytes));
 const before=visual.coverageVisualModel(r,"before","2026");assert.equal(before.visible,false);assert.deepEqual(before.cells,[]);assert.deepEqual(before.breakdown,[]);assert.equal(before.currentAllSource,null);assert(before.timeline.every(x=>x.stamp===null));
 const at=visual.coverageVisualModel(r,"at_capture","2019");assert.equal(at.cells.length,32);assert.equal(at.breakdown.length,4);assert(at.cells.every(c=>c.reconciled+c.quarantined+c.notObserved===c.total));assert.equal(at.currentAllSource,null);
 assert.deepEqual([0,1,26,39,52].map(n=>visual.intensity(n,52)),[0,1,2,3,4]);for(const pair of [[-1,52],[53,52],[1,0],[1.5,52]])assert.throws(()=>visual.intensity(...pair));
 const due=visual.coverageVisualModel(r,"next_due","2026");assert.equal(due.timeline[2].active,true);assert(due.timeline[2].state.includes("no inferred report label"));assert.equal(due.currentAllSource.total,4680);
 assert.equal(due.currentAllSource.nonQuarantined+due.currentAllSource.quarantined,due.currentAllSource.total);
 assert.throws(()=>visual.coverageVisualModel(r,"at_capture","2099"));assert(visual.cellText(at.cells[0]).includes("observed quarantined"));
 if(process.env.QUANTAI_CFTC_AGGREGATE_WITNESS){const b=new Uint8Array(fs.readFileSync(process.env.QUANTAI_CFTC_AGGREGATE_WITNESS)),native=await v.reviewCoverage(b,hash(b));assert(native.registeredWitness);const w=visual.coverageVisualModel(native,"at_capture","2026");
 assert.equal(w.cells.find(c=>c.year==="2019"&&c.code==="133742").notObserved,52);assert.equal(w.cells.find(c=>c.year==="2021"&&c.code==="133742").reconciled,35);assert.deepEqual(w.currentAllSource,{total:4680,quarantined:118,nonQuarantined:4562});}
 console.log("32 exact heatmap cells, 4 separate per-year count decompositions, 5 intensity boundaries, 3 capture states, before-capture suppression and optional local native derived facts passed.");
}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-coverage-v43-"));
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
 await call("Emulation.setTouchEmulationEnabled",{enabled:true,maxTouchPoints:1});
 await call("Page.navigate",{url:origin+base+"source-coverage/"});
 await until(()=>evaluate('document.querySelector("#coverage-file")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);
 assert(await evaluate("document.documentElement.scrollWidth<=392&&window.innerWidth<=392"));assert(await evaluate('!document.querySelector("#coverage-dashboard")'));
 const persistentBefore=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');
 await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 const actual=process.env.QUANTAI_CFTC_AGGREGATE_WITNESS,bytes=actual?new Uint8Array(fs.readFileSync(actual)):synthetic(),good=path.join(profile,"local-aggregate.json");fs.writeFileSync(good,bytes);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#coverage-file"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 await evaluate('document.querySelector("#source-coverage input[maxlength]").focus()');await call("Input.insertText",{text:hash(bytes)});await evaluate(button("Review native aggregate"));
 await until(()=>evaluate('document.querySelectorAll("[data-coverage-cell]").length===32'),"all heatmap cells");
 assert.equal(await evaluate('document.querySelectorAll("#source-coverage [aria-label=\\"Scrollable annual coverage table\\"] tbody tr").length'),8);
 assert.equal(await evaluate('document.querySelectorAll("#coverage-timeline button").length'),3);assert(await evaluate("document.documentElement.scrollWidth<=392&&window.innerWidth<=392"));
 await evaluate('document.querySelector("[data-coverage-cell]").focus()');assert.equal(await evaluate('document.activeElement.dataset.coverageCell'),"2019:"+v.CODES[0]);
 async function press(key,code,vk,text){await call("Input.dispatchKeyEvent",{type:"keyDown",key,code,windowsVirtualKeyCode:vk,text});await call("Input.dispatchKeyEvent",{type:"keyUp",key,code,windowsVirtualKeyCode:vk});}
 await press("ArrowRight","ArrowRight",39);assert.equal(await evaluate('document.activeElement.dataset.coverageCell'),"2019:"+v.CODES[1]);
 await press("ArrowDown","ArrowDown",40);assert.equal(await evaluate('document.activeElement.dataset.coverageCell'),"2020:"+v.CODES[1]);
 await press("End","End",35);assert.equal(await evaluate('document.activeElement.dataset.coverageCell'),"2020:"+v.CODES.at(-1));
 await press(" ","Space",32," ");await until(()=>evaluate('Array.from(document.querySelectorAll("select")).find(x=>x.getAttribute("aria-label")==="Coverage year").value==="2020"'),"selected year");
 assert(await evaluate('document.querySelector("#coverage-cell-detail").innerText.includes("2020")'));
 // Actual touch dispatch on a different heatmap cell; scroll only that region to reveal the cell.
 await evaluate('document.querySelector("[data-coverage-cell=\\"2021:133742\\"]").scrollIntoView({block:"center",inline:"center"})');await pause(300);const point=await evaluate('(()=>{const b=document.querySelector("[data-coverage-cell=\\"2021:133742\\"]");const r=b.getBoundingClientRect();return {x:((r.left+r.right)/2-visualViewport.offsetLeft)*visualViewport.scale,y:((r.top+r.bottom)/2-visualViewport.offsetTop)*visualViewport.scale}})()');
 await call("Input.dispatchTouchEvent",{type:"touchStart",touchPoints:[point]});await call("Input.dispatchTouchEvent",{type:"touchEnd",touchPoints:[]});
 await until(()=>evaluate('document.querySelector("#coverage-cell-detail").innerText.includes("2021")&&document.querySelector("#coverage-cell-detail").innerText.includes("Micro Bitcoin futures")'),"touch exact cell label");
 assert(await evaluate('Array.from(document.querySelectorAll("select")).find(x=>x.getAttribute("aria-label")==="Coverage year").value==="2021"'));
 await evaluate('document.querySelector("#coverage-timeline button").click()');await until(()=>evaluate('!document.querySelector("#coverage-dashboard")&&document.querySelectorAll("[data-coverage-cell]").length===0'),"before capture hides all visual counts");
 assert(await evaluate('!document.querySelector("#coverage-timeline").innerText.includes("2026-12-26")&&!document.querySelector("#coverage-timeline").innerText.includes("2026-12-30")'));
 await evaluate('document.querySelectorAll("#coverage-timeline button")[2].click()');await until(()=>evaluate('document.querySelectorAll("[data-coverage-cell]").length===32&&document.querySelector("#source-coverage").innerText.includes("Refresh required; original source lateness not verified")'),"next tentative refresh");
 await evaluate('document.querySelector("[data-coverage-cell=\\"2026:133741\\"]").click()');await until(()=>evaluate('document.querySelector("#coverage-dashboard").innerText.includes("2026 current archive")'),"current-year decomposition");
 for(const width of [1280,1536]){await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:false});assert(await evaluate("document.documentElement.scrollWidth<="+(width+2)+"&&window.innerWidth<="+(width+2)));}
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});assert(await evaluate("document.documentElement.scrollWidth<=392&&window.innerWidth<=392"));
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('!document.querySelector("#coverage-dashboard")'),"clear visuals");
 assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),persistentBefore);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390/1280/1536 actual offline Chrome: "+(actual?"local native witness":"synthetic test contract")+", heatmap keyboard arrows and touch exact labels, year selection, current denominator, before-capture all data suppression, next-due refresh, clear, no overflow/HTTP/storage changes passed.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
