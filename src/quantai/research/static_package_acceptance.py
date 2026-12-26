"""Local static export path/asset acceptance; not browser hydration/security certification."""
from __future__ import annotations

import hashlib
import http.client
import re
import threading
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path, PurePosixPath
from urllib.parse import urljoin, urlsplit

from quantai.paper.model import canonical, strict_json
from quantai.research import private_validation_project as paths
from quantai.research import release_preflight as release
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.npm_lock_audit import git_blob

SCHEMA="quantai-static-package-acceptance-v1"
MAX_FILES=1500
MAX_FILE=16*1024*1024
MAX_TOTAL=64*1024*1024
MAX_RECEIPT=1024*1024
SEGMENT=re.compile(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,127}\Z")
ROUTE=re.compile(r"/(?:[a-z0-9][a-z0-9-]*/)*\Z")
STATIC_EXT={".js",".css",".woff",".woff2",".svg",".png",".ico"}
MIME={".html":"text/html; charset=utf-8",".txt":"text/plain; charset=utf-8",".js":"text/javascript; charset=utf-8",
      ".css":"text/css; charset=utf-8",".json":"application/json",".svg":"image/svg+xml",
      ".png":"image/png",".ico":"image/x-icon",".woff":"font/woff",".woff2":"font/woff2"}
DENIED={"private","secret","secrets","credentials","credential","node_modules","artifacts","src","__pycache__"}
DEVICE=re.compile(r"(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])\Z",re.I)
AUTH=dict.fromkeys(("security_certification","browser_hydration_verified","dynamic_network_absence_verified",
                    "deployment_authorized","external_sharing","commercial_release","actual_orders"),False)
LIMITS=[
    "Exact local static export bytes, committed route declarations and public data receipt only; build revision provenance not independently established.",
    "Static HTML/CSS/SVG loading references and local anchor targets checked; dynamic JavaScript-computed URLs, hydration, API behavior, and runtime requests are not inspected.",
    "HTTPS navigation anchors are counted, not followed; external navigation does not constitute an offline resource dependency.",
    "Filename/type/path exclusions are not a content secret scanner or supply-chain audit.",
    "Loopback local in-memory serving verifies exact GET status, MIME and bytes for packaged paths only, not an actual deployment or production server.",
    "No browser rendering/accessibility conformance, security certificate, external deployment or commercial clearance.",
]


def _sha(blob):
    return hashlib.sha256(blob).hexdigest()


def _must(condition,message):
    if not condition:
        raise ValueError(message)


def _base(value):
    _must(type(value) is str and (value=="" or (value.startswith("/") and not value.endswith("/")
          and all(SEGMENT.fullmatch(x) and "." not in x for x in value[1:].split("/")))),"invalid declared base path")
    return value


def _safe(name):
    _must(type(name) is str and name and len(name)<=512 and not name.startswith("/")
          and all(SEGMENT.fullmatch(p) and not p.endswith(".") and not DEVICE.fullmatch(p.split(".")[0]) and p.casefold() not in DENIED
                  and not p.casefold().startswith(("secret.","credentials.","private.")) for p in name.split("/")),
          "forbidden or unsafe export path")
    return name


def _route_files(routes):
    _must(type(routes) in (list,tuple) and 1<=len(routes)<=100 and len(set(routes))==len(routes)
          and "/" in routes and all(type(x) is str and ROUTE.fullmatch(x) for x in routes),
          "invalid committed route inventory")
    route_html={r:r[1:]+"index.html" for r in routes}
    _must("/404/" not in route_html,"404 is reserved export fallback")
    html=set(route_html.values())|{"404.html","404/index.html"}
    txt={x.removesuffix(".html")+".txt" for x in route_html.values()}
    return route_html,html,txt


