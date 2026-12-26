// M1977-1984: migrated web dependencies, safe chart formatting and layout contracts.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_MIGRATION_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const cryptoNode=require("node:crypto"),core=process.env.QUANTAI_MIGRATION_WEB_CORE||web;
const charts=load("charts"),rawRows=load("chartData").chartValueRows,catalog=load("routeCatalog");
const out=process.env.QUANTAI_WEB_OUT||path.join(core,"out"),digest=p=>cryptoNode.createHash("sha256").update(fs.readFileSync(p)).digest("hex");
function files(dir){return fs.readdirSync(dir,{withFileTypes:true}).flatMap(e=>e.isDirectory()?files(path.join(dir,e.name)):[path.join(dir,e.name)]);}
function readData(name){return JSON.parse(fs.readFileSync(path.join(core,"public","data",name),"utf8"));}
function run(){
 const root=path.join(core,"src","app"),routes=["/",...fs.readdirSync(root,{withFileTypes:true}).filter(e=>e.isDirectory()&&fs.existsSync(path.join(root,e.name,"page.tsx"))).map(e=>"/"+e.name+"/")].sort();assert.deepEqual(catalog.ROUTES.map(r=>r.href).sort(),routes);
 const cfg=fs.readFileSync(path.join(core,"next.config.mjs"),"utf8");assert(/output:\s*["']export["']/.test(cfg)&&/trailingSlash:\s*true/.test(cfg)&&/unoptimized:\s*true/.test(cfg));
 for(const f of files(path.join(core,"src")).filter(f=>/\.[cm]?[jt]sx?$/.test(f))){const s=fs.readFileSync(f,"utf8");assert(!/from\s+["']next\/headers["']|["']use server["']|\buseSearchParams\s*\(|\bdraftMode\s*\(/.test(s),f);}
 assert(!files(root).some(f=>/[/\\]route\.[jt]s$/.test(f))&&!files(path.join(core,"src")).some(f=>/[/\\](middleware|proxy)\.[jt]s$/.test(f)));
 assert.equal(charts.TOOLTIP.confine,true);const wrapper=fs.readFileSync(path.join(core,"src/components/EChart.tsx"),"utf8");assert(wrapper.includes('type:"hideTip"')&&wrapper.includes('className="overflow-hidden" role="img"'));const esc=charts.escapeChartHtml;assert.equal(esc("A & B < C > D \"quoted\" 'word'"),"A &amp; B &lt; C &gt; D &quot;quoted&quot; &#39;word&#39;");assert.equal(esc(null),"");assert.equal(esc({}),"");const risk=fs.readFileSync(path.join(core,"src/app/risk/page.tsx"),"utf8");assert(risk.includes("escapeChartHtml(p.name)")&&risk.includes("escapeChartHtml(assets[v[1]])")&&risk.includes("escapeChartHtml(typeof dates[v[0]]"));
 assert.deepEqual(rawRows({xAxis:{data:["2026-01-02","2026-01-05"]},series:[{name:"Net",data:[1,null]},{name:"_helper",data:[0,0]},{name:"Tuples",data:[[1,2],[3,4]]}]}),[["Net","2026-01-02","1"],["Net","2026-01-05","missing"],["Tuples","1","[1, 2]"],["Tuples","2","[3, 4]"]]);
 if(fs.existsSync(out)){for(const route of routes){const f=path.join(out,route.slice(1),"index.html");assert(fs.existsSync(f),route);const html=fs.readFileSync(f,"utf8");for(const m of html.matchAll(/(?:src|href)="([^"]*\/_next\/static\/[^"]+)"/g)){assert(m[1].startsWith("/quantai/app/_next/static/"),m[1]);assert(fs.existsSync(path.join(out,m[1].slice("/quantai/app/".length).split("?")[0])),m[1]);}assert(!/<script[^>]+src=["']https?:\/\//i.test(html),route);}
 for(const f of files(path.join(core,"public","data"))){const rel=path.relative(path.join(core,"public"),f),copy=path.join(out,rel);assert(fs.existsSync(copy)&&digest(f)===digest(copy),rel);}
 }
 console.log("v55 static route inventory, no request-time server surface, base-path assets, byte-identical public data, raw series values and HTML tooltip text escaping passed");
}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-migration-v55-"));
 const types={".html":"text/html",".js":"application/javascript",".css":"text/css",".json":"application/json",".svg":"image/svg+xml",".woff2":"font/woff2",".txt":"text/plain"};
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
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");await call("Runtime.enable");await call("Network.setCacheDisabled",{cacheDisabled:true});
 const runData=readData("runs/eq-lightgbm-pwf-c05-s42.json"),riskData=readData("risk/equity_sectors__hrp__95.json");
 const chartExpr=label=>'Array.from(document.querySelectorAll("[role=img][aria-label]")).find(x=>x.getAttribute("aria-label")==='+JSON.stringify(label)+')';
 async function chart(label){
  const expr=chartExpr(label);await until(()=>evaluate('(()=>{const root='+expr+';if(!root||root.getAttribute("aria-hidden")==="true")return false;const canvases=Array.from(root.querySelectorAll("canvas"));return canvases.some(c=>{if(c.width<10||c.height<10)return false;const d=c.getContext("2d").getImageData(0,0,c.width,c.height).data;let count=0;for(let i=3;i<d.length;i+=4)if(d[i]&&++count>100)return true;return false;});})()'),"painted chart "+label);
 }
 async function rows(label){const expr=chartExpr(label);await evaluate('('+expr+').parentElement.querySelector("summary").click()');await until(()=>evaluate('('+expr+').parentElement.querySelector("tbody tr")!==null'),"raw values "+label);return evaluate('Array.from(('+expr+').parentElement.querySelectorAll("tbody tr")).map(tr=>Array.from(tr.cells).map(c=>c.textContent))');}
 async function navigate(route){await call("Page.navigate",{url:origin+base+route});await until(()=>evaluate('document.readyState==="complete"&&!!document.querySelector("main h1")'),"route "+route);}
 async function width(w){await call("Emulation.setDeviceMetricsOverride",{width:w,height:900,deviceScaleFactor:1,mobile:w===390});await pause(250);const stats=await evaluate('(()=>({width:innerWidth,scroll:document.documentElement.scrollWidth,overflow:Array.from(document.querySelectorAll("body *")).filter(x=>{for(let p=x.parentElement;p&&p!==document.body;p=p.parentElement){if(["auto","hidden","scroll","clip"].includes(getComputedStyle(p).overflowX))return false;}return true;}).map(x=>({tag:x.tagName,cls:String(x.className).slice(0,120),text:x.textContent?.slice(0,50),right:x.getBoundingClientRect().right,width:x.getBoundingClientRect().width})).filter(x=>x.right>392).sort((a,b)=>b.right-a.right).slice(0,12)}))()');assert(stats.width<=w+2&&stats.scroll<=w+2,JSON.stringify({requested:w,...stats}));}
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:900,deviceScaleFactor:1,mobile:true});await navigate("");await width(390);const equity="Line chart of gross, net and benchmark equity curves";await chart(equity);const x=await rows(equity);assert.deepEqual(x[0],["Net (after costs)",runData.equity.dates[0],String(runData.equity.net[0])]);assert.equal(x[1][1],runData.equity.dates[1]);
 // Actual pointer hover inside the painted plot, exact source date in tooltip.
 await width(1280);await evaluate('('+chartExpr(equity)+').scrollIntoView({block:"center"})');const rect=await evaluate('(()=>{const r=('+chartExpr(equity)+').getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}})()');await call("Input.dispatchMouseEvent",{type:"mouseMoved",x:rect.x+rect.w*.5,y:rect.y+rect.h*.5});await until(()=>evaluate('('+chartExpr(equity)+').innerText.includes("Net (after costs)")'),"axis hover tooltip");
 const tip=await evaluate('('+chartExpr(equity)+').innerText');assert(runData.equity.dates.some(d=>tip.includes(d)),tip);
 await width(1536);await chart(equity);await width(390);await navigate("risk/");const weights="Bar chart of portfolio weights",heat="Heat map of portfolio weights by month and asset";await chart(weights);await chart(heat);const weightsRows=await rows(weights),first=Object.entries(riskData.weights).sort((a,b)=>b[1]-a[1])[0];assert.deepEqual(weightsRows[0],["Weight",first[0],String(Number(first[1].toFixed(5)))]);const heatRows=await rows(heat);assert(heatRows[0][2].includes(String(Number((riskData.heatmap.values[0][0]*100).toFixed(2)))));await chart("Efficient frontier with the four portfolio methods marked");
 await navigate("mine/");await chart("Fan chart of simulated miner margin over 24 months");const fan=await rows("Fan chart of simulated miner margin over 24 months");assert(fan.length>0&&fan.every(r=>!r[0].startsWith("_")));await chart("Line chart of miner margin per day against electricity tariff");
 await navigate("btcx/");await until(()=>evaluate('Array.from(document.querySelectorAll("[role=img][aria-label]")).some(x=>x.getAttribute("aria-label").startsWith("Line chart of"))'),"BTCX step chart");const btcLabel=await evaluate('Array.from(document.querySelectorAll("[role=img][aria-label]")).find(x=>x.getAttribute("aria-label").startsWith("Line chart of")).getAttribute("aria-label")');await chart(btcLabel);
 await navigate("evidence/");await until(()=>evaluate('Array.from(document.querySelectorAll("[role=img][aria-label]")).some(x=>x.querySelector("canvas"))'),"evidence chart");const ev=await evaluate('Array.from(document.querySelectorAll("[role=img][aria-label]")).find(x=>x.querySelector("canvas")).getAttribute("aria-label")');await chart(ev);
 // Deliberate private route: local task interactions while offline and no source transfer.
 await navigate("validate/");await until(()=>evaluate('Array.from(document.querySelectorAll("button")).some(b=>b.textContent.includes("Try synthetic demo"))'),"private demo controls");await pause(800);const storage=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;await evaluate('Array.from(document.querySelectorAll("button")).find(b=>b.textContent.includes("Try synthetic demo")).click()');await until(()=>evaluate('document.body.innerText.includes("Synthetic example; not measured market evidence")'),"offline local synthetic");assert.equal(requests.length,0,JSON.stringify(requests));assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),storage);watchNetwork=false;
 await call("Network.emulateNetworkConditions",{offline:false,latency:0,downloadThroughput:-1,uploadThroughput:-1});
 // Renderer error must not remove plotted table. Harmless failure injection, no external payload.
 const inject=await call("Page.addScriptToEvaluateOnNewDocument",{source:'const orig=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(kind,...args){if(kind==="2d")throw Error("test canvas unavailable");return orig.call(this,kind,...args);};'});await navigate("");await until(()=>evaluate('document.body.innerText.includes("Chart renderer is unavailable")'),"fallback");const fallback=await rows(equity);assert.deepEqual(fallback[0],x[0]);await call("Page.removeScriptToEvaluateOnNewDocument",{identifier:inject.identifier});
 console.log("v55 actual Chrome: 390/1280/1536, painted line/bar/scatter/heatmap/fan, source table parity, pointer tooltip full date, offline local demo no HTTP/storage, forced renderer fallback.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
Promise.resolve().then(run).then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
