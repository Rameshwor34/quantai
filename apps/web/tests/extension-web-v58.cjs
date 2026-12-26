// M1601-1608: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_BOE_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("boeCoverage"),canon=load("privateEvidenceDesk").deskCanonical;
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex");
function seal(o){delete o.aggregate_sha256;return enc(canon({...o,aggregate_sha256:hash(canon(o))})+"\n");}
function fixture(){const sources={...v.BOE_FIXED.sources,workbooks:v.BOOK_FIXED.map((b,i)=>{const n=[552,108,23][i];return {...b,month_labels:n,native_month_end_offset_days:{"0":n},native_weekend_labels:0,missing_2year:0,missing_10year:0,available_25year:n,available_40year:i===0?0:n};})};const windows=v.BOE_WINDOWS.map(([start,end,n])=>({start,end,UK_calendar_labels:n,UK_2y10y_complete:n,US_latest_within_month_2y10y_complete:n,ECB_latest_within_month_USD_GBP_complete:n,UK_US_common_months:n,joint_UK_US_ECB_months:n,US_native_date_equals_UK_calendar_label:n,US_native_date_equals_UK_native_label:n,ECB_native_date_equals_UK_calendar_label:n,ECB_native_date_equals_UK_native_label:n,actual_capture_only_historical_support:0,coverage_partition_UK_US_ECB:{"111":n},UK_native_month_end_offset_days:{"0":n},US_month_end_offset_days:{"0":n},ECB_month_end_offset_days:{"0":n},UK_spot_10y_minus_2y_private_summary:{count:n,median_annual_bp_rounded_tenth:999999,negative:0,zero:0,positive:n},US_par_10y_minus_2y_private_summary:{count:n,median_annual_bp_rounded_tenth:-888888,negative:n,zero:0,positive:0}}));return seal({...v.BOE_FIXED,sources,windows});}
async function run(){if(process.argv.includes("--fixed")){process.stdout.write(JSON.stringify({fixed:v.BOE_FIXED,books:v.BOOK_FIXED}));return;}if(process.argv.includes("--file")){const b=fs.readFileSync(process.argv[process.argv.indexOf("--file")+1]);process.stdout.write(JSON.stringify(await v.reviewBoe(b,hash(b))));return;}
const raw=fixture(),r=await v.reviewBoe(raw,hash(raw));assert.equal(r.windows[5].counts.joint_UK_US_ECB_months,23);assert.equal(await v.boeExport(r),await v.boeExport(r));for(const t of [JSON.stringify(r),await v.boeExport(r)])for(const bad of ["999999","888888","median","private_summary","negative","positive"])assert(!t.includes(bad));
for(const f of [o=>o.claims.commercial_clearance=true,o=>o.protocol.basis="spread",o=>o.windows[0].UK_calendar_labels--,o=>o.windows[0].coverage_partition_UK_US_ECB["111"]--,o=>o.windows[0].UK_US_common_months--,o=>o.windows[0].US_native_date_equals_UK_native_label--,o=>o.windows[0].US_native_date_equals_UK_calendar_label--,o=>o.windows[0].actual_capture_only_historical_support=1,o=>o.windows[0].UK_native_month_end_offset_days={"4":240},o=>o.windows[0].UK_spot_10y_minus_2y_private_summary.positive--,o=>o.windows[0].US_par_10y_minus_2y_private_summary.median_annual_bp_rounded_tenth=9,o=>o.sources.workbooks[0].available_40year=1,o=>o.sources.workbooks[0].month_labels--,o=>o.sources.workbooks[2].native_month_end_offset_days={"1":23},o=>o.sources.workbooks[1].missing_2year=1,o=>o.sources.rights="commercial"]){const o=JSON.parse(new TextDecoder().decode(raw));f(o);const b=seal(o);await assert.rejects(v.reviewBoe(b,hash(b)));}
await assert.rejects(v.reviewBoe(raw,"0".repeat(64)));for(const b of [new Uint8Array(0),new Uint8Array(v.BOE_MAX+1),enc(new TextDecoder().decode(raw).trim()),enc(new TextDecoder().decode(raw).replace('"schema":','"schema":null,"schema":'))])await assert.rejects(v.reviewBoe(b,hash(b)));
console.log("v58 invented aggregate and 21 hostile controls passed; no quote values in projection");}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-boe-coverage-v58-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#uk-spot-coverage button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"uk-spot-coverage/"});
 await until(()=>evaluate('document.querySelector("#boe-file")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);
 const storage=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 const actual=process.env.QUANTAI_BOE_WITNESS,bytes=actual?new Uint8Array(fs.readFileSync(actual)):fixture();const good=actual||path.join(profile,"local-score.json");if(actual)assert.equal(hash(bytes),"aa67d44a81a14fb6e3791f5558422f96949cdcb6f9f7628f8b24d008849103c7");else fs.writeFileSync(good,bytes);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#boe-file"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 async function enter(x){await evaluate('document.querySelector("#uk-spot-coverage input[maxlength]").focus()');await call("Input.insertText",{text:x});}
 await evaluate('document.querySelector("#uk-spot-coverage input[type=checkbox]").click()'); await enter("0".repeat(64));await evaluate(button("Review native aggregate"));await until(()=>evaluate('document.querySelector("#uk-spot-coverage [role=alert]")?.innerText.includes("mismatch")'),"wrong pin reject");
 await evaluate('document.querySelector("#uk-spot-coverage input[maxlength]").select()');await enter(hash(bytes));await evaluate(button("Review native aggregate"));await until(()=>evaluate('!!document.querySelector("#uk-spot-coverage select")'),"native review");
 assert(await evaluate('document.querySelector("#uk-spot-coverage").innerText.includes("Capture-only historical support: 0")')); assert(await evaluate('!document.querySelector("#uk-spot-coverage").innerText.includes("999999")'));
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});const output=path.join(downloadDir,"quantai-boe-coverage-redacted.json");
 const expected=await v.boeExport(await v.reviewBoe(bytes,hash(bytes))),completed=()=>fs.existsSync(output)&&fs.statSync(output).size>=Buffer.byteLength(expected,"utf8");await evaluate(button("Download redacted JSON"));await until(completed,"redacted export");const first=fs.readFileSync(output,"utf8");assert.equal(first,expected);fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download redacted JSON"));await until(completed,"repeat export");assert.equal(fs.readFileSync(output,"utf8"),first);
 for(const width of [390,1280,1536]){await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width===390});assert(await evaluate("document.documentElement.scrollWidth<="+(width+2)+"&&window.innerWidth<="+(width+2)));}
 await evaluate('document.querySelector("#uk-spot-coverage select").focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:"Home",code:"Home",windowsVirtualKeyCode:36});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"Home",code:"Home",windowsVirtualKeyCode:36});await until(()=>evaluate('document.querySelector("#uk-spot-coverage select").value==="0"'),"keyboard window");await until(()=>evaluate('document.querySelectorAll("#uk-spot-coverage [aria-label=\\"Exact native offset table\\"] tbody tr").length===4'),"four native offsets");await evaluate(button("Clear / cancel"));
 await evaluate(button("Clear / cancel"));await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(new TextDecoder().decode(bytes))+'],"local-score-drop.json",{type:"application/json"}));document.querySelector("#boe-file").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');await evaluate('document.querySelector("#uk-spot-coverage input[type=checkbox]").click()');await enter(hash(bytes));await evaluate(button("Review native aggregate"));await until(()=>evaluate('!!document.querySelector("#uk-spot-coverage select")'),"drop review");
 await evaluate(button("Clear / cancel"));assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),storage);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390/1280/1536 offline Chrome: file pin retry, keyboard filter, drop, deterministic export, clear, zero HTTP/storage/overflow.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