def committed_scope(repo,revision):
    raw=git_blob(repo,revision,"apps/web/src/lib/routeCatalog.ts")
    text=raw.decode("utf-8")
    _must("export const ROUTES:readonly Route[]=[" in text and "export const MODE_LABEL" in text,"route catalog structure differs")
    block=text.split("export const ROUTES:readonly Route[]=[",1)[1].split("export const MODE_LABEL",1)[0]
    routes=re.findall(r'\bhref:"([^"]+)"',block)
    _must(len(routes)==block.count("href:"),"unrecognized catalog route syntax")
    _route_files(routes)
    tree=release.inspect_tree(repo,revision)
    pages={("/"+name.removeprefix("apps/web/src/app/").removesuffix("page.tsx"))
           for name in tree if name.startswith("apps/web/src/app/") and name.endswith("/page.tsx")}
    _must(pages==set(routes),"catalog routes differ from committed page sources")
    receipt_raw=git_blob(repo,revision,release.RECEIPT)
    receipt=strict_json(receipt_raw)
    snapshot=release.committed_public_receipt(repo,tree)
    _must(receipt["snapshot_sha256"]==snapshot["snapshot_sha256"],"public data commitment differs")
    return sorted(routes),receipt["files"],{"revision":revision,"route_catalog_sha256":_sha(raw),
                                            "public_receipt_sha256":_sha(receipt_raw),
                                            "public_snapshot_sha256":snapshot["snapshot_sha256"]}


def inventory(root,routes,expected_data):
    root=root.absolute()
    paths._directory(root)
    route_html,html,txt=_route_files(routes)
    allowed_fixed=html|txt|{"icon.svg"}
    expected={f"data/{_safe(name)}":row for name,row in expected_data.items()}
    _must(all(PurePosixPath(name).suffix==".json" for name in expected),"public data path must be JSON")
    files={}
    seen=set()
    directories=set()
    total=0
    for f in root.rglob("*"):
        rel=_safe(f.relative_to(root).as_posix())
        _must(rel.casefold() not in seen,"case-colliding export paths")
        _must(len(seen)<MAX_FILES*3,"export path count exceeds bound")
        seen.add(rel.casefold())
        if f.is_dir():
            paths._directory(f)
            _must(len(directories)<MAX_FILES,"export directory count exceeds bound")
            directories.add(rel)
            _must(any(name.startswith(rel+"/") for name in allowed_fixed|set(expected))
                  or rel in ("_next","_next/static") or rel.startswith("_next/static/")
                  or (rel.startswith("_next/") and rel.count("/")==1),"unexpected export directory")
            continue
        suffix=PurePosixPath(rel).suffix
        _must(rel in allowed_fixed or rel in expected or (rel.startswith("_next/static/") and suffix in STATIC_EXT),
              "unexpected export file/path or type")
        _must(len(files)<MAX_FILES,"export file inventory exceeds bound")
        blob=paths.read_bounded(f,MAX_FILE)
        total+=len(blob)
        _must(total<=MAX_TOTAL,"export exceeds byte budget")
        files[rel]=blob
    _must(allowed_fixed|set(expected)<=set(files),"required route, prefetch, icon or public data missing")
    actual_data={name:{"bytes":len(files[name]),"sha256":_sha(files[name])} for name in expected}
    _must(actual_data==expected,"export public data differs from committed receipt")
    for name in directories:
        if not any(path.startswith(name+"/") for path in files):
            _must(name.startswith("_next/") and name.count("/")==1 and
                  "_next/static/"+name.split("/")[1]+"/_buildManifest.js" in files,"unexpected empty directory")
    return files,route_html,sorted(directories)


class _Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.refs=[]
        self.ids=set()
        self.style=[]
        self.in_style=False
        self.lang=False
        self.title=False
        self.viewport=False

    def handle_starttag(self,tag,attrs):
        d=dict(attrs)
        _must(len(d)==len(attrs),"duplicate HTML attributes")
        _must(tag not in {"base","iframe","object","embed","form"},"unexpected embedded or base-changing HTML tag")
        _must(not (tag=="meta" and (d.get("http-equiv") or "").casefold()=="refresh"),"HTML refresh not admitted")
        if tag=="html":
            self.lang=bool(d.get("lang"))
        if tag=="title":
            self.title=True
        if tag=="meta" and d.get("name")=="viewport":
            self.viewport=True
        if d.get("id"):
            _must(d["id"] not in self.ids,"duplicate local anchor ID")
            self.ids.add(d["id"])
        if tag=="style":
            self.in_style=True
        if d.get("style"):
            self.style.append(d["style"])
        for k in ("src","href","poster","data","action","srcset"):
            if k not in d or not d[k]:
                continue
            val=d[k]
            if k=="srcset":
                # Fixed supported application currently uses no srcset. Reject
                # complex candidate grammar instead of silently missing URLs.
                raise ValueError("srcset requires separate parser review")
            if tag=="a" and k=="href":
                self.refs.append(("anchor",val))
            else:
                self.refs.append(("asset",val))

    def handle_endtag(self,tag):
        if tag=="style":
            self.in_style=False

    def handle_data(self,data):
        if self.in_style:
            self.style.append(data)


