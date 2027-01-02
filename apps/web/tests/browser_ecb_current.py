"""Verify real UI clicks, explicit network consent, exact downloads, failure/clear.

The CI response is generated and served through browser interception (not a
claim of actual live FX or provider availability). --actual performs one
separate read-only user-like request; no fixture or network fallback.
"""
import argparse
import asyncio
import hashlib
import json
import os
import threading
import tempfile
from datetime import datetime, timezone
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

from playwright.async_api import async_playwright
from browser_navigation import WEB, Handler

URL="https://data-api.ecb.europa.eu/service/data/EXR/D.USD+GBP+JPY+CHF.EUR.SP00.A?format=csvdata&lastNObservations=5"
HEADER="KEY,FREQ,CURRENCY,CURRENCY_DENOM,EXR_TYPE,EXR_SUFFIX,TIME_PERIOD,OBS_VALUE,OBS_STATUS,OBS_CONF,OBS_PRE_BREAK,OBS_COM,TIME_FORMAT,BREAKS,COLLECTION,COMPILING_ORG,DISS_ORG,DOM_SER_IDS,PUBL_ECB,PUBL_MU,PUBL_PUBLIC,UNIT_INDEX_BASE,COMPILATION,COVERAGE,DECIMALS,NAT_TITLE,SOURCE_AGENCY,SOURCE_PUB,TITLE,TITLE_COMPL,UNIT,UNIT_MULT"
def fixture(date="2026-12-31"):
    rows=[f'EXR.D.{c}.EUR.SP00.A,D,{c},EUR,SP00,A,{date},{v},A,F,,,P1D,,A,,,,,,,99Q1=100,,,4,,4F0,,Generated source test,"Fixture, quoted",{c},0' for c,v in zip(("USD","GBP","JPY","CHF"),("1.1234","0.8123","150.1234","0.9234"))]
    return ("\r\n".join([HEADER,*rows])+"\r\n").encode()

