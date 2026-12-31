/** Source-only native preview bootstrap. No signing, payments, deployment, or store publishing. */
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, readFileSync, writeFileSync, cpSync, mkdirSync, readdirSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { installAndroidPreviewHost } from './android_preview/install-host.mjs';
const here=path.dirname(fileURLToPath(import.meta.url));
const env={...process.env,CI:'true',CAP_TELEMETRY_DISABLED:'1',NEXT_TELEMETRY_DISABLED:'1'};
const python=process.env.PYTHON || (process.platform==='win32'?'python':'python3');
const capacitor=path.join(here,'node_modules/@capacitor/cli/bin/capacitor');
const tauri=path.join(here,'node_modules/@tauri-apps/cli/tauri.js');
const command=process.argv[2];
const sourceFlag=process.argv.indexOf('--source');
const source=sourceFlag!==-1?path.resolve(process.argv[sourceFlag+1]??''):path.resolve(here,'../web/out');
function run(exe,args, extraEnv={}){
  const result=spawnSync(exe,args,{cwd:here,env:{...env,...extraEnv},stdio:'inherit',shell:false});
  if(result.error)throw result.error;
  if(result.status!==0)throw Error(`${path.basename(exe)} exited with ${result.status}`);
}
const json=p=>JSON.parse(readFileSync(path.join(here,p),'utf8'));
const put=(p,value)=>writeFileSync(path.join(here,p),JSON.stringify(value,null,2)+'\n');
function fresh(p){if(existsSync(path.join(here,p)))throw Error(`${p} already exists. Do not overwrite an existing native project; inspect or sync it explicitly.`);}
function stage(){run(python,['stage.py','--source',source]);}
function icons(){
  const dest=path.join(here,'.generated-icons');mkdirSync(dest,{recursive:true});
  run(process.execPath,[tauri,'icon',path.join(here,'web/icons/quantai-512.png'),'--output',dest,'--ios-color','#05090c']);
  return dest;
}
function assertLocalConfig(){
  const cfg=json('capacitor.config.json');
  if(cfg.webDir!=='web'||cfg.appId!=='org.quantai.research.preview'||cfg.backgroundColor!=='#05090c'||cfg.server||cfg.plugins)throw Error('Unexpected preview server, identifier or plugin configuration');
}
function hardenAndroid(){
  // Independent official release checksums: https://gradle.org/release-checksums/#9.8.2
  const wrapper=path.join(here,'android/gradle/wrapper');
  const jar=readFileSync(path.join(wrapper,'gradle-wrapper.jar'));
  if(createHash('sha256').update(jar).digest('hex')!=='3b8a25775a69158b5ad2b1d17a80a88dc7b40a352a73eb27d06c612a7ce68e98')throw Error('Unexpected Gradle wrapper JAR');
  const prop=path.join(wrapper,'gradle-wrapper.properties');
  const properties=readFileSync(prop,'utf8');
  if(!properties.includes('gradle-9.8.2-all.zip')||properties.includes('distributionSha256Sum='))throw Error('Unexpected Gradle template distribution');
  writeFileSync(prop,properties.trimEnd()+'\ndistributionSha256Sum=a1bb7e9651ef09e4cd9a62d471564e0ee23b5757e5f21fd7358d7cfc21018fdf\n');
  const rootBuild=path.join(here,'android/build.gradle');
  const rootText=readFileSync(rootBuild,'utf8');
  if(!rootText.includes("classpath 'com.google.gms:google-services:4.5.0'"))throw Error('Unexpected Android template plugin set');
  writeFileSync(rootBuild,rootText.replace(/^\s*classpath 'com\.google\.gms:google-services:4\.5\.0'\s*$/m,''));
  const appBuild=path.join(here,'android/app/build.gradle');
  const appText=readFileSync(appBuild,'utf8');
  const marker="try {\n    def servicesJSON = file('google-services.json')";
  if(!appText.includes(marker)||!appText.includes('minSdkVersion rootProject.ext.minSdkVersion'))throw Error('Unexpected Android template application block');
  const localOnly=appText.slice(0,appText.indexOf(marker)).trimEnd()+'\n';
  writeFileSync(appBuild,localOnly.replace('minSdkVersion rootProject.ext.minSdkVersion','minSdkVersion rootProject.ext.minSdkVersion\n        targetSdk = rootProject.ext.targetSdkVersion'));
}
function brandMobile(platform){
  const generated=icons();
  if(platform==='android'){
    const res=path.join(here,'android/app/src/main/res');
    for(const name of readdirSync(path.join(generated,'android'))){
      cpSync(path.join(generated,'android',name),path.join(res,name),{recursive:true});
    }
    // Newly generated preview only, never edit a user's existing Android project.
    const manifestPath=path.join(here,'android/app/src/main/AndroidManifest.xml');
    const manifest=readFileSync(manifestPath,'utf8');
    if(!manifest.includes('android:allowBackup="true"')||manifest.includes('android:usesCleartextTraffic'))throw Error('Unexpected Android template; review privacy policy before proceeding');
    writeFileSync(manifestPath,manifest.replace('android:allowBackup="true"','android:allowBackup="false"\n        android:usesCleartextTraffic="false"'));
    const background=path.join(res,'values/ic_launcher_background.xml');
    writeFileSync(background,readFileSync(background,'utf8').replace('#FFFFFF','#05090c'));
    hardenAndroid();
    installAndroidPreviewHost(here);
  }else{
    cpSync(path.join(generated,'ios/AppIcon-512@2x.png'),path.join(here,'ios/App/App/Assets.xcassets/AppIcon.appiconset/AppIcon-512@2x.png'));
  }
  run(python,['brand_splash.py',platform]);
}
function desktop(){
  fresh('src-tauri');
  run(process.execPath,[tauri,'init','--ci','--app-name','QuantAI Research Preview','--window-title','QuantAI Research','--frontend-dist','../web','--dev-url','http://localhost:3000','--before-dev-command','','--before-build-command','']);
  const cfg=json('src-tauri/tauri.conf.json');
  cfg.identifier='org.quantai.research.preview';
  // The preview must never depend on a running development web server.
  delete cfg.build.devUrl;
  const window=cfg.app.windows[0];Object.assign(window,{width:1100,height:760,minWidth:390,minHeight:640});
  // Static research client. Only opt-in ECB reference HTTPS is admitted in addition to local resources; no privileged commands.
  cfg.app.security.csp="default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self' https://data-api.ecb.europa.eu; worker-src 'self' blob:; object-src 'none'; base-uri 'self'; form-action 'self'";
  cfg.bundle.active=false; // This is an unsigned developer preview, not a distributable release.
  put('src-tauri/tauri.conf.json',cfg);
  const caps=json('src-tauri/capabilities/default.json');caps.permissions=[];caps.description='No native bridge capabilities in the research-only preview';put('src-tauri/capabilities/default.json',caps);
  writeFileSync(path.join(here,'src-tauri/src/lib.rs'),`#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
  let builder = tauri::Builder::default();
  // Trace only isolated synthetic CI launches; never log queries, user data, or release activity.
  #[cfg(debug_assertions)]
  let builder = if std::env::var_os("CI").is_some() && std::env::var_os("QUANTAI_NATIVE_CI_TRACE").is_some() {
    eprintln!("QUANTAI_CI native-start");
    builder.setup(|_| {
      eprintln!("QUANTAI_CI native-setup");
      Ok(())
    }).on_page_load(|_, payload| {
      let url = payload.url();
      let local = matches!(url.host_str(), Some("tauri.localhost") | Some("localhost"));
      eprintln!("QUANTAI_CI page-load {:?} scheme={} local={} path={}", payload.event(), url.scheme(), local, if local { url.path() } else { "[omitted]" });
    })
  } else { builder };
  builder.run(tauri::generate_context!()).expect("error while building QuantAI Research preview");
}
`);
  const cargo=path.join(here,'src-tauri/Cargo.toml');
  const template=readFileSync(cargo,'utf8');
  writeFileSync(cargo,template.replace('name = "app"','name = "quantai-research-preview"').replace('description = "A Tauri App"','description = "QuantAI research-only local preview"').replace('authors = ["you"]','authors = []').replace('version = "2.8.1"','version = "=2.8.1"').replace('version = "2.13.1"','version = "=2.13.1"').replace(/^tauri-plugin-log = .*\n/m,'').replace(/^log = .*\n/m,''));
  const lock=path.join(here,'Cargo.lock');
  if(!existsSync(lock))throw Error('Pinned Windows-verified Cargo.lock is required.');
  cpSync(lock,path.join(here,'src-tauri/Cargo.lock'));
  run(process.execPath,[tauri,'icon',path.join(here,'web/icons/quantai-512.png'),'--output',path.join(here,'src-tauri/icons'),'--ios-color','#05090c']);
}
if(command==='build-web'){
  const npm=process.platform==='win32'?'npm.cmd':'npm';
  // npm.cmd on Windows needs the OS command interpreter; no user-supplied command text.
  if(process.platform==='win32')run('cmd.exe',['/d','/s','/c','npm.cmd --prefix ..\\web run build'],{NEXT_PUBLIC_BASE_PATH:'',NEXT_PUBLIC_API_BASE:''});
  else run(npm,['--prefix','../web','run','build'],{NEXT_PUBLIC_BASE_PATH:'',NEXT_PUBLIC_API_BASE:''});
}else if(command==='stage')stage();
else if(command==='verify')run(python,['preflight.py']);
else if(['android','ios','desktop'].includes(command)){
  fresh(command==='desktop'?'src-tauri':command);stage();
  if(command==='desktop')desktop();
  else{assertLocalConfig();run(process.execPath,[capacitor,'add',command,...(command==='ios'?['--packagemanager','SPM']:[])]);brandMobile(command);run(python,['stage.py','--verify',command]);}
  console.log('Generated a local source preview only. Build, device QA, signing, licensing and stores remain separate gates.');
}else throw Error('Usage: node bootstrap.mjs build-web|stage|android|ios|desktop|verify [--source ROOT_EXPORT]');
