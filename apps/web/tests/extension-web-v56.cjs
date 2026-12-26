// M1601-1608: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_INTERVAL_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("oiIntervalReview"),canon=load("privateEvidenceDesk").deskCanonical;
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex");
function seal(o){delete o.aggregate_sha256;return enc(canon({...o,aggregate_sha256:hash(canon(o))})+"\n");}
function fixture(){const coverage={},calibration_2023_only={};for(const k of v.RIDGE_CODES){coverage[k]={};for(const y of v.RIDGE_YEARS){const axis=y==="2024"?53:52,n=k==="133742"?({"2019":0,"2020":10,"2021":30,"2022":40,"2023":40,"2024":40,"2025":15,"2026":30}[y]):40,not=y==="2026"?3:0;coverage[k][y]=Object.fromEntries(Object.entries({supported:n,not_registered_weekly_label:not,missing_exact_week_chain:axis-n-not}).filter(([_,x])=>x));}
 const train=["2019","2020","2021","2022"].reduce((a,y)=>a+(coverage[k][y].supported||0),0),n=coverage[k]["2023"].supported,rank=Math.ceil(9*(n+1)/10);calibration_2023_only[k]={targets:n,training_targets:train,radii:Object.fromEntries(v.OI_POLICIES.map((p,i)=>[p,{radius_ticks:(i+1)*10,rank_one_indexed:rank,calibration_in_sample_covered:n}]))};}
 const support=(c,y)=>coverage[c][y].supported||0,years=k=>k==="2024-2026_holdout"?["2024","2025","2026"]:[k==="2026_partial"?"2026":k];
 function metric(counts){const n=counts.reduce((a,b)=>a+b,0);if(n<20)return {targets:n,suppressed:true,reason:"insufficient calibration or evaluation support"};const q=counts.reduce((a,b)=>a+Math.min(3,Math.floor((b-1)/5)),0);const intervals=Object.fromEntries(v.OI_POLICIES.map((p,i)=>{const radius=(i+1)*10,miss=p==="ridge"?0:n/5,covered=n-miss,total=2*radius*n+20*miss,point=(radius+1)*miss,cf=v.fraction(covered,n);return [p,{targets:n,radius_ticks:radius,width_ticks:2*radius,covered,below:miss,above:0,coverage_fraction:cf,observed_minus_nominal_coverage_fraction:v.fraction(10*covered-9*n,10*n),interval_score_sum_ticks:total,mean_interval_score_ticks:v.fraction(total,n),point_MAE_ticks_exact:v.fraction(point,n),lower_endpoint_at_or_below_minus100pp:0,quarters_at_least5:q,sparse_quarters_omitted_from_range:counts.length,quarter_coverage_min_max_fraction:p==="ridge"?[[1,1],[1,1]]:[[3,4],[1,1]],score_sum_minus_zero_policy_ticks:total-(20*n+20*n/5)}];}));return {targets:n,suppressed:false,intervals};}
 const already_examined_evaluation=Object.fromEntries(v.OI_WINDOWS.map(k=>{const ys=years(k),four=ys.map(y=>Math.min(...v.RIDGE_CODES.map(c=>support(c,y)))),core=ys.map(y=>Math.min(...v.CORE_CODES.map(c=>support(c,y))));return [k,{all_four_common_targets:four.reduce((a,b)=>a+b,0),core_three_common_targets:core.reduce((a,b)=>a+b,0),contracts:Object.fromEntries(v.RIDGE_CODES.map(c=>[c,{per_code:metric(ys.map(y=>support(c,y))),four_code_common:metric(four),...(v.CORE_CODES.includes(c)?{three_core_common:metric(core)}:{})}]))}];}));return seal({...v.OI_FIXED,results:{coverage,calibration_2023_only,already_examined_evaluation}});}
