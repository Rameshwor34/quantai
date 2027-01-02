import type {MetadataRoute} from "next";

export const dynamic = "force-static";

export default function manifest():MetadataRoute.Manifest {
  const base=(process.env.NEXT_PUBLIC_BASE_PATH||"").replace(/^\/+|\/+$/g,"");
  const scope=base?`/${base}/`:"/";
  return {
    id:scope,
    name:"QuantAI Research Terminal",
    short_name:"QuantAI",
    description:"Research and education: review evidence, validate financial calculations, and explore reproducible backtests.",
    lang:"en",
    start_url:scope,
    scope,
    display:"standalone",
    background_color:"#05090c",
    theme_color:"#05090c",
    categories:["education","finance","productivity"],
    icons:[
      {src:`${scope}icons/quantai-192.png`,sizes:"192x192",type:"image/png",purpose:"any"},
      {src:`${scope}icons/quantai-512.png`,sizes:"512x512",type:"image/png",purpose:"any"},
      {src:`${scope}icons/quantai-maskable-512.png`,sizes:"512x512",type:"image/png",purpose:"maskable"},
    ],
  };
}
