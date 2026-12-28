import {RouteState} from "@/components/RouteState";

export default function Loading(){
  return <RouteState busy label="QuantAI · Opening tool" title="Preparing your research view" description="Loading the selected tool and its available evidence. Results are not shown until the view is ready.">
    <div aria-hidden="true" className="mt-7 grid gap-3 sm:grid-cols-3">
      {[0,1,2].map(i=><div className="rounded-xl border border-white/10 bg-ink-900 p-4" key={i}><div className="h-3 w-24 max-w-full rounded bg-ink-600"/><div className="mt-4 h-6 w-2/3 rounded bg-ink-700 motion-safe:animate-pulse"/></div>)}
    </div>
    <div aria-hidden="true" className="mt-3 h-40 rounded-xl border border-white/10 bg-ink-900 motion-safe:animate-pulse"/>
  </RouteState>;
}
