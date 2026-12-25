// M471-M476: allowlisted profiles, strict settings and portable plan contract.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const ts=require("typescript"),Module=require("node:module"),{execFileSync}=require("node:child_process");
const web=path.resolve(__dirname,".."),root=path.resolve(web,"../..");
const file=path.join(web,"src","lib","commandPlan.ts");
const js=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
const m=new Module(file,module);m.filename=file;m.paths=module.paths;m._compile(js,file);
const planModel=m.exports;
const show=p=>execFileSync("git",["show",planModel.PLAN_REVISION+":"+p],{cwd:root,encoding:"utf8",windowsHide:true});
assert.equal(planModel.PLAN_REVISION,"1998527d1c4b1c052e0b4d849ccc414181bbf239");
assert(show("reports/extension_440_milestones.md").includes("25/30 pairs"));
assert.equal(planModel.PROFILES.length,13);
assert.equal(new Set(planModel.PROFILES.map(p=>p.id)).size,13);
for(const profile of planModel.PROFILES){
 const plan=planModel.createCommandPlan(profile.id,planModel.defaults(profile.id));
 assert.equal(plan.argv[0],"python");assert.equal(plan.argv[1],profile.script);
 const content=show(profile.script);assert(content.includes("argparse"));
 for(const opt of plan.argv.filter(v=>v.startsWith("--")))assert(content.includes('"'+opt+'"'),opt);
 assert.equal(planModel.planJson(plan),planModel.planJson(planModel.createCommandPlan(profile.id,planModel.defaults(profile.id))));
 assert(plan.scope&&plan.rights&&plan.compute&&plan.required_local_inputs);
 assert(plan.source.endsWith(profile.script)&&plan.register===planModel.REGISTER_URL);
 assert(!plan.argv.includes("--write-receipt")&&!plan.argv.includes("run"));
}
const toy=planModel.createCommandPlan("toy-graph",{budget:"5",nodes:"40"});
assert.deepEqual(toy.argv,["python","scripts/audit_btcx_controlled_drift.py","--nodes-per-step","40","--budget","5"]);
assert.equal(planModel.planJson(toy),planModel.planJson(planModel.createCommandPlan("toy-graph",{nodes:"40",budget:"5"})));
for(const settings of [null,[],{}, {nodes:"20",budget:"1; whoami"},{nodes:20,budget:"1"},{nodes:"101",budget:"1"},{nodes:"20",budget:"0"},{nodes:"20",budget:"1",extra:"flag"},JSON.parse('{"nodes":"20","__proto__":"x"}'),Object.create({nodes:"20",budget:"1"}),Object.defineProperty({nodes:"20"},"budget",{get(){throw Error("getter ran")},enumerable:true})])
 assert.throws(()=>planModel.createCommandPlan("toy-graph",settings),/Settings|Unsupported|Invalid option/);
