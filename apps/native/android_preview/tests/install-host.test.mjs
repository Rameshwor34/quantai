import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, writeFileSync, readFileSync, existsSync, rmSync } from 'node:fs';
import path from 'node:path';
import { tmpdir } from 'node:os';
import { fileURLToPath } from 'node:url';
import { installAndroidPreviewHost } from '../install-host.mjs';

// Pinned upstream 9.2.1 generated template, with only package ID replaced.
const stub = `package org.quantai.research.preview;

import android.os.Bundle;
import androidx.activity.EdgeToEdge;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        EdgeToEdge.enable(this);
    }
}
`;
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
    assert.match(readFileSync(f.activity,'utf8'),/EdgeToEdge\.enable\(this\);/);
    // Capacitor 9.2.1 BridgeActivity exposes a public onDestroy lifecycle method.
    assert.match(readFileSync(f.activity,'utf8'),/public void onDestroy\(\)/);
    assert.deepEqual(readFileSync(f.policy),readFileSync(path.join(source,'LocalHistoryPolicy.java')));
    assert.throws(()=>installAndroidPreviewHost(f.dir),/Unexpected Android Activity/);
  } finally { f.close(); }
});
test('modified Activity and existing helper fail closed without overwriting',()=>{
  const f=fixture();
  try {
    const modified=stub.replace('EdgeToEdge.enable(this);','EdgeToEdge.enable(this); custom();');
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

test('obsolete empty template and changed edge-to-edge behavior fail closed',()=>{
  const f=fixture();
  try {
    for(const rejected of [
      'package org.quantai.research.preview; import com.getcapacitor.BridgeActivity; public class MainActivity extends BridgeActivity {}',
      stub.replace('EdgeToEdge.enable(this);',''),
    ]) {
      writeFileSync(f.activity,rejected);
      assert.throws(()=>installAndroidPreviewHost(f.dir),/Unexpected Android Activity/);
      assert.equal(readFileSync(f.activity,'utf8'),rejected);
      assert.equal(existsSync(f.policy),false);
    }
  } finally { f.close(); }
});
