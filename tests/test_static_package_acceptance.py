"""Static package graph and loopback acceptance negative controls."""
from __future__ import annotations

import json

import pytest

from quantai.research import static_package_acceptance as audit

BASE="/quantai/app"
ROUTES=["/","/risk/"]
DATA=b'{"synthetic":true}'
EXPECTED={"index.json":{"bytes":len(DATA),"sha256":audit._sha(DATA)}}


def page(anchor="",extra=""):
    return ('<!doctype html><html lang="en"><head><title>Demo</title>'
            '<meta name="viewport" content="width=device-width">'
            '<script src="'+BASE+'/_next/static/chunk.js"></script>'
            '<link rel="stylesheet" href="'+BASE+'/_next/static/style.css">'+extra+
            '</head><body><main id="content">'+anchor+'</main></body></html>').encode()


def fixture(root):
    files={"index.html":page('<a href="'+BASE+'/risk/#content">risk</a><a href="https://example.invalid/">doc</a>'),
           "risk/index.html":page('<a href="'+BASE+'/">home</a>'),
           "404.html":page(),"404/index.html":page(),
           "index.txt":b"x","risk/index.txt":b"x","icon.svg":b'<svg xmlns="http://www.w3.org/2000/svg"/>',
           "_next/static/chunk.js":b"void 0;","_next/static/style.css":b"body{color:black}",
           "data/index.json":DATA}
    for name,raw in files.items():
        f=root/name
        f.parent.mkdir(parents=True,exist_ok=True)
        f.write_bytes(raw)
    return files


@pytest.fixture
def out(tmp_path):
    root=tmp_path/"export"
    root.mkdir()
    files=fixture(root)
    return root,files


def test_route_graph_actual_offline_get(out):
    root,original=out
    files,routes,dirs=audit.inventory(root,ROUTES,EXPECTED)
    assert files==original and "_next/static" in dirs
    graph,external=audit.graph(files,BASE,routes)
    assert "risk/index.html" in graph["index.html"]
    assert "_next/static/chunk.js" in graph["risk/index.html"]
    assert external==1
    proof=audit.loopback(files,BASE,routes)
    assert proof["exact_get_checks"]==len(files)+len(routes)+1
    assert proof["missing_or_disallowed_path_checks"]==4


@pytest.mark.parametrize("rel",["src/secret.js","_next/static/.env","_next/static/credentials.json",
                                "_next/static/secret.js","_next/static/CON.js","_next/static/foo.map",
                                "data/private.json","private/config.js","extra.html","unexpected/extra.txt"])
def test_reject_unexpected_or_private_paths(out,rel):
    root,_=out
    f=root/rel
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_bytes(b"x")
    with pytest.raises((ValueError,OSError)):
        audit.inventory(root,ROUTES,EXPECTED)


@pytest.mark.parametrize("rel",["risk/index.html","risk/index.txt","icon.svg","data/index.json"])
def test_missing_packaged_files(out,rel):
    root,_=out
    (root/rel).unlink()
    with pytest.raises(ValueError):
        audit.inventory(root,ROUTES,EXPECTED)


def test_data_content_mismatch(out):
    root,_=out
    (root/"data/index.json").write_bytes(b"{}")
    with pytest.raises(ValueError,match="public data"):
        audit.inventory(root,ROUTES,EXPECTED)


def test_empty_build_id_directory_exception_is_only_exact(out):
    root,_=out
    (root/"_next/build-id").mkdir()
    d=root/"_next/static/build-id"
    d.mkdir()
    (d/"_buildManifest.js").write_bytes(b"x")
    _,_,dirs=audit.inventory(root,ROUTES,EXPECTED)
    assert "_next/build-id" in dirs
    (root/"_next/static/random-empty").mkdir()
    with pytest.raises(ValueError,match="empty"):
        audit.inventory(root,ROUTES,EXPECTED)


