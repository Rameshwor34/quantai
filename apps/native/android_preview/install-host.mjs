/** Extend only the freshly scaffolded, exact Capacitor 9.2.1 Activity. */
import { existsSync, lstatSync, readFileSync, writeFileSync, unlinkSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const sourceDir = path.dirname(fileURLToPath(import.meta.url));
const packagePath = ['android','app','src','main','java','org','quantai','research','preview'];
// Exact structure from pinned 9.2.1 android-template, including edge-to-edge setup.
// Whitespace only may vary during scaffold replacement; no additional logic is accepted.
const expectedTemplate = /^\s*package org\.quantai\.research\.preview;\s*import android\.os\.Bundle;\s*import androidx\.activity\.EdgeToEdge;\s*import com\.getcapacitor\.BridgeActivity;\s*public class MainActivity extends BridgeActivity\s*\{\s*@Override\s*protected void onCreate\(Bundle savedInstanceState\)\s*\{\s*super\.onCreate\(savedInstanceState\);\s*EdgeToEdge\.enable\(this\);\s*\}\s*\}\s*$/;

export function installAndroidPreviewHost(nativeRoot) {
  const packageDir = path.join(nativeRoot, ...packagePath);
  const activity = path.join(packageDir, 'MainActivity.java');
  const policy = path.join(packageDir, 'LocalHistoryPolicy.java');
  // Reject a linked or modified activity and any previously installed helper.
  // Bootstrap separately refuses any pre-existing native project.
  if (!lstatSync(packageDir).isDirectory() || !lstatSync(activity).isFile()) {
    throw Error('Android preview source is not a regular generated Activity');
  }
  const template = readFileSync(activity, 'utf8');
  if (!expectedTemplate.test(template) || existsSync(policy)) {
    throw Error('Unexpected Android Activity template or existing local history source');
  }
  const activityBytes = readFileSync(path.join(sourceDir,'MainActivity.java'));
  const policyBytes = readFileSync(path.join(sourceDir,'LocalHistoryPolicy.java'));
  writeFileSync(policy, policyBytes, {flag:'wx'});
  try {
    writeFileSync(activity, activityBytes);
  } catch (error) {
    unlinkSync(policy);
    throw error;
  }
}
