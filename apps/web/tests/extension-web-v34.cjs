// M1337-1344: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_REVIEW_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("privateStressReview"),p=load("privatePortfolioIntake"),stress=load("privatePortfolioStress"),desk=load("privateEvidenceDesk");
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex"),decode=x=>JSON.parse(new TextDecoder().decode(x));
function options(p,s){return {portfolioPin:hash(p),stressPin:hash(s),portfolioClass:"synthetic-fixture",scenarioClass:"synthetic-fixture"};}
function seal(x){const b={...x};delete b.content_sha256;return enc(desk.deskCanonical({...b,content_sha256:hash(desk.deskCanonical(b))})+"\n");}
function mutate(b,fn){const x=decode(b);fn(x);return seal(x);}
async function run(){
 const {portfolio,stress:s}=await v.demoNativePair(),r=await v.demoReview(),text=v.nativeReviewJson(r);
 assert.equal(r.mode,"aggregate_only_summary_review");assert.equal(r.scenario_reviews[1].attribution_directions.total_change_base_minor,"decrease");assert.equal(r.scenario_reviews[2].attribution_directions.total_change_base_minor,"increase");
 assert(!Object.values(r.authorization).some(Boolean));assert.equal(text,v.nativeReviewJson(await v.reviewPinnedStress(portfolio,s,options(portfolio,s))));
 for(const x of ["USD","SYN-EU","20700","203143","2026-","numerator","base_currency"])assert(!text.includes(x),x);
 const accepted=[{portfolio:Buffer.from(portfolio).toString("base64"),stress:Buffer.from(s).toString("base64"),review:r,jsonText:text}];
 const raw=decode(p.demoPortfolioBytes());raw.positions[0].mark=null;const pb=enc(JSON.stringify(raw)),vb=await p.validatePortfolioJson(pb),pa=seal(vb),sa=enc(desk.deskCanonical((await stress.validatePrivateStress(pb,stress.demoStressBytes().scenario,{mode:"local_computed"})).receipt)+"\n");
 const incomplete=await v.reviewPinnedStress(pa,sa,options(pa,sa));assert(incomplete.scenario_reviews.every(x=>!x.aggregate_identity_reviewed&&Object.values(x.attribution_directions).every(z=>z==="withheld")));accepted.push({portfolio:Buffer.from(pa).toString("base64"),stress:Buffer.from(sa).toString("base64"),review:incomplete,jsonText:v.nativeReviewJson(incomplete)});
 const invalid=[];
 for(const fn of [x=>x.inputs.portfolio.sha256="0".repeat(64),x=>x.baseline.valuation_at="2026-01-03T00:00:00Z",x=>x.baseline.position_count++,x=>x.scenarios[0].scenario_id=2,x=>x.scenarios[0].currency_contributions.reverse(),x=>x.scenarios[1].currency_price_shock_count=0,x=>x.scenarios[1].instrument_price_shock_count=0,x=>x.scenarios[1].currency_contributions[0].fx_conversion_multiplier={numerator:"2",denominator:"1"},x=>x.scenarios[1].currency_contributions[1].currency_price_multiplier={numerator:"1",denominator:"1000000000"},x=>x.scenarios[1].total_change_base_minor={numerator:"0",denominator:"1"},x=>x.scenarios[1].total_change_fraction_of_baseline_nav={numerator:"0",denominator:"1"},x=>x.scenarios[1].currency_contributions.find(z=>z.currency==="EUR").instrument_price_overlay_effect_base_minor={numerator:"100000000000000",denominator:"1"},x=>x.scenarios[0].stressed_nav_base_minor={numerator:"41400",denominator:"2"},x=>x.limitations.price="cleared for trading",x=>x.scenarios[0].native_currency_only_reconciled=false,x=>x.scenarios[0].currency_contributions[0].currency="USD"])invalid.push([portfolio,mutate(s,fn)]);
 invalid.push([pa,mutate(sa,x=>x.scenarios[0].currency_contributions[0].baseline_nav_base_minor={numerator:"0",denominator:"1"})],[portfolio,sa],[s,portfolio],[portfolio,enc(new TextDecoder().decode(s).replace('"scope":','"scope":null,"scope":'))],[portfolio,enc(new TextDecoder().decode(s).trim())],[portfolio,new Uint8Array(v.REVIEW_STRESS_CAP+1)]);
 for(const [a,b] of invalid)await assert.rejects(v.reviewPinnedStress(a,b,options(a,b)));
 await assert.rejects(v.reviewPinnedStress(portfolio,s,{...options(portfolio,s),stressPin:"0".repeat(64)}));
 await assert.rejects(v.reviewPinnedStress(portfolio,s,{...options(portfolio,s),scenarioClass:"commercial-cleared"}));
 if(process.argv.includes("--parity")){console.log(JSON.stringify(accepted));return;}
 console.log("2 native pinned pair variants, exact redaction/directions, "+(invalid.length+2)+" malformed/resealed/pin controls passed.");
}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-review-v34-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#private-stress-review button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"stress-review/"});
 await until(()=>evaluate('document.querySelector("#review-portfolio")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);
 assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 const persistentBefore=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');
 await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 await evaluate('Array.from(document.querySelectorAll("#private-stress-review button")).find(b=>b.textContent.includes("Review generated pair")).focus()');
 await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",windowsVirtualKeyCode:32,text:" "});await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
 await until(()=>evaluate('document.querySelectorAll("#private-stress-review tbody tr").length===3'),"offline generated review");
 assert(await evaluate('document.querySelector("#private-stress-review").innerText.includes("Original sources recomputed: no")'));
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
 const output=path.join(downloadDir,"quantai-private-stress-review.json");
 await evaluate(button("Download native-compatible review JSON"));await until(()=>fs.existsSync(output),"native compatible export");
 const first=fs.readFileSync(output,"utf8");assert.equal(first,v.nativeReviewJson(await v.demoReview()));fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download native-compatible review JSON"));await until(()=>fs.existsSync(output),"repeat export");assert.equal(fs.readFileSync(output,"utf8"),first);
 await call("Emulation.setEmulatedMedia",{media:"print"});assert(await evaluate('getComputedStyle(document.querySelector("#review-portfolio").closest(".print\\\\:hidden")).display==="none"'));assert(await evaluate('!document.querySelector("#private-stress-review").innerText.includes("'+v.REVIEW_DEMO_PORTFOLIO_PIN+'")'));await call("Emulation.setEmulatedMedia",{media:"screen"});
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('document.querySelectorAll("#private-stress-review tbody tr").length===0'),"clear");
 const {portfolio,stress:s}=await v.demoNativePair(),good=path.join(profile,"synthetic-native-valuation.json");fs.writeFileSync(good,portfolio);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#review-portfolio"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(new TextDecoder().decode(s))+'],"native-stress.json",{type:"application/json"}));document.querySelector("#review-stress").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');
 async function enter(k,x){await evaluate('document.querySelector('+JSON.stringify('[aria-label="'+k+' expected SHA-256"]')+').focus()');await call("Input.insertText",{text:x});}
 async function choose(k){await evaluate('document.querySelector('+JSON.stringify('[aria-label="'+k+' source class"]')+').focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:"ArrowDown",code:"ArrowDown",windowsVirtualKeyCode:40});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"ArrowDown",code:"ArrowDown",windowsVirtualKeyCode:40});}
 await enter("portfolio","0".repeat(64));await enter("stress",hash(s));await choose("portfolio");await choose("stress");
 await evaluate(button("Review paired receipts"));await until(()=>evaluate('document.querySelector("#private-stress-review [role=alert]")?.innerText.includes("does not match")'),"wrong pin");
 await evaluate('Array.from(document.querySelectorAll("input")).find(x=>x.getAttribute("aria-label")==="portfolio expected SHA-256").select()');await enter("portfolio",hash(portfolio));
 await evaluate(button("Review paired receipts"));await until(()=>evaluate('document.querySelectorAll("#private-stress-review tbody tr").length===3'),"pin retry");
 await call("Emulation.setDeviceMetricsOverride",{width:1536,height:900,deviceScaleFactor:1,mobile:false});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
 await evaluate(button("Clear / cancel"));await until(()=>evaluate('document.querySelectorAll("#private-stress-review tbody tr").length===0'),"clear review");
 assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),persistentBefore);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390px/1536px offline Chrome: keyboard synthetic review, repeated native-compatible export, print omission, native receipt file/drop and pin retry, clear, zero HTTP/storage change passed.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
