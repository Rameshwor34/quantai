// M431-M436: source-pinned readiness and offline state filter.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const ts=require("typescript"),Module=require("node:module"),{execFileSync}=require("node:child_process");
const web=path.resolve(__dirname,".."),root=path.resolve(web,"../..");
const file=path.join(web,"src","lib","evidenceAudit.ts");
const js=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
const m=new Module(file,module);m.filename=file;m.paths=module.paths;m._compile(js,file);
const audit=m.exports;
const show=p=>execFileSync("git",["show",audit.AUDIT_REVISION+":"+p],{cwd:root,encoding:"utf8",windowsHide:true});
assert.equal(audit.AUDIT_REVISION,"31526050dd2643fe6780f1ef384964464991fe47");
const ids=audit.DOCS.slice(0,audit.REGISTER_COUNT).flatMap(d=>[...show(d.path).matchAll(/^\|\s*M(\d+)\s*\|/gm)].map(v=>Number(v[1])));
assert.deepEqual(ids,Array.from({length:400},(_,i)=>i+1));
const r400=show("reports/extension_400_milestones.md"),r320=show("reports/extension_320_milestones.md"),r280=show("reports/extension_280_milestones.md");
for(const token of ["20/30 completed pairs","No H3/leaderboard","189 complete months","165 OOS months",".039443/.034735/.035669/.008222","203,769 nodes","234,355 edges","157,205 unknown","[-.75451,+.75625]","c660e0f9faa1aeb27a0efbb74bd1877c0b6300b8aaf17a981667968b377643c5"])assert(r400.includes(token),token);
for(const token of ["zero rows, assets, sessions and member-slots","1,728,300 rows unverified","93 pins, 81 exact, 12 version drift","2.15.0+cpu"])assert(r320.includes(token),token);
assert(r280.includes("2,700.031 seconds"));
assert.equal(audit.filterReadiness("all").length,9);
assert.equal(audit.filterReadiness("blocked").length,3);
assert.equal(audit.filterReadiness("prerequisite").length,1);
assert.throws(()=>audit.filterReadiness("ready"),/Unknown/);
for(const row of audit.READINESS){assert(row.evidence&&row.prerequisite&&show(row.source));assert(audit.reproductionText().includes(row.evidence));}
const plan=audit.reproductionText();assert(plan.includes("quantai doctor")&&plan.includes("--require-exact")&&plan.includes("--expected-sha256 CHECKPOINT_DIGEST"));
console.log("400 immutable milestone rows, exact source values, bounded state categories and deterministic offline plan verified.");
// Optional end-to-end smoke test against the freshly exported static site.
// Requires locally installed Chrome (or QUANTAI_CHROME_PATH); no external services.
async function browserSmoke() {
  const http = require("node:http");
  const os = require("node:os");
  const {spawn} = require("node:child_process");
  const root = path.resolve(web,"out");
  const base = "/quantai/app/";
  const chrome = process.env.QUANTAI_CHROME_PATH || "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
  const profile = fs.mkdtempSync(path.join(os.tmpdir(),"quantai-audit-v11-"));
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
    const block='document.querySelector("#research-evidence-audit")';
    await until(()=>evaluate('document.body.innerText.toLowerCase().includes("published evidence version")'),"Method hydration");
    assert(await evaluate(block+'?.innerText.includes("-2.03644") && '+block+'?.innerText.includes("-2.01846")'));
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    assert(await evaluate('window.innerWidth <= 400'));
    const href=await evaluate('Array.from('+block+'.querySelectorAll("a")).find(a=>a.textContent.includes("M081")).href');
    assert.equal(href,audit.auditUrl("reports/extension_120_milestones.md"));
    await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
    await evaluate(block+'.querySelectorAll("select")[1].focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
    await until(()=>evaluate(block+'.querySelectorAll("[data-readiness-state]").length===1 && '+block+'.querySelector("[data-readiness-state]").dataset.readinessState==="prerequisite"'),"keyboard readiness filtering");
    await evaluate(block+'.querySelector("[data-readiness-state] summary").focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",text:" ",windowsVirtualKeyCode:32});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
    await until(()=>evaluate(block+'.querySelector("[data-readiness-state] details").open'),"keyboard prerequisite expansion");
    await evaluate(`(()=>{const select=${block}.querySelectorAll("select")[1];select.value="blocked";select.dispatchEvent(new Event("change",{bubbles:true}));})()`);
    await until(()=>evaluate(block+'.querySelectorAll("[data-readiness-state]").length===3 && '+block+'.innerText.includes("ZERO strict") && '+block+'.innerText.includes("20/30 pairs")'),"blocked states offline");
    await evaluate(`(()=>{const select=${block}.querySelector("select");select.value="bounded_real_graph";select.dispatchEvent(new Event("change",{bubbles:true}));})()`);
    await until(()=>evaluate(block+'.querySelectorAll("[data-evidence-class]").length === 1 && '+block+'.querySelector("[data-evidence-class]").dataset.evidenceClass === "bounded_real_graph"'),"offline class filter");
    await evaluate(block+'.querySelector("[data-evidence-class] summary").focus()');
    assert.equal(await evaluate("document.activeElement.tagName"),"SUMMARY");
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",text:" ",windowsVirtualKeyCode:32});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
    await until(()=>evaluate(block+'.querySelector("[data-evidence-class] details").open'),"keyboard evidence expansion");
    assert(await evaluate(block+'.innerText.includes("Unknown reviews cannot establish true-positive yield")'));
    await evaluate(`(()=>{const select=${block}.querySelector("select");select.value="corrected_synthetic";select.dispatchEvent(new Event("change",{bubbles:true}));})()`);
    await until(()=>evaluate(block+'.querySelectorAll("[data-evidence-class]").length===3 && '+block+'.innerText.includes("-2.01846")'),"exact corrected table restored");
    await evaluate('Array.from('+block+'.querySelectorAll("summary")).find(s=>s.textContent.includes("Full selectable")).click()');
    await evaluate(block+'.querySelector("textarea").focus()');
    assert(await evaluate(block+'.querySelector("textarea").selectionEnd === '+block+'.querySelector("textarea").value.length'));
    const downloadDir=path.join(profile,"downloads");
    fs.mkdirSync(downloadDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download reproduction plan")).click()');
    const download=path.join(downloadDir,"quantai-pinned-reproduction-plan.txt");
    await until(()=>fs.existsSync(download),"offline plan download");
    assert.equal(fs.readFileSync(download,"utf8"),audit.reproductionText());
    await call("Network.emulateNetworkConditions",{offline:false,latency:0,downloadThroughput:-1,uploadThroughput:-1});
    await call("Page.navigate",{url:origin+base+"evidence/#research-evidence-audit"});
    await until(()=>evaluate(block+' && document.body.innerText.includes("historical real-data aggregates predate")'),"Real Evidence historical notice");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    console.log("Headless mobile Chrome verified immutable link href, offline filters, keyboard-expanded limits, selectable reproduction text, exact downloaded plan and Real Evidence historical notice.");
    await call("Browser.close").catch(()=>{});
  } finally {
    if(ws) ws.close();
    if(child && child.exitCode===null) child.kill();
    server.close();
    // The profile is newly created and checked to be inside the system temp directory.
    await pause(500);
    if(path.resolve(profile).startsWith(path.resolve(os.tmpdir())+path.sep+"quantai-audit-v11-")) {
      try { fs.rmSync(profile,{recursive:true,force:true,maxRetries:2,retryDelay:200}); } catch {}
    }
  }
}
if (process.argv.includes("--browser")) browserSmoke().catch(e=>{console.error(e);process.exitCode=1;});
