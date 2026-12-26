// M1409-1416: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_PAPER_RISK_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("paperRiskReview"),desk=load("privateEvidenceDesk");
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex"),decode=x=>JSON.parse(new TextDecoder().decode(x));
function mutate(bytes,fun){const x=decode(bytes);fun(x);delete x.receipt_sha256;return enc(desk.deskCanonical({...x,receipt_sha256:hash(desk.deskCanonical(x))})+"\n");}
async function run(){
 const bytes=v.demoRiskBytes(),r=await v.reviewRiskDemo(),summary=v.riskReviewSummary(r,"generated_demo"),text=await v.riskReviewReceipt(r,"generated_demo"),e=JSON.parse(text);
 assert.equal(hash(bytes),v.RISK_DEMO_PIN);assert.deepEqual([r.prefix.observations,r.prefix.known,r.prefix.unknown,r.prefix.final],[11,11,0,5938]);assert.deepEqual([r.full.observations,r.full.known,r.full.unknown,r.full.final],[25,18,7,null]);
 assert.equal(r.full.min,5937);assert.deepEqual(r.full.gates,{would_allow:4,would_block:4});assert.equal(r.full.fills,4);assert.equal(r.full.allows,false);
 assert.deepEqual(r.oracle.allowed_vector,[true,false,false,false,false,true,false,false,true]);assert.equal(r.sourceRecomputed,false);
 assert.equal(e.content_sha256,hash(JSON.stringify(e.body)));assert.equal(text,await v.riskReviewReceipt(await v.reviewRiskDemo(),"generated_demo"));assert(!Object.values(summary.authorization).some(Boolean));
 for(const k of ["ALPHA","BETA","3467","5937","5938","2026-","ending_baseline","receipt_sha256",r.signalPin,r.quotePin,r.fileSha,r.internal,r.planPin,r.full.tracePin])assert(!text.includes(k),k);
 const rejects=[];
 for(const fn of [x=>x.scope="execution approved",x=>x.override_permitted=true,x=>x.causal_shadow_prefix_equal=false,x=>x.policy.daily_loss_bps=51,x=>x.plan_sha256="0".repeat(64),x=>x.cutoff_at="2026-02-31T09:00:10.000000000Z",x=>x.signal_file_sha256="A".repeat(64),x=>x.full.known_nav_samples++,x=>x.full.unknown_nav_samples=0,x=>x.full.last_gate_allows_next_intent=true,x=>x.full.min_known_nav_cents=null,x=>x.full.min_known_nav_cents=6000,x=>x.full.flag_counts.missing_marks=1,x=>x.full.flag_counts.not_a_flag=1,x=>x.full.flag_counts.within_limits=25,x=>x.full.native_submit_shadow_counts.would_allow=3,x=>x.full.native_submit_shadow_by_baseline_result["would_block:filled"]=1,x=>x.full.native_submit_shadow_by_baseline_result["would_allow:open"]=1,x=>x.full.baseline_ledger_reconciled=false,x=>x.full.baseline_fees_cents=1,x=>x.full.baseline_fill_events_during_shadow_block=1,x=>x.full.ending_baseline_holdings_lots={FAKE:1,OTHER:1},x=>x.full.ending_baseline_holdings_lots={ALPHA:-1,BETA:1},x=>x.prefix.final_nav_cents=900,x=>x.recovery_oracle.allowed_vector[1]=true,x=>x.recovery_oracle.trace_sha256="0".repeat(64)])rejects.push(mutate(bytes,fn));
 rejects.push(enc(new TextDecoder().decode(bytes).replace('"scope":','"scope":null,"scope":')),enc(new TextDecoder().decode(bytes).trim()),new Uint8Array(v.RISK_RECEIPT_CAP+1),new Uint8Array(0));
 for(const x of rejects)await assert.rejects(v.reviewPaperRisk(x,hash(x)));
 await assert.rejects(v.reviewPaperRisk(bytes,"0".repeat(64)));
 if(process.argv.includes("--parity")){console.log(JSON.stringify({native:Buffer.from(bytes).toString("base64"),summary,redacted:text}));return;}
 console.log("Pinned native generated receipt, known/unknown NAV, exact recovery oracle, "+(rejects.length+1)+" hostile frame/pin/reseal controls and deterministic redacted export passed.");
}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-paper-risk-v74-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#private-paper-risk button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"paper-risk/"});
 await until(()=>evaluate('document.querySelector("#paper-risk-file")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);
 assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 const persistentBefore=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');
 await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 await evaluate('Array.from(document.querySelectorAll("#private-paper-risk button")).find(b=>b.textContent.includes("Review generated fixture")).focus()');
 await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",windowsVirtualKeyCode:32,text:" "});await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
 await until(()=>evaluate('document.querySelectorAll("#private-paper-risk article").length===2'),"offline demo");
 assert(await evaluate('document.querySelector("#private-paper-risk").innerText.includes("Final NAV: unknown / withheld")'));
 assert(await evaluate('document.querySelector("#private-paper-risk").innerText.includes("Baseline fills during blocked clocks")'));
 await evaluate('document.querySelector("#private-paper-risk details summary").click()');
 assert(await evaluate('document.querySelector("#private-paper-risk details").innerText.includes("'+v.RISK_DEMO_PIN+'")'));
 for(const width of [320,390,768,1280,1536]){
  await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width<768});await pause(180);
  assert(await evaluate("document.documentElement.scrollWidth<= "+(width+2)+" && window.innerWidth<= "+(width+2)));
 }

 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
 const output=path.join(downloadDir,"quantai-paper-risk-redacted-review.json");
 await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"redacted export");
 const first=fs.readFileSync(output,"utf8");assert.equal(first,await v.riskReviewReceipt(await v.reviewRiskDemo(),"generated_demo"));fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"repeat export");assert.equal(fs.readFileSync(output,"utf8"),first);
 await call("Emulation.setEmulatedMedia",{media:"print"});assert(await evaluate('getComputedStyle(document.querySelector("#private-paper-risk details")).display==="none"'));await call("Emulation.setEmulatedMedia",{media:"screen"});
 fs.renameSync(output,path.join(downloadDir,"second.json"));
 await evaluate('(()=>{const raw=crypto.subtle.digest.bind(crypto.subtle);crypto.subtle.digest=(...args)=>new Promise(resolve=>setTimeout(()=>raw(...args).then(resolve),500));return true;})()');
 await evaluate(button("Download redacted JSON"));
 assert(await evaluate('Array.from(document.querySelectorAll("#private-paper-risk button")).find(b=>b.textContent.includes("Download redacted JSON")).disabled'));

 await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(["{}"],"synthetic-replacement.json",{type:"application/json"}));document.querySelector("#paper-risk-file").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');
 await until(()=>evaluate('document.querySelectorAll("#private-paper-risk article").length===0'),"replacement invalidates visible review");
 await pause(1000);assert(!fs.existsSync(output),"stale report download after replacement");

 await evaluate(button("Clear / cancel"));await until(()=>evaluate('document.querySelectorAll("#private-paper-risk article").length===0'),"clear");
 const bytes=v.demoRiskBytes(),good=path.join(profile,"synthetic-paper-risk.json");fs.writeFileSync(good,bytes);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#paper-risk-file"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 async function enter(x){await evaluate('Array.from(document.querySelectorAll("input")).find(x=>x.getAttribute("aria-label")==="Expected file SHA-256").focus()');await call("Input.insertText",{text:x});}
 await enter("0".repeat(64));
 await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(new TextDecoder().decode(bytes))+'],"replacement-generated.json",{type:"application/json"}));document.querySelector("#paper-risk-file").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');
 await until(()=>evaluate('document.querySelector("[aria-label=\\"Expected file SHA-256\\"]").value===""&&Array.from(document.querySelectorAll("#private-paper-risk button")).find(b=>b.textContent.includes("Review native receipt")).disabled'),"replacement invalidates obsolete expected pin");
 await enter("0".repeat(64));

 await evaluate(button("Review native receipt"));await until(()=>evaluate('document.querySelector("#private-paper-risk [role=alert]")?.innerText.includes("does not match")'),"wrong pin rejection");
 await evaluate('Array.from(document.querySelectorAll("input")).find(x=>x.getAttribute("aria-label")==="Expected file SHA-256").select()');await enter(hash(bytes));await evaluate(button("Review native receipt"));await until(()=>evaluate('document.querySelectorAll("#private-paper-risk article").length===2'),"pin retry");
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('document.querySelectorAll("#private-paper-risk article").length===0'),"clear for drop");
 await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(new TextDecoder().decode(bytes))+'],"synthetic-drop.json",{type:"application/json"}));document.querySelector("#paper-risk-file").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');
 await enter(hash(bytes));await evaluate(button("Review native receipt"));await until(()=>evaluate('document.querySelectorAll("#private-paper-risk article").length===2'),"native drop review");
 await call("Emulation.setDeviceMetricsOverride",{width:1536,height:900,deviceScaleFactor:1,mobile:false});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 await evaluate('(()=>{crypto.subtle.digest=(...args)=>new Promise((_,reject)=>setTimeout(()=>reject(Error("synthetic digest failure")),500));return true;})()');
 await evaluate(button("Download redacted JSON"));
 await evaluate('document.querySelector("[aria-label=\\"Expected file SHA-256\\"]").focus()');await call("Input.insertText",{text:"1"});
 await until(()=>evaluate('document.querySelectorAll("#private-paper-risk article").length===0'),"pin edit clears current review");
 await pause(900);assert(await evaluate('!document.querySelector("#private-paper-risk [role=alert]")'),"stale digest error not attached to changed input");

 await evaluate(button("Clear / cancel"));await until(()=>evaluate('document.querySelectorAll("#private-paper-risk article").length===0'),"clear");
 assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),persistentBefore);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390px/1536px offline Chrome: keyboard synthetic pin, known/unknown and prospective diagnostics, private commitments, repeat redacted export, print omission, native file/drop pin retry, clear, zero HTTP/storage change passed.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
