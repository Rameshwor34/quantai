// M1601-1608: local project launcher, all-or-nothing intake and private protocol.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const rel=path.join("src","lib",name+".ts"),own=path.join(web,rel),file=fs.existsSync(own)?own:path.join(process.env.QUANTAI_DIS_WEB_CORE||web,rel);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const v=load("ticDisagreementReview"),canon=load("privateEvidenceDesk").deskCanonical;
const enc=x=>new TextEncoder().encode(x),hash=x=>createHash("sha256").update(x).digest("hex");
function seal(o){delete o.aggregate_sha256;return enc(canon({...o,aggregate_sha256:hash(canon(o))})+"\n");}
const residual=n=>({complete:n,exact_zero:n,within_one_display_million:n,min_USD_millions:n?0:null,max_USD_millions:n?0:null,absolute_sum_USD_millions:0});
function caps(a,b){const out={};let y=+a.slice(0,4),m=+a.slice(5),first=true;for(;;){const k=y+"-"+String(m).padStart(2,"0");if(k>b)break;if(!first){const q=y+"Q"+Math.ceil(m/3);out[q]=(out[q]||0)+1;}first=false;if(++m===13){y++;m=1;}}return out;}
function fixture(){const panels=Object.fromEntries(Object.entries(v.TIC_CODES).map(([c,name])=>[c,{name,windows:v.DIS_WINDOWS.map(([start,end,n])=>{const a=n-1,m=Object.fromEntries(v.CELLS.map(k=>[k,k==="positive|positive"?a-1:k==="zero|zero"?1:0])),blocks=Object.entries(caps(start,end)).map(([q,k])=>({omitted_quarter:q,remaining_n:a-k,paired_agreement_difference:[0,1],descriptive_support_at_least_six:true}));return {start,end,native_months:n,eligible_adjacent:a,ineligible_nonboundary:0,sign_agreement:{n:a,delta_vs_net_sign_matrix:m,delta_vs_net_plus_valuation_sign_matrix:m,net_sign_agree:a,net_plus_valuation_sign_agree:a,net_sign_agreement_fraction:[1,1],net_plus_valuation_agreement_fraction:[1,1],both_agree:a,valuation_representation_improves_agreement:0,valuation_representation_worsens_agreement:0,agreement_status_unchanged:a,paired_agreement_difference:[0,1],illustrative_half_display_tick_robust_common_support:a-1,robust_common_net_agree:a-1,robust_common_net_plus_valuation_agree:a-1},quarter_leave_out:{blocks,supported_leave_one_quarter_out:blocks.length,paired_difference_min:[0,1],paired_difference_max:[0,1],not_inferential_interval:true}};})}]));const official_nonofficial_bridge=v.DIS_WINDOWS.map(([start,end,n])=>({start,end,grand_minus_official_nonofficial_native:Object.fromEntries(v.TIC_FIELDS.map(k=>[k,residual(n)])),grand_minus_official_nonofficial_adjacent:Object.fromEntries(["stock_delta","net","valuation","other"].map(k=>[k,residual(n-1)])),other_residual_opposing_subgroup_signs:{complete:n-1,count:0},overlapping_decompositions_not_independent_evidence:true}));return seal({...v.DIS_FIXED,panels,official_nonofficial_bridge});}
async function run(){if(process.argv.includes("--fixed")){process.stdout.write(JSON.stringify(v.DIS_FIXED));return;}if(process.argv.includes("--file")){const b=fs.readFileSync(process.argv[process.argv.indexOf("--file")+1]);process.stdout.write(JSON.stringify(await v.reviewDisagreement(b,hash(b))));return;}
const raw=fixture(),r=await v.reviewDisagreement(raw,hash(raw));assert.equal(r.panels["99996"][0].direction.net["zero|zero"],1);assert.equal(await v.disagreementExport(r),await v.disagreementExport(r));assert(!(await v.disagreementExport(r)).includes("matrix"));
const win=o=>o.panels["99996"].windows[0],d=o=>win(o).sign_agreement,q=o=>win(o).quarter_leave_out;for(const f of [o=>o.claims.prediction=true,o=>o.method.comparison="predict",o=>win(o).native_months--,o=>win(o).eligible_adjacent++,o=>d(o).delta_vs_net_sign_matrix["zero|zero"]--,o=>d(o).delta_vs_net_plus_valuation_sign_matrix["negative|negative"]++,o=>d(o).net_sign_agree--,o=>d(o).net_sign_agreement_fraction=[22,22],o=>d(o).both_agree--,o=>d(o).valuation_representation_improves_agreement++,o=>d(o).illustrative_half_display_tick_robust_common_support++,o=>d(o).robust_common_net_agree++,o=>q(o).blocks[0].omitted_quarter="2023Q9",o=>q(o).blocks[0].remaining_n++,o=>q(o).blocks[0].paired_agreement_difference=[1,2],o=>q(o).paired_difference_min=[-1,2],o=>q(o).not_inferential_interval=false,o=>o.official_nonofficial_bridge[0].other_residual_opposing_subgroup_signs.count=23,o=>o.official_nonofficial_bridge[0].grand_minus_official_nonofficial_native.for_treas_pos.absolute_sum_USD_millions=1]){const o=JSON.parse(new TextDecoder().decode(raw));f(o);const b=seal(o);await assert.rejects(v.reviewDisagreement(b,hash(b)));}
await assert.rejects(v.reviewDisagreement(raw,"0".repeat(64)));for(const b of [new Uint8Array(0),new Uint8Array(v.DIS_MAX+1),enc(new TextDecoder().decode(raw).trim()),enc(new TextDecoder().decode(raw).replace('"schema":','"schema":null,"schema":'))])await assert.rejects(v.reviewDisagreement(b,hash(b)));
console.log("v63 invented aggregate and 24 hostile controls passed");}
async function browserSmoke(){
 const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
 const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
 const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-tic-disagreement-v63-"));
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
 const button=label=>"Array.from(document.querySelectorAll('#tic-stock-flow button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
 await call("Page.enable");await call("DOM.enable");await call("Network.enable");
 await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await call("Page.navigate",{url:origin+base+"tic-stock-flow/"});
 await until(()=>evaluate('document.querySelector("#dis-file")&&typeof crypto.subtle.digest==="function"'),"initial page");await pause(1400);
 const storage=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});watchNetwork=true;
 const actual=process.env.QUANTAI_DIS_WITNESS,bytes=actual?new Uint8Array(fs.readFileSync(actual)):fixture();const good=actual||path.join(profile,"local-score.json");if(actual)assert.equal(hash(bytes),"4152ac973be61da5c36f1e88163e027ad4230319f0de4444c378b042e51b6294");else fs.writeFileSync(good,bytes);
 const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#dis-file"})).nodeId;await call("DOM.setFileInputFiles",{nodeId:input,files:[good]});
 async function enter(x){await evaluate('document.querySelector("#tic-stock-flow input[maxlength]").focus()');await call("Input.insertText",{text:x});}
 await enter("0".repeat(64));await evaluate(button("Review native aggregate"));await until(()=>evaluate('document.querySelector("#tic-stock-flow [role=alert]")?.innerText.includes("mismatch")'),"wrong pin reject");
 await evaluate('document.querySelector("#tic-stock-flow input[maxlength]").select()');await enter(hash(bytes));await evaluate(button("Review native aggregate"));await until(()=>evaluate('!!document.querySelector("#tic-stock-flow select")'),"native review");
 assert(await evaluate('document.querySelector("#tic-stock-flow").innerText.includes("No adjusted proxy automatically substitutes")')); if(actual){assert(await evaluate('document.querySelector("#tic-stock-flow").innerText.includes("Valuation representation worsens agreement")'));assert(await evaluate('Array.from(document.querySelectorAll("#tic-stock-flow table")[0].rows).filter(x=>/China, Mainland|United Kingdom/.test(x.innerText)&&x.innerText.includes("Worse")).length===2'));assert(await evaluate('document.querySelector("#tic-stock-flow").innerText.includes("-1/9 to 0/1")'));}
 const downloadDir=path.join(profile,"download");fs.mkdirSync(downloadDir);await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});const output=path.join(downloadDir,"quantai-tic-stock-flow-redacted.json");
 const expected=await v.disagreementExport(await v.reviewDisagreement(bytes,hash(bytes))),completed=()=>fs.existsSync(output)&&fs.statSync(output).size>=Buffer.byteLength(expected,"utf8");await evaluate(button("Download redacted JSON"));await until(completed,"redacted export");const first=fs.readFileSync(output,"utf8");assert.equal(first,expected);fs.renameSync(output,path.join(downloadDir,"first.json"));
 await evaluate(button("Download redacted JSON"));await until(completed,"repeat export");assert.equal(fs.readFileSync(output,"utf8"),first);
 for(const width of [390,1280,1536]){await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width===390});assert(await evaluate("document.documentElement.scrollWidth<="+(width+2)+"&&window.innerWidth<="+(width+2)));}
 await evaluate('document.querySelector("#tic-stock-flow select").focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:"Home",code:"Home",windowsVirtualKeyCode:36});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"Home",code:"Home",windowsVirtualKeyCode:36});await until(()=>evaluate('document.querySelector("#tic-stock-flow select").value==="0"'),"keyboard window");await until(()=>evaluate('document.querySelectorAll("#tic-stock-flow [aria-label=\\"All code agreement table\\"] tbody tr").length===7'),"seven code rows");await evaluate('document.querySelectorAll("#tic-stock-flow select")[1].focus()');await call("Input.dispatchKeyEvent",{type:"keyDown",key:"Home",code:"Home",windowsVirtualKeyCode:36});await call("Input.dispatchKeyEvent",{type:"keyUp",key:"Home",code:"Home",windowsVirtualKeyCode:36});await until(()=>evaluate('document.querySelectorAll("#tic-stock-flow select")[1].value==="13005"'),"keyboard native code");await evaluate(button("Clear / cancel"));
 await evaluate(button("Clear / cancel"));await evaluate('(()=>{const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(new TextDecoder().decode(bytes))+'],"local-score-drop.json",{type:"application/json"}));document.querySelector("#dis-file").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');await enter(hash(bytes));await evaluate(button("Review native aggregate"));await until(()=>evaluate('!!document.querySelector("#tic-stock-flow select")'),"drop review");
 await evaluate(button("Clear / cancel"));assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),storage);assert.equal(requests.length,0,JSON.stringify(requests));
 console.log("390/1280/1536 offline Chrome: file pin retry, keyboard filter, drop, deterministic export, clear, zero HTTP/storage/overflow.");
 await call("Browser.close").catch(()=>{});
 }finally{if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();console.log("Fresh test profile retained: "+profile);}
}
run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
