// M1609–1616: exact private portfolio tables browser/native parity and offline proof.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){if(cache.has(name))return cache.get(name);const f=path.join(web,"src","lib",name+".ts"),code=ts.transpileModule(fs.readFileSync(f,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText,m=new Module(f,module);m.filename=f;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,f);cache.set(name,m.exports);return m.exports;}
const v=load("privatePortfolioTables"),canon=load("privateEvidenceDesk").deskCanonical,hash=x=>createHash("sha256").update(x).digest("hex"),enc=x=>new TextEncoder().encode(x),decode=x=>new TextDecoder().decode(x),json=x=>JSON.parse(decode(x)),encode=x=>enc(JSON.stringify(x)),local={mode:"local_computed"};
async function run(){
 const csv=v.tableDemoBytes("csv_tables"),native=v.tableDemoBytes("native_json"),demo=await v.portfolioTableDemo(),r=demo.receipt;
 assert.equal(hash(csv.config),v.TABLE_DEMO_PINS.config);for(const [k,b] of Object.entries(csv.inputs))assert.equal(hash(b),v.TABLE_DEMO_PINS[k]);
 assert.equal(hash(canon(r)+"\n"),"aa5149490560ee953ac56de7cb02aafa06086287ca36bff40f212d4d59d3dbfa");
 assert.equal(hash(demo.normalized),"e96227e800930a224d8307eaa35fa6952d38be604f9290af467ffd2d49df8e1f");assert.equal(r.native_receipt_sha256,"d991f1f75cfc9aca255af825b965acf3a6fbd77ba15c5ba622862d70f092e064");assert.equal(r.complete_portfolio.nav_base_minor.numerator,"20700");
 const admitted=[],fixtures=[],rejected=[];
 const pack=(inputs,config,format)=>({inputs:Object.fromEntries(Object.entries(inputs).map(([k,b])=>[k,Buffer.from(b).toString("base64")])),config:Buffer.from(config).toString("base64"),format});
 async function check(inputs,config,format){const value=await v.validatePortfolioTables(inputs,config,format,local);admitted.push({normalized:Buffer.from(value.normalized).toString("base64"),receipt:value.receipt});fixtures.push(pack(inputs,config,format));return value;}
 await check(csv.inputs,csv.config,"csv_tables");const n=await check(native.inputs,native.config,"native_json");assert.deepEqual(n.normalized,demo.normalized);assert.equal(hash(canon(n.receipt)+"\n"),"2123c3c30a896afa05b6eb7cfd44dfa7144e7ffdf621faa8181c8a1dc41f9558");
 const reversed=decode(csv.inputs.holdings).trimEnd().split("\n"),head=reversed.shift();const same=await check({...csv.inputs,holdings:enc(head+"\n"+reversed.reverse().join("\n")+"\n")},csv.config,"csv_tables");assert.deepEqual(same.normalized,demo.normalized);
 await check({...csv.inputs,cash:enc(decode(csv.inputs.cash).replace(/\n/g,"\r\n"))},csv.config,"csv_tables");
 const absent={...csv.inputs,marks:enc(decode(csv.inputs.marks).replace("SYN-EU,present,EUR,10.00,major_per_unit,2026-01-02T16:00:00Z,2026-01-02T16:15:00Z","SYN-EU,absent,,,,,"))};
 const a=await check(absent,csv.config,"csv_tables");assert.equal(a.receipt.native_aggregate,null);assert.equal(a.receipt.complete_portfolio.nav_base_minor,null);assert.equal(a.receipt.coverage.absent_mark_count,1);
 const nMissing=json(native.inputs.native_json);nMissing.positions[0].mark=null;const i=await check({native_json:enc(canon(nMissing)+"\n")},native.config,"native_json");assert.equal(hash(canon(i.receipt)+"\n"),"dc4d73e12cfe87c77a91f7f098c41f9f4828a5daaa5085093cd98fd8d207acb4");
 await check({...csv.inputs,marks:enc(decode(csv.inputs.marks).replaceAll("2026-01-02T16:00:00Z","2026-01-02T15:29:59Z"))},csv.config,"csv_tables");
 await check({...csv.inputs,fx:enc(decode(csv.inputs.fx).split("\n").slice(0,2).join("\n")+"\n")},csv.config,"csv_tables");
 await check({...csv.inputs,fx:enc(decode(csv.inputs.fx).replace("EUR,USD,1.2","EUR,USD,1.123"))},csv.config,"csv_tables");
 function reject(inputs,config,format="csv_tables"){rejected.push(pack(inputs,config,format));}
 for(const [key,old,bad] of [["currencies","CAD,2","CAD,02"],["currencies","CAD,2","CAD,5"],["cash","CAD,0\n",""],["cash","CAD,0","CAD,0\nCAD,0"],["cash","EUR,20.00","EUR,20.001"],["cash","EUR,20.00","EUR,-1"],["holdings","SYN-EU,EUR,1.5,0.5","SYN-EU,EUR,1.55,0.5"],["holdings","SYN-EU,EUR,1.5,0.5","SYN-EU,EUR,0,0.5"],["holdings","SYN-EU","SYN-GB"],["holdings","SYN-EU","syn-eu"],["holdings","SYN-EU,EUR","SYN-EU,XYZ"],["marks","SYN-EU,present","SYN-GB,present"],["marks","SYN-EU,present","UNKNOWN,present"],["marks","SYN-EU,present","SYN-EU,absent"],["marks","SYN-EU,present,EUR","SYN-EU,present,GBP"],["marks","10.00,major_per_unit","0.01,major_per_unit"],["marks","10.00,major_per_unit","10.00,major_per_lot"],["marks","2026-01-02T16:15:00Z","2026-01-02T16:31:00Z"],["fx","EUR,USD,1.2","EUR,USD,0"],["fx","EUR,USD,1.2","EUR,USD,1e1"],["fx","USD,GBP,0.8","USD,GBP,1.234567891234"],["fx","USD,GBP,0.8","USD,EUR,0.8"],["fx","EUR,USD,1.2","EUR,USD, 1.2"],["fx","EUR,USD,1.2",'EUR,USD,"1.2"']])reject({...csv.inputs,[key]:enc(decode(csv.inputs[key]).replaceAll(old,bad))},csv.config);
 reject({...csv.inputs,marks:enc(decode(csv.inputs.marks).split("\n").slice(0,3).join("\n")+"\n")},csv.config);
 reject({...csv.inputs,cash:enc(decode(csv.inputs.cash).replace("\n","\r\n"))},csv.config);
 for(const [k,bad] of [["source_authorization","unknown"],["snapshot_basis","cash_missing"],["mark_basis","guess"],["fx_basis","infer"],["holdings_at","2026-01-02T16:00:00Z"],["max_mark_age_seconds",true],["base_currency","XYZ"]]){const c=json(csv.config);c[k]=bad;reject(csv.inputs,encode(c));}
 const mismatch=json(native.inputs.native_json);mismatch.base_currency="GBP";reject({native_json:encode(mismatch)},native.config,"native_json");
 const missing=json(native.inputs.native_json);missing.cash.shift();reject({native_json:encode(missing)},native.config,"native_json");
 reject({native_json:enc(decode(native.inputs.native_json).replace('"schema":','"schema":null,"schema":'))},native.config,"native_json");
 reject(csv.inputs,enc(decode(csv.config).replace('"schema":','"schema":null,"schema":')));
 for(const t of rejected){const inputs=Object.fromEntries(Object.entries(t.inputs).map(([k,b])=>[k,Buffer.from(b,"base64")]));await assert.rejects(v.validatePortfolioTables(inputs,Buffer.from(t.config,"base64"),t.format,local));}
 await assert.rejects(v.validatePortfolioTables(csv.inputs,csv.config,"csv_tables",{mode:"supplied",config:"0".repeat(64),inputs:Object.fromEntries(v.TABLE_NAMES.map(k=>[k,v.TABLE_DEMO_PINS[k]]))}));
 await assert.rejects(v.validatePortfolioTables({...csv.inputs,cash:new Uint8Array(v.TABLE_MAX+1)},csv.config,"csv_tables",local));
 await assert.rejects(v.validatePortfolioTables(csv.inputs,new Uint8Array(v.TABLE_CONFIG_MAX+1),"csv_tables",local));
 const text=await v.redactedPortfolioTableReceipt(demo,"generated_demo"),summary=JSON.parse(text);assert.equal(summary.content_sha256,hash(canon(summary.body)));assert.equal(text,await v.redactedPortfolioTableReceipt(demo,"generated_demo"));
 for(const bad of ["SYN-EU","USD","EUR","20700","2026-","nav_base_minor","10.00",v.TABLE_DEMO_PINS.config])assert(!text.includes(bad),bad);
 if(process.argv.includes("--parity")){console.log(JSON.stringify({admitted,fixtures,rejected}));return;}
 console.log(admitted.length+" exact normalized/native adapter receipts; "+(rejected.length+3)+" negative inputs; deterministic redacted repeat.");
}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-portfolio-table-v45-"));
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
 await enter("#portfolio-table-pin-config","0".repeat(64));await enter("#portfolio-table-pin-native_json",hash(fixture.inputs.native_json));
 await evaluate('document.querySelector("#private-portfolio-tables input[type=checkbox]:not(#portfolio-table-retain)").click()');await evaluate(button("Normalize and value"));
 await until(()=>evaluate('document.querySelector("#private-portfolio-tables [role=alert]")?.innerText.includes("does not match")'),"bad config pin");assert(await evaluate('!document.querySelector("#portfolio-table-private-values")'));
 await evaluate('document.querySelector("#portfolio-table-pin-config").select()');await enter("#portfolio-table-pin-config",hash(fixture.config));await evaluate(button("Normalize and value"));
 await until(()=>evaluate('document.querySelector("#portfolio-table-private-values")?.innerText.includes("20700/1")'),"pin retry");
 await evaluate(button("Clear / cancel"));
 const missing=json(fixture.inputs.native_json);missing.positions[0].mark=null;
 for(const [sel,text,name] of [["#portfolio-table-native_json",JSON.stringify(missing),"missing.json"],["#portfolio-table-config",decode(fixture.config),"config.json"]])await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(text)+'],'+JSON.stringify(name)+',{type:"application/json"}));document.querySelector('+JSON.stringify(sel)+').parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');
 await select("#private-portfolio-tables select[aria-label='File identity mode']","local_computed");await evaluate('document.querySelector("#private-portfolio-tables input[type=checkbox]:not(#portfolio-table-retain)").click()');await evaluate(button("Normalize and value"));
 await until(()=>evaluate('document.querySelector("#private-portfolio-tables article")?.innerText.includes("all financial aggregates withheld")'),"incomplete withheld");assert(await evaluate('!document.querySelector("#portfolio-table-private-values")'));
 await call("Emulation.setDeviceMetricsOverride",{width:1536,height:900,deviceScaleFactor:1,mobile:false});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 await evaluate(button("Clear / cancel"));assert(await evaluate('!document.querySelector("#private-portfolio-tables article")'));assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),persistentBefore);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390px/1536px offline Chrome: keyboard CSV demo, native JSON demo exact NAV, opt-in normalized download, file/drop, bad pin retry, incomplete withheld, repeat redacted JSON, print privacy, clear, zero HTTP/storage changes passed.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
