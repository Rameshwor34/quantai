// Offline runtime contracts for M31-M36; execute with node apps/web/tests/extension-web.cjs.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const ts = require("typescript");
const Module = require("node:module");
const web = path.resolve(__dirname, "..");
function load(name) {
  const file = path.join(web, "src", "lib", name + ".ts");
  const js = ts.transpileModule(fs.readFileSync(file, "utf8"), { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020,
  }}).outputText;
  const m = new Module(file, module); m.filename = file;
  m.paths = module.paths; m._compile(js, file); return m.exports;
}
const data = load("data");
const charts = load("charts");
const fmt = load("format");

async function main() {
  const runs = fs.readdirSync(path.join(web, "public", "data", "runs")).filter(n => n.endsWith(".json"));
  const risks = fs.readdirSync(path.join(web, "public", "data", "risk")).filter(n => n.endsWith(".json") && n.includes("__"));
  assert(runs.length > 0 && risks.length > 0);
  for (const filename of runs) {
    const record = JSON.parse(fs.readFileSync(path.join(web, "public", "data", "runs", filename), "utf8"));
    assert.equal(data.validateRunResponse(record, record.config, record.run_id), record);
  }
  for (const filename of risks) {
    const record = JSON.parse(fs.readFileSync(path.join(web, "public", "data", "risk", filename), "utf8"));
    const c = record.config;
    assert.equal(data.validateRiskResponse(record, c.returns_set, c.method, c.alpha), record);
  }
  const fixture = JSON.parse(fs.readFileSync(path.join(web, "public", "data", "runs", runs[0]), "utf8"));
  assert.throws(() => data.validateRunResponse(fixture, {...fixture.config, seed: 999}, fixture.run_id), /does not match/);
  assert.throws(() => data.validateRunResponse({...fixture, equity: {...fixture.equity, net: []}}, fixture.config, fixture.run_id), /chart observations/);
  const risk = JSON.parse(fs.readFileSync(path.join(web, "public", "data", "risk", risks[0]), "utf8"));
  assert.throws(() => data.validateRiskResponse({...risk, weights: {foo: -1, bar: 2}}, risk.config.returns_set, risk.config.method, risk.config.alpha), /weights/);
  const oldFetch = global.fetch;
  try {
    global.fetch = async () => new Response("not json", {status: 200});
    await assert.rejects(data.fetchJson("mock"), /not valid JSON/);
    global.fetch = async () => new Response("null", {status: 200});
    await assert.rejects(data.fetchJson("mock"), /not a data record/);
    global.fetch = (_, {signal}) => new Promise((_, reject) => {
      signal.addEventListener("abort", () => reject(new Error("aborted")), {once: true});
    });
    await assert.rejects(data.fetchJson("mock", undefined, 5), /timed out/);
  } finally { global.fetch = oldFetch; }
  const dates = Array.from({length: 25}, (_, i) => "2025-01-" + String(i+1).padStart(2, "0"));
  const category = charts.xCategory(dates);
  assert.deepEqual(category.data, dates);
  assert.equal(category.axisLabel.interval(1), false);
  assert.equal(category.axisLabel.interval(24), true);
  assert.equal(category.axisLabel.formatter(dates[0]), "2025-01");
  assert.equal(fmt.fmtProbability(1e-8), "<0.001");
  assert.equal(fmt.fmtProbability(0), "0.000");
  assert.equal(fmt.fmtProbability(Infinity), "-");
  assert.equal(fmt.fmtProbability(-0.01), "-");
  assert.equal(fmt.decisionLabel(undefined, "pass", "fail"), "not run");
  assert.equal(fmt.decisionLabel(false, "pass", "fail"), "fail");
  console.log("Verified " + runs.length + " run records, " + risks.length + " risk records, fetch errors/timeouts, date identity and probability/verdict formatting.");
}
main().catch(e => { console.error(e); process.exitCode = 1; });
