"""Deterministic CycloneDX 1.6-shaped declared dependency inventory.

This is a local restricted-profile export, not a complete build SBOM, verified
artifact inventory, formal CycloneDX schema certification or vulnerability audit.
"""
from __future__ import annotations

import hashlib
import json
import tomllib
from pathlib import Path
from urllib.parse import quote

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

from quantai.research.dependency_audit import active_requirement, parse_exact_lock
from quantai.research.evidence_bundle import FINGERPRINT, REVISION, _strict_json
from quantai.research.npm_lock_audit import audit_npm_lock, git_blob

SCHEMA="http://cyclonedx.org/schema/bom-1.6.schema.json"
SCOPE="declared source-lock inventory over fixed Python 3.12 platform profiles and npm v3 lock; not complete installed/build SBOM, artifact authentication, vulnerability scan or legal clearance"
ROOT_REF="quantai:root"
PY_REF="quantai:python"
WEB_REF="quantai:web"
PROFILES={
    "win32-x64":("win32","Windows","nt","AMD64"),
    "linux-x64":("linux","Linux","posix","x86_64"),
    "linux-arm64":("linux","Linux","posix","aarch64"),
    "darwin-x64":("darwin","Darwin","posix","x86_64"),
    "darwin-arm64":("darwin","Darwin","posix","arm64"),
}
MAX_BOM=4*1024*1024


def require(condition,message):
    if not condition:
        raise ValueError(message)


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def encode(value):
    return json.dumps(value,indent=2,sort_keys=True,ensure_ascii=True,allow_nan=False).encode()+b"\n"


def marker_environment(profile):
    sys_platform,system,os_name,machine=PROFILES[profile]
    return {"implementation_name":"cpython","implementation_version":"3.12.0","os_name":os_name,
            "platform_machine":machine,"platform_release":"unspecified","platform_system":system,
            "platform_version":"unspecified","python_full_version":"3.12.0","platform_python_implementation":"CPython",
            "python_version":"3.12","sys_platform":sys_platform}


def props(values):
    return [{"name":f"quantai:{k}","value":str(v)} for k,v in sorted(values.items())]


def component(kind,ref,name,version,*,properties=None,purl=None,group=None):
    result={"type":kind,"bom-ref":ref,"name":name,"version":version}
    if properties:
        result["properties"]=props(properties)
    if group:
        result["group"]=group
    if purl:
        result["purl"]=purl
    return result


def py_ref(name,version):
    return f"quantai:pypi:{name}@{version}"


def npm_ref(path):
    return "quantai:npm:"+path


def npm_purl(name,version):
    parts=name.split("/")
    return "pkg:npm/"+"/".join(quote(x,safe="-._~") for x in parts)+"@"+quote(version,safe="-._~")


def declared_python(lock,project):
    meta=tomllib.loads(project.decode("utf-8-sig"))["project"]
    direct=[Requirement(x) for x in meta["dependencies"]]
    dev=[Requirement(x) for x in meta["optional-dependencies"]["dev"]]
    require(not any(x.url for x in [*direct,*dev]),"URL direct Python requirements not admitted")
    versions={}
    direct_refs=set()
    per_profile={}
    for profile in PROFILES:
        env=marker_environment(profile)
        pins,_=parse_exact_lock(lock.decode("utf-8-sig"),env)
        per_profile[profile]=len(pins)
        for name,req in sorted(pins.items()):
            version=next(iter(req.specifier)).version
            versions.setdefault((name,version),{"profiles":[],"runtime":set(),"dev":set()})["profiles"].append(profile)
        for requirements,role,extra in ((direct,"runtime",""),(dev,"dev","dev")):
            for req in requirements:
                if not active_requirement(req,env,extra=extra):
                    continue
                name=canonicalize_name(req.name)
                require(name in pins,"active direct dependency missing pinned version")
                version=next(iter(pins[name].specifier)).version
                require(req.specifier.contains(version,prereleases=True),"active direct dependency pin outside requirement")
                versions[(name,version)][role].add(profile)
                direct_refs.add(py_ref(name,version))
    out=[]
    for (name,version),row in sorted(versions.items()):
        out.append(component("library",py_ref(name,version),name,version,
                             purl="pkg:pypi/"+quote(name,safe="-._~")+"@"+quote(version,safe="-._~"),
                             properties={"ecosystem":"pypi","declared_profiles":",".join(sorted(row["profiles"])),
                                         "direct_runtime_profiles":",".join(sorted(row["runtime"])),"direct_dev_profiles":",".join(sorted(row["dev"])),
                                         "provenance":"named exact version in requirements.lock; no wheel hash"}))
    return meta,out,sorted(direct_refs),per_profile


