// M1321–1328: exact local browser ledger and native parity.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){if(cache.has(name))return cache.get(name);const file=path.join(web,"src","lib",name+".ts"),code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText,m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;}
const v=load("privateExecutedFills"),enc=x=>new TextEncoder().encode(x),decode=x=>JSON.parse(new TextDecoder().decode(x)),encode=x=>enc(JSON.stringify(x)),hash=x=>createHash("sha256").update(x).digest("hex"),canon=load("privateEvidenceDesk").deskCanonical,local={mode:"local_computed"};
async function run(){
 const fixture=v.demoFillBytes(),d=await v.runFillDemo(),r=d.receipt;
 assert.equal(hash(fixture),v.FILL_DEMO_PIN);assert.equal(hash(canon(r)+"\n"),"4078f56b3a085f52e92808e34f783136a050803c774ee93b53ce7e98feca2837");
 assert.deepEqual((await v.validatePrivateFills(fixture,local)).receipt,r);assert.equal(r.cash.computed_closing,"9647/10");
 const admitted=[r],fixtures=[Buffer.from(fixture).toString("base64")];
 for(const modify of [x=>{x.closing.cash="964.69";},x=>{x.closing.inventory.SYN_A="1";},x=>{x.fills[2].fee="0.000000000001";},x=>{x.fills[1].timestamp="2026-01-01T01:00:00.000000Z";},x=>{x.fills[1].timestamp="2026-01-01T01:00:00.000001Z";},x=>{x.instruments.push("constructor");x.opening.inventory.constructor="0";x.closing.inventory.constructor="0";}]){
  const x=decode(fixture);modify(x);const bytes=encode(x);admitted.push((await v.validatePrivateFills(bytes,local)).receipt);fixtures.push(Buffer.from(bytes).toString("base64"));
 }
 assert.equal(admitted[1].status,"snapshot_mismatch");assert.equal(admitted[2].inventory.mismatch_count,1);assert.equal(admitted[3].cash.computed_minus_declared_closing,"-1/1000000000000");assert.equal(admitted[4].coverage.same_timestamp_following_count,1);assert.equal(admitted[5].coverage.same_timestamp_following_count,0);
 const rejected=[];for(const [field,bad] of [["sequence",true],["sequence",2],["timestamp","2026-01-01T00:00:00Z"],["timestamp","2026-01-02T00:00:00Z"],["timestamp","2026-02-30T00:00:00Z"],["timestamp","0000-01-01T00:00:00Z"],["timestamp","2026-01-01T01:00:00+00:00"],["currency","EUR"],["instrument","OTHER"],["fill_id","a/b"],["signed_quantity","0"],["signed_quantity","-0"],["signed_quantity","1000000000000000"],["price","0"],["price",10],["price","1e2"],["fee","-0.01"],["fee","0.0000000000001"]]){const x=decode(fixture);x.fills[0][field]=bad;rejected.push(encode(x));}
 for(const modify of [x=>x.fills[1].fill_id=x.fills[0].fill_id,x=>x.fills[1].timestamp="2026-01-01T00:59:59Z",x=>x.fills.splice(1,1),x=>x.opening.cash="10",x=>x.fills[0].signed_quantity="-2",x=>delete x.opening.inventory.UNCHANGED,x=>x.instruments.push("SYN_A"),x=>x.fills[0].fx_rate="1",x=>x.declarations.cash_flow_scope="external"]){const x=decode(fixture);modify(x);rejected.push(encode(x));}
 const text=new TextDecoder().decode(fixture);rejected.push(enc(text.replace('"sequence": 1','"sequence": 1.0')),enc(text.replace('"sequence": 1','"sequence": 1e0')),enc(text.replace('"schema":','"schema":null,"schema":')),enc("null"),enc("bad"),new Uint8Array(0),new Uint8Array(v.FILL_MAX_BYTES+1));
 for(const x of rejected)await assert.rejects(v.validatePrivateFills(x,local));await assert.rejects(v.validatePrivateFills(fixture,{mode:"supplied",sha:"0".repeat(64)}));
 const redacted=await v.redactedFillReceipt(d,"generated_demo"),summary=JSON.parse(redacted);assert.equal(summary.content_sha256,hash(canon(summary.body)));assert.equal(redacted,await v.redactedFillReceipt(d,"generated_demo"));for(const bad of ["USD","SYN_A","SYN1","2026-","9647/10","1000","buy_notional",v.FILL_DEMO_PIN])assert(!redacted.includes(bad),bad);
 if(process.argv.includes("--parity")){console.log(JSON.stringify({admitted,fixtures,rejected:rejected.slice(0,-2).map(x=>Buffer.from(x).toString("base64"))}));return;}
 console.log(admitted.length+" admitted exact native-shaped receipts; "+(rejected.length+1)+" rejects; pinned demo digest and redacted repeat verified.");
}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-stress-v33-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#private-executed-fills button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"ledger/"});
 await until(()=>evaluate('document.querySelector("#fill-ledger")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);
 assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 const persistentBefore=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');
 await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 await evaluate('Array.from(document.querySelectorAll("#private-executed-fills button")).find(b=>b.textContent.includes("Run generated example")).focus()');
 await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",windowsVirtualKeyCode:32,text:" "});await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
 await until(()=>evaluate('document.querySelector("#private-cash-detail")?.innerText.includes("9647/10")'),"offline exact demo");
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
 const output=path.join(downloadDir,"quantai-executed-fill-redacted-summary.json");
 await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"redacted export");
 const first=fs.readFileSync(output,"utf8");assert.equal(first,await v.redactedFillReceipt(await v.runFillDemo(),"generated_demo"));fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"repeat export");assert.equal(fs.readFileSync(output,"utf8"),first);
 await call("Emulation.setEmulatedMedia",{media:"print"});assert(await evaluate('getComputedStyle(document.querySelector("#private-cash-detail")).display==="none"'));await call("Emulation.setEmulatedMedia",{media:"screen"});
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('!document.querySelector("#private-cash-detail")'),"clear");
 const fixture=v.demoFillBytes(),good=path.join(profile,"synthetic-ledger.json");fs.writeFileSync(good,fixture);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#fill-ledger"})).nodeId;
 await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 await evaluate('(()=>{const s=document.querySelector("#private-executed-fills select");s.value="supplied";s.dispatchEvent(new Event("change",{bubbles:true}));return true})()');
 await until(()=>evaluate('!!document.querySelector("#private-executed-fills input[maxlength]")'),"supplied pin");
 async function enter(x){await evaluate('document.querySelector("#private-executed-fills input[maxlength]").focus()');await call("Input.insertText",{text:x});}
 await enter("0".repeat(64));await evaluate('document.querySelector("#private-executed-fills input[type=checkbox]").click()');await evaluate(button("Reconcile ledger"));
 await until(()=>evaluate('document.querySelector("#private-executed-fills [role=alert]")?.innerText.includes("does not match")'),"wrong pin");
 assert(await evaluate('!document.querySelector("#private-cash-detail")'));
 await evaluate('document.querySelector("#private-executed-fills input[maxlength]").select()');await enter(hash(fixture));await evaluate(button("Reconcile ledger"));
 await until(()=>evaluate('document.querySelector("#private-cash-detail")?.innerText.includes("9647/10")'),"pin retry");
 await evaluate(button("Clear / cancel"));
 const changed=decode(fixture);changed.closing.cash="900";
 await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(JSON.stringify(changed))+'],"synthetic-mismatch.json",{type:"application/json"}));document.querySelector("#fill-ledger").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');
 await evaluate('(()=>{const s=document.querySelector("#private-executed-fills select");s.value="local_computed";s.dispatchEvent(new Event("change",{bubbles:true}));return true})()');
 await evaluate('document.querySelector("#private-executed-fills input[type=checkbox]").click()');await evaluate(button("Reconcile ledger"));
 await until(()=>evaluate('document.querySelector("#private-executed-fills article")?.innerText.includes("Snapshot mismatch")'),"drop mismatch");
 await call("Emulation.setDeviceMetricsOverride",{width:1536,height:900,deviceScaleFactor:1,mobile:false});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 await evaluate(button("Clear / cancel"));assert(await evaluate('!document.querySelector("#private-cash-detail")'));
 assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),persistentBefore);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390px/1536px offline Chrome: keyboard demo, exact replay, repeated redacted JSON, print redaction, file/drop, pin retry, mismatch, clear, zero HTTP/storage change passed.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
