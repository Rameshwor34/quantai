// M1601-1608: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_BTC_REGIONAL_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("btcRegionalReview"),canon=load("privateEvidenceDesk").deskCanonical;
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex");
function seal(o){delete o.aggregate_sha256;return enc(canon({...o,aggregate_sha256:hash(canon(o))})+"\n");}
function fixture(){const counts={candidate_calendar_months:185,complete_BTC_months:184,...Object.fromEntries(v.REGIONS.map(k=>["joint_"+k+"_months",184]))};const factor_aggregation=Object.fromEntries(v.REGIONS.map(k=>[k,k==="emerging"?{native_monthly_labels:448}:{candidate_months:436,complete_weekday_label_and_factor_months:436,missing_weekday_label_months:0,missing_factor_months:0,max_abs_wrong_direct_excess_compound_gap_percentage_points:0.125,market_method:"compound rounded daily market total (Mkt-RF + RF) and RF separately, subtract cumulative RF",long_short_method:"sum daily percentage spreads, not compounding investable long-short returns"}]));const coverage={BTC_native_labels:6351,BTC_positive_price_labels:6000,BTC_start:"2009-01-03",BTC_last:"2026-05-24",counts,factor_aggregation};const windows=v.WINDOWS.map(([start,end,n])=>({start,end,candidate_months:n,four_region_common:n,historical_as_issued_eligible:0,regions:Object.fromEntries(v.REGIONS.map(k=>{const m=k==="europe"?3:1,s={n,beta_median:[1,1],beta_min:[1,1],beta_max:[1,1],beta_positive_count:n,beta_negative_count:0,mean_abs_baseline_bp:[2,1],mean_abs_factor_residual_bp:[m,1],paired_mean_abs_difference_bp:[m-2,1],mean_squared_baseline_bp2:[4,1],mean_squared_factor_residual_bp2:[m*m,1],factor_abs_residual_less_equal_greater:m<2?[n,0,0]:[0,0,n]};return [k,{own_support:s,all_region_common_support:s,missing_or_ineligible_rolling:0}];}))}));return seal({...v.BTC_FIXED,coverage,windows});}
async function run(){if(process.argv.includes("--fixed")){process.stdout.write(JSON.stringify(v.BTC_FIXED));return;}if(process.argv.includes("--file")){const b=fs.readFileSync(process.argv[process.argv.indexOf("--file")+1]);process.stdout.write(JSON.stringify(await v.reviewBtcRegional(b,hash(b))));return;}
const raw=fixture(),r=await v.reviewBtcRegional(raw,hash(raw));assert.equal(r.windows[0].regions.europe.common.absolute,"Increased");assert.equal(await v.btcRegionalExport(r),await v.btcRegionalExport(r));for(const t of [JSON.stringify(r),await v.btcRegionalExport(r)])for(const bad of ["beta_median","mean_abs","mean_squared","paired_mean_abs_difference","max_abs_wrong"])assert(!t.includes(bad));assert(!(await v.btcRegionalExport(r)).includes("Increased"));
const s=o=>o.windows[0].regions.developed.own_support;for(const f of [o=>o.claims.forecast=true,o=>o.method.fit="target",o=>o.coverage.BTC_native_labels--,o=>o.coverage.counts.complete_BTC_months=185,o=>o.coverage.factor_aggregation.developed.complete_weekday_label_and_factor_months--,o=>o.coverage.factor_aggregation.developed.max_abs_wrong_direct_excess_compound_gap_percentage_points=-0.125,o=>o.windows[0].four_region_common--,o=>o.windows[0].historical_as_issued_eligible=1,o=>s(o).beta_median=[2,2],o=>s(o).beta_positive_count--,o=>s(o).beta_min=[2,1],o=>s(o).mean_abs_factor_residual_bp=[5,1],o=>s(o).paired_mean_abs_difference_bp=[-2,1],o=>s(o).mean_squared_baseline_bp2=[3,1],o=>s(o).factor_abs_residual_less_equal_greater=[0,0,60],o=>o.windows[0].regions.developed.missing_or_ineligible_rolling=1,o=>o.pins.rights="commercial"]){const o=JSON.parse(new TextDecoder().decode(raw));f(o);const b=seal(o);await assert.rejects(v.reviewBtcRegional(b,hash(b)));}
await assert.rejects(v.reviewBtcRegional(raw,"0".repeat(64)));for(const b of [new Uint8Array(0),new Uint8Array(v.BTC_REVIEW_MAX+1),enc(new TextDecoder().decode(raw).trim()),enc(new TextDecoder().decode(raw).replace('"schema":','"schema":null,"schema":'))])await assert.rejects(v.reviewBtcRegional(b,hash(b)));
console.log("v64 invented aggregate and 22 hostile controls passed; metric values absent from projection/export");}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-btc-regional-v64-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#btc-regional-attribution button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"btc-regional-attribution/"});
 await until(()=>evaluate('document.querySelector("#btc-regional-file")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);
 const storage=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 const actual=process.env.QUANTAI_BTC_REGIONAL_WITNESS,bytes=actual?new Uint8Array(fs.readFileSync(actual)):fixture();const good=actual||path.join(profile,"local-score.json");if(actual)assert.equal(hash(bytes),"17a825edb2606c02dd829c4d45beccf2180b4a364c2c2668da3c877a82d6f5e5");else fs.writeFileSync(good,bytes);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#btc-regional-file"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 async function enter(x){await evaluate('document.querySelector("#btc-regional-attribution input[maxlength]").focus()');await call("Input.insertText",{text:x});}
 await evaluate('document.querySelector("#btc-regional-attribution input[type=checkbox]").click()'); await enter("0".repeat(64));await evaluate(button("Review native aggregate"));await until(()=>evaluate('document.querySelector("#btc-regional-attribution [role=alert]")?.innerText.includes("mismatch")'),"wrong pin reject");
 await evaluate('document.querySelector("#btc-regional-attribution input[maxlength]").select()');await enter(hash(bytes));await evaluate(button("Review native aggregate"));await until(()=>evaluate('!!document.querySelector("#btc-regional-attribution select")'),"native review");
 assert(await evaluate('document.querySelector("#btc-regional-attribution").innerText.includes("Historical as-issued eligible: 0")')); assert(await evaluate('!document.querySelector("#btc-regional-attribution").innerText.includes("beta_median")'));assert(await evaluate('document.querySelector("#btc-regional-attribution").innerText.includes("Mixed mean-absolute residual categories")'));
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});const output=path.join(downloadDir,"quantai-btc-regional-redacted.json");
 const expected=await v.btcRegionalExport(await v.reviewBtcRegional(bytes,hash(bytes))),completed=()=>fs.existsSync(output)&&fs.statSync(output).size>=Buffer.byteLength(expected,"utf8");await evaluate(button("Download count-only JSON"));await until(completed,"redacted export");const first=fs.readFileSync(output,"utf8");assert.equal(first,expected);fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download count-only JSON"));await until(completed,"repeat export");assert.equal(fs.readFileSync(output,"utf8"),first);
 for(const width of [390,1280,1536]){await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width===390});assert(await evaluate("document.documentElement.scrollWidth<="+(width+2)+"&&window.innerWidth<="+(width+2)));}
 await evaluate('document.querySelector("#btc-regional-attribution select").focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:"Home",code:"Home",windowsVirtualKeyCode:36});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"Home",code:"Home",windowsVirtualKeyCode:36});await until(()=>evaluate('document.querySelector("#btc-regional-attribution select").value==="0"'),"keyboard window");await until(()=>evaluate('document.querySelectorAll("#btc-regional-attribution [aria-label=\\"Exact support and categories\\"] tbody tr").length===4'),"four region rows");await evaluate('document.querySelectorAll("#btc-regional-attribution select")[1].focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});await until(()=>evaluate('document.querySelectorAll("#btc-regional-attribution select")[1].value==="own"'),"keyboard own support");await evaluate(button("Clear / cancel"));
 await evaluate(button("Clear / cancel"));await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(new TextDecoder().decode(bytes))+'],"local-score-drop.json",{type:"application/json"}));document.querySelector("#btc-regional-file").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');await evaluate('document.querySelector("#btc-regional-attribution input[type=checkbox]").click()');await enter(hash(bytes));await evaluate(button("Review native aggregate"));await until(()=>evaluate('!!document.querySelector("#btc-regional-attribution select")'),"drop review");
 await evaluate(button("Clear / cancel"));assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),storage);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390/1280/1536 offline Chrome: file pin retry, keyboard filter, drop, deterministic export, clear, zero HTTP/storage/overflow.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
