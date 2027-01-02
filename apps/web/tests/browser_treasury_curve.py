"""Private local Treasury curve workflow, generated fixtures unless --actual-file."""
import argparse
import asyncio
import hashlib
import json
import threading
import tempfile
from datetime import datetime, timezone
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from xml.etree import ElementTree as ET

from playwright.async_api import async_playwright
from browser_navigation import WEB, Handler

ATOM="http://www.w3.org/2005/Atom"
DATA="http://schemas.microsoft.com/ado/2007/08/dataservices"
META="http://schemas.microsoft.com/ado/2007/08/dataservices/metadata"
SERIES="https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml-item?data=daily_treasury_yield_curve"
FIELDS=["BC_1MONTH","BC_1_5MONTH","BC_2MONTH","BC_3MONTH","BC_4MONTH","BC_6MONTH","BC_1YEAR","BC_2YEAR","BC_3YEAR","BC_5YEAR","BC_7YEAR","BC_10YEAR","BC_20YEAR","BC_30YEAR","BC_30YEARDISPLAY"]

def fixture():
    entries=[]
    for i, day in enumerate(["2026-12-29","2026-12-30"],1):
        fields="".join(f'<d:{k} m:type="Edm.Double">{3+i/10:.2f}</d:{k}>' for k in FIELDS if k not in {"BC_2YEAR","BC_10YEAR","BC_1_5MONTH"})
        fields+=f'<d:BC_2YEAR m:type="Edm.Double">{3+i/10:.2f}</d:BC_2YEAR><d:BC_10YEAR m:type="Edm.Double">{4+i/10:.2f}</d:BC_10YEAR>'
        entries.append(f'<entry><id>{SERIES}&amp;id={i}</id><content type="application/xml"><m:properties><d:Id m:type="Edm.Int32">{i}</d:Id><d:NEW_DATE m:type="Edm.DateTime">{day}T00:00:00</d:NEW_DATE>{fields}</m:properties></content></entry>')
    return (f'<?xml version="1.0" encoding="utf-8"?><feed xmlns="{ATOM}" xmlns:d="{DATA}" xmlns:m="{META}"><title>DailyTreasuryYieldCurveRateData</title><id>{SERIES}</id><link rel="self"/>{"".join(entries)}</feed>').encode()

def oracle(raw):
    root=ET.fromstring(raw)
    result=[]
    for entry in root.findall(f"{{{ATOM}}}entry"):
        props=entry.find(f"{{{ATOM}}}content/{{{META}}}properties")
        fields={e.tag.split("}")[1]:e.text for e in props}
        from decimal import Decimal
        ticks=[int(Decimal(fields[k])*100) if k in fields else None for k in FIELDS[:-1]]
        result.append((fields["NEW_DATE"][:10],ticks[11]-ticks[7],ticks))
    return sorted(result)

