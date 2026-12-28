"""CI-only real WebView2 navigation smoke; never enable debug transport in a release app."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

LOCAL_HOST = "tauri.localhost"


def require(ok, reason):
    if not ok:
        raise AssertionError(reason)


def describe_targets(targets):
    """Keep target classes only; no titles, IDs, query strings or debugger URLs."""
    require(isinstance(targets,list),"unexpected WebView2 target response")
    rows=[]
    for t in targets:
        require(isinstance(t,dict),"unexpected WebView2 target entry")
        u=urlsplit(t.get("url",""))
        rows.append({"type":str(t.get("type","unknown"))[:30],"scheme":u.scheme,
                     "origin":"quantai-local" if u.hostname==LOCAL_HOST else "loopback" if u.hostname in ("localhost","127.0.0.1") else "other",
                     "local_path":u.path[:100] if u.hostname==LOCAL_HOST else None})
    return rows


def native_trace(log):
    """Only explicitly opt-in native trace lines, not arbitrary child environment/logs."""
    return [line[:200] for line in log.read_text(encoding="utf-8",errors="replace").splitlines() if line.startswith("QUANTAI_CI ")][-20:]


def retry_owned_profile_cleanup(path: Path, attempts=6, delay_seconds=.5):
    """Wait for transient WebView2 file locks, never kill or inspect unrelated processes."""
    require(path.name.startswith("quantai-webview-ci-") and
            path.parent.resolve()==Path(tempfile.gettempdir()).resolve() and not path.is_symlink(),
            "refusing cleanup outside the owned CI profile directory")
    last_error=None
    for attempt in range(1,attempts+1):
        if not path.exists():
            return {"state":"complete","attempts":attempt-1,"last_error":last_error}
        try:
            shutil.rmtree(path)
        except OSError as exc:
            last_error=type(exc).__name__
        if not path.exists():
            return {"state":"complete","attempts":attempt,"last_error":last_error}
        if attempt<attempts:
            time.sleep(delay_seconds)
    return {"state":"incomplete","attempts":attempts,"last_error":last_error}


def free_loopback_port():
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1",0))
        return listener.getsockname()[1]


async def verify(page, route, heading, out, label):
    await page.get_by_role("heading",name=heading,exact=True).first.wait_for(state="visible",timeout=20000)
    await page.wait_for_function("document.querySelector('#content')?.innerText.trim().length > 150",timeout=15000)
    actual=urlsplit(page.url)
    require(actual.hostname=="tauri.localhost" and actual.path.rstrip("/")==route.rstrip("/"),"unexpected native destination")
    info=await page.evaluate("""() => ({contentLength:document.querySelector('#content').innerText.trim().length,
        scrollWidth:document.documentElement.scrollWidth, viewport:innerWidth, recovery:!!document.querySelector('[data-route-state]')})""")
    require(not info["recovery"] and info["scrollWidth"]<=info["viewport"]+2,"native route recovery or overflow")
    png=out/f"native-windows-{label}.png"
    await page.screenshot(path=str(png))
    return {"route":actual.path,"heading":heading,**info,"screenshot_sha256":hashlib.sha256(png.read_bytes()).hexdigest()}


async def run(exe: Path, out: Path):
    require(os.name=="nt" and os.environ.get("CI"),"native runtime smoke is restricted to a Windows CI preview runner")
    from playwright.async_api import async_playwright

    env={**os.environ}
    port=free_loopback_port()
    endpoint=f"http://127.0.0.1:{port}"
    with tempfile.TemporaryDirectory(prefix="quantai-webview-ci-",ignore_cleanup_errors=True) as temp:
        # Temporary isolated profile and localhost-only CDP, set for this child process only.
        env["QUANTAI_NATIVE_CI_TRACE"]="1"
        env["WEBVIEW2_USER_DATA_FOLDER"]=str(Path(temp)/"profile")
        env["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"]=f"--remote-debugging-port={port} --remote-debugging-address=127.0.0.1"
        log=Path(temp)/"launch.log"
        with log.open("wb") as stream:
            process=subprocess.Popen([str(exe.resolve())],env=env,stdout=stream,stderr=subprocess.STDOUT,cwd=exe.resolve().parent)
            checks=[]
            diagnostics={"endpoint_responses":0,"last_target_classes":[],"last_endpoint_error":None}
            result={"schema":"quantai-windows-runtime-smoke-v1","passed":False,"checks":checks,"diagnostics":diagnostics}
            # No inherited HTTP proxy for a local debugging endpoint.
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            try:
                started=time.monotonic()
                while time.monotonic()-started<90:
                    require(process.poll() is None,"native executable exited before WebView2 became available")
                    try:
                        with opener.open(endpoint+"/json/list",timeout=2) as response:  # noqa: S310 - explicit loopback
                            targets=json.load(response)
                        diagnostics["endpoint_responses"]+=1
                        diagnostics["last_target_classes"]=describe_targets(targets)
                        diagnostics["last_endpoint_error"]=None
                        if any(t["origin"]=="quantai-local" for t in diagnostics["last_target_classes"]):
                            break
                    except (OSError,ValueError) as e:
                        diagnostics["last_endpoint_error"]=type(e).__name__
                    await asyncio.sleep(.6)
                else:
                    raise RuntimeError("no QuantAI local WebView2 target after bounded startup wait")
                async with async_playwright() as pw:
                    browser=await pw.chromium.connect_over_cdp(endpoint,timeout=15000)
                    try:
                        pages=[p for c in browser.contexts for p in c.pages if urlsplit(p.url).hostname=="tauri.localhost"]
                        require(len(pages)==1,"expected exactly one local QuantAI WebView2 target")
                        page=pages[0]
                        errors=[]
                        external=[]
                        page.on("pageerror",lambda e:errors.append(str(e)[:300]))
                        page.on("request",lambda r:external.append(urlsplit(r.url).hostname) if urlsplit(r.url).scheme in ("http","https") and urlsplit(r.url).hostname!="tauri.localhost" else None)
                        checks.append(await verify(page,"/","Backtest Lab",out,"home"))
                        await page.get_by_role("link",name="Start guided rehearsal",exact=True).click()
                        checks.append(await verify(page,"/demo-tour/","Guided Rehearsal",out,"guided"))
                        await page.get_by_role("button",name="Run next step",exact=True).click()
                        await page.get_by_text("1 of 10 steps executed",exact=False).wait_for(timeout=20000)
                        # Real native click through the shared menu; no external browser navigation.
                        button=page.get_by_role("button",name="Find a tool")
                        if not await button.is_visible():
                            button=page.get_by_role("button",name="Toggle navigation")
                        await button.click()
                        await page.locator("#tool-search").fill("Project Launcher")
                        link=page.locator('a[data-directory-link="true"][href="/project-launcher/"]')
                        await link.click()
                        checks.append(await verify(page,"/project-launcher/","Project Launcher",out,"project"))
                        await page.get_by_role("button",name="Run generated examples",exact=True).click()
                        await page.get_by_text("Generated sample identity confirmed",exact=False).wait_for(timeout=20000)
                        checks.append(await verify(page,"/project-launcher/","Project Launcher",out,"project-result"))
                        # A direct native WebView reload must preserve the route, not a stale result.
                        await page.reload(wait_until="load")
                        checks.append(await verify(page,"/project-launcher/","Project Launcher",out,"reloaded"))
                        await page.get_by_text("No completed project.",exact=False).wait_for(timeout=10000)
                        require(not errors,"WebView2 post-attach JavaScript error")
                        require(not external,"native preview attempted non-local HTTP request")
                        result.update(passed=True,generated_workflows=2,nonlocal_http_requests=0,
                                      scope="CI debug WebView2 app, locally staged synthetic inputs; no physical-device or signed release claim. JavaScript errors prior to CDP attachment are not observed.")
                    finally:
                        await browser.close()
            except Exception as e:
                result.update(passed=False,error=str(e)[:1500])
            finally:
                diagnostics["process_returncode_before_cleanup"]=process.poll()
                if process.poll() is None:
                    # Only this ephemeral preview's child process tree.
                    subprocess.run(["taskkill","/PID",str(process.pid),"/T","/F"],capture_output=True,check=False)
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=10)
            diagnostics["process_returncode_after_cleanup"]=process.poll()
            stream.flush()
        diagnostics["native_trace"]=native_trace(log)
    cleanup=retry_owned_profile_cleanup(Path(temp))
    diagnostics["profile_cleanup"]=cleanup["state"]
    diagnostics["profile_cleanup_retry"]=cleanup
    if diagnostics["profile_cleanup"]!="complete":
        result.update(passed=False,cleanup_error="temporary CI WebView2 profile remains after cleanup")
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    result=asyncio.run(run(args.exe,args.out))
    raw=json.dumps(result,indent=2)+"\n"
    (args.out/"native-windows-runtime-receipt.json").write_text(raw,encoding="utf-8")
    print(raw,end="")
    return not result["passed"]


if __name__=="__main__":
    raise SystemExit(main())
