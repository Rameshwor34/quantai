"""Actual Chromium checks of a static export. Optional QA dependency: Python Playwright.

Build with NEXT_PUBLIC_BASE_PATH=quantai/app (or empty for root). Run:
  python apps/web/tests/browser_navigation.py --base /quantai/app/ --receipt /tmp/nav.json
Only loops back to a temporary test server; no customer data or remote API.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from playwright.async_api import async_playwright

WEB = Path(__file__).resolve().parents[1]


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="/")
    parser.add_argument("--out", type=Path, default=WEB / "out")
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--chromium", help="Optional existing Chromium executable")
    parser.add_argument("--screenshots", type=Path)
    parser.add_argument("--baseline", action="store_true", help="Before the recovery/manifest work")
    parser.add_argument("--landing-only", action="store_true", help="Only verify visible home actions and delayed transitions")
    parser.add_argument("--directory-sequence", nargs="+", help="Diagnostic: verify direct headings then the specified genuine directory-click sequence, using catalog paths.")
    parser.add_argument("--directory-width", type=int, choices=(390,1440), default=1440)
    parser.add_argument("--safe-area-only", action="store_true", help="Only verify synthetic nonzero safe-area geometry and actual directory links")
    parser.add_argument("--offline-only", action="store_true", help="Only verify actual offline document and client click recovery")
    parser.add_argument("--directory-focus-repeats", type=int, default=0, help="Diagnostic: independent touch-to-keyboard focus journeys (1–40), every failure retained")
    args = parser.parse_args()
    if not 0 <= args.directory_focus_repeats <= 40:
        parser.error("directory focus repetitions must be 0–40")
    if sum((args.baseline,args.landing_only,args.safe_area_only,args.offline_only,bool(args.directory_focus_repeats),bool(args.directory_sequence)))>1:
        parser.error("choose only one targeted test mode")
    if not re.fullmatch(r"/(?:[A-Za-z0-9_-]+/)*", args.base):
        parser.error("base must be an absolute slash-terminated local path")
    return args


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send_error(self, code, message=None, explain=None):
        # Emulate a host configured to serve the exported app's 404 for missing page URLs.
        if code == 404 and urlsplit(self.path).path.endswith("/"):
            fallback = Path(self.directory) / self.base.strip("/") / "404.html"
            if fallback.is_file():
                body = fallback.read_bytes()
                self.send_response(404)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
        super().send_error(code, message, explain)


def delayed_route_handler(delayed, delay_seconds=1.2):
    """Record and delay an intercepted request using Playwright's one-argument API.

    The recording list belongs to this closure, not the callback signature:
    Playwright supplies a Request as argument two whenever a handler declares two
    positional parameters, even when the second one has a default.
    """
    async def slow_request(request_route):
        delayed.append(urlsplit(request_route.request.url).path)
        await asyncio.sleep(delay_seconds)
        await request_route.continue_()
    return slow_request


async def run(args, origin):
    base = args.base
    routes = list(dict.fromkeys(re.findall(r'\{href:"([^"]+)"', (WEB / "src/lib/routeCatalog.ts").read_text())))
    assert routes[0] == "/" and len(routes) > 1
    records = []
    headings = {}
    lock = asyncio.Lock()

    async def add(record, issues):
        record["issues"] = issues
        async with lock:
            records.append(record)
            if issues:
                print("FAIL", record, flush=True)
            if len(records) % 10 == 0:
                print("checked", len(records), flush=True)

    async def worker(browser, width, subset, click=False):
        context = await browser.new_context(viewport={"width": width, "height": 844 if width < 500 else 960},
                                            is_mobile=width < 500, has_touch=width < 500, reduced_motion="reduce")
        page = None
        errors, failed, error_paths = [], [], []

        def track_error(error):
            errors.append(str(error)[:300])
            error_paths.append(urlsplit(page.url).path)

        def track_response(response):
            if response.status >= 400 and response.url.startswith(origin):
                failed.append([response.status, urlsplit(response.url).path])

        for route in subset:
            # Direct-document cases use independent tabs; click sequences intentionally reuse
            # the same tab. Do not attribute late errors from a previous tab to the next URL.
            if page is None or not click:
                if page is not None:
                    await page.close()
                page = await context.new_page()
                page.on("pageerror", track_error)
                page.on("response", track_response)
            errors.clear()
            failed.clear()
            error_paths.clear()
            target = origin + base + route.lstrip("/")
            record = {"route": route, "width": width, "mode": "directory-click" if click else "direct"}
            issues = []
            try:
                if click:
                    if not page.url.startswith(origin + base) or page.url.rstrip("/") == target.rstrip("/"):
                        await page.goto(origin + base, wait_until="networkidle")
                    layout_before = await page.locator("#content").evaluate("el => el.getBoundingClientRect().top + scrollY")
                    button = page.get_by_role("button", name=("Toggle navigation" if width < 1024 else "Find a tool") if args.baseline else ("Browse tools" if width < 1024 else "Find tools"), exact=True)
                    await button.click()
                    await page.locator("#mobile-navigation").wait_for(state="visible")
                    layout_after = await page.locator("#content").evaluate("el => el.getBoundingClientRect().top + scrollY")
                    record["menuLayoutShiftPx"] = abs(layout_after-layout_before)
                    if not args.baseline and record["menuLayoutShiftPx"] > 2:
                        issues.append("directory-reflowed-page")
                    if args.screenshots and route == subset[0]:
                        args.screenshots.mkdir(parents=True,exist_ok=True)
                        await page.screenshot(path=str(args.screenshots / f"directory-{width}.png"))
                    link = page.locator(f'a[data-directory-link="true"][href="{base + route.lstrip("/")}"]')
                    # The scrollable directory is deliberately located and scrolled before the
                    # genuine mouse click (equivalent to browsing the list, not force-clicking).
                    await link.scroll_into_view_if_needed(timeout=10000)
                    await link.click()
                    await page.wait_for_url(target, timeout=20000)
                    expected = headings[(width, route)]
                    await page.get_by_role("heading", name=expected, exact=True).first.wait_for(state="visible", timeout=20000)
                else:
                    response = await page.goto(target, wait_until="load", timeout=30000)
                    record["status"] = response.status if response else None
                    if record["status"] != 200:
                        issues.append("non-200-document")
                await page.locator("#content h1").first.wait_for(state="visible", timeout=15000)
                await page.wait_for_load_state("networkidle", timeout=15000)
                await page.wait_for_timeout(200)
                info = await page.evaluate("""() => ({
                    heading: document.querySelector('#content h1')?.innerText.trim(),
                    textLength: (document.querySelector('#content')?.innerText || '').trim().length,
                    viewport: innerWidth, scrollWidth: document.documentElement.scrollWidth,
                    background: getComputedStyle(document.body).backgroundColor,
                    recovery: !!document.querySelector('[data-route-state]') ||
                        (document.querySelector('#content')?.innerText || '').includes('Research interface unavailable'),
                    errors: [...document.querySelectorAll('#content [role=alert]')].map(x => x.innerText.slice(0,160)),
                    activePath: location.pathname,
                    localWorkspaceHeight: document.querySelector('aside[aria-label="Private local workspace controls"]')?.getBoundingClientRect().height ?? null
                })""")
                record.update(info)
                if not click:
                    headings[(width, route)] = info["heading"]
                if info["activePath"] != base + route.lstrip("/"):
                    issues.append("wrong-destination")
                if not info["heading"] or info["textLength"] < 120 or info["recovery"]:
                    issues.append("empty-or-recovery-view")
                if info["scrollWidth"] > width + 2 or info["viewport"] > width + 2:
                    issues.append("horizontal-overflow")
                if not args.baseline and width<=390 and info["localWorkspaceHeight"] is not None and info["localWorkspaceHeight"] > 250:
                    issues.append("local-workspace-notice-monopolizes-narrow-viewport")
                if info["background"] in ("rgba(0, 0, 0, 0)", "rgb(255, 255, 255)"):
                    issues.append("theme-not-applied")
                if errors:
                    issues.append("uncaught-js-error")
                if failed:
                    issues.append("failed-local-request")
                # With valid public fixtures, an unexpected actual load error is a failure. Other
                # alert roles may be deliberate negative controls; retain them in the receipt.
                if any("Could not load this data" in msg for msg in info["errors"]):
                    issues.append("data-load-error")
                if args.screenshots and not click and route in ("/", "/validate/", "/risk/"):
                    args.screenshots.mkdir(parents=True, exist_ok=True)
                    await page.screenshot(path=str(args.screenshots / f"{route.strip('/') or 'home'}-{width}.png"))
            except Exception as error:
                issues.append(f"browser-exception: {str(error)[:1500]}")
            record.update(jsErrors=errors.copy(), jsErrorPaths=error_paths.copy(), failedRequests=failed.copy())
            if click and issues:
                # A failed scroll/click may leave the drawer open: do not let the next
                # route's toggle act on that stale state. Retain the failed check;
                # independently restart the following click case, not retry this one.
                record["reset_after_failed_click"]=True
                try:
                    record["failure_directory_state"]=await page.evaluate("""() => {
                      const d=document.querySelector('#mobile-navigation');
                      return {path:location.pathname,hidden:d?.hidden,scrollTop:d?.scrollTop,
                        activeId:document.activeElement?.id,activeTag:document.activeElement?.tagName};
                    }""")
                except Exception as diagnostic_error:
                    record["failure_directory_state_error"]=str(diagnostic_error)[:500]
                await page.close()
                page=None
            await add(record, issues)
        await context.close()

    async def landing_actions(browser):
        actions = [
            ("Start guided rehearsal", "/demo-tour/", "Guided Rehearsal"),
            ("Validate local files", "/project-launcher/", "Project Launcher"),
            ("Review source preflight", "/source-preflight/", "Source Preflight Review"),
        ]
        for width in (390, 1440):
            context = await browser.new_context(viewport={"width":width,"height":844}, is_mobile=width == 390,
                                                has_touch=width == 390, reduced_motion="reduce")
            page = await context.new_page()
            for name, route, heading in actions:
                issues = []
                delayed = []
                probe = []
                try:
                    await page.goto(origin + base, wait_until="networkidle")
                    if route == "/source-preflight/":
                        slow_request = delayed_route_handler(delayed)
                        def matcher(url):
                            return urlsplit(url).path.startswith(base + "source-preflight") and urlsplit(url).path.endswith(".txt")
                        await page.route(matcher, slow_request)
                    link = page.get_by_role("link", name=name, exact=True).first
                    click_task = asyncio.create_task(link.click())
                    # Keep a sample of what is displayed during a deliberately slow transition.
                    for _ in range(3):
                        await asyncio.sleep(.25)
                        probe.append(await page.evaluate("""() => ({text:(document.querySelector('#content')?.innerText||'').trim().length,
                            state:document.querySelector('[data-route-state]')?.getAttribute('data-route-state')||'content'})"""))
                    await click_task
                    await page.wait_for_url(origin + base + route.lstrip("/"))
                    await page.get_by_role("heading",name=heading,exact=True).first.wait_for(state="visible")
                    await page.wait_for_load_state("networkidle")
                    if any(p["text"] < 20 for p in probe):
                        issues.append("empty-transition")
                    if route == "/source-preflight/":
                        await page.unroute(matcher)
                        if not delayed:
                            issues.append("delay-was-not-exercised")
                    response = await page.reload(wait_until="networkidle")
                    await page.get_by_role("heading",name=heading,exact=True).first.wait_for(state="visible")
                    if not response or response.status != 200:
                        issues.append("reload-failed")
                    if await page.evaluate("document.documentElement.scrollWidth") > width + 2:
                        issues.append("reload-overflow")
                except Exception as error:
                    issues.append(f"landing-exception: {str(error)[:300]}")
                await add({"mode":"home-action-and-reload", "route":route,"width":width,
                           "transitionSamples":probe,"delayedRequests":delayed},issues)
            await context.close()

    async def mobile_directory_focus(browser):
        context = await browser.new_context(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
        page = await context.new_page()
        record = {"mode":"touch-keyboard-directory-focus","width":390}
        issues = []
        await page.add_init_script("""(() => {
          window.__qaDirectoryEvents=[];
          for (const type of ['pointerdown','pointerup','click','focusin','focusout','keydown','keyup']) {
            document.addEventListener(type,event=>{
              const e=event.target;
              if (!(e instanceof Element)) return;
              const trigger=e.closest('[data-directory-trigger]');
              const search=e.id==='tool-search';
              if (!trigger && !search && event.key!==' ' && event.key!=='Escape') return;
              const a=trigger||e;
              window.__qaDirectoryEvents.push({type,key:event.key||null,detail:event.detail??null,
                pointerType:event.pointerType||null,target:a.id||a.getAttribute('data-directory-trigger')||a.tagName,
                expanded:document.querySelector('[data-directory-trigger="mobile"]')?.getAttribute('aria-expanded'),
                hidden:document.querySelector('#mobile-navigation')?.hidden});
              if(window.__qaDirectoryEvents.length>40) window.__qaDirectoryEvents.shift();
            },true);
          }
        })()""")
        try:
            await page.goto(origin + base,wait_until="networkidle")
            assert await page.evaluate("Array.isArray(window.__qaDirectoryEvents)"), "event trace not installed"
            trigger = page.locator('button[data-directory-trigger="mobile"]')
            await page.get_by_role("button",name="Browse tools",exact=True).wait_for(state="visible")
            before = await page.locator("#content").evaluate("el => el.getBoundingClientRect().top + scrollY")
            await trigger.tap()
            await page.locator("#mobile-navigation").wait_for(state="visible")
            await page.get_by_role("button",name="Close tools",exact=True).wait_for(state="visible")
            await page.wait_for_timeout(150)
            after = await page.locator("#content").evaluate("el => el.getBoundingClientRect().top + scrollY")
            if abs(after-before)>2:
                issues.append("touch-directory-reflowed-page")
            if await page.locator("#tool-search").evaluate("element => element === document.activeElement"):
                issues.append("touch-open-focused-search")
            await page.locator("#mobile-navigation").evaluate("element => element.scrollTop = element.scrollHeight")
            await trigger.tap()
            await page.get_by_role("button",name="Browse tools",exact=True).wait_for(state="visible")
            await page.locator("#mobile-navigation").wait_for(state="hidden")
            await page.wait_for_function("""() => document.querySelector('[data-directory-trigger="mobile"]')?.getAttribute('aria-expanded')==='false'""")
            touch_events = await page.evaluate("window.__qaDirectoryEvents.slice()")
            record["touch_events"] = touch_events
            if sum(e["type"]=="pointerdown" and e["pointerType"]=="touch" and e["target"]=="mobile"
                   for e in touch_events) != 2:
                issues.append("touch-trace-missing-two-trigger-presses")
            # Focus the actual browser page as a physical keyboard would; keep
            # both document and trigger readiness observable, never synthesize click.
            await page.bring_to_front()
            await page.evaluate("window.__qaDirectoryEvents.length=0")
            await trigger.focus()
            await page.wait_for_function("""() => document.hasFocus()&&document.activeElement===document.querySelector('[data-directory-trigger="mobile"]')""")
            record["keyboard_ready"]=True
            await page.keyboard.press("Space")
            await page.locator("#tool-search").wait_for(state="visible")
            await page.wait_for_function("document.activeElement === document.getElementById('tool-search')")
            record["keyboard_opened"]=True
            keyboard_events = await page.evaluate("window.__qaDirectoryEvents.slice()")
            record["keyboard_events"] = keyboard_events
            if not all(any(e["type"]==typ and e["key"]==" " and e["target"]=="mobile" for e in keyboard_events)
                       for typ in ("keydown", "keyup")):
                issues.append("space-key-event-trace-missing")
            if not any(e["type"]=="click" and e["detail"]==0 and e["target"]=="mobile" for e in keyboard_events):
                issues.append("keyboard-native-click-trace-missing")
            if await page.locator("#mobile-navigation").evaluate("element => element.scrollTop") != 0:
                issues.append("directory-did-not-reset-scroll")
            await page.keyboard.press("Escape")
            await page.locator("#mobile-navigation").wait_for(state="hidden")
            if not await trigger.evaluate("element => element === document.activeElement"):
                issues.append("escape-did-not-return-focus")
        except Exception as error:
            issues.append(f"directory-focus-exception: {str(error)[:1500]}")
        if issues:
            try:
                record["directory_failure_snapshot"]=await page.evaluate("""() => {
                  const t=document.querySelector('[data-directory-trigger="mobile"]');
                  const d=document.querySelector('#mobile-navigation');
                  return {activeId:document.activeElement?.id,activeTag:document.activeElement?.tagName,
                    expanded:t?.getAttribute('aria-expanded'),hidden:d?.hidden,
                    directoryScroll:d?.scrollTop,viewport:{width:innerWidth,height:innerHeight},
                    scrollY,documentFocused:document.hasFocus(),traceInstalled:Array.isArray(window.__qaDirectoryEvents),
                    events:window.__qaDirectoryEvents||[]};
                }""")
            except Exception as error:
                record["directory_failure_snapshot_error"]=str(error)[:500]
        await add(record,issues)
        await context.close()

    async def safe_area_geometry(browser):
        # A desktop Chromium viewport has zero OS cutout insets. Deliberately inject
        # known values into the same CSS variables to test layout mechanics, not to
        # claim real iOS/Android inset measurement. Native screenshots remain separate.
        for width,height,top,right,bottom,left in ((390,844,62,0,34,0),(844,390,0,44,21,44)):
            context=await browser.new_context(viewport={"width":width,"height":height},is_mobile=True,has_touch=True,reduced_motion="reduce")
            page=await context.new_page()
            record={"mode":"synthetic-safe-area-geometry","width":width,"height":height,"insets":{"top":top,"right":right,"bottom":bottom,"left":left}}
            issues=[]
            try:
                await page.goto(origin+base,wait_until="networkidle")
                meta=await page.locator('meta[name="viewport"]').get_attribute("content")
                if "viewport-fit=cover" not in (meta or ""):
                    issues.append("missing-viewport-fit-cover")
                await page.add_style_tag(content=f":root {{ --qa-safe-top:{top}px; --qa-safe-right:{right}px; --qa-safe-bottom:{bottom}px; --qa-safe-left:{left}px; }}")
                for _ in range(40):
                    measure=await page.evaluate("""() => ({measured:(parseFloat(document.documentElement.style.getPropertyValue('--qa-header-content-height'))||0)+(parseFloat(getComputedStyle(document.querySelector('.qa-site-header')).paddingTop)||0),actual:document.querySelector('.qa-site-header').getBoundingClientRect().height})""")
                    if abs(measure["measured"]-measure["actual"])<1:
                        break
                    await asyncio.sleep(.5)
                record["header_measurement"]=measure
                if abs(measure["measured"]-measure["actual"])>=1:
                    issues.append("header-measurement-not-reconciled")
                trigger=page.get_by_role("button",name="Browse tools",exact=True)
                brand=page.locator('header a:not([data-directory-link])[href="'+base+'"]')
                controls=[await trigger.bounding_box(),await brand.bounding_box()]
                record["header_controls"]=controls
                if any(not b or b["y"]<top or b["x"]<left or b["x"]+b["width"]>width-right+1 for b in controls):
                    issues.append("header-control-under-inset")
                before=await page.locator("#content").evaluate("el => el.getBoundingClientRect().top + scrollY")
                await trigger.tap()
                menu=page.locator("#mobile-navigation")
                await menu.wait_for(state="visible")
                box=await menu.bounding_box()
                record["directory"]=box
                if not box or box["y"]<top or box["y"]+box["height"]>height-bottom+2 or box["x"]<left-1 or box["x"]+box["width"]>width-right+1:
                    issues.append("directory-outside-safe-viewport")
                after=await page.locator("#content").evaluate("el => el.getBoundingClientRect().top + scrollY")
                if abs(after-before)>2:
                    issues.append("safe-area-directory-reflow")
                if await page.evaluate("document.documentElement.scrollWidth")>width+2:
                    issues.append("safe-area-horizontal-overflow")
                if args.screenshots:
                    args.screenshots.mkdir(parents=True,exist_ok=True)
                    await page.screenshot(path=str(args.screenshots/f"safe-area-menu-{width}.png"))
                link=page.locator(f'a[data-directory-link="true"][href="{base}project-launcher/"]')
                await link.scroll_into_view_if_needed(timeout=10000)
                await link.tap()
                await page.wait_for_url(origin+base+"project-launcher/")
                await page.get_by_role("heading",name="Project Launcher",exact=True).wait_for(state="visible")
                if await page.locator('[data-route-state]').count():
                    issues.append("safe-area-link-recovery")
                await page.goto(origin+base,wait_until="networkidle")
                await page.add_style_tag(content=f":root {{ --qa-safe-top:{top}px; --qa-safe-right:{right}px; --qa-safe-bottom:{bottom}px; --qa-safe-left:{left}px; }}")
                await page.locator("footer").scroll_into_view_if_needed(timeout=20000)
                for _ in range(20):
                    scroll=await page.evaluate("""() => {window.scrollTo({top:document.scrollingElement.scrollHeight,behavior:'instant'});return {y:scrollY,max:document.scrollingElement.scrollHeight-innerHeight};}""")
                    if abs(scroll["max"]-scroll["y"])<3:
                        break
                    await asyncio.sleep(.3)
                record["footer_scroll"]=scroll
                if abs(scroll["max"]-scroll["y"])>=3:
                    issues.append("did-not-reach-document-bottom")
                footer=await page.locator("footer").bounding_box()
                record["footer"]=footer
                if not footer or footer["y"]+footer["height"]>height-bottom+2:
                    issues.append("footer-under-bottom-inset")
            except Exception as error:
                issues.append(f"safe-area-exception: {str(error)[:1000]}")
            await add(record,issues)
            await context.close()

    async with async_playwright() as playwright:
        launch = {"headless": True, "args": ["--disable-dev-shm-usage", "--enable-unsafe-swiftshader"]}
        if args.chromium:
            launch["executable_path"] = args.chromium
        browser = await playwright.chromium.launch(**launch)
        print(f"Browser {browser.version}; {len(routes)} catalog routes; base {base}", flush=True)
        if args.directory_sequence:
            subset=args.directory_sequence
            if any(route not in routes for route in subset):
                raise ValueError("directory sequence requires exact catalog route paths")
            width=args.directory_width
            await worker(browser,width,subset)
            if all((width,route) in headings for route in subset):
                await worker(browser,width,subset,True)
            else:
                await add({"mode":"directory-click"},["direct-heading-baseline-incomplete"])
            version=browser.version
            await browser.close()
            return {"schema":1,"base":base,"chromium":version,"records":records}
        if args.directory_focus_repeats:
            for _ in range(args.directory_focus_repeats):
                await mobile_directory_focus(browser)
            version=browser.version
            await browser.close()
            return {"schema":1,"base":base,"chromium":version,"records":records}
        if args.safe_area_only:
            await safe_area_geometry(browser)
            version=browser.version
            await browser.close()
            return {"schema":1,"base":base,"chromium":version,"records":records}
        if args.landing_only:
            await landing_actions(browser)
            await mobile_directory_focus(browser)
            version = browser.version
            await browser.close()
            return {"schema":1,"base":base,"chromium":version,"records":records}
        if not args.offline_only:
            await asyncio.gather(*(worker(browser, width, routes[i::2]) for width in (390, 1440) for i in range(2)))
            # A 320 CSS-pixel phone viewport exposes reflow failures hidden at 390.
            # Keep it a separate bounded batch rather than increasing worker concurrency.
            if not args.baseline:
                await asyncio.gather(*(worker(browser, 320, routes[i::2]) for i in range(2)))
            if all((width, route) in headings for width in (390, 1440) for route in routes):
                await asyncio.gather(worker(browser, 1440, routes[1::2], True), worker(browser, 390, routes[2::2], True))
            else:
                await add({"mode": "directory-click"}, ["direct-heading-baseline-incomplete"])
        if not args.baseline:
            # Isolated scenarios retain failure receipts instead of aborting the entire matrix.
            async def scenario(name, check):
                page = await browser.new_page(viewport={"width":390,"height":844}, is_mobile=True, has_touch=True)
                record = {"mode":name}
                issues = []
                try:
                    await check(page,record,issues)
                except Exception as error:
                    issues.append(f"scenario-exception: {str(error)[:1500]}")
                finally:
                    await page.close()
                await add(record,issues)

            async def recover_unknown(page,record,issues):
                # Host fallback is intentionally a 404, not a spurious successful research page.
                response = await page.goto(origin + base + "unknown-test-route/", wait_until="networkidle")
                record["status"] = response.status if response else None
                await page.get_by_role("heading", name="This research tool wasn't found").wait_for()
                recovery = page.get_by_role("link", name="Return to Backtest Lab")
                if await recovery.get_attribute("href") != base or record["status"] != 404:
                    issues.append("404-recovery-failed")
                if args.screenshots:
                    await page.screenshot(path=str(args.screenshots / "recovery-390.png"))
                await recovery.click()
                await page.wait_for_url(origin + base)
                await page.get_by_role("heading", name=headings[(390,"/")], exact=True).wait_for()

            async def verify_manifest(page,record,issues):
                await page.goto(origin + base,wait_until="networkidle")
                manifest_href = await page.locator('link[rel="manifest"]').get_attribute("href")
                response = await page.request.get(origin + manifest_href)
                manifest = await response.json()
                valid = response.status == 200 and all(manifest.get(k) == base for k in ("id","scope","start_url"))
                icons = manifest.get("icons", [])
                for icon in icons:
                    resource = await page.request.get(origin + icon["src"])
                    body = await resource.body()
                    n = int(icon["sizes"].split("x")[0])
                    valid = valid and resource.ok and body.startswith(b"\x89PNG\r\n\x1a\n") and int.from_bytes(body[16:20],"big") == n and int.from_bytes(body[20:24],"big") == n and icon["src"].startswith(base)
                record.update(href=manifest_href,icons=len(icons))
                if not valid or len(icons) != 3 or manifest["display"] != "standalone":
                    issues.append("manifest-invalid")

            async def verify_offline_recovery(page,record,issues):
                await page.goto(origin + base,wait_until="networkidle")
                await page.wait_for_function("navigator.serviceWorker.controller && navigator.serviceWorker.controller.scriptURL.endsWith('quantai-offline-worker.js')",timeout=20000)
                policy=await page.evaluate("""async () => ({
                  scope:(await navigator.serviceWorker.ready).scope,
                  script:navigator.serviceWorker.controller.scriptURL,
                  cacheNames:await caches.keys()
                })""")
                record["worker"]=policy
                if policy["scope"]!=origin+base or policy["script"]!=origin+base+"quantai-offline-worker.js" or policy["cacheNames"]:
                    issues.append("worker-scope-or-storage-invalid")
                target=origin+base+"project-launcher/"
                await page.context.set_offline(True)
                try:
                    response=await page.goto(target,wait_until="domcontentloaded",timeout=25000)
                    record["offline_status"]=response.status if response else None
                    await page.get_by_role("heading",name="Connection unavailable",exact=True).wait_for(state="visible")
                    retry=page.get_by_role("button",name="Retry this page",exact=True)
                    home=page.get_by_role("link",name="Return to research home",exact=True)
                    if record["offline_status"]!=503 or await home.get_attribute("href")!=base or not await retry.is_visible():
                        issues.append("offline-recovery-document-invalid")
                    if await page.locator("script,iframe").count() or await page.locator("[data-route-state]").count():
                        issues.append("unexpected-offline-app-or-script")
                    if await page.evaluate("document.documentElement.scrollWidth>innerWidth+2"):
                        issues.append("offline-recovery-overflow")
                    if await page.evaluate("caches.keys()"):
                        issues.append("offline-worker-cached-content")
                    if args.screenshots:
                        await page.screenshot(path=str(args.screenshots / "offline-recovery-390.png"))
                finally:
                    await page.context.set_offline(False)
                async with page.expect_navigation(wait_until="networkidle",timeout=25000) as navigation:
                    await page.get_by_role("button",name="Retry this page",exact=True).click()
                recovered=await navigation.value
                record["retry_status"]=recovered.status if recovered else None
                await page.get_by_role("heading",name="Project Launcher",exact=True).wait_for(state="visible")
                if record["retry_status"]!=200 or await page.evaluate("caches.keys()"):
                    issues.append("offline-retry-failed-or-cached")
                unknown=await page.goto(origin+base+"unknown-test-route/",wait_until="networkidle")
                record["online_unknown_status"]=unknown.status if unknown else None
                await page.get_by_role("heading",name="This research tool wasn't found").wait_for(state="visible")
                if record["online_unknown_status"]!=404:
                    issues.append("worker-masked-online-404")

            async def verify_offline_click(page,record,issues):
                # A direct document test is not proof a normal client route link
                # handles a network loss. Exercise a genuine, not forced, home click.
                await page.goto(origin+base,wait_until="networkidle")
                await page.wait_for_function("navigator.serviceWorker.controller && navigator.serviceWorker.controller.scriptURL.endsWith('quantai-offline-worker.js')",timeout=20000)
                target=origin+base+"project-launcher/"
                main_responses=[]
                def inspect(response):
                    if response.url==target and response.request.is_navigation_request() and response.request.frame==page.main_frame:
                        main_responses.append(response.status)
                page.on("response",inspect)
                link=page.get_by_role("link",name="Validate local files",exact=True).first
                if await link.get_attribute("href")!=base+"project-launcher/":
                    issues.append("offline-click-destination-invalid")
                await page.context.set_offline(True)
                try:
                    await page.wait_for_function("navigator.onLine === false",timeout=10000)
                    await link.click()
                    await page.wait_for_url(target,timeout=25000)
                    await page.get_by_role("heading",name="Connection unavailable",exact=True).wait_for(state="visible",timeout=25000)
                    retry=page.get_by_role("button",name="Retry this page",exact=True)
                    home=page.get_by_role("link",name="Return to research home",exact=True)
                    if not await retry.is_visible() or await home.get_attribute("href")!=base:
                        issues.append("offline-click-recovery-controls")
                    if await page.locator("script,iframe,[data-route-state]").count():
                        issues.append("offline-click-unexpected-app-or-script")
                    if await page.evaluate("document.documentElement.scrollWidth>innerWidth+2"):
                        issues.append("offline-click-overflow")
                    if await page.evaluate("caches.keys()"):
                        issues.append("offline-click-worker-cached-content")
                    if args.screenshots:
                        await page.screenshot(path=str(args.screenshots/"offline-click-recovery-390.png"))
                finally:
                    record["offline_main_document_responses"]=main_responses.copy()
                    record["offline_final_path"]=urlsplit(page.url).path
                    await page.context.set_offline(False)
                if main_responses!=[503]:
                    issues.append("offline-click-not-exact-503-document")
                async with page.expect_navigation(wait_until="networkidle",timeout=25000) as navigation:
                    await page.get_by_role("button",name="Retry this page",exact=True).click()
                recovered=await navigation.value
                record["retry_status"]=recovered.status if recovered else None
                await page.get_by_role("heading",name="Project Launcher",exact=True).wait_for(state="visible")
                if record["retry_status"]!=200 or await page.evaluate("caches.keys()"):
                    issues.append("offline-click-retry-failed-or-cached")

            async def verify_router_payload_document(page,record,issues):
                await page.goto(origin+base,wait_until="networkidle")
                await page.wait_for_function("navigator.serviceWorker.controller && navigator.serviceWorker.controller.scriptURL.endsWith('quantai-offline-worker.js')",timeout=20000)
                target=origin+base+"project-launcher/"
                payload=target+"index.txt?_rsc=synthetic-test"
                # If a framework fallback attempts to open an internal RSC
                # payload in the address bar, it must never expose that payload.
                online=await page.goto(payload,wait_until="networkidle")
                record["online_status"]=online.status if online else None
                record["online_path"]=urlsplit(page.url).path
                await page.get_by_role("heading",name="Project Launcher",exact=True).wait_for(state="visible")
                if online is None or online.status!=200 or page.url!=target:
                    issues.append("router-payload-online-not-canonical")
                await page.context.set_offline(True)
                try:
                    offline=await page.goto(payload,wait_until="domcontentloaded",timeout=25000)
                    record["offline_status"]=offline.status if offline else None
                    record["offline_path"]=urlsplit(page.url).path
                    await page.get_by_role("heading",name="Connection unavailable",exact=True).wait_for(state="visible")
                    if offline is None or offline.status!=503 or page.url!=target:
                        issues.append("router-payload-offline-not-canonical")
                finally:
                    await page.context.set_offline(False)
                async with page.expect_navigation(wait_until="networkidle",timeout=25000) as recovered:
                    await page.get_by_role("button",name="Retry this page",exact=True).click()
                response=await recovered.value
                record["retry_status"]=response.status if response else None
                await page.get_by_role("heading",name="Project Launcher",exact=True).wait_for(state="visible")
                if response is None or response.status!=200 or page.url!=target:
                    issues.append("router-payload-retry-not-real-route")

            async def retry_data(page,record,issues):
                blocked = []
                async def unavailable(route):
                    blocked.append(urlsplit(route.request.url).path)
                    await route.fulfill(status=503,body="unavailable")
                await page.route("**/data/index.json", unavailable)
                await page.goto(origin + base,wait_until="load")
                await page.get_by_text("Could not load this data",exact=True).first.wait_for(timeout=20000)
                await page.unroute("**/data/index.json")
                await page.get_by_role("button",name="Retry",exact=True).first.click()
                await page.get_by_text("Could not load this data",exact=True).first.wait_for(state="hidden",timeout=20000)
                record["blockedRequests"] = blocked
                if not blocked:
                    issues.append("data-failure-not-exercised")

            if not args.offline_only:
                await scenario("unknown-route-recovery",recover_unknown)
                await scenario("manifest",verify_manifest)
            await scenario("web-offline-document-recovery",verify_offline_recovery)
            await scenario("web-offline-client-click-recovery",verify_offline_click)
            await scenario("web-router-payload-document-recovery",verify_router_payload_document)
            if not args.offline_only:
                await scenario("data-failure-retry",retry_data)
        if not args.baseline and not args.offline_only:
            await landing_actions(browser)
            await mobile_directory_focus(browser)
            await safe_area_geometry(browser)
        version = browser.version
        await browser.close()
        return {"schema":1,"base":base,"chromium":version,"records":records}


def main():
    args = arguments()
    Handler.base = args.base
    with tempfile.TemporaryDirectory(prefix="quantai-browser-qa-") as tmp:
        directory = Path(tmp)
        if args.base == "/":
            directory = args.out.resolve()
        else:
            dest = directory / args.base.strip("/")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.symlink_to(args.out.resolve(), target_is_directory=True)
        with ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler,directory=str(directory))) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                receipt = asyncio.run(run(args, f"http://127.0.0.1:{server.server_port}"))
            finally:
                server.shutdown()
    args.receipt.write_text(json.dumps(receipt,indent=2)+"\n")
    failures = [r for r in receipt["records"] if r["issues"]]
    print(f"{len(receipt['records']) - len(failures)}/{len(receipt['records'])} checks passed", flush=True)
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
