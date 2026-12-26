"""Browser-ready local generated demo index; preserves native exact output inventory."""
from __future__ import annotations

import tempfile
from html import escape
from html.parser import HTMLParser
from pathlib import Path

from quantai.paper.model import strict_json
from quantai.research import pilot_lane_launcher as launch
from quantai.research import pilot_output_handoff as handoff
from quantai.research import private_validation_project as paths
from quantai.research.external_strategy_validation import write_receipt

INDEX='index.html'
DEMO='demo'
CAP=65536
LABELS={
    'return-overview.html':('1. Start with return validation','See the generated return, benchmark, cost and drawdown example.'),
    'return-challenges.html':('2. Inspect technical controls','See eight generated controls, including deliberately rejected wrong inputs.'),
    'return-integration.html':('3. Inspect separate-series integration','See the matched date support and descriptive native result.'),
    'risk-stress-review.html':('Inspect hypothetical portfolio stress','See generated valuation and sensitivity. These four fixtures are separate, not linked accounts.'),
    'return-parity.json':('Return workflow parity JSON','Technical comparison of native return paths.'),
    'return-challenges.json':('Return control detail JSON','Machine-readable generated control outcomes.'),
    'return-generated-job-backup.zip':('Generated job backup ZIP','Opaque generated example; not needed to browse or run this index.'),
    'PRIVATE-return-journey-reference.json':('Private return journey reference','Describes the original full native journey, not this retained subset.'),
    'PRIVATE-return-trial-reference.json':('Private return trial reference','Original full trial commitment.'),
    'risk-nav-receipt.json':('Paired NAV arithmetic JSON','Separate generated NAV validation.'),
    'risk-ledger-receipt.json':('Declared fill reconciliation JSON','Separate generated fill ledger, not actual orders.'),
    'risk-portfolio-receipt.json':('Portfolio valuation JSON','Separate generated valuation result.'),
    'risk-stress-receipt.json':('Hypothetical stress JSON','Separate generated sensitivity result.'),
    'risk-stress-review.json':('Risk review JSON','Machine-readable generated review.'),
    'PRIVATE-risk-completion.json':('Private risk completion reference','Original generated risk native commitments.'),
    launch.COMPLETE:('Private launch completion','Exact native retained artifact inventory.'),
    launch.START:('Original text guide','Unchanged source guide; Markdown viewer optional.'),
}
PRIMARY=('return-overview.html','return-challenges.html','return-integration.html','risk-stress-review.html')
TASK_LABELS={'date_support':'Exact date support','matched_benchmark':'Matched benchmark','hypothetical_costs':'Hypothetical costs','private_backup_reverify':'Private backup/reverification',
             'paired_nav':'Paired NAV arithmetic','declared_fill_reconciliation':'Declared fill reconciliation','portfolio_valuation':'Portfolio valuation','hypothetical_stress':'Hypothetical stress',
             'forecast_operational':'Operational forecast','shared_account_linkage':'Linked accounts','web_customer_workflow':'Customer web workflow','live_execution':'Live execution'}
CSS="""*{box-sizing:border-box}body{margin:0;background:#f4f7fa;color:#172c42;font:1rem/1.55 system-ui,sans-serif}main,header>div{max-width:68rem;margin:auto;padding:1.1rem}header{background:#112f49;color:white}h1{font-size:clamp(1.7rem,5vw,3rem);margin:.4rem 0}h2{font-size:1.4rem}p{max-width:70ch}.notice{border-left:5px solid #c36e18;background:#fff4e1;padding:1rem}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,17rem),1fr));gap:1rem}.card,details{background:white;border:1px solid #bccbd7;border-radius:.65rem;padding:1rem;margin:.3rem 0}.card a{display:block;margin-bottom:.5rem;font-weight:700;color:#075985}summary{cursor:pointer;font-weight:700}a{color:#075985;overflow-wrap:anywhere}a:focus-visible,summary:focus-visible{outline:3px solid #cb7300;outline-offset:4px}.skip{position:absolute;left:1rem;top:-6rem;padding:.7rem;background:white;color:#172c42}.skip:focus{top:1rem}.badge{border:1px solid #95c9cc;display:inline-block;padding:.2rem .6rem;border-radius:1rem}li{margin:.65rem 0}.muted{color:#405870}.proof{font-size:.9rem}.no{font-weight:700}footer{padding:1rem;border-top:1px solid #bccbd7} @media print{header{background:white;color:#172c42}.skip{display:none}}"""


def must(ok,message):
    if not ok:
        raise ValueError(message)


def link(n):
    title,description=LABELS[n]
    return f'<a href="demo/{escape(n,quote=True)}">{escape(title)}</a><p class="muted">{escape(description)}</p>'


