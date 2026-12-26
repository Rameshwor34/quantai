"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";

const NAV = [
  { href: "/", label: "Backtest Lab", short: "Backtest" },
  { href: "/validate/", label: "Validate strategy", short: "Validate" },
  { href: "/forecast/", label: "Validate forecasts", short: "Forecast" },
  { href: "/portfolio/", label: "Validate portfolio", short: "Portfolio" },
  { href: "/portfolio-stress/", label: "Portfolio Stress Lab", short: "Stress" },
  { href: "/stress-review/", label: "Stress Evidence Review", short: "Review" },
  { href: "/ledger/", label: "Executed fill ledger", short: "Ledger" },
  { href: "/demo-tour/", label: "Guided Rehearsal", short: "Tour" },
  { href: "/market-intake/", label: "Market data intake", short: "Data" },
  { href: "/paper-risk/", label: "Paper Risk Review", short: "Shadow" },
  { href: "/buyer-readiness/", label: "Buyer Readiness Review", short: "Buyer" },
  { href: "/project-launcher/", label: "Project Launcher", short: "Project" },
  { href: "/evidence-desk/", label: "Evidence Desk", short: "Desk" },
  { href: "/paper/", label: "Paper Lab", short: "Paper" },
  { href: "/evidence/", label: "Real evidence", short: "Evidence" },
  { href: "/risk/", label: "Risk Studio", short: "Risk" },
  { href: "/btcx/", label: "BTC-X Chain Graph", short: "BTC-X" },
  { href: "/mine/", label: "MineAI Desk", short: "MineAI" },
  { href: "/method/", label: "Method & data", short: "Method" },
];

function norm(path: string): string {
  if (!path) return "/";
  return path.endsWith("/") ? path : `${path}/`;
}

export default function SiteHeader() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const menuButton=useRef<HTMLButtonElement>(null),focusContent=useRef(false);
  const current = norm(pathname || "/");
  const privateRoute = ["/validate/", "/forecast/", "/portfolio/", "/paper/", "/evidence-desk/", "/project-launcher/", "/portfolio-stress/", "/stress-review/", "/ledger/", "/demo-tour/", "/market-intake/", "/paper-risk/", "/buyer-readiness/"].includes(current);

  useEffect(() => {
    setOpen(false);
    // Preserve a keyboard navigation intent through client routing or a static-host full page load.
    let saved="";
    try{saved=sessionStorage.getItem("quantai-focus-content")||"";}catch{/* storage may be blocked */}
    if(focusContent.current||saved===norm(pathname||"/")){
      focusContent.current=false;
      try{sessionStorage.removeItem("quantai-focus-content");}catch{/* optional enhancement */}
      const restore=()=>{
        const focused=document.activeElement;
        if(focused===document.body||focused===document.documentElement||focused===menuButton.current||
          document.getElementById("mobile-navigation")?.contains(focused))document.getElementById("content")?.focus();
      };
      const frame=requestAnimationFrame(restore);
      const timer=window.setTimeout(restore,120);
      return ()=>{cancelAnimationFrame(frame);window.clearTimeout(timer);};
    }
  }, [pathname]);

  return (
    <header onKeyDown={e=>{if(e.key==="Escape"&&open){e.preventDefault();setOpen(false);menuButton.current?.focus();}}} className="sticky top-0 z-40 border-b border-white/[0.06] bg-ink-950/85 backdrop-blur-md">
      <div className="mx-auto flex h-14 max-w-7xl items-center gap-4 px-4 sm:px-6">
        <Link href="/" prefetch={privateRoute ? false : undefined} className="group flex items-center gap-2.5">
          <span className="relative flex h-7 w-7 items-center justify-center rounded-md border border-money/40 bg-money/10">
            <span className="h-2 w-2 rounded-full bg-money shadow-[0_0_10px_rgba(245,182,66,0.9)]" />
          </span>
          <span className="flex flex-col leading-none">
            <span className="text-[15px] font-semibold tracking-tight text-mist">
              Quant<span className="text-money">AI</span>
            </span>
            <span className="mt-0.5 text-[10px] uppercase tracking-[0.18em] text-faint">research terminal</span>
          </span>
        </Link>

        <nav aria-label="Main" className="ml-auto hidden items-center gap-0 2xl:flex">
          {NAV.map((item) => {
            const active = current === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                prefetch={privateRoute ? false : undefined}
                aria-label={item.label}
                aria-current={active ? "page" : undefined}
                className={`relative rounded-md px-2 py-1.5 text-[13px] transition-colors ${
                  active ? "text-money" : "text-muted hover:text-mist"
                }`}
              >
                {item.short}
                {active ? (
                  <span className="absolute inset-x-3 -bottom-[9px] h-[2px] rounded-full bg-money" />
                ) : null}
              </Link>
            );
          })}
        </nav>

        <div className="ml-auto flex items-center gap-2 2xl:ml-3">
          <span className="hidden items-center gap-1.5 rounded-full border border-white/10 px-2.5 py-1 text-[10px] uppercase tracking-[0.14em] text-muted md:inline-flex">
            <span className={`h-1.5 w-1.5 rounded-full ${current === "/evidence/" ? "bg-risk" : "bg-money"}`} />
            {current === "/buyer-readiness/" ? "local review" : current === "/paper-risk/" ? "shadow review" : current === "/market-intake/" ? "local data audit" : current === "/demo-tour/" ? "synthetic rehearsal" : current === "/ledger/" ? "local reconciliation" : current === "/stress-review/" ? "local review" : current === "/portfolio-stress/" ? "local stress" : current === "/project-launcher/" ? "local project" : current === "/evidence-desk/" ? "local review" : current === "/portfolio/" ? "local valuation" : current === "/forecast/" ? "local validation" : current === "/paper/" ? "offline replay" : current === "/validate/" ? "local validation" : current === "/evidence/" ? "historical real data" : "synthetic demo"}
          </span>
          <button
            type="button"
            ref={menuButton}
            aria-label="Toggle navigation"
            aria-controls="mobile-navigation"
            aria-expanded={open}
            onClick={() => setOpen((v) => !v)}
            className="inline-flex h-9 w-9 items-center justify-center rounded-md border border-white/10 text-mist 2xl:hidden"
          >
            <span className="sr-only">Menu</span>
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden="true">
              {open ? (
                <path d="M4 4l10 10M14 4L4 14" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
              ) : (
                <path d="M3 5h12M3 9h12M3 13h12" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
              )}
            </svg>
          </button>
        </div>
      </div>

      <nav id="mobile-navigation" aria-label="Main" hidden={!open} className="border-t border-white/[0.06] bg-ink-950/95 px-4 py-2 2xl:hidden">
          {NAV.map((item) => {
            const active = current === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                prefetch={privateRoute ? false : undefined}
                onClick={e=>{if(e.button===0&&!e.metaKey&&!e.ctrlKey&&!e.altKey&&!e.shiftKey){if(active){setOpen(false);document.getElementById("content")?.focus();}else {focusContent.current=true;try{sessionStorage.setItem("quantai-focus-content",item.href);}catch{/* optional */}}}}}
                aria-current={active ? "page" : undefined}
                className={`flex items-center justify-between rounded-md px-3 py-2.5 text-sm ${
                  active ? "bg-money/10 text-money" : "text-muted hover:bg-white/[0.03] hover:text-mist"
                }`}
              >
                {item.label}
                <span className="num text-[10px] uppercase tracking-[0.12em] text-faint">{item.short}</span>
              </Link>
            );
          })}
        </nav>
    </header>
  );
}
