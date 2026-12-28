"""Real browser synthetic user journeys, local service and real downloads only.

Run against a static export at root or Pages scope. No customer data, live API,
credential access or storage clearing. Intentional fixture downloads stay in temp storage.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
import tempfile
import threading
import time
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from browser_navigation import WEB, Handler
from playwright.async_api import async_playwright, expect

KINDS = ("strategy", "forecast", "portfolio")
EXPECTED_UNITS = {"strategy": (6, 6), "forecast": (33, 27), "portfolio": (1, None)}


def require(condition, text):
    if not condition:
        raise AssertionError(text)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def envelope(raw, schema):
    doc = json.loads(raw)
    require(doc["schema"] == schema and doc["encoding"] == "sorted_keys_ecmascript_json_utf8", "wrong receipt wrapper")
    # Redacted body is counts, states and plain text; no floating financial metrics.
    canonical = json.dumps(doc["body"],sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
    require(digest(canonical) == doc["content_sha256"], "redacted body digest mismatch")
    require(not any(doc["body"]["authorization"].values()), "unexpected evidence clearance")
    return doc["body"]


async def download(page, name):
    async with page.expect_download(timeout=20000) as info:
        await page.get_by_role("button",name=name,exact=True).click()
    artifact = await info.value
    path = await artifact.path()
    require(path is not None,"download not available")
    return Path(path).read_bytes()


async def storage(page):
    return await page.evaluate("""() => JSON.stringify([Object.entries(localStorage).sort(),Object.entries(sessionStorage).sort()])""")


async def run(args, origin):
    base = origin + args.base
    checks = []
    async with async_playwright() as pw:
        launch = {"headless":True,"args":["--disable-dev-shm-usage","--enable-unsafe-swiftshader"]}
        if args.chromium:
            launch["executable_path"] = args.chromium
        browser = await pw.chromium.launch(**launch)
        print(f"Chromium {browser.version}; {args.base}; synthetic workflow journeys",flush=True)
        for width in (390,1440):
            ctx = await browser.new_context(viewport={"width":width,"height":844 if width==390 else 960},
                                            is_mobile=width==390,has_touch=width==390,reduced_motion="reduce",accept_downloads=True)
            page = await ctx.new_page()
            errors = []
            requests = []
            page.on("pageerror",lambda e: errors.append(str(e)[:500]))
            page.on("request",lambda request:requests.append(request.url) if request.url.startswith(("http://","https://")) else None)

            async def step(name, action):
                start=time.perf_counter()
                try:
                    details=await action() or {}
                    checks.append({"width":width,"step":name,"passed":True,"elapsed_ms":round((time.perf_counter()-start)*1000),**details})
                    print("PASS",width,name,flush=True)
                    return True
                except Exception as e:
                    checks.append({"width":width,"step":name,"passed":False,"error":str(e)[:1200],"elapsed_ms":round((time.perf_counter()-start)*1000)})
                    print("FAIL",width,name,e,flush=True)
                    return False

            async def open_route(route,heading):
                await ctx.set_offline(False)
                doc=await page.goto(base+route.lstrip("/"),wait_until="networkidle")
                require(doc is not None and doc.status==200,"route failed direct load")
                await page.get_by_role("heading",name=heading,exact=True).first.wait_for(state="visible")

            async def offline_begin():
                await page.wait_for_load_state("networkidle")
                before=await storage(page)
                errors.clear();requests.clear()
                await ctx.set_offline(True)
                return before

            async def offline_end(before):
                await page.wait_for_timeout(150)
                require(not requests,"offline local workflow attempted HTTP requests")
                require(not errors,"offline local workflow hit JS error")
                require(await storage(page)==before,"offline workflow persisted data")
                require(await page.evaluate("document.documentElement.scrollWidth<=innerWidth+2"),"workflow viewport overflow")
                await ctx.set_offline(False)

            async def guided():
                await open_route("demo-tour/","Guided Rehearsal")
                before=await offline_begin()
                first=page.get_by_role("button",name="Run next step",exact=True)
                await first.focus()
                await page.keyboard.press("Space")
                await page.get_by_text("1 of 10 steps executed",exact=False).wait_for()
                await page.get_by_role("button",name="Run remaining steps",exact=True).click()
                await page.get_by_text("10 of 10 steps executed",exact=False).wait_for(timeout=20000)
                data=await download(page,"Download redacted rehearsal JSON")
                body=envelope(data,"quantai-guided-synthetic-rehearsal-envelope-v1")
                require(body["steps_completed"]==10 and body["origin"]=="bundled_generated_synthetic_only","rehearsal scope or progress mismatch")
                require(body["steps"][-1]["id"]=="controls" and body["steps"][-1]["count"]==3,"negative controls not executed")
                await page.get_by_role("button",name="Clear / cancel rehearsal",exact=True).click()
                await page.get_by_text("0 of 10 steps executed",exact=False).wait_for()
                await offline_end(before)
                return {"registered_steps":10,"negative_controls":3,"receipt_sha256":digest(data),"offline_http_requests":0,"storage_unchanged":True}
            if args.only in (None,"guided"):
                await step("guided-rehearsal-offline-and-reset",guided)
            await ctx.set_offline(False)
            receipts={}
            async def launch_project():
                await open_route("project-launcher/","Project Launcher")
                before=await offline_begin()
                await page.get_by_role("button",name="Run generated examples",exact=True).click()
                await page.get_by_text("Generated sample identity confirmed",exact=False).wait_for(timeout=20000)
                manifest_raw=await download(page,"Download privacy-reduced manifest")
                manifest=envelope(manifest_raw,"quantai-private-browser-project-envelope-v1")
                require(manifest["origin"]=="generated_demo" and not manifest["missing_kinds"],"wrong project origin or missing families")
                require({x["kind"]:(x["reported_units"],x["paired_support_count"]) for x in manifest["items"]}==EXPECTED_UNITS,"project observation units changed")
                copy_feedback=None
                for kind in KINDS:
                    button=page.get_by_role("button",name=f"Download {kind} aggregate receipt",exact=True)
                    article=button.locator("xpath=ancestor::article")
                    await article.get_by_text("Review receipt file checksum",exact=True).click()
                    reported=await article.get_by_label(kind+" receipt file SHA-256").input_value()
                    if kind=="strategy":
                        await article.get_by_role("button",name="Copy receipt checksum",exact=True).click()
                        feedback=article.get_by_role("status")
                        await expect(feedback).to_have_text(re.compile("Receipt file checksum copied|Clipboard unavailable"),timeout=10000)
                        copy_feedback=await feedback.inner_text()
                    raw=await download(page,f"Download {kind} aggregate receipt")
                    require(re.fullmatch(r"[0-9a-f]{64}",reported or "") and digest(raw)==reported,"receipt output checksum differs from downloaded bytes")
                    doc=json.loads(raw)
                    require(doc["schema"].endswith("browser-envelope-v1"),"wrong aggregate envelope")
                    receipts[kind]=raw
                require(not any(digest(raw).encode() in manifest_raw for raw in receipts.values()),"privacy-reduced project manifest leaked an aggregate file digest")
                if args.screenshots:
                    args.screenshots.mkdir(parents=True,exist_ok=True)
                    await page.get_by_role("heading",name="Next step: review the aggregate files",exact=True).scroll_into_view_if_needed()
                    await page.screenshot(path=str(args.screenshots/f"handoff-{width}.png"))
                await page.emulate_media(media="print")
                for kind in KINDS:
                    require(not await page.get_by_label(kind+" receipt file SHA-256").is_visible(),"receipt file digest visible in printed manifest")
                await page.emulate_media(media="screen")
                await offline_end(before)
                return {"families":3,"manifest_sha256":digest(manifest_raw),"receipt_file_checksum_matches":3,"manifest_and_print_exclude_file_checksums":True,"copy_feedback":copy_feedback,"offline_http_requests":0,"storage_unchanged":True}
            project_ok=False
            if args.only in (None,"project","desk"):
                project_ok=await step("project-generated-handoff-files",launch_project)

            async def desk_handoff():
                require(project_ok and len(receipts)==3,"project receipt prerequisites failed")
                await ctx.set_offline(False)
                await page.get_by_role("link",name="Open Evidence Desk",exact=True).click()
                await page.wait_for_url(base+"evidence-desk/")
                await page.get_by_role("heading",name="Evidence Desk",exact=True).wait_for()
                await page.get_by_text("No local receipts yet.",exact=False).wait_for()
                before=await offline_begin()
                async def import_one(kind,raw,pin):
                    await page.get_by_label("Receipt family",exact=True).select_option(kind)
                    await page.get_by_label("Expected file SHA-256",exact=True).fill(pin)
                    await page.locator("#desk-receipt").set_input_files({"name":kind+"-generated.json","mimeType":"application/json","buffer":raw})
                for idx,kind in enumerate(KINDS):
                    await import_one(kind,receipts[kind],digest(receipts[kind]))
                    await page.get_by_text("Aggregate receipt admitted. No source replay.",exact=True).wait_for()
                    require(await page.locator("#desk-report article").count()==idx+1,"receipt was not retained")
                # Cross-tool files are explicitly supplied; a same-session pin is not independent.
                redacted_raw=await download(page,"Download private summary JSON")
                desk=envelope(redacted_raw,"quantai-private-browser-evidence-desk-envelope-v1")
                require(desk["receipt_counts"]=={"strategy":1,"forecast":1,"portfolio":1,"paper":0} and desk["sources_recomputed"]==0,"wrong aggregate-only desk result")
                require({x["kind"]:(x["reported_units"],x["paired_support_count"]) for x in desk["items"]}==EXPECTED_UNITS,"handoff changed reported units")
                require(all(x["pin_status"]=="user_supplied_pin_matches" and not x["source_recomputed"] for x in desk["items"]),"receipt pin promoted to evidence certification")
                require(not any(digest(raw).encode() in redacted_raw for raw in receipts.values()),"redacted desk leaked a receipt digest")
                # Duplicate and wrong file pin must fail without deleting admitted receipts.
                await import_one("strategy",receipts["strategy"],digest(receipts["strategy"]))
                await page.get_by_text("Duplicate receipt file.",exact=False).wait_for()
                require(await page.locator("#desk-report article").count()==3,"duplicate changed the retained desk")
                await import_one("forecast",receipts["forecast"],"0"*64)
                await page.get_by_text("Supplied file SHA-256 does not match.",exact=False).wait_for()
                require(await page.locator("#desk-report article").count()==3,"wrong pin changed the retained desk")
                await page.locator("#desk-filter-family").select_option("forecast")
                # Filter projection must not remove full receipt cards.
                require(await page.locator("#desk-report article").count()==3,"filter discarded admitted evidence")
                await page.get_by_role("button",name="Reset local workspace",exact=True).click()
                await page.get_by_text("No local receipts yet.",exact=False).wait_for()
                require(await page.locator("#desk-report article").count()==0,"workspace reset retained local receipt rows")
                await offline_end(before)
                return {"admitted_receipts":3,"desk_summary_sha256":digest(redacted_raw),"negative_controls":2,"offline_http_requests":0,"storage_unchanged":True,"reset":True}
            if args.only in (None,"desk"):
                await step("project-to-desk-offline-handoff",desk_handoff)

            async def sample_manual():
                await open_route("project-launcher/","Project Launcher")
                before=await offline_begin()
                await page.get_by_role("checkbox",name="Strategy returns",exact=True).check()
                await page.get_by_text("Format and generated file example",exact=True).click()
                sample=await download(page,"Download generated strategy sample")
                await page.get_by_role("button",name="Use example declarations only",exact=True).click()
                await page.get_by_label("Strategy returns pin mode").select_option("supplied")
                await page.get_by_label("Strategy returns expected SHA-256").fill(digest(sample))
                await page.locator("#project-file-strategy").set_input_files({"name":"generated-demo.csv","mimeType":"text/csv","buffer":sample})
                await page.get_by_role("button",name="Validate selected project",exact=True).click()
                await page.get_by_text("Generated sample identity confirmed",exact=False).wait_for(timeout=20000)
                result=envelope(await download(page,"Download privacy-reduced manifest"),"quantai-private-browser-project-envelope-v1")
                require(result["origin"]=="generated_demo" and len(result["items"])==1,"manual bundled fixture misclassified")
                require(result["items"][0]["reported_units"]==6 and result["items"][0]["pin_status"]=="supplied_pin_matches","manual local file identity or coverage mismatch")
                await page.get_by_role("button",name="Clear / cancel",exact=True).click()
                await page.get_by_text("No completed project.",exact=False).wait_for()
                await offline_end(before)
                return {"manual_generated_file":True,"paired_rows":6,"offline_http_requests":0,"storage_unchanged":True}
            if args.only in (None,"manual"):
                await step("manual-generated-file-admission",sample_manual)
            async def preflight_pin_progress():
                await open_route("/source-preflight/","Source Preflight Review")
                before=await offline_begin()
                source=(WEB/"src/lib/sourcePreflightReview.ts").read_text(encoding="utf-8")
                samples,_=json.JSONDecoder().raw_decode(source.split("export const PF_DEMOS=",1)[1])
                text,pin=samples[0]
                raw=text.encode()
                require(digest(raw)==pin=="96a75c72733a9b43e86a996f0274ee5408fb0db49bc55a10068a8fbe1ed1093a","unexpected public synthetic receipt")
                await page.locator("#preflight-file").set_input_files({"name":"preflight-generated.json","mimeType":"application/json","buffer":raw})
                field=page.get_by_label("Expected file SHA-256",exact=True)
                progress=page.locator("#preflight-pin-status")
                review=page.get_by_role("button",name="Review native receipt",exact=True)
                await expect(progress).to_contain_text("0 of 64 SHA-256 characters entered")
                await expect(review).to_be_disabled()
                await field.fill("g"*64)
                await expect(progress).to_contain_text("Use only lowercase hexadecimal characters")
                await expect(review).to_be_disabled()
                await field.fill("")
                for end in (16,32,48,64):
                    await field.press_sequentially(pin[end-16:end])
                    await expect(progress).to_contain_text(f"{end} of 64 SHA-256 characters entered")
                    if end<64:
                        await expect(review).to_be_disabled()
                await expect(progress).to_contain_text("Format accepted; match not verified.")
                await expect(review).to_be_enabled()
                await review.click()
                await page.get_by_text("Receipt reviewed locally; original source not recomputed.",exact=True).wait_for()
                await page.get_by_text("Supplied file pin matched. Independence not established.",exact=True).wait_for()
                await expect(field).to_have_value("")
                await page.get_by_role("button",name="Clear / cancel",exact=True).click()
                await page.get_by_text("No receipt selected (256 KiB max)",exact=True).wait_for()
                await expect(review).to_be_disabled()
                await offline_end(before)
                return {"observed_pin_lengths":[0,16,32,48,64],"invalid_format_disabled":True,"exact_local_pin_match":True,"reset":True,"offline_http_requests":0,"storage_unchanged":True}
            if args.only in (None,"preflight"):
                await step("preflight-pin-progress-and-review",preflight_pin_progress)
            await ctx.close()
        version=browser.version
        await browser.close()
    return {"schema":1,"base":args.base,"chromium":version,"scope":"synthetic local product workflow QA; no customer pilot, native device, or deployment evidence","checks":checks}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base",default="/")
    p.add_argument("--out",type=Path,default=WEB/"out")
    p.add_argument("--receipt",type=Path,required=True)
    p.add_argument("--chromium")
    p.add_argument("--screenshots",type=Path)
    p.add_argument("--only",choices=("guided","project","desk","manual","preflight"),help="Optional targeted check; full matrix by default.")
    args=p.parse_args()
    if not re.fullmatch(r"/(?:[A-Za-z0-9_-]+/)*",args.base):
        p.error("base must be slash-terminated local path")
    with tempfile.TemporaryDirectory(prefix="qa-product-workflow-") as directory:
        root=Path(directory)
        if args.base=="/":
            root=args.out.resolve()
        else:
            dest=root/args.base.strip("/")
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.symlink_to(args.out.resolve(),target_is_directory=True)
        Handler.base=args.base
        with ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=str(root))) as server:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            try:
                receipt=asyncio.run(run(args,f"http://127.0.0.1:{server.server_port}"))
            finally:
                server.shutdown()
    args.receipt.write_text(json.dumps(receipt,indent=2)+"\n")
    passed=sum(x["passed"] for x in receipt["checks"])
    print(f"{passed}/{len(receipt['checks'])} workflow checks passed",flush=True)
    return passed!=len(receipt["checks"])


if __name__=="__main__":
    raise SystemExit(main())
