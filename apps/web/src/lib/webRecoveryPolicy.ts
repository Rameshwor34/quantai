/** Recovery worker is web-only and always scoped to the app's static base. */
export function webRecoveryScope(protocol:string,hostname:string,basePath:string,nativeHint:boolean):string|null{
  if(nativeHint)return null;
  const host=hostname.toLowerCase();
  const isWeb=protocol==="https:" && host.length>0 && !["localhost","127.0.0.1","[::1]","0.0.0.0"].includes(host) && !host.endsWith(".localhost");
  // Explicit isolated testing loopback; never the native https://localhost origin.
  const isLoopbackTest=protocol==="http:" && host==="127.0.0.1";
  if(!isWeb&&!isLoopbackTest)return null;
  const base=basePath.replace(/^\/+|\/+$/g,"");
  const scope=base?`/${base}/`:"/";
  return /^\/(?:[A-Za-z0-9_-]+\/)*$/.test(scope)?scope:null;
}
