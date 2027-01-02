"use client";
import {RecoveryLinks,RouteState} from "@/components/RouteState";

/** Fail closed if an unexpected response shape defeats a route-specific guard. */
export default function ResearchError({reset}:{error:Error&{digest?:string};reset:()=>void}){
  return <RouteState label="Research presentation · Recovery" title="Research interface unavailable" description="The current view could not be rendered reliably. No result from this failed view should be interpreted as evidence.">
    <div role="alert" className="mt-5 rounded-lg border border-money/25 bg-money/5 p-4 text-sm text-muted">Try rendering the view again. If it still fails, return to the terminal or open another tool. Reloading can discard local in-memory inputs.</div>
    <button type="button" className="mt-5 min-h-11 rounded-lg border border-risk/40 bg-risk/10 px-4 py-2 text-sm font-semibold text-risk hover:bg-risk/20 focus-visible:outline focus-visible:outline-2 focus-visible:outline-risk" onClick={reset}>Retry view</button>
    <RecoveryLinks/>
  </RouteState>;
}
