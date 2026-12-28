"use strict";
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),vm=require("node:vm");
const web=path.resolve(__dirname,".."),policyPath=path.join(web,"src/lib/webRecoveryPolicy.ts");
let policy;
try {
  // On hosted Node 20, use the same locked TypeScript compiler as the app.
  const ts=require("typescript");
  const code=ts.transpileModule(fs.readFileSync(policyPath,"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
  const mod={exports:{}};vm.runInNewContext(code,{module:mod,exports:mod.exports});policy=mod.exports;
} catch(error) {
  // Node 24 supports direct type stripping; local source-only tests need no npm fetch.
  if(error.code!=="MODULE_NOT_FOUND")throw error;
  policy=require(policyPath);
}
const {webRecoveryScope}=policy;
assert.equal(webRecoveryScope("https:","rameshwor34.github.io","quantai/app",false),"/quantai/app/");
assert.equal(webRecoveryScope("https:","example.com","",false),"/");
assert.equal(webRecoveryScope("http:","127.0.0.1","/quantai/app/",false),"/quantai/app/");
for(const [protocol,host,base,native] of [
  ["https:","localhost","",false],["https:","127.0.0.1","",false],["https:","[::1]","",false],["http:","tauri.localhost","",false],
  ["capacitor:","localhost","",false],["tauri:","localhost","",false],
  ["http:","example.com","",false],["https:","example.com","../other",false],
  ["https:","example.com","quantai//app",false],["https:","example.com","quantai/app",true],
  ["https:","","",false],["https:","example.com","%2e%2e",false],
]) assert.equal(webRecoveryScope(protocol,host,base,native),null,`${protocol}${host}/${base}`);

const catalog=[...fs.readFileSync(path.join(web,"src/lib/routeCatalog.ts"),"utf8").matchAll(/\{href:"([^"]+)"/g)].map(x=>x[1]);
const worker=fs.readFileSync(path.join(web,"public/quantai-offline-worker.js"),"utf8");
const documentRoutes=JSON.parse(worker.match(/const routePaths = new Set\((\[[^\n]+\])\);/)[1]);
assert.deepEqual(documentRoutes,catalog.map(route=>route.slice(1)));
function harness(scope){
  const listeners=new Map(), calls=[];
  const self={registration:{scope},addEventListener:(type,fn)=>listeners.set(type,fn),
    skipWaiting:()=>Promise.resolve(),clients:{claim:()=>Promise.resolve()}};
  let fail=false, status=200;
  vm.runInNewContext(worker,{self,URL,Response,
    fetch:(request,options)=>{
      calls.push([request,options]);
      return fail?Promise.reject(new Error("connection failed")):Promise.resolve(new Response("online",{status}));
    },
    caches:new Proxy({}, {get(){throw Error("worker must never access Cache Storage");}})
  });
  function dispatch(request){
    let promise=null;
    listeners.get("fetch")({request,respondWith:value=>{assert.equal(promise,null);promise=value;}});
    return promise;
  }
  return {calls,dispatch,fail:value=>{fail=value;},status:value=>{status=value;},listeners};
}
const req=(url,changes={})=>({url,method:"GET",mode:"navigate",destination:"document",...changes});
async function run(){
  for(const scope of ["https://example.com/","https://example.com/quantai/app/"]){
    const h=harness(scope),origin=new URL(scope).origin;
    const target=scope+"project-launcher/";
    // Network is preserved, including actual online 404/503. No stale response fabrication.
    for(const status of [200,404,503]){
      h.status(status);
      const online=await h.dispatch(req(target));
      assert.equal(online.status,status);assert.equal(await online.text(),"online");
      assert.equal(h.calls.at(-1)[1].cache,"no-store");
    }
    const beforeCanonical=h.calls.length;
    for(const route of documentRoutes){
      const redirect=await h.dispatch(req(scope+route+"index.txt?_rsc=not-exposed"));
      assert.equal(redirect.status,302);
      assert.equal(redirect.headers.get("location"),scope+route);
    }
    assert.equal(h.calls.length,beforeCanonical);
    const payload=await h.dispatch(req(scope+"data/index.txt"));
    assert.equal(payload.status,503); // prior genuine online status, not canonicalized
    assert.equal(h.dispatch(req(target+"index.txt",{mode:"cors",destination:""})),null);
    h.fail(true);
    const offline=await h.dispatch(req(target+"?private-marker=not-reflected"));
    assert.equal(offline.status,503);assert.equal(offline.headers.get("cache-control"),"no-store");
    const html=await offline.text();
    assert(html.includes("Connection unavailable"));assert(html.includes("Retry this page"));assert(html.includes(`href="${new URL(scope).pathname}"`));
    assert(!html.includes("private-marker"));assert(!html.includes("data/index.json"));assert(!html.includes("<script"));
    const before=h.calls.length;
    for(const request of [req(origin+"/data/index.json",{mode:"cors",destination:""}),
                           req(target,{method:"POST"}),req("https://elsewhere.invalid/"),
                           req(target,{destination:"iframe"}),req(target,{mode:"cors"})]){
      assert.equal(h.dispatch(request),null);
    }
    if(new URL(scope).pathname!=="/") assert.equal(h.dispatch(req(origin+"/another-product/")),null);
    assert.equal(h.calls.length,before);
    h.fail(false);h.status(200);assert.equal((await h.dispatch(req(target))).status,200);
  }
  assert.throws(()=>harness("https://example.com/unexpected%20scope/"),/Unexpected/);
  console.log("Web-only registration policy, network recovery, scope and no-cache negative controls passed");
}
run().catch(e=>{console.error(e);process.exitCode=1;});