async function run(){if(process.argv.includes("--fixed")){process.stdout.write(JSON.stringify(v.OI_FIXED));return;}if(process.argv.includes("--file")){const b=fs.readFileSync(process.argv[process.argv.indexOf("--file")+1]);process.stdout.write(JSON.stringify(await v.reviewOIInterval(b,hash(b))));return;}
const raw=fixture(),r=await v.reviewOIInterval(raw,hash(raw));assert(r.cohorts["2025"].contracts["133742"].per_code.suppressed);assert.deepEqual(r.cohorts["2024"].contracts["099741"].per_code.intervals.zero.coverage_fraction,[4,5]);const text=await v.oiExport(r);assert.equal(text,await v.oiExport(r));assert(!text.includes("radius_ticks"));assert(!text.includes("interval_score_sum_ticks"));
for(const f of [o=>o.claims.coverage_guarantee=true,o=>o.protocol.recalibration=true,o=>o.results.coverage["133742"]["2025"].supported++,o=>o.results.calibration_2023_only["099741"].radii.zero.rank_one_indexed--,o=>o.results.calibration_2023_only["099741"].radii.zero.calibration_in_sample_covered=1,o=>o.results.already_examined_evaluation["2025"].contracts["133742"].per_code.intervals={},o=>o.results.already_examined_evaluation["2024"].contracts["099741"].per_code.intervals.zero.covered++,o=>o.results.already_examined_evaluation["2024"].contracts["099741"].per_code.intervals.zero.coverage_fraction=[8,10],o=>o.results.already_examined_evaluation["2024"].contracts["099741"].per_code.intervals.zero.observed_minus_nominal_coverage_fraction=[0,1],o=>o.results.already_examined_evaluation["2024"].contracts["099741"].per_code.intervals.zero.width_ticks++,o=>o.results.already_examined_evaluation["2024"].contracts["099741"].per_code.intervals.zero.interval_score_sum_ticks++,o=>o.results.already_examined_evaluation["2024"].contracts["099741"].per_code.intervals.zero.point_MAE_ticks_exact=[999,1],o=>o.results.already_examined_evaluation["2024"].contracts["099741"].per_code.intervals.zero.lower_endpoint_at_or_below_minus100pp=1,o=>o.results.already_examined_evaluation["2024"].contracts["099741"].per_code.intervals.zero.quarter_coverage_min_max_fraction=[[1,1],[1,1]],o=>o.results.already_examined_evaluation["2024"].contracts["099741"].per_code.intervals.zero.quarters_at_least5=0,o=>o.results.already_examined_evaluation["2024"].contracts["099741"].per_code.intervals.ridge.score_sum_minus_zero_policy_ticks++,o=>o.results.already_examined_evaluation["2024-2026_holdout"].all_four_common_targets--]){const o=JSON.parse(new TextDecoder().decode(raw));f(o);const b=seal(o);await assert.rejects(v.reviewOIInterval(b,hash(b)));}
await assert.rejects(v.reviewOIInterval(raw,"0".repeat(64)));for(const b of [new Uint8Array(0),new Uint8Array(v.OI_MAX+1),enc(new TextDecoder().decode(raw).trim()),enc(new TextDecoder().decode(raw).replace('"schema":','"schema":null,"schema":'))])await assert.rejects(v.reviewOIInterval(b,hash(b)));
console.log("v56 invented aggregate and 22 hostile controls passed");}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-oi-interval-v56-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#oi-interval-review button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"oi-interval-review/"});
 await until(()=>evaluate('document.querySelector("#oi-file")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);
 const storage=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 const actual=process.env.QUANTAI_INTERVAL_WITNESS,bytes=actual?new Uint8Array(fs.readFileSync(actual)):fixture();if(actual)assert.equal(hash(bytes),"927b051e71e4fa6c38d28dec26baf410d9a5631f4d3af0da4271aa08e4751229");const good=path.join(profile,"local-score.json");fs.writeFileSync(good,bytes);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#oi-file"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 async function enter(x){await evaluate('document.querySelector("#oi-interval-review input[maxlength]").focus()');await call("Input.insertText",{text:x});}
 await enter("0".repeat(64));await evaluate(button("Review native aggregate"));await until(()=>evaluate('document.querySelector("#oi-interval-review [role=alert]")?.innerText.includes("mismatch")'),"wrong pin reject");
 await evaluate('document.querySelector("#oi-interval-review input[maxlength]").select()');await enter(hash(bytes));await evaluate(button("Review native aggregate"));await until(()=>evaluate('!!document.querySelector("#oi-interval-review select")'),"native review");
 assert(await evaluate('document.querySelector("#oi-interval-review").innerText.toLowerCase().includes("retrospective coverage overview")'));if(actual)assert(await evaluate('document.querySelector("#oi-interval-review").innerText.includes("110 / 125 covered")'));else assert(await evaluate('document.querySelector("#oi-interval-review").innerText.includes("sparse omitted 3")'));
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});const output=path.join(downloadDir,"quantai-oi-interval-redacted.json");
 const expected=await v.oiExport(await v.reviewOIInterval(bytes,hash(bytes))),completed=()=>fs.existsSync(output)&&fs.statSync(output).size>=Buffer.byteLength(expected,"utf8");await evaluate(button("Download redacted JSON"));await until(completed,"redacted export");const first=fs.readFileSync(output,"utf8");assert.equal(first,expected);fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download redacted JSON"));await until(completed,"repeat export");assert.equal(fs.readFileSync(output,"utf8"),first);
 for(const width of [390,1280,1536]){await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width===390});assert(await evaluate("document.documentElement.scrollWidth<="+(width+2)+"&&window.innerWidth<="+(width+2)));}
 await evaluate('document.querySelector("#oi-interval-review select").focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:"Home",code:"Home",windowsVirtualKeyCode:36});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"Home",code:"Home",windowsVirtualKeyCode:36});await until(()=>evaluate('document.querySelector("#oi-interval-review select").value==="2024"'),"keyboard cohort filter");async function choose(label,value){await evaluate('(()=>{const e=Array.from(document.querySelectorAll("select")).find(x=>x.getAttribute("aria-label")==='+JSON.stringify(label)+' );e.value='+JSON.stringify(value)+';e.dispatchEvent(new Event("change",{bubbles:true}));return true})()');}await choose("Window","2025");await choose("Contract","133742");if(!actual)await until(()=>evaluate('document.querySelector("#oi-interval-review").innerText.includes("Suppressed: insufficient calibration or evaluation support")'),"synthetic suppressed metric");await choose("Window","2024");await choose("Contract","099741");await choose("Matched support","four_code_common");await until(()=>evaluate('document.querySelectorAll("#oi-interval-review [aria-label=\\"Exact interval score table\\"] tbody tr").length===3'),"exact three interval rows"); await evaluate(button("Clear / cancel"));await until(()=>evaluate('!document.querySelector("#oi-interval-review select")'),"clear");
 await evaluate(button("Clear / cancel"));await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(new TextDecoder().decode(bytes))+'],"local-score-drop.json",{type:"application/json"}));document.querySelector("#oi-file").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');await enter(hash(bytes));await evaluate(button("Review native aggregate"));await until(()=>evaluate('!!document.querySelector("#oi-interval-review select")'),"drop review");
 await evaluate(button("Clear / cancel"));assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),storage);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390/1280/1536 offline Chrome: file pin retry, keyboard filter, drop, deterministic export, clear, zero HTTP/storage/overflow.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
