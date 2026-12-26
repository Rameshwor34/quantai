// M1601-1608: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_RIDGE_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("modelEvidenceReview"),ascii=load("sourceCoverageReview");
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex"),decode=x=>JSON.parse(new TextDecoder().decode(x));
function seal(o){const b={...o};delete b.aggregate_sha256;return enc(ascii.nativeCoverageCanonical({...b,aggregate_sha256:hash(ascii.nativeCoverageCanonical(b))})+"\n");}
function mutate(b,f){const o=decode(b);f(o);return seal(o);}
function synthetic(){
 // Invented test-only counts/errors. Not a captured research receipt, never bundled in public UI.
 const coverage={},training_contracts={};
 for(const code of v.RIDGE_CODES){
  const micro=code==="133742";coverage[code]={};
  for(const y of v.RIDGE_YEARS){const total=y==="2024"?53:52,not=y==="2026"?3:0,n=micro?({"2019":0,"2020":10,"2021":30,"2022":40,"2023":40,"2024":40,"2025":15,"2026":30}[y]):40,unseen=micro&&y==="2025"?20:0,missing=total-n-not-unseen;coverage[code][y]=Object.fromEntries(Object.entries({supported:n,missing_exact_week_chain:missing,not_registered_weekly_label:not,unseen_training_identity:unseen}).filter(([_,x])=>x));}
  const targets=["2019","2020","2021","2022"].reduce((sum,y)=>sum+(coverage[code][y].supported||0),0);training_contracts[code]={targets,fitted:targets>=40};
 }
 const support=(code,y)=>coverage[code][y].supported||0;
 const cohortYears=k=>k==="2024-2026_holdout"?["2024","2025","2026"]:[k==="2026_partial"?"2026":k];
 function metric(ys,counts,fitted){
  const n=counts.reduce((a,b)=>a+b,0);if(n<20||!fitted)return {targets:n,suppressed:true};
  const errors=ys.map(y=>({zero:100,persistence:160,rolling_mean:120,ridge:y==="2025"?110:80}));
  const sums=Object.fromEntries(["zero","persistence","rolling_mean","ridge"].map(m=>[m,errors.reduce((a,e,i)=>a+e[m]*counts[i],0)]));
  const delta=Object.fromEntries(v.BASELINES.map(b=>[b,sums.ridge-sums[b]])),q=ys.length*4;
  return {targets:n,suppressed:false,mae_ticks:Object.fromEntries(Object.entries(sums).map(([k,x])=>[k,v.roundedMean(x,n)])),ridge_minus_baseline_absolute_error_total_ticks:delta,leave_one_calendar_quarter_out_paired_mae_delta_ticks_range:Object.fromEntries(v.BASELINES.map(b=>[b,n>=30?[Math.min(...errors.map(e=>e.ridge-e[b])),Math.max(...errors.map(e=>e.ridge-e[b]))]:null])),calendar_quarters:q};
 }
 function result(k){const ys=cohortYears(k),common=ys.map(y=>Math.min(...v.RIDGE_CODES.map(c=>support(c,y)))),core=ys.map(y=>Math.min(...v.CORE_CODES.map(c=>support(c,y))));
  return {all_four_common_targets:common.reduce((a,b)=>a+b,0),core_three_common_targets:core.reduce((a,b)=>a+b,0),contracts:Object.fromEntries(v.RIDGE_CODES.map(c=>[c,{per_code:metric(ys,ys.map(y=>support(c,y)),training_contracts[c].fitted),four_code_common:metric(ys,common,training_contracts[c].fitted),...(v.CORE_CODES.includes(c)?{three_core_common:metric(ys,core,training_contracts[c].fitted)}:{})}]))};
 }
 return seal({schema:v.RIDGE_SCHEMA,status:"latest-capture retrospective predictive baseline, not price returns",sources:v.SOURCES,protocol:v.PROTOCOL,claims:v.CLAIMS,limitations:v.LIMITATIONS,results:{coverage,training_contracts,validation_2023_no_tuning:result("2023"),frozen_holdout:Object.fromEntries(v.COHORTS.slice(1).map(k=>[k,result(k)]))}});
}
async function run(){
 const bytes=synthetic(),r=await v.reviewModelEvidence(bytes,hash(bytes));assert(!r.registeredWitness);
 assert.deepEqual(v.meanSumBounds(2,2),{lo:3n,hi:5n});assert.deepEqual(v.meanSumBounds(3,2),{lo:6n,hi:6n});assert.equal(v.roundedMean(5,2),2);assert.equal(v.roundedMean(-7,2),-4);
 assert(v.metricFor(r,"2025","133742","per_code").suppressed);assert.equal(v.metricFor(r,"2025","133741","per_code").ridge_minus_baseline_absolute_error_total_ticks.zero,400);
 const summary=v.aggregateReviewSummary(r),text=await v.modelEvidenceReceipt(r);assert.equal(summary.original_sources_recomputed,false);assert.equal(summary.model_refitted,false);assert(!Object.values(summary.claims).some(Boolean));assert.equal(text,await v.modelEvidenceReceipt(r));
 for(const x of ["mae_ticks","ridge_minus_baseline_absolute_error_total_ticks","source_sha256","coefficient","333742",r.fileSha])assert(!text.includes(x)||x==="coefficient");
 const rejects=[];
 for(const f of [x=>x.protocol.identity_guard_revision="preregistered",x=>x.protocol.no_validation_tuning=false,x=>x.claims.forecast_edge_verified=true,x=>x.sources.rights="public commercial",x=>x.results.coverage["133742"]["2025"].supported++,x=>x.results.training_contracts["133741"].targets++,x=>x.results.training_contracts["133741"].fitted=false,x=>x.results.validation_2023_no_tuning.all_four_common_targets--,x=>x.results.frozen_holdout["2025"].contracts["133742"].per_code.mae_ticks={zero:0},x=>x.results.frozen_holdout["2024"].contracts["133741"].per_code.targets++,x=>x.results.frozen_holdout["2024"].contracts["133741"].per_code.mae_ticks.ridge++,x=>x.results.frozen_holdout["2026_partial"].contracts["133741"].per_code.ridge_minus_baseline_absolute_error_total_ticks.zero=0,x=>x.results.frozen_holdout["2024"].contracts["133741"].per_code.leave_one_calendar_quarter_out_paired_mae_delta_ticks_range.zero=[1,2],x=>x.results.frozen_holdout["2024"].contracts["133742"].three_core_common={targets:40,suppressed:true},x=>x.results.frozen_holdout["2024-2026_holdout"].core_three_common_targets--,x=>x.results.frozen_holdout["2024-2026_holdout"].contracts["133741"].per_code.ridge_minus_baseline_absolute_error_total_ticks.zero++,x=>x.results.frozen_holdout["2024"].contracts["133741"].per_code.calendar_quarters=5,x=>x.results.frozen_holdout["2024"].contracts["133741"].per_code.leave_one_calendar_quarter_out_paired_mae_delta_ticks_range.zero=null])rejects.push(mutate(bytes,f));
 rejects.push(enc(new TextDecoder().decode(bytes).trim()),enc(new TextDecoder().decode(bytes).replace('"schema":','"schema":null,"schema":')),new Uint8Array(v.RIDGE_MAX_BYTES+1),new Uint8Array(0));
 for(const x of rejects)await assert.rejects(v.reviewModelEvidence(x,hash(x)));
 await assert.rejects(v.reviewModelEvidence(bytes,"0".repeat(64)));
 let native=null;
 if(process.env.QUANTAI_CFTC_RIDGE_WITNESS){const b=new Uint8Array(fs.readFileSync(process.env.QUANTAI_CFTC_RIDGE_WITNESS)),m=await v.reviewModelEvidence(b,hash(b));assert(m.registeredWitness);native=m;assert.equal(m.training["133742"].targets,82);assert.equal(m.coverage["133742"]["2025"].unseen_training_identity,21);}
 if(process.argv.includes("--parity")){console.log(JSON.stringify({synthetic:r,native}));return;}
 console.log("Synthetic fixed model contract, exact rounded-sum and paired support arithmetic, 23 hostile controls, negative year/suppression and optional actual native local receipt passed.");
}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-model-v44-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#private-model-evidence button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"model-evidence/"});
 await until(()=>evaluate('document.querySelector("#model-file")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);assert(await evaluate("document.documentElement.scrollWidth<=392&&window.innerWidth<=392"));
 const storage=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 const actual=process.env.QUANTAI_CFTC_RIDGE_WITNESS,bytes=actual?new Uint8Array(fs.readFileSync(actual)):synthetic(),good=path.join(profile,"local-model-aggregate.json");fs.writeFileSync(good,bytes);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#model-file"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 async function enter(x){await evaluate('document.querySelector("#private-model-evidence input[maxlength]").focus()');await call("Input.insertText",{text:x});}
 await enter("0".repeat(64));await evaluate(button("Review native model evidence"));await until(()=>evaluate('document.querySelector("#private-model-evidence [role=alert]")?.innerText.includes("does not match")'),"wrong pin reject");
 await evaluate('document.querySelector("#private-model-evidence input[maxlength]").select()');await enter(hash(bytes));await evaluate(button("Review native model evidence"));await until(()=>evaluate('!!document.querySelector("#private-model-evidence [aria-label=\\"Contract\\"]")'),"native review");assert(await evaluate("document.documentElement.scrollWidth<=392&&window.innerWidth<=392"));
 assert(await evaluate('document.querySelector("#private-model-evidence").innerText.includes("Post-hoc identity restriction")'));
 async function choose(label,value){await evaluate('(()=>{const e=Array.from(document.querySelectorAll("select")).find(x=>x.getAttribute("aria-label")==='+JSON.stringify(label)+');e.value='+JSON.stringify(value)+';e.dispatchEvent(new Event("change",{bubbles:true}));return true})()');}
 await evaluate('Array.from(document.querySelectorAll("select")).find(x=>x.getAttribute("aria-label")==="Contract").focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:"ArrowDown",code:"ArrowDown",windowsVirtualKeyCode:40});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"ArrowDown",code:"ArrowDown",windowsVirtualKeyCode:40});await until(()=>evaluate('Array.from(document.querySelectorAll("select")).find(x=>x.getAttribute("aria-label")==="Contract").value==="133742"'),"keyboard contract selection");await choose("Evaluation cohort","2025");await choose("Matched support","four_code_common");
 assert(await evaluate('document.querySelector("#private-model-evidence").innerText.includes("2025 · four code common")'));
 if(!actual){await until(()=>evaluate('document.querySelector("#private-model-evidence").innerText.includes("Suppressed: 15 matched targets")'),"suppressed synthetic cohort");}
 await choose("Contract","133741");await choose("Evaluation cohort","2023");await choose("Matched support","per_code");
 await until(()=>evaluate('document.querySelector("#private-model-evidence [aria-label=\\"Scrollable exact paired error table\\"] tbody tr")!==null'),"exact table");
 assert(await evaluate('document.querySelector("#private-model-evidence").innerText.includes("never confidence intervals")'));
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});const output=path.join(downloadDir,"quantai-private-cftc-model-review.json");
 await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"redacted export");const first=fs.readFileSync(output,"utf8");assert.equal(first,await v.modelEvidenceReceipt(await v.reviewModelEvidence(bytes,hash(bytes))));fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"repeat export");assert.equal(fs.readFileSync(output,"utf8"),first);
 for(const width of [1280,1536]){await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:false});assert(await evaluate("document.documentElement.scrollWidth<="+(width+2)+"&&window.innerWidth<="+(width+2)));}
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});assert(await evaluate("document.documentElement.scrollWidth<=392&&window.innerWidth<=392"));
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('!document.querySelector("#private-model-evidence select")'),"clear");
 await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(new TextDecoder().decode(bytes))+'],"local-model-drop.json",{type:"application/json"}));document.querySelector("#model-file").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');await enter(hash(bytes));await evaluate(button("Review native model evidence"));await until(()=>evaluate('!!document.querySelector("#private-model-evidence select")'),"local drop review");
 await evaluate(button("Clear / cancel"));assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),storage);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390/1280/1536 actual offline Chrome: "+(actual?"local native aggregate":"synthetic test contract")+", pin retry, code/cohort/support controls, exact errors and sensitivity, deterministic redacted export, drop/clear, zero HTTP/storage/overflow passed.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
