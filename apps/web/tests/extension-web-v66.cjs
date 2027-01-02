// M1481-1488: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_DIRECTORY_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("routeCatalog"),d=load("directoryNavigation");
async function run(){
 assert.equal(d.directoryResults("",null,null).length,v.ROUTES.length);
 for(const r of v.ROUTES){assert(d.directoryResults(r.label,r.group,r.mode).some(x=>x.href===r.href));}
 for(const g of v.GROUPS)for(const m of d.DIRECTORY_MODES){const a=d.directoryResults("",g,m);assert.deepEqual(a,v.ROUTES.filter(r=>r.group===g&&r.mode===m));}
 assert.deepEqual(d.directoryResults("forecast calibration","Risk",null),[]);assert(d.directoryResults("forecast calibration",null,"local_validation").some(x=>x.href==="/forecast/"));
 for(const args of [["x".repeat(121),null,null],["x\ny",null,null],["a b c d e f g h i",null,null],["", "invalid",null],["",null,"invalid"],["<script>alert(1)</script>",null,null]])assert.deepEqual(d.directoryResults(...args),[]);
 for(const [k,i,n,expected] of [["ArrowDown",-1,3,0],["ArrowUp",-1,3,2],["ArrowDown",2,3,0],["ArrowUp",0,3,2],["Home",1,3,0],["End",0,3,2],["Home",-1,3,null],["ArrowDown",0,0,null],["ArrowDown",4,3,null],["ArrowDown",0,9999,null],["Enter",1,3,null]])assert.equal(d.directoryFocusIndex(k,i,n),expected);
 assert(d.localWorkspaceMode("local_review"));assert(d.localWorkspaceMode("local_validation"));for(const m of ["historical_evidence","stored_snapshot","reference_method","synthetic_replay",undefined])assert(!d.localWorkspaceMode(m));
 console.log("v66 exact route filter intersections, hostile input bounds, keyboard focus model and local-mode boundary passed");
}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-directory-v66-"));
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
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 const desktop=async(width)=>call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:false});
 const mobile=async()=>call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 const press=async(key,code,vk,text)=>{await call("Input.dispatchKeyEvent",{type:"keyDown",key,code,windowsVirtualKeyCode:vk,text});await call("Input.dispatchKeyEvent",{type:"keyUp",key,code,windowsVirtualKeyCode:vk});};
 const visible=sel=>"Array.from(document.querySelectorAll("+JSON.stringify(sel)+")).filter(x=>x.getClientRects().length>0)";
 const links=()=>evaluate('Array.from(document.querySelectorAll("#mobile-navigation a")).map(a=>a.getAttribute("href"))');
 await desktop(1280);await call("Page.navigate",{url:origin+base+"validate/"});await until(()=>evaluate('document.querySelector("#strategy-csv")&&document.querySelector("aside[aria-label=\\"Private local workspace controls\\"]")'),"local validation");await pause(1200);
 const storage=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 const button=(label)=>"Array.from(document.querySelectorAll('button')).find(b=>b.textContent.trim()==="+JSON.stringify(label)+").click()";
 const select=(label,value)=>evaluate('(()=>{const e=Array.from(document.querySelectorAll("select")).find(x=>x.getAttribute("aria-label")==='+JSON.stringify(label)+');e.value='+JSON.stringify(value)+';e.dispatchEvent(new Event("change",{bubbles:true}));return true;})()');
 await evaluate('document.querySelector("button[data-directory-trigger=\\"desktop\\"]").focus()');await press(" ","Space",32," ");await until(()=>evaluate('document.activeElement.id==="tool-search"'),"directory focus");
 await select("Tool category filter","Validation");await select("Evidence mode filter","local_validation");await until(()=>evaluate('document.querySelectorAll("#mobile-navigation a").length==='+d.directoryResults("","Validation","local_validation").length),"filter intersection");assert.deepEqual((await links()).sort(),d.directoryResults("","Validation","local_validation").map(r=>base.slice(0,-1)+r.href).sort());
 await evaluate('document.querySelector("#tool-search").focus()');await call("Input.insertText",{text:"forecast"});await until(()=>evaluate('document.querySelectorAll("#mobile-navigation a").length>0'),"query intersection");
 await press("ArrowDown","ArrowDown",40);assert(await evaluate('document.activeElement.matches("#mobile-navigation a[data-directory-link]")'));await press("End","End",35);assert(await evaluate('document.activeElement===Array.from(document.querySelectorAll("#mobile-navigation a")).at(-1)'));await press("ArrowDown","ArrowDown",40);assert(await evaluate('document.activeElement===document.querySelector("#mobile-navigation a")'));await press("Escape","Escape",27);assert(await evaluate('document.querySelector("#mobile-navigation").hidden&&document.activeElement.getAttribute("data-directory-trigger")==="desktop"'));
 await mobile();await evaluate('document.querySelector("button[data-directory-trigger=\\"mobile\\"]").focus()');await press(" ","Space",32," ");await until(()=>evaluate('!document.querySelector("#mobile-navigation").hidden'),"mobile browse");
 await select("Tool category filter","Research");await select("Evidence mode filter","local_review");await until(()=>evaluate('document.querySelectorAll("#mobile-navigation a").length==='+d.directoryResults("","Research","local_review").length),"mobile filter");assert(await evaluate('document.querySelector("button[data-directory-trigger=\\"mobile\\"]").getAttribute("aria-expanded")==="true"'));
 for(const width of [320,390,768]){await call("Emulation.setDeviceMetricsOverride",{width,height:844,deviceScaleFactor:1,mobile:true});assert(await evaluate("document.documentElement.scrollWidth<="+(width+2)+"&&window.innerWidth<="+(width+2)));}
 await desktop(1536);await until(()=>evaluate('document.querySelector("#mobile-navigation").hidden&&document.activeElement.getAttribute("data-directory-trigger")==="desktop"'),"responsive trigger recovery");assert(await evaluate('document.documentElement.scrollWidth<=1538&&window.innerWidth<=1538'));
 await evaluate('document.querySelector("button[data-directory-trigger=\\"desktop\\"]").focus()');await press(" ","Space",32," ");await until(()=>evaluate('document.activeElement.id==="tool-search"'),"query reset");await call("Input.insertText",{text:"<script>alert(1)</script>"});await until(()=>evaluate('document.querySelector("#mobile-navigation").innerText.includes("No matching tool")'),"literal hostile query");await evaluate(button("All tools"));await until(()=>evaluate('document.querySelectorAll("#mobile-navigation a").length==='+v.ROUTES.length),"all tools reset");await press("Escape","Escape",27);
 await select("Reported strategy basis","gross");await select("Observation calendar","business_daily");
 const fixture=path.join(profile,"generated-strategy.csv");fs.writeFileSync(fixture,"date,strategy_return,benchmark_return\n2024-01-02,0.01,0.00\n2024-01-03,-0.01,0.01\n");async function choose(){const doc=await call("DOM.getDocument"),nodeId=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#strategy-csv"})).nodeId;await call("DOM.setFileInputFiles",{nodeId,files:[fixture]});await until(()=>evaluate('!!document.querySelector("#validation-report")'),"generated file report");}
 await choose();await evaluate(button("Reset local workspace"));await until(()=>evaluate('!document.querySelector("#validation-report")&&document.querySelector("#strategy-csv").value===""&&document.querySelector("#strategy-csv").disabled'),"reset remount report and declaration");assert(await evaluate('document.activeElement.textContent==="Reset local workspace"'));
 await evaluate(button("Try synthetic demo"));await until(()=>evaluate('!!document.querySelector("#validation-report")'),"generated demo");await evaluate('window.dispatchEvent(new PageTransitionEvent("pageshow",{persisted:true}))');await until(()=>evaluate('!document.querySelector("#validation-report")&&document.querySelector("aside").innerText.includes("history restore")'),"persisted history event resets workspace");
 assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),storage);assert.equal(requests.length,0,JSON.stringify(requests));
 watchNetwork=false;await call("Network.emulateNetworkConditions",{offline:false,latency:0,downloadThroughput:-1,uploadThroughput:-1});
 await evaluate(button("Try synthetic demo"));await until(()=>evaluate('!!document.querySelector("#validation-report")'),"demo before route");
 await evaluate('document.querySelector("button[data-directory-trigger=\\"desktop\\"]").focus()');await press(" ","Space",32," ");await until(()=>evaluate('document.activeElement.id==="tool-search"'),"find before route");await evaluate('Array.from(document.querySelectorAll("#mobile-navigation a")).find(a=>a.href.endsWith("/forecast/")).click()');
 await until(()=>evaluate('(location.pathname.endsWith("/forecast/")||location.pathname.endsWith("/forecast"))&&!!document.querySelector("#forecast-csv")&&(document.activeElement.id==="content"||!!document.activeElement.closest("main"))'),"route focus after deliberate link").catch(async err=>{console.error(await evaluate('({location:location.pathname,active:document.activeElement.tagName,id:document.activeElement.id,text:document.activeElement.textContent?.slice(0,80),storage:sessionStorage.getItem("quantai-focus-content"),open:document.querySelector("#mobile-navigation").hidden})'));throw err;});
 await evaluate("history.back()");await until(()=>evaluate('(location.pathname.endsWith("/validate/")||location.pathname.endsWith("/validate"))&&document.querySelector("#strategy-csv")&&!document.querySelector("#validation-report")&&document.querySelector("#strategy-csv").value===""'),"real browser history back no stale report");assert(await evaluate('!sessionStorage.getItem("quantai-focus-content")'));
 console.log("v66 actual Chrome widths 320/390/768/1280/1536: filters, keyboard links/wrap/Escape, responsive focus, literal hostile query, synthetic file reset, persisted event reset, real Back and offline zero HTTP/storage/overflow");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
