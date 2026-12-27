// M1601-1608: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_SCORE_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("buyerScorecardReview"),canon=load("privateEvidenceDesk").deskCanonical;
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex");
async function run(){if(process.argv.includes("--file")){const b=fs.readFileSync(process.argv[process.argv.indexOf("--file")+1]);process.stdout.write(JSON.stringify(await v.reviewScore(b,hash(b))));return;}const raw=enc(v.SCORE_DEMO);assert.equal(hash(raw),v.SCORE_PIN);const r=await v.reviewScore(raw,v.SCORE_PIN);assert.equal(r.mode,"generated_exercise");assert.equal(r.rows.forecast.timing,"not_proven_missing_elapsed");assert.equal(r.rows.strategy.technical,"native_criteria_met");const x=await v.scoreExport(r,"generated_demo");assert.equal(x,await v.scoreExport(r,"generated_demo"));assert(!x.includes(v.SCORE_PIN));assert(!x.includes("protocol_sha256"));assert(!x.includes("observer_manifest_sha256"));for(const f of [o=>o.actual_buyer_acceptance="accepted",o=>o.authorization.customer_adoption=true,o=>o.privacy_rights_status="not_proven",o=>o.task_results.ledger.time_status="observer_declared_within_budget",o=>o.task_results.forecast.checks.minimum_joint_labels=false,o=>o.task_results.strategy.local_pilot_task_acceptance="accepted",o=>o.task_results.ledger.checks=null,o=>o.task_results.ledger.label="private identifier",o=>o.html_sha256="0".repeat(64),o=>o.limitations.pop()]){const o=JSON.parse(v.SCORE_DEMO);f(o);delete o.content_sha256;const b=enc(canon({...o,content_sha256:hash(canon(o))})+"\n");await assert.rejects(v.reviewScore(b,hash(b)));}
await assert.rejects(v.reviewScore(raw,"0".repeat(64)));for(const b of [new Uint8Array(0),new Uint8Array(v.SCORE_MAX+1),enc(v.SCORE_DEMO.trim()),enc(v.SCORE_DEMO.replace('"schema":','"schema":null,"schema":'))])await assert.rejects(v.reviewScore(b,hash(b)));
if(process.argv.includes("--parity")){process.stdout.write(JSON.stringify(r));return;}console.log("v46 native generated and 15 hostile controls passed");}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-score-v77-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#buyer-scorecard button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"buyer-scorecard/"});
 await until(()=>evaluate('document.querySelector("#score-file")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);
 const storage=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 const bytes=enc(v.SCORE_DEMO),good=path.join(profile,"local-score.json");fs.writeFileSync(good,bytes);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#score-file"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 async function enter(x){await evaluate('document.querySelector("#buyer-scorecard input[maxlength]").focus()');await call("Input.insertText",{text:x});}
 await enter("0".repeat(64));await evaluate(button("Review native scorecard"));await until(()=>evaluate('document.querySelector("#buyer-scorecard [role=alert]")?.innerText.includes("does not match")'),"wrong pin reject");
 await evaluate('document.querySelector("#buyer-scorecard input[maxlength]").select()');await enter(hash(bytes));await evaluate(button("Review native scorecard"));await until(()=>evaluate('document.querySelectorAll("#buyer-scorecard article").length===3'),"native review");
 assert(await evaluate('document.querySelector("#buyer-scorecard").innerText.includes("not proven missing elapsed")'));
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});const output=path.join(downloadDir,"quantai-pilot-scorecard-redacted.json");
 await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"redacted export");const first=fs.readFileSync(output,"utf8");assert.equal(first,await v.scoreExport(await v.reviewScore(bytes,hash(bytes)),"local_receipt"));fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"repeat export");assert.equal(fs.readFileSync(output,"utf8"),first);
 for(const width of [320,390,768,1280,1536]){await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width<768});assert(await evaluate("document.documentElement.scrollWidth<="+(width+2)+"&&window.innerWidth<="+(width+2)));}
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('!document.querySelector("#buyer-scorecard article")'),"clear");
 await evaluate('Array.from(document.querySelectorAll("#buyer-scorecard button")).find(x=>x.textContent.includes("Review generated example")).focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",windowsVirtualKeyCode:32,text:" "});await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});await until(()=>evaluate('document.querySelectorAll("#buyer-scorecard article").length===3'),"keyboard generated review");
 await evaluate(button("Clear / cancel"));await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(v.SCORE_DEMO)+'],"local-score-drop.json",{type:"application/json"}));document.querySelector("#score-file").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');await enter(hash(bytes));await evaluate(button("Review native scorecard"));await until(()=>evaluate('document.querySelectorAll("#buyer-scorecard article").length===3'),"drop review");
 const gateBytes=fs.readFileSync(path.join(__dirname,"fixtures","buyer-scorecard-gates.synthetic.json"));
 const conditional=path.join(profile,"synthetic-gate-scorecard.json");fs.writeFileSync(conditional,gateBytes);
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('!document.querySelector("#buyer-scorecard article")'),"clear generated for gate fixture");
 const doc2=await call("DOM.getDocument"),input2=(await call("DOM.querySelector",{nodeId:doc2.root.nodeId,selector:"#score-file"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input2,files:[conditional]});
 await enter(hash(gateBytes));await evaluate(button("Review native scorecard"));await until(()=>evaluate('document.querySelectorAll("#buyer-scorecard article").length===3'),"generated conditional gate fixture");
 assert(await evaluate('(()=>{const status=Array.from(document.querySelectorAll("#buyer-scorecard article p")).filter(p=>p.textContent.startsWith("Technical:"));const failed=status.find(p=>p.textContent.includes("native criteria not met")),passed=status.find(p=>p.textContent.includes("native criteria met"));return failed&&passed&&getComputedStyle(failed).color!==getComputedStyle(passed).color})()'),"failed technical gate uses the same success treatment as met gate");

 assert.equal(hash(gateBytes),"6d41fc0f921832cb9752e4609c8a3cf898c9496e5734039b454cc6d1aba05194");
 const gateReview=await v.reviewScore(gateBytes,hash(gateBytes));
 assert.equal(gateReview.mode,"generated_exercise");assert.equal(gateReview.rows.strategy.technical,"native_criteria_not_met");assert.equal(gateReview.rows.forecast.checks,null);assert.equal(gateReview.rows.ledger.timing,"synthetic_assigned_over_budget_not_human");
 assert(await evaluate('document.querySelector("#buyer-scorecard").innerText.includes("Imported generated exercise")'));
 assert(await evaluate('document.querySelector("[data-gate-state=\\"withheld\\"]").textContent.includes("withheld; not assessed")'));
 assert(await evaluate('document.querySelector("[data-timing-state=\\"over-budget\\"]").textContent.includes("synthetic assigned over budget not human")'));
 assert(await evaluate('document.querySelector("#buyer-scorecard").innerText.includes("Assigned synthetic time exceeds the declared budget")'));
 assert(await evaluate('Array.from(document.querySelectorAll("#buyer-scorecard article")).every(a=>document.getElementById(a.getAttribute("aria-labelledby")))'));
 await call("Emulation.setEmulatedMedia",{media:"print"});
 assert(await evaluate('document.querySelector("#buyer-scorecard").innerText.includes("criteria not met")&&document.querySelector("#buyer-scorecard").innerText.includes("withheld; not assessed")'));
 await call("Emulation.setEmulatedMedia",{media:"screen"});

 await evaluate(button("Clear / cancel"));assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),storage);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390/1280/1536 offline Chrome: file pin retry, keyboard-generated review, drop, deterministic export, clear, zero HTTP/storage/overflow.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
