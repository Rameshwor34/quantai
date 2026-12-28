"""Exploratory same-position glyph/background contrast sampling.

Use a full browser_accessibility.py receipt as the selector register. This is
a bounded diagnostic on eligible text-only leaves, not WCAG conformance or
a replacement for human review. Requires pinned Playwright and Pillow.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import io
import json
import re
import tempfile
import threading
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from browser_navigation import WEB, Handler
from PIL import Image
from playwright.async_api import async_playwright

ROUTES = ("/", "/evidence/", "/method/", "/risk/", "/paper/", "/project-launcher/")
READY = {
    "/method/": ("Research question", "Dataset register"),
    "/evidence/": ("Is the data genuine?",),
    "/risk/": ("Fitted method comparison",),
    "/paper/": ("Verified synthetic result",),
}
META = """e => {
  const s=getComputedStyle(e),r=e.getBoundingClientRect();
  let safe=true;
  for(let x=e;x;x=x.parentElement){
    const c=getComputedStyle(x);
    if(c.opacity!=='1'||c.mixBlendMode!=='normal'||c.filter!=='none')safe=false;
  }
  return {
    inMain:!!e.closest('#content'),inTable:!!e.closest('table'),
    text:e.innerText?.trim(),childCount:e.children.length,fg:s.color,
    fontSize:parseFloat(s.fontSize),fontWeight:parseInt(s.fontWeight),
    textShadow:s.textShadow,fill:s.webkitTextFillColor,backgroundImage:s.backgroundImage,
    borderWidth:s.borderTopWidth,outlineStyle:s.outlineStyle,
    before:getComputedStyle(e,'::before').content,after:getComputedStyle(e,'::after').content,
    width:r.width,height:r.height,safe,inlineStyle:e.getAttribute('style')
  };
}"""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def luminance(rgb):
    linear = [x / 255 for x in rgb]
    return sum((x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4) * w
               for x, w in zip(linear, (.2126, .7152, .0722), strict=True))


def contrast(a, b):
    low, high = sorted((luminance(a), luminance(b)))
    return (high + .05) / (low + .05)


def parse_rgb(value):
    values = re.findall(r"[\d.]+", value)
    if not value.startswith(("rgb(", "rgba(")) or len(values) not in (3, 4):
        return None
    rgb = tuple(map(float, values[:3]))
    alpha = float(values[3]) if len(values) == 4 else 1.0
    if not all(0 <= x <= 255 for x in rgb) or not 0 < alpha <= 1:
        return None
    return rgb, alpha


def eligible(meta, section):
    if section == "header" and meta["inMain"]:
        return False
    if section in ("content", "table") and not meta["inMain"]:
        return False
    if section == "table" and not meta["inTable"]:
        return False
    return (meta["safe"] and not meta["childCount"] and meta["text"]
            and 3 <= len(meta["text"]) <= 180
            and meta["textShadow"] == "none" and meta["fill"] == meta["fg"]
            and meta["backgroundImage"] == "none" and meta["borderWidth"] == "0px"
            and meta["outlineStyle"] == "none"
            and meta["before"] in ("none", "normal") and meta["after"] in ("none", "normal")
            and 8 <= meta["width"] <= 1000 and 8 <= meta["height"] <= 160)


async def capture(loc, meta, target, path, width, color):
    await loc.scroll_into_view_if_needed(timeout=15000)
    if not await loc.evaluate("""e=>{let r=e.getBoundingClientRect(),x=r.x+r.width/2,
      y=r.y+r.height/2,a=document.elementFromPoint(x,y);return a===e||e.contains(a)}"""):
        return None
    normal_bytes = await loc.screenshot(animations="disabled", caret="hide", timeout=15000)
    try:
        await loc.evaluate("e=>e.style.setProperty('color','transparent','important')")
        background_bytes = await loc.screenshot(animations="disabled", caret="hide", timeout=15000)
    finally:
        await loc.evaluate("(e,old)=>old===null?e.removeAttribute('style'):e.setAttribute('style',old)",
                           meta["inlineStyle"])
    with Image.open(io.BytesIO(normal_bytes)) as im, Image.open(io.BytesIO(background_bytes)) as bg:
        if im.size != bg.size:
            return None
        size = im.size
        normal = list(im.convert("RGB").get_flattened_data())
        back = list(bg.convert("RGB").get_flattened_data())
    changed = [px for a, px in zip(normal, back, strict=True)
               if max(abs(x - y) for x, y in zip(a, px, strict=True)) > 3]
    # Reject negligible differences and likely non-text/background changes.
    if len(changed) < 3 or len(changed) > len(back) * .65:
        return None
    fg, alpha = color
    ratios = [contrast(tuple(alpha * x + (1 - alpha) * y for x, y in zip(fg, px, strict=True)), px)
              for px in changed]
    threshold = 3 if meta["fontSize"] >= 24 or (
        meta["fontWeight"] >= 700 and meta["fontSize"] >= 56 / 3) else 4.5
    minimum = min(ratios)
    return {"route":path,"width":width,"target":target,"text":meta["text"],
            "foreground":meta["fg"],"font_size_css_px":meta["fontSize"],"font_weight":meta["fontWeight"],
            "changed_pixels":len(changed),"paint_sample_width_height":list(size),"threshold":threshold,
            "min_sampled_glyph_background_contrast":minimum,"max_sampled_glyph_background_contrast":max(ratios),
            "passed_sample":minimum>=threshold,"normal_png_sha256":sha256(normal_bytes),
            "background_png_sha256":sha256(background_bytes)}


async def run(args, origin, reference):
    records, skipped, coverage = [], [], []
    async with async_playwright() as a:
        browser = await a.chromium.launch(executable_path=args.chromium)
        for width in (390, 1440):
            context = await browser.new_context(
                viewport={"width":width,"height":844 if width==390 else 960},
                is_mobile=width==390,has_touch=width==390,reduced_motion="reduce",service_workers="block")
            async def local(route):
                if urlsplit(route.request.url).netloc == urlsplit(origin).netloc:
                    await route.continue_()
                else:
                    await route.abort()
            await context.route("**/*",local)
            for path in args.routes:
                row = next(x for x in reference["records"] if x["route"]==path
                           and x["width"]==width and x["state"]=="loaded")
                page = await context.new_page()
                await page.goto(origin+args.base+path.lstrip("/"),wait_until="load")
                for heading in READY.get(path,()):
                    await page.get_by_role("heading",name=heading,exact=True).wait_for(timeout=60000)
                await page.wait_for_load_state("networkidle")
                targets = [n["target"][0] for v in row.get("incomplete",[]) if v["id"]=="color-contrast"
                           for n in v["nodes"] if len(n["target"])==1]
                styles = set()
                accepted = 0
                for target in targets:
                    if accepted >= args.max_per_route:
                        break
                    loc = page.locator(target)
                    try:
                        if await loc.count()!=1 or not await loc.is_visible():
                            continue
                        meta=await loc.evaluate(META)
                        if not eligible(meta,args.section):
                            continue
                        color=parse_rgb(meta["fg"])
                        key=(meta["fg"],meta["fontSize"],meta["fontWeight"])
                        if color is None or key in styles:
                            continue
                        result=await capture(loc,meta,target,path,width,color)
                        if result is None:
                            continue
                        records.append(result)
                        accepted+=1
                        styles.add(key)
                        print(path,width,meta["text"][:40],result["min_sampled_glyph_background_contrast"],
                              result["threshold"],result["passed_sample"],flush=True)
                    except Exception as e:
                        skipped.append({"route":path,"width":width,"target":target,"error":str(e)[:500]})
                coverage.append({"route":path,"width":width,"axe_incomplete_selectors":len(targets),
                                 "accepted_samples":accepted})
                await page.close()
            await context.close()
        version=browser.version
        await browser.close()
    return {"schema":"quantai-bounded-contrast-sample-v1","base":args.base,"chromium":version,
            "section":args.section,"reference_axe_receipt_sha256":sha256(args.axe_receipt.read_bytes()),
            "scope":"Exploratory eligible leaf-text sampling using same-position painted background and computed foreground. "
                    "Only changed-pixel locations counted; complex or occluded instances excluded. "
                    "Not a complete gradient audit or WCAG conformance certification.",
            "reference":"https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum",
            "records":records,"coverage":coverage,"skipped_execution_errors":skipped}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base",default="/")
    p.add_argument("--out",type=Path,default=WEB/"out")
    p.add_argument("--axe-receipt",type=Path,required=True)
    p.add_argument("--chromium",required=True)
    p.add_argument("--receipt",type=Path,required=True)
    p.add_argument("--section",choices=("header","content","table"),default="content")
    p.add_argument("--routes",nargs="+",default=list(ROUTES))
    p.add_argument("--max-per-route",type=int,default=3)
    args=p.parse_args()
    if not re.fullmatch(r"/(?:[A-Za-z0-9_-]+/)*",args.base) or args.max_per_route<1:
        p.error("invalid base or sample count")
    reference=json.loads(args.axe_receipt.read_bytes())
    if reference.get("base")!=args.base:
        p.error("reference axe receipt must use the same base")
    Handler.base=args.base
    with tempfile.TemporaryDirectory(prefix="quantai-contrast-") as tmp:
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
                result=asyncio.run(run(args,f"http://127.0.0.1:{server.server_port}",reference))
            finally:
                server.shutdown()
    args.receipt.write_text(json.dumps(result,indent=2)+"\n")
    rows=result["records"]
    print(f"{sum(r['passed_sample'] for r in rows)}/{len(rows)} sampled contrast checks met threshold",flush=True)
    return not rows or any(not r["passed_sample"] for r in rows)


if __name__=="__main__":
    raise SystemExit(main())
