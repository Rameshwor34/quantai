// M1609–1616: exact private portfolio tables browser/native parity and offline proof.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){if(cache.has(name))return cache.get(name);const f=path.join(web,"src","lib",name+".ts"),code=ts.transpileModule(fs.readFileSync(f,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText,m=new Module(f,module);m.filename=f;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,f);cache.set(name,m.exports);return m.exports;}
const v=load("privatePortfolioTables"),canon=load("privateEvidenceDesk").deskCanonical,hash=x=>createHash("sha256").update(x).digest("hex"),enc=x=>new TextEncoder().encode(x),decode=x=>new TextDecoder().decode(x),json=x=>JSON.parse(decode(x)),encode=x=>enc(JSON.stringify(x)),local={mode:"local_computed"};
async function run(){
 const {tableAdmission,valuationBlockers}=load("portfolioTableAdmission"),d=v.tableDemoBytes("csv_tables");
 const sizes={config:d.config.length,...Object.fromEntries(Object.entries(d.inputs).map(([k,b])=>[k,b.length]))};
 const pins={config:v.TABLE_DEMO_PINS.config,...Object.fromEntries(v.TABLE_NAMES.map(k=>[k,v.TABLE_DEMO_PINS[k]]))};
 let q=tableAdmission("csv_tables",sizes,"supplied",{},true);assert.equal(q.ready,false);assert(q.rows.every(x=>!x.pinReady));
 q=tableAdmission("csv_tables",sizes,"supplied",pins,true);assert.equal(q.ready,true);
 for(const [p,c] of [[{...pins,cash:undefined},true],[{...pins,cash:"A".repeat(64)},true],[pins,false]])assert.equal(tableAdmission("csv_tables",sizes,"supplied",p,c).ready,false);
 assert.equal(tableAdmission("csv_tables",sizes,"local_computed",{},true).ready,true);
 let too={...sizes,...Object.fromEntries(v.TABLE_NAMES.map(k=>[k,v.TABLE_MAX]))};q=tableAdmission("csv_tables",too,"local_computed",{},true);assert.equal(q.total,5*v.TABLE_MAX);assert.equal(q.ready,false);assert.equal(q.totalReady,false);
 assert.equal(tableAdmission("native_json",{config:1,native_json:v.TABLE_TOTAL_MAX},"local_computed",{},true).ready,true);
 assert.equal(tableAdmission("native_json",{config:0,native_json:1},"local_computed",{},true).ready,false);
 const demo=await v.portfolioTableDemo(),before=await v.redactedPortfolioTableReceipt(demo,"generated_demo");
 assert(valuationBlockers(demo).every(x=>x.count===0));
 const native=v.tableDemoBytes("native_json"),missing=json(native.inputs.native_json);missing.positions[0].mark=null;
 const bad=await v.validatePortfolioTables({native_json:enc(canon(missing)+"\n")},native.config,"native_json",{mode:"local_computed"});
 assert.equal(bad.receipt.native_aggregate,null);assert.equal(valuationBlockers(bad)[0].count,1);
 assert(!JSON.stringify(valuationBlockers(bad)).includes("SYN-"));assert.equal(await v.redactedPortfolioTableReceipt(demo,"generated_demo"),before);
 console.log("Table admission exact role caps and combined budget, absent pins/uppercase/invalid declarations, withheld reason counts, unchanged receipt passed.");
}

