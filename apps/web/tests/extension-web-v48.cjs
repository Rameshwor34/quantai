// M1705–1712 pinned native endpoint bridge review: generated witnesses and semantic rejection controls.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){if(cache.has(name))return cache.get(name);const f=path.join(web,"src","lib",name+".ts"),code=ts.transpileModule(fs.readFileSync(f,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText,m=new Module(f,module);m.filename=f;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,f);cache.set(name,m.exports);return m.exports;}
const v=load("privateSnapshotBridgeReview"),canon=load("privateEvidenceDesk").deskCanonical,hash=x=>createHash("sha256").update(x).digest("hex"),enc=x=>new TextEncoder().encode(x),decode=x=>new TextDecoder().decode(x),doc=x=>JSON.parse(decode(x)),rat=n=>({numerator:String(n),denominator:"1"});
function reframe(o){const {body_sha256,...body}=o;return enc(canon({...body,body_sha256:hash(canon(body))})+"\n");}
async function run(){
 const demos={};for(const k of ["complete","missing","flow"]){const raw=v.bridgeDemoBytes(k),review=await v.snapshotReviewDemo(k);assert.equal(hash(raw),v.BRIDGE_DEMO_PINS[k]);assert.equal(review.receiptSha,v.BRIDGE_DEMO_PINS[k]);assert.equal(review.sourceReplayed,false);demos[k]={raw:Buffer.from(raw).toString("base64"),review};}
 const full=demos.complete.review;assert(full.complete&&full.arithmeticVerified);assert.equal(full.amounts.prior_nav_base_minor.numerator,"20700");assert.equal(full.amounts.current_nav_base_minor.numerator,"23700");assert.equal(full.amounts.total_change_base_minor.numerator,"3000");assert.equal(full.amounts.price_fx_interaction_base_minor.numerator,"395");assert.equal(full.amounts.price_fx_interaction_base_minor.denominator,"3");assert.equal(full.amounts.reconciliation_residual_base_minor.numerator,"0");
 assert.equal(full.rows.length,5);assert.equal(v.componentBars(full).length,4);assert.equal(Math.max(...v.componentBars(full).map(x=>x.width)),100);assert(v.componentBars(full).every(x=>Number.isFinite(x.width)&&x.width>=0&&x.width<=100));
 for(const k of ["missing","flow"]){const review=demos[k].review;assert(!review.complete&&!review.arithmeticVerified&&review.rows.length===0&&v.AMOUNTS.every(x=>review.amounts[x]===null));assert.equal(v.componentBars(review).length,0);}
 assert.deepEqual(demos.missing.review.reasons,["current_native_valuation_incomplete"]);assert.deepEqual(demos.flow.review.reasons,["cash_balances_changed_unsupported_flow"]);
 const complete=v.bridgeDemoBytes("complete"),missing=v.bridgeDemoBytes("missing"),flow=v.bridgeDemoBytes("flow");
 const bad=[];
 for(const mutate of [
  x=>x.scope="other",x=>x.schema="other",x=>x.limitations.pop(),x=>x.declarations.intra_period_flows_verified=true,
  x=>x.status="withheld_incompatible_or_incomplete_endpoints",x=>x.withheld_reasons.push("unknown"),x=>x.checks.zero_exact_residual=false,
  x=>x.prior.nav_complete=false,x=>x.prior.coverage.fresh_mark_count=0,x=>x.prior.coverage.active_currency_count=17,
  x=>x.current.coverage.active_missing_fx_currency_count=1,x=>x.prior.source_format="other",x=>delete x.prior.input_pins.native_json,
  x=>x.prior.normalized.bytes=0,x=>x.current.adapter_receipt_sha256="0",x=>x.current.config.bytes=8193,
  x=>x.declarations.current_valuation_at=x.declarations.prior_valuation_at,
  x=>x.declarations.current_base_currency="EUR",x=>x.attribution.total_change_base_minor=rat(3001),
  x=>x.attribution.cash_fx_base_minor=rat(851),x=>x.attribution.reconciliation_residual_base_minor=rat(1),
  x=>x.attribution.prior_nav_base_minor={numerator:"41400",denominator:"2"},
  x=>x.attribution.current_nav_base_minor={numerator:"023700",denominator:"1"},
  x=>x.attribution.current_nav_base_minor={numerator:"23700",denominator:"0"},
  x=>x.currency_attribution.pop(),x=>x.currency_attribution.reverse(),x=>x.currency_attribution[1].currency=x.currency_attribution[0].currency,
  x=>x.currency_attribution[0].prior_nav_base_minor=rat(1),x=>x.currency_attribution[1].fx_route_label_changed=true,
  x=>x.currency_attribution[1].current_fx_route="unknown",x=>x.currency_attribution[1].total_change_base_minor=rat(999)
 ]){const o=doc(complete);mutate(o);bad.push(reframe(o));}
 // A coordinated row edit can preserve its own identities, but must still
 // agree with whole receipt sums.
 const coordinated=doc(complete),r=coordinated.currency_attribution.find(x=>x.currency==="EUR");r.local_price_base_minor=rat(361);r.total_change_base_minor=rat(1501);r.current_nav_base_minor=rat(5701);bad.push(reframe(coordinated));
 // Withheld values must ALL be null; reason flags cannot silently disappear.
 for(const mutate of [x=>x.attribution.prior_nav_base_minor=rat(20700),x=>x.currency_attribution=[doc(complete).currency_attribution[0]],x=>x.withheld_reasons=[],x=>x.checks.zero_exact_residual=true,x=>x.withheld_reasons=["cash_balances_changed_unsupported_flow"]]){const o=doc(missing);mutate(o);bad.push(reframe(o));}
 const flowLeak=doc(flow);flowLeak.attribution.current_nav_base_minor=rat(23700);bad.push(reframe(flowLeak));
 bad.push(enc(decode(complete).replace('"schema":','"schema":null,"schema":')),enc(decode(complete)+" "),enc(decode(complete).replace(/"body_sha256":"[0-9a-f]{64}"/,'"body_sha256":"'+"0".repeat(64)+'"')),enc('{}'));
 for(const bytes of bad)await assert.rejects(v.reviewSnapshotBridge(bytes,hash(bytes)));
 await assert.rejects(v.reviewSnapshotBridge(complete,"0".repeat(64)));await assert.rejects(v.reviewSnapshotBridge(new Uint8Array(v.BRIDGE_MAX_BYTES+1),"0".repeat(64)));
 const red=await v.redactedSnapshotReceipt(full,"generated_demo"),e=JSON.parse(red);assert.equal(e.content_sha256,hash(canon(e.body)));assert.equal(red,await v.redactedSnapshotReceipt(full,"generated_demo"));for(const badText of ["USD","EUR","20700","23700","2026-","395","prior_nav_base_minor",v.BRIDGE_DEMO_PINS.complete])assert(!red.includes(badText),badText);
 if(process.argv.includes("--parity")){console.log(JSON.stringify(demos));return;}
 console.log("3 generated pinned native receipts; "+(bad.length+2)+" hostile inputs; exact aggregate identities and redacted repeat verified.");
}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-snapshot-bridge-v48-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#private-snapshot-bridge button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"snapshot-bridge/"});
 await until(()=>evaluate('!!document.querySelector("#bridge-file")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 const persistentBefore=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');
 await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 await evaluate('Array.from(document.querySelectorAll("#private-snapshot-bridge button")).find(b=>b.textContent.includes("Run generated example")).focus()');
 await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",windowsVirtualKeyCode:32,text:" "});await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
 await until(()=>evaluate('document.querySelector("#bridge-private-amounts")?.innerText.includes("395/3")'),"offline native attribution");
 assert(await evaluate('document.querySelector("#bridge-private-amounts").innerText.includes("23700")&&document.querySelector("#bridge-private-amounts").innerText.includes("residual: 0")'));
 assert(await evaluate('!!document.querySelector("#bridge-private-amounts figure[aria-label]")'));
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
 const output=path.join(downloadDir,"quantai-snapshot-bridge-redacted-review.json");const expected=await v.redactedSnapshotReceipt(await v.snapshotReviewDemo("complete"),"generated_demo"),completed=()=>fs.existsSync(output)&&fs.statSync(output).size>=Buffer.byteLength(expected,"utf8");await evaluate(button("Download redacted JSON"));await until(completed,"redacted export bytes");
 const first=fs.readFileSync(output,"utf8");assert.equal(first,expected);fs.renameSync(output,path.join(downloadDir,"first.json"));await evaluate(button("Download redacted JSON"));await until(completed,"repeat export bytes");assert.equal(fs.readFileSync(output,"utf8"),first);
 await call("Emulation.setEmulatedMedia",{media:"print"});assert(await evaluate('getComputedStyle(document.querySelector("#bridge-private-amounts")).display==="none"'));await call("Emulation.setEmulatedMedia",{media:"screen"});
 async function select(selector,value){await evaluate('(()=>{const s=document.querySelector('+JSON.stringify(selector)+');s.value='+JSON.stringify(value)+';s.dispatchEvent(new Event("change",{bubbles:true}));return true})()');}
 async function enter(selector,x){await evaluate('document.querySelector('+JSON.stringify(selector)+').focus()');await call("Input.insertText",{text:x});}
 await select("#bridge-demo","missing");await evaluate(button("Run generated example"));
 await until(()=>evaluate('document.querySelector("#private-snapshot-bridge article")?.innerText.includes("current native valuation incomplete")'),"missing withheld");assert(await evaluate('!document.querySelector("#bridge-private-amounts")'));
 await select("#bridge-demo","flow");await evaluate(button("Run generated example"));await until(()=>evaluate('document.querySelector("#private-snapshot-bridge article")?.innerText.includes("cash balances changed unsupported flow")'),"flow withheld");
 assert(await evaluate('!document.querySelector("#bridge-private-amounts")'));
 await evaluate(button("Clear / cancel"));
 const fixture=v.bridgeDemoBytes("complete"),good=path.join(profile,"synthetic-bridge.json");fs.writeFileSync(good,fixture);
 const documentRoot=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:documentRoot.root.nodeId,selector:"#bridge-file"})).nodeId;
 await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});await enter("#bridge-pin","0".repeat(64));
 await evaluate('document.querySelector("#private-snapshot-bridge input[type=checkbox]").click()');await evaluate(button("Review pinned receipt"));
 await until(()=>evaluate('document.querySelector("#private-snapshot-bridge [role=alert]")?.innerText.includes("does not match")'),"bad receipt pin");
 await evaluate('document.querySelector("#bridge-pin").select()');await enter("#bridge-pin",hash(fixture));await evaluate(button("Review pinned receipt"));
 await until(()=>evaluate('document.querySelector("#bridge-private-amounts")?.innerText.includes("395/3")'),"pin retry");
 await evaluate(button("Clear / cancel"));
 const flow=v.bridgeDemoBytes("flow");await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(decode(flow))+'],"synthetic-flow.json",{type:"application/json"}));document.querySelector("#bridge-file").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');
 await enter("#bridge-pin",hash(flow));await evaluate('document.querySelector("#private-snapshot-bridge input[type=checkbox]").click()');await evaluate(button("Review pinned receipt"));await until(()=>evaluate('document.querySelector("#private-snapshot-bridge article")?.innerText.includes("cash balances changed unsupported flow")'),"withheld drop");
 assert(await evaluate('!document.querySelector("#bridge-private-amounts")'));
 await call("Emulation.setDeviceMetricsOverride",{width:1536,height:900,deviceScaleFactor:1,mobile:false});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 await evaluate(button("Clear / cancel"));assert(await evaluate('!document.querySelector("#private-snapshot-bridge article")'));assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),persistentBefore);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390px/1536px offline Chrome: keyboard complete native demo, exact interaction/zero residual and chart, incomplete and changed-flow withholding, file/drop, bad pin retry, repeat redacted JSON, print privacy, clear, zero HTTP/storage changes passed.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
