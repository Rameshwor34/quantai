// M1105-M1112: pinned synthetic paper receipt, exact aggregate and read-only browser checks.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const relative=path.join("src","lib",name+".ts"),own=path.join(web,relative);
 const file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_PAPER_WEB_CORE||web,relative);
 const js=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(js,file);cache.set(name,m.exports);return m.exports;
}
const v=load("paperReceipt");
async function run(){
 const bytes=v.demoPaperBytes(),witness=await v.verifyPaperReceipt(bytes),r=witness.receipt,s=r.summary;
 assert.equal(witness.file_sha256,"3f9c08adaa18c0218f03ce62f0974cfb08006a66d885691b45389bbe36276bcf");
 assert.equal(createHash("sha256").update(bytes).digest("hex"),witness.file_sha256);
 assert.equal(r.receipt_sha256,"609f4ef7249ff4b048a749c4b661790c6273ecd51e9dea8422544f31d8382a20");
 assert.equal(r.trajectory.length,18);assert.equal(s.initial_cash_cents,100000);assert.equal(s.ending_cash_cents,94957);
 assert.equal(s.ending_bid_nav_cents,99807);assert.equal(s.max_reserved_cash_cents,15030);assert.equal(s.fees_cents,38);
 assert.equal(s.fill_events,6);assert.equal(s.filled_lots,19);assert.equal(s.requested_lots,32);assert.equal(s.closed_unfilled_lots,6);
 assert.equal(s.rejected_lots,7);assert.equal(s.duplicate_commands,1);assert.equal(s.expired_orders,1);
 assert.equal(r.trajectory.find(t=>t.halted).event_ordinal,16);
 assert.deepEqual(s.states,{cancelled:2,expired:1,filled:2,open:0,partial:0,rejected:2});
 assert.equal(witness.text,new TextDecoder().decode(bytes));assert.equal((await v.verifyPaperReceipt(v.demoPaperBytes())).text,witness.text);
 const altered=new Uint8Array(bytes);altered[33]^=1;
 for(const invalid of [altered,bytes.slice(0,-1),new Uint8Array(),new Uint8Array(v.PAPER_MAX_BYTES+1),new TextEncoder().encode(JSON.stringify(r))])
  await assert.rejects(()=>v.verifyPaperReceipt(invalid));
 const mutants=[
  x=>{x.orders=[]},x=>{x.summary.raw_events=[]},x=>{x.trajectory[0].order_id="x"},
  x=>{x.mode="live"},x=>{x.fixture_sha256="0".repeat(64)},x=>{x.summary.ending_cash_cents++},
  x=>{x.summary.requested_lots++},x=>{x.summary.states.filled++},x=>{x.summary.fees_cents=-1},
  x=>{x.summary.filled_lots=1.2},x=>{x.summary.halted="true"},x=>{x.summary.max_position_residual_lots=1},
  x=>{x.summary.ending_bid_nav_cents=null},x=>{x.trajectory[0].event_ordinal=0},x=>{x.trajectory[2].reserved_cash_cents=1e12},
  x=>{x.trajectory[4].filled_lots=0},x=>{x.trajectory[16].halted=false},x=>{x.trajectory[16].filled_lots++},
  x=>{x.trajectory[16].open_orders=1},x=>{x.summary.max_reserved_cash_cents++},x=>{x.trajectory.pop()},
  x=>{x.trajectory[17].bid_nav_cents--},x=>{x.summary.initial_cash_cents=Number.MAX_SAFE_INTEGER+1},
 ];
 for(const mutate of mutants){const x=structuredClone(r);mutate(x);assert.throws(()=>v.validatePaperObject(x));}
 const page=fs.readFileSync(path.join(web,"src/app/paper/page.tsx"),"utf8");
 assert(!/\b(fetch|localStorage|sessionStorage|XMLHttpRequest|WebSocket)\b/.test(page));
 assert(!witness.text.includes("order_id")&&!witness.text.includes("symbol")&&!witness.text.includes("raw_events"));
 if(process.argv.includes("--parity"))process.stdout.write(witness.text);
 else console.log("Exact M1080 aggregate pin, 18 snapshots, cash/lot/state equations, 28 tamper or invalid-input controls, no raw identifiers and no network or storage calls passed.");
}

