// M1177–1184: exact private fixed basket browser arithmetic, schema and receipt.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_PORTFOLIO_WEB_CORE||web,rel);
 const js=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(js,file);cache.set(name,m.exports);return m.exports;
}
const v=load("privatePortfolioIntake"),enc=s=>new TextEncoder().encode(s),demo=new TextDecoder().decode(v.demoPortfolioBytes());
const fixture=()=>JSON.parse(demo);
function mutate(fn){const x=fixture();fn(x);return JSON.stringify(x);}
const addDirect=x=>x.fx_quotes.push({from_currency:"JPY",to_currency:"USD",to_major_per_from_major:"0.008",event_at:"2026-01-02T16:05:00Z",observed_at:"2026-01-02T16:20:00Z"});
const valid=[
 {label:"generated",source:demo},
 {label:"direct_conflict",source:mutate(addDirect)},
 {label:"stale_direct_fallback",source:mutate(x=>{addDirect(x);x.fx_quotes.at(-1).event_at="2026-01-02T15:29:59Z";})},
 {label:"fractional_base_minor",source:mutate(x=>{x.fx_quotes[0].to_major_per_from_major="1.123";})},
 {label:"stale_absent_marks",source:mutate(x=>{x.positions[0].mark.event_at="2026-01-02T15:29:59Z";x.positions[1].mark=null;})},
 {label:"missing_fx_no_arbitrary_path",source:mutate(x=>{x.fx_quotes.shift();x.fx_quotes.push({from_currency:"EUR",to_currency:"GBP",to_major_per_from_major:"0.9",event_at:"2026-01-02T16:05:00Z",observed_at:"2026-01-02T16:20:00Z"});})},
 {label:"mark_boundary",source:mutate(x=>{x.positions[0].mark.event_at="2026-01-02T15:30:00Z";})},
 {label:"cash_only",source:mutate(x=>{x.positions=[];x.cash=[{currency:"USD",amount_major:"1.25"}];x.fx_quotes=[];})},
 {label:"inactive_base",source:mutate(x=>{x.positions=[];x.cash=[{currency:"EUR",amount_major:"1"}];})},
 {label:"large_exact_lots",source:mutate(x=>{x.positions=[{...x.positions[0],quantity_units:"1000000",units_per_lot:"1",mark:{...x.positions[0].mark,price_major:"10000000000"}}];x.cash=[];})},
 {label:"negative_zero_cash",source:mutate(x=>{x.cash[0].amount_major="-0.00";})},
 {label:"alternate_equal",source:mutate(x=>{addDirect(x);x.fx_quotes.at(-1).to_major_per_from_major="0.0075";})},
 {label:"fx_boundary",source:mutate(x=>{x.fx_quotes[0].event_at="2026-01-02T15:30:00Z";})},
 {label:"declared_custom_currency_precision",source:mutate(x=>{x.currencies[4].minor_digits=4;x.cash.push({currency:"CAD",amount_major:"0.0001"});x.fx_quotes.push({from_currency:"CAD",to_currency:"USD",to_major_per_from_major:"0.999999937",event_at:"2026-01-02T16:05:00Z",observed_at:"2026-01-02T16:20:00Z"});})}
];
const cases=[
 [["schema"],"other"],[["holding_basis"],"short"],[["mode"],"live"],[["base_currency"],"ZZZ"],[["anchor_currency"],"USD"],
 [["holdings_at"],"2026-01-01T16:30:00Z"],[["valuation_at"],"2026-01-02T16:30:00+00:00"],[["max_mark_age_seconds"],0],[["max_fx_age_seconds"],true],
 [["currencies",0,"minor_digits"],true],[["currencies",0,"minor_digits"],5],[["cash",0,"amount_major"],"-1.00"],[["cash",0,"amount_major"],"0.001"],
 [["cash",0,"amount_major"],1],[["cash",0,"amount_major"],"01"],[["cash",0,"amount_major"],"1e3"],[["cash",0,"amount_major"],"100000000000000000"],
 [["cash",0,"currency"],"ZZZ"],[["positions",0,"quantity_units"],"1.55"],[["positions",0,"quantity_units"],"-1.5"],[["positions",0,"quantity_units"],"0"],
 [["positions",0,"units_per_lot"],"0"],[["positions",0,"units_per_lot"],"0.33"],[["positions",0,"quote_basis"],"major_per_contract"],
 [["positions",0,"mark","price_basis"],"major_per_lot"],[["positions",0,"mark","currency"],"USD"],[["positions",0,"mark","price_major"],"0.01"],
 [["positions",0,"mark","price_major"],"0"],[["positions",0,"mark","price_major"],-1],
 [["positions",0,"mark","observed_at"],"2026-01-02T16:30:01Z"],[["positions",0,"mark","event_at"],"2026-01-02T16:20:01Z"],
 [["positions",0,"instrument"],"=unsafe"],[["fx_quotes",0,"to_major_per_from_major"],"0"],[["fx_quotes",0,"to_major_per_from_major"],"-1"],
 [["fx_quotes",0,"to_major_per_from_major"],"1.000000000001"],[["fx_quotes",0,"observed_at"],"2026-01-02T16:31:00Z"],
 [["fx_quotes",0,"event_at"],"2026-01-02T16:21:00Z"],[["fx_quotes",0,"to_currency"],"EUR"],[["fx_quotes",0,"from_currency"],"ZZZ"],
 [["positions",0,"instrument"],"SYN-EU\n"],[["cash",0,"amount_major"],"1.00\n"],
];
const hostile=cases.map(([path,value],i)=>({label:"bad_field_"+i,source:mutate(x=>{let at=x;for(const p of path.slice(0,-1))at=at[p];at[path.at(-1)]=value;})}));
for(const group of ["cash","positions","currencies","fx_quotes"])hostile.push({label:"duplicate_"+group,source:mutate(x=>x[group].push(x[group][0]))});
hostile.push({label:"reciprocal_conflict",source:mutate(x=>x.fx_quotes.push({from_currency:"USD",to_currency:"EUR",to_major_per_from_major:"0.8",event_at:"2026-01-02T16:00:00Z",observed_at:"2026-01-02T16:10:00Z"}))},
 {label:"empty",source:""},{label:"BOM",source:"\ufeff"+demo},{label:"duplicate_decoded_key",source:demo.replace('"schema":','"\\u0073chema":"ignored","schema":')},
 {label:"float_precision",source:demo.replace('"minor_digits": 2','"minor_digits": 2.0')},{label:"float_age",source:demo.replace('"max_mark_age_seconds": 3600','"max_mark_age_seconds": 36e2')},
 {label:"nonfinite",source:demo.replace('"max_mark_age_seconds": 3600','"max_mark_age_seconds": NaN')},
 {label:"unknown_proto",source:demo.replace("{",'{"__proto__":{},')},{label:"zero_basket",source:mutate(x=>{x.cash=[];x.positions=[];})},
 {label:"extra_field",source:mutate(x=>{x.credential="fake";})},{label:"trailing",source:demo+"null"});
