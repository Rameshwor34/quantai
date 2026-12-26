// M1601-1608: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_H10_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("h10BroadReview"),canon=load("privateEvidenceDesk").deskCanonical;
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex");
function seal(o){delete o.aggregate_sha256;return enc(canon({...o,aggregate_sha256:hash(canon(o))})+"\n");}
function brief(n){return {n,median_index_ticks:n?[1000000,1]:null,minimum_index_ticks:n?1000000:null,maximum_index_ticks:n?1000000:null};}
function fixture(){const windows=v.H10_WINDOWS.map(([start,end],i)=>{let n=0;for(let t=Date.parse(start);t<=Date.parse(end);t+=86400000){const d=new Date(t).getUTCDay();if(d!==0&&d!==6)n++;}const a=n-1,f=i<2?0:a;return {start,end,H10_weekday_labels:n,H10_numeric_labels:a,H10_explicit_ND:1,ECB_USD_reference_complete:a,Treasury_2y10y_complete:a,NYFed_SOFR_OBFR_both:f,H10_ECB_Treasury_exact_date_common:a,H10_ECB_Treasury_funding_exact_date_common:f,actual_capture_only_historical_support:0,presence_partition_H10_ECB_Treasury_funding:{"0000":1,[i<2?"1110":"1111"]:a},H10_level_all_numeric:brief(a),H10_level_three_source_common:brief(a),H10_level_four_family_common:brief(f),latest_three_source_common:end};});return seal({...v.H10_FIXED,source_coverage:{weekday_labels:5470,numeric:5465,explicit_ND:5,first:"2006-01-02",last:"2026-12-18"},rebase_check:{January_2006_labels:22,mean_index_ticks_fraction:[1000000,1],mean_minus_100_index_ticks_fraction:[0,1],consistent_with_rebased_monthly_average_at_display_precision:true},windows});}
async function run(){if(process.argv.includes("--fixed")){process.stdout.write(JSON.stringify(v.H10_FIXED));return;}if(process.argv.includes("--file")){const b=fs.readFileSync(process.argv[process.argv.indexOf("--file")+1]);process.stdout.write(JSON.stringify(await v.reviewH10(b,hash(b))));return;}
const raw=fixture(),r=await v.reviewH10(raw,hash(raw));assert.equal(r.nd,5);assert.equal(await v.h10Export(r),await v.h10Export(r));assert(!(await v.h10Export(r)).includes("median"));
for(const f of [o=>o.claims.forecast_or_edge=true,o=>o.protocol.missing="fill",o=>o.source_coverage.numeric--,o=>o.rebase_check.January_2006_labels--,o=>o.rebase_check.mean_index_ticks_fraction=[1000001,1],o=>o.rebase_check.mean_minus_100_index_ticks_fraction=[1,3],o=>o.rebase_check.mean_minus_100_index_ticks_fraction=[0,2],o=>o.windows[0].H10_weekday_labels--,o=>o.windows[0].H10_explicit_ND++,o=>o.windows[0].NYFed_SOFR_OBFR_both++,o=>o.windows[0].presence_partition_H10_ECB_Treasury_funding["1110"]--,o=>o.windows[0].latest_three_source_common="2006-01-02",o=>o.windows[0].H10_level_four_family_common.minimum_index_ticks=1,o=>o.windows[0].H10_level_all_numeric.median_index_ticks=[2000000,2],o=>o.windows[0].H10_level_three_source_common.maximum_index_ticks=1000001,o=>o.windows[1].actual_capture_only_historical_support=1,o=>o.sources.rights="approved"]){const o=JSON.parse(new TextDecoder().decode(raw));f(o);const b=seal(o);await assert.rejects(v.reviewH10(b,hash(b)));}
await assert.rejects(v.reviewH10(raw,"0".repeat(64)));for(const b of [new Uint8Array(0),new Uint8Array(v.H10_MAX+1),enc(new TextDecoder().decode(raw).trim()),enc(new TextDecoder().decode(raw).replace('"schema":','"schema":null,"schema":'))])await assert.rejects(v.reviewH10(b,hash(b)));
console.log("v60 invented aggregate and 22 hostile controls passed");}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-h10-broad-v60-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#broad-dollar-reference button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"broad-dollar-reference/"});
 await until(()=>evaluate('document.querySelector("#h10-file")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);
 const storage=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 const actual=process.env.QUANTAI_H10_WITNESS,bytes=actual?new Uint8Array(fs.readFileSync(actual)):fixture();const good=actual||path.join(profile,"local-score.json");if(actual)assert.equal(hash(bytes),"f71c6cedff332f60eae4ec788d71e883792227a4f9cb4574a37d76ed27789ec3");else fs.writeFileSync(good,bytes);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#h10-file"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 async function enter(x){await evaluate('document.querySelector("#broad-dollar-reference input[maxlength]").focus()');await call("Input.insertText",{text:x});}
 await enter("0".repeat(64));await evaluate(button("Review native aggregate"));await until(()=>evaluate('document.querySelector("#broad-dollar-reference [role=alert]")?.innerText.includes("mismatch")'),"wrong pin reject");
 await evaluate('document.querySelector("#broad-dollar-reference input[maxlength]").select()');await enter(hash(bytes));await evaluate(button("Review native aggregate"));await until(()=>evaluate('!!document.querySelector("#broad-dollar-reference select")'),"native review");
 assert(await evaluate('document.querySelector("#broad-dollar-reference").innerText.includes("Capture-only historical support: 0")')); if(actual)assert(await evaluate('document.querySelector("#broad-dollar-reference").innerText.includes("215 explicit ND")'));
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});const output=path.join(downloadDir,"quantai-h10-reference-redacted.json");
 const expected=await v.h10Export(await v.reviewH10(bytes,hash(bytes))),completed=()=>fs.existsSync(output)&&fs.statSync(output).size>=Buffer.byteLength(expected,"utf8");await evaluate(button("Download redacted JSON"));await until(completed,"redacted export");const first=fs.readFileSync(output,"utf8");assert.equal(first,expected);fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download redacted JSON"));await until(completed,"repeat export");assert.equal(fs.readFileSync(output,"utf8"),first);
 for(const width of [390,1280,1536]){await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width===390});assert(await evaluate("document.documentElement.scrollWidth<="+(width+2)+"&&window.innerWidth<="+(width+2)));}
 await evaluate('document.querySelector("#broad-dollar-reference select").focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:"Home",code:"Home",windowsVirtualKeyCode:36});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"Home",code:"Home",windowsVirtualKeyCode:36});await until(()=>evaluate('document.querySelector("#broad-dollar-reference select").value==="0"'),"keyboard window");await until(()=>evaluate('document.querySelectorAll("#broad-dollar-reference [aria-label=\\"Exact index level summary\\"] tbody tr").length===3'),"three level summaries");await evaluate(button("Clear / cancel"));
 await evaluate(button("Clear / cancel"));await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(new TextDecoder().decode(bytes))+'],"local-score-drop.json",{type:"application/json"}));document.querySelector("#h10-file").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');await enter(hash(bytes));await evaluate(button("Review native aggregate"));await until(()=>evaluate('!!document.querySelector("#broad-dollar-reference select")'),"drop review");
 await evaluate(button("Clear / cancel"));assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),storage);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390/1280/1536 offline Chrome: file pin retry, keyboard filter, drop, deterministic export, clear, zero HTTP/storage/overflow.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
