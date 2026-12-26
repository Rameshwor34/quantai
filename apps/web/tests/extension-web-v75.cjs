// M1377-1384: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_TOUR_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("guidedRehearsal"),s=load("externalStrategyValidation"),f=load("externalForecastValidation"),p=load("privatePortfolioIntake"),stress=load("privatePortfolioStress"),review=load("privateStressReview"),paper=load("paperReceipt"),ledger=load("privateExecutedFills");
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex"),base64=x=>Buffer.from(x).toString("base64");
async function run(){
 assert.equal(v.tourSummary([]).status,"rehearsal_incomplete");
 let rows=[];
 for(const step of v.TOUR_STEPS){rows=await v.advanceTour(rows);assert.equal(rows.at(-1).id,step.id);assert.equal(v.tourSummary(rows).remaining_steps.length,10-rows.length);}
 assert.equal(rows.length,10);const body=v.tourSummary(rows),text=await v.tourReceipt(rows),frame=JSON.parse(text);
 assert.equal(body.status,"synthetic_rehearsal_complete");assert.deepEqual(rows.map(x=>x.count),[6,33,1,3,3,3,4,18,3,3]);assert(!Object.values(body.authorization).some(Boolean));
 assert.equal(frame.content_sha256,hash(JSON.stringify(frame.body)));assert.equal(text,await v.tourReceipt(rows));
 assert.equal(v.tourSummary(rows.slice(0,5)).status,"rehearsal_incomplete");assert.equal(v.tourSummary(rows.slice(0,5)).remaining_steps.length,5);
 for(const x of ["USD","SYN-EU","2026-","2024-","numerator","nav_base_minor","total_return","brier","sha256_of_supplied_bytes",p.PORTFOLIO_DEMO_PIN,paper.PAPER_PIN,f.DEMO_FORECAST_PIN])assert(!text.includes(x),x);
 const hostile=[[rows[1]],rows.slice().reverse(),[...rows,rows[0]],[{...rows[0],count:1}],[{...rows[0],outcome:"customer_pilot_validated"}],[{...rows[0],evidence_mode:"source_rights_verified"}],[{...rows[0],private_data:"sensitive"}]];
 for(const x of hostile){assert.throws(()=>v.tourSummary(x));await assert.rejects(v.advanceTour(x));}
 await assert.rejects(v.advanceTour(rows));await assert.rejects(v.runTourStep("fake"));
 if(process.argv.includes("--parity")){const pair=await review.demoNativePair();console.log(JSON.stringify({rows,fixtures:{strategy:base64(enc(s.DEMO_CSV)),forecast:base64(f.demoForecastBytes()),declaration:f.DEMO_FORECAST_DECLARATION,portfolio:base64(p.demoPortfolioBytes()),scenario:base64(stress.demoStressBytes().scenario),portfolioReceipt:base64(pair.portfolio),stressReceipt:base64(pair.stress),paper:base64(paper.demoPaperBytes()),ledger:base64(ledger.demoFillBytes())}}));return;}
 console.log("10 executed synthetic steps, three negative controls, 9 hostile progression controls, incomplete/complete and deterministic redacted export passed.");
}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-tour-v75-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#guided-rehearsal button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"demo-tour/"});
 await until(()=>evaluate('document.querySelector("#tour-progress")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);
 assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 const persistentBefore=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');
 await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 assert.equal(await evaluate('document.querySelector("#tour-progress").value'),0);
 await evaluate('Array.from(document.querySelectorAll("#guided-rehearsal button")).find(b=>b.textContent.includes("Run next step")).focus()');
 await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",windowsVirtualKeyCode:32,text:" "});await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
 await until(()=>evaluate('document.querySelector("#tour-progress").value===1'),"one actual local step");
 assert(await evaluate('document.querySelector("#guided-rehearsal").innerText.includes("rehearsal incomplete")'));
 await evaluate(button("Run remaining steps"));await until(()=>evaluate('document.querySelector("#tour-progress").value===10'),"remaining synthetic steps");
 assert(await evaluate('document.querySelector("#guided-rehearsal").innerText.includes("synthetic rehearsal complete")'));
 assert(await evaluate('document.querySelector("#guided-rehearsal").innerText.includes("expected rejection and withheld states")'));
 assert(await evaluate('Array.from(document.querySelectorAll("#guided-rehearsal a")).every(a=>a.getAttribute("href").startsWith("/quantai/app/"))'));
 for(const width of [320,390,768,1280,1536]){
  await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width<768});await pause(180);assert(await evaluate("document.documentElement.scrollWidth<= "+(width+2)+" && window.innerWidth<= "+(width+2)));
 }

 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
 const output=path.join(downloadDir,"quantai-guided-synthetic-rehearsal.json");
 await evaluate(button("Download redacted rehearsal JSON"));await until(()=>fs.existsSync(output),"redacted export");
 let rows=[];for(let i=0;i<10;i++)rows=await v.advanceTour(rows);const first=fs.readFileSync(output,"utf8");assert.equal(first,await v.tourReceipt(rows));fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download redacted rehearsal JSON"));await until(()=>fs.existsSync(output),"repeat export");assert.equal(fs.readFileSync(output,"utf8"),first);
 await call("Emulation.setEmulatedMedia",{media:"print"});assert(await evaluate('getComputedStyle(document.querySelector("#guided-rehearsal a")).display==="none"'));await call("Emulation.setEmulatedMedia",{media:"screen"});
 await call("Emulation.setDeviceMetricsOverride",{width:1536,height:900,deviceScaleFactor:1,mobile:false});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 await evaluate('(()=>{const original=crypto.subtle.digest.bind(crypto.subtle);window.__tourTestDigest=original;crypto.subtle.digest=(...args)=>new Promise((_,reject)=>setTimeout(()=>reject(Error("synthetic test digest failure")),600));return true;})()');
 await evaluate(button("Download redacted rehearsal JSON"));
 await evaluate(button("Clear / cancel rehearsal"));await until(()=>evaluate('document.querySelector("#tour-progress").value===0'),"clear while export pending");
 await pause(900);assert(await evaluate('!document.querySelector("#guided-rehearsal [role=alert]")'),"obsolete export error polluted cleared rehearsal");
 await evaluate('(()=>{crypto.subtle.digest=window.__tourTestDigest;delete window.__tourTestDigest;return true;})()');

 fs.renameSync(output,path.join(downloadDir,"second.json"));
 await evaluate(button("Run next step"));await until(()=>evaluate('document.querySelector("#tour-progress").value===1'),"restart after cancelled error");
 await evaluate('(()=>{const original=crypto.subtle.digest.bind(crypto.subtle);window.__tourTestDigest=original;crypto.subtle.digest=(...args)=>new Promise(resolve=>setTimeout(()=>original(...args).then(resolve),500));return true;})()');
 await evaluate(button("Download redacted rehearsal JSON"));
 await until(()=>evaluate('Array.from(document.querySelectorAll("#guided-rehearsal button")).find(b=>b.textContent.includes("Download redacted rehearsal JSON")).disabled'),"single export pending");
 await evaluate(button("Run next step"));await until(()=>evaluate('document.querySelector("#tour-progress").value===2'),"another step cancels old report");
 await pause(800);assert(!fs.existsSync(output),"obsolete incomplete export downloaded after advancement");
 await evaluate('(()=>{crypto.subtle.digest=window.__tourTestDigest;delete window.__tourTestDigest;return true;})()');
 await evaluate('window.dispatchEvent(new PageTransitionEvent("pagehide",{persisted:true}));window.dispatchEvent(new PageTransitionEvent("pageshow",{persisted:true}));true');
 await until(()=>evaluate('document.querySelector("#tour-progress").value===0'),"persisted history event resets generated rehearsal");

 await evaluate(button("Clear / cancel rehearsal"));await until(()=>evaluate('document.querySelector("#tour-progress").value===0'),"clear rehearsal");
 await evaluate(button("Run remaining steps"));await evaluate(button("Clear / cancel rehearsal"));await pause(700);assert.equal(await evaluate('document.querySelector("#tour-progress").value'),0);
 assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),persistentBefore);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390px/1536px offline Chrome: keyboard next, incomplete/complete, actual sequence, base-path route cards, deterministic repeat export, print, clear/cancel race, zero HTTP/storage change passed.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
