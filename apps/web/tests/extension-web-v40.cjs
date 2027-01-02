// M1481-1488: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_NAV_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("routeCatalog");
async function run(){
 const root=process.env.QUANTAI_NAV_SOURCE||web;
 const app=path.join(root,"src","app"),routes=["/",...fs.readdirSync(app,{withFileTypes:true}).filter(x=>x.isDirectory()&&fs.existsSync(path.join(app,x.name,"page.tsx"))).map(x=>"/"+x.name+"/")].sort();
 assert.deepEqual(v.ROUTES.map(r=>r.href).sort(),routes);assert.equal(new Set(v.ROUTES.map(r=>r.href)).size,routes.length);
 assert.equal(v.GROUPS.length,6);assert(v.GROUPS.every(g=>v.ROUTES.some(r=>r.group===g)));
 assert(v.ROUTES.every(r=>r.label&&r.detail&&v.MODE_LABEL[r.mode]));
 for(const r of v.ROUTES){assert.equal(v.currentRoute(r.href).href,r.href);assert.equal(v.currentRoute(r.href.slice(0,-1)).href,r.href);assert(v.searchRoutes(r.label).some(x=>x.href===r.href));}
 assert.deepEqual(v.searchRoutes("unknown unmatched qzzy"),[]);assert.equal(v.searchRoutes("  ",null).length,routes.length);
 assert(v.searchRoutes("Forecast calibration","Risk").some(r=>r.href==="/forecast/"));assert(v.searchRoutes("", "Paper").every(x=>x.group==="Paper"));
 assert.equal(v.currentRoute("/missing"),undefined);assert.equal(v.BUYER_PATH.length,3);assert(v.BUYER_PATH.every(r=>v.ROUTES.some(x=>x.href===r.route)));
 assert.equal(v.ROUTES.filter(r=>r.mode==="historical_evidence").map(r=>r.href).join(),"/evidence/");
 console.log(routes.length+" existing routes, six categories, exact coverage, evidence scopes, global task search and three-step buyer route path passed.");
}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-nav-v40-"));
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
 await desktop(1280);await call("Page.navigate",{url:origin+base+"buyer-readiness/"});
 await until(()=>evaluate('document.querySelector("header [aria-current=page]")?.textContent==="Buyer Readiness Review"'),"initial buyer route");await pause(1000);
 assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));assert(await evaluate(visible('nav[aria-label="Tool categories"] button')+'.length===6'));
 const storageBefore=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');
 await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 await evaluate('document.querySelector("nav[aria-label=\\"Tool categories\\"] button[data-current-group=true]").focus()');
 await press(" ","Space",32," ");await until(()=>evaluate('document.querySelector("#mobile-navigation").hidden===false&&document.activeElement.id==="tool-search"'),"desktop active group disclosure");
 assert.equal((await links()).length,v.searchRoutes("","Evaluation").length);
 await press("Tab","Tab",9);assert(await evaluate('document.querySelector("#mobile-navigation").contains(document.activeElement)'));
 await press("Escape","Escape",27);assert(await evaluate('document.querySelector("#mobile-navigation").hidden&&document.activeElement.getAttribute("data-current-group")==="true"'));
 await evaluate('Array.from(document.querySelectorAll("header button")).find(x=>x.getAttribute("data-directory-trigger")==="desktop").focus()');await press(" ","Space",32," ");
 await until(()=>evaluate('document.activeElement.id==="tool-search"'),"find tool focus");
 await call("Input.insertText",{text:"forecast calibration"});await until(()=>evaluate('document.querySelectorAll("#mobile-navigation a").length===1'),"task search");
 assert.equal((await links())[0],"/quantai/app/forecast/");
 await evaluate('document.querySelector("#tool-search").select()');await call("Input.insertText",{text:"no matched qzzy"});await until(()=>evaluate('document.querySelector("#mobile-navigation").innerText.includes("No matching tool")'),"no matches");
 await evaluate('Array.from(document.querySelectorAll("#mobile-navigation button")).find(x=>x.textContent==="All tools").click()');
 await until(()=>evaluate('document.querySelectorAll("#mobile-navigation a").length==='+v.ROUTES.length),"all routes");
 assert.deepEqual((await links()).sort(),v.ROUTES.map(r=>base.slice(0,-1)+r.href).sort());
 assert(await evaluate('document.querySelector("#mobile-navigation a[aria-current=page]")?.textContent.includes("Buyer Readiness Review")'));
 await desktop(1536);assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 await press("Escape","Escape",27);
 await mobile();assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 await evaluate('document.querySelector("button[data-directory-trigger=\\"mobile\\"]").focus()');await press(" ","Space",32," ");
 await until(()=>evaluate('document.querySelector("#mobile-navigation").hidden===false'),"mobile browse all");
 assert.equal((await links()).length,v.ROUTES.length);
 assert(await evaluate('document.querySelector("#mobile-navigation").scrollHeight>document.querySelector("#mobile-navigation").clientHeight'));
 await press("Tab","Tab",9);assert(await evaluate('document.querySelector("#mobile-navigation").contains(document.activeElement)'));
 await press("Escape","Escape",27);assert(await evaluate('document.querySelector("#mobile-navigation").hidden&&document.activeElement.getAttribute("data-directory-trigger")==="mobile"'));
 assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),storageBefore);
 assert.equal(requests.length,0,JSON.stringify(requests));
 watchNetwork=false;await call("Network.emulateNetworkConditions",{offline:false,latency:0,downloadThroughput:-1,uploadThroughput:-1});
 await press(" ","Space",32," ");await evaluate('Array.from(document.querySelectorAll("#mobile-navigation a")).find(a=>a.href.endsWith("/demo-tour/")).click()');
 await until(()=>evaluate('(location.pathname.endsWith("/demo-tour/")||location.pathname.endsWith("/demo-tour"))&&(document.activeElement.id==="content"||!!document.activeElement.closest("main"))'),"route focus restoration").catch(async err=>{console.error(await evaluate('({location:location.pathname,active:document.activeElement.tagName,id:document.activeElement.id,text:document.activeElement.textContent?.slice(0,80),storage:sessionStorage.getItem("quantai-focus-content"),open:document.querySelector("#mobile-navigation").hidden})'));throw err;});
 await until(()=>evaluate('document.querySelector("header [aria-current=page]").textContent==="Guided Rehearsal"'),"updated current route");
 await call("Page.navigate",{url:origin+base+"risk/"});await until(()=>evaluate('Array.from(document.querySelectorAll("#missing-tail-witness summary")).some(x=>x.textContent.includes("Exact loss interval table"))'),"missing-tail loaded");
 assert.equal(await evaluate('document.querySelectorAll("details:not([open]) tbody tr").length'),0);
 await evaluate('Array.from(document.querySelectorAll("#missing-tail-witness summary")).find(x=>x.textContent.includes("Exact loss interval table")).focus()');await press(" ","Space",32," ");
 await until(()=>evaluate('document.activeElement.closest("details").querySelectorAll("tbody tr").length===100'),"lazy interval first page");
 await evaluate('Array.from(document.querySelectorAll("#missing-tail-witness details[open] button")).find(x=>x.textContent.includes("Next rows")).click()');await until(()=>evaluate('document.querySelector("#missing-tail-witness details[open] tbody").querySelectorAll("tr").length===20'),"20 remaining exact rows");
 await evaluate('document.querySelector("#missing-tail-witness details[open] summary").focus()');await press(" ","Space",32," ");await until(()=>evaluate('document.querySelectorAll("details:not([open]) tbody tr").length===0'),"collapsed rows unmounted");
 await call("Page.navigate",{url:origin+base});await until(()=>evaluate('document.querySelector("#workflow-start")&&document.querySelector("main h1")'),"real landing");
 assert.equal(await evaluate('document.querySelectorAll("main h1").length'),1);
 assert(await evaluate('document.querySelector("#workflow-start").innerText.toLowerCase().includes("suggested prospective design-partner path")&&!!document.querySelector("#backtest-workspace")'));
 assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 for(const width of [1280,1536]){await desktop(width);assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));}
 assert(await evaluate('Array.from(document.querySelectorAll("#workflow-start a")).filter(a=>a.getAttribute("href").startsWith("/")).every(a=>a.getAttribute("href").startsWith("/quantai/app/"))'));
 console.log("1280/1536/390 actual Chrome: six categories, all route links, keyboard disclosure/Tab/Escape/focus, private offline search and no HTTP/storage writes, route transition/content focus, landing workflow, lazy interval table 100+20 and collapse, and no horizontal overflow passed.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
