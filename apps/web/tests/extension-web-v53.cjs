// M1601-1608: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_MACRO_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("macroFeatureReview"),canon=load("privateEvidenceDesk").deskCanonical,rounded=load("modelEvidenceReview").roundedMean;
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex");
function seal(o){delete o.aggregate_sha256;return enc(canon({...o,aggregate_sha256:hash(canon(o))})+"\n");}
function fixture(){const coverage={},matched_training={};for(const k of v.RIDGE_CODES){coverage[k]={};for(const y of v.RIDGE_YEARS){const axis=y==="2024"?53:52,n=k==="133742"?({"2019":0,"2020":10,"2021":30,"2022":40,"2023":40,"2024":40,"2025":15,"2026":30}[y]):40,not=y==="2026"?3:0;coverage[k][y]=Object.fromEntries(Object.entries({macro_supported:n,native_not_registered_weekly_label:not,native_missing_exact_week_chain:axis-n-not}).filter(([_,x])=>x));}const n=["2019","2020","2021","2022"].reduce((a,y)=>a+(coverage[k][y].macro_supported||0),0);matched_training[k]={targets:n,both_models_fitted:n>=40};}
const support=(k,y)=>coverage[k][y].macro_supported||0;
const yrs=k=>k==="2024_26_already_examined"?["2024","2025","2026"]:[k==="2023_untuned_validation"?"2023":k==="2026_partial"?"2026":k];
function metric(k,ys,counts){const n=counts.reduce((a,b)=>a+b,0);if(n<20||!matched_training[k].both_models_fitted)return {targets:n,suppressed:true};const e=ys.map(y=>({zero:105,persistence:180,rolling_mean:140,no_macro_ridge:100,macro_ridge:k==="099741"?99:y==="2025"?103:101}));const keys=[...v.MF_BASE,"macro_ridge"],totals=Object.fromEntries(keys.map(b=>[b,e.reduce((a,x,i)=>a+x[b]*counts[i],0)]));const d=Object.fromEntries(v.MF_BASE.map(b=>[b,totals.macro_ridge-totals[b]]));const q=ys.length*4;
return {targets:n,suppressed:false,mae_ticks:Object.fromEntries(keys.map(b=>[b,rounded(totals[b],n)])),macro_minus_comparator_error_total_ticks:d,macro_win_tie_loss_vs_no_macro:k==="099741"?[n,0,0]:[0,0,n],leave_one_calendar_quarter_out_delta_ticks_range:Object.fromEntries(v.MF_BASE.map(b=>[b,n>=30?[Math.min(...e.map(x=>x.macro_ridge-x[b])),Math.max(...e.map(x=>x.macro_ridge-x[b]))]:null])),calendar_quarters:q};}
const evaluation=Object.fromEntries(v.MF_COHORTS.map(k=>{const ys=yrs(k),four=ys.map(y=>Math.min(...v.RIDGE_CODES.map(c=>support(c,y)))),core=ys.map(y=>Math.min(...v.CORE_CODES.map(c=>support(c,y))));return [k,{four_common_targets:four.reduce((a,b)=>a+b,0),core_common_targets:core.reduce((a,b)=>a+b,0),contracts:Object.fromEntries(v.RIDGE_CODES.map(c=>[c,{per_contract:metric(c,ys,ys.map(y=>support(c,y))),four_common:metric(c,ys,four),...(v.CORE_CODES.includes(c)?{core_common:metric(c,ys,core)}:{})}]))}];}));
return seal({...v.MF_FIXED,results:{coverage,matched_training,evaluation}});}
async function run(){if(process.argv.includes("--fixed")){process.stdout.write(JSON.stringify(v.MF_FIXED));return;}if(process.argv.includes("--file")){const b=fs.readFileSync(process.argv[process.argv.indexOf("--file")+1]);process.stdout.write(JSON.stringify(await v.reviewMacroFeature(b,hash(b))));return;}
const raw=fixture(),r=await v.reviewMacroFeature(raw,hash(raw));assert(r.cohorts["2025"].contracts["133742"].per_contract.suppressed);assert.equal(r.cohorts["2024"].contracts["099741"].per_contract.macro_minus_comparator_error_total_ticks.no_macro_ridge,-40);const text=await v.macroExport(r);assert.equal(text,await v.macroExport(r));assert(!text.includes("mae_ticks"));assert(!text.includes("macro_minus_comparator_error_total_ticks"));
for(const f of [o=>o.claims.forecast_edge_verified=true,o=>o.protocol.previous_holdout_already_examined=false,o=>o.protocol.matched_train_and_evaluation_support=false,o=>o.results.coverage["133742"]["2025"].macro_supported++,o=>o.results.matched_training["099741"].targets++,o=>o.results.matched_training["099741"].both_models_fitted=false,o=>o.results.evaluation["2025"].contracts["133742"].per_contract.mae_ticks={zero:0},o=>o.results.evaluation["2024"].contracts["099741"].per_contract.targets++,o=>o.results.evaluation["2024"].contracts["099741"].per_contract.mae_ticks.macro_ridge++,o=>o.results.evaluation["2024"].contracts["099741"].per_contract.macro_win_tie_loss_vs_no_macro=[0,0,40],o=>o.results.evaluation["2024"].contracts["099741"].per_contract.leave_one_calendar_quarter_out_delta_ticks_range.no_macro_ridge=[8,9],o=>o.results.evaluation["2024"].contracts["133742"].core_common={targets:40,suppressed:false},o=>o.results.evaluation["2024_26_already_examined"].four_common_targets--,o=>o.results.evaluation["2024_26_already_examined"].contracts["099741"].per_contract.macro_minus_comparator_error_total_ticks.no_macro_ridge++,o=>o.results.evaluation["2024_26_already_examined"].contracts["099741"].per_contract.calendar_quarters--]){const o=JSON.parse(new TextDecoder().decode(raw));f(o);await assert.rejects(v.reviewMacroFeature(seal(o),hash(seal(o))));}
await assert.rejects(v.reviewMacroFeature(raw,"0".repeat(64)));for(const b of [new Uint8Array(0),new Uint8Array(v.MF_MAX+1),enc(new TextDecoder().decode(raw).trim()),enc(new TextDecoder().decode(raw).replace('"schema":','"schema":null,"schema":'))])await assert.rejects(v.reviewMacroFeature(b,hash(b)));
console.log("v53 invented fixture and 20 hostile controls passed");}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-macro-v53-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#macro-feature-review button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"macro-feature-review/"});
 await until(()=>evaluate('document.querySelector("#macro-file")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);
 const storage=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 const actual=process.env.QUANTAI_MACRO_WITNESS,bytes=actual?new Uint8Array(fs.readFileSync(actual)):fixture();if(actual)assert.equal(hash(bytes),"b380ef354e901e2bb46214f0d24a8545c39f191764054b9ae2ca673cafd7ba52");const good=path.join(profile,"local-score.json");fs.writeFileSync(good,bytes);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#macro-file"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 async function enter(x){await evaluate('document.querySelector("#macro-feature-review input[maxlength]").focus()');await call("Input.insertText",{text:x});}
 await enter("0".repeat(64));await evaluate(button("Review native aggregate"));await until(()=>evaluate('document.querySelector("#macro-feature-review [role=alert]")?.innerText.includes("mismatch")'),"wrong pin reject");
 await evaluate('document.querySelector("#macro-feature-review input[maxlength]").select()');await enter(hash(bytes));await evaluate(button("Review native aggregate"));await until(()=>evaluate('!!document.querySelector("#macro-feature-review select")'),"native review");
 assert(await evaluate('document.querySelector("#macro-feature-review").innerText.toLowerCase().includes("incremental macro effect")'));if(actual)assert(await evaluate('document.querySelector("#macro-feature-review").innerText.includes("exact total -7 ticks / 148")'));
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});const output=path.join(downloadDir,"quantai-macro-feature-redacted.json");
 const expected=await v.macroExport(await v.reviewMacroFeature(bytes,hash(bytes))),completed=()=>fs.existsSync(output)&&fs.statSync(output).size>=Buffer.byteLength(expected,"utf8");await evaluate(button("Download redacted JSON"));await until(completed,"redacted export bytes");const first=fs.readFileSync(output,"utf8");assert.equal(first,expected);fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download redacted JSON"));await until(completed,"repeat export bytes");assert.equal(fs.readFileSync(output,"utf8"),first);
 for(const width of [390,1280,1536]){await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width===390});assert(await evaluate("document.documentElement.scrollWidth<="+(width+2)+"&&window.innerWidth<="+(width+2)));}
 await evaluate('document.querySelector("#macro-feature-review select").focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:"Home",code:"Home",windowsVirtualKeyCode:36});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"Home",code:"Home",windowsVirtualKeyCode:36});await until(()=>evaluate('document.querySelector("#macro-feature-review select").value==="2023_untuned_validation"'),"keyboard cohort filter");async function choose(label,value){await evaluate('(()=>{const e=Array.from(document.querySelectorAll("select")).find(x=>x.getAttribute("aria-label")==='+JSON.stringify(label)+' );e.value='+JSON.stringify(value)+';e.dispatchEvent(new Event("change",{bubbles:true}));return true})()');}await choose("Evaluation cohort","2025");await choose("Contract","133742");if(!actual)await until(()=>evaluate('document.querySelector("#macro-feature-review").innerText.includes("No scored metric on selected support")'),"synthetic suppressed metric");await choose("Evaluation cohort","2024");await choose("Contract","099741");await choose("Matched support","four_common");await until(()=>evaluate('document.querySelectorAll("#macro-feature-review [aria-label=\\"Exact paired comparator table\\"] tbody tr").length===4'),"exact four comparator rows"); await evaluate(button("Clear / cancel"));await until(()=>evaluate('!document.querySelector("#macro-feature-review select")'),"clear");
 await evaluate(button("Clear / cancel"));await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(new TextDecoder().decode(bytes))+'],"local-score-drop.json",{type:"application/json"}));document.querySelector("#macro-file").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');await enter(hash(bytes));await evaluate(button("Review native aggregate"));await until(()=>evaluate('!!document.querySelector("#macro-feature-review select")'),"drop review");
 await evaluate(button("Clear / cancel"));assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),storage);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390/1280/1536 offline Chrome: file pin retry, keyboard filter, drop, deterministic export, clear, zero HTTP/storage/overflow.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
