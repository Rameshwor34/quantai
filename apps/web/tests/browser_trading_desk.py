"""Generated Trading Desk navigation, receipts and local paper / venue scenarios."""
import argparse
import asyncio
import json
import hashlib
import tempfile
import threading
from datetime import datetime, timezone
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

from playwright.async_api import async_playwright
from browser_navigation import WEB, Handler
from browser_accessibility import AXE_SHA256, AXE_VERSION, TAGS


async def run(args, origin):
    results = []
    axe = WEB / "node_modules/axe-core/axe.min.js"
    assert hashlib.sha256(axe.read_bytes()).hexdigest() == AXE_SHA256
    async with async_playwright() as p:
        opts = {"headless": True, "args": ["--disable-dev-shm-usage"]}
        if args.chromium:
            opts["executable_path"] = args.chromium
        browser = await p.chromium.launch(**opts)
        for width, height in [(320, 568), (390, 844), (1440, 960)]:
            context = await browser.new_context(viewport={"width": width, "height": height}, accept_downloads=True)
            page = await context.new_page()
            await page.clock.set_fixed_time(datetime(2027, 1, 4, 15, tzinfo=timezone.utc))
            errors, external = [], []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("request", lambda r: external.append(r.url)
                    if not r.url.startswith(origin) and not r.url.startswith(("data:", "blob:")) else None)
            target = origin + args.base + "trading-desk/"
            await page.goto(target, wait_until="networkidle")
            await page.get_by_role("heading", name="Trading Desk", exact=True).wait_for()
            await page.add_script_tag(path=str(axe))
            async def scan():
                result = await page.evaluate("""async tags => {
                    const r = await axe.run(document, {runOnly:{type:'tag', values:tags}});
                    return {version:r.testEngine.version, violations:r.violations.map(v=>({id:v.id, nodes:v.nodes.map(n=>n.target)})),
                            incomplete:r.incomplete.map(v=>({id:v.id,nodes:v.nodes.map(n=>n.target)})), passes:r.passes.length};
                }""", list(TAGS))
                assert result["version"] == AXE_VERSION and result["passes"] and not result["violations"], result
                return result
            initial_accessibility = await scan()
            nav = page.get_by_role("navigation", name="Trading Desk sections")
            for name in ["USD ticket", "Review receipts", "Fractional spot and venue comparison", "Execution boundary"]:
                link = nav.get_by_role("link", name=name, exact=True)
                anchor = await link.get_attribute("href")
                await link.click()
                assert page.url.endswith(anchor) and await page.locator(anchor).is_visible()
            await page.get_by_role("button", name="Load fictional demo", exact=True).click()
            await page.get_by_role("button", name="Review hypothetical ticket", exact=True).click()
            await page.get_by_text("Local checks passed", exact=True).wait_for()
            assert await page.get_by_text("$120.60", exact=True).count() >= 1
            assert await page.get_by_text("$0.38", exact=True).count() >= 1
            await nav.get_by_role("link", name="USD depth and paper rehearsal").click()
            assert page.url.endswith("#usd-depth")
            await page.get_by_role("button", name="Load fictional USD ladder (replaces levels)", exact=True).click()
            matched = page.get_by_role("table", name="Modeled price-level allocation")
            assert await matched.locator("tbody tr").count() == 1
            assert await matched.locator("tbody tr td").all_inner_texts() == ["$10.05", "8", "$80.40"]
            whole_region = page.get_by_role("region", name="Modeled whole-unit depth allocation")
            await whole_region.focus()
            assert await whole_region.evaluate("(el) => document.activeElement === el")
            whole_accessibility = await scan()
            paper = page.get_by_role("region", name="Local immediate-or-cancel paper rehearsal")
            await paper.get_by_role("button", name="Stage paper rehearsal", exact=True).click()
            await paper.get_by_role("button", name="Model one snapshot match", exact=True).click()
            assert await paper.get_by_text("$80.40", exact=True).count() >= 1
            assert await paper.get_by_role("button", name="Model one snapshot match", exact=True).is_disabled()
            await paper.get_by_role("button", name="Clear closed rehearsal", exact=True).click()
            await paper.get_by_role("button", name="Stage paper rehearsal", exact=True).click()
            await paper.get_by_role("button", name="Cancel paper rehearsal", exact=True).click()
            assert await paper.get_by_role("button", name="Cancel paper rehearsal", exact=True).is_disabled()
            await paper.get_by_role("button", name="Clear closed rehearsal", exact=True).click()
            # Verify real download and replay of generated-only receipts.
            async def receipt(button, field, success):
                async with page.expect_download() as info:
                    await page.get_by_role("button", name=button, exact=True).click()
                dl = await info.value
                raw = Path(await dl.path()).read_bytes()
                assert len(raw) > 100 and json.loads(raw)
                inp = page.get_by_label(field, exact=True)
                await inp.set_input_files({"name": "generated.json", "mimeType": "application/json", "buffer": raw})
                await page.get_by_text(success, exact=False).wait_for()
                bad = bytearray(raw)
                bad[-2] = 33
                await inp.set_input_files({"name": "corrupted.json", "mimeType": "application/json", "buffer": bytes(bad)})
                await inp.locator("xpath=ancestor::section[1]").get_by_role("alert").wait_for()
                assert not await page.get_by_text(success, exact=False).count()
                return len(raw)

            ticket_bytes = await receipt("Download current review JSON", "Verify a previously exported receipt (JSON, max 16 KiB)", "Local arithmetic and canonical bytes match.")
            await page.get_by_role("button", name="Clear receipt status / cancel", exact=True).click()
            depth_bytes = await receipt("Download depth comparison JSON", "Open a depth comparison JSON (max 32 KiB)", "Canonical bytes and historical comparison match.")
            await page.get_by_role("button", name="Clear ticket", exact=True).click()
            assert not await page.get_by_text("Local checks passed", exact=True).count()
            assert not await paper.count()

            await page.get_by_role("button", name="Load fictional fractional example", exact=True).click()
            await page.get_by_role("button", name="Review fractional limit scenario", exact=True).click()
            await page.get_by_text("Local arithmetic checks passed", exact=True).wait_for()
            await page.get_by_role("button", name="Load fictional A ladder (replaces levels)", exact=True).click()
            await page.get_by_role("button", name="Load fictional B scenario (replaces comparison inputs)", exact=True).click()
            await page.get_by_text("30.92", exact=True).wait_for()
            await page.get_by_text("30.95", exact=True).wait_for()
            await page.get_by_text("-0.03", exact=True).wait_for()
            fractional_region = page.get_by_role("region", name="Modeled fractional depth allocation")
            await fractional_region.focus()
            assert await fractional_region.evaluate("(el) => document.activeElement === el")
            loaded_accessibility = await scan()
            await page.get_by_label("B level 1 base quantity", exact=True).fill("0.02")
            assert not await page.get_by_text("-0.03", exact=True).count()
            await page.get_by_role("button", name="Clear fractional ticket", exact=True).click()
            assert not await page.get_by_text("Local arithmetic checks passed", exact=True).count()
            assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")

            # Direct and actual internal link to Paper Lab; no external requests.
            await page.locator("#execution-boundary").get_by_role("link", name="Paper Lab", exact=True).click()
            await page.wait_for_url(origin + args.base + "paper/")
            await page.locator("h1").wait_for()
            assert len((await page.locator("body").inner_text()).strip()) > 500
            await page.goto(target, wait_until="networkidle")
            await page.reload(wait_until="networkidle")
            await page.get_by_role("heading", name="Trading Desk", exact=True).wait_for()
            assert not await page.get_by_text("Local checks passed", exact=True).count()
            assert not errors and not external, (errors, external)
            results.append({"viewport": [width, height], "passed": True, "generated_only": True,
                            "section_links": 5, "receipt_bytes": [ticket_bytes, depth_bytes],
                            "paper_match_and_cancel": True, "fractional_cost_witness": True,
                            "external_requests": len(external),
                            "accessibility": [initial_accessibility, whole_accessibility, loaded_accessibility]})
            await context.close()
        await browser.close()
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="/")
    parser.add_argument("--out", type=Path, default=WEB / "out")
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--chromium")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="qa-trading-desk-") as directory:
        root = Path(directory)
        if args.base == "/":
            root = args.out
        else:
            dest = root / args.base.strip("/")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.symlink_to(args.out.resolve(), target_is_directory=True)
        Handler.base = args.base
        with ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(root))) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                result = asyncio.run(run(args, f"http://127.0.0.1:{server.server_port}"))
                args.receipt.write_text(json.dumps(result, indent=2) + "\n")
                print("Trading Desk browser journeys:", len(result), "passed")
            finally:
                server.shutdown()