async def run(args,origin):
    raw=args.actual_file.read_bytes() if args.actual_file else fixture()
    expected=oracle(raw)
    async with async_playwright() as p:
        opts={"headless":True,"args":["--disable-dev-shm-usage"]}
        if args.chromium:opts["executable_path"]=args.chromium
        browser=await p.chromium.launch(**opts)
        receipts=[]
        for width,height in [(320,568),(390,844),(1440,960)]:
            ctx=await browser.new_context(viewport={"width":width,"height":height})
            page=await ctx.new_page()
            await page.clock.set_fixed_time(datetime(2026,12,31,16,tzinfo=timezone.utc))
            errors=[];external=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.on("request",lambda r:external.append(r.url) if not r.url.startswith(origin) and not r.url.startswith(("data:","blob:")) else None)
            await page.goto(origin+args.base+"market-terminal/",wait_until="networkidle")
            file=page.get_by_label("Treasury XML file",exact=True)
            pin=page.get_by_label("Independent Treasury XML SHA-256",exact=True)
            rights=page.get_by_text("I am authorized to review this file privately",exact=False)
            button=page.get_by_role("button",name="Review pinned Treasury XML",exact=True)
            async def load(data,digest=None):
                await file.set_input_files({"name":"curve.xml","mimeType":"application/xml","buffer":data})
                await pin.fill(digest or hashlib.sha256(data).hexdigest())
                assert await button.is_disabled()
                await rights.click()
                await button.click()
            await load(raw,"0"*64)
            await page.get_by_role("alert").filter(has_text="digest mismatch").wait_for()
            await pin.fill(hashlib.sha256(raw).hexdigest())
            await rights.click()
            await button.click()
            await page.get_by_text("Treasury format and file digest checked; origin unverified.",exact=True).wait_for()
            assert await page.get_by_text(f"{len(expected)} observed date labels",exact=False).count()==1
            assert await page.get_by_label("Treasury curve date").input_value()==str(len(expected)-1)
            assert await page.get_by_text(f"10-year minus 2-year:",exact=False).count()==1
            assert await page.get_by_text(("+" if expected[-1][1]>0 else "")+str(expected[-1][1])+" bp",exact=True).count()>=1
            async def check_cells(a,b):
                def fmt(v):return "Missing" if v is None else f"{v//100}.{v%100:02d}%"
                body=page.get_by_label("Treasury yield comparison table").locator("tbody tr")
                assert await body.count()==14
                for i,(va,vb) in enumerate(zip(a[2],b[2])):
                    delta=None if va is None or vb is None else va-vb
                    expected_cells=[fmt(va),fmt(vb),"Missing" if delta is None else f"{delta:+d} bp" if delta else "0 bp"]
                    assert await body.nth(i).locator("td").all_inner_texts()==expected_cells
            await check_cells(expected[-1],expected[-2])
            await page.get_by_label("Treasury curve date").select_option("0")
            assert await page.get_by_text(("+" if expected[0][1]>0 else "")+str(expected[0][1])+" bp",exact=True).count()>=1
            await check_cells(expected[0],expected[-2])
            await page.get_by_label("Treasury comparison date").select_option(str(len(expected)-1))
            await check_cells(expected[0],expected[-1])
            assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
            if not args.actual_file:
                assert await page.get_by_role("row").filter(has_text="1.5 mo").get_by_text("Missing",exact=True).count()==3
                hostile=[
                    (raw.replace(b"<feed ",b"<!DOCTYPE feed [<!ENTITY x SYSTEM 'https://example.invalid/leak'>]><feed "), "DTD"),
                    (raw.replace(b"DailyTreasuryYieldCurveRateData",b"OtherRateData"),"Wrong Treasury source"),
                    (raw.replace(b'<d:BC_30YEARDISPLAY m:type="Edm.Double">3.20',b'<d:BC_30YEARDISPLAY m:type="Edm.Double">3.21'),"30-year display"),
                    (raw.replace(b"2026-12-30T00:00:00",b"2026-12-29T00:00:00"),"Duplicate quote date"),
                    (raw.replace(b"2026-12-30T00:00:00",b"2027-01-04T00:00:00"),"wrong-year quote date"),
                    (raw.replace(b'<d:BC_2YEAR m:type="Edm.Double">3.20',b'<d:BC_2YEAR m:type="Edm.Double">3.203'),"yield precision"),
                    (raw.replace(b'<link rel="self"/>',b'<link rel="self"/><link rel="next"/>'),"Paged"),
                ]
                for data,msg in hostile:
                    assert data!=raw
                    await load(data)
                    await page.get_by_role("alert").filter(has_text=msg).wait_for()
                    assert not await page.get_by_label("Treasury curve date").count()
            await page.get_by_role("button",name="Clear Treasury review",exact=True).click()
            await page.get_by_text("No Treasury file reviewed.",exact=True).wait_for()
            assert not await page.get_by_label("Treasury curve date").count()
            assert not errors and not external,(errors,external)
            receipts.append({"viewport":[width,height],"sha256":hashlib.sha256(raw).hexdigest(),"date_labels":len(expected),"hostile_controls":0 if args.actual_file else 7,"actual_local_file":bool(args.actual_file),"external_requests":len(external),"passed":True})
            await ctx.close()
        await browser.close()
    return receipts

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--base",default="/")
    parser.add_argument("--chromium")
    parser.add_argument("--actual-file",type=Path)
    parser.add_argument("--receipt",type=Path,required=True)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="qa-treasury-") as directory:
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
                rows=asyncio.run(run(args,f"http://127.0.0.1:{server.server_port}"))
                args.receipt.write_text(json.dumps(rows,indent=2)+"\n")
                print(json.dumps(rows))
            finally:server.shutdown()
