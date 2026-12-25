"""Offline npm lock/source and installed metadata audit; not a vulnerability scan."""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

from quantai.research.evidence_bundle import REVISION, _strict_json

NAME=re.compile(r"(?:@[a-z0-9][a-z0-9._-]*/)?[a-z0-9][a-z0-9._-]*")
VERSION=re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?")
MAX_BYTES=4*1024*1024
MAX_PACKAGES=5000
MAX_EDGES=50000
SCOPE="offline npm lock graph, declared integrity metadata and optional installed-version observation; not tarball verification, semver resolution, vulnerability scan or legal clearance"


def require(condition,message):
    if not condition:
        raise ValueError(message)


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()


def git_blob(repo,revision,name):
    require(isinstance(revision,str) and REVISION.fullmatch(revision),"exact full commit required")
    resolved=subprocess.check_output(["git","rev-parse",f"{revision}^{{commit}}"],cwd=repo,timeout=20).decode().strip()
    require(resolved==revision,"commit identity mismatch")
    blob=subprocess.check_output(["git","show",f"{revision}:{name}"],cwd=repo,timeout=20)
    require(0<len(blob)<=MAX_BYTES,"lock/blob size bound")
    return blob


def segments(path):
    require(isinstance(path,str) and len(path)<=1024 and path.startswith("node_modules/"),"unexpected npm package path")
    result=path.removeprefix("node_modules/").split("/node_modules/")
    require(0<len(result)<=12 and all(NAME.fullmatch(s) and s not in {".",".."} for s in result),"unsafe npm package path")
    return result


def join_segments(parts):
    return "node_modules/"+"/node_modules/".join(parts)


def dependencies(value):
    require(isinstance(value,dict) and len(value)<=MAX_PACKAGES,"invalid dependency declarations")
    for name,spec in value.items():
        require(isinstance(name,str) and NAME.fullmatch(name) and isinstance(spec,str) and 0<len(spec)<=256
                and not (":" in spec or "/" in spec or "\\" in spec or any(ord(c)<32 for c in spec)),"unsupported dependency name/range")
    return value


def sha512_integrity(value):
    require(isinstance(value,str) and value.startswith("sha512-"),"non-SHA512 integrity declaration")
    try:
        data=base64.b64decode(value[7:],validate=True)
    except (ValueError,binascii.Error) as exc:
        raise ValueError("malformed integrity encoding") from exc
    require(len(data)==64 and base64.b64encode(data).decode()==value[7:],"invalid SHA512 declaration")


def source_origin(value,version):
    require(isinstance(value,str) and len(value)<=1024,"invalid resolved source declaration")
    u=urlsplit(value)
    require(u.scheme=="https" and u.netloc=="registry.npmjs.org" and not u.query and not u.fragment
            and u.path.startswith("/") and "/-/" in u.path and u.path.endswith(f"-{version}.tgz")
            and not any(ord(x)<32 or x in "\\" for x in u.path),"unapproved or malformed registry source")
    return u.hostname


def constraint(value):
    require(isinstance(value,list) and len(value)<=16
            and all(isinstance(v,str) and re.fullmatch(r"!?[a-z0-9][a-z0-9_-]*",v) for v in value) and len(set(value))==len(value),"invalid platform constraint")
    return value


def matches(value,actual):
    allow=[x for x in value if not x.startswith("!")]
    deny=[x[1:] for x in value if x.startswith("!")]
    return actual not in deny and (not allow or actual in allow)


def platform_state(row,host):
    if not matches(row["os"],host["platform"]) or not matches(row["cpu"],host["arch"]):
        return "incompatible"
    if row["libc"] and host["libc"]=="unknown":
        return "libc_unknown"
    return "compatible" if matches(row["libc"],host["libc"]) else "incompatible"


def resolve_edge(path,name,paths,*,peer=False):
    ancestry=segments(path) if path else []
    if peer and ancestry:
        ancestry=ancestry[:-1]
    for i in range(len(ancestry),-1,-1):
        candidate=join_segments([*ancestry[:i],name])
        if candidate in paths:
            return candidate
    return None


def observed_metadata(web_root,path,name,version,optional,state):
    root=(web_root/"node_modules").resolve()
    f=web_root/path/"package.json"
    if not f.is_file():
        return "optional_platform_absent" if optional and state=="incompatible" else "optional_absent" if optional else "required_absent"
    resolved=f.resolve()
    require(resolved.is_relative_to(root),"installed package metadata escaped node_modules")
    require(0<resolved.stat().st_size<=MAX_BYTES,"installed metadata size bound")
    data=_strict_json(resolved.read_bytes())
    require(isinstance(data,dict),"bad installed package metadata")
    if data.get("name")!=name:
        return "name_drift"
    return "exact_version" if data.get("version")==version else "version_drift"


