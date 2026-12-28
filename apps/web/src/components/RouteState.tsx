import {BASE_PATH} from "@/lib/data";
import type {ReactNode} from "react";

/** Static recovery links intentionally make a fresh document request. */
export const recoveryHome = `${BASE_PATH}/`;
export const recoveryMethod = `${BASE_PATH}/method/`;

export function RouteState({label,title,description,children,busy=false}:{label:string;title:string;description:string;children?:ReactNode;busy?:boolean}) {
  return <main data-route-state={busy?"loading":"recovery"} className="mx-auto flex w-full max-w-4xl flex-col px-4 py-8 sm:px-6 sm:py-16">
    <section aria-busy={busy||undefined} className="overflow-hidden rounded-2xl border border-white/10 bg-ink-850 shadow-panel">
      <div className="h-1 bg-gradient-to-r from-risk via-money to-ink-600" aria-hidden="true"/>
      <div className="p-5 sm:p-10">
        <div className="mb-5 flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-risk">
          <span aria-hidden="true" className="h-2 w-2 rounded-full bg-risk"/>{label}
        </div>
        <h1 className="text-2xl font-semibold tracking-tight text-mist sm:text-4xl">{title}</h1>
        <p className="mt-3 max-w-xl text-sm leading-relaxed text-muted sm:text-base" role={busy?"status":undefined}>{description}</p>
        {children}
      </div>
    </section>
    <p className="mt-4 text-xs leading-relaxed text-muted">QuantAI · Research and education only. No unavailable result is treated as evidence.</p>
  </main>;
}
export function RecoveryLinks(){
  return <div className="mt-6 flex flex-wrap gap-3">
    <a className="inline-flex min-h-11 items-center rounded-lg border border-money/50 bg-money/10 px-4 py-2 text-sm font-semibold text-money hover:bg-money/20 focus-visible:outline focus-visible:outline-2 focus-visible:outline-money" href={recoveryHome}>Return to Backtest Lab</a>
    <a className="inline-flex min-h-11 items-center rounded-lg border border-white/15 px-4 py-2 text-sm font-medium text-mist hover:bg-white/5 focus-visible:outline focus-visible:outline-2 focus-visible:outline-money" href={recoveryMethod}>Methods &amp; data</a>
  </div>;
}
