"""NRB private reference review: independent exact Decimal display oracle."""
import argparse
import asyncio
import hashlib
import json
import threading
import tempfile
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

from playwright.async_api import async_playwright
from browser_navigation import WEB, Handler


def oracle(raw):
    o = json.loads(raw)
    start = datetime.fromisoformat(o["params"]["from"]).date()
    end = datetime.fromisoformat(o["params"]["to"]).date()
    dates = [(start + timedelta(days=i)).isoformat() for i in range((end - start).days + 1)]
    by_date = {}
    for row in o["data"]["payload"]:
        by_date[row["date"]] = {
            r["currency"]["iso3"]: (
                Decimal(r["buy"]) / r["currency"]["unit"],
                Decimal(r["sell"]) / r["currency"]["unit"],
            ) for r in row["rates"]
        }
    return dates, by_date


async def run(args, origin):
    raw = args.actual_file.read_bytes() if args.actual_file else (
        Path(__file__).parent / "fixtures/nrb_reference_generated.json").read_bytes()
    dates, by_date = oracle(raw)
    digest = hashlib.sha256(raw).hexdigest()
    receipts = []
    async with async_playwright() as p:
        opts = {"headless": True, "args": ["--disable-dev-shm-usage"]}
        if args.chromium:
            opts["executable_path"] = args.chromium
        browser = await p.chromium.launch(**opts)
        for width, height in [(320, 568), (390, 844), (1440, 960)]:
            ctx = await browser.new_context(viewport={"width": width, "height": height})
            page = await ctx.new_page()
            await page.clock.set_fixed_time(datetime(2027, 1, 2, 8, 30, tzinfo=timezone.utc))
            errors, external = [], []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("request", lambda r: external.append(r.url)
                    if not r.url.startswith(origin) and not r.url.startswith(("data:", "blob:")) else None)
            await page.goto(origin + args.base + "market-terminal/", wait_until="networkidle")
            panel = page.locator("section").filter(has=page.get_by_role("heading", name="Nepal Rastra Bank FX reference · private research", exact=True))
            assert await panel.count() == 1
            file = panel.get_by_label("NRB JSON file", exact=True)
            pin = panel.get_by_label("Independent NRB JSON SHA-256", exact=True)
            rights = panel.get_by_role("checkbox")
            button = panel.get_by_role("button", name="Review pinned NRB JSON", exact=True)
            currency = panel.get_by_label("NRB reference currency")
            label = panel.get_by_label("NRB reference date")
            table = panel.get_by_label("NRB daily reference table").locator("tbody tr")
            async def load(data, sha):
                await file.set_input_files({"name": "private.nrb-reference.json", "mimeType": "application/json", "buffer": data})
                await pin.fill(sha)
                assert await button.is_disabled()
                await rights.check()
                await button.click()
            await load(raw, "0"*64)
            await panel.get_by_role("alert").filter(has_text="digest mismatch").wait_for()
            assert await currency.count() == 0
            await load(raw, digest)
            await panel.get_by_text("NRB format and digest checked; source origin unverified.", exact=True).wait_for()
            assert await label.input_value() == max(by_date)
            n = 0
            for code in ["INR", "JPY", "KRW", "USD", "OMR"]:
                await currency.select_option(code)
                assert await table.count() == len(dates)
                for i, day in enumerate(dates):
                    q = by_date.get(day, {}).get(code)
                    expected = ["Missing"]*3 if q is None else [f"{q[0]:.4f}", f"{q[1]:.4f}", f"{q[1]-q[0]:.4f}"]
                    assert await table.nth(i).locator("td").all_inner_texts() == expected
                    await label.select_option(day)
                    selected = panel.get_by_label("NRB selected reference values")
                    assert await selected.get_by_text(expected[0], exact=True).count() >= 1
                    assert await selected.get_by_text(expected[1], exact=True).count() >= 1
                    assert await selected.get_by_text(expected[2], exact=True).count() >= 1
                    n += 3
            assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
            # Revocation drops values; reload doesn't re-read the file.
            await rights.uncheck()
            await panel.get_by_text("No NRB file reviewed.", exact=True).wait_for()
            assert not await table.count()
            if not args.actual_file:
                hostile = raw.replace(b'"unit": 100', b'"unit": 1')
                await load(hostile, hashlib.sha256(hostile).hexdigest())
                await panel.get_by_role("alert").filter(has_text="Unexpected currency quote unit").wait_for()
                assert not await currency.count()
            await panel.get_by_role("button", name="Clear NRB review", exact=True).click()
            await panel.get_by_text("No NRB file reviewed.", exact=True).wait_for()
            assert not await currency.count()
            await page.reload(wait_until="networkidle")
            await panel.get_by_text("No NRB file reviewed.", exact=True).wait_for()
            assert not errors and not external, (errors, external)
            receipts.append({"viewport": [width, height], "sha256": digest, "normalized_values_checked": n,
                             "observed_dates": len(by_date), "calendar_dates": len(dates),
                             "actual_local_file": bool(args.actual_file), "external_requests": len(external),
                             "passed": True})
            await ctx.close()
        await browser.close()
    return receipts


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="/")
    parser.add_argument("--out", type=Path, default=WEB / "out")
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--actual-file", type=Path)
    parser.add_argument("--chromium")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="qa-nrb-") as directory:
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
                print("NRB browser journeys:", len(result), "passed")
            finally:
                server.shutdown()
