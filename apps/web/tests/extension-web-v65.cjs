// M1601-1608: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_INDUSTRY_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("industryWeightReview"),exact=load("ticPriorReview"),canon=exact.exactCanonical;
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex");
function seal(o){delete o.aggregate_sha256;return enc(canon({...o,aggregate_sha256:hash(canon(o))})+"\n");}
function fixture(){const coverage={native_industries:49n,native_month_labels:1204n,sections:Object.fromEntries(Object.entries(v.SECTIONS).map(([k,n])=>[k,{rows:BigInt(n),missing_cells:0n}]))};const weighting=v.WEIGHT_WINDOWS.map(([start,end,n])=>({start,end,native_months:BigInt(n),common_six_industries:BigInt(n),industries:Object.fromEntries(v.INDUSTRIES.map(k=>{const s={n:BigInt(n),firm_count_min:30n,firm_count_max:30n,firm_count_below_20:0n,mean_ew_minus_vw_bp:[k==="Hardw"?-2n:2n,1n],mean_abs_ew_minus_vw_bp:[2n,1n],weighting_sign_disagreement:0n,ew_exceeds_vw:k==="Hardw"?0n:BigInt(n),zero_ties:0n,within_100bp:BigInt(n)};return [k,{own:s,common:s}];}))}));const BTC_context=v.BTC_WINDOWS.map(([start,end,n])=>({start,end,native_months:BigInt(n),BTC_complete:BigInt(n),six_industry_common:BigInt(n),historical_as_issued_eligible:0n,industries:Object.fromEntries(v.INDUSTRIES.map(k=>[k,{VW_BTC_descriptive:{n:BigInt(n),r_sign:1n,r_squared:[1n,4n]},EW_BTC_descriptive:{n:BigInt(n),r_sign:k==="Hardw"?-1n:1n,r_squared:[1n,4n]}}]))}));return seal({...v.INDUSTRY_FIXED,coverage,weighting,BTC_context});}
async function run(){if(process.argv.includes("--fixed")){process.stdout.write(canon(v.INDUSTRY_FIXED));return;}if(process.argv.includes("--file")){const b=fs.readFileSync(process.argv[process.argv.indexOf("--file")+1]);process.stdout.write(JSON.stringify(await v.reviewIndustry(b,hash(b))));return;}
const raw=fixture(),r=await v.reviewIndustry(raw,hash(raw));assert.equal(r.weighting[0].industries.Hardw.common.direction,"VW greater");assert(r.btc[0].industries.Hardw.differs);assert.equal(await v.industryExport(r),await v.industryExport(r));for(const t of [JSON.stringify(r),await v.industryExport(r)])for(const bad of ["r_squared","mean_ew","mean_abs","firm_count_min","firm_count_max"])assert(!t.includes(bad));assert(!(await v.industryExport(r)).includes("VW greater"));
const q=o=>o.weighting[0].industries.Hardw.own,c=o=>o.BTC_context[0].industries.Hardw.VW_BTC_descriptive;for(const f of [o=>o.claims.pure_AI_exposure=true,o=>o.method.association="forecast",o=>o.coverage.native_industries--,o=>o.coverage.sections.firms.missing_cells=1n,o=>o.weighting[0].common_six_industries--,o=>q(o).firm_count_below_20=1n,o=>q(o).firm_count_min=0n,o=>q(o).mean_ew_minus_vw_bp=[-4n,2n],o=>q(o).mean_abs_ew_minus_vw_bp=[1n,1n],o=>q(o).mean_abs_ew_minus_vw_bp=[241n,120n],o=>q(o).ew_exceeds_vw=1n,o=>q(o).zero_ties=1n,o=>q(o).within_100bp=0n,o=>q(o).weighting_sign_disagreement=121n,o=>o.BTC_context[0].historical_as_issued_eligible=1n,o=>c(o).r_squared=[5n,4n],o=>c(o).r_sign=0n,o=>c(o).n--,o=>o.source.rights="commercial"]){const o=exact.parseExact(new TextDecoder().decode(raw).trim());f(o);const b=seal(o);await assert.rejects(v.reviewIndustry(b,hash(b)));}
await assert.rejects(v.reviewIndustry(raw,"0".repeat(64)));for(const b of [new Uint8Array(0),new Uint8Array(v.INDUSTRY_MAX+1),enc(new TextDecoder().decode(raw).trim()),enc(new TextDecoder().decode(raw).replace('"schema":','"schema":null,"schema":'))])await assert.rejects(v.reviewIndustry(b,hash(b)));
console.log("v65 invented aggregate and 24 hostile controls passed; no proprietary numeric metric projection");}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-industry-v65-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#industry-weighting button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"industry-weighting/"});
 await until(()=>evaluate('document.querySelector("#industry-file")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);
 const storage=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 const actual=process.env.QUANTAI_INDUSTRY_WITNESS,bytes=actual?new Uint8Array(fs.readFileSync(actual)):fixture();const good=actual||path.join(profile,"local-score.json");if(actual)assert.equal(hash(bytes),"eed4ae947f2a07c54c008cd711111f3e0f7addeff93ba2765fe5b50913176a9c");else fs.writeFileSync(good,bytes);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#industry-file"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 async function enter(x){await evaluate('document.querySelector("#industry-weighting input[maxlength]").focus()');await call("Input.insertText",{text:x});}
 await evaluate('document.querySelector("#industry-weighting input[type=checkbox]").click()'); await enter("0".repeat(64));await evaluate(button("Review native aggregate"));await until(()=>evaluate('document.querySelector("#industry-weighting [role=alert]")?.innerText.includes("mismatch")'),"wrong pin reject");
 await evaluate('document.querySelector("#industry-weighting input[maxlength]").select()');await enter(hash(bytes));await evaluate(button("Review native aggregate"));await until(()=>evaluate('!!document.querySelector("#industry-weighting select")'),"native review");
 assert(await evaluate('document.querySelector("#industry-weighting").innerText.includes("Historical as-issued eligible: 0")')); assert(await evaluate('!document.querySelector("#industry-weighting").innerText.includes("r_squared")'));assert(await evaluate('document.querySelector("#industry-weighting").innerText.includes("Sign disagreements show why weighting schemes are not interchangeable")'));if(actual)assert(await evaluate('document.querySelector("#industry-weighting").innerText.includes("Different sign")'));
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});const output=path.join(downloadDir,"quantai-industry-weighting-redacted.json");
 const expected=await v.industryExport(await v.reviewIndustry(bytes,hash(bytes))),completed=()=>fs.existsSync(output)&&fs.statSync(output).size>=Buffer.byteLength(expected,"utf8");await evaluate(button("Download count-only JSON"));await until(completed,"redacted export");const first=fs.readFileSync(output,"utf8");assert.equal(first,expected);fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download count-only JSON"));await until(completed,"repeat export");assert.equal(fs.readFileSync(output,"utf8"),first);
 for(const width of [390,1280,1536]){await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width===390});assert(await evaluate("document.documentElement.scrollWidth<="+(width+2)+"&&window.innerWidth<="+(width+2)));}
 await evaluate('document.querySelector("#industry-weighting select").focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:"Home",code:"Home",windowsVirtualKeyCode:36});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"Home",code:"Home",windowsVirtualKeyCode:36});await until(()=>evaluate('document.querySelector("#industry-weighting select").value==="0"'),"keyboard window");await until(()=>evaluate('document.querySelectorAll("#industry-weighting [aria-label=\\"Exact industry support table\\"] tbody tr").length===6'),"six industry rows");await evaluate('document.querySelectorAll("#industry-weighting select")[1].focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});await until(()=>evaluate('document.querySelectorAll("#industry-weighting select")[1].value==="own"'),"keyboard own support");await evaluate('document.querySelectorAll("#industry-weighting select")[2].focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:"Home",code:"Home",windowsVirtualKeyCode:36});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"Home",code:"Home",windowsVirtualKeyCode:36});await until(()=>evaluate('document.querySelectorAll("#industry-weighting select")[2].value==="0"'),"keyboard BTC window");await evaluate(button("Clear / cancel"));
 await evaluate(button("Clear / cancel"));await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(new TextDecoder().decode(bytes))+'],"local-score-drop.json",{type:"application/json"}));document.querySelector("#industry-file").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');await evaluate('document.querySelector("#industry-weighting input[type=checkbox]").click()');await enter(hash(bytes));await evaluate(button("Review native aggregate"));await until(()=>evaluate('!!document.querySelector("#industry-weighting select")'),"drop review");
 await evaluate(button("Clear / cancel"));assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),storage);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390/1280/1536 offline Chrome: file pin retry, keyboard filter, drop, deterministic export, clear, zero HTTP/storage/overflow.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
