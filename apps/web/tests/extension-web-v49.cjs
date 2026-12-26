// M1601-1608: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_START_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("startGuide"),catalog=load("routeCatalog");const core=process.env.QUANTAI_START_WEB_CORE||web;
function src(p){const own=path.join(web,"src",p);return fs.readFileSync(fs.existsSync(own)?own:path.join(core,"src",p),"utf8");}
function run(){assert.equal(v.START_TASKS.length,3);assert.equal(new Set(v.START_TASKS.map(x=>x.route)).size,3);for(const x of v.START_TASKS){assert.equal(v.startTask(x.id),x);assert(catalog.ROUTES.some(r=>r.href===x.route&&r.mode==="local_validation"));for(const k of ["question","input","declaration","result","limit","action"])assert(x[k].length>10);}
const ui=src("components/HomeWorkflow.tsx");assert(ui.includes('name="start-task"')&&ui.includes('aria-controls="start-task-details"')&&ui.includes('aria-live="polite"'));assert(ui.includes('href="/demo-tour/"')&&ui.includes('href="/project-launcher/"')&&ui.includes('href="/source-preflight/"')&&ui.includes('href="#backtest-workspace"'));assert(!/localStorage|sessionStorage|fetch\(/.test(ui));assert.equal((ui.match(/<Link /g)||[]).length,(ui.match(/prefetch=\{false\}/g)||[]).length);assert(src("app/page.tsx").includes('<HomeWorkflow />'));assert(src("app/page.tsx").includes('id="backtest-workspace"'));console.log("v49 task routes, input/declaration/output/boundary, semantic radios, no persistence/prefetch, and original workspace checks passed");}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-start-v49-"));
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
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base});
 await until(()=>evaluate('document.querySelector("#start-task-guide")&&document.querySelector("#backtest-workspace")'),"initial home");await pause(4500);
 assert(await evaluate('document.querySelectorAll("main h1").length===1&&document.querySelector("#workflow-start").innerText.includes("Validate local files")'));
 assert(await evaluate('document.querySelector("#start-task-details").innerText.includes("Turnover")'));
 const storage=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 const radio='document.querySelector("#start-task-guide input[value=returns]")';await evaluate(radio+".focus()");await call("Input.dispatchKeyEvent",{type:"keyDown",key:"ArrowRight",code:"ArrowRight",windowsVirtualKeyCode:39});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"ArrowRight",code:"ArrowRight",windowsVirtualKeyCode:39});await until(()=>evaluate('document.querySelector("#start-task-guide input[value=forecasts]").checked&&document.querySelector("#start-task-details").innerText.includes("Brier")'),"keyboard forecast task");
 await call("Input.dispatchKeyEvent",{type:"keyDown",key:"ArrowRight",code:"ArrowRight",windowsVirtualKeyCode:39});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"ArrowRight",code:"ArrowRight",windowsVirtualKeyCode:39});await until(()=>evaluate('document.querySelector("#start-task-guide input[value=fills]").checked&&document.querySelector("#start-task-details").innerText.includes("opening and closing")'),"keyboard fill task");
 assert(await evaluate('document.querySelector("#start-task-details a").getAttribute("href")==="/quantai/app/ledger/"'));
 await evaluate('document.querySelector("#workflow-start details summary").focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",windowsVirtualKeyCode:32,text:" "});await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});await until(()=>evaluate('document.querySelector("#workflow-start details").open'),"keyboard buyer path");
 for(const width of [390,1280,1536]){await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width===390});assert(await evaluate("document.documentElement.scrollWidth<="+(width+2)+"&&window.innerWidth<="+(width+2)));}
 assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),storage);assert.equal(requests.length,0,JSON.stringify(requests));
 watchNetwork=false;await call("Network.emulateNetworkConditions",{offline:false,latency:0,downloadThroughput:-1,uploadThroughput:-1});
 for(const [id,target,heading] of [["returns","validate","Validate Your Strategy"],["forecasts","forecast","Validate"],["fills","ledger","Executed Fill Ledger"]]){
  await call("Page.navigate",{url:origin+base});await until(()=>evaluate('!!document.querySelector("#start-task-guide")'),"home reload");await pause(1000);
  await evaluate('document.querySelector("#start-task-guide input[value='+id+']").click()');await until(()=>evaluate('document.querySelector("#start-task-details a").getAttribute("href")==="/quantai/app/'+target+'/"'),"task link");
  await evaluate('document.querySelector("#start-task-details a").click()');await until(()=>evaluate('location.pathname.replace(/\\/$/,"").endsWith("/'+target+'")&&document.querySelector("main h1")?.innerText.toLowerCase().includes('+JSON.stringify(heading.toLowerCase())+')'),"actual task page "+id);
 }
 await call("Page.navigate",{url:origin+base});await until(()=>evaluate('!!document.querySelector("#workflow-start")'),"home final");await pause(1000);await evaluate('document.querySelector("#workflow-start a[href=\\\"#backtest-workspace\\\"]").click()');await until(()=>evaluate('location.hash==="#backtest-workspace"&&document.querySelector("main h1")?.innerText.includes("Backtest Lab")'),"backtest jump");
 console.log("390/1280/1536 actual Chrome: keyboard task changes, buyer disclosure, no HTTP/storage offline, all three task links reach destination, Backtest Lab jump and no overflow.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
Promise.resolve().then(run).then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
