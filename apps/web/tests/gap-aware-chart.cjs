// Python-generated fictional run records are the parity input.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const ts = require("typescript");
const Module = require("node:module");
function load(name) {
  const file = path.resolve(__dirname, "../src/lib", name+".ts");
  const m = new Module(file, module);
  m.filename=file; m.paths=module.paths;
  m._compile(ts.transpileModule(fs.readFileSync(file,"utf8"), {compilerOptions:{
    module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020,
  }}).outputText,file);
  return m.exports;
}
const data=load("data"), research=load("research");
const [incomplete,complete]=JSON.parse(fs.readFileSync(process.argv[2],"utf8"));
for (const row of [incomplete,complete]) {
  assert.equal(data.validateRunResponse(row,row.config,row.run_id),row);
}
assert.equal(data.displayedMaxDrawdown(incomplete),null);
assert.equal(data.displayedMaxDrawdown(complete),complete.chart_path.validated_net_max_drawdown);
assert.equal(data.drawdownChartPercent(null),null);
assert.equal(data.drawdownChartPercent(-.1),-10);
assert.equal(data.drawdownChartPercent(-.0000001),-.0000001*100);
assert.throws(()=>research.alignSavedRuns(incomplete,complete),/Incomplete chart/);
assert.equal(research.alignSavedRuns(complete,complete).rows.length,complete.meta.n_days);
const legacy=structuredClone(complete);delete legacy.chart_path;
assert.throws(()=>research.alignSavedRuns(legacy,complete),/different evidence scope/);
for (const mutate of [
   x=>x.drawdown.net[3]=0,
   x=>x.drawdown.net[1]=0,
   x=>x.equity.net[4]=1,
   x=>x.chart_path.status.net[4]="validated",
   x=>x.chart_path.validated_net_max_drawdown=.1,
   x=>x.meta.n_days=7,
   x=>x.drawdown.dates[1]="2021-03-02",
   x=>x.equity.net[0]=true,
   x=>x.chart_path.status.net[0]="prior_gap",
]) {
  const bad=structuredClone(incomplete);
  mutate(bad);
  assert.throws(()=>data.validateRunResponse(bad,bad.config,bad.run_id),/invalid gap-aware chart/);
}
const forgedMetric=structuredClone(complete);
forgedMetric.metrics.max_drawdown=.9;
assert.throws(()=>data.validateRunResponse(forgedMetric,forgedMetric.config,forgedMetric.run_id),/invalid gap-aware chart/);
console.log("Python/Node gap-aware chart parity, complete/incomplete comparisons and 9 tamper checks passed.");
