"use client";

import Link from "next/link";
import {usePathname} from "next/navigation";
import {useEffect,useRef,useState,type MouseEvent,type KeyboardEvent} from "react";
import {GROUPS,MODE_LABEL,currentRoute,normalizeRoute,type Group,type EvidenceMode} from "@/lib/routeCatalog";
import {DIRECTORY_MODES,directoryResults,directoryFocusIndex,localWorkspaceMode} from "@/lib/directoryNavigation";

export default function SiteHeader(){
 const pathname=usePathname(),current=normalizeRoute(pathname),active=currentRoute(current);
 const [open,setOpen]=useState(false),[group,setGroup]=useState<Group|null>(null),[query,setQuery]=useState(""),[mode,setMode]=useState<EvidenceMode|null>(null);
 const root=useRef<HTMLElement>(null),menuButton=useRef<HTMLButtonElement|null>(null),search=useRef<HTMLInputElement>(null),directory=useRef<HTMLElement>(null),focusContent=useRef(false),directoryOpen=useRef(false);
 const results=directoryResults(query,group,mode);
 // The absolute directory must stay inside the usable viewport even when the native
 // status area, breadcrumbs, font size, orientation or window size changes.
 useEffect(()=>{
  const header=root.current;if(!header)return;
  // Measure only content and border. CSS adds the live top inset independently,
  // so an OS inset change never needs to wait for a ResizeObserver callback.
  const measure=()=>{
   const top=Number.parseFloat(getComputedStyle(header).paddingTop)||0;
   document.documentElement.style.setProperty("--qa-header-content-height",`${header.getBoundingClientRect().height-top}px`);
  };
  measure();const observer=typeof ResizeObserver!=="undefined"?new ResizeObserver(measure):null;observer?.observe(header);if(header.firstElementChild)observer?.observe(header.firstElementChild);
  window.addEventListener("resize",measure);
  return()=>{observer?.disconnect();window.removeEventListener("resize",measure);document.documentElement.style.removeProperty("--qa-header-content-height");};
 },[]);
 function restoreTrigger(){if(menuButton.current?.getClientRects().length){menuButton.current?.focus({preventScroll:true});return;}const alternate=Array.from(root.current?.querySelectorAll<HTMLButtonElement>('button[aria-label="Toggle navigation"],button[aria-label="Find a tool"]')??[]).find(b=>b.getClientRects().length>0);alternate?.focus({preventScroll:true});}
 function close(restore=false){directoryOpen.current=false;setOpen(false);setGroup(null);setQuery("");setMode(null);if(restore)restoreTrigger();}
 function disclose(e:MouseEvent<HTMLButtonElement>,selected:Group|null){
  if(open&&group===selected){close(true);return;}
  menuButton.current=e.currentTarget;directoryOpen.current=true;setGroup(selected);setQuery("");setMode(null);setOpen(true);
  // Touch users should be able to browse immediately without opening the soft keyboard.
  // A keyboard activation or fine-pointer desktop keeps the accessible search-first flow.
  const focusSearch=e.detail===0||window.matchMedia("(pointer: fine)").matches;
  requestAnimationFrame(()=>{
   if(!directoryOpen.current||!directory.current||directory.current.hidden)return;
   directory.current.scrollTop=0;
   if(focusSearch)search.current?.focus({preventScroll:true});
  });
 }
 useEffect(()=>{
  directoryOpen.current=false;setOpen(false);setGroup(null);setQuery("");setMode(null);
  let saved="";try{saved=sessionStorage.getItem("quantai-focus-content")||"";if(saved)sessionStorage.removeItem("quantai-focus-content");}catch{/* optional navigation focus */}
  if(focusContent.current||saved===normalizeRoute(pathname)){
   focusContent.current=false;
   const restore=()=>{if(directoryOpen.current)return;const focused=document.activeElement;if(focused===document.body||focused===document.documentElement||root.current?.contains(focused))document.getElementById("content")?.focus({preventScroll:true});};
   const frame=requestAnimationFrame(restore),timer=window.setTimeout(restore,120);
   return()=>{cancelAnimationFrame(frame);window.clearTimeout(timer);};
  }
 },[pathname]);
 useEffect(()=>{
  if(!open)return;
  const outside=(e:Event)=>{if(e.target instanceof Node&&!root.current?.contains(e.target)){directoryOpen.current=false;setOpen(false);setGroup(null);setQuery("");setMode(null);}};
  const resize=()=>{if(menuButton.current&&menuButton.current.getClientRects().length===0){const shouldRestore=root.current?.contains(document.activeElement);directoryOpen.current=false;setOpen(false);setGroup(null);setQuery("");setMode(null);if(shouldRestore)requestAnimationFrame(restoreTrigger);}};
  document.addEventListener("pointerdown",outside);document.addEventListener("focusin",outside);window.addEventListener("resize",resize);
  return()=>{document.removeEventListener("pointerdown",outside);document.removeEventListener("focusin",outside);window.removeEventListener("resize",resize);};
 },[open]);
 function follow(e:MouseEvent<HTMLAnchorElement>,href:string){
  if(e.button!==0||e.metaKey||e.ctrlKey||e.altKey||e.shiftKey)return;
  if(href===current){e.preventDefault();close();document.getElementById("content")?.focus();return;}
  focusContent.current=true;
  // Only explicit navigation target, never search query or private data.
  try{sessionStorage.setItem("quantai-focus-content",href);}catch{/* optional focus recovery across static page load */}
  close();
 }
 function directoryKeys(e:KeyboardEvent<HTMLElement>){
  if(e.nativeEvent.isComposing||e.altKey||e.ctrlKey||e.metaKey||e.shiftKey)return;
  const links=Array.from(directory.current?.querySelectorAll<HTMLAnchorElement>("a[data-directory-link]")??[]);
  const target=e.target,currentIndex=links.findIndex(a=>a===target);
  if(target!==search.current&&currentIndex<0)return;
  const next=directoryFocusIndex(e.key,currentIndex,links.length);
  if(next!==null){e.preventDefault();links[next].focus({preventScroll:true});links[next].scrollIntoView({block:"nearest"});}
 }
 return <header ref={root} onKeyDown={e=>{if(e.key==="Escape"&&open){e.preventDefault();close(true);}}} className="qa-site-header sticky top-0 z-40 border-b border-white/[0.06] bg-ink-950/95 backdrop-blur-md">
  <div className="mx-auto max-w-7xl px-4 sm:px-6">
   <div className="flex min-h-14 items-center gap-3 py-2">
    <Link href="/" prefetch={false} onClick={e=>follow(e,"/")} className="group flex shrink-0 items-center gap-2.5 rounded focus-visible:outline focus-visible:outline-2 focus-visible:outline-money">
     <span className="relative flex h-7 w-7 items-center justify-center rounded-md border border-money/40 bg-money/10"><span className="h-2 w-2 rounded-full bg-money shadow-[0_0_10px_rgba(245,182,66,0.9)]"/></span>
     <span className="flex flex-col leading-none"><span className="text-[15px] font-semibold tracking-tight text-mist">Quant<span className="text-money">AI</span></span><span className="mt-0.5 text-[10px] uppercase tracking-[0.16em] text-faint">research terminal</span></span>
    </Link>
    <button type="button" aria-label="Toggle navigation" aria-controls="mobile-navigation" aria-expanded={open} onClick={e=>open?close(true):disclose(e,null)} className="ml-auto rounded-md border border-white/10 px-3 py-2 text-sm text-mist focus-visible:outline focus-visible:outline-2 focus-visible:outline-money lg:hidden">
     <span>{open?"Close tools":"Browse tools"}</span>
    </button>
    <nav aria-label="Tool categories" className="ml-auto hidden items-center gap-1 lg:flex">
     {GROUPS.map(g=><button key={g} type="button" aria-controls="mobile-navigation" aria-expanded={open&&group===g} data-current-group={active?.group===g?"true":"false"} onClick={e=>disclose(e,g)} className={"rounded-md border px-2.5 py-2 text-sm font-medium focus-visible:outline focus-visible:outline-2 focus-visible:outline-money "+(active?.group===g?"border-money/35 bg-money/10 text-money":"border-transparent text-muted hover:border-white/10 hover:text-mist")}>{g}<span aria-hidden="true" className="ml-1 text-xs">▾</span></button>)}
    </nav>
    <button type="button" aria-label="Find a tool" aria-controls="mobile-navigation" aria-expanded={open&&group===null} onClick={e=>disclose(e,null)} className="hidden rounded-md border border-risk/30 bg-risk/5 px-3 py-2 text-sm text-risk focus-visible:outline focus-visible:outline-2 focus-visible:outline-money lg:block">Find tools</button>
   </div>
   <div className="flex min-w-0 flex-wrap items-center justify-between gap-x-4 gap-y-1 border-t border-white/[0.05] py-1.5 text-[11px] text-muted">
    <div className="min-w-0"><span className="text-faint">{active?.group??"Research"} / </span><span aria-current="page" className="font-medium text-mist">{active?.label??"Current page"}</span></div>
    {active&&<span className={"inline-flex min-w-0 items-center gap-1.5 text-[11px] "+(active.mode==="historical_evidence"?"text-risk":"text-muted")}><span className={"h-1.5 w-1.5 shrink-0 rounded-full "+(active.mode==="historical_evidence"?"bg-risk":"bg-money")}/>{MODE_LABEL[active.mode]}</span>}
   </div>
  </div>
  <nav ref={directory} id="mobile-navigation" aria-label="Tool directory" hidden={!open} onKeyDown={directoryKeys} className="qa-tool-directory absolute inset-x-0 top-full overflow-y-auto overscroll-contain border-t border-white/10 bg-ink-950 shadow-panel">
   <div className="mx-auto max-w-7xl space-y-3 px-4 py-4 sm:px-6">
    <div className="flex flex-wrap items-end gap-3">
     <label className="min-w-0 flex-1 text-xs font-semibold text-muted" htmlFor="tool-search">Find a tool by name, task or evidence mode<input id="tool-search" ref={search} type="search" value={query} autoComplete="off" spellCheck={false} maxLength={120} aria-describedby="directory-key-hint" onChange={e=>setQuery(e.target.value)} placeholder="e.g. forecast, ledger, buyer" className="mt-1 block w-full min-w-0 rounded-md border border-white/15 bg-ink-900 px-3 py-2 text-sm text-mist focus-visible:outline focus-visible:outline-2 focus-visible:outline-money"/></label>
     <button type="button" onClick={e=>{setQuery("");setGroup(null);setMode(null);if(directory.current)directory.current.scrollTop=0;if(e.detail===0||window.matchMedia("(pointer: fine)").matches)search.current?.focus({preventScroll:true});}} className="rounded-md border border-white/10 px-3 py-2 text-sm text-muted focus-visible:outline focus-visible:outline-2 focus-visible:outline-money">All tools</button>
     <button type="button" onClick={()=>close(true)} className="rounded-md border border-white/10 px-3 py-2 text-sm text-muted focus-visible:outline focus-visible:outline-2 focus-visible:outline-money">Close</button>
    </div>
    <div className="grid gap-2 sm:grid-cols-2">
     <label className="min-w-0 text-xs font-semibold text-muted">Category<select aria-label="Tool category filter" value={group??""} onChange={e=>setGroup((e.target.value||null) as Group|null)} className="mt-1 block w-full min-w-0 rounded-md border border-white/15 bg-ink-900 p-2 text-sm text-mist focus-visible:outline focus-visible:outline-2 focus-visible:outline-money"><option value="">All categories</option>{GROUPS.map(g=><option key={g} value={g}>{g}</option>)}</select></label>
     <label className="min-w-0 text-xs font-semibold text-muted">Evidence mode<select aria-label="Evidence mode filter" value={mode??""} onChange={e=>setMode((e.target.value||null) as EvidenceMode|null)} className="mt-1 block w-full min-w-0 rounded-md border border-white/15 bg-ink-900 p-2 text-sm text-mist focus-visible:outline focus-visible:outline-2 focus-visible:outline-money"><option value="">All evidence modes</option>{DIRECTORY_MODES.map(m=><option key={m} value={m}>{MODE_LABEL[m]}</option>)}</select></label>
    </div>
    <p id="directory-key-hint" className="text-xs text-muted">Tab through controls. Down/Up from search moves to a result; arrows move among results, Home/End jump to ends, Enter opens, Escape closes.</p>
    {localWorkspaceMode(active?.mode)&&<p className="rounded-md border border-money/30 bg-money/5 p-2 text-xs text-muted">Leaving this local workspace can discard in-memory files and results. Reset or export deliberately before navigating; directory search never reads your files.</p>}
    <p role="status" aria-live="polite" className="text-xs text-muted">{results.length} tools {query.trim()?"matching search":group?"in "+group:"across six categories"}{mode?" · "+MODE_LABEL[mode]:""}.</p>
    {results.length===0?<p className="rounded-md border border-white/10 p-4 text-sm text-muted">No matching tool. Try a broader task, change filters or All tools.</p>:<div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
     {GROUPS.map(g=>{const entries=results.filter(r=>r.group===g);return entries.length>0?<section key={g} aria-label={g} className="min-w-0 rounded-lg border border-white/10 bg-ink-900/50 p-2.5"><h2 className="px-2 pb-1 text-xs font-semibold uppercase tracking-wider text-risk">{g}</h2><div className="space-y-1">{entries.map(r=><Link key={r.href} href={r.href} prefetch={false} data-directory-link="true" aria-current={r.href===current?"page":undefined} onClick={e=>follow(e,r.href)} className={"block min-w-0 rounded-md border px-2 py-2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-money "+(r.href===current?"border-money/40 bg-money/10":"border-transparent hover:border-white/10 hover:bg-white/[0.03]")}>
      <span className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1"><span className={"text-sm font-semibold "+(r.href===current?"text-money":"text-mist")}>{r.label}</span>{r.href===current&&<span className="text-[10px] text-money">Current</span>}</span><span className="mt-0.5 block text-[11px] text-muted">{MODE_LABEL[r.mode]}</span><span className="mt-1 block text-xs leading-relaxed text-faint">{r.detail}</span>
     </Link>)}</div></section>:null;})}
    </div>}
    <p className="text-xs text-muted">Opening a route deliberately loads its resources. Directory search and browsing never prefetch tools or inspect private inputs.</p>
   </div>
  </nav>
 </header>;
}
