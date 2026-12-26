// M1137–1144: private forecast admission, paired arithmetic and exact seeded cluster resampling.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_FORECAST_WEB_CORE||web,rel);
 const js=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(js,file);cache.set(name,m.exports);return m.exports;
}
const v=load("externalForecastValidation"),enc=s=>new TextEncoder().encode(s),head=v.FORECAST_HEADER+"\n";
const standard={horizon_minutes:60,as_of_utc:"2024-01-01T04:00:00Z",block_length_issue_clusters:2};
const hand=head+
"SYN_A,2024-01-01T00:00:00Z,2024-01-01T01:00:00Z,2024-01-01T01:00:00Z,1,0.8,0.5\n"+
"SYN_B,2024-01-01T00:00:00Z,2024-01-01T01:00:00Z,2024-01-01T01:00:00Z,0,0.3,0.4\n"+
"SYN_A,2024-01-01T02:00:00Z,2024-01-01T03:00:00Z,2024-01-01T05:00:00Z,1,0.9,0.1\n"+
"SYN_A,2024-01-01T03:00:00Z,2024-01-01T04:00:00Z,2024-01-01T04:00:00Z,0,,0.8\n"+
"SYN_A,2024-01-01T04:00:00Z,2024-01-01T05:00:00Z,,,0.4,\n";
const demo=new TextDecoder().decode(v.demoForecastBytes());
const tiny=(p)=>head+"SYN_A,2024-01-01T00:00:00Z,2024-01-01T01:00:00Z,2024-01-01T01:00:00Z,0,0.5,"+p+"\n";
const manySameIssue=head+Array.from({length:100},(_,i)=>"SYN"+String(i).padStart(3,"0")+",2024-01-01T00:00:00Z,2024-01-01T01:00:00Z,2024-01-01T01:00:00Z,0,0.1,0.2").join("\n")+"\n";
const valid=[
 {label:"hand",csv:hand,d:standard},
 {label:"generated",csv:demo,d:v.DEMO_FORECAST_DECLARATION},
 {label:"later_cutoff",csv:hand,d:{...standard,as_of_utc:"2024-01-01T05:00:00Z"}},
 {label:"future_label_mutation",csv:hand.replace("T05:00:00Z,1,0.9,0.1","T05:00:00Z,0,0.9,0.1"),d:standard},
 {label:"zero_support",csv:hand.replace(",1,0.8,0.5",",1,,0.5").replace(",0,0.3,0.4",",0,0.3,"),d:standard},
 {label:"zero_eligible",csv:head+hand.split("\n").at(-2)+"\n",d:standard},
 {label:"clip_and_zero_base",csv:hand.replace(",1,0.8,0.5",",1,0,1").replace(",0,0.3,0.4",",0,1,0"),d:standard},
 {label:"underflowed_brier",csv:tiny("1e-200"),d:standard},
 {label:"overflowed_skill",csv:tiny("1e-160"),d:standard},
 {label:"scientific_and_crlf",csv:hand.replace("0.8,0.5","8e-1,5E-1").replace(/\n/g,"\r\n"),d:standard},
 {label:"binary_decimal_boundary",csv:tiny("1.000000000000000000000"),d:standard},
 {label:"cluster_dependence",csv:manySameIssue,d:standard},
 {label:"small_block",csv:demo,d:{...v.DEMO_FORECAST_DECLARATION,block_length_issue_clusters:5}},
 {label:"zero_negative_exponent",csv:tiny("-0e999"),d:standard},
];
const replacements=[
 ["UTC offset","T00:00:00Z","T00:00:00+00:00"],["UTC subseconds","T00:00:00Z","T00:00:00.000Z"],["invalid date","2024-01-01T00:00:00Z","2024-02-30T00:00:00Z"],
 ["pre range","2024-01-01T00:00:00Z","1899-12-31T00:00:00Z"],["zero horizon","2024-01-01T01:00:00Z","2024-01-01T00:00:00Z"],["label early","T01:00:00Z,2024-01-01T01:00:00Z","T01:00:00Z,2024-01-01T00:59:59Z"],
 ["bad label","T01:00:00Z,1,0.8","T01:00:00Z,2,0.8"],["half label","T01:00:00Z,1,0.8","T01:00:00Z,,0.8"],["NaN","T01:00:00Z,1,0.8","T01:00:00Z,1,NaN"],
 ["inf",",1,0.8,0.5",",1,Infinity,0.5"],["underflow",",1,0.8,0.5",",1,1e-999,0.5"],["rounded one overflow",",1,0.8,0.5",",1,1.000000000000000001,0.5"],
 ["rounded negative",",1,0.8,0.5",",1,-1e-999,0.5"],["over one",",1,0.8,0.5",",1,1.01,0.5"],["negative",",1,0.8,0.5",",1,-0.01,0.5"],
 ["formula",",1,0.8,0.5",",1,=1+1,0.5"],["space",",1,0.8,0.5",",1, 0.8,0.5"],["quote",",1,0.8,0.5",',1,"0.8",0.5'],
 ["instrument injection","SYN_A","=bad"],["duplicate key","SYN_B","SYN_A"],["instrument whitespace","SYN_B"," AAA"],
 ["issue after cutoff","T04:00:00Z,2024-01-01T05:00:00Z","T06:00:00Z,2024-01-01T07:00:00Z"],
 ["label no time",",,,0.4,",",,1,0.4,"],["header","baseline_probability","pred"],
 ["decimal constructor exponent",",1,0.8,0.5",",1,0e99999999999999999999999999999,0.5"],
];
const hostile=replacements.map(([label,a,b])=>({label,csv:hand.replace(a,b),d:standard}));
hostile.push({label:"BOM",csv:"\ufeff"+hand,d:standard},{label:"duplicate final newline",csv:hand+"\n",d:standard},{label:"mixed CRLF",csv:hand.replace("\n","\r\n"),d:standard},
 {label:"bare CR",csv:hand.replace(/\n/g,"\r"),d:standard},{label:"empty",csv:"",d:standard},{label:"bad horizon",csv:hand,d:{...standard,horizon_minutes:0}},
 {label:"bool",csv:hand,d:{...standard,horizon_minutes:true}},{label:"bad cutoff",csv:hand,d:{...standard,as_of_utc:"2024-01-01"}},
 {label:"bad block",csv:hand,d:{...standard,block_length_issue_clusters:33}});
