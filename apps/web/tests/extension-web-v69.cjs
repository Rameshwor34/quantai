// M2545–2552: existing forecast paired support, uncertainty and calibration interpretation.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_FORECAST_WEB_CORE||web,rel);
 const js=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(js,file);cache.set(name,m.exports);return m.exports;
}
const v=load("externalForecastValidation"),interpret=load("forecastInterpretation").forecastInterpretation,enc=s=>new TextEncoder().encode(s);
const standard={horizon_minutes:60,as_of_utc:"2024-01-01T04:00:00Z",block_length_issue_clusters:2};
const hand=v.FORECAST_HEADER+"\n"+
"SYN_A,2024-01-01T00:00:00Z,2024-01-01T01:00:00Z,2024-01-01T01:00:00Z,1,0.8,0.5\n"+
"SYN_B,2024-01-01T00:00:00Z,2024-01-01T01:00:00Z,2024-01-01T01:00:00Z,0,0.3,0.4\n"+
"SYN_A,2024-01-01T02:00:00Z,2024-01-01T03:00:00Z,2024-01-01T05:00:00Z,1,0.9,0.1\n"+
"SYN_A,2024-01-01T03:00:00Z,2024-01-01T04:00:00Z,2024-01-01T04:00:00Z,0,,0.8\n"+
"SYN_A,2024-01-01T04:00:00Z,2024-01-01T05:00:00Z,,,0.4,\n";
const demo=new TextDecoder().decode(v.demoForecastBytes());
async function run(){
 const h=await v.validateForecastCsv(enc(hand),standard),q=interpret(h);
 assert.deepEqual(q.share.map(x=>x.count),[2,0,1,0]);assert.deepEqual(q.share.map(x=>x.share),[2/3,0,1/3,0]);
 assert.equal(q.total,3);assert.equal(q.clusterReady,false);assert.equal(q.brier,null);assert.equal(q.log,null);
 assert.equal(q.bins[8].model.count,1);assert.equal(q.bins[8].baseline.count,0);assert.equal(q.bins[8].baseline.mean_probability,null);
 const g=await v.validateForecastCsv(v.demoForecastBytes(),v.DEMO_FORECAST_DECLARATION),before=await v.forecastBrowserReceipt(g),d=interpret(g);
 assert.equal(d.clusterReady,true);assert.equal(d.gates[2].required,950);
 assert.equal(d.brier.point,g.paired.brier_gap_model_minus_baseline);assert.equal(d.log.lower,g.uncertainty.clipped_log_gap_interval[0]);
 for(const x of [d.brier,d.log])assert(x.left<=x.right&&x.left>=0&&x.right<=100&&x.estimate>=0&&x.estimate<=100);
 assert.equal(await v.forecastBrowserReceipt(g),before);
 const empty=await v.validateForecastCsv(enc(v.FORECAST_HEADER+"\n"+hand.split("\n").at(-2)+"\n"),standard),e=interpret(empty);
 assert(e.share.every(s=>s.share===null));assert(e.skillReason.includes("No eligible row"));
 const zero=structuredClone(g);zero.uncertainty.brier_gap_interval=[0,0];zero.paired.brier_gap_model_minus_baseline=0;assert.equal(interpret(zero).brier.estimate,50);
 const bad=structuredClone(g);bad.coverage.eligible_label_support.joint++;assert.throws(()=>interpret(bad),/reconcile/);
 const swapped=structuredClone(g);swapped.uncertainty.brier_gap_interval=[1,-1];assert.throws(()=>interpret(swapped),/Invalid/);
 const sparse=structuredClone(g);sparse.uncertainty.status="withheld_insufficient_valid_draws";sparse.uncertainty.valid_draws=949;sparse.uncertainty.brier_gap_interval=null;sparse.uncertainty.clipped_log_gap_interval=null;assert.equal(interpret(sparse).brier,null);assert(interpret(sparse).uncertaintyReason.includes("Too few"));
 for(const s of ["withheld_zero_or_rounded_zero_baseline","withheld_nonfinite_ratio"]){const x=structuredClone(g);x.paired.brier_skill_status=s;assert(interpret(x).skillReason.includes(s.includes("zero")?"denominator":"nonfinite"));}
 console.log("Forecast support, exact bins, empty/withheld/zero/sparse gates, hostile reconciliation, immutable receipt and signed scale passed.");
}

