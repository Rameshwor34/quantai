// M1257-1264: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_PROJECT_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("privateProjectLauncher"),s=load("externalStrategyValidation"),f=load("externalForecastValidation"),p=load("privatePortfolioIntake");
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex");
async function run(){
 const inputs=v.demoProjectInputs(),result=await v.runLocalProject(inputs);
 assert.deepEqual(result.map(x=>[x.kind,x.observations,x.paired]),[["strategy",6,6],["forecast",33,27],["portfolio",1,null]]);
 const text=await v.projectManifestReceipt(result,"generated_demo"),manifest=JSON.parse(text);
 assert.equal(manifest.content_sha256,hash(JSON.stringify(manifest.body)));assert.equal(manifest.body.items.length,3);
 assert(!Object.values(manifest.body.authorization).some(Boolean));assert.equal(await v.projectManifestReceipt(result.slice().reverse(),"generated_demo"),text);
 for(const forbidden of [p.PORTFOLIO_DEMO_PIN,f.DEMO_FORECAST_PIN,"USD","EUR","2024-","2026-","total_return","brier","nav_base_minor","SYN-EU","filename","path","input_sha256"])assert(!text.includes(forbidden),forbidden);
 assert.equal(result[0].receipt,await s.browserReceipt(await s.validateExternalCsv(inputs[0].bytes,inputs[0].declaration)));
 assert.equal(result[1].receipt,await f.forecastBrowserReceipt(await f.validateForecastCsv(inputs[1].bytes,inputs[1].declaration)));
 assert.equal(result[2].receipt,await p.portfolioBrowserReceipt(await p.validatePortfolioJson(inputs[2].bytes)));
 assert.deepEqual((await v.runLocalProject(inputs.slice().reverse())).map(x=>x.receipt),result.map(x=>x.receipt));
 const missing=JSON.parse(new TextDecoder().decode(inputs[2].bytes));missing.positions[0].mark=null;
 let one=await v.runLocalProject([{...inputs[2],bytes:enc(JSON.stringify(missing)),pin:{mode:"local_computed"}}]);assert.equal(one[0].status,"whole_nav_withheld");assert.deepEqual(v.projectManifest(one,"local_files").missing_kinds,["strategy","forecast"]);
 const blank=f.FORECAST_HEADER+"\nSYN_A,2024-01-01T00:00:00Z,2024-01-01T01:00:00Z,,,0.4,\n";
 one=await v.runLocalProject([{...inputs[1],bytes:enc(blank),pin:{mode:"local_computed"},declaration:{horizon_minutes:60,as_of_utc:"2024-01-01T02:00:00Z",block_length_issue_clusters:2}}]);assert.equal(one[0].status,"no_paired_forecast_support");
 assert.throws(()=>v.projectManifest([{...result[0],status:"sensitive source name"}],"local_files"));
 const invalid=[[],[inputs[0],inputs[0]],[...inputs,inputs[0]],[{...inputs[0],pin:{mode:"supplied",expected:"0".repeat(64)}}],[{...inputs[0],pin:{mode:"supplied",expected:"A".repeat(64)}}],[{...inputs[0],pin:{mode:"local_computed",expected:"fake"}}],[{...inputs[0],bytes:new Uint8Array(0)}],[{...inputs[0],bytes:new Uint8Array(v.PROJECT_CAPS.strategy+1)}],[{...inputs[0],declaration:{basis:"gross"}}],[{...inputs[0],declaration:{basis:"fake",calendar:"business_daily"}}],[inputs[0],{...inputs[1],pin:{mode:"local_computed"},bytes:inputs[0].bytes}],[inputs[0],{...inputs[1],pin:{mode:"local_computed"},bytes:enc("bad")}],[inputs[0],{...inputs[2],declaration:{holding_basis:"leveraged"}}],[inputs[0],{...inputs[2],pin:{mode:"local_computed"},bytes:enc("{}")}],[{...inputs[1],declaration:{...inputs[1].declaration,as_of_utc:"bad"}}]];
 for(const cases of invalid)await assert.rejects(v.runLocalProject(cases));
 if(process.argv.includes("--parity")){console.log(JSON.stringify({manifest:manifest.body,receipts:result.map(x=>JSON.parse(x.receipt).body),fixtures:inputs.map(x=>({bytes:Buffer.from(x.bytes).toString("base64"),declaration:x.declaration}))}));return;}
 console.log("3 exact direct module receipts, 2 withheld-state variants, "+invalid.length+" invalid project controls, deterministic order and redacted manifest passed.");
}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-project-v32-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#private-project-launcher button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"project-launcher/"});
 await until(()=>evaluate('document.querySelector("#private-project-launcher input[type=checkbox]")&&typeof crypto.subtle.digest==="function"'),"initial page");
 await pause(1400);assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 const persistentBefore=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');
 await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 await evaluate('Array.from(document.querySelectorAll("#private-project-launcher button")).find(b=>b.textContent.includes("Run generated examples")).focus()');
 await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",windowsVirtualKeyCode:32,text:" "});
 await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
 await until(()=>evaluate('document.querySelectorAll("#private-project-launcher article").length===3'),"offline generated project");
 assert(await evaluate('document.querySelector("#private-project-launcher").innerText.includes("33 issued forecast rows")'));
 assert(await evaluate('document.querySelector("#private-project-launcher").innerText.includes("not cleared")'));
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);
 await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
 const output=path.join(downloadDir,"quantai-private-project-manifest.json");
 await evaluate(button("Download privacy-reduced manifest"));await until(()=>fs.existsSync(output),"manifest export");
 const first=fs.readFileSync(output,"utf8"),expected=await v.projectManifestReceipt(await v.runLocalProject(v.demoProjectInputs()),"generated_demo");
 assert.equal(first,expected);fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download privacy-reduced manifest"));await until(()=>fs.existsSync(output),"repeat manifest");assert.equal(fs.readFileSync(output,"utf8"),first);
 await evaluate(button("Download strategy aggregate receipt"));await until(()=>fs.existsSync(path.join(downloadDir,"quantai-strategy-browser-receipt.json")),"direct receipt download");
 await call("Emulation.setEmulatedMedia",{media:"print"});assert(await evaluate('getComputedStyle(document.querySelector("#private-project-launcher fieldset").closest(".print\\\\:hidden")).display==="none"'));await call("Emulation.setEmulatedMedia",{media:"screen"});
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('document.querySelectorAll("#private-project-launcher article").length===0'),"clear project");
 await evaluate('document.querySelector("#private-project-launcher fieldset input").click()');
 await until(()=>evaluate('!!document.querySelector("#project-file-strategy")'),"strategy family");
 async function select(index,value){await evaluate('(()=>{const s=document.querySelectorAll("#private-project-launcher fieldset select")['+index+'];s.value='+JSON.stringify(value)+';s.dispatchEvent(new Event("change",{bubbles:true}));return true})()');}
 await select(0,"gross");await select(1,"business_daily");await select(2,"supplied");
 await until(()=>evaluate('!!document.querySelector("#private-project-launcher input[maxlength]")'),"pin field");
 const goodFile=path.join(profile,"generated-source.csv");fs.writeFileSync(goodFile,s.DEMO_CSV);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#project-file-strategy"})).nodeId;
 await evaluate('document.querySelector("#private-project-launcher input[maxlength]").focus()');await call("Input.insertText",{text:"0".repeat(64)});
 await call("DOM.setFileInputFiles",{nodeId:input,files:[goodFile]});
 await evaluate(button("Validate selected project"));await until(()=>evaluate('document.querySelector("#private-project-launcher [role=alert]")?.innerText.includes("does not match")'),"wrong pin");
 assert(await evaluate('document.querySelectorAll("#private-project-launcher article").length===0'));
 await evaluate('document.querySelector("#private-project-launcher input[maxlength]").select()');await call("Input.insertText",{text:hash(s.DEMO_CSV)});
 await evaluate(button("Validate selected project"));await until(()=>evaluate('document.querySelectorAll("#private-project-launcher article").length===1'),"pin retry");
 await evaluate(button("Clear / cancel"));
 await evaluate('document.querySelector("#private-project-launcher fieldset input").click()');
 await until(()=>evaluate('!!document.querySelector("#project-file-strategy")'),"drop family");
 await select(0,"gross");await select(1,"business_daily");await select(2,"local_computed");
 await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(s.DEMO_CSV)+'],"generated-drop.csv",{type:"text/csv"}));document.querySelector("#project-file-strategy").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');
 await evaluate(button("Validate selected project"));await until(()=>evaluate('document.querySelectorAll("#private-project-launcher article").length===1'),"local computed drop");
 await call("Emulation.setDeviceMetricsOverride",{width:1536,height:900,deviceScaleFactor:1,mobile:false});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('document.querySelectorAll("#private-project-launcher article").length===0'),"clear");
 assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),persistentBefore);
 assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390px/1536px offline Chrome: keyboard generated project, separate units, manifest and individual receipt downloads, exact repeat, print, native file selection and drop, wrong pin rejection/retry, clear, no HTTP/storage change passed.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
