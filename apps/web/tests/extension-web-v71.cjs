// M1457-1464: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_BUYER_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("buyerReadinessReview"),fixture=load("buyerReadinessFixture"),desk=load("privateEvidenceDesk");
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex"),decode=x=>JSON.parse(new TextDecoder().decode(x));
function mutate(bytes,fun){const x=decode(bytes);fun(x);delete x.content_sha256;return enc(desk.deskCanonical({...x,content_sha256:hash(desk.deskCanonical(x))})+"\n");}
async function run(){
 const r=await v.reviewBuyerDemo(),actions=load("buyerReadinessActions"),before=await v.buyerSummaryReceipt(r,"generated_demo");
 const q=actions.readinessActions(r.rows);assert.equal(q.engineering.length,0);assert.equal(q.external.length,10);assert.equal(q.queue[0].criterion,"account_linkage");assert.equal(q.queue.at(-1).criterion,"sharing");
 const copy=structuredClone(r.rows);for(const k of ["paired_nav","valuation","stress"]){copy.find(x=>x.criterion===k).status="engineering_check_withheld";}
 const w=actions.readinessActions(copy);assert.deepEqual(w.engineering.map(x=>x.criterion),["paired_nav","valuation","stress"]);
 assert.equal(w.queue.length,13);assert.equal(w.queue[3].criterion,"account_linkage");assert.equal(w.external.length,10);
 for(const [index,delta,length,expected] of [[0,-1,10,0],[0,1,10,1],[9,1,10,9],[9,-1,10,8]])assert.equal(actions.nextReadinessIndex(index,delta,length),expected);
 for(const [index,delta,length] of [[-1,1,10],[10,-1,10],[0,0,10],[0,1,0],[0,1,1.2]])assert.throws(()=>actions.nextReadinessIndex(index,delta,length),/Invalid/);
 assert.equal(await v.buyerSummaryReceipt(r,"generated_demo"),before);assert(!JSON.stringify(q).includes(r.fileSha));
 assert(!Object.values(v.buyerSummary(r,"generated_demo").authorization).some(Boolean));
 console.log("Readiness action order, actual generated matrix, simulated withheld status projection, bounded navigation, unchanged summary and no clearance passed.");
}

