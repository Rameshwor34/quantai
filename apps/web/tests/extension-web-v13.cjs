// M511-M516: exact source bytes, canonical manifest, local checks and privacy-safe audit.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const ts=require("typescript"),Module=require("node:module"),{execFileSync,spawnSync}=require("node:child_process");
const {createHash,webcrypto}=require("node:crypto");
globalThis.crypto??=webcrypto;
const web=path.resolve(__dirname,".."),root=path.resolve(web,"../..");
const cache=new Map();
function load(name){
 if(cache.has(name))return cache.get(name);
 const file=path.join(web,"src","lib",name+".ts"),js=ts.transpileModule(fs.readFileSync(file,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const m=new Module(file,module);m.filename=file;m.paths=module.paths;const original=m.require.bind(m);m.require=id=>id.startsWith("./")?load(id.slice(2)):original(id);m._compile(js,file);cache.set(name,m.exports);return m.exports;
}
const audit=load("publicReceiptAudit");
const git=(...args)=>execFileSync("git",args,{cwd:root,encoding:"utf8",windowsHide:true});
const hash=b=>createHash("sha256").update(b).digest("hex");
async function contract(){
 assert.equal(audit.RECEIPT_REVISION,"5367ddc96fd95b76ecd31f46a4b28f58689f6ded");
 const receipt=JSON.parse(git("show",audit.RECEIPT_REVISION+":reports/public_artifact_receipt.json"));
 assert.equal(audit.SNAPSHOT_SHA256,receipt.snapshot_sha256);assert.equal(audit.PINS.length,323);
 assert.deepEqual(JSON.parse(audit.canonicalInventory()),receipt.files);
 assert.equal(hash(audit.canonicalInventory()),receipt.snapshot_sha256);
 assert(await audit.verifyManifest());
 const paths=audit.PINS.map(p=>audit.RECEIPT_REVISION+":apps/web/public/data/"+p.path);
 const packed=spawnSync("git",["cat-file","--batch"],{cwd:root,input:paths.join("\n")+"\n",maxBuffer:16*1024*1024,windowsHide:true});
 assert.equal(packed.status,0,packed.stderr.toString());let cursor=0;
 for(const pin of audit.PINS){
  const end=packed.stdout.indexOf(10,cursor),header=packed.stdout.subarray(cursor,end).toString();
  assert.match(header,/^[a-f0-9]+ blob \d+$/);const size=Number(header.split(" ")[2]);assert.equal(size,pin.bytes);
  const blob=packed.stdout.subarray(end+1,end+1+size);assert.equal(hash(blob),pin.sha256,pin.path);cursor=end+1+size+1;
  assert.equal(hash(fs.readFileSync(path.join(web,"public","data",pin.path))),pin.sha256);
  assert.equal(audit.artifactUrl(pin.path),"https://github.com/Rameshwor34/quantai/blob/"+audit.RECEIPT_REVISION+"/apps/web/public/data/"+pin.path);
 }
 assert.equal(cursor,packed.stdout.length);
 assert.throws(()=>audit.pinFor("../secret"),/not in/);assert.throws(()=>audit.artifactUrl("constructor"),/not in/);
 assert.throws(()=>audit.filterPins("unknown",""),/Unknown/);assert.throws(()=>audit.filterPins("all","?"),/Search/);
 assert.equal(audit.filterPins("runs","").length,288);assert.equal(audit.filterPins("returns","equity").length,1);
 const pathId="returns/equity_sectors.json",data=fs.readFileSync(path.join(web,"public","data",pathId));
 assert.equal(await audit.checkLocalArtifact(pathId,{size:data.length,arrayBuffer:async()=>Uint8Array.from(data).buffer}),"matched");
 data[0]^=1;
 assert.equal(await audit.checkLocalArtifact(pathId,{size:data.length,arrayBuffer:async()=>Uint8Array.from(data).buffer}),"hash-mismatch");
 assert.equal(await audit.checkLocalArtifact(pathId,{size:1,arrayBuffer:async()=>{throw Error("must not read");}}),"length-mismatch");
 await assert.rejects(()=>audit.checkLocalArtifact(pathId,{size:audit.MAX_ARTIFACT_BYTES+1,arrayBuffer:async()=>{throw Error("must not read");}}),/16 MiB/);
 assert.equal(audit.summarize({[pathId]:"matched"}).not_checked,322);
 assert.throws(()=>audit.summarize({"../secret":"matched"}),/Unknown/);
 assert.equal(audit.auditText({"index.json":"hash-mismatch",[pathId]:"matched"}),audit.auditText({[pathId]:"matched","index.json":"hash-mismatch"}));
 const result=JSON.parse(audit.auditText({"index.json":"hash-mismatch",[pathId]:"matched"}));
 assert.equal(result.checked,2);assert.equal(result.matched,1);assert.equal(result.mismatched,1);assert.equal(result.not_checked,321);
 assert(result.rows.every(r=>Object.keys(r).sort().join(",")==="expected_bytes,expected_sha256,path,status"));
 console.log("All 323 pinned Git blobs and working bytes, canonical inventory digest, exact local checks, bounds and deterministic public-only export passed.");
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
  const profile = fs.mkdtempSync(path.join(os.tmpdir(),"quantai-receipt-v13-"));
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
    const block='document.querySelector("#public-receipt-audit")';
    await until(()=>evaluate(block+'?.innerText.includes("Pinned manifest verified")'),"manifest verification");
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    assert(await evaluate('window.innerWidth <= 400'));
    assert.equal(await evaluate(block+'.querySelector("a").href'),audit.RECEIPT_URL);
    await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
    await evaluate(block+'.querySelector("select").focus()');
    await call("Input.dispatchKeyEvent",{type:"keyDown",key:"End",code:"End",windowsVirtualKeyCode:35});
    await call("Input.dispatchKeyEvent",{type:"keyUp",key:"End",code:"End",windowsVirtualKeyCode:35});
    await until(()=>evaluate(block+'.querySelector("select").value==="runs" && '+block+'.innerText.includes("288 published paths")'),"keyboard category filter");
    await evaluate(`(()=>{const select=${block}.querySelector("select");select.value="returns";select.dispatchEvent(new Event("change",{bubbles:true}));})()`);
    await until(()=>evaluate(block+'.innerText.includes("3 published paths")'),"returns filter");
    await evaluate(`(()=>{const select=${block}.querySelectorAll("select")[1];select.value="returns/equity_sectors.json";select.dispatchEvent(new Event("change",{bubbles:true}));})()`);
    await until(()=>evaluate(block+'.querySelectorAll("select")[1].value==="returns/equity_sectors.json"'),"select exact expected path");
    const local=path.join(web,"public","data","returns","equity_sectors.json");
    async function upload(filename){
      const doc=await call("DOM.getDocument");
      const input=await call("DOM.querySelector",{nodeId:doc.root.nodeId,selector:"#public-receipt-audit input[type=file]"});
      await call("DOM.setFileInputFiles",{nodeId:input.nodeId,files:[filename]});
    }
    await upload(local);
    await until(()=>evaluate(block+'.innerText.includes("Matched pinned bytes")'),"matching local file");
    const downloadDir=path.join(profile,"downloads");fs.mkdirSync(downloadDir);
    await call("Page.setDownloadBehavior",{behavior:"allow",downloadPath:downloadDir});
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download byte-check")).click()');
    const download=path.join(downloadDir,"quantai-public-byte-check.json");
    await until(()=>fs.existsSync(download),"offline byte-check download");
    assert.equal(fs.readFileSync(download,"utf8"),audit.auditText({"returns/equity_sectors.json":"matched"}));
    const bad=path.join(profile,"private-local-name.json"),altered=fs.readFileSync(local);altered[0]^=1;fs.writeFileSync(bad,altered);
    await upload(bad);
    await until(()=>evaluate(block+'.innerText.includes("SHA-256 mismatch")'),"same-length tamper refused");
    await upload(path.join(web,"public","data","index.json"));
    await until(()=>evaluate(block+'.innerText.includes("Byte length mismatch")'),"wrong length refused");
    await evaluate('(()=>{const original=File.prototype.arrayBuffer;File.prototype.arrayBuffer=function(){return new Promise((resolve,reject)=>setTimeout(()=>original.call(this).then(resolve,reject),1200));};})()');
    await upload(local);
    await until(()=>evaluate(block+'.innerText.includes("Checking selected local file bytes")'),"delayed file hash");
    await evaluate(`(()=>{const select=${block}.querySelectorAll("select")[1];select.value="returns/crypto_majors.json";select.dispatchEvent(new Event("change",{bubbles:true}));})()`);
    await pause(1700);
    assert(await evaluate(block+'.innerText.includes("Selected public path status: Not checked") && '+block+'.innerText.includes("Selection changed") || '+block+'.innerText.includes("Selected path changed")'));
    assert(await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Download byte-check")).disabled'));
    await evaluate('Array.from('+block+'.querySelectorAll("button")).find(b=>b.textContent.includes("Reset byte checks")).click()');
    await until(()=>evaluate(block+'.innerText.includes("323 published paths shown") && '+block+'.innerText.includes("All previous local file checks cleared")'),"reset offline");
    assert(await evaluate('document.querySelector("#aggregate-comparison-workbench") && document.querySelector("#command-plan-builder") ? true:false'));
    assert(await evaluate(block+'.scrollWidth <= '+block+'.clientWidth + 2'));
    console.log("Mobile offline manifest verification, keyboard filter, actual matching file, wrong-size and same-length tamper, stale async rejection, exact download and reset passed.");
    await call("Browser.close").catch(()=>{});
  } finally {
    if(ws) ws.close();
    if(child && child.exitCode===null) child.kill();
    server.close();
    // The profile is newly created and checked to be inside the system temp directory.
    await pause(500);
    if(path.resolve(profile).startsWith(path.resolve(os.tmpdir())+path.sep+"quantai-receipt-v13-")) {
      try { fs.rmSync(profile,{recursive:true,force:true,maxRetries:2,retryDelay:200}); } catch {}
    }
  }
}
contract().then(()=>process.argv.includes("--browser")?browserSmoke():undefined).catch(e=>{console.error(e);process.exitCode=1;});
