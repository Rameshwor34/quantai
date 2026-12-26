"""Private results-only selected pilot backup; archive integrity is not source replay."""
from __future__ import annotations

import io
import zipfile

from quantai.paper.model import canonical, strict_json
from quantai.research import pilot_lane_launcher as launch
from quantai.research import pilot_scope_selector as selector
from quantai.research import private_validation_project as paths
from quantai.research.buyer_evaluation_kit import _checked_archive
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.public_source_package import _write_member

HANDOFF='PRIVATE-HANDOFF.json'
SCHEMA='quantai-private-generated-results-handoff-v1'
MAX_ARCHIVE=launch.CAP+128*1024
RETURN_FILES=set(launch.RETURN_EXPORT.values())
RISK_FILES={'risk-'+n for n in launch.RISK_FILES}|{'PRIVATE-risk-completion.json'}
ALLOWED=RETURN_FILES|RISK_FILES|{launch.START,launch.COMPLETE,HANDOFF}


def must(ok,message):
    if not ok:
        raise ValueError(message)


def inventory(files):
    return {n:{'bytes':len(v),'sha256':paths._sha(v)} for n,v in sorted(files.items())}


def validate_launch(files,expected):
    must(set(files)<=ALLOWED-{HANDOFF} and launch.COMPLETE in files and len(files)<=17
         and all(type(v) is bytes and 0<len(v)<=paths.MAX_RECEIPT_BYTES for v in files.values())
         and sum(map(len,files.values()))<=launch.CAP,'unexpected or oversized generated file inventory')
    raw=files[launch.COMPLETE]
    must(paths._sha(raw)==paths._pin(expected),'launch completion pin differs')
    doc=paths._fields(strict_json(raw),{'schema','scope','revision','request_sha256','scope_sha256','lanes','required','deferred_optional','source_reverified','selected_native_outputs_replayed','retained_original_source_or_customer_data','files','authorization'})
    must(raw==canonical(doc)+b'\n' and doc['schema']=='quantai-private-selected-pilot-launch-v1'
         and doc['scope']=='generated_only_no_customer' and doc['source_reverified'] is True
         and doc['selected_native_outputs_replayed'] is True and doc['retained_original_source_or_customer_data'] is False
         and doc['authorization']==selector.AUTH and all(v is False for v in doc['authorization'].values()),'invalid generated scope declaration')
    launch.bundle.buyer._revision(doc['revision'])
    paths._pin(doc['request_sha256'])
    paths._pin(doc['scope_sha256'])
    lanes=doc['lanes']
    must(type(lanes) is list and lanes in [['return_audit'],['risk_arithmetic'],['return_audit','risk_arithmetic']],'unsupported exact lane set')
    required=doc['required']
    optional=doc['deferred_optional']
    for ids in (required,optional):
        must(type(ids) is list and all(type(k) is str and k in selector.TASKS for k in ids) and ids==sorted(set(ids)),'invalid task inventory')
    must(bool(required) and not set(required)&set(optional),'invalid task declaration')
    available=set().union(*(set(selector.LANES[x]) for x in lanes))
    must(set(required)<=available and not set(optional)&available,'inconsistent task coverage')
    minimum=selector.select({'required':required,'optional':optional},set(selector.LANES))
    must(lanes in [x['lanes'] for x in minimum['minimal_lane_sets']],'nonminimal lane claim')
    expected_names={launch.START}
    if 'return_audit' in lanes:
        expected_names|=RETURN_FILES
    if 'risk_arithmetic' in lanes:
        expected_names|=RISK_FILES
    rest={n:v for n,v in files.items() if n!=launch.COMPLETE}
    must(set(rest)==expected_names and canonical(doc['files'])==canonical(inventory(rest)),'launch native artifact commitments differ')
    return doc


def read_launch(directory,expected):
    directory=paths._output_path(directory)
    raw=paths._read_pin(directory/launch.COMPLETE,expected,selector.CAP)
    manifest=strict_json(raw)
    must(type(manifest) is dict and type(manifest.get('files')) is dict,'invalid launch manifest object')
    names=set(manifest['files'])
    must(names<=ALLOWED-{HANDOFF,launch.COMPLETE} and len(names)<=16,'unexpected launch file names')
    paths._inventory(directory,names|{launch.COMPLETE})
    files={n:paths.read_bounded(directory/n,paths.MAX_RECEIPT_BYTES) for n in names}
    files[launch.COMPLETE]=raw
    validate_launch(files,expected)
    paths._readback(directory,files)
    return files


