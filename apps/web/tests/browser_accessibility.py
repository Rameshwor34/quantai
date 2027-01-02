"""Pinned axe-core WCAG A/AA browser checks on representative rendered product states.

This is a regression gate, not a WCAG conformance audit. Automated incomplete
results are recorded for human review; errors and detected violations fail.
All pages come from a local static export. No accounts or customer data.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
import tempfile
import threading
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from browser_navigation import WEB, Handler
from playwright.async_api import async_playwright

AXE_VERSION = "4.14.1"
AXE_SHA256 = "29348999450cdf2849a8e70b7912fc2da85a849da39c0d0d5394f51d4a9ed95c"
ROUTES = (
    "/", "/project-launcher/", "/source-preflight/", "/demo-tour/",
    "/evidence-desk/", "/portfolio-tables/", "/paper-risk/", "/trial-evaluation/",
    "/evidence/", "/method/", "/btcx/", "/mine/", "/risk/", "/paper/",
)
SCROLL_REGIONS = {
    "/evidence/": ("Historical and corrected synthetic replay comparison", "Sharpe removed by each safeguard",
                   "Exploratory robustness comparisons", "Independent source data checks"),
    "/method/": ("Historical and corrected synthetic replay comparison",
                 "Alpha Survival Ladder safeguards", "Shapley attribution formula",
                 "Research mathematics formulas", "Look-ahead test results",
                 "Historical frozen-holdout results", "Real dataset source register",
                 "Local synthetic dataset manifest", "Threats to validity and controls",
                 "Synthetic reproducibility commands", "API contract endpoints"),
    "/btcx/": ("Historical synthetic leaderboard",),
    "/mine/": ("Precomputed mining base-case readings",),
    "/risk/": ("Fitted portfolio-risk method comparison",),
}
# An initial shell can be fully rendered before its asynchronous stored data.
# Require actual research sections so a loading state cannot hide violations.
DATA_READY_HEADINGS = {
    "/method/": ("Research question", "Dataset register"),
    "/evidence/": ("Is the data genuine?", "Robustness"),
    "/btcx/": ("Historical synthetic leaderboard",),
    "/mine/": ("Readings A–B — precomputed base case",),
    "/risk/": ("Fitted method comparison",),
    "/paper/": ("Verified synthetic result",),
}
# Named chart groups retain their readable numeric alternatives. DOM attributes
# alone do not prove that the browser exposes the name and text in its tree.
NAMED_CHART_GROUPS = {
    "/evidence/": (("Corrected paired seed confidence interval plots", "own axis includes zero"),),
    "/btcx/": (("Corrected paired seed confidence interval plots", "own axis includes zero"),
               ("Shared versus naive range comparison", "Shared exact")),
    "/method/": (("Corrected paired seed confidence interval plots", "own axis includes zero"),
                 ("Selected true breach probability contrast", "Shared probability axis")),
}
TAGS = ("wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa")


async def run(args, origin: str, axe_file: Path) -> dict:
    records = []
    if args.all_routes:
        catalog = (WEB / "src/lib/routeCatalog.ts").read_text()
        routes = tuple(dict.fromkeys(re.findall(r'\{href:"([^"]+)"', catalog)))
    else:
        routes = ROUTES[:8] if args.historical_labels else ROUTES
    assert routes[0] == "/" and len(routes) > 1
    async with async_playwright() as playwright:
        launch = {"headless": True}
        if args.chromium:
            launch["executable_path"] = args.chromium
        browser = await playwright.chromium.launch(**launch)
        try:
            for width in (390, 1440):
                context = await browser.new_context(
                    viewport={"width": width, "height": 844 if width == 390 else 960},
                    is_mobile=width == 390, has_touch=width == 390, reduced_motion="reduce",
                    service_workers="block",
                )
                async def local_only(route):
                    if urlsplit(route.request.url).netloc == urlsplit(origin).netloc:
                        await route.continue_()
                    else:
                        await route.abort()
                await context.route("**/*", local_only)
                for route_path in routes:
                    page = await context.new_page()
                    external = []
                    error_messages = []
                    page.on("request", lambda req, seen=external: seen.append(urlsplit(req.url).netloc)
                            if urlsplit(req.url).scheme in ("http", "https") and
                            urlsplit(req.url).netloc != urlsplit(origin).netloc else None)
                    page.on("pageerror", lambda exc, seen=error_messages: seen.append(str(exc)[:500]))
                    route = origin + args.base + route_path.lstrip("/")
                    response = None

                    async def scan(state, response, page=page, width=width, route_path=route_path,
                                   external=external, error_messages=error_messages):
                        result = await page.evaluate("""async (tags) => {
                          const r=await axe.run(document,{
                            runOnly:{type:'tag',values:tags},
                            resultTypes:['violations','incomplete','passes','inapplicable']
                          });
                          const slim=x=>({
                            id:x.id, impact:x.impact, helpUrl:x.helpUrl,
                            nodes:x.nodes.map(n=>({target:n.target,failureSummary:n.failureSummary}))
                          });
                          return {
                            version:r.testEngine.version,
                            violations:r.violations.map(slim),
                            incomplete:r.incomplete.map(slim),
                            passRules:r.passes.map(x=>x.id),
                            inapplicableRules:r.inapplicable.map(x=>x.id)
                          };
                        }""", list(TAGS))
                        issues = []
                        if result["version"] != AXE_VERSION or not result["passRules"]:
                            issues.append("axe-version-or-empty-execution")
                        if external:
                            issues.append("unexpected-external-request")
                        if error_messages:
                            issues.append("uncaught-page-error")
                        record = {
                            "route": route_path, "width": width, "state": state,
                            "httpStatus": response.status if response else None,
                            "issues": issues, "externalHosts": sorted(set(external)),
                            "pageErrors": list(error_messages), **result,
                        }
                        if state=="loaded" and not args.historical_labels:
                            record["dataReadyHeadings"]=list(DATA_READY_HEADINGS.get(route_path,()))
                        records.append(record)
                        print(width, route_path, state,
                              "violations", [(v["id"], len(v["nodes"])) for v in result["violations"]],
                              "incomplete", [(v["id"], len(v["nodes"])) for v in result["incomplete"]],
                              flush=True)

                    try:
                        response = await page.goto(route, wait_until="load", timeout=60000)
                        if response is None or response.status != 200:
                            raise RuntimeError("expected successful document")
                        await page.locator("#content h1").first.wait_for(state="visible", timeout=30000)
                        await page.wait_for_load_state("networkidle", timeout=30000)
                        # This comparison data loads asynchronously; wait for the actual table
                        # before scanning the home state that contains it.
                        if route_path == "/":
                            if args.historical_labels:
                                await page.locator("div.overflow-x-auto.mt-3 table").wait_for(state="visible", timeout=30000)
                            else:
                                await page.get_by_role("region", name="Scrollable full-window stored metrics, B minus A", exact=True).wait_for(state="visible", timeout=30000)
                        if not args.historical_labels:
                            for heading in DATA_READY_HEADINGS.get(route_path, ()):
                                await page.get_by_role("heading", name=heading, exact=True).wait_for(state="visible", timeout=60000)
                        named_groups = []
                        if not args.historical_labels:
                            for label,marker in NAMED_CHART_GROUPS.get(route_path, ()):
                                group = page.get_by_role("group", name=label, exact=True)
                                await group.wait_for(state="visible", timeout=60000)
                                snapshot = await group.aria_snapshot()
                                if label not in snapshot or marker not in snapshot:
                                    raise RuntimeError(f"Named chart group lacks a readable accessible alternative: {label}")
                                named_groups.append({"label":label,"textMarker":marker,
                                                     "accessibleSnapshotSha256":hashlib.sha256(snapshot.encode()).hexdigest()})
                        await page.add_script_tag(path=str(axe_file))
                        await scan("loaded", response)
                        if named_groups:
                            records[-1]["namedChartGroups"] = named_groups
                        if width == 390 and not args.historical_labels:
                            checks = []
                            for label in SCROLL_REGIONS.get(route_path, ()):
                                region = page.get_by_role("region", name=label, exact=True)
                                await region.scroll_into_view_if_needed()
                                sizes = await region.evaluate("(e) => ({client:e.clientWidth, scroll:e.scrollWidth, tabIndex:e.tabIndex})")
                                await region.focus()
                                if sizes["scroll"] <= sizes["client"] or sizes["tabIndex"] != 0:
                                    raise RuntimeError(f"{label} is not a genuinely overflowing keyboard region")
                                await region.evaluate("(e)=>{e.scrollLeft=0}")
                                await page.keyboard.press("ArrowRight")
                                await page.wait_for_function("(label) => document.activeElement.getAttribute('aria-label')===label && document.activeElement.scrollLeft>0", arg=label, timeout=5000)
                                checks.append({"label":label,**sizes,"scrollLeft":await region.evaluate("(e)=>e.scrollLeft")})
                            if checks:
                                records[-1]["keyboardScrollRegions"] = checks
                        if route_path == "/":
                            label = ("Toggle navigation" if width == 390 else "Find a tool") if args.historical_labels else ("Browse tools" if width == 390 else "Find tools")
                            await page.get_by_role("button", name=label, exact=True).click()
                            await page.locator("#mobile-navigation").wait_for(state="visible")
                            if width == 390 and not args.historical_labels:
                                await page.get_by_role("button", name="Close tools", exact=True).wait_for(state="visible")
                            await scan("directory-open", response)
                            if width == 390 and not args.historical_labels:
                                await page.get_by_role("button",name="Close tools",exact=True).click()
                                await page.locator("#mobile-navigation").wait_for(state="hidden")
                                region = page.get_by_role("region",name="Scrollable full-window stored metrics, B minus A",exact=True)
                                await region.scroll_into_view_if_needed()
                                sizes = await region.evaluate("(e) => ({client:e.clientWidth, scroll:e.scrollWidth, tabIndex:e.tabIndex})")
                                await region.focus()
                                if sizes["scroll"] <= sizes["client"] or sizes["tabIndex"] != 0:
                                    raise RuntimeError("comparison table is not a genuinely overflowing keyboard region")
                                await page.keyboard.press("ArrowRight")
                                await page.wait_for_function("document.activeElement.getAttribute('aria-label')==='Scrollable full-window stored metrics, B minus A' && document.activeElement.scrollLeft>0",timeout=5000)
                                records[-1]["keyboardTableAfterClosingDirectory"] = {**sizes,"scrollLeft":await region.evaluate("(e)=>e.scrollLeft")}
                    except Exception as exc:
                        records.append({"route":route_path,"width":width,"state":"execution-error","issues":[str(exc)[:1500]],"violations":[]})
                        print("ERROR",width,route_path,str(exc)[:500],flush=True)
                    finally:
                        await page.close()
                await context.close()
        finally:
            browser_version = browser.version
            await browser.close()
    return {"schema":1,"base":args.base,"chromium":browser_version,"axeVersion":AXE_VERSION,
            "axeSha256":AXE_SHA256,"wcagTags":list(TAGS),"historicalLabels":args.historical_labels,"allRoutes":args.all_routes,"routes":list(routes),"records":records,
            "scope":"Automated checks on rendered synthetic product states, not conformance certification."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base",default="/")
    parser.add_argument("--out",type=Path,default=WEB/"out")
    parser.add_argument("--receipt",type=Path,required=True)
    parser.add_argument("--chromium")
    parser.add_argument("--all-routes",action="store_true",help="Scan every route in the shared catalog rather than the representative CI set.")
    parser.add_argument("--historical-labels",action="store_true",help="Reproduce the d698 pre-fix control labels. Detected violations still fail.")
    args=parser.parse_args()
    if not re.fullmatch(r"/(?:[A-Za-z0-9_-]+/)*",args.base):
        parser.error("base must be an absolute slash-terminated local path")
    axe_file=WEB/"node_modules"/"axe-core"/"axe.min.js"
    if hashlib.sha256(axe_file.read_bytes()).hexdigest()!=AXE_SHA256:
        raise RuntimeError("axe-core script does not match the reviewed pinned bytes")
    Handler.base=args.base
    with tempfile.TemporaryDirectory(prefix="quantai-accessibility-qa-") as tmp:
        directory=Path(tmp)
        if args.base=="/":
            directory=args.out.resolve()
        else:
            dest=directory/args.base.strip("/")
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.symlink_to(args.out.resolve(),target_is_directory=True)
        with ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=str(directory))) as server:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            try:
                receipt=asyncio.run(run(args,f"http://127.0.0.1:{server.server_port}",axe_file))
            finally:
                server.shutdown()
    args.receipt.write_text(json.dumps(receipt,indent=2)+"\n")
    records=receipt["records"]
    failures=[r for r in records if r["issues"] or r.get("violations")]
    expected=2*(len(receipt["routes"])+1)
    scope = "full-catalog" if args.all_routes else "representative"
    print(f"{len(records)-len(failures)}/{expected} {scope} accessibility states passed ({len(records)} records)",flush=True)
    return bool(failures or len(records)!=expected)


if __name__=="__main__":
    raise SystemExit(main())