def render(files,launch_pin):
    doc=handoff.validate_launch(files,launch_pin)
    must(set(files)<=set(LABELS),'unclassified navigation artifact')
    items=[n for n in PRIMARY if n in files]
    secondary=sorted(set(files)-set(items))
    status=[]
    if 'return_audit' in doc['lanes']:
        controls=strict_json(files['return-challenges.json'])
        must(controls['technical_gates_completed']==8 and controls['observed_human_evaluations']==0
             and controls['actual_buyer_acceptance']=='not_established','unexpected generated control status')
        status.append('Eight generated return controls; no human evaluation recorded.')
    if 'risk_arithmetic' in doc['lanes']:
        risk=strict_json(files['PRIVATE-risk-completion.json'])
        must(risk['workflow_acceptance']=='supported_arithmetic_pass' and risk['cross_workflow_account_linkage_asserted'] is False
             and not any(risk['authorization'].values()),'unexpected risk arithmetic scope')
        status.append('Four separate generated risk arithmetic workflows; no linked account claim.')
    required='; '.join(TASK_LABELS[x] for x in doc['required'])
    deferred='; '.join(TASK_LABELS[x] for x in doc['deferred_optional']) or 'None requested'
    cards=''.join('<article class="card">'+link(n)+'</article>' for n in items)
    advanced=''.join('<li>'+link(n)+'</li>' for n in secondary)
    proof=''.join('<li>'+escape(x)+'</li>' for x in status)
    html=f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-src 'none'">
<title>QuantAI | Private generated pilot</title><style>{CSS}</style></head><body><a class="skip" href="#main">Skip to demo</a>
<header><div><span class="badge">Private local example · generated data</span><h1>QuantAI pilot walkthrough</h1><p>Open the browser-ready demonstration reports in order. No server, package installation or account needed.</p></div></header>
<main id="main"><section class="notice" aria-labelledby="scope"><h2 id="scope">What is actually included</h2><p><strong>Required:</strong> {escape(required)}.</p><p><strong>Deferred:</strong> {escape(deferred)}.</p><p class="no">Generated technical evidence only. No actual buyer, live order, commercial permission or market-performance claim.</p></section>
<section><h2>Open the demo</h2><p>Use the browser Back button or return to this index after each report. Keep all files local and together.</p><div class="grid">{cards}</div></section>
<section><h2>Read the evidence correctly</h2><ul>{proof}</ul><p>Native reference manifests describe original workflows, not additional tests or the smaller retained folder. These reports have synthetic numerical examples only.</p></section>
<section><details><summary>Technical artifacts and original references ({len(secondary)})</summary><p>Optional for a first walkthrough. JSON files are plain local evidence; the ZIP is an opaque example backup, not executed.</p><ul>{advanced}</ul></details></section>
<footer><p>Independent rights and owner review and consented evaluator evidence remain pending. This index adds navigation, not new technical or customer evidence. A later offline integrity check is not a fresh native source replay.</p></footer></main></body></html>'''.encode()
    must(0<len(html)<=CAP,'index size bound')
    validate_links(html,set(files))
    return html


class IndexParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links=[]
        self.ids=set()
        self.unsafe=False

    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='a':
            self.links.append(a.get('href'))
        if 'id' in a:
            self.ids.add(a['id'])
        if tag in {'script','iframe','object','embed','form','link','img','video','audio'} or any(k.startswith('on') or k=='src' for k in a):
            self.unsafe=True


def validate_links(html,names):
    p=IndexParser()
    p.feed(html.decode('utf-8'))
    expected={'#main'}|{'demo/'+n for n in names}
    must(not p.unsafe and 'main' in p.ids and set(p.links)==expected and len(p.links)==len(expected),'index link graph differs from exact local inventory')


def check_tree(output,files,html):
    output=paths._output_path(output)
    paths._directory(output)
    must({n.name for n in output.iterdir()}=={INDEX,DEMO},'unexpected navigation root inventory')
    paths._directory(output/DEMO)
    paths._readback(output/DEMO,files)
    must(paths.read_bounded(output/INDEX,CAP)==html,'navigation index bytes differ')


def build(repo,revision,request,request_pin,scope_dir,scope_pin,lanes,archive,archive_pin,launch_pin,output):
    output=paths._output_path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError('fresh local navigation folder required')
    _,files=handoff.archive_read(archive,archive_pin,launch_pin)
    # Never expose linked archived HTML until it matches a full trusted native source replay.
    with tempfile.TemporaryDirectory(prefix='quantai-demo-navigation-') as tmp:
        restored=Path(tmp)/'demo'
        handoff.restore(archive,archive_pin,launch_pin,restored)
        must(launch.verify(repo,revision,request,request_pin,scope_dir,scope_pin,lanes,restored,launch_pin)['verified'],'native source replay failed')
    html=render(files,launch_pin)
    output.mkdir()
    handoff.restore(archive,archive_pin,launch_pin,output/DEMO)
    write_receipt(output/INDEX,html)
    check_tree(output,files,html)
    return {'index_sha256':paths._sha(html),'local_file_links':len(files),'current_source_replay_verified':True,'external_sharing':False}


def verify(archive,archive_pin,launch_pin,output,expected):
    _,files=handoff.archive_read(archive,archive_pin,launch_pin)
    html=render(files,launch_pin)
    must(paths._sha(html)==paths._pin(expected),'navigation pin differs')
    check_tree(output,files,html)
    return {'verified':True,'index_sha256':expected,'local_file_links':len(files),'current_source_replay_verified':False,'external_sharing':False}