def build_inventory(repo,revision):
    repo=Path(repo)
    lock=git_blob(repo,revision,"requirements.lock")
    project=git_blob(repo,revision,"pyproject.toml")
    npm_lock=git_blob(repo,revision,"apps/web/package-lock.json")
    npm_project=git_blob(repo,revision,"apps/web/package.json")
    py_meta,py_components,py_direct,profile_counts=declared_python(lock,project)
    web_meta=_strict_json(npm_project)
    npm=audit_npm_lock(npm_lock,npm_project,revision=revision)
    require(npm["edge_counts"].get("required_unresolved",0)==0,"required npm lock path unresolved")
    npm_components=[]
    for row in npm["packages"]:
        name=row["name"]
        group,short=(name.split("/",1) if name.startswith("@") else (None,name))
        npm_components.append(component("library",npm_ref(row["path"]),short,row["version"],group=group,
                           purl=npm_purl(name,row["version"]),properties={"ecosystem":"npm","lock_path":row["path"],
                           "declared_sri":row["declared_integrity"],"declared_registry":row["registry_host"],
                           "optional":str(row["optional"]).lower(),"dev":str(row["dev"]).lower(),
                           "declared_license_metadata":row["declared_license"] or "unreported",
                           "os":",".join(row["os"]),"cpu":",".join(row["cpu"]),"libc":",".join(row["libc"]) }))
    edges={ROOT_REF:{PY_REF,WEB_REF},PY_REF:set(py_direct),WEB_REF:set()}
    for edge in npm["dependency_edges"]:
        source=WEB_REF if edge["from"]=="<root>" else npm_ref(edge["from"])
        edges.setdefault(source,set())
        if edge["resolved_lock_path"] is not None:
            edges[source].add(npm_ref(edge["resolved_lock_path"]))
    # Do not fabricate transitive Python dependency edges or empty leaves as verified completeness.
    apps=[component("application",PY_REF,py_meta["name"],py_meta["version"],properties={"graph_scope":"direct project declarations only"}),
          component("application",WEB_REF,web_meta["name"],web_meta["version"],properties={"graph_scope":"declared resolved npm lock paths; not installed runtime graph"})]
    body={"$schema":SCHEMA,"bomFormat":"CycloneDX","specVersion":"1.6","version":1,
          "metadata":{"component":component("application",ROOT_REF,"QuantAI",py_meta["version"]),
                      "properties":props({"scope":SCOPE,"frozen_revision":revision,"python_lock_sha256":sha(lock),
                                          "python_project_sha256":sha(project),"npm_lock_sha256":sha(npm_lock),"npm_project_sha256":sha(npm_project),
                                          "python_profile_counts":json.dumps(profile_counts,sort_keys=True,separators=(",",":")),
                                          "python_graph":"direct edges only; transitive dependencies unknown; no wheel hashes",
                                          "npm_graph":"declared path resolution; optional absences and peer metadata not fabricated as components",
                                          "integrity":"npm SRI is declared metadata; not verified tarball hashes",
                                          "formal_validation":"restricted local shape/reference/reproduction checks only; not official schema certification"})},
          "components":sorted([*apps,*py_components,*npm_components],key=lambda c:c["bom-ref"]),
          "dependencies":[{"ref":k,"dependsOn":sorted(v)} for k,v in sorted(edges.items())]}
    validate_inventory(body)
    return body


