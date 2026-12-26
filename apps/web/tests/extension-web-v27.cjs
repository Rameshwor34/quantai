// M1067–1074: private strategy intake, strict CSV contract, local aggregate receipt and browser parity.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript");
const {webcrypto,createHash}=require("node:crypto");globalThis.crypto??=webcrypto;
const Module=require("node:module"),web=path.resolve(__dirname,".."),file=path.join(web,"src/lib/externalStrategyValidation.ts");
const js=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
const m=new Module(file,module);m.filename=file;m.paths=module.paths;m._compile(js,file);const v=m.exports;
const enc=s=>new TextEncoder().encode(s);
const gross={basis:"gross",calendar:"business_daily"};
const sample="date,strategy_return,benchmark_return,turnover\n2024-01-02,0.1,0.02,0.5\n2024-01-03,-0.2,-0.01,1\n2024-01-05,0.05,0,0.25\n";
const base="date,strategy_return,benchmark_return\n";
const withT="date,strategy_return,benchmark_return,turnover\n";
const rows=(n,ret,turnover)=>{const start=Date.UTC(2020,0,1),header=turnover===undefined?base:withT;return header+Array.from({length:n},(_,i)=>new Date(start+i*86400000).toISOString().slice(0,10)+","+ret+",0"+(turnover===undefined?"":","+turnover)).join("\n")+"\n";};
const fixtureCases=[
 {label:"sample",csv:sample,d:gross},
 {label:"net_declared",csv:sample,d:{...gross,basis:"net"}},
 {label:"demo",csv:v.DEMO_CSV,d:gross},
 {label:"zero_and_no_turnover",csv:base+"2024-01-02,-0,0\n2024-01-03,0e99,0\n",d:gross},
 {label:"calendar",csv:base+"2024-02-29,1e+0,0.01\n2024-03-02,-0.8,0.02\n",d:{basis:"gross",calendar:"calendar_daily"}},
 {label:"consistent_crlf",csv:sample.replace(/\n/g,"\r\n"),d:gross},
 {label:"no_terminal_newline",csv:sample.slice(0,-1),d:gross},
 {label:"invalid_nav_scenario",csv:withT+"2024-01-02,-0.99,0,10\n2024-01-03,0.1,0,0\n",d:gross},
 {label:"nominal_weekday_gaps",csv:base+"1900-01-01,0.001,0\n2199-12-31,-0.001,0\n",d:gross},
 {label:"cost_numeric_domain",csv:rows(900,-.48,10),d:{basis:"gross",calendar:"calendar_daily"}},
 {label:"max_row_bound",csv:rows(4096,0),d:{basis:"gross",calendar:"calendar_daily"}},
];
const hostileCases=[
 {label:"bom",csv:"\ufeff"+sample,d:gross},
 {label:"mixed_newline",csv:sample.replace("\n","\r\n"),d:gross},
 {label:"double_trailing",csv:sample+"\n",d:gross},
 {label:"duplicate_date",csv:sample.replace("2024-01-03","2024-01-02"),d:gross},
 {label:"reverse_date",csv:sample.replace("2024-01-03","2024-01-01"),d:gross},
 {label:"invalid_leap",csv:sample.replace("2024-01-02","2023-02-29"),d:gross},
 {label:"out_of_range_date",csv:sample.replace("2024-01-02","1899-01-02"),d:gross},
 {label:"weekend",csv:sample.replace("2024-01-05","2024-01-06"),d:gross},
 {label:"blank_pair",csv:sample.replace("0.1,0.02","0.1,"),d:gross},
 {label:"quoted",csv:sample.replace("0.1,",'"0.1",'),d:gross},
 {label:"plus_mantissa",csv:sample.replace("0.1,","+0.1,"),d:gross},
 {label:"formula",csv:sample.replace("0.1,","=1+2,"),d:gross},
 {label:"leading_zero",csv:sample.replace("0.1,","00.1,"),d:gross},
 {label:"leading_space",csv:sample.replace("0.1,"," 0.1,"),d:gross},
 {label:"underflow",csv:sample.replace("0.1,","1e-9999,"),d:gross},
 {label:"nonfinite",csv:sample.replace("0.1,","1e9999,"),d:gross},
 {label:"minus_one",csv:sample.replace("0.1,","-1,"),d:gross},
 {label:"large_return",csv:sample.replace("0.1,","11,"),d:gross},
 {label:"turnover_negative",csv:sample.replace("0.5\n","-0.5\n"),d:gross},
 {label:"turnover_large",csv:sample.replace("0.5\n","11\n"),d:gross},
 {label:"one_row",csv:base+"2024-01-02,0,0\n",d:gross},
 {label:"extra_col",csv:sample.replace("0.5\n","0.5,7\n"),d:gross},
 {label:"invalid_declaration",csv:sample,d:{...gross,basis:""}},
 {label:"row_bound",csv:rows(4097,0),d:{basis:"gross",calendar:"calendar_daily"}},
 {label:"compounded_numeric_bound",csv:rows(300,10),d:{basis:"gross",calendar:"calendar_daily"}},
];
function near(a,b){assert(Math.abs(a-b)<=1e-12*Math.max(1,Math.abs(b)),JSON.stringify([a,b]));}
async function run(){
  const outputs=[];
  for(const {label,csv,d} of fixtureCases){
    const b=await v.validateExternalCsv(enc(csv),d),receipt=await v.browserReceipt(b);
    const envelope=JSON.parse(receipt);assert.equal(envelope.body.scope,"descriptive_only");
    assert.equal(envelope.schema,"quantai-external-strategy-validation-browser-envelope-v1");
    assert.equal(envelope.body.input.sha256,createHash("sha256").update(csv).digest("hex"));
    assert.equal(envelope.encoding,"sorted_keys_ecmascript_json_utf8");
    assert.equal(envelope.content_sha256,createHash("sha256").update(JSON.stringify(envelope.body)).digest("hex"));
    assert.equal(await v.browserReceipt(b),receipt);
    assert(!receipt.includes('"rows"')&&!receipt.includes('"filename"')&&!receipt.includes('"path"'));
    outputs.push({label,csv,d,body:b});
  }
  const s=outputs[0].body;
  assert.equal(s.input.sha256,"3d5563062ee23ad3a98f588a5bd7b777bcfdbbe665e09184116bc83c80dce435");
  near(s.strategy.total_return,-.076);near(s.strategy.annual_mean_return,-4.2);near(s.strategy.annual_volatility,2.5514701644346154);near(s.strategy.sharpe_zero_rf,-1.6461097835062029);near(s.strategy.max_drawdown,.2);
  near(s.paired.annual_mean_difference,-5.04);near(s.paired.annual_tracking_error,2.3492126340542274);
  near(s.cost_sensitivity.scenarios[4].strategy.total_return,-.084952515625);assert.equal(s.coverage.unobserved_nominal_slots,1);
  assert.equal(outputs[1].body.cost_sensitivity.status,"withheld_reported_net");
  assert.equal(outputs[3].body.strategy.sharpe_zero_rf,null);assert.equal(outputs[3].body.paired.information_ratio,null);
  assert.equal(outputs[3].body.cost_sensitivity.status,"withheld_missing_turnover");
  assert.equal(outputs[7].body.cost_sensitivity.scenarios[4].status,"invalid_nonpositive_nav");
  assert.equal(outputs[9].body.cost_sensitivity.scenarios[4].status,"invalid_numeric_domain");
  assert.equal(outputs[10].body.coverage.observations,4096);
  for(const {label,csv,d} of hostileCases) await assert.rejects(()=>v.validateExternalCsv(enc(csv),d),undefined,label);
  await assert.rejects(()=>v.validateExternalCsv(new Uint8Array(v.MAX_BYTES+1),gross));
  assert.throws(()=>v.readCsv(new Uint8Array([255]),gross));
  const pageText=fs.readFileSync(path.join(web,"src/app/validate/page.tsx"),"utf8");
  assert(!/\b(fetch|localStorage|sessionStorage|XMLHttpRequest|WebSocket)\b/.test(pageText));
  if(process.argv.includes("--parity")) console.log(JSON.stringify({valid:outputs,hostile:hostileCases}));
  else console.log("Validated 11 receipt fixtures, 27 hostile controls, exact hand oracle, no double costs, no raw export, and no network or persistent-storage calls.");
}

