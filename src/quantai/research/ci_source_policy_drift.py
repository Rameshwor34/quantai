"""Compare exact committed CI declarations, not hosted execution or deployment approval."""
from __future__ import annotations

import re
from pathlib import Path

import yaml

from quantai.paper.model import canonical
from quantai.research import release_test_handoff as handoff
from quantai.research.validation_change_control import digest, pinned_read, require

WORKFLOW = ".github/workflows/ci.yml"
SCHEMA = "quantai-ci-source-policy-drift-v1"
MAX_WORKFLOW = 128 * 1024
MAX_REPORT = 128 * 1024
JOB_FIELDS = {"if", "needs", "runs-on", "environment", "permissions", "steps"}
STEP_FIELDS = {"name", "uses", "with", "env", "run", "working-directory"}
DEPLOY_IF = ("github.event_name == 'push' && github.ref == 'refs/heads/main' && "
             "vars.AWS_ROLE_ARN != '' && vars.QUANTAI_DEPLOY_ENABLED == 'true'")
CONTRACT = re.compile(r"tests/(extension-web(?:-v(?:[2-9]|[1-9][0-9]{1,2}))?\.cjs)\Z")
SAFE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\Z")
ACTION = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+@[A-Za-z0-9_.-]+\Z")
ASSERTIONS = {"hosted_execution_established": False, "hosted_artifacts_verified": False,
              "workflow_semantic_safety_proven": False, "deployment_enabled_state_known": False,
              "deployment_authorized": False, "release_authorized": False,
              "dependency_install_verified": False, "action_bytes_authenticated": False,
              "commercial_clearance": False, "trade_authorized": False}


def _decode(raw):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_WORKFLOW, "bounded CI YAML required")
    text = raw.decode("utf-8", errors="strict")
    try:
        count = 0
        for event in yaml.parse(text, Loader=yaml.BaseLoader):
            count += 1
            require(count <= 10000 and not getattr(event, "anchor", None)
                    and not getattr(event, "tag", None) and not isinstance(event, yaml.AliasEvent),
                    "YAML aliases, explicit tags or event bound refused")
        root = yaml.compose(text, Loader=yaml.BaseLoader)
    except (yaml.YAMLError, RecursionError) as exc:
        raise ValueError("unsupported bounded YAML") from exc
    nodes = 0

    def walk(node, depth=0):
        nonlocal nodes
        nodes += 1
        require(nodes <= 10000 and depth <= 16, "YAML node bound")
        if isinstance(node, yaml.ScalarNode):
            require(len(node.value) <= MAX_WORKFLOW, "YAML scalar bound")
            return node.value
        if isinstance(node, yaml.SequenceNode):
            return [walk(n, depth+1) for n in node.value]
        require(isinstance(node, yaml.MappingNode), "unsupported YAML node")
        result = {}
        for key, value in node.value:
            name = walk(key, depth+1)
            require(type(name) is str and name not in result and name != "<<", "duplicate/non-scalar/merge YAML key")
            result[name] = walk(value, depth+1)
        return result

    return walk(root)


def _hash(value):
    return digest(canonical(value))