def property_dict(value):
    require(isinstance(value,list) and all(isinstance(x,dict) and set(x)=={"name","value"} and isinstance(x["name"],str) and isinstance(x["value"],str) for x in value),"invalid inventory properties")
    result={x["name"]:x["value"] for x in value}
    require(len(result)==len(value) and all(k.startswith("quantai:") for k in result),"duplicate or foreign inventory property")
    return result


def validate_inventory(bom):
    require(isinstance(bom,dict) and set(bom)=={"$schema","bomFormat","specVersion","version","metadata","components","dependencies"},"unexpected BOM fields")
    require(bom["$schema"]==SCHEMA and bom["bomFormat"]=="CycloneDX" and bom["specVersion"]=="1.6" and bom["version"]==1,"unsupported BOM profile")
    md=bom["metadata"]
    require(isinstance(md,dict) and set(md)=={"component","properties"},"invalid BOM metadata")
    p=property_dict(md["properties"])
    required={"quantai:scope","quantai:frozen_revision","quantai:python_lock_sha256","quantai:python_project_sha256","quantai:npm_lock_sha256","quantai:npm_project_sha256","quantai:python_profile_counts","quantai:python_graph","quantai:npm_graph","quantai:integrity","quantai:formal_validation"}
    require(set(p)==required and p["quantai:scope"]==SCOPE and REVISION.fullmatch(p["quantai:frozen_revision"])
            and all(FINGERPRINT.fullmatch(p[k]) for k in p if k.endswith("sha256")),"BOM source scope/digest mismatch")
    refs={}
    records=[md["component"],*bom["components"]]
    require(3<=len(records)<=10000,"bounded component count")
    for c in records:
        require(isinstance(c,dict) and {"type","bom-ref","name","version"}<=set(c) and set(c)<={"type","bom-ref","name","version","group","purl","properties"},"invalid component fields")
        ref=c["bom-ref"]
        require(isinstance(ref,str) and ref.startswith("quantai:") and ref not in refs and c["type"] in {"application","library"},"duplicate or invalid component reference")
        require(all(isinstance(c[k],str) and c[k] for k in ("name","version")),"invalid component identity")
        if "properties" in c:
            property_dict(c["properties"])
        if c["type"]=="library":
            require(isinstance(c.get("purl"),str) and c["purl"].startswith(("pkg:pypi/","pkg:npm/")),"missing library PURL")
        refs[ref]=c
    require(md["component"]["bom-ref"]==ROOT_REF and set((ROOT_REF,PY_REF,WEB_REF))<=set(refs),"root assembly missing")
    seen=set()
    total_edges=0
    for edge in bom["dependencies"]:
        require(isinstance(edge,dict) and set(edge)=={"ref","dependsOn"} and edge["ref"] in refs and edge["ref"] not in seen,"invalid or duplicate dependency source")
        targets=edge["dependsOn"]
        require(isinstance(targets,list) and len(set(targets))==len(targets) and all(x in refs and x!=edge["ref"] for x in targets),"unresolved/duplicate/self dependency target")
        seen.add(edge["ref"])
        total_edges+=len(targets)
    require({ROOT_REF,PY_REF,WEB_REF}<=seen,"missing application dependency roots")
    return {"revision":p["quantai:frozen_revision"],"scope":SCOPE,"components":len(bom["components"]),
            "python_components":sum(c["bom-ref"].startswith("quantai:pypi:") for c in bom["components"]),
            "npm_components":sum(c["bom-ref"].startswith("quantai:npm:") for c in bom["components"]),
            "relationship_sources":len(seen),"relationship_count":total_edges,"formal_schema_validation":False}


def verify_inventory(repo,path,expected_sha256):
    path=Path(path)
    require(path.is_file() and not path.is_symlink() and 0<path.stat().st_size<=MAX_BOM,"invalid BOM file")
    blob=path.read_bytes()
    require(FINGERPRINT.fullmatch(expected_sha256) and sha(blob)==expected_sha256,"independently pinned BOM digest mismatch")
    report=validate_inventory(_strict_json(blob))
    expected=encode(build_inventory(repo,report["revision"]))
    require(expected==blob,"BOM exact source reproduction mismatch")
    return report|{"verified_exact_source_reproduction":True,"sha256":sha(blob),"bytes":len(blob)}