async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-forecast-v69-"));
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
 function compare(actual,expected){
  if(typeof actual==="number"&&typeof expected==="number"){assert(Math.abs(actual-expected)<=1e-10*Math.max(1,Math.abs(expected)));return;}
  if(actual&&expected&&typeof actual==="object"&&typeof expected==="object"){
   assert.deepEqual(Object.keys(actual).sort(),Object.keys(expected).sort());for(const k of Object.keys(actual))compare(actual[k],expected[k]);return;
  }
  assert.equal(actual,expected);
 }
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
  const button=label=>"Array.from(document.querySelectorAll('#forecast-validation button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
  await call("Page.enable");await call("DOM.enable");await call("Network.enable");
  await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
  await call("Page.navigate",{url:origin+base+"forecast/"});
  await until(()=>evaluate('document.querySelector("#forecast-csv")?.disabled===true&&typeof crypto.subtle.digest==="function"'),"initial declarations");
  await pause(1400);assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
  const persistentBefore=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');
  await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
  await evaluate(button("Try generated demo"));
  await until(()=>evaluate('document.querySelector("#forecast-report")?.innerText.includes("descriptive_percentile_only")'),"offline generated fixture");
  assert(await evaluate('document.querySelector("#forecast-report").innerText.includes("1000 / 1000")'));assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
  assert(await evaluate('document.querySelectorAll("#forecast-report svg").length===2'));
  for(const width of [320,390,768,1280,1536]){
   await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width<768});
   await pause(200);assert(await evaluate("document.documentElement.scrollWidth<= "+(width+2)+" && window.innerWidth<= "+(width+2)));
  }
  assert(await evaluate('document.querySelector("#forecast-report").innerText.includes("Eligible-label support partition")'));
  await evaluate('document.querySelector("#forecast-bin").focus()');
  await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
  await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
  await until(()=>evaluate('document.querySelector("#forecast-bin").value==="9"'),"keyboard bin selection");
  assert(await evaluate('document.querySelector("#forecast-bin").parentElement.innerText.includes("can place different rows")'));
  const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);
  await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
  const output=path.join(downloadDir,"quantai-forecast-validation-browser.json");
  await evaluate(button("Download aggregate JSON"));await until(()=>fs.existsSync(output),"aggregate export");
  const first=fs.readFileSync(output,"utf8"),envelope=JSON.parse(first),expected=JSON.parse(await v.forecastBrowserReceipt(await v.validateForecastCsv(v.demoForecastBytes(),v.DEMO_FORECAST_DECLARATION)));
  compare(envelope.body,expected.body);assert.equal(envelope.body.input.sha256,v.DEMO_FORECAST_PIN);
  fs.renameSync(output,path.join(downloadDir,"first.json"));await evaluate(button("Download aggregate JSON"));await until(()=>fs.existsSync(output),"same-browser repeat");assert.equal(fs.readFileSync(output,"utf8"),first);
  await call("Emulation.setEmulatedMedia",{media:"print"});assert(await evaluate('getComputedStyle(document.querySelector("#forecast-csv").closest(".print\\\\:hidden")).display==="none"'));assert(await evaluate('getComputedStyle(document.querySelector("#forecast-report")).display!=="none"'));
  await call("Emulation.setEmulatedMedia",{media:"screen"});
  // Native keyboard edit changes the declared block length and discards the previous report.
  await evaluate('document.querySelector("[aria-label=\\"Block length issue groups\\"]").focus()');
  await call("Input.dispatchKeyEvent",{type:"keyDown",key:"Home",code:"Home",windowsVirtualKeyCode:36});
  await call("Input.dispatchKeyEvent",{type:"keyUp",key:"Home",code:"Home",windowsVirtualKeyCode:36});
  await call("Input.dispatchKeyEvent",{type:"keyDown",key:"Delete",code:"Delete",windowsVirtualKeyCode:46});
  await call("Input.dispatchKeyEvent",{type:"keyUp",key:"Delete",code:"Delete",windowsVirtualKeyCode:46});
  await call("Input.insertText",{text:"5"});
  await until(()=>evaluate('document.querySelector("[aria-label=\\"Block length issue groups\\"]").value==="5"&&!document.querySelector("#forecast-report")'),"keyboard declaration clears old result");
  const goodFile=path.join(profile,"synthetic-generated.csv"),badFile=path.join(profile,"synthetic-invalid.csv");
  fs.writeFileSync(goodFile,demo);fs.writeFileSync(badFile,demo.replace("0.85,0.45","1.000000000000000001,0.45"));
  const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#forecast-csv"})).nodeId;
  await call("DOM.setFileInputFiles",{nodeId:input,files:[badFile]});
  await until(()=>evaluate('document.querySelector("#forecast-validation [role=alert]")?.innerText.includes("No report retained")'),"exact decimal rejection");
  assert(await evaluate('!document.querySelector("#forecast-report")'));
  await call("DOM.setFileInputFiles",{nodeId:input,files:[goodFile]});await until(()=>evaluate('document.querySelector("#forecast-report")?.innerText.includes("withheld_small_sample")'),"native file retry and cluster withholding");
  assert(await evaluate('document.querySelector("#forecast-csv").files.length===0'));
  assert(await evaluate('document.querySelector("#forecast-report").innerText.includes("Interval withheld; no plot")'));
  await evaluate(button("Clear / cancel"));await until(()=>evaluate('!document.querySelector("#forecast-report")'),"clear");
  await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(demo)+'],"synthetic-drop.csv",{type:"text/csv"}));document.querySelector("#forecast-csv").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');
  await until(()=>evaluate('document.querySelector("#forecast-report")?.innerText.includes("withheld_small_sample")'),"drag/drop");
  await evaluate(button("Clear / cancel"));await until(()=>evaluate('!document.querySelector("#forecast-report")'),"clear after drop");
  assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),persistentBefore);
  assert.equal(requests.filter(r=>["Fetch","XHR"].includes(r.type)||r.method==="POST").length,0,JSON.stringify(requests));
  assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
  await call("Emulation.setDeviceMetricsOverride",{width:1536,height:900,deviceScaleFactor:1,mobile:false});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
  console.log("390px/1536px offline Chrome: generated uncertainty and calibration, native keyboard declaration reset, exact decimal fail closed and file retry, drop, print, repeat export, numeric Node parity, no upload/fetch/storage change passed.");
  await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}

run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