def _profile(files):
    require([p for p in sorted(files) if p.startswith(".github/workflows/")] == [WORKFLOW],
            "unexpected additional or absent workflow source")
    doc = _decode(files[WORKFLOW])
    require(type(doc) is dict and set(doc) == {"name", "on", "permissions", "jobs"}
            and type(doc["jobs"]) is dict and 0 < len(doc["jobs"]) <= 16,
            "unsupported workflow profile")
    jobs = {}
    actions = []
    for name, job in doc["jobs"].items():
        require(SAFE_NAME.fullmatch(name) and type(job) is dict and set(job) <= JOB_FIELDS
                and "steps" in job and "runs-on" in job and type(job["steps"]) is list
                and 0 < len(job["steps"]) <= 128, "unsupported job profile")
        steps = []
        for ordinal, step in enumerate(job["steps"], 1):
            require(type(step) is dict and set(step) <= STEP_FIELDS and (("run" in step) != ("uses" in step)),
                    "unsupported step shape; conditional or continue-on-error step requires separate review")
            if "uses" in step:
                value = step["uses"]
                require(type(value) is str and ACTION.fullmatch(value), "unsupported action declaration")
                ref = value.split("@", 1)[1]
                actions.append({"job": name, "ordinal": ordinal, "action": value,
                                "full_hex_ref_syntax": bool(re.fullmatch(r"[0-9a-fA-F]{40}", ref))})
            else:
                require(type(step["run"]) is str and bool(step["run"].strip()), "nonempty run scalar required")
            steps.append({"ordinal": ordinal, "kind": "uses" if "uses" in step else "run",
                          "sha256": _hash(step)})
        jobs[name] = {"fields": {k: _hash(v) for k,v in sorted(job.items()) if k != "steps"},
                      "ordered_steps": steps, "step_count": len(steps)}
    expected_jobs = {"lint-and-test", "secret-scan", "web-build", "deploy"}
    deploy = doc["jobs"].get("deploy", {})
    guard = {"exact_expected_job_set": set(jobs) == expected_jobs,
             "expected_declared_trigger": doc["on"] == {"push":{"branches":["main"]},"pull_request":""},
             "exact_declared_global_read_permissions": doc["permissions"] == {"contents":"read"},
             "exact_declared_deploy_condition": deploy.get("if") == DEPLOY_IF,
             "exact_declared_deploy_prerequisites": deploy.get("needs") == ["lint-and-test","secret-scan","web-build"],
             "exact_declared_deploy_environment": deploy.get("environment") == "production",
             "exact_declared_deploy_permissions": deploy.get("permissions") == {"id-token":"write","contents":"read"},
             "no_other_job_permission_override": all("permissions" not in j for n,j in doc["jobs"].items()
                                                     if n != "deploy")}
    # A syntactic coverage witness restricted to direct literal Node commands
    # in the declared web-build step with the expected working directory.
    web = doc["jobs"].get("web-build", {})
    candidates = [s for s in web.get("steps", []) if s.get("name") == "Build and test static site"
                  and s.get("working-directory") == "apps/web" and "run" in s]
    require(len(candidates) == 1, "literal web contract build-step scope unsupported")
    runs = candidates[0]["run"].splitlines()
    literal = []
    for line in runs:
        match = re.fullmatch(r"node (tests/\S+)", line.strip())
        if match and CONTRACT.fullmatch(match.group(1)):
            literal.append("apps/web/"+match.group(1))
    require(len(literal) <= 256 and len(set(literal)) == len(literal), "duplicate/oversized literal web contract commands")
    tracked = {p:digest(v) for p,v in sorted(files.items()) if p.startswith("apps/web/")
               and CONTRACT.fullmatch(p[len("apps/web/"):])}
    require(len(tracked) <= 256, "web contract source bound")
    matched = {p:tracked[p] for p in literal if p in tracked}
    coverage = {"tracked": tracked, "literal_declared_order": literal, "matched_count": len(matched),
                "tracked_without_literal": sorted(set(tracked)-set(literal)),
                "literal_without_tracked": sorted(set(literal)-set(tracked))}
    return {"workflow_sha256": digest(files[WORKFLOW]), "normalized_declaration_sha256": _hash(doc),
            "top_fields": {k:_hash(v) for k,v in sorted(doc.items()) if k != "jobs"},
            "jobs":jobs, "action_declarations":actions, "declared_guard_checks":guard,
            "web_contract_literal_coverage":coverage}


def _changed(old, new):
    return [k for k in sorted(set(old)|set(new)) if old.get(k)!=new.get(k)]


