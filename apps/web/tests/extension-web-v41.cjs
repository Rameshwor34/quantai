// M1521–1528: exact declared session native/browser and local offline interaction.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){if(cache.has(name))return cache.get(name);const f=path.join(web,"src","lib",name+".ts"),code=ts.transpileModule(fs.readFileSync(f,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText,m=new Module(f,module);m.filename=f;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,f);cache.set(name,m.exports);return m.exports;}
const v=load("privateSessionLedger"),canon=load("privateEvidenceDesk").deskCanonical,hash=x=>createHash("sha256").update(x).digest("hex"),enc=x=>new TextEncoder().encode(x),decode=x=>new TextDecoder().decode(x),doc=x=>JSON.parse(decode(x)),encode=x=>enc(JSON.stringify(x)),local={mode:"local_computed"},retro="retrospective_declared_rows_and_calendar",cap="capture_only",cut="2026-03-09T14:00:00Z";
async function run(){
 const {source,ledger}=v.sessionDemoBytes(),demo=await v.sessionDemo(),r=demo.receipt;
 assert.equal(hash(source),v.SESSION_SOURCE_PIN);assert.equal(hash(ledger),v.SESSION_LEDGER_PIN);
 assert.equal(hash(canon(r)+"\n"),"83c0669cc62334fb80528df0319c0410e8361e26a530308678ec23a1ee9cb3a0");
 assert.equal(r.coverage.available_cells_as_of,8);assert.equal(r.coverage.grid_cells,60);assert.equal(r.coverage.calendars[0].missing_cells_in_capture,48);assert.equal(r.coverage.calendars[2].overnight_utc_session_count,1);
 const admitted=[],fixtures=[],rejected=[];
 async function check(s,l,clock,asOf){const r=await v.validateSessionLedger(s,l,local,clock,asOf);admitted.push(r.receipt);fixtures.push({source:Buffer.from(s).toString("base64"),ledger:Buffer.from(l).toString("base64"),clock,asOf});return r.receipt;}
 await check(source,ledger,retro,cut);const early=await check(source,ledger,cap,"2026-03-11T12:00:00Z"),late=await check(source,ledger,cap,"2026-03-12T00:00:00Z");
 assert.equal(hash(canon(early)+"\n"),"08bacb2d9414eaf992debd5b14f5535bde5eef1390b8c56bf590381479398c93");assert.equal(hash(canon(late)+"\n"),"95cca3be25f20b59f53d167d2157ea8092260c42141adfd76bb11991088ccee6");
 assert.equal(early.coverage.available_cells_as_of,0);assert.equal(late.coverage.available_cells_as_of,12);assert.equal((await check(source,ledger,retro,"2026-03-09T14:05:00Z")).coverage.available_cells_as_of,9);
 const adjusted=doc(ledger);adjusted.instruments[0].price_basis="split_adjusted_capture_vintage";await check(source,encode(adjusted),cap,"2026-03-12T00:00:00Z");
 const future=doc(ledger),crypto=future.calendars[1];crypto.last_session_date="2026-03-12";for(const n of [11,12])crypto.sessions.push({session_id:"CR"+n,session_date:"2026-03-"+n,status:"open",open_utc:"2026-03-"+n+"T00:00:00Z",close_utc:"2026-03-"+(n+1)+"T00:00:00Z"});
 assert.equal((await check(source,encode(future),retro,cut)).coverage.calendars[1].uncompleted_cells_at_source_capture,2);
 await check(enc(decode(source).replace(/\n/g,"\r\n")),ledger,retro,cut);await check(source,ledger,retro,"2026-03-01T00:00:00Z");
 const special=doc(ledger);special.calendars[0].calendar_id="constructor";special.calendars[0].sessions[0].session_id="constructor";special.instruments[0].calendar_id="constructor";await check(source,encode(special),retro,cut);
 const sparse=enc(decode(source).split("\n").filter(x=>!x.startsWith("SYN_OV,")).join("\n"));await check(sparse,ledger,retro,cut);
 function reject(s,l,clock=retro,asOf=cut){rejected.push({source:Buffer.from(s).toString("base64"),ledger:Buffer.from(l).toString("base64"),clock,asOf});}
 for(const kind of ["holiday","weekend","wrong_grid","wrong_end","other_instrument","duplicate","out_of_order","pre_release","post_capture","high","volume"]){
  const lines=decode(source).split("\n"),idx=lines.findIndex(x=>x.startsWith("SYN_EQ,")),c=lines[idx].split(",");
  if(kind==="holiday")c.splice(1,3,"2026-03-10T14:30:00Z","2026-03-10T14:45:00Z","2026-03-10T14:46:00Z");
  else if(kind==="weekend")c.splice(1,3,"2026-03-07T14:30:00Z","2026-03-07T14:45:00Z","2026-03-07T14:46:00Z");
  else if(kind==="wrong_grid")c[1]="2026-03-06T14:31:00Z";else if(kind==="wrong_end")c[2]="2026-03-06T14:46:00Z";else if(kind==="other_instrument")c[0]="SYN_CR";else if(kind==="duplicate")lines.splice(idx,0,lines[idx]);else if(kind==="out_of_order")[lines[idx],lines[idx-1]]=[lines[idx-1],lines[idx]];else if(kind==="pre_release")c[3]=c[1];else if(kind==="post_capture")c[3]="2026-03-13T00:00:00Z";else if(kind==="high")c[5]="8";else c[8]="-1";
  if(kind!=="duplicate"&&kind!=="out_of_order")lines[idx]=c.join(",");reject(enc(lines.join("\n")),ledger);
 }
 for(const kind of ["missing_label","duplicate_label","duplicate_session","closed_has_open","overlap","invalid_duration","wrong_calendar","unknown_calendar","unaligned_interval","rights","timezone","unused_calendar","label_date"]){
  const d=doc(ledger),cal=d.calendars[0];if(kind==="missing_label")cal.sessions.splice(1,1);else if(kind==="duplicate_label")cal.sessions[1].session_date=cal.sessions[0].session_date;else if(kind==="duplicate_session")cal.sessions[1].session_id=cal.sessions[0].session_id;else if(kind==="closed_has_open")cal.sessions[1].open_utc="2026-03-07T14:30:00Z";else if(kind==="overlap"){cal.sessions[3].open_utc="2026-03-06T20:00:00Z";cal.sessions[3].close_utc="2026-03-06T23:00:00Z";}else if(kind==="invalid_duration")cal.sessions[0].close_utc="2026-03-08T21:00:00Z";else if(kind==="wrong_calendar")d.instruments[0].calendar_id="SYN_CRYPTO_CAL";else if(kind==="unknown_calendar")d.instruments[0].calendar_id="UNKNOWN";else if(kind==="unaligned_interval")d.instruments[0].interval="1h";else if(kind==="rights")d.calendar_authorization="unknown";else if(kind==="timezone")d.timezone="America/New_York";else if(kind==="unused_calendar")d.calendars.push({...cal,calendar_id:"EXTRA"});else{cal.sessions[3].open_utc="2026-03-25T13:30:00Z";cal.sessions[3].close_utc="2026-03-25T20:00:00Z";}reject(source,encode(d));
 }
 reject(source,encode(adjusted));reject(source,enc(decode(ledger).replace('"schema":','"schema":null,"schema":')));reject(source,ledger,retro,"0000-01-01T00:00:00Z");reject(enc(decode(source).replace("\n","\r\n")),ledger);reject(enc(""),ledger);
 const swap=doc(ledger);swap.instruments[0].calendar_id="SYN_CRYPTO_CAL";swap.instruments[1].calendar_id="SYN_EQUITY_CAL";swap.instruments[1].interval="15m";reject(source,encode(swap));
 for(const x of rejected)await assert.rejects(v.validateSessionLedger(Buffer.from(x.source,"base64"),Buffer.from(x.ledger,"base64"),local,x.clock,x.asOf));
 await assert.rejects(v.validateSessionLedger(source,ledger,{mode:"supplied",source:"0".repeat(64),ledger:v.SESSION_LEDGER_PIN},retro,cut));
 await assert.rejects(v.validateSessionLedger(new Uint8Array(v.SESSION_SOURCE_MAX+1),ledger,local,retro,cut));await assert.rejects(v.validateSessionLedger(source,new Uint8Array(v.SESSION_LEDGER_MAX+1),local,retro,cut));
 const redacted=await v.redactedSessionReceipt(demo,"generated_demo"),summary=JSON.parse(redacted);assert.equal(summary.content_sha256,hash(canon(summary.body)));assert.equal(redacted,await v.redactedSessionReceipt(demo,"generated_demo"));for(const bad of ["SYN_EQ","SYN_CRYPTO_CAL","OV9","USD","JPY","2026-","calendar_capture_utc",v.SESSION_SOURCE_PIN,v.SESSION_LEDGER_PIN])assert(!redacted.includes(bad),bad);
 if(process.argv.includes("--parity")){console.log(JSON.stringify({admitted,fixtures,rejected}));return;}
 console.log(admitted.length+" exact native-shaped receipts; "+(rejected.length+3)+" negative inputs; deterministic redacted repeat.");
}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-session-v41-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#private-session-ledger button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"session-ledger/"});
 await until(()=>evaluate('!!document.querySelector("#session-source")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 const persistentBefore=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');
 await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 await evaluate('Array.from(document.querySelectorAll("#private-session-ledger button")).find(b=>b.textContent.includes("Run generated example")).focus()');
 await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",windowsVirtualKeyCode:32,text:" "});await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
 const cell=(label,values)=>"Array.from(document.querySelectorAll('#private-session-ledger table tbody tr')).some(r=>r.querySelector('th')?.textContent==="+JSON.stringify(label)+"&&Array.from(r.querySelectorAll('td')).map(x=>x.textContent).join(',')==="+JSON.stringify(values.join(","))+")";
 await until(()=>evaluate(cell("available cells as of",[2,3,3])),"offline retrospective example");
 assert(await evaluate(cell("overnight utc session count",[0,5,1])));assert(await evaluate(cell("missing cells in capture",[48,0,0])));
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
 const output=path.join(downloadDir,"quantai-session-ledger-redacted-summary.json");await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"redacted export");
 const first=fs.readFileSync(output,"utf8");assert.equal(first,await v.redactedSessionReceipt(await v.sessionDemo(),"generated_demo"));fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download redacted JSON"));await until(()=>fs.existsSync(output),"repeat export");assert.equal(fs.readFileSync(output,"utf8"),first);
 await call("Emulation.setEmulatedMedia",{media:"print"});assert(await evaluate('getComputedStyle(document.querySelector("#session-private-detail")).display==="none"'));await call("Emulation.setEmulatedMedia",{media:"screen"});
 async function select(selector,value){await evaluate('(()=>{const s=document.querySelector('+JSON.stringify(selector)+');s.value='+JSON.stringify(value)+';s.dispatchEvent(new Event("change",{bubbles:true}));return true})()');}
 async function enter(selector,x){await evaluate('document.querySelector('+JSON.stringify(selector)+').focus()');await call("Input.insertText",{text:x});}
 await select("#session-clock","capture_only");await enter("#session-asof","2026-03-11T12:00:00Z");await evaluate(button("Run generated example"));
 await until(()=>evaluate(cell("available cells as of",[0,0,0])),"capture withheld pending calendar");assert(await evaluate('document.querySelector("#private-session-ledger article").innerText.includes("support withheld")'));
 await evaluate('document.querySelector("#session-asof").select()');await enter("#session-asof","2026-03-12T00:00:00Z");await evaluate(button("Run generated example"));await until(()=>evaluate(cell("available cells as of",[4,5,3])),"both captures available");
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('!document.querySelector("#session-private-detail")'),"clear");
 const {source,ledger}=v.sessionDemoBytes(),good=path.join(profile,"synthetic-session.csv");fs.writeFileSync(good,source);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#session-source"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(decode(ledger))+'],"synthetic-ledger.json",{type:"application/json"}));document.querySelector("#session-ledger").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');
 await select("#private-session-ledger select[aria-label='File identity mode']","supplied");await until(()=>evaluate('!!document.querySelector("#session-pin-source")'),"dual pins");
 await select("#session-clock","retrospective_declared_rows_and_calendar");await enter("#session-asof",cut);await enter("#session-pin-source","0".repeat(64));await enter("#session-pin-ledger",hash(ledger));
 await evaluate('document.querySelector("#private-session-ledger input[type=checkbox]").click()');await evaluate(button("Audit session support"));
 await until(()=>evaluate('document.querySelector("#private-session-ledger [role=alert]")?.innerText.includes("do not match")'),"bad pin");assert(await evaluate('!document.querySelector("#session-private-detail")'));
 await evaluate('document.querySelector("#session-pin-source").select()');await enter("#session-pin-source",hash(source));await evaluate(button("Audit session support"));await until(()=>evaluate(cell("available cells as of",[2,3,3])),"dual pin retry");
 await call("Emulation.setDeviceMetricsOverride",{width:1536,height:900,deviceScaleFactor:1,mobile:false});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 await evaluate(button("Clear / cancel"));assert(await evaluate('!document.querySelector("#session-private-detail")'));assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),persistentBefore);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390px/1536px offline Chrome: keyboard demo, mixed grid support and overnight, dual capture withheld/available, dual file/drop, pin retry, repeat redacted JSON, print privacy, clear, zero HTTP/storage changes passed.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
