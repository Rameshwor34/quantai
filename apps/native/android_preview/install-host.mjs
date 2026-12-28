/** Extend only the freshly scaffolded, exact empty Capacitor Activity. */
import { existsSync, lstatSync, readFileSync, writeFileSync, unlinkSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const sourceDir = path.dirname(fileURLToPath(import.meta.url));
const packagePath = ['android','app','src','main','java','org','quantai','research','preview'];
const expectedTemplate = /^\s*package org\.quantai\.research\.preview;\s*import com\.getcapacitor\.BridgeActivity;\s*public class MainActivity extends BridgeActivity\s*\{\s*\}\s*$/;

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