async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-buyer-v71-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#private-buyer-readiness button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"buyer-readiness/"});
 await until(()=>evaluate('document.querySelector("#buyer-file")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);
 assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 const persistentBefore=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');
 await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 await evaluate('Array.from(document.querySelectorAll("#private-buyer-readiness button")).find(b=>b.textContent.includes("Review generated native example")).focus()');
 await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",windowsVirtualKeyCode:32,text:" "});await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
 await until(()=>evaluate('document.querySelectorAll("#private-buyer-readiness article").length===19'),"generated native review");
 assert(await evaluate('document.querySelector("#private-buyer-readiness").innerText.includes("Buyer readiness: not established")'));
 assert(await evaluate('document.querySelector("#private-buyer-readiness").innerText.includes("External distribution authorization")'));
 for(const width of [320,390,768,1280,1536]){
  await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width<768});await pause(180);
  assert(await evaluate("document.documentElement.scrollWidth<= "+(width+2)+" && window.innerWidth<= "+(width+2)));
 }
 assert(await evaluate('document.querySelector("#buyer-action").options.length===10'));
 assert(await evaluate('document.querySelector("#private-buyer-readiness").innerText.includes("Action 1 of 10")'));
 await evaluate('document.querySelector("#buyer-action").focus()');
 await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
 await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
 await until(()=>evaluate('document.querySelector("#buyer-action").value==="9"&&document.querySelector("#private-buyer-readiness").innerText.includes("Action 10 of 10")'),"keyboard action navigation");
 assert(await evaluate('Array.from(document.querySelectorAll("#private-buyer-readiness button")).find(b=>b.textContent.includes("Next criterion")).disabled'));
 await evaluate(button("Locate full evidence card"));await until(()=>evaluate('document.activeElement.id==="buyer-criterion-sharing"'),"focus full evidence card");
 await evaluate(button("Previous criterion"));await until(()=>evaluate('document.querySelector("#buyer-action").value==="8"'),"previous action");

 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
 const output=path.join(downloadDir,"quantai-buyer-readiness-private-summary.json");
 await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"redacted export");
 const first=fs.readFileSync(output,"utf8");assert.equal(first,await v.buyerSummaryReceipt(await v.reviewBuyerDemo(),"generated_demo"));fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"repeat export");assert.equal(fs.readFileSync(output,"utf8"),first);
 await evaluate('document.querySelector("#private-buyer-readiness details summary").click()');assert(await evaluate('document.querySelector("#private-buyer-readiness details").innerText.includes("'+fixture.BUYER_DEMO_PIN+'")'));
 await call("Emulation.setEmulatedMedia",{media:"print"});assert(await evaluate('getComputedStyle(document.querySelector("#private-buyer-readiness details")).display==="none"'));await call("Emulation.setEmulatedMedia",{media:"screen"});
 fs.renameSync(output,path.join(downloadDir,"second.json"));
 await evaluate('(()=>{const raw=crypto.subtle.digest.bind(crypto.subtle);crypto.subtle.digest=(...args)=>new Promise(resolve=>setTimeout(()=>raw(...args).then(resolve),450));return true;})()');
 await evaluate(button("Download redacted JSON"));
 await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(["{}"],"synthetic-replacement.json",{type:"application/json"}));document.querySelector("#buyer-file").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');
 await until(()=>evaluate('!document.querySelector("#buyer-action")'),"replacement invalidates review");
 await pause(850);assert(!fs.existsSync(output),"stale report export suppressed");

 await evaluate(button("Clear / cancel"));
 const bytes=fixture.demoBuyerBytes(),good=path.join(profile,"synthetic-readiness.json");fs.writeFileSync(good,bytes);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#buyer-file"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 async function choose(key){await evaluate('document.querySelector("#private-buyer-readiness select").focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key,code:key,windowsVirtualKeyCode:key==="End"?35:40});await call("Input.dispatchKeyEvent",{type:"keyUp",key,code:key,windowsVirtualKeyCode:key==="End"?35:40});}
 await choose("ArrowDown");await until(()=>evaluate('document.querySelector("#private-buyer-readiness input[maxlength]")!==null'),"supplied pin mode");
 async function enter(x){await evaluate('document.querySelector("#private-buyer-readiness input[maxlength]").focus()');await call("Input.insertText",{text:x});}
 await enter("0".repeat(64));await evaluate(button("Review native matrix"));await until(()=>evaluate('document.querySelector("#private-buyer-readiness [role=alert]")?.innerText.includes("does not match")'),"wrong pin");
 await evaluate('document.querySelector("#private-buyer-readiness input[maxlength]").select()');await enter(hash(bytes));await evaluate(button("Review native matrix"));await until(()=>evaluate('document.querySelectorAll("#private-buyer-readiness article").length===19'),"pin retry");
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('document.querySelectorAll("#private-buyer-readiness article").length===0'),"clear for drop");
 await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(new TextDecoder().decode(bytes))+'],"generated-drop.json",{type:"application/json"}));document.querySelector("#buyer-file").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');
 await choose("End");await evaluate(button("Review native matrix"));await until(()=>evaluate('document.querySelectorAll("#private-buyer-readiness article").length===19'),"local computed drop");
 assert(await evaluate('document.querySelector("#private-buyer-readiness").innerText.includes("File SHA-256 computed locally")'));
 await call("Emulation.setDeviceMetricsOverride",{width:1536,height:900,deviceScaleFactor:1,mobile:false});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('document.querySelectorAll("#private-buyer-readiness article").length===0'),"clear");
 assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),persistentBefore);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390px/1536px offline Chrome: keyboard synthetic matrix, 19 rows and next actions, private commitments, repeat redacted export, print omission, native file/drop supplied pin retry and computed mode, clear, zero HTTP/storage change passed.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
