// M1257-1264: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_INTAKE_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("privateProjectLauncher"),g=load("projectIntakeGuide"),s=load("externalStrategyValidation"),f=load("externalForecastValidation");
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex");
async function run(){
 const base={selected:true,bytes:8,mode:"local_computed",pin:"",basis:"gross",clock:"business_daily",horizon:"60",cutoff:"2024-01-17T02:00:00Z",block:"3",fixed:true};
 for(const k of v.PROJECT_KINDS)assert(g.intakeChecks(k,base).every(x=>x.ready));
 for(const [key,value] of [["horizon","0"],["horizon","1e3"],["horizon","10081"],["horizon","01"],["block","33"],["block","1.5"],["cutoff","2024-02-30T00:00:00Z"],["cutoff","2024-01-17T02:00:00+00:00"]])assert(!g.intakeChecks("forecast",{...base,[key]:value})[0].ready,key);
 for(const x of [{bytes:0},{bytes:Infinity},{bytes:v.PROJECT_CAPS.strategy+1}])assert(!g.intakeChecks("strategy",{...base,...x})[2].ready);
 assert(!g.intakeChecks("strategy",{...base,mode:"supplied",pin:"A".repeat(64)})[1].ready);
 assert(!g.intakeChecks("portfolio",{...base,fixed:false})[0].ready);
 const inputs=v.demoProjectInputs();
 for(const input of inputs){const e=await g.generatedProjectExample(input.kind);assert.deepEqual(e.bytes,input.bytes);assert.equal(e.pin,hash(input.bytes));assert.equal(await g.detectGeneratedProjectInput(input.kind,e.bytes),true);e.bytes[0]^=1;assert.equal(await g.detectGeneratedProjectInput(input.kind,e.bytes),false);}
 try{await v.runLocalProject([inputs[0],{...inputs[1],pin:{mode:"supplied",expected:"0".repeat(64)}}]);assert.fail("pin accepted");}catch(e){const a=g.projectRecovery(e);assert.equal(a.family,"forecast");assert.equal(a.phase,"admission");assert(a.reason.includes("does not match"));}
 try{await v.runLocalProject([inputs[0],{...inputs[1],pin:{mode:"local_computed"},bytes:enc("bad")}]);assert.fail("bad forecast accepted");}catch(e){const a=g.projectRecovery(e);assert.equal(a.family,"forecast");assert.equal(a.phase,"calculation");assert(a.reason.includes("header"));}
 assert(!JSON.stringify(g.projectRecovery(new Error("sensitive private filename secret"))).includes("secret"));
 console.log("v67 exact readiness, 3 generated download pins, mutated sample detection and typed privacy-safe rejection passed");
}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-intake-v67-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#private-project-launcher button')).find(b=>b.textContent.trim()==="+JSON.stringify(label)+").click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"project-launcher/"});await until(()=>evaluate('document.querySelector("#private-project-launcher fieldset input")'),"initial page");await pause(1000);
 const storage=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 const toggle=k=>evaluate('document.querySelectorAll("#private-project-launcher fieldset")['+k+'].querySelector("input").click()');
 await toggle(1);await until(()=>evaluate('!!document.querySelector("#project-file-forecast")'),"forecast selected");
 await evaluate('document.querySelectorAll("#private-project-launcher fieldset")[1].querySelector("details summary").click()');
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
 await evaluate(button("Download generated forecast sample"));const downloaded=path.join(downloadDir,"quantai-generated-forecast.csv");await until(()=>fs.existsSync(downloaded)&&fs.statSync(downloaded).size===f.demoForecastBytes().length,"generated sample download");assert.equal(hash(fs.readFileSync(downloaded)),f.DEMO_FORECAST_PIN);
 await until(()=>evaluate('document.querySelector("#private-project-launcher").innerText.includes("Generated sample SHA-256")'),"visible generated pin");assert(await evaluate('document.querySelector("#project-file-forecast").files.length===0&&document.querySelectorAll("#private-project-launcher fieldset")[1].querySelector("select").value===""'));
 await evaluate(button("Use example declarations only"));await until(()=>evaluate('document.querySelectorAll("#private-project-launcher fieldset")[1].querySelector("input[type=number]").value==="60"'),"example declarations only");
 async function choose(id,file){const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#"+id})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[file]});}
 async function select(k,i,value){await evaluate('(()=>{const e=document.querySelectorAll("#private-project-launcher fieldset")['+k+'].querySelectorAll("select")['+i+'];e.value='+JSON.stringify(value)+';e.dispatchEvent(new Event("change",{bubbles:true}));return true})()');}
 async function typeField(selector,value){await evaluate('document.querySelector('+JSON.stringify(selector)+').focus();document.querySelector('+JSON.stringify(selector)+').select()');await call("Input.insertText",{text:value});}
 await select(1,0,"supplied");await choose("project-file-forecast",downloaded);await typeField("#private-project-launcher input[maxlength]","0".repeat(64));
 await typeField("#private-project-launcher fieldset:nth-of-type(2) input[type=number]","10081");await until(()=>evaluate('Array.from(document.querySelectorAll("#private-project-launcher button")).find(b=>b.textContent==="Validate selected project").disabled'),"invalid horizon disabled");assert(await evaluate('document.querySelector("#private-project-launcher").innerText.includes("Needs input: Declarations")'));
 await evaluate(button("Use example declarations only"));await evaluate(button("Validate selected project"));await until(()=>evaluate('document.querySelector("#private-project-launcher [role=alert]")?.innerText.includes("Binary event forecasts · admission: Supplied file SHA-256 does not match")'),"specific pin recovery");assert(await evaluate('document.querySelectorAll("#private-project-launcher article").length===0'));
 await typeField("#private-project-launcher input[maxlength]",f.DEMO_FORECAST_PIN);await evaluate(button("Validate selected project"));await until(()=>evaluate('document.querySelectorAll("#private-project-launcher article").length===1&&document.querySelector("#private-project-launcher").innerText.includes("Generated examples only")'),"manual generated fixture correctly labeled");
 await evaluate(button("Download privacy-reduced manifest"));const manifestPath=path.join(downloadDir,"quantai-private-project-manifest.json");await until(()=>fs.existsSync(manifestPath),"generated origin manifest");assert.equal(JSON.parse(fs.readFileSync(manifestPath,"utf8")).body.origin,"generated_demo");
 await evaluate(button("Clear / cancel"));await toggle(0);await toggle(1);await select(0,0,"gross");await select(0,1,"business_daily");await select(0,2,"local_computed");await select(1,0,"local_computed");await evaluate('document.querySelectorAll("#private-project-launcher fieldset")[1].querySelector("details summary").click()');await evaluate('Array.from(document.querySelectorAll("#private-project-launcher fieldset")[1].querySelectorAll("button")).find(b=>b.textContent==="Use example declarations only").click()');
 const distinct=path.join(profile,"generated-distinct-strategy.csv");fs.writeFileSync(distinct,"date,strategy_return,benchmark_return\n2024-01-02,0.01,0\n2024-01-03,-0.01,0.01\n");
 await choose("project-file-strategy",distinct);await choose("project-file-forecast",downloaded);await evaluate(button("Validate selected project"));await until(()=>evaluate('document.querySelector("#private-project-launcher [role=alert]")?.innerText.includes("Bundled generated files cannot be mixed")'),"mixed origin rejected");assert(await evaluate('document.querySelectorAll("#private-project-launcher article").length===0'));
 await evaluate(button("Clear / cancel"));await toggle(0);await select(0,0,"gross");await select(0,1,"business_daily");await select(0,2,"local_computed");await choose("project-file-strategy",distinct);await evaluate(button("Validate selected project"));await until(()=>evaluate('document.querySelectorAll("#private-project-launcher article").length===1&&document.querySelector("#private-project-launcher").innerText.includes("Local supplied files")'),"nonfixture local calculation");
 for(const width of [320,390,768,1280,1536]){await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width<768});assert(await evaluate("document.documentElement.scrollWidth<="+(width+2)+"&&window.innerWidth<="+(width+2)));}
 fs.renameSync(manifestPath,path.join(downloadDir,"previous-manifest.json"));await evaluate('(()=>{window.__originalDigest=crypto.subtle.digest.bind(crypto.subtle);crypto.subtle.digest=(...args)=>new Promise(resolve=>setTimeout(()=>resolve(window.__originalDigest(...args)),600));return true})()');await evaluate(button("Download privacy-reduced manifest"));await toggle(0);await pause(1000);assert(!fs.existsSync(manifestPath),"Stale export after changing intake");await evaluate('(()=>{crypto.subtle.digest=window.__originalDigest;delete window.__originalDigest;return true})()');await until(()=>evaluate('document.querySelectorAll("#private-project-launcher article").length===0'),"changed selection discards old results");
 await evaluate(button("Clear / cancel"));assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),storage);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("v67 real Chrome 320/390/768/1280/1536: generated file bytes/pin, no auto selection, example declarations, invalid readiness, family pin remedy, generated origin manifest, mixed rejection, distinct local input, zero HTTP/storage/overflow.");await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
