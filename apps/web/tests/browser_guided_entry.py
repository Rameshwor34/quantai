"""Verify that the first guided action is directly reachable after a home click.

Short, narrow layouts include the CSS-sized viewport of a prior iOS simulator
failure. Chromium is an independent layout regression, not a native WKWebView test.
No forced click, auto-scroll to the primary action, real data, or external API.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import tempfile
import threading
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

from browser_navigation import WEB, Handler
from playwright.async_api import async_playwright

VIEWPORTS = ((320, 568), (382, 678), (390, 844), (1440, 960))


async def run(args, origin):
    checks = []
    async with async_playwright() as pw:
        launch = {"headless": True, "args": ["--disable-dev-shm-usage"]}
        if args.chromium:
            launch["executable_path"] = args.chromium
        browser = await pw.chromium.launch(**launch)
        for width, height in VIEWPORTS:
            ctx = await browser.new_context(viewport={"width": width, "height": height},
                                            is_mobile=width < 500, has_touch=width < 500,
                                            reduced_motion="reduce")
            page = await ctx.new_page()
            errors = []
            page.on("pageerror", lambda e, errors=errors: errors.append(str(e)[:300]))
            record = {"width": width, "height": height, "passed": False}
            try:
                response = await page.goto(origin + args.base, wait_until="networkidle")
                assert response is not None and response.status == 200
                # Starting on home is essential: a direct route load is not the user's click journey.
                link = page.get_by_role("link", name="Start guided rehearsal", exact=True)
                await link.click()
                await page.wait_for_url(origin + args.base + "demo-tour/")
                await page.get_by_role("heading", name="Guided Rehearsal", exact=True).wait_for()
                await page.wait_for_load_state("networkidle")
                await page.evaluate("document.fonts.ready")
                action = page.get_by_role("button", name="Run next step", exact=True)
                await action.wait_for(state="visible")
                geometry = await action.evaluate("""el => {
                    const r = el.getBoundingClientRect();
                    const x = r.left + r.width / 2, y = r.top + r.height / 2;
                    const hit = document.elementFromPoint(x, y);
                    return {left: r.left, top: r.top, width: r.width, height: r.height,
                        viewport_width: innerWidth, viewport_height: innerHeight, x, y,
                        scroll_y: scrollY, enabled: !el.disabled,
                        fully_visible: r.width > 0 && r.height > 0 && r.left >= 0 &&
                            r.top >= 0 && r.right <= innerWidth && r.bottom <= innerHeight,
                        hit_target: !!hit && (hit === el || el.contains(hit))};
                }""")
                record["geometry"] = geometry
                if args.screenshots:
                    args.screenshots.mkdir(parents=True, exist_ok=True)
                    await page.screenshot(path=str(args.screenshots / f"guided-entry-{width}.png"))
                assert geometry["fully_visible"] and geometry["hit_target"] and geometry["enabled"], "primary action below fold or obstructed"
                assert geometry["scroll_y"] <= 2, "guided route did not start at top"
                if width < 500:
                    await page.touchscreen.tap(geometry["x"], geometry["y"])
                else:
                    await page.mouse.click(geometry["x"], geometry["y"])
                await page.get_by_text("1 of 10 steps executed", exact=False).wait_for(timeout=20000)
                assert not errors, "guided action produced JavaScript error"
                assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth+2"), "horizontal overflow"
                record["passed"] = True
            except Exception as exc:
                record["error"] = str(exc)[:1000]
            finally:
                checks.append(record)
                print("PASS" if record["passed"] else "FAIL", width, height, record.get("error", ""), flush=True)
                await ctx.close()
        result = {"schema": "quantai-guided-entry-layout-v1", "base": args.base,
                  "chromium": browser.version, "checks": checks,
                  "scope": "Actual click and hit-test of Chromium static layout; does not reproduce iOS WebView accessibility behavior."}
        await browser.close()
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="/")
    parser.add_argument("--out", type=Path, default=WEB / "out")
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--chromium")
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    if not re.fullmatch(r"/(?:[A-Za-z0-9_-]+/)*", args.base):
        parser.error("base must be slash-terminated local path")
    with tempfile.TemporaryDirectory(prefix="qa-guided-entry-") as directory:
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
