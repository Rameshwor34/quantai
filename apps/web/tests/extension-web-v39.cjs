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
 const bytes=fixture.demoBuyerBytes(),r=await v.reviewBuyerDemo(),summary=v.buyerSummary(r,"generated_demo"),text=await v.buyerSummaryReceipt(r,"generated_demo"),e=JSON.parse(text);
 assert.equal(hash(bytes),fixture.BUYER_DEMO_PIN);assert.deepEqual(r.counts,{engineering_pass:7,engineering_withheld:0,generated_rehearsal:2,external_missing:10});
 assert.equal(summary.buyer_readiness,"not_established");assert.equal(summary.original_sources_recomputed,false);assert.equal(summary.package_archive_reverified,false);assert.equal(e.content_sha256,hash(JSON.stringify(e.body)));assert(!Object.values(summary.authorization).some(Boolean));
 assert.equal(text,await v.buyerSummaryReceipt(await v.reviewBuyerDemo(),"generated_demo"));
 const local=await v.reviewBuyerReadiness(bytes,{mode:"local_computed"});assert.equal(local.pinStatus,"computed_local_pin");
 for(const x of [r.fileSha,r.htmlPin,r.internal,...Object.values(r.commitments),"SYN_A","20700","9647/10","2024-","nav_base_minor","archive_sha256","kit_revision"])assert(!text.includes(x),x);
 const invalid=[];
 for(const fn of [x=>x.buyer_readiness="established",x=>x.technical_acceptance="withheld_or_mismatch",x=>x.acceptance_source_mode="verified_customer",x=>x.criteria.pop(),x=>x.criteria.push(x.criteria[0]),x=>x.criteria.reverse(),x=>x.criteria[0].status="engineering_check_withheld",x=>x.criteria[1].observed_evidence="pass customer",x=>x.criteria[7].status="engineering_check_pass",x=>x.criteria[10].status="engineering_check_pass",x=>x.criteria[15].separate_evidence_required="nothing",x=>x.criteria[18].label="External sharing is cleared",x=>x.evidence_commitments.acceptance_sha256="0".repeat(64),x=>x.evidence_commitments.kit_revision="0".repeat(64),x=>x.evidence_commitments.extra="private",x=>x.authorization.pricing_or_valuation=true,x=>x.authorization.actual_orders=true,x=>x.authorization.source_rights=true,x=>x.limitations.pop(),x=>x.html_sha256="0".repeat(64),x=>x.scope="commercial-ready"])invalid.push(mutate(bytes,fn));
 invalid.push(enc(new TextDecoder().decode(bytes).replace('"schema":','"schema":null,"schema":')),enc(new TextDecoder().decode(bytes).trim()),new Uint8Array(v.BUYER_MAX_BYTES+1),new Uint8Array(0));
 for(const x of invalid)await assert.rejects(v.reviewBuyerReadiness(x,{mode:"supplied",sha:hash(x)}));
 await assert.rejects(v.reviewBuyerReadiness(bytes,{mode:"supplied",sha:"0".repeat(64)}));
 if(process.argv.includes("--parity")){
  const supplied=process.argv[process.argv.indexOf("--parity")+1],other=supplied?new Uint8Array(fs.readFileSync(supplied)):null;
  const withheld=other?await v.reviewBuyerReadiness(other,{mode:"supplied",sha:hash(other)}):null;
  console.log(JSON.stringify({native:Buffer.from(bytes).toString("base64"),summary,withheld:withheld?v.buyerSummary(withheld,"local_receipt"):null}));return;
 }
 console.log("Pinned generated readiness matrix 7/2/10, exact HTML digest, local pin mode, "+(invalid.length+1)+" hostile frame/reseal controls, repeated reduced export passed.");
}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-buyer-v39-"));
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
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
 const output=path.join(downloadDir,"quantai-buyer-readiness-private-summary.json");
 await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"redacted export");
 const first=fs.readFileSync(output,"utf8");assert.equal(first,await v.buyerSummaryReceipt(await v.reviewBuyerDemo(),"generated_demo"));fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"repeat export");assert.equal(fs.readFileSync(output,"utf8"),first);
 await evaluate('document.querySelector("#private-buyer-readiness details summary").click()');assert(await evaluate('document.querySelector("#private-buyer-readiness details").innerText.includes("'+fixture.BUYER_DEMO_PIN+'")'));
 await call("Emulation.setEmulatedMedia",{media:"print"});assert(await evaluate('getComputedStyle(document.querySelector("#private-buyer-readiness details")).display==="none"'));await call("Emulation.setEmulatedMedia",{media:"screen"});
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('document.querySelectorAll("#private-buyer-readiness article").length===0'),"clear");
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
