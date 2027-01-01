"use client";
import {useEffect,useState} from "react";
import {Badge,Button,StatTile} from "@/components/Ui";
import {money,type TicketInput} from "@/lib/tradeTicket";
import type {DepthLevel} from "@/lib/depthSweep";
import {advancePaperTicket,stagePaperTicket,type PaperTicket} from "@/lib/localPaperTicket";

type State={session:PaperTicket|null;notice:string};
export default function LocalPaperRehearsal({ticket,levels,fixture,nowMs}:{ticket:TicketInput;levels:readonly DepthLevel[];fixture:boolean;nowMs:number}){
  const [state,setState]=useState<State>({session:null,notice:""});
  const [ttl,setTtl]=useState("60");
  const session=state.session;
  useEffect(()=>{
    setState(s=>{
      if(!s.session||s.session.state!=="staged"||nowMs<s.session.expiresAtMs)return s;
      const r=advancePaperTicket(s.session,"expire",nowMs);
      return {session:r.session,notice:r.error??"Local rehearsal expired; reservations released."};
    });
  },[nowMs]);
  function stage(){
    const at=Date.now();
    setState(s=>{
      if(s.session)return {...s,notice:"Clear the previous rehearsal before staging another."};
      try{
        if(!/^[1-9]\d{0,2}$/.test(ttl))throw Error("Enter a whole lifetime from 1 to 300 seconds.");
        return {session:stagePaperTicket(ticket,levels,fixture,at,Number(ttl)),notice:"Frozen local ticket and declared ladder; resources reserved in the model only."};
      }catch(e){return {session:null,notice:e instanceof Error?e.message:"Unable to stage this rehearsal."};}
    });
  }
  function advance(command:"match"|"cancel"){
    const at=Date.now();
    setState(s=>{
      if(!s.session)return s;
      const r=advancePaperTicket(s.session,command,at);
      return {session:r.session,notice:r.error??"Rehearsal closed; no later liquidity or actual order is inferred."};
    });
  }
  const terminal=session!==null&&session.state!=="staged";
  return <section className="mt-5 space-y-3 rounded border border-money/30 bg-ink-900/50 p-3" aria-label="Local immediate-or-cancel paper rehearsal">
    <h3 className="font-semibold text-mist">Paper rehearsal: immediate-or-cancel</h3>
    <p className="text-xs text-muted">Explicitly stage one frozen ticket and one declared ladder. Match once or cancel. The remainder closes; no order is submitted or rests on a book. Edits to the ticket, clearing, or leaving this page discard the in-memory rehearsal. Editing the visible ladder does not change a staged frozen ladder. This is separate from the pinned Paper Lab.</p>
    <label className="block max-w-xs text-xs text-muted">Rehearsal expiry (whole seconds, 1–300)
      <input disabled={session!==null} className="mt-1 block w-full rounded border border-white/20 bg-ink-900 p-2 text-mist" value={ttl} inputMode="numeric" maxLength={3} onChange={e=>setTtl(e.target.value)}/>
    </label>
    <div className="flex flex-wrap gap-2">
      <Button disabled={session!==null} onClick={stage}>Stage paper rehearsal</Button>
      <Button disabled={!session||terminal} onClick={()=>advance("match")}>Model one snapshot match</Button>
      <Button variant="ghost" disabled={!session||terminal} onClick={()=>advance("cancel")}>Cancel paper rehearsal</Button>
      <Button variant="ghost" disabled={!session||!terminal} onClick={()=>setState({session:null,notice:"Rehearsal cleared."})}>Clear closed rehearsal</Button>
    </div>
    <p className="text-sm text-muted" role="status">{state.notice}</p>
    {session&&<>
      <div className="flex flex-wrap gap-2"><Badge tone="amber">{session.state.replace(/_/g," ")}</Badge><Badge tone="muted">{session.fixture?"Fictional demo":"Declared local inputs"}</Badge><Badge tone="muted">No actual order</Badge></div>
      <p className="text-xs text-muted">Frozen: {session.ticket.symbol} {session.ticket.side}, {session.ticket.quantity} units, limit ${session.ticket.limit}; {session.levels.length} declared levels. Expiry: {new Date(session.expiresAtMs).toISOString()}.</p>
      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile label="Initial modeled cash reserve" value={money(session.initialCashReserve)}/>
        <StatTile label="Cash still reserved" value={money(session.cashReserve)}/>
        <StatTile label="Initial modeled unit reserve" value={session.initialUnitReserve.toString()}/>
        <StatTile label="Units still reserved" value={session.unitReserve.toString()}/>
        <StatTile label="Matched units" value={session.result?.filledUnits.toString()??"Unavailable"}/>
        <StatTile label="Modeled matched principal" value={money(session.result?.principalCents??null)}/>
        <StatTile label="Modeled charged fee" value={money(session.result?.feeCents??null)}/>
        <StatTile label="Post-match settled cash" value={money(session.result?.settledCashAfterCents??null)} hint="No credit for unsettled sale proceeds."/>
        <StatTile label="Post-match available units" value={session.result?.availableUnitsAfter?.toString()??"Unavailable"} hint="No credit for unsettled purchases."/>
        <StatTile label="Released reserve cash" value={money(session.releasedCash)}/>
        <StatTile label="Released reserve units" value={session.releasedUnits?.toString()??"Unavailable"}/>
        <StatTile label="Closed unmatched units" value={terminal?(session.result?.remainingUnits?.toString()??session.ticket.quantity):"Unavailable"}/>
      </div>
      <ol className="space-y-1 text-xs text-muted" aria-label="Paper rehearsal event history">{session.events.map(e=><li key={e.n}>{e.n}. {new Date(e.atMs).toISOString()} · {e.kind.replace(/_/g," ")} · {e.state.replace(/_/g," ")}</li>)}</ol>
    </>}
  </section>;
}
