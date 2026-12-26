// M1601-1608: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_PRIOR_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("ticPriorReview"),canon=v.exactCanonical;
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex");
const seal=o=>{delete o.aggregate_sha256;return enc(canon({...o,aggregate_sha256:hash(canon(o))})+"\n");};
function summary(n){if(!n)return {n:0n,mean_ppm:null,median_ppm:null,mean_abs_ppm:null};const stats={stock_change:[1n,3n],net_sales:[-1n,3n],price_valuation:[1n,1n],other_residual:[-1n,3n]};return {n:BigInt(n),mean_ppm:stats,median_ppm:stats,mean_abs_ppm:Object.fromEntries(Object.entries(stats).map(([k,[a,b]])=>[k,[a<0n?-a:a,b]]))};}
function fixture(){const panels=Object.fromEntries(Object.entries(v.PRIOR_CODES).map(([c,name])=>[c,{name,windows:v.PRIOR_WINDOWS.map(([start,end,n])=>{const a=n-1;return {start,end,native_months:BigInt(n),eligible_adjacent_outcomes:BigInt(a),common_all_lag_outcomes:BigInt(a),historical_capture_only_admissible:0n,unclassified_by_lag:{"1":0n,"2":0n,"3":0n},context_label_transitions_vs_primary:{"1":0n,"2":0n,"3":0n},unpartitioned_common:summary(a),fixed_partitions:Object.fromEntries(v.LAGS.map(l=>[l,Object.fromEntries(v.STATES.map(s=>{const k=s==="above|positive"?2:s==="below|negative"?a-2:0;return [s,{descriptive_support_at_least_six:k>=6,...summary(k)}];}))]))};})}]));return seal({...v.PRIOR_FIXED,panels});}
async function run(){if(process.argv.includes("--fixed")){process.stdout.write(canon(v.PRIOR_FIXED));return;}if(process.argv.includes("--file")){const b=fs.readFileSync(process.argv[process.argv.indexOf("--file")+1]);process.stdout.write(JSON.stringify(await v.reviewPrior(b,hash(b))));return;}
const raw=fixture(),r=await v.reviewPrior(raw,hash(raw));assert.equal(r.panels["99996"][0].groups["2"]["above|positive"].n,2);assert.equal(await v.priorExport(r),await v.priorExport(r));assert(!(await v.priorExport(r)).includes("mean"));assert.equal(v.parseExact("123456789012345678901234567890"),123456789012345678901234567890n);assert.equal(v.approximate(["-1","3"]),"−0.3");
const win=o=>o.panels["99996"].windows[0];for(const f of [o=>o.claims.forecast=true,o=>o.method.primary_lag_completed_months=1n,o=>o.method.fixed_trailing_months=11n,o=>win(o).native_months--,o=>win(o).eligible_adjacent_outcomes++,o=>win(o).common_all_lag_outcomes--,o=>win(o).historical_capture_only_admissible=1n,o=>win(o).context_label_transitions_vs_primary["2"]=1n,o=>win(o).context_label_transitions_vs_primary["1"]=22n,o=>win(o).unclassified_by_lag["1"]=1n,o=>win(o).fixed_partitions["2"]["above|positive"].descriptive_support_at_least_six=true,o=>win(o).fixed_partitions["2"]["above|positive"].n=3n,o=>win(o).fixed_partitions["2"]["above|positive"].mean_ppm.stock_change=[2n,6n],o=>win(o).fixed_partitions["2"]["above|positive"].mean_ppm.stock_change=[9n,1n],o=>win(o).fixed_partitions["2"]["above|positive"].mean_abs_ppm.stock_change=[0n,1n],o=>win(o).fixed_partitions["2"]["above|positive"].median_ppm.stock_change=[9n,1n],o=>win(o).fixed_partitions["2"]["above|positive"].mean_abs_ppm.net_sales=[2n,3n]]){const o=v.parseExact(new TextDecoder().decode(raw).trim());f(o);const b=seal(o);await assert.rejects(v.reviewPrior(b,hash(b)));}
await assert.rejects(v.reviewPrior(raw,"0".repeat(64)));for(const b of [new Uint8Array(0),new Uint8Array(v.PRIOR_MAX+1),enc(new TextDecoder().decode(raw).trim()),enc(new TextDecoder().decode(raw).replace('"schema":','"schema":null,"schema":'))])await assert.rejects(v.reviewPrior(b,hash(b)));
console.log("v62 invented aggregate and 22 hostile controls passed; large integer exactness");}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-tic-prior-v62-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#tic-prior-context button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"tic-prior-context/"});
 await until(()=>evaluate('document.querySelector("#prior-file")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);
 const storage=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 const actual=process.env.QUANTAI_PRIOR_WITNESS,bytes=actual?new Uint8Array(fs.readFileSync(actual)):fixture();const good=actual||path.join(profile,"local-score.json");if(actual)assert.equal(hash(bytes),"a446d69e1bc7edfecbbf92c501c752b9732e36e891779d6aed876e84938e95fc");else fs.writeFileSync(good,bytes);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#prior-file"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 async function enter(x){await evaluate('document.querySelector("#tic-prior-context input[maxlength]").focus()');await call("Input.insertText",{text:x});}
 await enter("0".repeat(64));await evaluate(button("Review native aggregate"));await until(()=>evaluate('document.querySelector("#tic-prior-context [role=alert]")?.innerText.includes("mismatch")'),"wrong pin reject");
 await evaluate('document.querySelector("#tic-prior-context input[maxlength]").select()');await enter(hash(bytes));await evaluate(button("Review native aggregate"));await until(()=>evaluate('!!document.querySelector("#tic-prior-context select")'),"native review");
 assert(await evaluate('document.querySelector("#tic-prior-context").innerText.includes("Historical capture-only admissible: 0")')); assert(await evaluate('document.querySelector("#tic-prior-context").innerText.includes("Sparse: fewer than six")'));if(actual)assert(await evaluate('document.querySelector("#tic-prior-context").innerText.includes("Observed net-sales sign reversal")'));
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});const output=path.join(downloadDir,"quantai-tic-prior-redacted.json");
 const expected=await v.priorExport(await v.reviewPrior(bytes,hash(bytes))),completed=()=>fs.existsSync(output)&&fs.statSync(output).size>=Buffer.byteLength(expected,"utf8");await evaluate(button("Download redacted JSON"));await until(completed,"redacted export");const first=fs.readFileSync(output,"utf8");assert.equal(first,expected);fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download redacted JSON"));await until(completed,"repeat export");assert.equal(fs.readFileSync(output,"utf8"),first);
 await evaluate('document.querySelector("#tic-prior-context details summary").click()');await until(()=>evaluate('document.querySelector("#tic-prior-context details").open'),"exact rational expansion");
 for(const width of [390,1280,1536]){await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width===390});assert(await evaluate("document.documentElement.scrollWidth<="+(width+2)+"&&window.innerWidth<="+(width+2)));}
 await evaluate('document.querySelector("#tic-prior-context select").focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});await until(()=>evaluate('document.querySelector("#tic-prior-context select").value==="1"'),"keyboard window");await evaluate('document.querySelectorAll("#tic-prior-context select")[2].focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:"Home",code:"Home",windowsVirtualKeyCode:36});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"Home",code:"Home",windowsVirtualKeyCode:36});await until(()=>evaluate('document.querySelectorAll("#tic-prior-context select")[2].value==="1"'),"keyboard lag");await until(()=>evaluate('document.querySelectorAll("#tic-prior-context [aria-label=\\"Component contrast table\\"] tbody tr").length===4'),"four accounting components");await evaluate(button("Clear / cancel"));
 await evaluate(button("Clear / cancel"));await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(new TextDecoder().decode(bytes))+'],"local-score-drop.json",{type:"application/json"}));document.querySelector("#prior-file").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');await enter(hash(bytes));await evaluate(button("Review native aggregate"));await until(()=>evaluate('!!document.querySelector("#tic-prior-context select")'),"drop review");
 await evaluate(button("Clear / cancel"));assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),storage);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390/1280/1536 offline Chrome: file pin retry, keyboard filter, drop, deterministic export, clear, zero HTTP/storage/overflow.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
