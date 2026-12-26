// M1601-1608: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_ASIA_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("asiaPacificReview"),canon=load("privateEvidenceDesk").deskCanonical;
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex");
function seal(o){delete o.aggregate_sha256;return enc(canon({...o,aggregate_sha256:hash(canon(o))})+"\n");}
function fixture(){const f=Object.fromEntries(v.AP_AREAS.map(a=>[a,{latest_daily_observed_label:"2026-12-20",latest_monthly_observed_label:"2026-10-01",daily_label_gap_from_latest_reference:4,monthly_label_gap_from_latest_complete_month:1}]));
const monthly=(n,areas)=>({counts:{completed_month_labels:n,no_reference_month:0,no_common_daily_label:0,common_daily_label_too_early:0,missing_direct_monthly_any_area:0,eligible_same_month_comparisons:n,last_joint_equals_reference_terminal:n-1,earlier_than_reference_terminal:1},differential_mechanical_comparison:Object.fromEntries(areas.map(a=>[a,{same_month_compares:n,equal_differential:n,different_differential:0,max_abs_differential_delta_ticks:0}]))});
const windows=Object.fromEntries(v.AP_WINDOWS.map(k=>{const n=k==="2025-2026"?23:36;return [k,{daily_common:{reference_source_labels:100,all_five_aud_cross_quotes:90,all_six_policy_daily_observed:80,all_six_policy_and_five_cross_common:75},per_pair_daily:Object.fromEntries(v.AP_FOREIGN.map(a=>[a,{area_daily_state_counts:{observed:85,internal_blank:15},aud_daily_state_counts:{observed:95,internal_blank:5},aud_cross_observed:95,pair_fx_and_both_policy_common:80}])),all_six_monthly_common:monthly(n,v.AP_FOREIGN),pair_specific_monthly:Object.fromEntries(v.AP_FOREIGN.map(a=>[a,monthly(n,[a])]))}];}));
return seal({...v.AP_FIXED,actual_existing_source_results:{latest_source_label_frontier:f,windows}});}
async function run(){if(process.argv.includes("--fixed")){process.stdout.write(JSON.stringify(v.AP_FIXED));return;}if(process.argv.includes("--file")){const b=fs.readFileSync(process.argv[process.argv.indexOf("--file")+1]);process.stdout.write(JSON.stringify(await v.reviewAsia(b,hash(b))));return;}
const raw=fixture(),r=await v.reviewAsia(raw,hash(raw));assert.equal(r.frontier.AU.dailyGap,4);assert.equal(r.windows["2025-2026"].pairs.IN.joint,80);const x=await v.asiaExport(r);assert.equal(x,await v.asiaExport(r));assert(!x.includes("2026-12-20"));assert(!x.includes("archive_sha256"));
for(const f of [o=>o.claims.forecast_or_edge=true,o=>o.new_source.rba_payload_admitted=true,o=>o.protocol.quote="AUD per foreign currency",o=>o.actual_existing_source_results.latest_source_label_frontier.AU.daily_label_gap_from_latest_reference=1,o=>o.actual_existing_source_results.latest_source_label_frontier.AU.latest_daily_observed_label="2026-02-30",o=>o.actual_existing_source_results.windows["2025-2026"].daily_common.all_six_policy_and_five_cross_common=100,o=>o.actual_existing_source_results.windows["2025-2026"].per_pair_daily.IN.area_daily_state_counts.observed=99,o=>o.actual_existing_source_results.windows["2025-2026"].per_pair_daily.IN.pair_fx_and_both_policy_common=1,o=>o.actual_existing_source_results.windows["2025-2026"].all_six_monthly_common.counts.earlier_than_reference_terminal=12,o=>o.actual_existing_source_results.windows["2025-2026"].pair_specific_monthly.IN.differential_mechanical_comparison.IN.equal_differential=1,o=>o.actual_existing_source_results.windows["2025-2026"].pair_specific_monthly.IN.differential_mechanical_comparison.IN.max_abs_differential_delta_ticks=1]){const o=JSON.parse(new TextDecoder().decode(raw));f(o);const b=seal(o);await assert.rejects(v.reviewAsia(b,hash(b)));}
await assert.rejects(v.reviewAsia(raw,"0".repeat(64)));for(const b of [new Uint8Array(0),new Uint8Array(v.AP_MAX+1),enc(new TextDecoder().decode(raw).trim()),enc(new TextDecoder().decode(raw).replace('"schema":','"schema":null,"schema":'))])await assert.rejects(v.reviewAsia(b,hash(b)));
console.log("v47 invented fixture and 16 hostile controls passed");}

async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-asia-v47-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#asia-pacific button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"asia-pacific/"});
 await until(()=>evaluate('document.querySelector("#asia-file")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);
 const storage=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 const actual=process.env.QUANTAI_ASIA_WITNESS,bytes=actual?new Uint8Array(fs.readFileSync(actual)):fixture();if(actual)assert.equal(hash(bytes),"6c809fcca1187b467cf4051434d29a8f38e70d31a2f0450807bb2aeeff714d6b");const good=path.join(profile,"local-score.json");fs.writeFileSync(good,bytes);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#asia-file"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 async function enter(x){await evaluate('document.querySelector("#asia-pacific input[maxlength]").focus()');await call("Input.insertText",{text:x});}
 await enter("0".repeat(64));await evaluate(button("Review native aggregate"));await until(()=>evaluate('document.querySelector("#asia-pacific [role=alert]")?.innerText.includes("mismatch")'),"wrong pin reject");
 await evaluate('document.querySelector("#asia-pacific input[maxlength]").select()');await enter(hash(bytes));await evaluate(button("Review native aggregate"));await until(()=>evaluate('!!document.querySelector("#asia-pacific select")'),"native review");
 assert(await evaluate('document.querySelector("#asia-pacific").innerText.includes("Day gap")'));if(actual)assert(await evaluate('document.querySelector("#asia-pacific").innerText.includes("2026-10-19")'));
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});const output=path.join(downloadDir,"quantai-asia-pacific-redacted.json");
 const expected=await v.asiaExport(await v.reviewAsia(bytes,hash(bytes))),completed=()=>fs.existsSync(output)&&fs.statSync(output).size>=Buffer.byteLength(expected,"utf8");await evaluate(button("Download redacted JSON"));await until(completed,"redacted export bytes");const first=fs.readFileSync(output,"utf8");assert.equal(first,expected);fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download redacted JSON"));await until(completed,"repeat export bytes");assert.equal(fs.readFileSync(output,"utf8"),first);
 for(const width of [390,1280,1536]){await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width===390});assert(await evaluate("document.documentElement.scrollWidth<="+(width+2)+"&&window.innerWidth<="+(width+2)));}
 await evaluate('document.querySelector("#asia-pacific select").focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:"Home",code:"Home",windowsVirtualKeyCode:36});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"Home",code:"Home",windowsVirtualKeyCode:36});await until(()=>evaluate('document.querySelector("#asia-pacific select").value==="2019-2021"'),"keyboard window filter");
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('!document.querySelector("#asia-pacific select")'),"clear");
 await evaluate(button("Clear / cancel"));await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(new TextDecoder().decode(bytes))+'],"local-score-drop.json",{type:"application/json"}));document.querySelector("#asia-file").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');await enter(hash(bytes));await evaluate(button("Review native aggregate"));await until(()=>evaluate('!!document.querySelector("#asia-pacific select")'),"drop review");
 await evaluate(button("Clear / cancel"));assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),storage);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390/1280/1536 offline Chrome: file pin retry, keyboard filter, drop, deterministic export, clear, zero HTTP/storage/overflow.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