CSS_URL=re.compile(r"""url\(\s*(?:"([^"]*)"|'([^']*)'|([^"'()\s]+))\s*\)""",re.I)
CSS_IMPORT=re.compile(r"""@import\s+(?:"([^"]+)"|'([^']+)'|url\([^)]*\))""",re.I)


def _css_refs(text):
    # Deliberately bounded syntax subset. CSS escapes/variable URL generation
    # cannot be treated as resolved dependencies; unsupported explicit syntax fails.
    matches=list(CSS_URL.finditer(text))
    _must(len(matches)==len(re.findall(r"\burl\(",text,re.I)),"unsupported CSS URL syntax")
    imports=list(CSS_IMPORT.finditer(text))
    _must(len(imports)==len(re.findall(r"@import\b",text,re.I)),"unsupported CSS import syntax")
    out=[next(x for x in m.groups() if x is not None) for m in matches]
    out.extend(next(x for x in m.groups() if x is not None) for m in imports if any(x is not None for x in m.groups()))
    return out


def _svg_refs(blob):
    _must(not re.search(rb"<!\s*(?:DOCTYPE|ENTITY)",blob,re.I),"SVG entity declarations not admitted")
    root=ET.fromstring(blob)
    out=[]
    for el in root.iter():
        tag=el.tag.split("}")[-1]
        _must(tag not in ("script","foreignObject"),"active SVG content not admitted")
        for key,value in el.attrib.items():
            name=key.split("}")[-1]
            _must(not name.lower().startswith("on"),"SVG event handler not admitted")
            if name in ("href","src"):
                if not value.startswith("#"):
                    out.append(value)
            if "url(" in value.lower():
                out.extend(v for v in _css_refs(value) if not v.startswith("#"))
        if tag=="style" and el.text:
            out.extend(v for v in _css_refs(el.text) if not v.startswith("#"))
    return out


def _page_url(base,rel):
    if rel.endswith("index.html"):
        return base+"/"+rel.removesuffix("index.html")
    return base+"/"+rel


def _target(url,current,base,kind,files,ids):
    _must(type(url) is str and 0<len(url)<=4096 and not any(ord(x)<32 for x in url)
          and "\\" not in url,"unsafe static reference")
    u=urlsplit(url)
    if u.scheme or u.netloc or url.startswith("//"):
        _must(kind=="anchor" and u.scheme=="https" and bool(u.netloc) and not u.username and not u.password,
              "unexpected remote asset or unsafe navigation")
        return None
    _must("%" not in u.path and "//" not in u.path,"encoded or ambiguous path rejected")
    origin="http://static.invalid"
    dst=urlsplit(urljoin(origin+current,url))
    _must(dst.netloc=="static.invalid" and dst.path.startswith(base+"/"),"reference outside declared base path")
    rel=dst.path[len(base)+1:]
    if dst.path.endswith("/"):
        rel+="index.html"
    _safe(rel)
    _must(rel in files,"missing exact packaged reference")
    if kind=="anchor" and dst.fragment:
        _must(rel in ids and dst.fragment in ids[rel],"missing local anchor target")
    return rel


def graph(files,base,route_html):
    ids={}
    pages={}
    ext=0
    for name,blob in sorted(files.items()):
        if name.endswith(".html"):
            page=_Page()
            page.feed(blob.decode("utf-8"))
            page.close()
            _must(page.lang and page.title and page.viewport,"HTML page lacks static lang/title/viewport")
            pages[name]=page
            ids[name]=page.ids
    edges={}
    for name,page in pages.items():
        targets=set()
        assets=set()
        current=_page_url(base,name)
        refs=[*page.refs,*(("asset",v) for txt in page.style for v in _css_refs(txt))]
        for kind,url in refs:
            dest=_target(url,current,base,kind,files,ids)
            if dest is None:
                ext+=1
            else:
                targets.add(dest)
                if kind=="asset":
                    assets.add(dest)
        if name in set(route_html.values()):
            _must(any(x.startswith("_next/static/") and x.endswith(".js") for x in assets)
                  and any(x.startswith("_next/static/") and x.endswith(".css") for x in assets),
                  "route missing declared Next JS/CSS dependencies")
        edges[name]=sorted(targets)
    for name,blob in files.items():
        if name.endswith(".css"):
            refs=_css_refs(blob.decode("utf-8"))
        elif name.endswith(".svg"):
            refs=_svg_refs(blob)
        else:
            continue
        edges[name]=sorted({_target(v,base+"/"+name,base,"asset",files,ids) for v in refs})
    reached=set()
    pending=[route_html["/"]]
    while pending:
        name=pending.pop()
        if name not in reached:
            reached.add(name)
            pending.extend(edges.get(name,[]))
    _must(set(route_html.values())<=reached,"catalog route not reachable from home static navigation")
    return edges,ext