def encode(files,launch_pin):
    doc=validate_launch(files,launch_pin)
    handoff=canonical({'schema':SCHEMA,'scope':'private_generated_results_only_not_source_or_customer_data',
                       'launch_sha256':launch_pin,'lanes':doc['lanes'],'entries':inventory(files),
                       'source_replay_required_for_strong_verification':True,'external_sharing_cleared':False})+b'\n'
    full={**files,HANDOFF:handoff}
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_STORED,allowZip64=False) as z:
        for n,v in sorted(full.items()):
            _write_member(z,n,v,0o100644)
    raw=out.getvalue()
    must(len(raw)<=MAX_ARCHIVE,'archive bound exceeded')
    return raw


def decode(raw,launch_pin):
    must(type(raw) is bytes and 0<len(raw)<=MAX_ARCHIVE,'bounded ZIP required')
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            infos=z.infolist()
            names=[x.filename for x in infos]
            must(2<=len(names)<=18 and names==sorted(set(names)) and set(names)<=ALLOWED and HANDOFF in names,'unsafe or duplicate member name')
            must(all(x.compress_type==zipfile.ZIP_STORED and x.flag_bits==0 and x.file_size==x.compress_size
                     and 0<x.file_size<=paths.MAX_RECEIPT_BYTES and x.external_attr>>16==0o100644 for x in infos)
                 and sum(x.file_size for x in infos)<=launch.CAP+selector.CAP,'unsupported or oversized ZIP entry')
            files={x.filename:z.read(x) for x in infos if x.filename!=HANDOFF}
    except (zipfile.BadZipFile,RuntimeError,NotImplementedError,OverflowError) as error:
        raise ValueError('invalid archive structure') from error
    must(raw==encode(files,launch_pin),'archive metadata or content differs from canonical encoding')
    return files


def archive_read(archive,archive_pin,launch_pin):
    archive=_checked_archive(archive,True)
    raw=paths._read_pin(archive,archive_pin,MAX_ARCHIVE)
    return raw,decode(raw,launch_pin)


def result(raw,launch_pin,files,source_verified=False):
    return {'archive_sha256':paths._sha(raw),'launch_sha256':launch_pin,'demo_file_count':len(files),
            'archive_bytes':len(raw),'archive_integrity_verified':True,'current_source_replay_verified':source_verified,
            'external_sharing_cleared':False}


def build(repo,revision,request,request_pin,scope_dir,scope_pin,lanes,directory,launch_pin,archive):
    archive=_checked_archive(archive,False)
    directory=paths._output_path(directory)
    must(not archive.is_relative_to(directory),'archive must remain separate from exact demo inventory')
    if archive.exists() or archive.is_symlink():
        raise FileExistsError('fresh local ZIP required')
    files=read_launch(directory,launch_pin)
    must(launch.verify(repo,revision,request,request_pin,scope_dir,scope_pin,lanes,directory,launch_pin)['verified'],'strong native launch replay failed')
    paths._readback(directory,files)
    raw=encode(files,launch_pin)
    write_receipt(archive,raw)
    saved,rest=archive_read(archive,paths._sha(raw),launch_pin)
    must(saved==raw and rest==files,'archive writeback differs')
    return result(raw,launch_pin,files,True)


def verify(archive,archive_pin,launch_pin):
    raw,files=archive_read(archive,archive_pin,launch_pin)
    return result(raw,launch_pin,files)


def restore(archive,archive_pin,launch_pin,output):
    output=paths._output_path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError('fresh restore directory required')
    raw,files=archive_read(archive,archive_pin,launch_pin)
    # Never extractall or execute archive bytes. Preserve a partial output on I/O failure.
    output.mkdir()
    for n in sorted(set(files)-{launch.COMPLETE}):
        write_receipt(output/n,files[n])
    write_receipt(output/launch.COMPLETE,files[launch.COMPLETE])
    paths._readback(output,files)
    must(read_launch(output,launch_pin)==files,'restored inventory differs')
    return {**result(raw,launch_pin,files),'restored_exact_generated_demo':True}


def verify_restored(archive,archive_pin,launch_pin,output):
    raw,files=archive_read(archive,archive_pin,launch_pin)
    must(read_launch(output,launch_pin)==files,'restored local bytes differ')
    return {**result(raw,launch_pin,files),'restored_exact_generated_demo':True}