@pytest.mark.parametrize("extra",[
    '<script src="https://cdn.invalid/x.js"></script>',
    '<link href="//cdn.invalid/x.css" rel="stylesheet">',
    '<img src="https://cdn.invalid/x.png">',
    '<img srcset="/quantai/app/icon.svg 1x">',
    '<script src="/_next/static/chunk.js"></script>',
    '<link href="/quantai/app/_next/static/absent.css" rel="stylesheet">',
    '<script src="/quantai/app/_next/static/%63hunk.js"></script>',
    '<base href="https://evil.invalid/">',
    '<meta http-equiv="refresh" content="0;url=https://evil.invalid/">',
    '<iframe src="/quantai/app/">',
    '<style>@import "https://cdn.invalid/x.css";</style>',
    '<style>body{background:url(https://cdn.invalid/x.png)}</style>',
])
def test_remote_missing_or_unsupported_explicit_loading_rejected(out,extra):
    root,files=out
    files["index.html"]=page('<a href="'+BASE+'/risk/">risk</a>',extra)
    with pytest.raises(ValueError):
        audit.graph(files,BASE,{"/":"index.html","/risk/":"risk/index.html"})


@pytest.mark.parametrize("anchor",[
    '<a href="/quantai/app/unknown/">x</a>',
    '<a href="/quantai/app/risk/#absent">x</a>',
    '<a href="javascript:alert(1)">x</a>',
    '<a href="/risk/">x</a>',
    '<a href="https://user:secret@example.invalid/">x</a>',
])
def test_anchor_negative(out,anchor):
    _,files=out
    files["index.html"]=page(anchor)
    with pytest.raises(ValueError):
        audit.graph(files,BASE,{"/":"index.html","/risk/":"risk/index.html"})


def test_unreachable_route(out):
    _,files=out
    files["index.html"]=page()
    with pytest.raises(ValueError,match="reachable"):
        audit.graph(files,BASE,{"/":"index.html","/risk/":"risk/index.html"})


@pytest.mark.parametrize("name,value",[
    ("_next/static/style.css",b'@import "https://remote.invalid/style.css";'),
    ("_next/static/style.css",b'body{background:url(https://remote.invalid/x.png)}'),
    ("icon.svg",b'<svg xmlns="http://www.w3.org/2000/svg"><image href="https://remote.invalid/x.png"/></svg>'),
    ("icon.svg",b'<!DOCTYPE svg><svg/>'),
    ("icon.svg",b'<svg><script>evil()</script></svg>'),
])
def test_css_svg_remote_or_active_refs(out,name,value):
    _,files=out
    files[name]=value
    with pytest.raises(ValueError):
        audit.graph(files,BASE,{"/":"index.html","/risk/":"risk/index.html"})


def test_local_css_relative_asset(out):
    _,files=out
    files["_next/static/style.css"]=b"body{background:url(../../icon.svg)}"
    graph,_=audit.graph(files,BASE,{"/":"index.html","/risk/":"risk/index.html"})
    assert graph["_next/static/style.css"]==["icon.svg"]


@pytest.mark.parametrize("base",["quantai/app","/quantai/app/","/../foo","//evil","/x%20y"])
def test_invalid_base(base):
    with pytest.raises(ValueError):
        audit._base(base)


def test_exact_stable_receipt_tamper_and_no_overwrite(out,tmp_path,monkeypatch):
    root,_=out
    monkeypatch.setattr(audit,"committed_scope",lambda *args:(ROUTES,EXPECTED,{"revision":"1"*40}))
    args=(root,tmp_path,"1"*40,BASE)
    a,b=tmp_path/"a.json",tmp_path/"b.json"
    first,second=audit.create(a,*args),audit.create(b,*args)
    assert first==second and a.read_bytes()==b.read_bytes()
    body=json.loads(a.read_bytes())
    assert body["file_count"]==10 and not any(body["authorization"].values())
    assert audit.verify(a,first["receipt_sha256"],*args)==first
    with pytest.raises(FileExistsError):
        audit.create(a,*args)
    (root/"_next/static/chunk.js").write_bytes(b"changed")
    with pytest.raises(ValueError):
        audit.verify(a,first["receipt_sha256"],*args)
