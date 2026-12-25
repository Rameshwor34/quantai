// M191-M196 execution-capacity runtime contracts and Python parity witnesses.
const assert=require("node:assert/strict");
const fs=require("node:fs"),path=require("node:path"),ts=require("typescript"),Module=require("node:module");
const web=path.resolve(__dirname,".."),cache=new Map();
function load(name){
 const file=path.join(web,"src","lib",name+".ts");
 if(cache.has(name))return cache.get(name);
 const code=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;
 const original=m.require.bind(m);m.require=id=>id==="./riskForecast"?load("riskForecast"):original(id);
 m._compile(code,file);cache.set(name,m.exports);return m.exports;
}
const e=load("executionCapacity");
const dates=Array.from({length:6},(_,i)=>"2025-01-0"+(i+1));
const fixture={dates,assets:["A","B"],targets:[[1,0],null,[0,1],[.5,.25],null,[0,0]],
 returns:[[0,0],[.10,0],[0,-.05],[0,.2],[.03,-.02],[0,0]],
 adv:[[1000,1000],[1e9,1e9],[1000,500],[1000,1000],[1000,1000],[1000,1000]],
 sigma:dates.map(()=>[.02,.03]),eligible:dates.map(()=>[true,true])};
const p={initial_cash:100,participation_limit:.05,turnover_limit:.8,fee_bps:1,half_spread_bps:2,impact_kappa:.1};
const second=structuredClone(fixture);second.eligible[2]=[false,true];
const third=structuredClone(fixture);third.adv=dates.map(()=>[1e6,1e6]);
const cases=[{input:fixture,policy:p},{input:second,policy:p},{input:third,policy:{...p,turnover_limit:2,participation_limit:1,fee_bps:10}}];
const witnesses=cases.map(c=>({...c,result:e.simulateExecution(c.input,c.policy)}));
if(process.argv.includes("--parity")){console.log(JSON.stringify(witnesses));process.exit(0);}
const r=witnesses[0].result;
const near=(a,b,tol=1e-7)=>assert(Math.abs(a-b)<=tol,`${a} != ${b}`);
assert.deepEqual(r.filled_dollars[0],[0,0]);
near(r.filled_dollars[1][0],50);
assert.equal(r.ledger[1].decision_date,dates[0]);assert.equal(r.ledger[2].decision_date,null);
assert.deepEqual(r.filled_dollars[2],[0,0]);assert.equal(r.ledger[1].participation_bound,true);
const change=structuredClone(fixture);change.adv[1]=[0,0];change.returns[1]=[-.9,.8];change.targets[1]=[0,1];
assert.deepEqual(e.simulateExecution(change,p).filled_dollars[1],r.filled_dollars[1]);
assert(witnesses[1].result.ledger[3].eligibility_bound);
assert(witnesses[2].result.ledger[1].cash_bound);
const limited=e.simulateExecution(fixture,{...p,turnover_limit:.2});assert(limited.ledger[1].turnover_bound);near(limited.ledger[1].filled_notional,20);
for(const w of witnesses){
 assert(e.reconcileExecution(w.result).passes);
 assert(w.result.ledger.every(v=>v.cash>=-1e-7&&v.turnover<=w.policy.turnover_limit+1e-12));
 assert(w.result.ending_positions.every(row=>row.every(x=>x>=-1e-7)));
}
const tampered=structuredClone(r);tampered.ledger[1].end_nav+=1;assert(!e.reconcileExecution(tampered).passes);
assert.throws(()=>e.simulateExecution({...fixture,targets:[[1,-1],...fixture.targets.slice(1)]},p),/long-only/);
assert.throws(()=>e.simulateExecution({...fixture,returns:[[null,0],...fixture.returns.slice(1)]},p),/finite/);
assert.throws(()=>e.parseCapacityDraft({...e.capacityDraft(e.DEFAULT_CAPACITY),participation_a:""}),/decimal/);
assert.throws(()=>e.parseCapacityDraft({...e.capacityDraft(e.DEFAULT_CAPACITY),participation_a:"2"}),/between/);
const index=JSON.parse(fs.readFileSync(path.join(web,"public","data","index.json"),"utf8"));
for(const expected of index.risk.sets){
 const panel=JSON.parse(fs.readFileSync(path.join(web,"public","data","returns",expected.id+".json"),"utf8"));
 const cfg={...e.DEFAULT_CAPACITY,participation_a:0};
 const report=e.capacityComparison(panel,expected,cfg);
 assert.equal(report.schema,"quantai.hypothetical-execution-capacity.v1");
 assert.equal(report.scenarios.a.summary.terminal_nav,cfg.initial_cash);
 assert.equal(report.scenarios.a.summary.filled_notional,0);
 assert.equal(report.scenarios.a.ledger.length,panel.n_obs);
 assert(report.scenarios.a.summary.reconciliation.passes&&report.scenarios.b.summary.reconciliation.passes);
 const input=e.prepareCapacityPanel(panel,expected,cfg);
 assert(input.targets[0]&&input.targets[cfg.rebalance_every]&&input.targets[1]===null);
 assert(input.targets[0].every(v=>v===cfg.allocation/panel.assets.length));
 assert(!("returns" in report)&&!("filled_dollars" in report.scenarios.a));
 assert.deepEqual(e.capacityComparison(panel,expected,cfg),report);
}
console.log("Verified causal schedule, ADV/return separation, eligibility/cap/cash constraints, fees, reconciliation tamper, and deterministic comparisons on all three public synthetic panels.");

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
    await call("Page.navigate",{url:origin+base+"risk/#execution-capacity-workbench"});
    const block='document.querySelector("#execution-capacity-workbench")';
    await until(()=>evaluate(block+'?.innerText.includes("Terminal NAV A")'),"capacity hydration");
    const button=label=>'Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes('+JSON.stringify(label)+'))';
    async function input(index,value){
      await evaluate(`(()=>{const el=${block}.querySelectorAll("input")[${index}];el.focus();el.select();})()`);
      await call("Input.dispatchKeyEvent",{type:"rawKeyDown",key:"a",code:"KeyA",modifiers:2,windowsVirtualKeyCode:65});
      await call("Input.dispatchKeyEvent",{type:"keyUp",key:"a",code:"KeyA",modifiers:2,windowsVirtualKeyCode:65});
      await call("Input.insertText",{text:String(value)});
    }
    await input(8,0);
    await until(()=>evaluate(button("Download capacity JSON")+".disabled"),"stale export disabled");
    await evaluate(button("Run capacity comparison")+".click()");
    await until(()=>evaluate(block+'?.innerText.includes("Applied participation limits 0.00%")'),"zero capacity comparison");
    const downloadDir=path.join(profile,"downloads");
    fs.mkdirSync(downloadDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
    await evaluate(button("Download capacity JSON")+".click()");
    const download=path.join(downloadDir,"quantai-execution-capacity-equity_sectors.json");
    await until(()=>fs.existsSync(download),"capacity download");
    const received=JSON.parse(fs.readFileSync(download,"utf8"));
    assert.equal(received.settings.participation_a,0);
    assert.equal(received.scenarios.a.summary.filled_notional,0);
    assert.equal(received.scenarios.a.summary.terminal_nav,received.settings.initial_cash);
    assert(received.scenarios.b.summary.reconciliation.passes);
    await input(8,2);
    await evaluate(button("Run capacity comparison")+".click()");
    await until(()=>evaluate(block+'?.innerText.includes("must be between")'),"invalid capacity rejected");
    assert(await evaluate(button("Download capacity JSON")+".disabled"));
    await evaluate(button("Reset capacity assumptions")+".click()");
    await until(()=>evaluate('!'+button("Download capacity JSON")+".disabled"),"reset and export ready");
    await evaluate('(()=>{const s=Array.from(document.querySelectorAll("select")).find(e=>Array.from(e.options).some(o=>o.value==="crypto_majors"));s.value="crypto_majors";s.dispatchEvent(new Event("change",{bubbles:true}));})()');
    await until(()=>evaluate(block+'?.innerText.includes("Crypto majors") && '+block+'?.innerText.includes("Terminal NAV A")'),"switch synthetic dataset");
    console.log("Headless Chrome verified capacity edits, stale export block, no-fill baseline, downloaded JSON, invalid input rejection, reset and dataset switching.");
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
