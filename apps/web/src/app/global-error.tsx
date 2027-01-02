"use client";
import {recoveryHome} from "@/components/RouteState";

/** Independent of the root layout and styles, even when its CSS is unavailable. */
export default function GlobalError({reset}:{error:Error&{digest?:string};reset:()=>void}){
  const action={display:"inline-flex",alignItems:"center",minHeight:44,border:"1px solid #f5b642",borderRadius:8,padding:"0 16px",color:"#f5b642",background:"#172025",font:"inherit",fontWeight:600,textDecoration:"none"} as const;
  return <html lang="en"><head><title>Recover QuantAI</title><meta name="viewport" content="width=device-width, initial-scale=1"/></head>
    <body style={{margin:0,background:"#05090c",color:"#d9e4ea",fontFamily:"system-ui, sans-serif",lineHeight:1.6}}>
      <main style={{maxWidth:760,margin:"0 auto",padding:"clamp(24px, 6vw, 64px) 20px"}}>
        <section style={{background:"#0b1319",border:"1px solid #20343f",borderTop:"4px solid #f5b642",borderRadius:16,padding:"clamp(20px, 5vw, 40px)"}}>
          <p style={{color:"#2dd4bf",letterSpacing:".14em",fontSize:12,fontWeight:600}}>QUANTAI · RECOVERY</p>
          <h1 style={{lineHeight:1.2,fontSize:"clamp(24px, 5vw, 36px)"}}>The research terminal could not open</h1>
          <p role="alert" style={{color:"#b5c5ce"}}>No result is available from this failed view. You can retry or open a fresh terminal. Reloading may discard local in-memory inputs.</p>
          <div style={{display:"flex",gap:12,flexWrap:"wrap",marginTop:24}}>
            <button type="button" style={action} onClick={reset}>Retry interface</button>
            <a style={action} href={recoveryHome}>Open terminal</a>
          </div>
        </section>
        <p style={{fontSize:13,color:"#b5c5ce"}}>Research and education only. Not financial advice.</p>
      </main>
    </body>
  </html>;
}
