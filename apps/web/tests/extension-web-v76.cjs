// M1601-1608: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_PREFLIGHT_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("sourcePreflightReview"),canon=load("privateEvidenceDesk").deskCanonical;
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex");
async function run(){if(process.argv.includes("--file")){const b=fs.readFileSync(process.argv[process.argv.indexOf("--file")+1]);process.stdout.write(JSON.stringify(await v.reviewPreflight(b,hash(b))));return;}
const bytes=enc(v.PF_DEMOS[1][0]),r=await v.reviewPreflight(bytes,v.PF_DEMOS[1][1]);assert.equal(r.detected,"strategy");assert.equal(r.family,"forecast");assert.equal(r.native,"not_run_shape_or_metadata_blocked");assert.equal(r.rights,"unknown_or_not_verified");assert.equal((await v.reviewPreflight(enc(v.PF_DEMOS[0][0]),v.PF_DEMOS[0][1])).status,"preflight_ready_for_designated_native_validation");
const text=await v.preflightExport(r,"generated_demo");assert.equal(text,await v.preflightExport(r,"generated_demo"));assert(!text.includes("occurrences"));assert(!text.includes("body_sha256"));assert(!text.includes("sourceBytes"));
for(const f of [o=>o.actual_native_validation_run=true,o=>o.source_rights_verified=true,o=>o.status="preflight_ready_for_designated_native_validation",o=>o.detected_family="forecast",o=>o.diagnostics[0].known_fields=["PRIVATE_SECRET"],o=>o.diagnostics[0].remediation="Visit external site",o=>o.diagnostics[0].section="metadata",o=>o.diagnostics[0].occurrences=0,o=>o.diagnostics.push({...o.diagnostics[0]}),o=>o.metadata.rights_status="user_declared_authorized_not_verified",o=>o.shape_status="admitted",o=>o.source.pin_status="mismatch",o=>o.native_admission_status="native_parser_admitted_not_validated"]){const o=JSON.parse(v.PF_DEMOS[1][0]);f(o);delete o.body_sha256;const b=enc(canon({...o,body_sha256:hash(canon(o))})+"\n");await assert.rejects(v.reviewPreflight(b,hash(b)));}
await assert.rejects(v.reviewPreflight(bytes,"0".repeat(64)));for(const b of [new Uint8Array(0),new Uint8Array(v.PF_MAX+1),enc(v.PF_DEMOS[1][0].trim()),enc(v.PF_DEMOS[1][0].replace('"schema":','"schema":null,"schema":'))])await assert.rejects(v.reviewPreflight(b,hash(b)));
console.log("v50 two generated native examples and 18 hostile controls passed");}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-preflight-v76-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#source-preflight button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"source-preflight/"});
 await until(()=>evaluate('document.querySelector("#preflight-file")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);
 const storage=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 const bytes=enc(v.PF_DEMOS[1][0]),good=path.join(profile,"local-score.json");fs.writeFileSync(good,bytes);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#preflight-file"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 async function enter(x){await evaluate('document.querySelector("#source-preflight input[maxlength]").focus()');await call("Input.insertText",{text:x});}
 await enter("0".repeat(64));await evaluate(button("Review native receipt"));await until(()=>evaluate('document.querySelector("#source-preflight [role=alert]")?.innerText.includes("mismatch")'),"wrong pin reject");
 await evaluate('document.querySelector("#source-preflight input[maxlength]").select()');await enter(hash(bytes));await evaluate(button("Review native receipt"));await until(()=>evaluate('!!document.querySelector("#source-preflight select")'),"native review");
 assert(await evaluate('document.querySelector("#source-preflight").innerText.includes("Family mismatch")'));
 assert(await evaluate('Array.from(document.querySelectorAll("#source-preflight a")).some(a=>a.getAttribute("href")==="/quantai/app/forecast/")&&Array.from(document.querySelectorAll("#source-preflight a")).some(a=>a.getAttribute("href")==="/quantai/app/validate/")'));
 await evaluate('document.querySelector("#source-preflight select").focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});await until(()=>evaluate('document.querySelector("#source-preflight select").value==="metadata"&&document.querySelectorAll("#source-preflight article").length===1'),"keyboard diagnostic filter");
 const full=(await v.reviewPreflight(bytes,hash(bytes))).diagnostics;
 assert(full.length>1);
 await call("Emulation.setEmulatedMedia",{media:"print"});
 assert(await evaluate('document.querySelector("#source-preflight").innerText.includes('+JSON.stringify(full[0].code.replace(/_/g," "))+')'),"filtered print omitted an admitted diagnostic");
 assert(await evaluate('document.querySelector("#source-preflight").innerText.includes('+JSON.stringify(full.at(-1).code.replace(/_/g," "))+')'),"print omitted last diagnostic");
 assert(await evaluate('getComputedStyle(document.querySelector("#preflight-screen-diagnostics")).display==="none"&&getComputedStyle(document.querySelector("#preflight-print-diagnostics")).display!=="none"'));
 assert.equal(await evaluate('document.querySelector("#preflight-print-diagnostics > ol").children.length'),full.length);
 for(const d of full)assert(await evaluate('document.querySelector("#preflight-print-diagnostics").innerText.includes('+JSON.stringify(d.code.replace(/_/g," "))+')'));
 assert(await evaluate('document.querySelector("#preflight-print-diagnostics").innerText.includes("all sections; screen filters ignored")'));

 await call("Emulation.setEmulatedMedia",{media:"screen"});
 assert(await evaluate('getComputedStyle(document.querySelector("#preflight-print-diagnostics")).display==="none"&&document.querySelector("#source-preflight select").value==="metadata"&&document.querySelectorAll("#source-preflight article").length===1'));
 await evaluate(button("Show all diagnostics"));await until(()=>evaluate('document.querySelector("#source-preflight select").value==="all"'),"reset filter");
 assert.equal(await evaluate('document.querySelectorAll("#source-preflight article").length'),full.length);
 await evaluate('document.querySelector("#source-preflight select").focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});await until(()=>evaluate('document.querySelector("#source-preflight select").value==="metadata"'),"filter restored for export");


 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});const output=path.join(downloadDir,"quantai-preflight-redacted.json");
 const expected=await v.preflightExport(await v.reviewPreflight(bytes,hash(bytes)),"local_receipt"),completed=()=>fs.existsSync(output)&&fs.statSync(output).size>=Buffer.byteLength(expected,"utf8");await evaluate(button("Download redacted JSON"));await until(completed,"redacted export bytes");const first=fs.readFileSync(output,"utf8");assert.equal(first,expected);fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download redacted JSON"));await until(completed,"repeat export bytes");assert.equal(fs.readFileSync(output,"utf8"),first);
 for(const width of [320,390,768,1280,1536]){await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width<768});assert(await evaluate("document.documentElement.scrollWidth<="+(width+2)+"&&window.innerWidth<="+(width+2)));}
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('!document.querySelector("#source-preflight select")'),"clear");
 await evaluate('Array.from(document.querySelectorAll("#source-preflight button")).find(x=>x.textContent.includes("Generated wrong-family example")).focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",windowsVirtualKeyCode:32,text:" "});await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});await until(()=>evaluate('!!document.querySelector("#source-preflight select")'),"keyboard generated review");
 await evaluate(button("Clear / cancel"));await evaluate(button("Generated parser-ready example"));await until(()=>evaluate('document.querySelector("#source-preflight").innerText.includes("preflight ready for designated native validation")'),"ready generated parser-only");await call("Emulation.setEmulatedMedia",{media:"print"});assert(await evaluate('document.querySelector("#preflight-print-diagnostics").innerText.includes("Full diagnostic list: 0")&&document.querySelector("#preflight-print-diagnostics").innerText.includes("Actual validation has not been performed")'));await call("Emulation.setEmulatedMedia",{media:"screen"});await evaluate(button("Clear / cancel"));await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(v.PF_DEMOS[1][0])+'],"local-score-drop.json",{type:"application/json"}));document.querySelector("#preflight-file").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');await enter(hash(bytes));await evaluate(button("Review native receipt"));await until(()=>evaluate('!!document.querySelector("#source-preflight select")'),"drop review");
 await evaluate(button("Clear / cancel"));assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),storage);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390/1280/1536 offline Chrome: file pin retry, keyboard-generated review, drop, deterministic export, clear, zero HTTP/storage/overflow.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
