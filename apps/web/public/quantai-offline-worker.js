/* Network-first web document recovery only. No Cache Storage, no private files,
   no financial results, never serve cached research as current. */
(() => {
  "use strict";
  const scope = new URL(self.registration.scope);
  if (!/^\/(?:[A-Za-z0-9_-]+\/)*$/.test(scope.pathname)) {
    throw new Error("Unexpected QuantAI recovery-worker scope");
  }

  const page = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#05090c">
<title>Connection unavailable · QuantAI</title>
<style>
:root{color-scheme:dark;background:#05090c;color:#dfe9ee;font-family:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
*{box-sizing:border-box}
body{margin:0;min-height:100vh;display:grid;place-items:center;padding:max(1rem,env(safe-area-inset-top)) max(1rem,env(safe-area-inset-right)) max(1rem,env(safe-area-inset-bottom)) max(1rem,env(safe-area-inset-left))}
main{max-width:42rem;width:100%;padding:clamp(1.25rem,5vw,2.5rem);border:1px solid #253b45;border-radius:1rem;background:#10181d}
.brand{font-size:.86rem;color:#83dfdf;letter-spacing:.16em;text-transform:uppercase;font-weight:700}
.mark{display:inline-grid;place-items:center;width:1.75rem;height:1.75rem;margin-right:.55rem;border-radius:.4rem;border:1px solid #a87b32;color:#f2b64e}
h1{font-size:clamp(1.45rem,5vw,2rem);line-height:1.18;margin:1.1rem 0 .75rem}
p{color:#b5c6cd;line-height:1.65;margin:.75rem 0}
.actions{display:flex;flex-wrap:wrap;gap:.75rem;margin-top:1.5rem}
form{margin:0}
a,button{font:inherit;cursor:pointer;display:inline-flex;align-items:center;min-height:44px;padding:.7rem 1rem;border-radius:.45rem;text-decoration:none;font-weight:600;border:1px solid #42606c;color:#e6eef2}
button{background:#0c393b;border-color:#378e90;color:#a4f5ed}
a:focus-visible,button:focus-visible{outline:3px solid #f2b64e;outline-offset:3px}
.note{font-size:.8rem;color:#a0b1ba;margin-top:1.5rem}
</style>
</head>
<body>
<main id="quantai-offline-recovery">
  <div class="brand"><span class="mark" aria-hidden="true">●</span>QuantAI Research Terminal</div>
  <h1>Connection unavailable</h1>
  <p>That research screen could not be loaded. Check your connection and try again. This page does not display older evidence as current.</p>
  <p>Files and calculations from an earlier local workspace are not restored here. Reopen your authorized source files if needed.</p>
  <nav class="actions" aria-label="Recovery options">
    <form method="get" action=""><button type="submit">Retry this page</button></form>
    <a href="${scope.pathname}">Return to research home</a>
  </nav>
  <p class="note">Research and education only. No upload, trading or financial advice.</p>
</main>
</body>
</html>`;

  // Exact static Next export routes, checked against the catalog in unit tests.
  // The .txt files are router payloads, never normal document destinations.
  const routePaths = new Set(["","evidence/","model-evidence/","macro-feature-review/","oi-interval-review/","funding-reference/","uk-spot-coverage/","singapore-survey/","broad-dollar-reference/","tic-holdings/","tic-prior-context/","tic-stock-flow/","btc-regional-attribution/","industry-weighting/","btcx/","mine/","market-terminal/","market-intake/","session-ledger/","source-coverage/","asia-pacific/","treasury-coverage/","method/","source-preflight/","validate/","forecast/","ledger/","risk/","portfolio/","portfolio-tables/","snapshot-bridge/","portfolio-stress/","stress-review/","trading-desk/","paper/","paper-risk/","demo-tour/","project-launcher/","evidence-desk/","change-control/","buyer-scorecard/","trial-evaluation/","buyer-readiness/"]);
  function routerDocumentTarget(request) {
    const url = new URL(request.url);
    const relative = url.pathname.slice(scope.pathname.length);
    if (!relative.endsWith("index.txt")) return null;
    const route = relative.slice(0,-"index.txt".length);
    if (!routePaths.has(route)) return null;
    return new URL(scope.pathname+route, scope.origin).href;
  }

  function eligible(request) {
    if (request.method !== "GET" || request.mode !== "navigate" || request.destination !== "document") return false;
    const url = new URL(request.url);
    return url.origin === scope.origin && url.pathname.startsWith(scope.pathname);
  }

  // No install/activate caches and no background sync. Claim only the scope
  // established by the browser's explicit local registration.
  self.addEventListener("install", event => event.waitUntil(self.skipWaiting()));
  self.addEventListener("activate", event => event.waitUntil(self.clients.claim()));
  self.addEventListener("fetch", event => {
    if (!eligible(event.request)) return;
    const canonical = routerDocumentTarget(event.request);
    if (canonical) {
      event.respondWith(Promise.resolve(Response.redirect(canonical,302)));
      return;
    }
    event.respondWith(fetch(event.request, { cache: "no-store" }).catch(() =>
      new Response(page, {
        status: 503,
        headers: {
          "Content-Type": "text/html; charset=utf-8",
          "Cache-Control": "no-store",
          "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
          "X-Content-Type-Options": "nosniff"
        }
      })
    ));
  });
})();
