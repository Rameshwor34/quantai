import Link from "next/link";
import {BUYER_PATH,MODE_LABEL,ROUTES} from "@/lib/routeCatalog";

export default function HomeWorkflow(){
 const guide=ROUTES.find(r=>r.href==="/method/")!,historic=ROUTES.find(r=>r.href==="/evidence/")!;
 return <section aria-labelledby="workflow-heading" id="workflow-start" className="mb-6 min-w-0 overflow-hidden rounded-xl border border-white/10 bg-ink-850/80 shadow-panel">
  <div className="grid gap-4 border-b border-white/[0.06] p-4 sm:p-6 lg:grid-cols-[1.4fr_1fr]">
   <div><p className="text-xs font-semibold uppercase tracking-[0.18em] text-risk">Research terminal / guided evaluation</p><h2 id="workflow-heading" className="mt-2 text-2xl font-semibold tracking-tight text-mist sm:text-3xl">From research to reproducible evidence</h2><p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted">Start with generated examples, use separate authorized local inputs for validation, then review missing evidence before any buyer or production decision. QuantAI is research and education only, not advice, live trading or a cleared commercial product.</p>
    <div className="mt-4 flex flex-wrap gap-2"><Link href="/demo-tour/" prefetch={false} className="rounded-md border border-risk/40 bg-risk/10 px-3 py-2 text-sm font-semibold text-risk focus-visible:outline focus-visible:outline-2 focus-visible:outline-money">Start guided rehearsal</Link><a href="#backtest-workspace" className="rounded-md border border-white/10 px-3 py-2 text-sm text-mist focus-visible:outline focus-visible:outline-2 focus-visible:outline-money">Go to Backtest Lab</a></div>
   </div>
   <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-1">
    <Link href={historic.href} prefetch={false} className="block min-w-0 rounded-lg border border-risk/25 p-3 hover:border-risk/50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-money"><span className="text-xs font-semibold uppercase tracking-wide text-risk">{MODE_LABEL[historic.mode]}</span><span className="mt-1 block text-sm font-semibold text-mist">{historic.label}</span><span className="mt-1 block text-xs text-muted">{historic.detail}</span></Link>
    <Link href={guide.href} prefetch={false} className="block min-w-0 rounded-lg border border-white/10 p-3 hover:border-money/40 focus-visible:outline focus-visible:outline-2 focus-visible:outline-money"><span className="text-xs font-semibold uppercase tracking-wide text-money">{MODE_LABEL[guide.mode]}</span><span className="mt-1 block text-sm font-semibold text-mist">{guide.label}</span><span className="mt-1 block text-xs text-muted">{guide.detail}</span></Link>
   </div>
  </div>
  <div className="p-4 sm:p-6"><h3 className="text-xs font-semibold uppercase tracking-wider text-muted">Suggested prospective design-partner path</h3><div className="mt-3 grid gap-3 sm:grid-cols-3">
   {BUYER_PATH.map((x,i)=><Link key={x.route} href={x.route} prefetch={false} className="block min-w-0 rounded-lg border border-white/10 bg-ink-900/50 p-3 hover:border-money/40 focus-visible:outline focus-visible:outline-2 focus-visible:outline-money"><p className={`text-[11px] font-medium uppercase tracking-wider ${i===0?"text-risk":"text-money"}`}>{i===0?"Synthetic only":i===1?"Local user-asserted": "Source-free report review"}</p><p className="mt-1 text-sm font-semibold text-mist">{x.title}</p><p className="mt-2 text-xs leading-relaxed text-muted">{x.summary}</p></Link>)}
  </div><p className="mt-3 text-xs text-faint">The categories and Find tools directory include every existing research, data, validation, risk, paper and evaluation path. No opening, upload, market connection, or external sharing occurs merely by viewing this guide.</p></div>
 </section>;
}