def review(repo: Path, old_revision, old_archive, old_pin, old_inventory,
           new_revision, new_archive, new_pin, new_inventory):
    require(old_revision != new_revision and old_pin != new_pin and old_inventory != new_inventory,
            "distinct exact source package identities required")
    # Reverify both archive manifests against actual committed tree bytes and
    # modes, rather than trust an archive that merely declares its revision.
    old_m, old_files = handoff._committed_archive(repo, old_revision, old_archive, old_pin, old_inventory)
    new_m, new_files = handoff._committed_archive(repo, new_revision, new_archive, new_pin, new_inventory)
    old, new = _profile(old_files), _profile(new_files)
    contract_old=old["web_contract_literal_coverage"]["tracked"]
    contract_new=new["web_contract_literal_coverage"]["tracked"]
    changes={
        "top_level_fields":_changed(old["top_fields"],new["top_fields"]),
        "job_added":sorted(set(new["jobs"])-set(old["jobs"])),
        "job_removed":sorted(set(old["jobs"])-set(new["jobs"])),
        "job_fields_changed":{k:_changed(old["jobs"][k]["fields"],new["jobs"][k]["fields"])
                              for k in sorted(set(old["jobs"])&set(new["jobs"]))
                              if old["jobs"][k]["fields"]!=new["jobs"][k]["fields"]},
        "job_ordered_step_sequence_changed":[k for k in sorted(set(old["jobs"])&set(new["jobs"]))
                  if old["jobs"][k]["ordered_steps"]!=new["jobs"][k]["ordered_steps"]],
        "action_declarations_changed":old["action_declarations"]!=new["action_declarations"],
        "deployment_guard_checks_changed":_changed(old["declared_guard_checks"],new["declared_guard_checks"]),
        "tracked_web_contract_added":sorted(set(contract_new)-set(contract_old)),
        "literal_web_contract_added":sorted(set(new["web_contract_literal_coverage"]["literal_declared_order"])-
                                            set(old["web_contract_literal_coverage"]["literal_declared_order"])),
        "tracked_web_contract_removed":sorted(set(contract_old)-set(contract_new)),
        "literal_web_contract_removed":sorted(set(old["web_contract_literal_coverage"]["literal_declared_order"])-
                                              set(new["web_contract_literal_coverage"]["literal_declared_order"])),
        "literal_web_contract_source_changed":[k for k in _changed(contract_old,contract_new)
                                              if k in contract_old and k in contract_new],
        "dependency_declaration_source_changed":[p for p in ("requirements.lock","pyproject.toml",
                 "apps/web/package-lock.json","apps/web/package.json")
                 if old_m["source_entries"].get(p)!=new_m["source_entries"].get(p)]}
    result={"schema":SCHEMA,"scope":"exact_source_ci_declarations_only",
            "status":"review_required_no_hosted_execution_evidence",
            "old_source":{"revision":old_revision,"archive_sha256":old_pin,"inventory_sha256":old_inventory,"profile":old},
            "new_source":{"revision":new_revision,"archive_sha256":new_pin,"inventory_sha256":new_inventory,"profile":new},
            "changes":changes,"assertions":ASSERTIONS,"full_release_validation_required":True,
            "limitations":["Literal source declarations and exact normalized field identities only, not shell semantic or execution proof.",
                           "No repository variable values, hosted artifact or settings observed; deployment state unknown.",
                           "Action ref syntax is not the action's authenticated content.",
                           "No inference about test pass, security, dependency installation or release authority."]}
    raw=canonical({**result,"content_sha256":_hash(result)})+b"\n"
    require(len(raw)<=MAX_REPORT,"CI drift receipt bound")
    return raw


def verify(repo,old_revision,old_archive,old_pin,old_inventory,new_revision,new_archive,new_pin,new_inventory,
           receipt,receipt_pin):
    raw=pinned_read(receipt,receipt_pin,MAX_REPORT)
    require(raw==review(repo,old_revision,old_archive,old_pin,old_inventory,new_revision,new_archive,new_pin,new_inventory),
            "CI drift exact replay differs")
    return {"verified":True,"receipt_sha256":digest(raw),"hosted_execution_established":False,
            "deployment_authorized":False,"release_authorized":False}


persist=handoff.persist
