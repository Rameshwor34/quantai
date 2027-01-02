"""Actual click/touch, import and as-of replay QA of the static market terminal."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
import tempfile
import threading
import traceback
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

from browser_navigation import WEB, Handler
from playwright.async_api import async_playwright

VIEWPORTS = ((320, 568), (390, 844), (1440, 960))
FIXTURE = {
    "schema": "quantai.market-tape.v1", "session": "browser-test",
    "declaredMaxAgeSeconds": 10,
    "instruments": [{"id": "PRIVATE-TEST", "market": "us_equity", "display": "Test capture",
                     "venue": "TEST", "source": "LOCAL-TEST", "kind": "trade", "unit": "USD",
                     "decimals": 2, "firstSequence": 1}],
    "events": [{"instrument": "PRIVATE-TEST", "sequence": 1, "eventUtc": "2026-01-01T12:00:00Z",
                "receivedUtc": "2026-01-01T12:00:01Z", "priceTicks": "12345"}],
}


def load_fictional_archive_fixture(path):
    if path is None:
        return None
    assert path.stat().st_size <= 4 * 1024 * 1024
    records = json.loads(path.read_bytes())
    assert len(records) == 4
    record = records[0]
    assert record["original"]["session"] == "generated-replay"
    candidate = next(c for c in record["cases"] if c["clock"] == "capture_only" and
                     c["receipt"]["admitted_batches"] == 2 and c["receipt"]["events"] == 30)
    raw = candidate["raw"].encode("ascii")
    assert len(raw) <= 384 * 1024 and hashlib.sha256(raw).hexdigest() == candidate["receipt"]["export_sha256"]
    return raw


async def run(args, origin):
    checks = []
    archived = load_fictional_archive_fixture(args.archive_fixture)
    async with async_playwright() as pw:
        options = {"headless": True, "args": ["--disable-dev-shm-usage"]}
        if args.chromium:
            options["executable_path"] = args.chromium
        browser = await pw.chromium.launch(**options)
        for width, height in VIEWPORTS:
            ctx = await browser.new_context(viewport={"width": width, "height": height},
                                            is_mobile=width < 500, has_touch=width < 500,
                                            reduced_motion="reduce")
            page = await ctx.new_page()
            errors, external, writes = [], [], []
            page.on("pageerror", lambda e, errors=errors: errors.append(str(e)[:300]))
            page.on("request", lambda r, external=external: external.append(r.url) if not r.url.startswith(origin) and
                    not r.url.startswith(("data:", "blob:")) else None)
            page.on("request", lambda r, writes=writes: writes.append(r.method) if r.method not in ("GET", "HEAD") else None)
            record = {"width": width, "height": height, "passed": False}
            try:
                response = await page.goto(origin + args.base, wait_until="networkidle")
                assert response and response.status == 200
                await page.get_by_role("link", name="Explore Market Terminal", exact=True).click()
                await page.wait_for_url(origin + args.base + "market-terminal/")
                await page.get_by_role("heading", name="Market Terminal", exact=True).wait_for()
                await page.get_by_text("No tape loaded.", exact=False).wait_for()
                action = page.get_by_role("button", name="Load generated tape", exact=True)
                record["entryGeometry"] = await action.evaluate("""el => {
                    const r=el.getBoundingClientRect(),hit=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);
                    return {top:r.top,bottom:r.bottom,viewport:innerHeight,scrollY:scrollY,hit:!!hit&&(hit===el||el.contains(hit))};
                }""")
                # Reload the exact route to check the direct initial layout independently
                # of retained document scroll from the home-link click.
                direct_response = await page.goto(origin + args.base + "market-terminal/?direct=1", wait_until="networkidle")
                assert direct_response and direct_response.status == 200
                action = page.get_by_role("button", name="Load generated tape", exact=True)
                direct = await action.evaluate("""el => {
                    const r=el.getBoundingClientRect(), a=document.querySelector('aside[aria-label="Private local workspace controls"]');
                    const hit=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);
                    return {top:r.top,bottom:r.bottom,height:r.height,viewport:innerHeight,scrollY:scrollY,hit:!!hit&&(hit===el||el.contains(hit)),workspaceHeight:a.getBoundingClientRect().height};
                }""")
                record["directEntryGeometry"] = direct
                assert direct["workspaceHeight"] < 250, "workspace notice monopolizes narrow screen"
                assert direct["bottom"] <= direct["viewport"] and direct["hit"] and direct["scrollY"] <= 2, direct
                assert direct["height"] >= 44, "primary touch target is too small"
                if width == 320:
                    # A separate adversarial layout state, not a substitute for the real
                    # direct-entry check above. The failed hosted Chromium 151 run had
                    # a 198px workspace notice; add 16px of further headroom.
                    stress = await page.add_style_tag(content='aside[aria-label="Private local workspace controls"]{min-height:214px}')
                    stressed = await action.evaluate("""el => {
                        const r=el.getBoundingClientRect(),hit=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);
                        return {top:r.top,bottom:r.bottom,viewport:innerHeight,scrollY:scrollY,hit:!!hit&&(hit===el||el.contains(hit))};
                    }""")
                    record["expandedNoticeEntryGeometry"] = stressed
                    assert stressed["bottom"] <= stressed["viewport"] and stressed["hit"] and stressed["scrollY"] <= 2, stressed
                    await stress.evaluate("el=>el.remove()")
                await action.click()
                await page.get_by_text("Fictional generated prices", exact=True).wait_for()
                btc = page.get_by_role("button", name=re.compile("Bitcoin-style demo"))
                assert "91000.00 USD" in await btc.inner_text()
                for _ in range(7):
                    await page.get_by_role("button", name="Next receipt", exact=True).click()
                assert "91090.00 USD" in await btc.inner_text()
                bars = page.get_by_role("region", name="Observed interval chart", exact=True)
                assert await bars.get_by_role("status").inner_text() == "8 accepted observations in window · 3 observed intervals · 21 unobserved intervals."
                await bars.get_by_text("Inspect exact observed intervals", exact=True).click()
                table = bars.get_by_label("Observed interval table", exact=True)
                entries = table.locator("tbody tr")
                assert await entries.count() == 24
                actual = [await entries.nth(i).locator("td").all_inner_texts() for i in (21,22,23)]
                expected = [
                    ["2026-01-02 12:00:30 UTC","3","91000.00","91014.00","90988.00","90988.00","Elapsed; unknown coverage"],
                    ["2026-01-02 12:01:00 UTC","3","91030.00","91049.00","91020.00","91020.00","Elapsed; unknown coverage"],
                    ["2026-01-02 12:01:30 UTC","2","91070.00","91090.00","91070.00","91090.00","Cutoff inside"],
                ]
                assert actual == expected, actual
                assert (await entries.nth(0).locator("td").all_inner_texts())[1:6] == ["0","—","—","—","—"]
                assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth+2"), "interval table overflow"
                await bars.get_by_label("Observed bar interval", exact=True).select_option("15")
                assert "5 observed intervals" in await bars.get_by_role("status").inner_text()
                await bars.get_by_label("Observed bar interval", exact=True).select_option("60")
                assert "2 observed intervals" in await bars.get_by_role("status").inner_text()
                await bars.get_by_label("Observed bar interval", exact=True).select_option("30")
                await bars.get_by_text("Inspect exact observed intervals", exact=True).click()
                record["observedBars"] = {"verified_exact_rows": 3, "intervals_checked": [15,30,60],
                                          "empty_bin": True, "generated_only": True}
                await page.get_by_text("Inspect accepted event and receipt clocks", exact=True).click()
                region = page.get_by_label("Accepted event table", exact=True)
                await region.locator("table").wait_for(state="visible")
                sizes = await region.evaluate("(e) => ({clientWidth:e.clientWidth,scrollWidth:e.scrollWidth})")
                assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth+2"), "open event table overflow"
                assert await region.evaluate("e=>getComputedStyle(e).overflowX") == "auto"
                if width <= 390:
                    assert sizes["scrollWidth"] > sizes["clientWidth"], sizes
                    await region.focus()
                    await page.keyboard.press("ArrowRight")
                    await page.wait_for_function("document.activeElement.scrollLeft>0")
                record["eventTable"] = {**sizes, "scrollLeft": await region.evaluate("e=>e.scrollLeft")}
                await page.get_by_text("Inspect accepted event and receipt clocks", exact=True).click()
                us = page.get_by_role("button", name=re.compile("US equity demo"))
                assert "sequence gap" in (await us.inner_text()).lower() and "—" in await us.inner_text()
                await us.click()
                await page.get_by_text("At least 1 sequence position(s)", exact=False).wait_for()
                assert "5 accepted observations in window" in await bars.get_by_role("status").inner_text()
                assert await bars.get_by_text("Data anomaly:", exact=False).count() == 1
                await page.get_by_role("button", name=re.compile("S&P-style index demo")).click()
                assert await bars.get_by_role("heading", name="Observed index intervals", exact=True).count() == 1
                await btc.click()
                await page.get_by_role("button", name="Age-out scenario", exact=True).click()
                assert await bars.get_by_text("Stale observations:", exact=False).count() == 1
                assert "stale" in (await btc.inner_text()).lower() and "91090.00" not in await btc.inner_text()
                await page.get_by_role("button", name="First receipt", exact=True).click()
                assert "91000.00 USD" in await btc.inner_text()
                await page.get_by_role("textbox", name="Filter watchlist").fill("Nepal")
                assert await page.get_by_role("button", name=re.compile("Nepal equity demo")).count() == 1
                assert await btc.count() == 0
                await page.get_by_role("textbox", name="Filter watchlist").fill("")
                assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth+2"), "loaded watchlist overflow"
                await page.add_script_tag(path=str(WEB / "node_modules/axe-core/axe.min.js"))
                axe = await page.evaluate("""async () => {
                    const r=await axe.run(document,{runOnly:{type:"tag",values:["wcag2a","wcag2aa","wcag21a","wcag21aa","wcag22aa"]}});
                    return {violations:r.violations.map(x=>({id:x.id,targets:x.nodes.map(n=>n.target)})),incomplete:r.incomplete.map(x=>({id:x.id,count:x.nodes.length}))};
                }""")
                record["loadedAccessibility"] = axe
                assert not axe["violations"], axe["violations"]
                if args.screenshots:
                    args.screenshots.mkdir(parents=True, exist_ok=True)
                    await page.evaluate("window.scrollTo(0,0)")
                    await page.screenshot(path=str(args.screenshots / f"market-{width}.png"), full_page=True)
                # Exact frozen generated receipt, independent of the private tape.
                # Exercise all eleven information cutoffs, including withheld states,
                # using the rendered select and previous/next controls.
                frozen = json.loads((WEB.parent.parent / "reports/product_market_recovery_demo_review.json").read_bytes())
                recovery = page.get_by_label("Recovery cutoff", exact=True)
                equity = page.get_by_role("article", name="Fictional equity recovery", exact=True)
                index = page.get_by_role("article", name="Fictional index recovery", exact=True)
                await recovery.scroll_into_view_if_needed()
                recovery_states = []
                statuses = {"not_connected": "Not connected", "awaiting_snapshot": "Awaiting pinned snapshot",
                            "continuous": "Contiguous after snapshot", "withheld": "Withheld",
                            "stale": "Stale — withheld"}
                for i, cutoff in enumerate(frozen["cutoffs"]):
                    if i:
                        await page.get_by_role("button", name="Next cutoff", exact=True).click()
                    assert await recovery.input_value() == str(i)
                    state = []
                    for article, expected in zip((equity, index), cutoff["instruments"], strict=True):
                        assert await article.get_by_text(statuses[expected["status"]], exact=True).count() == 1
                        actual = expected["currentObservation"]
                        if actual is None:
                            assert await article.get_by_text("— withheld", exact=True).count() == 1
                            assert await article.get_by_text("10.00 USD", exact=True).count() == 0
                            assert await article.get_by_text("10.00 POINTS", exact=True).count() == 0
                        else:
                            whole, fraction = divmod(int(actual["priceTicks"]), 100)
                            rendered = f"{whole}.{fraction:02d} {expected['unit']}"
                            assert await article.get_by_text(rendered, exact=True).count() == 1
                            assert await article.get_by_text("— withheld", exact=True).count() == 0
                        assert await article.get_by_text("Current sequence", exact=True).evaluate(
                            "e=>e.nextElementSibling.textContent"
                        ) == (str(actual["sequence"]) if actual else "—")
                        state.append({"id": expected["id"], "status": expected["status"],
                                      "sequence": actual["sequence"] if actual else None})
                    assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth+2"), "recovery overflow"
                    recovery_states.append(state)
                assert await page.get_by_role("button", name="Next cutoff", exact=True).is_disabled()
                await page.get_by_role("button", name="Previous cutoff", exact=True).click()
                assert await recovery.input_value() == "9"
                await recovery.select_option("8")
                assert await equity.get_by_text("15", exact=True).count() >= 1
                assert await index.get_by_text("11", exact=True).count() >= 1
                await page.get_by_role("button", name="Reset rehearsal", exact=True).click()
                assert await recovery.input_value() == "0"
                assert await page.get_by_role("button", name="Previous cutoff", exact=True).is_disabled()
                record["recoveryRehearsal"] = {"cutoffs": len(recovery_states), "states": recovery_states,
                                               "rawSha256": frozen["rawSha256"], "passed": True}
                file_input = page.get_by_label("Authorized JSON tape (384 KiB max)")
                await file_input.set_input_files({"name": "fixture.json", "mimeType": "application/json", "buffer": json.dumps(FIXTURE).encode()})
                review = page.get_by_role("button", name="Review local capture", exact=True)
                assert await review.is_disabled()
                await page.get_by_role("checkbox", name=re.compile("I am authorized to analyze these data locally")).check()
                await review.click()
                await page.get_by_text("Private user-declared capture", exact=True).wait_for()
                assert "123.45 USD" in await page.get_by_role("button", name=re.compile("Test capture")).inner_text()
                assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth+2"), "import result overflow"
                await page.get_by_role("button", name="Age-out scenario", exact=True).click()
                assert "123.45 USD" not in await page.get_by_role("button", name=re.compile("Test capture")).inner_text()
                await file_input.set_input_files({"name": "invalid.json", "mimeType": "application/json", "buffer": b'{"schema":"bad"}'})
                await page.get_by_role("checkbox", name=re.compile("I am authorized to analyze these data locally")).check()
                await review.click()
                await page.get_by_role("alert").filter(has_text="No result retained.").wait_for()
                assert await page.get_by_role("button", name=re.compile("Test capture")).count() == 0
                if archived is not None:
                    await file_input.set_input_files({"name": "fictional-archive-export.json", "mimeType": "application/json", "buffer": archived})
                    assert await review.is_disabled()
                    await page.get_by_role("checkbox", name=re.compile("I am authorized to analyze these data locally")).check()
                    await review.click()
                    await page.get_by_text("Private user-declared capture", exact=True).wait_for()
                    assert "91000.00 USD" in await btc.inner_text()
                    for _ in range(7):
                        await page.get_by_role("button", name="Next receipt", exact=True).click()
                    assert "91090.00 USD" in await btc.inner_text()
                    assert "sequence gap" in (await us.inner_text()).lower() and "—" in await us.inner_text()
                    await page.get_by_role("button", name="Age-out scenario", exact=True).click()
                    assert "stale" in (await btc.inner_text()).lower() and "91090.00" not in await btc.inner_text()
                    record["archivedCaptureImport"] = {"sha256": hashlib.sha256(archived).hexdigest(), "passed": True}
                await page.reload(wait_until="networkidle")
                await page.get_by_text("No tape loaded.", exact=False).wait_for()
                assert await recovery.input_value() == "0"
                assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth+2")
                assert not errors and not external and not writes, (errors, external, writes)
                record["passed"] = True
            except Exception:
                record["error"] = traceback.format_exc()[-1500:]
                print("FAILED STATE:", (await page.locator("#content").inner_text())[:1200], flush=True)
            finally:
                checks.append(record)
                print("PASS" if record["passed"] else "FAIL", width, record.get("error", ""), flush=True)
                await ctx.close()
        result = {"schema": "quantai-market-terminal-browser-v1", "base": args.base,
                  "scope": "Local generated/fictional data only; no live feed, provider, transaction or device claim.",
                  "chromium": browser.version, "checks": checks}
        await browser.close()
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="/")
    parser.add_argument("--out", type=Path, default=WEB / "out")
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--chromium")
    parser.add_argument("--screenshots", type=Path)
    parser.add_argument("--archive-fixture", type=Path, help="generated-only Python parity witness")
    args = parser.parse_args()
    if not re.fullmatch(r"/(?:[A-Za-z0-9_-]+/)*", args.base):
        parser.error("base must be slash-terminated local path")
    with tempfile.TemporaryDirectory(prefix="qa-market-tape-") as directory:
        root = Path(directory)
        if args.base == "/":
            root = args.out.resolve()
        else:
            dest = root / args.base.strip("/")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.symlink_to(args.out.resolve(), target_is_directory=True)
        Handler.base = args.base
        with ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(root))) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                receipt = asyncio.run(run(args, f"http://127.0.0.1:{server.server_port}"))
            finally:
                server.shutdown()
    args.receipt.write_text(json.dumps(receipt, indent=2) + "\n")
    return int(not all(row["passed"] for row in receipt["checks"]))


if __name__ == "__main__":
    raise SystemExit(main())