async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-portfolio-table-v72-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#private-portfolio-tables button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"portfolio-tables/"});
 await until(()=>evaluate('!!document.querySelector("#portfolio-table-config")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 const persistentBefore=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');
 await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 await evaluate('Array.from(document.querySelectorAll("#private-portfolio-tables button")).find(b=>b.textContent.includes("Run generated example")).focus()');
 await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",windowsVirtualKeyCode:32,text:" "});await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
 await until(()=>evaluate('document.querySelector("#portfolio-table-private-values")?.innerText.includes("20700/1")'),"offline CSV demo exact NAV");
 assert(await evaluate('!Array.from(document.querySelectorAll("#private-portfolio-tables button")).some(b=>b.textContent.includes("Download normalized"))'));
 for(const width of [320,390,768,1280,1536]){
  await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width<768});await pause(180);
  assert(await evaluate("document.documentElement.scrollWidth<= "+(width+2)+" && window.innerWidth<= "+(width+2)));
 }
 assert(await evaluate('document.querySelector("#portfolio-table-admission").innerText.includes("0 of 6 files selected")'));
 await evaluate('Array.from(document.querySelectorAll("#portfolio-table-admission button")).find(b=>b.textContent.includes("Go to file picker")).focus()');
 await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",windowsVirtualKeyCode:32,text:" "});await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
 await until(()=>evaluate('document.activeElement.id==="portfolio-table-config"'),"keyboard focus missing file");

 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
 const output=path.join(downloadDir,"quantai-portfolio-tables-redacted-summary.json");await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"redacted export");
 const first=fs.readFileSync(output,"utf8");assert.equal(first,await v.redactedPortfolioTableReceipt(await v.portfolioTableDemo(),"generated_demo"));fs.renameSync(output,path.join(downloadDir,"first.json"));await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"repeat export");assert.equal(fs.readFileSync(output,"utf8"),first);
 await call("Emulation.setEmulatedMedia",{media:"print"});assert(await evaluate('getComputedStyle(document.querySelector("#portfolio-table-private-values")).display==="none"'));await call("Emulation.setEmulatedMedia",{media:"screen"});
 async function select(selector,value){await evaluate('(()=>{const s=document.querySelector('+JSON.stringify(selector)+');s.value='+JSON.stringify(value)+';s.dispatchEvent(new Event("change",{bubbles:true}));return true})()');}
 async function enter(selector,x){await evaluate('document.querySelector('+JSON.stringify(selector)+').focus()');await call("Input.insertText",{text:x});}
 await select("#portfolio-table-format","native_json");await until(()=>evaluate('!!document.querySelector("#portfolio-table-native_json")'),"native format");
 await evaluate('document.querySelector("#portfolio-table-retain").click()');await evaluate(button("Run generated example"));await until(()=>evaluate('document.querySelector("#portfolio-table-private-values")?.innerText.includes("20700/1")'),"native exact NAV");
 const normal=path.join(downloadDir,"quantai-private-normalized-portfolio.json");await evaluate(button("Download normalized private JSON"));await until(()=>fs.existsSync(normal),"explicit normalized source");assert.equal(hash(fs.readFileSync(normal)),"e96227e800930a224d8307eaa35fa6952d38be604f9290af467ffd2d49df8e1f");
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('!document.querySelector("#portfolio-table-private-values")'),"clear");
 const fixture=v.tableDemoBytes("native_json"),good=path.join(profile,"synthetic-native.json");fs.writeFileSync(good,fixture.inputs.native_json);
 const documentRoot=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:documentRoot.root.nodeId,selector:"#portfolio-table-native_json"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(decode(fixture.config))+'],"synthetic-config.json",{type:"application/json"}));document.querySelector("#portfolio-table-config").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');
 await select("#private-portfolio-tables select[aria-label='File identity mode']","supplied");await until(()=>evaluate('!!document.querySelector("#portfolio-table-pin-config")'),"explicit pins");
 await evaluate('document.querySelector("#private-portfolio-tables input[type=checkbox]:not(#portfolio-table-retain)").click()');
 assert(await evaluate('Array.from(document.querySelectorAll("#private-portfolio-tables button")).find(b=>b.textContent==="Normalize and value").disabled'));
 assert(await evaluate('document.querySelector("#portfolio-table-admission").innerText.includes("0 of 2 pin formats complete")'));
 await evaluate('document.querySelector("#private-portfolio-tables input[type=checkbox]:not(#portfolio-table-retain)").click()');

 await enter("#portfolio-table-pin-config","0".repeat(64));await enter("#portfolio-table-pin-native_json",hash(fixture.inputs.native_json));
 await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(decode(fixture.config))+'],"synthetic-config-replacement.json",{type:"application/json"}));document.querySelector("#portfolio-table-config").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');
 await until(()=>evaluate('document.querySelector("#portfolio-table-pin-config").value===""&&document.querySelector("#portfolio-table-pin-native_json").value.length===64'),"replacement clears only old associated pin");
 await enter("#portfolio-table-pin-config","0".repeat(64));

 await evaluate('document.querySelector("#private-portfolio-tables input[type=checkbox]:not(#portfolio-table-retain)").click()');await evaluate(button("Normalize and value"));
 await until(()=>evaluate('document.querySelector("#private-portfolio-tables [role=alert]")?.innerText.includes("does not match")'),"bad config pin");assert(await evaluate('!document.querySelector("#portfolio-table-private-values")'));
 await evaluate('document.querySelector("#portfolio-table-pin-config").select()');await enter("#portfolio-table-pin-config",hash(fixture.config));await evaluate(button("Normalize and value"));
 await until(()=>evaluate('document.querySelector("#portfolio-table-private-values")?.innerText.includes("20700/1")'),"pin retry");
 await evaluate(button("Clear / cancel"));
 const missing=json(fixture.inputs.native_json);missing.positions[0].mark=null;
 for(const [sel,text,name] of [["#portfolio-table-native_json",JSON.stringify(missing),"missing.json"],["#portfolio-table-config",decode(fixture.config),"config.json"]])await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(text)+'],'+JSON.stringify(name)+',{type:"application/json"}));document.querySelector('+JSON.stringify(sel)+').parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');
 await select("#private-portfolio-tables select[aria-label='File identity mode']","local_computed");await evaluate('document.querySelector("#private-portfolio-tables input[type=checkbox]:not(#portfolio-table-retain)").click()');await evaluate(button("Normalize and value"));
 await until(()=>evaluate('document.querySelector("#private-portfolio-tables article")?.innerText.includes("all financial aggregates withheld")'),"incomplete withheld");
 assert(await evaluate('document.querySelector("#private-portfolio-tables").innerText.includes("Absent position marks: 1")'));assert(await evaluate('!document.querySelector("#portfolio-table-private-values")'));
 await call("Emulation.setDeviceMetricsOverride",{width:1536,height:900,deviceScaleFactor:1,mobile:false});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 await evaluate(button("Clear / cancel"));assert(await evaluate('!document.querySelector("#private-portfolio-tables article")'));assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),persistentBefore);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390px/1536px offline Chrome: keyboard CSV demo, native JSON demo exact NAV, opt-in normalized download, file/drop, bad pin retry, incomplete withheld, repeat redacted JSON, print privacy, clear, zero HTTP/storage changes passed.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
