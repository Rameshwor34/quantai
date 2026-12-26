"""Generated strict workflow parser and source-bound drift controls."""
import json

import pytest
from test_release_test_handoff import chain as make_chain
from test_release_test_handoff import commit, write

from quantai.research import ci_source_policy_drift as ci
from quantai.research.public_source_package import build_package
from quantai.research.validation_change_control import digest

BASE = b"""name: CI
on:
  push:
    branches: [main]
  pull_request:
permissions:
  contents: read
jobs:
  lint-and-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
  secret-scan:
    runs-on: ubuntu-latest
    steps:
      - run: echo generated
  web-build:
    runs-on: ubuntu-latest
    steps:
      - name: Build and test static site
        working-directory: apps/web
        run: |
          node tests/extension-web.cjs
  deploy:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main' && vars.AWS_ROLE_ARN != '' && vars.QUANTAI_DEPLOY_ENABLED == 'true'
    needs: [lint-and-test, secret-scan, web-build]
    runs-on: ubuntu-latest
    environment: production
    permissions:
      id-token: write
      contents: read
    steps:
      - run: echo generated-only
"""


def files(raw=BASE):
    return {ci.WORKFLOW:raw,"apps/web/tests/extension-web.cjs":b"//generated"}


def test_declared_guard_literal_contract_scope():
    profile=ci._profile(files())
    assert all(profile["declared_guard_checks"].values())
    assert profile["action_declarations"][0]["full_hex_ref_syntax"] is False
    assert profile["web_contract_literal_coverage"]["matched_count"]==1
    changed=ci._profile(files(BASE.replace(b"vars.QUANTAI_DEPLOY_ENABLED == 'true'",b"true")))
    assert changed["declared_guard_checks"]["exact_declared_deploy_condition"] is False
    assert changed["jobs"]["deploy"]["fields"]["if"]!=profile["jobs"]["deploy"]["fields"]["if"]
    missing=ci._profile(files(BASE.replace(b"node tests/extension-web.cjs",b"node tests/extension-web-v2.cjs")))
    assert missing["web_contract_literal_coverage"]["tracked_without_literal"]==["apps/web/tests/extension-web.cjs"]
    assert missing["web_contract_literal_coverage"]["literal_without_tracked"]==["apps/web/tests/extension-web-v2.cjs"]


@pytest.mark.parametrize("raw",[
    BASE.replace(b"name: CI",b"name: CI\nname: duplicated"),
    BASE.replace(b"name: CI",b"name: &a CI"),
    BASE.replace(b"name: CI",b"name: !!str CI"),
    BASE.replace(b"      - run: echo generated",b"      - run: echo generated\n        continue-on-error: true"),
    BASE.replace(b"node tests/extension-web.cjs",b"node tests/extension-web.cjs\n          node tests/extension-web.cjs"),
])
def test_hostile_profile(raw):
    with pytest.raises(ValueError):
        ci._profile(files(raw))


def test_additional_workflow_withheld():
    data=files()
    data[".github/workflows/extra.yaml"]=b"unknown"
    with pytest.raises(ValueError,match="workflow source"):
        ci._profile(data)


def test_exact_package_replay(tmp_path):
    repo,*_=make_chain.__wrapped__(tmp_path)
    write(repo,ci.WORKFLOW,BASE)
    write(repo,"apps/web/tests/extension-web.cjs",b"//generated")
    old=commit(repo,"generated CI before")
    old_archive=tmp_path/"old.zip"
    old_m=build_package(repo,old,old_archive)
    write(repo,ci.WORKFLOW,BASE.replace(b"node tests/extension-web.cjs",
                                      b"node tests/extension-web.cjs\n          node tests/extension-web-v2.cjs"))
    write(repo,"apps/web/tests/extension-web-v2.cjs",b"//generated successor")
    new=commit(repo,"generated CI after")
    new_archive=tmp_path/"new.zip"
    new_m=build_package(repo,new,new_archive)
    args=(repo,old,old_archive,digest(old_archive.read_bytes()),old_m["source_inventory_sha256"],
          new,new_archive,digest(new_archive.read_bytes()),new_m["source_inventory_sha256"])
    raw=ci.review(*args)
    assert raw==ci.review(*args)
    obj=json.loads(raw)
    assert obj["changes"]["job_ordered_step_sequence_changed"]==["web-build"]
    assert obj["changes"]["literal_web_contract_added"]==["apps/web/tests/extension-web-v2.cjs"]
    assert obj["changes"]["tracked_web_contract_added"]==["apps/web/tests/extension-web-v2.cjs"]
    assert obj["changes"]["deployment_guard_checks_changed"]==[]
    assert not any(obj["assertions"].values())
    assert b"echo generated-only" not in raw
    path=tmp_path/"drift.json"
    ci.persist(path,raw)
    assert ci.verify(*args,path,digest(raw))["verified"]
    with pytest.raises((ValueError,OSError)):
        ci.persist(path,raw)
    with pytest.raises(ValueError):
        ci.review(*args[:3],"a"*64,*args[4:])