async def go(args,origin):
    async with async_playwright() as p:
        opts={"headless":True,"args":["--disable-dev-shm-usage"]}
        if args.chromium:opts["executable_path"]=args.chromium
        if args.system_proxy:
            assert args.actual and os.environ.get("HTTPS_PROXY"), "Proxy is only for an explicitly requested actual-source browser test"
            opts["proxy"]={"server":os.environ["HTTPS_PROXY"],"bypass":"127.0.0.1,localhost"}
        browser=await p.chromium.launch(**opts)
        result=[]
        for width,height in ([(1440,960)] if args.actual else [(320,568),(390,844),(1440,960)]):
            ctx=await browser.new_context(viewport={"width":width,"height":height},accept_downloads=True)
            page=await ctx.new_page()
            source=fixture(); requests=[]; errors=[]; other=[]; state={"mode":"ok"}; local_hash=None
            page.on("pageerror",lambda e:errors.append(str(e)))
            if args.actual:page.on("requestfailed",lambda r:print("Actual source request failure:",r.failure,flush=True) if r.url==URL else None)
            page.on("request",lambda r:requests.append(r) if r.url==URL else other.append(r.url) if not r.url.startswith(origin) and not r.url.startswith(("data:","blob:")) else None)
            async def route(r):
                if state["mode"]=="failure":
                    await r.fulfill(status=503,body="Unavailable",headers={"access-control-allow-origin":"*"});return
                await r.fulfill(status=200,body=source,headers={"access-control-allow-origin":"*","content-type":"text/csv"})
            if not args.actual:
                await page.clock.set_fixed_time(datetime(2027,1,4,14,59,tzinfo=timezone.utc))
                await page.route(URL,route)
            await page.goto(origin+args.base+"market-terminal/",wait_until="networkidle")
            assert not requests and not other, "Unrequested network activity"
            button=page.get_by_role("button",name="Refresh official FX reference")
            await button.click()
            try:
                await page.get_by_text("ECB response checked locally.",exact=True).wait_for(timeout=20000)
            except Exception:
                print("Official source UI state:",await page.get_by_role("alert").all_inner_texts(),flush=True)
                raise
            assert len(requests)==1 and requests[0].method=="GET"
            headers=await requests[0].all_headers()
            assert not any(k in headers for k in ("cookie","authorization","referer"))
            assert await page.get_by_role("heading",name="USD per EUR",exact=True).count()==1
            assert await page.get_by_role("heading",name="JPY per EUR",exact=True).count()==1
            async with page.expect_download() as dl:await page.get_by_role("button",name="Export original ECB CSV").click()
            path=await (await dl.value).path();raw=path.read_bytes()
            async with page.expect_download() as dl:await page.get_by_role("button",name="Export provenance receipt").click()
            receipt=json.loads((await (await dl.value).path()).read_bytes())
            assert receipt["sha256"]==hashlib.sha256(raw).hexdigest() and receipt["bytes"]==len(raw) and receipt["url"]==URL
            if not args.actual:
                assert raw==source and await page.get_by_text("1.1234",exact=True).count()>=1
                assert await page.get_by_text("Next normal release not due",exact=True).count()==4
            assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
            if args.screenshot:await button.scroll_into_view_if_needed();await page.screenshot(path=args.screenshot)
            await page.get_by_role("button",name="Clear FX reference").click()
            await page.get_by_text("No official observations loaded.",exact=True).wait_for()
            assert not await page.get_by_role("button",name="Export original ECB CSV").count()
            if not args.actual:
                await button.click()
                await page.get_by_role("alert").filter(has_text="Wait 30 seconds").wait_for()
                assert len(requests)==1
                # Reload resets the local cooldown and source state; test recovery with a failed explicit read.
                state["mode"]="failure"
                await page.reload(wait_until="networkidle")
                assert len(requests)==1
                await button.click()
                await page.get_by_role("alert").filter(has_text="Official ECB endpoint unavailable").wait_for()
                assert len(requests)==2 and not await page.get_by_role("button",name="Export original ECB CSV").count()
                await page.get_by_text("Offline / blocked connection fallback",exact=True).click()
                local=args.actual_file.read_bytes() if args.actual_file else source
                if args.actual_file:await page.clock.set_fixed_time(datetime.now(timezone.utc))
                await page.get_by_label("ECB CSV file",exact=True).set_input_files({"name":"reference.csv","mimeType":"text/csv","buffer":local})
                pin=page.get_by_label("Independent ECB CSV SHA-256",exact=True)
                await pin.fill("0"*64)
                await page.get_by_role("button",name="Review pinned local FX CSV").click()
                await page.get_by_role("alert").filter(has_text="digest mismatch").wait_for()
                assert not await page.get_by_role("button",name="Export original ECB CSV").count()
                await pin.fill(hashlib.sha256(local).hexdigest())
                await page.get_by_role("button",name="Review pinned local FX CSV").click()
                await page.get_by_text("Pinned local CSV checked; origin not authenticated.",exact=True).wait_for()
                assert await page.get_by_text("Local historical record",exact=True).count()==4
                assert await page.get_by_text("Withheld",exact=True).count()>=4
                async with page.expect_download() as dl:await page.get_by_role("button",name="Export original ECB CSV").click()
                assert (await (await dl.value).path()).read_bytes()==local
                async with page.expect_download() as dl:await page.get_by_role("button",name="Export provenance receipt").click()
                imported=json.loads((await (await dl.value).path()).read_bytes())
                assert imported["mode"]=="local_pinned_csv" and imported["sha256"]==hashlib.sha256(local).hexdigest()
                local_hash=imported["sha256"]
                assert len(requests)==2, "Local import unexpectedly made a source request"
                # Same holiday observation after the grace expires: withhold.
                state["mode"]="ok"
                await page.clock.set_fixed_time(datetime(2027,1,4,15,30,tzinfo=timezone.utc))
                await page.reload(wait_until="networkidle")
                assert len(requests)==2
                await button.click()
                await page.get_by_text("ECB response checked locally.",exact=True).wait_for()
                assert await page.get_by_text("Scheduled update not observed",exact=True).count()==4
                assert await page.get_by_text("Withheld",exact=True).count()>=4
                # Real-date-labelled *generated* next publication becomes available.
                source=fixture("2027-01-04")
                await page.reload(wait_until="networkidle")
                assert len(requests)==3
                await button.click()
                await page.get_by_text("ECB response checked locally.",exact=True).wait_for()
                assert await page.get_by_text("Dated reference",exact=True).count()==4
                assert await page.get_by_text("1.1234",exact=True).count()>=1
                assert len(requests)==4
            assert not errors and not other,(errors,other)
            result.append({"viewport":[width,height],"requests":len(requests),"sha256":receipt["sha256"],"bytes":len(raw),"actual_provider":args.actual,"actual_local_file":bool(args.actual_file),"local_import_sha256":local_hash,"calendar_regression":not args.actual,"passed":True})
            await ctx.close()
        await browser.close()
        return result

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--base",default="/")
    parser.add_argument("--chromium")
    parser.add_argument("--actual",action="store_true")
    parser.add_argument("--actual-file",type=Path)
    parser.add_argument("--system-proxy",action="store_true")
    parser.add_argument("--screenshot")
    parser.add_argument("--receipt",type=Path,required=True)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="qa-ecb-") as directory:
        root=Path(directory)
        if args.base=="/":root=WEB/"out"
        else:
            dest=root/args.base.strip("/")
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.symlink_to((WEB/"out").resolve(),target_is_directory=True)
        Handler.base=args.base
        with ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=str(root))) as server:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            try:
                rows=asyncio.run(go(args,f"http://127.0.0.1:{server.server_port}"))
                args.receipt.write_text(json.dumps(rows,indent=2)+"\n")
                print(json.dumps(rows))
            finally:server.shutdown()
