"""Explicit content-addressed proof archive, local restart and failure witnesses."""
from __future__ import annotations

import copy
import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from quantai_api import main, recipe_cli
from quantai_api import result_archive as archive_module
from quantai_api.contract import canonical_json, contract_inventory
from quantai_api.offline_client import ClientContractError, admit_contract, execute_local, response_receipt
from quantai_api.recipe_document import conditional_document, draft_document, import_document
from quantai_api.result_archive import ResultArchive
from quantai_api.result_document import aggregate_result, proof_bundle


@pytest.fixture(scope="module")
def contract():
    schema=main.app.openapi()
    inventory=contract_inventory(schema)
    return admit_contract(canonical_json(schema),inventory,expected_sha256=inventory["canonical_schema_sha256"])


@pytest.fixture(scope="module")
def bundles(contract):
    doc=draft_document(contract,{"method":"GET","route":"/runs","query":{"limit":2}})
    recipe=import_document(contract,doc)
    with TestClient(main.app) as client:
        response,_=execute_local(client,recipe)
        prior=aggregate_result(contract,doc,response_receipt(recipe,response))
        first=proof_bundle(contract,{"document":doc,"result":prior})
        conditional=conditional_document(contract,doc,prior["receipt"])
        c_recipe=import_document(contract,conditional)
        c_response,_=execute_local(client,c_recipe)
        result=aggregate_result(contract,conditional,response_receipt(c_recipe,c_response),
                                parent_document=doc,parent_result=prior)
        second=proof_bundle(contract,{"document":conditional,"result":result,
                                      "parent_document":doc,"parent_result":prior})
    return first,second


def test_opt_in_store_reopen_conditional_and_idempotence(contract,bundles,tmp_path):
    archive=ResultArchive(contract,tmp_path)
    with pytest.raises(ClientContractError):
        archive.store(bundles[0])
    assert not list(tmp_path.iterdir())
    first=archive.store(bundles[0],include_recipe=True)
    second=archive.store(bundles[1],include_recipe=True)
    assert first["created"] and second["created"]
    reloaded=ResultArchive(contract,tmp_path)
    inventory=reloaded.inventory()
    assert inventory["entry_count"]==2
    assert inventory["records"]==sorted(inventory["records"],key=lambda row:row["bundle_sha256"])
    assert inventory["archive_bytes"]==sum(len(canonical_json(bundle)) for bundle in bundles)
    assert reloaded.inventory()==inventory
    metadata=reloaded.get(bundles[0]["bundle_sha256"])
    assert metadata["record"]["response_bytes"]==858
    assert metadata["record"]["response_sha256"]=="c3e6da78a4c3239e1a5fac5efb2b952ba77d2209d607e380d0aaade0f02a2b23"
    assert "document" not in metadata and "entry" not in metadata
    conditional=reloaded.get(bundles[1]["bundle_sha256"])
    assert conditional["record"]["status_code"]==304 and conditional["record"]["response_bytes"]==0
    assert conditional["record"]["effective_representation"]["bytes"]==858
    assert reloaded.get(bundles[1]["bundle_sha256"],include_recipe=True)==bundles[1]
    again=reloaded.store(bundles[0],include_recipe=True)
    assert not again["created"]
    assert reloaded.inventory()==inventory
    assert {p.name for p in tmp_path.iterdir()}=={f"quantai-result-{b['bundle_sha256']}.json" for b in bundles}


@pytest.mark.parametrize("kind",["tamper","space","wrong_name"])
def test_corrupt_entry_refused_and_never_overwritten(contract,bundles,tmp_path,kind):
    archive=ResultArchive(contract,tmp_path)
    bundle=bundles[0]
    archive.store(bundle,include_recipe=True)
    digest=bundle["bundle_sha256"]
    path=tmp_path/f"quantai-result-{digest}.json"
    if kind=="tamper":
        damaged=copy.deepcopy(bundle)
        damaged["entry"]["result"]["receipt"]["response_bytes"]=1
        path.write_bytes(canonical_json(damaged))
    elif kind=="space":
        path.write_bytes(path.read_bytes()+b"\n")
    else:
        wrong=tmp_path/f"quantai-result-{'0'*64}.json"
        path.rename(wrong)
        path=wrong
    before=path.read_bytes()
    with pytest.raises(ClientContractError):
        archive.inventory()
    with pytest.raises(ClientContractError):
        archive.store(bundle,include_recipe=True)
    assert path.read_bytes()==before


@pytest.mark.parametrize("digest",["../outside","0"*63,"A"*64,"0"*64])
def test_invalid_or_missing_digest_rejected(contract,tmp_path,digest):
    archive=ResultArchive(contract,tmp_path)
    with pytest.raises(ClientContractError):
        archive.get(digest)


def test_foreign_contract_and_missing_directory(contract,bundles,tmp_path):
    from dataclasses import replace
    archive=ResultArchive(contract,tmp_path)
    archive.store(bundles[0],include_recipe=True)
    foreign=replace(contract,schema_sha256="1"*64)
    with pytest.raises(ClientContractError):
        ResultArchive(foreign,tmp_path).inventory()
    with pytest.raises(ClientContractError):
        ResultArchive(contract,tmp_path/"not-created")
    assert not (tmp_path/"not-created").exists()


