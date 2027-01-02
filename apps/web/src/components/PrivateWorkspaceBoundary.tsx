"use client";
import {useEffect,useRef,useState,type ReactNode} from "react";
import {usePathname} from "next/navigation";
import {currentRoute} from "@/lib/routeCatalog";
import {localWorkspaceMode} from "@/lib/directoryNavigation";
/** Only local tools are reset on a persisted history restore; no file reads or storage. */
export default function PrivateWorkspaceBoundary({children}:{children:ReactNode}){
 const pathname=usePathname(),route=currentRoute(pathname),local=localWorkspaceMode(route?.mode);
 const [generation,setGeneration]=useState(0),[notice,setNotice]=useState(""),button=useRef<HTMLButtonElement>(null);
 useEffect(()=>{setNotice("");},[pathname]);
 useEffect(()=>{
  if(!local)return;
  function onPageShow(e:PageTransitionEvent){if(e.persisted){setGeneration(x=>x+1);setNotice("Local workspace reset after browser history restore. Select evidence again.");}}
  window.addEventListener("pageshow",onPageShow);return()=>window.removeEventListener("pageshow",onPageShow);
 },[local,pathname]);
 function reset(){setGeneration(x=>x+1);setNotice("Local workspace reset. Select evidence again.");button.current?.focus();}
 if(!local)return <>{children}</>;
 return <>
  <aside aria-label="Private local workspace controls" className="mx-auto mt-3 max-w-7xl px-4 sm:px-6 print:hidden">
   <div className="flex flex-col items-start justify-between gap-2 sm:flex-row sm:gap-3 rounded-md border border-white/10 bg-ink-900/60 p-3 text-xs text-muted">
    <div className="w-full min-w-0 sm:w-auto sm:flex-1"><p className="font-semibold text-mist">Local workspace only</p><p className="mt-1">Use authorized files. Leaving or restoring this tool may discard its in-memory inputs. Export only what you intend to share. Reset does not erase original files, downloads, print jobs or browser/device history.</p><p role="status" aria-live="polite" className="mt-1 text-money">{notice}</p></div>
    <button ref={button} type="button" onClick={reset} className="min-h-11 max-w-full shrink-0 rounded-md border border-money/40 px-3 py-2 text-sm font-semibold text-money focus-visible:outline focus-visible:outline-2 focus-visible:outline-money">Reset local workspace</button>
   </div>
  </aside>
  <div key={pathname+":"+generation}>{children}</div>
 </>;
}
