import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, writeFileSync, readFileSync, existsSync, rmSync } from 'node:fs';
import path from 'node:path';
import { tmpdir } from 'node:os';
import { fileURLToPath } from 'node:url';
import { installAndroidPreviewHost } from '../install-host.mjs';

const stub = 'package org.quantai.research.preview;\n\nimport com.getcapacitor.BridgeActivity;\n\npublic class MainActivity extends BridgeActivity {}\n';
const source = path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
function fixture() {
  const dir=mkdtempSync(path.join(tmpdir(),'quantai-host-fixture-'));
  const p=path.join(dir,'android/app/src/main/java/org/quantai/research/preview');
  mkdirSync(p,{recursive:true});
  const activity=path.join(p,'MainActivity.java'), policy=path.join(p,'LocalHistoryPolicy.java');
  writeFileSync(activity,stub);
  return {dir,activity,policy,close:()=>rmSync(dir,{recursive:true,force:true})};
}

test('exact generated shell is extended, second install refuses overwrite',()=>{
  const f=fixture();
  try {
    installAndroidPreviewHost(f.dir);
    assert.deepEqual(readFileSync(f.activity),readFileSync(path.join(source,'MainActivity.java')));
    assert.deepEqual(readFileSync(f.policy),readFileSync(path.join(source,'LocalHistoryPolicy.java')));
    assert.throws(()=>installAndroidPreviewHost(f.dir),/Unexpected Android Activity/);
  } finally { f.close(); }
});
test('modified Activity and existing helper fail closed without overwriting',()=>{
  const f=fixture();
  try {
    const modified=stub.replace('{}','{ public void custom() {} }');
    writeFileSync(f.activity,modified);
    assert.throws(()=>installAndroidPreviewHost(f.dir),/Unexpected Android Activity/);
    assert.equal(readFileSync(f.activity,'utf8'),modified);
    assert.equal(existsSync(f.policy),false);
    writeFileSync(f.activity,stub);writeFileSync(f.policy,'already present');
    assert.throws(()=>installAndroidPreviewHost(f.dir),/Unexpected Android Activity/);
    assert.equal(readFileSync(f.activity,'utf8'),stub);
    assert.equal(readFileSync(f.policy,'utf8'),'already present');
  } finally { f.close(); }
});