def test_abandoned_lock_never_deleted(contract,bundles,tmp_path):
    lock=tmp_path/archive_module._LOCK
    lock.write_bytes(b"existing lock")
    archive=ResultArchive(contract,tmp_path)
    with pytest.raises(ClientContractError,match="lock"):
        archive.store(bundles[0],include_recipe=True)
    assert lock.read_bytes()==b"existing lock"
    assert archive.inventory()["entry_count"]==0


def test_atomic_no_overwrite_failure_cleans_owned_temp(contract,bundles,tmp_path,monkeypatch):
    archive=ResultArchive(contract,tmp_path)
    def fail(*args):
        raise OSError("unsupported atomic link")
    monkeypatch.setattr(archive_module.os,"link",fail)
    with pytest.raises(ClientContractError):
        archive.store(bundles[0],include_recipe=True)
    assert not list(tmp_path.iterdir())


def test_no_replace_external_conflict_preserved(contract,bundles,tmp_path,monkeypatch):
    archive=ResultArchive(contract,tmp_path)
    def conflict(source,dest):
        dest.write_bytes(b"external writer content")
        raise FileExistsError("conflict")
    monkeypatch.setattr(archive_module.os,"link",conflict)
    with pytest.raises(ClientContractError):
        archive.store(bundles[0],include_recipe=True)
    target=tmp_path/f"quantai-result-{bundles[0]['bundle_sha256']}.json"
    assert target.read_bytes()==b"external writer content"
    assert list(tmp_path.iterdir())==[target]


def test_cooperating_concurrent_same_key_publication(contract,bundles,tmp_path):
    def store(_):
        try:
            return ResultArchive(contract,tmp_path).store(bundles[0],include_recipe=True)
        except ClientContractError:
            return None  # competing writer may encounter deliberate lock refusal
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(store,range(2)))
    assert sum(bool(row and row["created"]) for row in results)==1
    final=ResultArchive(contract,tmp_path)
    assert final.inventory()["entry_count"]==1
    assert not final.store(bundles[0],include_recipe=True)["created"]


def test_capacity_and_invalid_filename(contract,bundles,tmp_path,monkeypatch):
    archive=ResultArchive(contract,tmp_path)
    monkeypatch.setattr(archive_module,"MAX_ARCHIVE_FILES",1)
    archive.store(bundles[0],include_recipe=True)
    with pytest.raises(ClientContractError,match="capacity"):
        archive.store(bundles[1],include_recipe=True)
    assert archive.inventory()["entry_count"]==1
    (tmp_path/"quantai-result-bad.json").write_bytes(b"{}")
    with pytest.raises(ClientContractError,match="filename"):
        archive.inventory()


def test_total_byte_and_directory_scan_bounds(contract,bundles,tmp_path,monkeypatch):
    archive=ResultArchive(contract,tmp_path)
    monkeypatch.setattr(archive_module,"MAX_ARCHIVE_BYTES",1)
    with pytest.raises(ClientContractError,match="capacity"):
        archive.store(bundles[0],include_recipe=True)
    assert not list(tmp_path.iterdir())
    (tmp_path/"a").write_bytes(b"")
    (tmp_path/"b").write_bytes(b"")
    monkeypatch.setattr(archive_module,"MAX_DIRECTORY_ENTRIES",1)
    with pytest.raises(ClientContractError,match="scan"):
        archive.inventory()


def test_symlink_entry_refused(contract,bundles,tmp_path):
    target=tmp_path/"unrelated.json"
    target.write_bytes(canonical_json(bundles[0]))
    path=tmp_path/f"quantai-result-{bundles[0]['bundle_sha256']}.json"
    try:
        path.symlink_to(target)
    except OSError:
        pytest.skip("local symlink creation privilege unavailable")
    with pytest.raises(ClientContractError):
        ResultArchive(contract,tmp_path).inventory()
    assert target.read_bytes()==canonical_json(bundles[0])


def test_cli_explicit_storage_and_retrieval(contract,bundles,tmp_path,capsys):
    directory=tmp_path/"archive"
    directory.mkdir()
    file=tmp_path/"input.json"
    file.write_text(json.dumps(bundles[0]),encoding="utf-8")
    def call(name,*args):
        code=recipe_cli.main([name,"--directory",str(directory),*args])
        captured=capsys.readouterr()
        return code,json.loads(captured.out) if captured.out else None
    assert call("result-archive-store","--input",str(file))[0]==2
    assert not list(directory.iterdir())
    code,stored=call("result-archive-store","--input",str(file),"--include-recipe")
    assert code==0 and stored["created"]
    assert call("result-archive-list")[1]["entry_count"]==1
    digest=bundles[0]["bundle_sha256"]
    assert "entry" not in call("result-archive-get","--digest",digest)[1]
    assert call("result-archive-get","--digest",digest,"--include-recipe")[1]==bundles[0]

def test_nonregular_archive_entry_and_reparse_classification(contract,bundles,tmp_path):
    import stat
    from types import SimpleNamespace
    assert archive_module._is_link(SimpleNamespace(st_mode=stat.S_IFLNK))
    assert archive_module._is_link(SimpleNamespace(st_mode=stat.S_IFREG,
        st_file_attributes=getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",1024)))
    path=tmp_path/f"quantai-result-{bundles[0]['bundle_sha256']}.json"
    path.mkdir()
    with pytest.raises(ClientContractError):
        ResultArchive(contract,tmp_path).inventory()
