// M1601-1608: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_TIC_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("ticHoldingsReview"),canon=load("privateEvidenceDesk").deskCanonical;
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex");
function seal(o){delete o.aggregate_sha256;return enc(canon({...o,aggregate_sha256:hash(canon(o))})+"\n");}
function res(n,m=0){return {complete:n,exact_zero:m===0?n:0,within_one_display_million:Math.abs(m)<=1?n:0,min_USD_millions:n?m:null,max_USD_millions:n?m:null,absolute_sum_USD_millions:n*Math.abs(m)};}
function fixture(){const unsupported=["for_treas_net","for_lt_treas_net","for_lt_treas_valchg"],coverage={native_code_panels:91,native_months_each:82,rows:7462,first:"2020-01",last:"2026-10",missing_by_native_field:Object.fromEntries(v.TIC_FIELDS.map(k=>[k,unsupported.includes(k)?91*37:0]))};const selected=Object.fromEntries(Object.entries(v.TIC_CODES).map(([code,name])=>[code,{name,windows:v.TIC_WINDOWS.map(([start,end,n],i)=>({start,end,native_months:n,missing_by_native_field:Object.fromEntries(v.TIC_FIELDS.map(k=>[k,i===0&&unsupported.includes(k)?n:0])),...Object.fromEntries(v.TIC_DIAGNOSTICS.map((k,j)=>[k,res([n,i===0?0:n,n-1,i===0?0:n-1,i===0?0:n-1,n-1][j],j===3||j===4?5:0)]))}))}]));const grand_total_context=v.TIC_WINDOWS.map(([start,end,n])=>({start,end,TIC_native_month:n,TIC_stock_numeric:n,all_native_month_context:n,last_native_dates_equal:n-1,any_exact_shared_market_date:n,actual_historical_as_issued_support:0}));return seal({...v.TIC_FIXED,coverage,selected,grand_total_context});}
async function run(){if(process.argv.includes("--fixed")){process.stdout.write(JSON.stringify(v.TIC_FIXED));return;}if(process.argv.includes("--file")){const b=fs.readFileSync(process.argv[process.argv.indexOf("--file")+1]);process.stdout.write(JSON.stringify(await v.reviewTic(b,hash(b))));return;}
const raw=fixture(),r=await v.reviewTic(raw,hash(raw));assert.equal(r.selected["99996"][2].diagnostics[v.TIC_DIAGNOSTICS[3]].absolute_sum_USD_millions,105);assert.equal(await v.ticExport(r),await v.ticExport(r));assert(!(await v.ticExport(r)).includes("absolute_sum"));
for(const f of [o=>o.claims.beneficial_ownership_verified=true,o=>o.method.residual="flow",o=>o.coverage.rows--,o=>o.coverage.missing_by_native_field.for_lt_treas_net--,o=>o.selected["42609"].name="country",o=>o.selected["99996"].windows[0].missing_by_native_field.for_lt_treas_net--,o=>o.selected["99996"].windows[0][v.TIC_DIAGNOSTICS[1]].complete=1,o=>o.selected["99996"].windows[2][v.TIC_DIAGNOSTICS[3]].within_one_display_million=21,o=>o.selected["99996"].windows[2][v.TIC_DIAGNOSTICS[3]].absolute_sum_USD_millions++,o=>o.selected["99996"].windows[2][v.TIC_DIAGNOSTICS[3]].min_USD_millions=0,o=>o.selected["99996"].windows[2][v.TIC_DIAGNOSTICS[3]].exact_zero=1,o=>o.selected["99996"].windows[2][v.TIC_DIAGNOSTICS[3]].complete++,o=>o.grand_total_context[0].TIC_stock_numeric--,o=>o.grand_total_context[0].any_exact_shared_market_date=1,o=>o.grand_total_context[0].actual_historical_as_issued_support=1,o=>o.source.rights="approved"]){const o=JSON.parse(new TextDecoder().decode(raw));f(o);const b=seal(o);await assert.rejects(v.reviewTic(b,hash(b)));}
await assert.rejects(v.reviewTic(raw,"0".repeat(64)));for(const b of [new Uint8Array(0),new Uint8Array(v.TIC_MAX+1),enc(new TextDecoder().decode(raw).trim()),enc(new TextDecoder().decode(raw).replace('"schema":','"schema":null,"schema":'))])await assert.rejects(v.reviewTic(b,hash(b)));
console.log("v61 invented aggregate and 21 hostile controls passed");}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-tic-v61-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#tic-holdings button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"tic-holdings/"});
 await until(()=>evaluate('document.querySelector("#tic-file")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);
 const storage=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 const actual=process.env.QUANTAI_TIC_WITNESS,bytes=actual?new Uint8Array(fs.readFileSync(actual)):fixture();const good=actual||path.join(profile,"local-score.json");if(actual)assert.equal(hash(bytes),"db91473b3e2df9a3ad924a09c743c9017bbb686d99a92c09086d8de6ad30f8ca");else fs.writeFileSync(good,bytes);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#tic-file"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 async function enter(x){await evaluate('document.querySelector("#tic-holdings input[maxlength]").focus()');await call("Input.insertText",{text:x});}
 await enter("0".repeat(64));await evaluate(button("Review native aggregate"));await until(()=>evaluate('document.querySelector("#tic-holdings [role=alert]")?.innerText.includes("mismatch")'),"wrong pin reject");
 await evaluate('document.querySelector("#tic-holdings input[maxlength]").select()');await enter(hash(bytes));await evaluate(button("Review native aggregate"));await until(()=>evaluate('!!document.querySelector("#tic-holdings select")'),"native review");
 assert(await evaluate('document.querySelector("#tic-holdings").innerText.includes("Actual historical as-issued support: 0")')); if(actual)assert(await evaluate('document.querySelector("#tic-holdings").innerText.includes("1312 / 7462 missing")'));
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});const output=path.join(downloadDir,"quantai-tic-redacted.json");
 const expected=await v.ticExport(await v.reviewTic(bytes,hash(bytes))),completed=()=>fs.existsSync(output)&&fs.statSync(output).size>=Buffer.byteLength(expected,"utf8");await evaluate(button("Download redacted JSON"));await until(completed,"redacted export");const first=fs.readFileSync(output,"utf8");assert.equal(first,expected);fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download redacted JSON"));await until(completed,"repeat export");assert.equal(fs.readFileSync(output,"utf8"),first);
 for(const width of [390,1280,1536]){await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width===390});assert(await evaluate("document.documentElement.scrollWidth<="+(width+2)+"&&window.innerWidth<="+(width+2)));}
 await evaluate('document.querySelector("#tic-holdings select").focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:"Home",code:"Home",windowsVirtualKeyCode:36});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"Home",code:"Home",windowsVirtualKeyCode:36});await until(()=>evaluate('document.querySelector("#tic-holdings select").value==="0"'),"keyboard window");await until(()=>evaluate('document.querySelectorAll("#tic-holdings [aria-label=\\"Exact residual summary table\\"] tbody tr").length===6'),"six residual diagnostics");await evaluate('document.querySelectorAll("#tic-holdings select")[1].focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:"Home",code:"Home",windowsVirtualKeyCode:36});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"Home",code:"Home",windowsVirtualKeyCode:36});await until(()=>evaluate('document.querySelectorAll("#tic-holdings select")[1].value==="13005"'),"keyboard native code");await evaluate(button("Clear / cancel"));
 await evaluate(button("Clear / cancel"));await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(new TextDecoder().decode(bytes))+'],"local-score-drop.json",{type:"application/json"}));document.querySelector("#tic-file").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');await enter(hash(bytes));await evaluate(button("Review native aggregate"));await until(()=>evaluate('!!document.querySelector("#tic-holdings select")'),"drop review");
 await evaluate(button("Clear / cancel"));assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),storage);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390/1280/1536 offline Chrome: file pin retry, keyboard filter, drop, deterministic export, clear, zero HTTP/storage/overflow.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
