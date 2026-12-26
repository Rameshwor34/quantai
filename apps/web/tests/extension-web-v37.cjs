// M1401–1408 exact browser/native OHLCV support parity with generated fixtures only.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){if(cache.has(name))return cache.get(name);const f=path.join(web,"src","lib",name+".ts"),code=ts.transpileModule(fs.readFileSync(f,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText,m=new Module(f,module);m.filename=f;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,f);cache.set(name,m.exports);return m.exports;}
const v=load("privateMarketIntake"),canon=load("privateEvidenceDesk").deskCanonical,hash=x=>createHash("sha256").update(x).digest("hex"),enc=x=>new TextEncoder().encode(x),decode=x=>new TextDecoder().decode(x),meta=x=>JSON.parse(decode(x)),encode=x=>enc(JSON.stringify(x)),local={mode:"local_computed"},retro="retrospective_declared_row_availability",cap="capture_only",cut="2026-01-03T12:00:00Z",capture="2026-01-06T00:00:00Z";
async function run(){
 const {csv,metadata}=v.marketDemoBytes(),demo=await v.marketDemo(),r=demo.receipt;
 assert.equal(hash(csv),v.MARKET_CSV_PIN);assert.equal(hash(metadata),v.MARKET_META_PIN);assert.equal(hash(canon(r)+"\n"),"994cb2ebdb824242409714d1ba42979642893edec436456cc7d11af9f06633ea");
 assert.equal(r.coverage.available_cells_as_of,2);assert.equal(r.coverage.missing_cells_in_capture,2);assert.equal(r.coverage.completed_but_unavailable_cells_as_of,1);
 const admitted=[],fixtures=[],rejected=[];
 async function check(c,m,clock,asOf){const result=await v.validateMarketIntake(c,m,local,clock,asOf);admitted.push(result.receipt);fixtures.push({csv:Buffer.from(c).toString("base64"),metadata:Buffer.from(m).toString("base64"),clock,asOf});return result.receipt;}
 await check(csv,metadata,retro,cut);const early=await check(csv,metadata,cap,cut),late=await check(csv,metadata,cap,capture);
 assert.equal(hash(canon(early)+"\n"),"556e2cadecf1a1aeb8cd68b60c8ddc7344017b5d52dbedea324683545a4e3d1c");assert.equal(hash(canon(late)+"\n"),"8fe281e7bf51c02f9d901c7e9a83f99faf50d172f38027cf36442472053e3ba4");
 assert.equal(early.coverage.available_cells_as_of,0);assert.equal(late.coverage.available_cells_as_of,6);
 await check(csv,metadata,retro,"2026-01-04T01:59:59Z");await check(csv,metadata,retro,"2026-01-04T02:00:00Z");
 const adjusted=meta(metadata);adjusted.price_basis="split_adjusted_capture_vintage";await check(csv,encode(adjusted),cap,capture);
 const weekdays=meta(metadata);weekdays.calendar="utc_weekday_daily_grid";const weekdayCsv=enc(decode(csv).split("\n").slice(0,4).join("\n")+"\n");await check(weekdayCsv,encode(weekdays),retro,capture);
 const intraday=meta(metadata);intraday.interval="5m";intraday.grid_end_exclusive_utc="2026-01-01T00:15:00Z";const intra=enc(decode(csv).split("\n")[0]+"\nSYN_A,2026-01-01T00:00:00Z,2026-01-01T00:05:00Z,2026-01-01T00:06:00Z,1,2,1,2,0\n");await check(intra,encode(intraday),retro,"2026-01-01T00:06:00Z");
 await check(enc(decode(csv).replace(/\n/g,"\r\n")),metadata,retro,cut);await check(csv,metadata,retro,"2025-12-31T00:00:00Z");
 const special=meta(metadata);special.instruments[0].instrument="constructor";const specialRows=decode(csv).trimEnd().split("\n"),head=specialRows.shift();const rows=specialRows.map(x=>x.replace(/^SYN_A,/,"constructor,")).sort((a,b)=>{const x=a.split(","),y=b.split(",");return x[1]<y[1]?-1:x[1]>y[1]?1:x[0]<y[0]?-1:1;});await check(enc(head+"\n"+rows.join("\n")+"\n"),encode(special),retro,cut);
 function reject(c,m,clock=retro,asOf=cut){rejected.push({csv:Buffer.from(c).toString("base64"),metadata:Buffer.from(m).toString("base64"),clock,asOf});}
 for(const [idx,bad] of [[0,"OTHER"],[1,"2026-01-01T00:01:00Z"],[1,"2026-01-01T00:00:00+00:00"],[1,"2026-02-30T00:00:00Z"],[2,"2026-01-02T00:01:00Z"],[3,"2026-01-01T23:59:59Z"],[3,"2026-01-07T00:00:00Z"],[4,"0"],[4,"13"],[5,"10"],[6,"11"],[7,"0"],[8,"-1"],[8,"1e3"],[8,"0.0000000000001"],[8,"1000000000000000"],[8,'"100"']]){const lines=decode(csv).split("\n"),cells=lines[1].split(",");cells[idx]=bad;lines[1]=cells.join(",");reject(enc(lines.join("\n")),metadata);}
 for(const [k,bad] of [["timezone","America/New_York"],["calendar","exchange"],["interval","2d"],["price_basis","undefined"],["source_authorization","unknown"],["grid_end_exclusive_utc","2026-01-05T00:01:00Z"],["captured_at_utc","2026-01-02T00:00:00Z"],["volume_basis","unknown"]]){const m=meta(metadata);m[k]=bad;reject(csv,encode(m));}
 reject(csv,encode(adjusted));reject(csv,enc(decode(metadata).replace('"schema":','"schema":null,"schema":')));reject(csv,metadata,retro,"0000-01-01T00:00:00Z");
 const duplicate=decode(csv).split("\n");duplicate.splice(2,0,duplicate[1]);reject(enc(duplicate.join("\n")),metadata);
 const reorder=decode(csv).split("\n");[reorder[1],reorder[2]]=[reorder[2],reorder[1]];reject(enc(reorder.join("\n")),metadata);
 reject(enc(decode(csv).replace("\n","\r\n")),metadata);reject(enc(decode(csv).replace("instrument,","symbol,")),metadata);reject(enc(""),metadata);
 for(const x of rejected)await assert.rejects(v.validateMarketIntake(Buffer.from(x.csv,"base64"),Buffer.from(x.metadata,"base64"),local,x.clock,x.asOf));
 await assert.rejects(v.validateMarketIntake(csv,metadata,{mode:"supplied",csv:"0".repeat(64),metadata:v.MARKET_META_PIN},retro,cut));
 await assert.rejects(v.validateMarketIntake(new Uint8Array(v.MARKET_CSV_MAX+1),metadata,local,retro,cut));await assert.rejects(v.validateMarketIntake(csv,new Uint8Array(v.MARKET_META_MAX+1),local,retro,cut));
 const text=await v.redactedMarketReceipt(demo,"generated_demo"),summary=JSON.parse(text);assert.equal(summary.content_sha256,hash(canon(summary.body)));assert.equal(text,await v.redactedMarketReceipt(demo,"generated_demo"));for(const bad of ["SYN_A","USD","JPY","2026-","price_currency","captured_at",v.MARKET_CSV_PIN,v.MARKET_META_PIN])assert(!text.includes(bad),bad);
 if(process.argv.includes("--parity")){console.log(JSON.stringify({admitted,fixtures,rejected}));return;}
 console.log(admitted.length+" exact native-shaped receipts; "+(rejected.length+3)+" negative inputs; deterministic redacted repeat.");
}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-market-v37-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#private-market-intake button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"market-intake/"});
 await until(()=>evaluate('!!document.querySelector("#market-csv")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);
 assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 const persistentBefore=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');
 await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 await evaluate('Array.from(document.querySelectorAll("#private-market-intake button")).find(b=>b.textContent.includes("Run generated example")).focus()');
 await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",windowsVirtualKeyCode:32,text:" "});await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
 const cell=(label,expected)=>"Array.from(document.querySelectorAll('#private-market-intake table tbody tr')).some(r=>r.querySelector('th')?.textContent==="+JSON.stringify(label)+"&&r.querySelector('td')?.textContent==="+JSON.stringify(String(expected))+")";
 await until(()=>evaluate(cell("available cells as of",2)),"offline retrospective example");
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
 const output=path.join(downloadDir,"quantai-market-intake-redacted-summary.json");
 await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"redacted export");
 const first=fs.readFileSync(output,"utf8");assert.equal(first,await v.redactedMarketReceipt(await v.marketDemo(),"generated_demo"));fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"repeat export");assert.equal(fs.readFileSync(output,"utf8"),first);
 await call("Emulation.setEmulatedMedia",{media:"print"});assert(await evaluate('getComputedStyle(document.querySelector("#market-private-detail")).display==="none"'));await call("Emulation.setEmulatedMedia",{media:"screen"});
 async function select(selector,value){await evaluate('(()=>{const s=document.querySelector('+JSON.stringify(selector)+');s.value='+JSON.stringify(value)+';s.dispatchEvent(new Event("change",{bubbles:true}));return true})()');}
 await select("#market-clock","capture_only");await evaluate(button("Run generated example"));
 await until(()=>evaluate(cell("available cells as of",0)),"offline capture withheld");assert(await evaluate('document.querySelector("#private-market-intake article").innerText.includes("support withheld")'));
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('!document.querySelector("#market-private-detail")'),"clear");
 const {csv,metadata}=v.marketDemoBytes(),good=path.join(profile,"synthetic-market.csv");fs.writeFileSync(good,csv);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#market-csv"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(decode(metadata))+'],"synthetic-meta.json",{type:"application/json"}));document.querySelector("#market-metadata").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');
 await select("#private-market-intake select[aria-label='File identity mode']","supplied");await until(()=>evaluate('!!document.querySelector("#market-pin-csv")'),"dual pins");
 await select("#market-clock","retrospective_declared_row_availability");
 async function enter(selector,x){await evaluate('document.querySelector('+JSON.stringify(selector)+').focus()');await call("Input.insertText",{text:x});}
 await enter("#market-asof",cut);await enter("#market-pin-csv","0".repeat(64));await enter("#market-pin-metadata",hash(metadata));await evaluate('document.querySelector("#private-market-intake input[type=checkbox]").click()');await evaluate(button("Audit market support"));
 await until(()=>evaluate('document.querySelector("#private-market-intake [role=alert]")?.innerText.includes("do not match")'),"bad pin");assert(await evaluate('!document.querySelector("#market-private-detail")'));
 await evaluate('document.querySelector("#market-pin-csv").select()');await enter("#market-pin-csv",hash(csv));await evaluate(button("Audit market support"));await until(()=>evaluate(cell("available cells as of",2)),"dual pin retry");
 await call("Emulation.setDeviceMetricsOverride",{width:1536,height:900,deviceScaleFactor:1,mobile:false});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 await evaluate(button("Clear / cancel"));assert(await evaluate('!document.querySelector("#market-private-detail")'));assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),persistentBefore);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390px/1536px offline Chrome: keyboard demo, clock withheld, dual file/drop, pin retry, repeat redacted JSON, print privacy, clear, zero HTTP/storage changes passed.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
