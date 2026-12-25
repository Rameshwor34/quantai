"use client";
import {Button,PageIntro,Panel} from "@/components/Ui";
/** Fail closed if an unexpected response shape defeats a route-specific guard. */
export default function ResearchError({reset}:{error:Error&{digest?:string};reset:()=>void}){
  return <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
    <PageIntro eyebrow="Research presentation" title="Research interface unavailable"/>
    <Panel title="Result not shown">
      <p role="alert" className="text-sm text-muted">The current view could not be rendered reliably. No result from this failed view should be interpreted as evidence.</p>
      <Button className="mt-3" onClick={reset}>Retry view</Button>
    </Panel>
  </main>;
}