assert.throws(()=>planModel.createCommandPlan("constructor",{}),/Unknown/);
assert.throws(()=>planModel.createCommandPlan("../scripts",{}),/Unknown/);
assert.deepEqual(planModel.createCommandPlan("dependency-lock",{exact:"yes",runtime:"yes"}).argv.slice(2),["--summary","--require-exact","--runtime-only"]);
assert.deepEqual(planModel.createCommandPlan("checkpoint-audit",{}).placeholder_tokens.length,4);
console.log("13 pinned allowlisted local profiles, safe argument arrays, strict hostile settings rejection and deterministic portable exports passed.");
// Optional end-to-end smoke test against the freshly exported static site.
// Requires locally installed Chrome (or QUANTAI_CHROME_PATH); no external services.
async function browserSmoke() {
  const http = require("node:http");
  const os = require("node:os");
  const {spawn} = require("node:child_process");
  const root = path.resolve(web,"out");
  const base = "/quantai/app/";
  const chrome = process.env.QUANTAI_CHROME_PATH || "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
  const profile = fs.mkdtempSync(path.join(os.tmpdir(),"quantai-plan-v12-"));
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
    const block='document.querySelector("#command-plan-builder")';
    await until(()=>evaluate(block+' && document.body.innerText.toLowerCase().includes("published evidence version")'),"Method hydration");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    assert(await evaluate('window.innerWidth <= 400'));
    assert.equal(await evaluate(block+'.querySelector("a").href'),planModel.REGISTER_URL);
    await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
    await evaluate(block+'.querySelector("select").focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
    await until(()=>evaluate(block+'.querySelector("select").value==="checkpoint-audit"'),"keyboard workflow choice");
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Review command")).focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:" ",code:"Space",text:" ",windowsVirtualKeyCode:32});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:" ",code:"Space",windowsVirtualKeyCode:32});
    await until(()=>evaluate(block+'?.querySelector("[data-reviewed-plan]") && '+block+'.innerText.includes("REPLACE_WITH_INDEPENDENT_SHA256")'),"offline reviewed checkpoint template");
    const checkpoint=planModel.createCommandPlan("checkpoint-audit",{});
    assert.equal(await evaluate(block+'.querySelector("textarea").value'),planModel.argvText(checkpoint));
    await evaluate(block+'.querySelector("textarea").focus()');
    assert(await evaluate(block+'.querySelector("textarea").selectionEnd === '+block+'.querySelector("textarea").value.length'));
    const downloadDir=path.join(profile,"downloads");fs.mkdirSync(downloadDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download command plan")).click()');
    const download=path.join(downloadDir,"quantai-command-plan.json");
    await until(()=>fs.existsSync(download),"offline JSON plan download");
    assert.equal(fs.readFileSync(download,"utf8"),planModel.planJson(checkpoint));
    await evaluate(`(()=>{const select=${block}.querySelector("select");select.value="toy-graph";select.dispatchEvent(new Event("change",{bubbles:true}));})()`);
    await until(()=>evaluate('!'+block+'.querySelector("[data-reviewed-plan]") && '+block+'.innerText.includes("Review required")'),"stale checkpoint plan removed");
    await evaluate(`(()=>{const select=${block}.querySelectorAll("select")[1];select.value="100";select.dispatchEvent(new Event("change",{bubbles:true}));})()`);
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Review command")).click()');
    await until(()=>evaluate(block+'.querySelector("textarea")?.value.includes("100")'),"new bounded toy profile");
    const toy=planModel.createCommandPlan("toy-graph",{nodes:"100",budget:"10"});
    assert.equal(await evaluate(block+'.querySelector("textarea").value'),planModel.argvText(toy));
    await evaluate(`(()=>{const select=${block}.querySelectorAll("select")[2];select.value="20";select.dispatchEvent(new Event("change",{bubbles:true}));})()`);
    await until(()=>evaluate('!'+block+'.querySelector("[data-reviewed-plan]")'),"option edit stale removal");
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Reset command")).click()');
    await until(()=>evaluate(block+'.querySelector("select").value==="public-receipt" && !'+block+'.querySelector("[data-reviewed-plan]")'),"reset offline");
    assert(await evaluate('document.querySelector("#aggregate-comparison-workbench")!==null'));
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    console.log("Mobile offline keyboard workflow/review, placeholder array, exact download, stale option/profile invalidation and reset passed.");
    await call("Browser.close").catch(()=>{});
  } finally {
    if(ws) ws.close();
    if(child && child.exitCode===null) child.kill();
    server.close();
    // The profile is newly created and checked to be inside the system temp directory.
    await pause(500);
    if(path.resolve(profile).startsWith(path.resolve(os.tmpdir())+path.sep+"quantai-plan-v12-")) {
      try { fs.rmSync(profile,{recursive:true,force:true,maxRetries:2,retryDelay:200}); } catch {}
    }
  }
}
if (process.argv.includes("--browser")) browserSmoke().catch(e=>{console.error(e);process.exitCode=1;});
