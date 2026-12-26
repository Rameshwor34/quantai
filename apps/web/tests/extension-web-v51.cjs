// M1601-1608: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_TREASURY_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("treasuryCurrentReview"),canon=load("privateEvidenceDesk").deskCanonical;
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex");
function seal(o){delete o.aggregate_sha256;return enc(canon({...o,aggregate_sha256:hash(canon(o))})+"\n");}
function fixture(){const o=JSON.parse(JSON.stringify(v.T_FIXED));o.coverage={};o.extended_context_coverage={};for(const y of v.T_YEARS){const n=y==="2025"?249:246,last=y==="2025"?"2025-12-31":"2026-12-24",m=y==="2025"?31:0;
 for(const k of ["nominal","bill"]){o.sources.current_xml[y+"-"+k].schema_coverage={labels:n,first_label:y+"-01-02",last_label:last,rows_with_provider_integer_id:n,rows_with_new_2025_fields:n-m,metadata_update_utc_min:"2026-12-25T01:00:00+00:00",metadata_update_utc_max:"2026-12-25T01:00:00+00:00",distinct_entry_update_clocks:1,metadata_update_later_than_quote_calendar_day:n,alternate_13wk_fields_differ_from_display_field:k==="bill"?{coupon:7,discount:9}:{}};}
 o.coverage[y]={nominal_labels:n,bill_labels:n,date_intersection:n,selected_same_date_complete:n,latest_nominal_label:last,latest_bill_label:last,latest_common_complete_label:last,nominal_per_field_missing:Object.fromEntries(v.T_NOMINAL.map(k=>[k,k==="1.5 Mo"?m:0])),bill_per_field_missing:Object.fromEntries(v.T_BILL.map(k=>[k,k.startsWith("6 WEEKS")?m:0]))};
 const total=y==="2025"?51:49,core=total-2,four=total-5,scenarios=Object.fromEntries(v.T_SCENARIOS.map(k=>{const a=k==="lag7_age7"?total-3:total;return [k,{old_archive_state_counts:{outside_archive_as_of_local_date:total},extended_archive_state_counts:a===total?{supported:a}:{supported:a,latest_label_stale:3},matched_core_targets:a-2,matched_all_four_targets:a-5}];}));o.extended_context_coverage[y]={CFTC_only_core_targets:core,CFTC_only_all_four_targets:four,all_scenarios_new_treasury_labels:total-3,common_core_targets:core-3,common_all_four_targets:four-3,scenarios,actual_capture_only_historical_issue_support:0};}
 return seal(o);}