async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-paper-v28-"));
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
  const button=label=>"Array.from(document.querySelectorAll('#paper-lab button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
  await call("Page.enable");await call("DOM.enable");await call("Network.enable");
  await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
  await call("Page.navigate",{url:origin+base+"paper/"});
  await until(()=>evaluate('document.querySelector("#paper-report")?.innerText.includes("998.07")'),"verified automatic demo");
  assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
  assert(await evaluate('document.querySelectorAll("#paper-report table tbody tr").length===18'));
  assert(await evaluate('document.querySelector("#paper-report").innerText.includes("First observed at event 16")'));
  assert(await evaluate('document.querySelector("#paper-event").value==="1"'));
  await pause(1400);
  const persistentBefore=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');
  await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
  await evaluate('document.querySelector("#paper-event").focus()');
  await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
  await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
  await until(()=>evaluate('document.querySelector("#paper-event").value==="18" && document.querySelector("#paper-event").getAttribute("aria-valuetext")==="Event 18 of 18"'),"keyboard End");
  await evaluate(button("Previous"));await until(()=>evaluate('document.querySelector("#paper-event").value==="17"'),"previous");
  await evaluate(button("Next"));await until(()=>evaluate('document.querySelector("#paper-event").value==="18"'),"next");
  const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);
  await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
  const output=path.join(downloadDir,"quantai-paper-m1080-receipt.json");
  await evaluate(button("Download verified aggregate JSON"));await until(()=>fs.existsSync(output),"exact download");
  const first=fs.readFileSync(output);assert.deepEqual(first,Buffer.from(v.demoPaperBytes()));assert.equal(createHash("sha256").update(first).digest("hex"),v.PAPER_PIN);
  fs.renameSync(output,path.join(downloadDir,"first.json"));
  await evaluate(button("Download verified aggregate JSON"));await until(()=>fs.existsSync(output),"repeat download");assert.deepEqual(fs.readFileSync(output),first);
  await call("Emulation.setEmulatedMedia",{media:"print"});
  assert(await evaluate('getComputedStyle(document.querySelector("#paper-receipt").closest(".print\\\\:hidden")).display==="none"'));
  assert(await evaluate('getComputedStyle(document.querySelector("#paper-report")).display!=="none"'));
  assert(await evaluate('document.querySelectorAll("#paper-report table tbody tr").length===18'));
  await call("Emulation.setEmulatedMedia",{media:"screen"});
  const goodFile=path.join(profile,"verified-aggregate.json");fs.writeFileSync(goodFile,first);
  const tampered=Buffer.from(first);tampered[40]^=1;const badFile=path.join(profile,"tampered-aggregate.json");fs.writeFileSync(badFile,tampered);
  const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#paper-receipt"})).nodeId;
  await call("DOM.setFileInputFiles",{nodeId:input,files:[badFile]});
  await until(()=>evaluate('document.querySelector("#paper-lab [role=alert]")?.innerText.includes("SHA-256 mismatch")'),"tampered fail closed");
  assert(await evaluate('!document.querySelector("#paper-report")'));
  await call("DOM.setFileInputFiles",{nodeId:input,files:[goodFile]});
  await until(()=>evaluate('document.querySelector("#paper-report")?.innerText.includes("998.07")'),"exact native file retry");
  assert(await evaluate('document.querySelector("#paper-receipt").files.length===0'));
  await evaluate(button("Clear / cancel"));await until(()=>evaluate('!document.querySelector("#paper-report")'),"clear");
  await evaluate(button("Load pinned demo"));await until(()=>evaluate('document.querySelector("#paper-report")?.innerText.includes("998.07")'),"offline demo reload");
  assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),persistentBefore);
  assert.equal(requests.filter(r=>["Fetch","XHR"].includes(r.type)||r.method==="POST").length,0,JSON.stringify(requests));
  assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
  await call("Emulation.setDeviceMetricsOverride",{width:1280,height:900,deviceScaleFactor:1,mobile:false});
  assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
  console.log("390px and 1280px layout, offline keyboard timeline, exact repeat browser download, print, same-size tamper rejection, native file retry and demo reload, no upload/fetch/storage change passed.");
  await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}

run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