def loopback(files,base,route_html):
    # Serve exact in-memory admitted bytes, not arbitrary filesystem paths.
    routes={base+r:filename for r,filename in route_html.items()}
    routes.update({base+"/"+name:name for name in files})
    routes[base+"/404/"]="404/index.html"

    class Handler(BaseHTTPRequestHandler):
        protocol_version="HTTP/1.1"
        def log_message(self,*args):
            pass
        def do_GET(self):  # noqa: N802
            path=urlsplit(self.path).path
            name=routes.get(path)
            if name is None:
                raw=b""
                self.send_response(404)
                media="text/plain"
            else:
                raw=files[name]
                self.send_response(200)
                media=MIME[PurePosixPath(name).suffix]
            self.send_header("Content-Type",media)
            self.send_header("Content-Length",str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    server=HTTPServer(("127.0.0.1",0),Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    conn=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=5)
    try:
        for url,name in sorted(routes.items()):
            conn.request("GET",url)
            response=conn.getresponse()
            _must(response.status==200 and response.getheader("Content-Type")==MIME[PurePosixPath(name).suffix]
                  and response.read()==files[name],"loopback packaged path mismatch")
        for url in (base+"/missing-path",base+"/.git/config",base+"/_next/",base+"/../secret"):
            conn.request("GET",url)
            response=conn.getresponse()
            _must(response.status==404 and response.read()==b"","unexpected loopback path accepted")
    finally:
        conn.close()
        server.shutdown()
        server.server_close()
        thread.join(5)
    return {"exact_get_checks":len(routes),"missing_or_disallowed_path_checks":4,
            "scope":"isolated_loopback_in_memory_get_only"}


def compose(root:Path,repo:Path,revision:str,base_path:str):
    base=_base(base_path)
    routes,expected,source=committed_scope(repo,revision)
    files,route_html,directories=inventory(root,routes,expected)
    edges,external=graph(files,base,route_html)
    serving=loopback(files,base,route_html)
    # Detect mid-review changes without persisting the build itself.
    reread,_,reread_dirs=inventory(root,routes,expected)
    _must(reread==files and reread_dirs==directories,"static export changed during acceptance")
    members={k:{"bytes":len(v),"sha256":_sha(v)} for k,v in sorted(files.items())}
    body={"schema":SCHEMA,"scope":"local_static_package_path_acceptance_only","base_path":base,
          "committed_scope":source,"file_count":len(files),"logical_bytes":sum(len(v) for v in files.values()),
          "inventory":members,"directories":directories,"route_html":route_html,"static_reference_graph":edges,
          "external_https_navigation_occurrences_not_followed":external,
          "direct_remote_loading_references_admitted":0,"loopback":serving,
          "authorization":dict(AUTH),"limitations":LIMITS}
    raw=canonical({**body,"content_sha256":_sha(canonical(body))})+b"\n"
    _must(len(raw)<=MAX_RECEIPT,"acceptance receipt exceeds bound")
    return raw


def create(output:Path,*args):
    output=paths._checked_local_path(output,exists=False)
    paths._filename(output.name,{"json"})
    if output.is_relative_to(paths.ROOT):
        _must(output.relative_to(paths.ROOT).parts[0]=="artifacts","output must be ignored artifact")
    raw=compose(*args)
    write_receipt(output,raw)
    _must(paths.read_bounded(output,MAX_RECEIPT)==raw,"receipt readback mismatch")
    return {"verified":True,"receipt_sha256":_sha(raw),"security_certification":False,"deployment_authorized":False}


def verify(output:Path,expected:str,*args):
    raw=paths._read_pin(output,expected,MAX_RECEIPT)
    _must(raw==compose(*args),"static acceptance receipt differs from recomposition")
    return {"verified":True,"receipt_sha256":expected,"security_certification":False,"deployment_authorized":False}