function near(a,b,t=1e-12){assert(Math.abs(a-b)<=t*Math.max(1,Math.abs(b)),JSON.stringify([a,b]));}
async function run(){
 const outputs=[];
 for(const test of valid){
  const source=enc(test.csv),body=await v.validateForecastCsv(source,test.d),receipt=await v.forecastBrowserReceipt(body);
  const envelope=JSON.parse(receipt);
  assert.equal(envelope.schema,"quantai-external-forecast-validation-browser-envelope-v1");
  assert.equal(envelope.body.input.sha256,createHash("sha256").update(source).digest("hex"));
  assert.equal(envelope.content_sha256,createHash("sha256").update(JSON.stringify(envelope.body)).digest("hex"));
  assert.equal(await v.forecastBrowserReceipt(body),receipt);
  assert(!receipt.includes("SYN_A")&&!receipt.includes("SYN0")&&!receipt.includes('"rows"')&&!receipt.includes('"instrument"')&&!receipt.includes('"filename"'));
  outputs.push({...test,body});
 }
 const h=outputs[0].body,g=outputs[1].body;
 assert.equal(h.coverage.issued_rows,5);assert.equal(h.coverage.label_observed_by_cutoff,3);assert.equal(h.paired.count,2);
 near(h.model.brier,.065);near(h.baseline.brier,.205);near(h.paired.brier_gap_model_minus_baseline,-.14);near(h.model.calibration_ece_fixed_bins,.25);
 assert.equal(h.uncertainty.status,"withheld_small_sample");
 for(const key of ["coverage","model","baseline","paired","uncertainty"])assert.deepEqual(h[key],outputs[3].body[key]);
 assert.equal(g.input.sha256,v.DEMO_FORECAST_PIN);assert.equal(g.coverage.issued_rows,33);assert.equal(g.paired.count,27);assert.equal(g.uncertainty.valid_draws,1000);assert.equal(g.uncertainty.status,"descriptive_percentile_only");
 assert.equal(outputs[4].body.paired.count,0);assert.equal(outputs[4].body.paired.brier_skill_over_baseline,null);
 assert.equal(outputs[6].body.model.clipped_probability_count,2);assert.equal(outputs[6].body.paired.brier_skill_status,"withheld_zero_or_rounded_zero_baseline");
 assert.equal(outputs[7].body.paired.brier_skill_status,"withheld_zero_or_rounded_zero_baseline");
 assert.equal(outputs[8].body.paired.brier_skill_status,"withheld_nonfinite_ratio");
 assert.equal(outputs[11].body.uncertainty.paired_issue_clusters,1);assert.equal(outputs[11].body.uncertainty.status,"withheld_small_sample");
 assert.equal(outputs[12].body.uncertainty.status,"withheld_small_sample");
 for(const t of hostile)await assert.rejects(()=>v.validateForecastCsv(enc(t.csv),t.d),undefined,t.label);
 await assert.rejects(()=>v.validateForecastCsv(new Uint8Array(v.FORECAST_MAX_BYTES+1),standard));
 await assert.rejects(()=>v.validateForecastCsv(new Uint8Array([255]),standard));
 const rng=new v.PythonSeededMt(v.FORECAST_BOOTSTRAP_SEED),bounds=Array.from({length:2500},(_,i)=>[1,2,3,5,17,1024,4096][i%7]),prng=bounds.map(n=>rng.randrange(n));
 const page=fs.readFileSync(path.join(web,"src/app/forecast/page.tsx"),"utf8");
 assert(!/\b(fetch|localStorage|sessionStorage|XMLHttpRequest|WebSocket)\b/.test(page));
 if(process.argv.includes("--parity"))console.log(JSON.stringify({valid:outputs,hostile,bounds,prng}));
 else console.log("14 forecast receipts, 36 invalid controls, hand oracle, cutoff isolation, zero/overflow skill, exact seeded interval support and no network/storage calls passed.");
}

async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-forecast-v29-"));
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
  if(typeof actual==="number"&&typeof expected==="number"){near(actual,expected,1e-10);return;}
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