def audit_npm_lock(lock_bytes,project_bytes,*,revision,web_root=None,host=None):
    require(isinstance(revision,str) and REVISION.fullmatch(revision),"exact source revision required")
    require(0<len(lock_bytes)<=MAX_BYTES and 0<len(project_bytes)<=MAX_BYTES,"metadata size bound")
    lock,project=_strict_json(lock_bytes),_strict_json(project_bytes)
    require(isinstance(lock,dict) and isinstance(project,dict) and lock.get("lockfileVersion")==3,"require npm v3 lock")
    paths=lock.get("packages")
    require(isinstance(paths,dict) and "" in paths and 1<len(paths)<=MAX_PACKAGES+1,"invalid package inventory")
    top=paths[""]
    require(isinstance(top,dict) and all(top.get(k)==project.get(k)==lock.get(k) for k in ("name","version")),"root project identity mismatch")
    for field in ("dependencies","devDependencies","optionalDependencies","peerDependencies"):
        require(dependencies(top.get(field,{}))==dependencies(project.get(field,{})),f"root project/lock declaration mismatch: {field}")
    if web_root is not None:
        require(isinstance(host,dict) and set(host)=={"platform","arch","libc"} and all(isinstance(x,str) and re.fullmatch(r"[a-z0-9_-]+",x) for x in host.values()),"explicit observation platform required")
        require((Path(web_root)/"node_modules").is_dir(),"installed node_modules unavailable")
    rows=[]
    for path,entry in sorted(paths.items()):
        if not path:
            continue
        name=segments(path)[-1]
        require(isinstance(entry,dict) and not entry.get("link") and entry.get("name",name)==name,"linked or aliased package not admitted")
        version=entry.get("version")
        require(isinstance(version,str) and VERSION.fullmatch(version),"invalid exact npm version")
        sha512_integrity(entry.get("integrity"))
        origin=source_origin(entry.get("resolved"),version)
        for flag in ("optional","dev","peer","hasInstallScript"):
            require(type(entry.get(flag,False)) is bool,"invalid package flag")
        license_declared=entry.get("license")
        require(license_declared is None or isinstance(license_declared,str) and 0<len(license_declared)<=256,"invalid declared license metadata")
        row={"path":path,"name":name,"version":version,"declared_integrity":entry["integrity"],"registry_host":origin,
             "optional":entry.get("optional",False),"dev":entry.get("dev",False),"peer":entry.get("peer",False),
             "has_install_script":entry.get("hasInstallScript",False),"declared_license":license_declared,
             **{k:constraint(entry.get(k,[])) for k in ("os","cpu","libc")}}
        if web_root is not None:
            row["platform_state"]=platform_state(row,host)
            row["observed_status"]=observed_metadata(Path(web_root),path,name,version,row["optional"],row["platform_state"])
        rows.append(row)
    edges=[]
    orphan_peer_metadata=[]
    for path,entry in sorted(paths.items()):
        optional=dependencies(entry.get("optionalDependencies",{}))
        regular=dependencies(entry.get("dependencies",{}))
        peer=dependencies(entry.get("peerDependencies",{}))
        peer_meta=entry.get("peerDependenciesMeta",{})
        require(isinstance(peer_meta,dict) and all(NAME.fullmatch(k) for k in peer_meta),"invalid peer metadata")
        orphan_peer_metadata.extend({"from":path or "<root>","name":k} for k in sorted(set(peer_meta)-set(peer)))
        for info in peer_meta.values():
            require(isinstance(info,dict) and set(info)<={"optional"} and type(info.get("optional",False)) is bool,"bad peer metadata")
        groups=[("dependency",{k:v for k,v in regular.items() if k not in optional}),
                ("optional",optional),("peer",peer)]
        if path=="":
            groups.append(("root_dev",dependencies(entry.get("devDependencies",{}))))
        for kind,decl in groups:
            for name,spec in sorted(decl.items()):
                target=resolve_edge(path,name,paths,peer=kind=="peer")
                opt=kind=="optional" or (kind=="peer" and peer_meta.get(name,{}).get("optional",False))
                status="lock_path_found" if target else "optional_absent" if opt else "required_unresolved"
                edges.append({"from":path or "<root>","dependency":name,"declared_range":spec,"kind":kind,"optional":opt,"resolved_lock_path":target,"status":status})
    require(len(edges)<=MAX_EDGES,"dependency-edge bound exceeded")
    versions={}
    for row in rows:
        versions.setdefault(row["name"],set()).add(row["version"])
    result={"schema":"quantai-npm-lock-audit-v1","scope":SCOPE,"revision":revision,"lock_sha256":sha(lock_bytes),"project_sha256":sha(project_bytes),
            "package_count":len(rows),"nested_package_count":sum(len(segments(x["path"]))>1 for x in rows),"unique_package_names":len(versions),
            "multi_version_names":{k:sorted(v) for k,v in sorted(versions.items()) if len(v)>1},"declared_integrity_count":len(rows),
            "declared_license_count":sum(x["declared_license"] is not None for x in rows),"install_script_count":sum(x["has_install_script"] for x in rows),
            "registry_origins":dict(sorted(Counter(x["registry_host"] for x in rows).items())),"edge_counts":dict(sorted(Counter(e["status"] for e in edges).items())),
            "packages":rows,"dependency_edges":edges,"orphan_peer_metadata":orphan_peer_metadata,"observation_host":host if web_root is not None else None,
            "observed_counts":dict(sorted(Counter(x["observed_status"] for x in rows).items())) if web_root is not None else None,
            "limitations":["Graph resolves lock paths, not semver constraints or installed runtime imports.","SHA512 is declared SRI metadata; no tarballs downloaded or hashes checked against archives.","Observed name/version comes from local package.json only; not package authenticity or complete directory integrity.","Declared licenses are metadata, not reviewed legal terms. No advisory database or CVE scan."]}
    return result|{"content_sha256":sha(canonical(result))}


def audit_repo(repo,revision,*,observe=False,host=None):
    repo=Path(repo)
    return audit_npm_lock(git_blob(repo,revision,"apps/web/package-lock.json"),git_blob(repo,revision,"apps/web/package.json"),
                          revision=revision,web_root=repo/"apps/web" if observe else None,host=host)
