// M631-M636: pinned design conditions, bounded source values, deterministic methodology excerpt.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const ts=require("typescript"),Module=require("node:module"),{execFileSync}=require("node:child_process");
const web=path.resolve(__dirname,".."),rootRepo=path.resolve(web,"../..");
const file=path.join(web,"src","lib","methodologyEvidence.ts"),js=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
const m=new Module(file,module);m.filename=file;m.paths=module.paths;m._compile(js,file);const model=m.exports;
const show=n=>execFileSync("git",["show",model.METHODOLOGY_REVISION+":reports/extension_"+n+"_milestones.md"],{cwd:rootRepo,encoding:"utf8",windowsHide:true});
assert.equal(model.METHODOLOGY_REVISION,"2110c761b18f64cc2f819cd7f550f167c342684f");
const anchors={
 "prospective-fixture":["80 train/28 tune/28 calibration/52 test/36","-0.01692 (0/4 positive)","+0.73634 (4/4 positive)","92.3% coverage"],
 "finite-calibration":["16 frozen design cells, 768 panel realizations","n=128,h=4,phi=.6","85% [72,94]","29% [17,44]","27% [15,42]","17% [7,30]","69%,12%,19%,8%","94%,71%,71%,54%","6.25%,4.17%,4.17%,8.33%"],
 "adaptive-selection":["12 cells x64 simulated panels","K64,rho0","+.02 [MC CI -.02,+.07]","28% [18,41]","+.32 [+.29,+.36]","+.34 [+.29,+.38]","+.72 [+.67,+.77]","100% [94,100]","84%, repeated peeking 62%"],
 "ragged-estimands":["8 cells x48 independent panels","96 dates, 3 repeated seeds","difference +.18","calendar bias +.17","coverage6% [MC1,17]","own pooled target17%","98% [89,100]","96% [86,99]","calendar2% [0,11]","own target12%","81% [67,91]","88% [75,95]","naive row21% [10,35]","date-block4 98%, block12 92%"],
 "equity-missingness":["1,396 canonical source fingerprints","126,246 start-cohort intervals","108,675 admissible","17,571 unknown","-.029486%","-13.94345%","+2.75823%","[.08951%,14.00757%]","expected125,249, known120,739, unknown4,510","+.05300%","-3.54973%","+.77126%","[.24591%,3.84674%]","admits zero known"],
 "archive-completion":["2,258 CSVs","113 monthly decisions","276,433 complete canonical bars","274,514 valid EOD clocks","1,919 missing","4,290 selected asset-months/94 assets","130,214 member-days","zero eligible across all 113 months","2,522 asset-months/84 assets","76,456 planned/observed member-days",".42290, member-day .46563",".42251/.46527"],
 "dependence-es":["252 checks, 12 historical LPs","2.776e-17",".002797/.000243/.002141","+.001883/+.000473/-.001090","equity 2/4 all policies","multiasset marginal 2/4/historical 3/4"],
 "path-order":["9 chronological paths x9 orders=81 verified",".580232 to .907472 (terminal NAV .572486)",".055943 to .310207 (NAV1.102638)",".247262 to .625033 (NAV.970842)","error6.6613e-16"],
 "unknown-calibration":["11 scores, 4 known/7 unknown","128 assignments","[.14545455,.65818182]","[.18254545,.53890909]","35 assignments","[.21090909,.50545455]","[.18254545,.50072727]","[.18254545,.50254545]","prevalence 5/11"],
 "paired-labels":["12 generated nodes,8 unknown","[3,5]","182 individual assignments","51 pooled count configurations","32 metric envelope checks,zero violations","[-.44755245,+.25174825]","[-.71428571,+.52380952]","[-.44761905,+.25238095]","[-1.10470686,+.42858345]"]
};
assert.equal(model.STUDIES.length,10);assert.equal(Object.keys(anchors).length,10);
assert.equal(model.STUDIES.filter(s=>s.kind==="actual local metadata audit").length,2);
for(const study of model.STUDIES){
 const source=show(study.source);
 assert(source.includes(study.receipt),study.id);
 for(const token of anchors[study.id])assert(source.includes(token),study.id+": "+token);
 assert(study.rows.every(r=>r.length===study.columns.length),study.id);
 assert(study.design&&study.limits&&study.practice);
 assert.equal(model.studySource(study.id),"https://github.com/Rameshwor34/quantai/blob/"+model.METHODOLOGY_REVISION+"/reports/extension_"+study.source+"_milestones.md");
 const excerpt=JSON.parse(model.studyText(study.id));
 assert.equal(excerpt.source_url,model.studySource(study.id));assert.equal(excerpt.source,study.source);assert.equal(excerpt.id,study.id);assert.equal(excerpt.kind,study.kind);assert.deepEqual(excerpt.rows,study.rows);
 assert.equal(model.studyText(study.id),model.studyText(study.id));
}
assert.deepEqual(model.QUESTIONS.map(q=>model.studiesFor(q.value).length),[3,1,2,2,2]);
assert.throws(()=>model.studyFor("constructor"),/Unknown/);assert.throws(()=>model.studiesFor("../"),/Unknown/);
console.log("Ten source-pinned methodology studies, exact evidence anchors, conditions/units and deterministic selected-study export passed.");
// Optional end-to-end smoke test against the freshly exported static site.
// Requires locally installed Chrome (or QUANTAI_CHROME_PATH); no external services.
async function browserSmoke() {
  const http = require("node:http");
  const os = require("node:os");
  const {spawn} = require("node:child_process");
  const root = path.resolve(web,"out");
  const base = "/quantai/app/";
  const chrome = process.env.QUANTAI_CHROME_PATH || "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
  const profile = fs.mkdtempSync(path.join(os.tmpdir(),"quantai-methodology-v16-"));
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
    await call("Page.navigate",{url:origin+base+"method/#research-evidence-audit"});
    const block='document.querySelector("#methodology-evidence")';
    await until(()=>evaluate(block+'?.querySelector("[data-methodology-study=finite-calibration]") && document.body.innerText.toLowerCase().includes("published evidence version")'),"methodology explorer");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    assert(await evaluate('window.innerWidth <= 400'));
    assert(await evaluate(block+'.innerText.includes("85% [72,94]") && '+block+'.innerText.includes("17% [7,30]")'));
    await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
    await evaluate(block+'.querySelector("select").focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
    await until(()=>evaluate(block+'.querySelector("select").value==="labels" && '+block+'.querySelector("[data-methodology-study=unknown-calibration]")!==null'),"keyboard question selection");
    await evaluate(block+'.querySelectorAll("select")[1].focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
    await until(()=>evaluate(block+'.querySelector("[data-methodology-study=paired-labels]")!==null'),"keyboard study selection");
    assert(await evaluate(block+'.innerText.includes("[-.44755245,+.25174825]") && '+block+'.innerText.includes("[-.71428571,+.52380952]")'));
    await evaluate(block+'.querySelector("summary").focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",text:" ",windowsVirtualKeyCode:32});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
    await until(()=>evaluate(block+'.querySelector("details").open && '+block+'.innerText.includes("No assignment probabilities")'),"keyboard limits");
    await evaluate(`(()=>{const select=${block}.querySelector("select");select.value="metadata";select.dispatchEvent(new Event("change",{bubbles:true}));})()`);
    await until(()=>evaluate(block+'.querySelector("[data-methodology-study=equity-missingness]") && '+block+'.innerText.toLowerCase().includes("actual local metadata audit")'),"actual metadata distinction");
    assert(await evaluate(block+'.innerText.includes("126,246 / 108,675 / 17,571") && '+block+'.innerText.includes("125,249 / 120,739 / 4,510")'));
    await evaluate(`(()=>{const select=${block}.querySelectorAll("select")[1];select.value="archive-completion";select.dispatchEvent(new Event("change",{bubbles:true}));})()`);
    await until(()=>evaluate(block+'.querySelector("[data-methodology-study=archive-completion]") && '+block+'.innerText.includes("4,290") && '+block+'.innerText.includes("2,522")'),"actual archive sensitivity");
    const source=await evaluate('Array.from('+block+'.querySelectorAll("a")).find(a=>a.textContent.includes("Pinned source:")).href');
    assert.equal(source,model.studySource("archive-completion"));
    const downloadDir=path.join(profile,"downloads");fs.mkdirSync(downloadDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download selected study")).click()');
    const download=path.join(downloadDir,"quantai-methodology-archive-completion.json");
    await until(()=>fs.existsSync(download),"offline selected-study download");
    assert.equal(fs.readFileSync(download,"utf8"),model.studyText("archive-completion"));
    await evaluate(`(()=>{const select=${block}.querySelector("select");select.value="dependence";select.dispatchEvent(new Event("change",{bubbles:true}));})()`);
    await until(()=>evaluate(block+'.querySelector("[data-methodology-study=dependence-es]")!==null'),"synthetic panel distinction");
    await evaluate(`(()=>{const select=${block}.querySelectorAll("select")[1];select.value="path-order";select.dispatchEvent(new Event("change",{bubbles:true}));})()`);
    await until(()=>evaluate(block+'.querySelector("[data-methodology-study=path-order]") && '+block+'.innerText.includes(".907472")'),"path-order study");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    assert(await evaluate('document.querySelector("#public-receipt-audit") && document.querySelector("#command-plan-builder") && document.querySelector("#corrected-graph-evidence") ? true:false'));
    console.log("Offline mobile question/study keyboard controls, limits, actual metadata distinction, exact source and download, synthetic path values and previous workflows passed.");
    await call("Browser.close").catch(()=>{});
  } finally {
    if(ws) ws.close();
    if(child && child.exitCode===null) child.kill();
    server.close();
    // The profile is newly created and checked to be inside the system temp directory.
    await pause(500);
    if(path.resolve(profile).startsWith(path.resolve(os.tmpdir())+path.sep+"quantai-methodology-v16-")) {
      try { fs.rmSync(profile,{recursive:true,force:true,maxRetries:2,retryDelay:200}); } catch {}
    }
  }
}
if(process.argv.includes("--browser"))browserSmoke().catch(e=>{console.error(e);process.exitCode=1;});
