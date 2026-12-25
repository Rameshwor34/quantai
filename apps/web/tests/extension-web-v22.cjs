// M871-M876: source-pinned analytic Gaussian joint risk; no observations.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const ts=require("typescript"),Module=require("node:module"),{execFileSync}=require("node:child_process");
const web=path.resolve(__dirname,".."),rootRepo=path.resolve(web,"../..");
const file=path.join(web,"src","lib","jointDependenceWitness.ts"),js=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
const m=new Module(file,module);m.filename=file;m.paths=module.paths;m._compile(js,file);const model=m.exports;
const close=(a,b,tol=1e-12)=>assert(Math.abs(a-b)<=tol,a+" != "+b);
function parityRows(){return model.TRUE_RHOS.flatMap(t=>model.FORECAST_RHOS.flatMap(f=>model.PORTFOLIOS.map(p=>model.jointDependence(t,f,p.value))));}
function contract(){
 assert.equal(model.JOINT_REVISION,"99157942d3a76a435b659b1dd82efc937dfa0730");
 const source=execFileSync("git",["show",model.JOINT_REVISION+":src/quantai/validate/joint_forecast_dependence.py"],{cwd:rootRepo,encoding:"utf8",windowsHide:true});
 assert(source.includes("DIM=4")&&source.includes("TRUE_RHOS=(0.,.6)")&&source.includes("FORECAST_RHOS=(0.,.6,.9)")&&source.includes("TAIL=.05"));
 close(model.normalSurvival(0),.5);close(model.normalSurvival(1),.15865525393145707);close(model.normalSurvival(-1),.8413447460685429);
 close(model.normalQuantile95(),1.6448536269514722);
 assert.throws(()=>model.normalSurvival(9),/bounded analytic/);
 const matched=model.jointDependence(.6,.6,"equal_weight"),equal=model.jointDependence(.6,0,"equal_weight"),contrast=model.jointDependence(.6,0,"zero_net_contrast"),over=model.jointDependence(.6,.9,"zero_net_contrast");
 close(matched.known_kl_regret,0);close(matched.known_variogram_regret,0);close(matched.tail.known_breach_probability,.05);
 close(equal.tail.true_variance,.7);close(equal.tail.forecast_variance,.25);close(contrast.tail.true_variance,.2);close(contrast.tail.forecast_variance,.5);
 assert(equal.tail.var_error<0&&equal.tail.known_breach_probability>.15);
 assert(contrast.tail.var_error>0&&contrast.tail.known_breach_probability<.05);
 assert(over.tail.known_breach_probability>.20);
 const rows=parityRows();assert.equal(rows.length,12);
 for(const r of rows){assert.equal(r.marginal_coverage,.9);assert(r.true_covariance.eigenvalues.common>0&&r.forecast_covariance.eigenvalues.orthogonal>0);assert(r.tail.forecast_es>r.tail.forecast_var);assert(r.known_kl_regret>=0&&r.known_variogram_regret>=0);assert(r.tail.known_breach_probability>=0&&r.tail.known_breach_probability<=1);}
 assert.throws(()=>model.jointDependence(.3,0,"equal_weight"),/Unknown fixed/);
 assert.throws(()=>model.jointDependence(0,1,"equal_weight"),/Unknown fixed/);
 assert.throws(()=>model.jointDependence(0,0,"arbitrary"),/Unknown fixed/);
 assert.equal(model.jointWitnessText(.6,.9,"zero_net_contrast"),model.jointWitnessText(.6,.9,"zero_net_contrast"));
 assert(!model.jointWitnessText(.6,.9,"zero_net_contrast").includes("observed_breach_rate"));
 console.log("All 12 population-known Gaussian choices, exact normal-tail anchors, dependence reversal, strict allowed controls and deterministic export passed.");
}
// Optional end-to-end smoke test against the freshly exported static site.
// Requires locally installed Chrome (or QUANTAI_CHROME_PATH); no external services.
async function browserSmoke() {
  const http = require("node:http");
  const os = require("node:os");
  const {spawn} = require("node:child_process");
  const root = path.resolve(web,"out");
  const base = "/quantai/app/";
  const chrome = process.env.QUANTAI_CHROME_PATH || "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
  const profile = fs.mkdtempSync(path.join(os.tmpdir(),"quantai-joint-v22-"));
  const types = {".html":"text/html",".js":"application/javascript",".css":"text/css",".json":"application/json",".svg":"image/svg+xml",".woff2":"font/woff2"};
  const server = http.createServer((request,response)=>{
    const url = new URL(request.url,"http://localhost");
    if (!url.pathname.startsWith(base)) {response.writeHead(404); return response.end();}
    let target = path.resolve(root,decodeURIComponent(url.pathname.slice(base.length)));
    if (target!==root && !target.startsWith(root+path.sep)) {response.writeHead(403); return response.end();}
    if (fs.existsSync(target) && fs.statSync(target).isDirectory()) target=path.join(target,"index.html");
    if (!fs.existsSync(target)) {response.writeHead(404); return response.end();}
    response.setHeader("Content-Type",types[path.extname(target)] || "application/octet-stream");
    fs.createReadStream(target).pipe(response);
  });
  let child, ws, next = 0;
  const pending = new Map();
  const pause = ms => new Promise(r=>setTimeout(r,ms));
  async function until(fn, label, timeout=20000) {
    const end=Date.now()+timeout;
    while(Date.now()<end) {try {const v=await fn(); if(v) return v;}catch{} await pause(150);}
    throw Error("Timed out: "+label);
  }
  try {
    await new Promise((resolve,reject)=>{server.once("error",reject);server.listen(0,"127.0.0.1",resolve);});
    const origin="http://127.0.0.1:"+server.address().port;
    child=spawn(chrome,["--headless=new","--disable-gpu","--disable-background-networking","--no-first-run","--no-default-browser-check","--remote-debugging-port=0","--user-data-dir="+profile,"about:blank"],{windowsHide:true,stdio:"ignore"});
    let spawnError; child.on("error",e=>spawnError=e);
    const active=path.join(profile,"DevToolsActivePort");
    const port=await until(()=>fs.existsSync(active) && fs.readFileSync(active,"utf8").trim().split(/\r?\n/)[0],"Chrome startup");
    if (spawnError) throw spawnError;
    const page=await until(async()=>{const r=await fetch("http://127.0.0.1:"+port+"/json/list");return (await r.json()).find(p=>p.type==="page");},"CDP target");
    ws=new WebSocket(page.webSocketDebuggerUrl);
    await new Promise((resolve,reject)=>{ws.addEventListener("open",resolve,{once:true});ws.addEventListener("error",reject,{once:true});});
    ws.addEventListener("message",e=>{const msg=JSON.parse(e.data);const p=pending.get(msg.id);if(p){pending.delete(msg.id);clearTimeout(p.timer);msg.error?p.reject(Error(msg.error.message)):p.resolve(msg.result);}});
    function call(method,params={}) {
      return new Promise((resolve,reject)=>{const id=++next;const timer=setTimeout(()=>{pending.delete(id);reject(Error("CDP timeout: "+method));},15000);pending.set(id,{resolve,reject,timer});ws.send(JSON.stringify({id,method,params}));});
    }
    async function evaluate(expression){const result=await call("Runtime.evaluate",{expression,returnByValue:true}); if(result.exceptionDetails) throw Error("Evaluation failed");return result.result.value;}
    await call("Page.enable");
    await call("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
    await call("Network.enable");
    await call("Page.navigate",{url:origin+base+"method/#joint-dependence-witness"});
    const block='document.querySelector("#joint-dependence-witness")';
    await until(()=>evaluate(block+'?.innerText.includes("True rho 0.6, forecast rho 0") && document.body.innerText.toLowerCase().includes("published evidence version")'),"hydrated joint dependence");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    assert(await evaluate('window.innerWidth <= 400'));
    const initial=model.jointDependence(.6,0,"equal_weight");
    assert(await evaluate(block+'.innerText.includes("'+(initial.tail.known_breach_probability*100).toFixed(4)+'%")'));
    await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
    await evaluate(block+'.querySelectorAll("select")[2].focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
    const contrast=model.jointDependence(.6,0,"zero_net_contrast");
    await until(()=>evaluate(block+'.querySelectorAll("select")[2].value==="zero_net_contrast" && '+block+'.innerText.includes("'+(contrast.tail.known_breach_probability*100).toFixed(4)+'%")'),"keyboard contrast reversal");
    await evaluate(block+'.querySelectorAll("select")[1].focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
    const high=model.jointDependence(.6,.9,"zero_net_contrast");
    await until(()=>evaluate(block+'.querySelectorAll("select")[1].value==="0.9" && '+block+'.innerText.includes("'+(high.tail.known_breach_probability*100).toFixed(4)+'%")'),"keyboard forecast dependence");
    await evaluate(block+'.querySelector("select").focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"Home",code:"Home",windowsVirtualKeyCode:36});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"Home",code:"Home",windowsVirtualKeyCode:36});
    await until(()=>evaluate(block+'.querySelector("select").value==="0" && '+block+'.innerText.includes("True rho 0, forecast rho 0.9")'),"keyboard true dependence");
    const downloadDir=path.join(profile,"downloads");fs.mkdirSync(downloadDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download analytic")).click()');
    const download=path.join(downloadDir,"quantai-analytic-joint-gaussian-witness.json");
    await until(()=>fs.existsSync(download),"offline analytic aggregate download");
    const first=fs.readFileSync(download,"utf8"),expected=model.jointWitnessText(0,.9,"zero_net_contrast");
    function compare(a,b){
      if(typeof a==="number"&&typeof b==="number"){assert(Math.abs(a-b)<=1e-11*Math.max(Math.abs(a),Math.abs(b),1));return;}
      if(a&&b&&typeof a==="object"&&typeof b==="object"){assert.deepEqual(Object.keys(a),Object.keys(b));for(const k of Object.keys(a))compare(a[k],b[k]);return;}
      assert.equal(a,b);
    }
    compare(JSON.parse(first),JSON.parse(expected));
    fs.renameSync(download,path.join(downloadDir,"first-joint.json"));
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download analytic")).click()');
    await until(()=>fs.existsSync(download),"repeat offline download");assert.equal(fs.readFileSync(download,"utf8"),first);
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Reset joint")).click()');
    await until(()=>evaluate(block+'.querySelector("select").value==="0.6" && '+block+'.querySelectorAll("select")[1].value==="0" && '+block+'.querySelectorAll("select")[2].value==="equal_weight"'),"reset");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    assert(await evaluate('document.querySelector("#selective-witness")!==null'));
    console.log("Offline mobile true/forecast/portfolio keyboard, analytic dependence reversal, known breach, repeated exact same-browser aggregate export and reset passed.");
    await call("Browser.close").catch(()=>{});
  } finally {
    if(ws) ws.close();
    if(child && child.exitCode===null) child.kill();
    server.close();
    // The profile is newly created and checked to be inside the system temp directory.
    await pause(500);
    if(path.resolve(profile).startsWith(path.resolve(os.tmpdir())+path.sep+"quantai-joint-v22-")) {
      try { fs.rmSync(profile,{recursive:true,force:true,maxRetries:2,retryDelay:200}); } catch {}
    }
  }
}
if(process.argv.includes("--parity"))process.stdout.write(JSON.stringify(parityRows()));else {contract();if(process.argv.includes("--browser"))browserSmoke().catch(e=>{console.error(e);process.exitCode=1;});}
