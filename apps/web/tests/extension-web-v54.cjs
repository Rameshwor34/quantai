// M1601-1608: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_TRIAL_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("trialEvaluationReview"),canon=load("privateEvidenceDesk").deskCanonical;
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex");
async function run(){if(process.argv.includes("--file")){const b=fs.readFileSync(process.argv[process.argv.indexOf("--file")+1]);process.stdout.write(JSON.stringify(await v.reviewTrialSummary(b,hash(b))));return;}
const raw=enc(v.TRIAL_DEMOS[0][0]),r=await v.reviewTrialSummary(raw,v.TRIAL_DEMOS[0][1]);assert.equal(r.installation,"heuristic_gates_met_not_execution");assert.equal(r.optional.npm.unverified_metadata,1);const blocked=await v.reviewTrialSummary(enc(v.TRIAL_DEMOS[1][0]),v.TRIAL_DEMOS[1][1]);assert.equal(blocked.installation,"blocked");assert.equal(blocked.actions.length,2);assert.equal(blocked.optional,null);assert.equal(blocked.technical,r.technical);
const text=await v.trialExport(r,"synthetic_summary_example");assert.equal(text,await v.trialExport(r,"synthetic_summary_example"));assert(!text.includes('"runtime"'));assert(!text.includes('3.12.0'));assert(!text.includes("archive_sha256"));
for(const f of [o=>o.authorization.actual_orders=true,o=>o.authorization.customer_acceptance=0,o=>o.host_probe_authenticated_to_execution=true,o=>o.archive_historical_runtime_digest_required=true,o=>o.generated_time_missing=0,o=>o.generated_scorecard_technical_criteria_met=4,o=>o.technical_execution="customer verified",o=>o.recorded_first_run_gates.disk_headroom=false,o=>o.recorded_installation="blocked",o=>o.recorded_installation_actions=["delete files"],o=>o.recorded_node_engine_status=null,o=>o.recorded_npm_direct_status_counts={unverified_metadata:101},o=>o.recorded_python_direct_status_counts={missing:0},o=>o.recorded_python_direct_status_counts={private_package_name:1},o=>o.optional_full_stack_action="install packages now",o=>o.verification_runtime.python="C:/private",o=>o.verification_runtime.platform_family="unknown",o=>o.archive_sha256="0".repeat(64),o=>o.limitations.pop()]){const o=JSON.parse(v.TRIAL_DEMOS[0][0]);f(o);const b=enc(canon(o)+"\n");await assert.rejects(v.reviewTrialSummary(b,hash(b)));}
await assert.rejects(v.reviewTrialSummary(raw,"0".repeat(64)));for(const b of [new Uint8Array(0),new Uint8Array(v.TRIAL_MAX+1),enc(v.TRIAL_DEMOS[0][0].trim()),enc(v.TRIAL_DEMOS[0][0].replace('"schema":','"schema":null,"schema":'))])await assert.rejects(v.reviewTrialSummary(b,hash(b)));
console.log("v54 two invented native summaries and 24 hostile controls passed");}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-trial-v54-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#trial-evaluation button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"trial-evaluation/"});
 await until(()=>evaluate('document.querySelector("#trial-file")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);
 const storage=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 const actual=process.env.QUANTAI_TRIAL_WITNESS,bytes=actual?new Uint8Array(fs.readFileSync(actual)):enc(v.TRIAL_DEMOS[0][0]);if(actual)assert.equal(hash(bytes),"5369e21a333f3448326def542a1a283588898a22ecaf663f9a3a59bfaab8244c");const good=path.join(profile,"local-score.json");fs.writeFileSync(good,bytes);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#trial-file"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 async function enter(x){await evaluate('document.querySelector("#trial-evaluation input[maxlength]").focus()');await call("Input.insertText",{text:x});}
 await enter("0".repeat(64));await evaluate(button("Review safe summary"));await until(()=>evaluate('document.querySelector("#trial-evaluation [role=alert]")?.innerText.includes("mismatch")'),"wrong pin reject");
 await evaluate('document.querySelector("#trial-evaluation input[maxlength]").select()');await enter(hash(bytes));await evaluate(button("Review safe summary"));await until(()=>evaluate('document.querySelector("#trial-evaluation").innerText.includes("Reported: exact")'),"native review");
 assert(await evaluate('document.querySelector("#trial-evaluation").innerText.includes("Assigned times, not human observed")'));
 assert(await evaluate('Array.from(document.querySelectorAll("#trial-evaluation a")).some(a=>a.getAttribute("href")==="/quantai/app/demo-tour/")&&Array.from(document.querySelectorAll("#trial-evaluation a")).some(a=>a.getAttribute("href")==="/quantai/app/method/")'));
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});const output=path.join(downloadDir,"quantai-trial-evaluation-redacted.json");
 const expected=await v.trialExport(await v.reviewTrialSummary(bytes,hash(bytes)),"local_receipt"),completed=()=>fs.existsSync(output)&&fs.statSync(output).size>=Buffer.byteLength(expected,"utf8");await evaluate(button("Download redacted JSON"));await until(completed,"redacted export");const first=fs.readFileSync(output,"utf8");assert.equal(first,expected);fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download redacted JSON"));await until(completed,"repeat export");assert.equal(fs.readFileSync(output,"utf8"),first);
 for(const width of [390,1280,1536]){await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width===390});assert(await evaluate("document.documentElement.scrollWidth<="+(width+2)+"&&window.innerWidth<="+(width+2)));}
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('!document.querySelector("#trial-evaluation").innerText.includes("Reported: exact")'),"clear");
 await evaluate('Array.from(document.querySelectorAll("#trial-evaluation button")).find(x=>x.textContent.includes("Generated blocked example")).focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",windowsVirtualKeyCode:32,text:" "});await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});await until(()=>evaluate('document.querySelector("#trial-evaluation").innerText.includes("Do not start from the blocked recorded probe")'),"keyboard generated blocked review");
 await evaluate(button("Clear / cancel"));await evaluate(button("Generated heuristic-met example"));await until(()=>evaluate('document.querySelector("#trial-evaluation").innerText.includes("heuristic gates met not execution")'),"ready generated parser-only");await evaluate(button("Clear / cancel"));await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(new TextDecoder().decode(bytes))+'],"local-score-drop.json",{type:"application/json"}));document.querySelector("#trial-file").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');await enter(hash(bytes));await evaluate(button("Review safe summary"));await until(()=>evaluate('document.querySelector("#trial-evaluation").innerText.includes("Reported: exact")'),"drop review");
 await evaluate(button("Clear / cancel"));assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),storage);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390/1280/1536 offline Chrome: file pin retry, keyboard-generated review, drop, deterministic export, clear, zero HTTP/storage/overflow.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