async function run(){
 const outputs=[];
 for(const t of valid){
  const body=await v.validatePortfolioJson(enc(t.source)),receipt=await v.portfolioBrowserReceipt(body),e=JSON.parse(receipt);
  assert.equal(e.schema,"quantai-private-portfolio-browser-envelope-v1");
  assert.equal(e.body.input.sha256,createHash("sha256").update(t.source).digest("hex"));
  assert.equal(e.content_sha256,createHash("sha256").update(JSON.stringify(e.body)).digest("hex"));
  assert.equal(await v.portfolioBrowserReceipt(body),receipt);
  for(const raw of ["SYN-EU","SYN-JP","SYN-GB",'"quantity_units"','"price_major"','"to_major_per_from_major"','"filename"'])assert(!receipt.includes(raw));
  outputs.push({...t,body,content_sha256:e.content_sha256});
 }
 const val=i=>outputs[i].body.complete_portfolio,by=(i,code)=>outputs[i].body.currency_exposures.find(r=>r.currency===code);
 assert.equal(outputs[0].body.input.sha256,v.PORTFOLIO_DEMO_PIN);
 assert.deepEqual(val(0).nav_base_minor,{numerator:"20700",denominator:"1"});assert.deepEqual(val(0).cash_base_minor,{numerator:"13150",denominator:"1"});assert.deepEqual(val(0).position_base_minor,{numerator:"7550",denominator:"1"});
 assert.deepEqual(val(0).nonbase_currency_value_fraction,{numerator:"107",denominator:"207"});
 assert.equal(by(0,"JPY").fx_route,"fixed-anchor");assert.equal(by(0,"JPY").fx_uses_reciprocal,true);assert.equal(by(0,"GBP").fx_uses_reciprocal,true);
 assert.deepEqual(val(1).nav_base_minor,{numerator:"20950",denominator:"1"});assert.equal(by(1,"JPY").fx_anchor_alternate_disagrees,true);
 assert.equal(by(2,"JPY").fx_route,"fixed-anchor");assert.equal(val(3).nav_base_minor.denominator!=="1",true);
 for(const i of [4,5]){assert.equal(val(i).nav_complete,false);for(const [k,x] of Object.entries(val(i)))if(k!=="nav_complete")assert.equal(x,null);assert(outputs[i].body.currency_exposures.every(r=>r.complete_portfolio_weight===null));}
 assert.deepEqual(by(4,"GBP").native_currency_nav_base_minor,{numerator:"2750",denominator:"1"});
 assert.deepEqual(val(7).currency_value_hhi,{numerator:"1",denominator:"1"});
 assert.deepEqual(val(9).nav_base_minor,{numerator:"1200000000000000000",denominator:"1"});
 assert.equal(by(11,"JPY").fx_anchor_alternate_disagrees,false);
 assert.equal(v.decimalDisplay(val(0).nav_base_minor,2),"207.00");
 assert.equal(v.decimalDisplay({numerator:"1",denominator:"3"},0,5),"0.33333");
 assert.equal(v.weightBar({numerator:"1",denominator:"3"}),33.33);
 for(const t of hostile)await assert.rejects(()=>v.validatePortfolioJson(enc(t.source)),undefined,t.label);
 await assert.rejects(()=>v.validatePortfolioJson(new Uint8Array(v.PORTFOLIO_MAX_BYTES+1)));
 await assert.rejects(()=>v.validatePortfolioJson(new Uint8Array([255])));
 const page=fs.readFileSync(path.join(web,"src/app/portfolio/page.tsx"),"utf8");
 assert(!/\b(fetch|localStorage|sessionStorage|XMLHttpRequest|WebSocket)\b/.test(page));
 if(process.argv.includes("--parity"))console.log(JSON.stringify({valid:outputs,hostile}));
 else console.log("14 exact portfolio fixtures, "+(hostile.length+2)+" invalid controls, rational valuations, FX paths, null NAV, exact rendered bounds and no network/storage calls passed.");
}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-portfolio-v30-"));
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
  const button=label=>"Array.from(document.querySelectorAll('#portfolio-intake button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
  await call("Page.enable");await call("DOM.enable");await call("Network.enable");
  await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
  await call("Page.navigate",{url:origin+base+"portfolio/"});
  await until(()=>evaluate('document.querySelector("#portfolio-json")?.disabled===false&&typeof crypto.subtle.digest==="function"'),"initial local input");
  await pause(1400);assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
  const persistentBefore=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');
  await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
  await evaluate('Array.from(document.querySelectorAll("#portfolio-intake button")).find(b=>b.textContent.includes("Try generated demo")).focus()');
  assert(await evaluate('document.activeElement?.textContent.includes("Try generated demo")'));
  await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",windowsVirtualKeyCode:32,text:" "});
  await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
  try{await until(()=>evaluate('document.querySelector("#portfolio-report")?.innerText.includes("USD 207.00")'),"keyboard generated exact value");}catch(e){console.error(await evaluate('document.querySelector("#portfolio-intake").innerText.slice(0,2500)'));throw e;}
  assert(await evaluate('document.querySelector("#portfolio-report").innerText.includes("fixed-anchor")'));
  assert(await evaluate('document.querySelector("#portfolio-report [role=img]")!==null'));
  assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
  const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);
  await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
  const output=path.join(downloadDir,"quantai-private-portfolio-browser.json");
  await evaluate(button("Download private aggregate JSON"));await until(()=>fs.existsSync(output),"aggregate export");
  const first=fs.readFileSync(output,"utf8"),expected=await v.portfolioBrowserReceipt(await v.validatePortfolioJson(v.demoPortfolioBytes()));
  assert.equal(first,expected);fs.renameSync(output,path.join(downloadDir,"first.json"));
  await evaluate(button("Download private aggregate JSON"));await until(()=>fs.existsSync(output),"repeat export");assert.equal(fs.readFileSync(output,"utf8"),first);
  await call("Emulation.setEmulatedMedia",{media:"print"});
  assert(await evaluate('getComputedStyle(document.querySelector("#portfolio-json").closest(".print\\\\:hidden")).display==="none"'));
  assert(await evaluate('getComputedStyle(document.querySelector("#portfolio-report")).display!=="none"'));
  await call("Emulation.setEmulatedMedia",{media:"screen"});
  const goodFile=path.join(profile,"generated-incomplete.json"),badFile=path.join(profile,"generated-duplicate.json");
  fs.writeFileSync(goodFile,valid[4].source);fs.writeFileSync(badFile,demo.replace('"schema":','"\\u0073chema":"ignored","schema":'));
  const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#portfolio-json"})).nodeId;
  await call("DOM.setFileInputFiles",{nodeId:input,files:[badFile]});
  await until(()=>evaluate('document.querySelector("#portfolio-intake [role=alert]")?.innerText.includes("Duplicate decoded JSON field")'),"decoded duplicate rejection");
  assert(await evaluate('!document.querySelector("#portfolio-report")'));
  await call("DOM.setFileInputFiles",{nodeId:input,files:[goodFile]});
  await until(()=>evaluate('document.querySelector("#portfolio-report")?.innerText.includes("Whole-portfolio NAV withheld")'),"native incomplete retry");
  assert(await evaluate('document.querySelector("#portfolio-report [role=img]")===null'));
  assert(await evaluate('document.querySelector("#portfolio-json").files.length===0'));
  assert(await evaluate('document.querySelector("#portfolio-report").innerText.includes("2750")'));
  await evaluate(button("Clear / cancel"));await until(()=>evaluate('!document.querySelector("#portfolio-report")'),"clear");
  await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(demo)+'],"generated-drop.json",{type:"application/json"}));document.querySelector("#portfolio-json").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');
  await until(()=>evaluate('document.querySelector("#portfolio-report")?.innerText.includes("USD 207.00")'),"drop complete");
  await call("Emulation.setDeviceMetricsOverride",{width:1536,height:900,deviceScaleFactor:1,mobile:false});
  assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
  await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
  assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
  await evaluate(button("Clear / cancel"));await until(()=>evaluate('!document.querySelector("#portfolio-report")'),"clear after drop");
  assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),persistentBefore);
  assert.equal(requests.filter(r=>["Fetch","XHR"].includes(r.type)||r.method==="POST").length,0,JSON.stringify(requests));
  console.log("390px/1536px offline Chrome: keyboard demo, exact rational NAV and chart, duplicate fail closed, native incomplete NAV and no weight chart, drop retry, print and exact repeat export, no upload/fetch/storage change passed.");
  await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}


run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