async function run(){if(process.argv.includes("--fixed")){process.stdout.write(JSON.stringify(v.T_FIXED));return;}if(process.argv.includes("--fixture")){process.stdout.write(new TextDecoder().decode(fixture()));return;}if(process.argv.includes("--file")){const b=fs.readFileSync(process.argv[process.argv.indexOf("--file")+1]);process.stdout.write(JSON.stringify(await v.reviewTreasury(b,hash(b))));return;}
const raw=fixture(),r=await v.reviewTreasury(raw,hash(raw));assert.equal(r.schema["2025"].bill.alternate.coupon,7);assert.equal(r.coverage["2025"].nominal["1.5 Mo"],31);assert.equal(r.context["2026"].captureOnly,0);const text=await v.treasuryExport(r);assert.equal(text,await v.treasuryExport(r));assert(!text.includes("2026-12-25"));assert(!text.includes("sha256\":\""+v.T_FIXED.sources.receipt_sha256));
for(const f of [o=>o.claims.historical_as_issued_verified=true,o=>o.boundary.overlapping_date_labels=1,o=>o.protocol.metadata_update="verified first disclosure",o=>o.sources.current_xml["2025-bill"].acquisition.status=403,o=>o.sources.current_xml["2025-bill"].schema_coverage.rows_with_new_2025_fields=249,o=>o.sources.current_xml["2026-bill"].schema_coverage.metadata_update_utc_max="2027-01-01T00:00:00+00:00",o=>o.sources.current_xml["2025-bill"].schema_coverage.distinct_entry_update_clocks=2,o=>o.sources.current_xml["2025-bill"].schema_coverage.alternate_13wk_fields_differ_from_display_field.coupon=250,o=>o.coverage["2025"].nominal_per_field_missing["1.5 Mo"]=0,o=>o.coverage["2025"].selected_same_date_complete=248,o=>o.coverage["2025"].latest_common_complete_label=null,o=>o.extended_context_coverage["2026"].actual_capture_only_historical_issue_support=1,o=>o.extended_context_coverage["2025"].common_core_targets=51,o=>o.extended_context_coverage["2025"].scenarios.lag7_age7.extended_archive_state_counts.supported=51,o=>o.extended_context_coverage["2026"].scenarios.lag7_age10.matched_core_targets=1]){const o=JSON.parse(new TextDecoder().decode(raw));f(o);const b=seal(o);await assert.rejects(v.reviewTreasury(b,hash(b)));}
await assert.rejects(v.reviewTreasury(raw,"0".repeat(64)));for(const b of [new Uint8Array(0),new Uint8Array(v.T_MAX+1),enc(new TextDecoder().decode(raw).trim()),enc(new TextDecoder().decode(raw).replace('"schema":','"schema":null,"schema":'))])await assert.rejects(v.reviewTreasury(b,hash(b)));
console.log("v51 invented fixture and 20 hostile controls passed");}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-treasury-v51-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#treasury-coverage button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"treasury-coverage/"});
 await until(()=>evaluate('document.querySelector("#treasury-file")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);
 const storage=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 const actual=process.env.QUANTAI_TREASURY_WITNESS,bytes=actual?new Uint8Array(fs.readFileSync(actual)):fixture();if(actual)assert.equal(hash(bytes),"1401be79a0ff38cc918aba606b2e7990e7464ef71fa55a69604fa735ecf199a4");const good=path.join(profile,"local-score.json");fs.writeFileSync(good,bytes);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#treasury-file"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 async function enter(x){await evaluate('document.querySelector("#treasury-coverage input[maxlength]").focus()');await call("Input.insertText",{text:x});}
 await enter("0".repeat(64));await evaluate(button("Review native aggregate"));await until(()=>evaluate('document.querySelector("#treasury-coverage [role=alert]")?.innerText.includes("mismatch")'),"wrong pin reject");
 await evaluate('document.querySelector("#treasury-coverage input[maxlength]").select()');await enter(hash(bytes));await evaluate(button("Review native aggregate"));await until(()=>evaluate('!!document.querySelector("#treasury-coverage select")'),"native review");
 assert(await evaluate('document.querySelector("#treasury-coverage").innerText.includes("Actual capture-only historical issue support")'));if(actual)assert(await evaluate('document.querySelector("#treasury-coverage").innerText.includes("2026-12-24")'));
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});const output=path.join(downloadDir,"quantai-treasury-coverage-redacted.json");
 const expected=await v.treasuryExport(await v.reviewTreasury(bytes,hash(bytes))),completed=()=>fs.existsSync(output)&&fs.statSync(output).size>=Buffer.byteLength(expected,"utf8");await evaluate(button("Download redacted JSON"));await until(completed,"redacted export bytes");const first=fs.readFileSync(output,"utf8");assert.equal(first,expected);fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download redacted JSON"));await until(completed,"repeat export bytes");assert.equal(fs.readFileSync(output,"utf8"),first);
 for(const width of [390,1280,1536]){await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width===390});assert(await evaluate("document.documentElement.scrollWidth<="+(width+2)+"&&window.innerWidth<="+(width+2)));}
 await evaluate('document.querySelector("#treasury-coverage select").focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:"Home",code:"Home",windowsVirtualKeyCode:36});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"Home",code:"Home",windowsVirtualKeyCode:36});await until(()=>evaluate('document.querySelector("#treasury-coverage select").value==="2025"'),"keyboard year filter");await evaluate('document.querySelector("#treasury-coverage select[aria-label=\\"Quote family\\"]").focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});await until(()=>evaluate('document.querySelector("#treasury-coverage").innerText.includes("6 WEEKS BANK DISCOUNT")&&document.querySelector("#treasury-coverage").innerText.includes("Missing 31 of 249")'),"keyboard bill family and pre-Feb absence");assert(await evaluate('document.querySelectorAll("#treasury-coverage [aria-label=\\"Exact scenario support table\\"] tbody tr").length===6'));
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('!document.querySelector("#treasury-coverage select")'),"clear");
 await evaluate(button("Clear / cancel"));await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(new TextDecoder().decode(bytes))+'],"local-score-drop.json",{type:"application/json"}));document.querySelector("#treasury-file").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');await enter(hash(bytes));await evaluate(button("Review native aggregate"));await until(()=>evaluate('!!document.querySelector("#treasury-coverage select")'),"drop review");
 await evaluate(button("Clear / cancel"));assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),storage);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390/1280/1536 offline Chrome: file pin retry, keyboard filter, drop, deterministic export, clear, zero HTTP/storage/overflow.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
