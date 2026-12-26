"""Generated results handoff integrity, fixed inventory and hostile ZIP controls."""
import io
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from quantai.research import pilot_output_handoff as m


def fixture(lanes=('return_audit',)):
    names={m.launch.START}
    if 'return_audit' in lanes:
        names|=m.RETURN_FILES
    if 'risk_arithmetic' in lanes:
        names|=m.RISK_FILES
    files={n:('generated '+n).encode() for n in names}
    body={'schema':'quantai-private-selected-pilot-launch-v1','scope':'generated_only_no_customer','revision':'a'*40,
          'request_sha256':'b'*64,'scope_sha256':'c'*64,'lanes':list(lanes),'required':(['date_support'] if lanes==('return_audit',) else ['date_support','hypothetical_stress']),
          'deferred_optional':['web_customer_workflow'],'source_reverified':True,'selected_native_outputs_replayed':True,
          'retained_original_source_or_customer_data':False,'files':m.inventory(files),'authorization':dict(m.selector.AUTH)}
    files[m.launch.COMPLETE]=m.canonical(body)+b'\n'
    return files,m.paths._sha(files[m.launch.COMPLETE])


def test_canonical_roundtrip_and_determinism():
    files,pin=fixture()
    a=m.encode(files,pin)
    assert a==m.encode(dict(reversed(list(files.items()))),pin)
    assert m.decode(a,pin)==files


def test_no_unselected_or_unknown_files():
    files,pin=fixture()
    files['risk-nav-receipt.json']=b'unknown risk lane'
    with pytest.raises(ValueError):
        m.encode(files,pin)


def test_changed_member_and_completion_refuse():
    files,pin=fixture()
    files[m.launch.START]=b'changed'
    with pytest.raises(ValueError):
        m.encode(files,pin)
    with pytest.raises(ValueError):
        m.encode(fixture()[0],'0'*64)


@pytest.mark.parametrize('schema,value',[('external_sharing',True),('actual_customer_acceptance',1)])
def test_cannot_upgrade_auth_even_if_repinned(schema,value):
    files,pin=fixture()
    d=m.strict_json(files[m.launch.COMPLETE])
    d['authorization'][schema]=value
    files[m.launch.COMPLETE]=m.canonical(d)+b'\n'
    with pytest.raises(ValueError):
        m.encode(files,m.paths._sha(files[m.launch.COMPLETE]))


@pytest.mark.parametrize('name',['../escape.txt','C:/escape.txt','return-overview.html','RETURN-OVERVIEW.HTML'])
def test_archive_unexpected_member_reject(name):
    files,pin=fixture()
    raw=m.encode(files,pin)
    buf=io.BytesIO(raw)
    with zipfile.ZipFile(buf,'a') as z:
        if name=='return-overview.html':
            with pytest.warns(UserWarning):
                z.writestr(name,b'evil')
        else:
            z.writestr(name,b'evil')
    with pytest.raises(ValueError):
        m.decode(buf.getvalue(),pin)


def test_appended_or_mutated_zip_rejected():
    files,pin=fixture()
    raw=m.encode(files,pin)
    with pytest.raises(ValueError):
        m.decode(raw+b'junk',pin)
    d=bytearray(raw)
    d[20]=255-d[20]
    with pytest.raises(ValueError):
        m.decode(bytes(d),pin)


def test_restore_and_tamper_no_source_claim(tmp_path):
    files,pin=fixture()
    raw=m.encode(files,pin)
    a=tmp_path/'result.zip'
    a.write_bytes(raw)
    ap=m.paths._sha(raw)
    out=tmp_path/'restored'
    assert m.verify(a,ap,pin)['current_source_replay_verified'] is False
    assert m.restore(a,ap,pin,out)['restored_exact_generated_demo']
    assert m.verify_restored(a,ap,pin,out)['archive_integrity_verified']
    with pytest.raises(FileExistsError):
        m.restore(a,ap,pin,out)
    (out/m.launch.START).write_bytes(b'changed')
    with pytest.raises(ValueError):
        m.verify_restored(a,ap,pin,out)


def test_bad_archive_pin_no_restore(tmp_path):
    files,pin=fixture()
    a=tmp_path/'result.zip'
    a.write_bytes(m.encode(files,pin))
    out=tmp_path/'restored'
    with pytest.raises(ValueError):
        m.restore(a,'0'*64,pin,out)
    assert not out.exists()


def test_clean_checkout_stdlib_cli():
    root=Path(__file__).resolve().parents[1]
    env={k:v for k,v in os.environ.items() if k.upper()!='PYTHONPATH'}
    p=subprocess.run([sys.executable,'-I','-S','-B',str(root/'scripts/backup_private_pilot_outputs.py'),'--help'],cwd=root,env=env,capture_output=True,timeout=15,check=False)
    assert p.returncode==0 and b'verify-restored' in p.stdout


def test_nonminimal_scope_repin_refused():
    files,pin=fixture(('return_audit','risk_arithmetic'))
    d=m.strict_json(files[m.launch.COMPLETE])
    d['required']=['date_support']
    files[m.launch.COMPLETE]=m.canonical(d)+b'\n'
    with pytest.raises(ValueError):
        m.encode(files,m.paths._sha(files[m.launch.COMPLETE]))


def test_invalid_manifest_type_readback(tmp_path):
    p=tmp_path/'demo'
    p.mkdir()
    raw=b'[]'
    (p/m.launch.COMPLETE).write_bytes(raw)
    with pytest.raises(ValueError):
        m.read_launch(p,m.paths._sha(raw))