async function browserSmoke(){
  const http=require("node:http"),os=require("node:os"),{spawn}=require("node:child_process");
  const root=process.env.QUANTAI_WEB_OUT||path.resolve(web,"out"),base="/quantai/app/";
  const chrome=process.env.QUANTAI_CHROME_PATH||"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
  const profile=fs.mkdtempSync(path.join(os.tmpdir(),"quantai-validation-v27-"));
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
  async function until(f,label,timeout=20000){
    const end=Date.now()+timeout;while(Date.now()<end){try{const v=await f();if(v)return v;}catch{}await pause(100);}
    throw Error("Timed out: "+label);
  }
  try{
    await new Promise((resolve,reject)=>{server.once("error",reject);server.listen(0,"127.0.0.1",resolve);});
    const origin="http://127.0.0.1:"+server.address().port;
    child=spawn(chrome,["--headless=new","--disable-gpu","--disable-background-networking","--no-first-run","--no-default-browser-check","--remote-debugging-port=0","--user-data-dir="+profile,"about:blank"],{windowsHide:true,stdio:"ignore"});
    let launchError;child.on("error",e=>launchError=e);
    const active=path.join(profile,"DevToolsActivePort"),port=await until(()=>fs.existsSync(active)&&fs.readFileSync(active,"utf8").trim().split(/\r?\n/)[0],"Chrome startup");
    if(launchError)throw launchError;
    const page=await until(async()=>{const r=await fetch("http://127.0.0.1:"+port+"/json/list");return(await r.json()).find(p=>p.type==="page");},"CDP target");
    ws=new WebSocket(page.webSocketDebuggerUrl);
    await new Promise((resolve,reject)=>{ws.addEventListener("open",resolve,{once:true});ws.addEventListener("error",reject,{once:true});});
    ws.addEventListener("message",e=>{
      const msg=JSON.parse(e.data);
      if(watchNetwork&&msg.method==="Network.requestWillBeSent"&&/^https?:/.test(msg.params.request.url))requests.push({url:msg.params.request.url,type:msg.params.type,method:msg.params.request.method});
      const p=pending.get(msg.id);if(p){pending.delete(msg.id);clearTimeout(p.timer);msg.error?p.reject(Error(msg.error.message)):p.resolve(msg.result);}
    });
    function call(method,params={}){
      return new Promise((resolve,reject)=>{
        const id=++next,timer=setTimeout(()=>{pending.delete(id);reject(Error("CDP timeout: "+method));},15000);
        pending.set(id,{resolve,reject,timer});ws.send(JSON.stringify({id,method,params}));
      });
    }
    async function evaluate(expression){const r=await call("Runtime.evaluate",{expression,returnByValue:true});if(r.exceptionDetails)throw Error("Evaluation failed");return r.result.value;}
    const button=label=>"Array.from(document.querySelectorAll('#strategy-validation button')).find(b=>b.textContent.includes("+JSON.stringify(label)+")).click()";
    await call("Page.enable");await call("DOM.enable");await call("Network.enable");
    await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
    await call("Page.navigate",{url:origin+base+"validate/"});
    await until(()=>evaluate('document.querySelector("#strategy-csv")?.disabled===true && typeof crypto.subtle.digest==="function"'),"local route loaded");
    await pause(1400);
    assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
    const persistentBefore=await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])');
    await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
    watchNetwork=true;
    await evaluate(button("Try synthetic demo"));
    await until(()=>evaluate('document.querySelector("#validation-report")?.innerText.includes("Descriptive only".toUpperCase()) || document.querySelector("#validation-report")?.innerText.includes("Paired benchmark metrics")'),"offline demo report");
    assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
    const downloadDir=path.join(profile,"downloads");fs.mkdirSync(downloadDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
    const out=path.join(downloadDir,"quantai-strategy-validation-browser.json");
    await evaluate(button("Download aggregate JSON"));
    await until(()=>fs.existsSync(out),"aggregate download");
    const first=fs.readFileSync(out,"utf8"),expected=await v.browserReceipt(await v.validateExternalCsv(enc(v.DEMO_CSV),gross));
    assert.equal(first,expected);
    fs.renameSync(out,path.join(downloadDir,"first.json"));
    await evaluate(button("Download aggregate JSON"));
    await until(()=>fs.existsSync(out),"repeat aggregate download");assert.equal(fs.readFileSync(out,"utf8"),first);
    await call("Emulation.setEmulatedMedia",{media:"print"});
    assert(await evaluate('getComputedStyle(document.querySelector("#strategy-csv").closest(".print\\\\:hidden")).display==="none"'));
    assert(await evaluate('getComputedStyle(document.querySelector("#validation-report")).display!=="none"'));
    await call("Emulation.setEmulatedMedia",{media:"screen"});
    await evaluate(button("Clear / cancel"));await until(()=>evaluate('!document.querySelector("#validation-report")'),"clear prior report");
    // Keyboard-native declarations: demo set gross/business; End selects net/calendar.
    for(const i of [0,1]){
      await evaluate('document.querySelectorAll("#strategy-validation select")['+i+'].focus()');
      await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
      await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
    }
    await until(()=>evaluate('document.querySelectorAll("#strategy-validation select")[0].value==="net"&&document.querySelectorAll("#strategy-validation select")[1].value==="calendar_daily"'),"keyboard declarations");
    const sampleFile=path.join(profile,"private-synthetic-input.csv");fs.writeFileSync(sampleFile,sample);
    const doc=await call("DOM.getDocument"),input=(await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#strategy-csv"})).nodeId;
    await call("DOM.setFileInputFiles",{nodeId:input,files:[sampleFile]});
    await until(()=>evaluate('document.querySelector("#validation-report")?.innerText.includes("No double deduction")'),"local file report");
    assert(await evaluate('document.querySelector("#strategy-csv").files.length===0'));
    assert(await evaluate('!document.body.innerText.includes("private-synthetic-input.csv")'));
    const corrupt=path.join(profile,"synthetic-invalid.csv");fs.writeFileSync(corrupt,sample.replace("0.1,", "=1+1,"));
    await call("DOM.setFileInputFiles",{nodeId:input,files:[corrupt]});
    await until(()=>evaluate('document.querySelector("#strategy-validation [role=alert]")?.innerText.includes("No report was retained")'),"hostile file fail closed");
    assert(await evaluate('!document.querySelector("#validation-report")'));
    // Exercise the drop target with an actual File and DataTransfer object.
    await evaluate('(()=>{ const d=new DataTransfer();d.items.add(new File(['+JSON.stringify(sample)+'],"synthetic-drop.csv",{type:"text/csv"}));document.querySelector("#strategy-csv").parentElement.dispatchEvent(new DragEvent("drop",{bubbles:true,cancelable:true,dataTransfer:d}));return true;})()');
    await until(()=>evaluate('document.querySelector("#validation-report")?.innerText.includes("No double deduction")'),"drop retry");
    await evaluate(button("Clear / cancel"));
    await until(()=>evaluate('!document.querySelector("#validation-report") && !document.querySelector("#strategy-validation [role=alert]")'),"clear after drop");
    assert.equal(await evaluate('JSON.stringify([Object.keys(localStorage),Object.keys(sessionStorage)])'),persistentBefore);
    assert.equal(requests.filter(r=>["Fetch","XHR"].includes(r.type)||r.method==="POST").length,0,JSON.stringify(requests));
    assert(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+2'));
    console.log("390px offline Chrome: synthetic demo and native local file, keyboard declarations, malformed input fail-closed, drop retry, print media, exact repeat browser receipt, clearing, no upload/fetch or persistent storage change passed.");
    await call("Browser.close").catch(()=>{});
  }finally{
    if(ws)ws.close();if(child&&child.exitCode===null)child.kill();server.close();
    // Preserve bounded fresh test profile for post-run evidence; never recursively delete user paths.
    console.log("Test profile retained: "+profile);
  }
}

run().then(()=>process.argv.includes("--browser")?browserSmoke():null).catch(e=>{console.error(e);process.exitCode=1;});
