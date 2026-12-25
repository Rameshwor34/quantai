// M231-M236 source-backed audit, immutable Git links and optional local browser test.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const ts=require("typescript"),Module=require("node:module"),{execFileSync}=require("node:child_process");
const web=path.resolve(__dirname,".."),root=path.resolve(web,"../..");
const file=path.join(web,"src","lib","evidenceAudit.ts");
const js=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
const m=new Module(file,module);m.filename=file;m.paths=module.paths;m._compile(js,file);
const audit=m.exports;
const git=(...args)=>execFileSync("git",args,{cwd:root,encoding:"utf8",windowsHide:true});
const show=p=>git("show",audit.AUDIT_REVISION+":"+p);
assert.match(audit.AUDIT_REVISION,/^[a-f0-9]{40}$/);
assert.equal(git("rev-parse",audit.AUDIT_REVISION).trim(),audit.AUDIT_REVISION);
assert.equal(audit.DOCS.length,32);
const ids=[];
for(const [i,doc] of audit.DOCS.entries()){
 const url=new URL(audit.auditUrl(doc.path));
 assert.equal(url.origin,"https://github.com");
 assert.equal(url.pathname,"/Rameshwor34/quantai/blob/"+audit.AUDIT_REVISION+"/"+doc.path);
 const content=show(doc.path);assert(content.length>0);
 if(i<audit.REGISTER_COUNT)ids.push(...[...content.matchAll(/^\|\s*M(\d+)\s*\|/gm)].map(v=>Number(v[1])));
}
assert.deepEqual(ids,Array.from({length:400},(_,i)=>i+1));
assert.throws(()=>audit.auditUrl("../unlisted"),/Unlisted/);
const m120=show("reports/extension_120_milestones.md");
for(const row of audit.REPLAY_ROWS)assert(m120.includes("| "+row.join(" | ")+" |"),"Mismatch: "+row[0]);
for(const s of [audit.REPLAY_REVISION,audit.REPLAY_RECEIPT,"2025-07-22","2026-12-31","1,156 dates","648 penalized","154 output files"])assert(m120.includes(s));
const publicReceipt=JSON.parse(show("reports/public_artifact_receipt.json"));
assert.equal(publicReceipt.snapshot_sha256,audit.PUBLIC_RECEIPT);
assert.equal(publicReceipt.file_count,323);
const evidence=audit.filterAudit("all");
assert.equal(evidence.length,7);
for(const category of audit.CLASS_OPTIONS.slice(1)){
 const entries=audit.filterAudit(category.value);
 assert(entries.length>0&&entries.every(e=>e.category===category.value));
}
assert.throws(()=>audit.filterAudit("unsupported"),/Unknown/);
const graph=show("reports/extension_200_milestones.md");
assert(graph.includes("4,900 nodes per sample")&&/151[-–]180 real/.test(graph)&&graph.includes("zero known positives"));
const licenses=show("DATASETS.md");
assert(licenses.includes("CC BY-NC 4.0")&&licenses.includes("CC BY-NC-ND")&&licenses.includes("Terms of use"));
const plan=audit.reproductionText();assert.equal(plan,audit.reproductionText());
assert(plan.includes(audit.REPLAY_RECEIPT)&&plan.includes(audit.PUBLIC_RECEIPT)&&plan.includes(audit.REPLAY_REVISION));
assert(plan.includes("--verify-receipt")&&!plan.includes("--write-receipt"));
for(const step of audit.STEPS){
 for(const script of [...step.command.matchAll(/scripts\/([a-z_]+\.py)/g)])assert(show("scripts/"+script[1]).length>0);
 assert(plan.includes(step.command));
}
console.log("Verified all 32 pinned Git paths, consecutive 400 milestones, exact M120 metrics and receipts, evidence classes, licensing source text and deterministic reproduction plan.");

// Optional end-to-end smoke test against the freshly exported static site.
// Requires locally installed Chrome (or QUANTAI_CHROME_PATH); no external services.
async function browserSmoke() {
  const http = require("node:http");
  const os = require("node:os");
  const {spawn} = require("node:child_process");
  const root = path.resolve(web,"out");
  const base = "/quantai/app/";
  const chrome = process.env.QUANTAI_CHROME_PATH || "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
  const profile = fs.mkdtempSync(path.join(os.tmpdir(),"quantai-smoke-"));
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
    if(path.resolve(profile).startsWith(path.resolve(os.tmpdir())+path.sep+"quantai-smoke-")) {
      try { fs.rmSync(profile,{recursive:true,force:true,maxRetries:2,retryDelay:200}); } catch {}
    }
  }
}
if (process.argv.includes("--browser")) browserSmoke().catch(e=>{console.error(e);process.exitCode=1;});
