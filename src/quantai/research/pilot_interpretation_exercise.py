"""No-submission first-time evaluator exercise from exact generated walkthrough."""
from __future__ import annotations

from fractions import Fraction
from html import escape

from quantai.paper.journal import _checked_local_path
from quantai.paper.model import strict_json
from quantai.research import pilot_demo_navigation as nav
from quantai.research import pilot_output_handoff as handoff
from quantai.research import private_validation_project as paths
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.generated_evaluator_challenges import GATES

NAME='interpretation.html'
CAP=65536


def must(ok,message):
    if not ok:
        raise ValueError(message)


def card(title,source,prompt,correct,reason,boundary):
    return {'title':title,'source':source,'prompt':prompt,'correct':correct,'reason':reason,'boundary':boundary}


def tasks(files,launch_pin):
    doc=handoff.validate_launch(files,launch_pin)
    result=[]
    if 'return_audit' in doc['lanes']:
        p=strict_json(files['return-parity.json'])
        c=strict_json(files['return-challenges.json'])
        must(p['mode']=='generated_fixture' and p['declared_basis']=='gross' and p['matched_observations']==4 and p['native_nominal_unobserved_slots']==1
             and p['all_native_descriptive_fields_equal'] is True and p['native_parsed_observations_equal'] is True
             and p['onboarding_preparation_dispatched_native'] is False and not any(p['authorization'].values()),'unexpected generated parity result')
        must(p['native_cost_scenario_count']==5 and p['native_cost_sensitivity_status']=='available' and p['turnover_declared'] is True,'unexpected generated cost support')
        controls={x['id']:x['outcome'] for x in c['gates']}
        must(c['technical_gates_completed']==8 and c['observed_human_evaluations']==0 and c['actual_buyer_acceptance']=='not_established'
             and len(c['gates'])==8 and controls=={k:'passed_generated_technical_control' for k,_ in GATES}
             and {'ledger_mismatch','wrong_source_pin','archive_and_restore'}<=set(controls) and not any(c['authorization'].values()),'unexpected generated control results')
        result.extend([
            card('Date support: equality is not completeness','return-parity.json',
                 'The two return paths have four matched observations. Which conclusion is supported: complete independent exchange coverage, or agreement on supplied observations only?',
                 'Agreement on supplied observations only.',
                 'Both native descriptive fields agree on four observations; one nominal slot was unobserved. The expected date ledger was caller-declared. Preparation alone does not invoke native scoring.',
                 'No independently verified exchange calendar, no market authenticity, and no training-leakage conclusion.'),
            card('Costs: test scenarios, not achieved execution costs','return-parity.json',
                 'Five cost sensitivity scenarios are available. Is this evidence of actual trading fees or only conditional arithmetic under supplied turnover?',
                 'Conditional arithmetic under declared turnover.',
                 'The generated example supplies turnover and a gross basis. The native status is available and includes five scenarios. Each scenario is hypothetical, not an observed fill or broker invoice.',
                 'No real cost, slippage, market impact, financial advice or execution claim.'),
            card('Refusal: changed inputs can be rehashed but still wrong','return-challenges.html',
                 'Imagine the expected-date ledger changes to disagree with the two series and someone computes a new hash. Should the validator accept it because that new hash matches?',
                 'No. Refuse the mismatched declared support.',
                 'The generated controls explicitly require refusal of the re-pinned mismatched ledger before scoring; a wrong original pin is also refused. Hashes establish byte identity, not calendar compatibility.',
                 'The successful negative control is expected refusal, not a strategy failure, financial loss or independently authenticated source.'),
            card('Backup: replay proves more than archive readability','return-challenges.html',
                 'A damaged backup has a new matching hash. Is readability alone sufficient, or must exact recovery and native source replay agree?',
                 'Require exact recovery and native replay.',
                 'The generated archive_and_restore control passed by refusing repinned damage, restoring the original archive, and recomputing the native job from the original generated inputs.',
                 'This does not establish customer backup policy, actual disaster recovery or production resilience.'),
        ])
    if 'risk_arithmetic' in doc['lanes']:
        n=strict_json(files['risk-nav-receipt.json'])
        f=strict_json(files['risk-ledger-receipt.json'])
        s=strict_json(files['risk-stress-review.json'])
        must(n['status']=='validated_local_arithmetic' and n['coverage']['paired_nav_observations']==4
             and n['coverage']['contiguous_nominal_intervals']==3 and n['normalization']['return_intervals']==3 and n['controls']['initial_nav_anchor_not_return'] is True
             and Fraction(n['normalization']['exact_endpoint_total_returns']['strategy'])==Fraction(-19,250),'unexpected generated NAV result')
        must(f['status']=='matched_declared_snapshots' and f['cash_conservation'] is True and f['inventory']['conservation'] is True
             and f['coverage']['fill_count']==3 and f['inventory']['mismatch_count']==0,'unexpected generated fill result')
        scenarios=s['scenario_reviews']
        must(s['scenario_count']==3 and len(scenarios)==3 and s['baseline']['status']=='complete_descriptive'
             and all(x['aggregate_identity_reviewed'] is True and x['status']=='complete_descriptive_sensitivity' for x in scenarios)
             and [x['ordinal'] for x in scenarios]==[1,2,3]
             and all(scenarios[0][k]==0 for k in ('currency_price_shock_count','fx_shock_count','instrument_price_overlay_count'))
             and [x['attribution_directions']['total_change_base_minor'] for x in scenarios]==['zero','decrease','increase']
             and not any(s['authorization'].values()),'unexpected generated stress result')
        result.extend([
            card('A negative toy return can pass arithmetic validation','risk-nav-receipt.json',
                 'Four paired NAV observations yield three contiguous return intervals and a synthetic strategy endpoint return of −7.6%. Does the negative return mean the arithmetic validator failed?',
                 'No. Negative performance and valid arithmetic are different things.',
                 'The first NAV is an anchor, not a return. Three contiguous intervals yield the exact ratio −19/250 = −7.6%; the receipt is validated_local_arithmetic. A negative number is not rounded away or treated as evidence of bad input.',
                 'This is toy data, not the return of an actual strategy, a prediction, or an investment recommendation.'),
            card('Snapshot reconciliation: not proof of all fills','risk-ledger-receipt.json',
                 'Three generated fills reconcile with declared cash and inventory and have zero inventory mismatches. Does that establish every transaction in a real brokerage account was captured?',
                 'No. It establishes exact reconciliation against declared snapshots only.',
                 'Cash and inventory conservation are true for the supplied generated sequence; the native status is matched_declared_snapshots. Missing real transactions cannot be ruled out from those declarations.',
                 'No actual fills, brokerage access, order permissions, independent account completeness or profit calculation.'),
            card('Stress direction: a scenario is not a prediction','risk-stress-review.html',
                 'The three generated scenarios show zero, decrease and increase in total change respectively. Is the decreasing case more likely to occur in reality?',
                 'No probability ordering is established.',
                 'The no-shock baseline produces zero change; the other two declared hypothetical shocks produce opposite directions. The arithmetic identities are reviewed, but the shocks are inputs, not fitted probabilities.',
                 'No prediction, liquidation guarantee, risk certification, realized P&L or connection between the separate NAV/fill/portfolio fixtures.'),
        ])
    return result


def render(files,launch_pin,folder,presentation='accessible'):
    must(presentation in {'accessible','legacy'},'unknown exercise presentation')
    must(paths.DIRECTORY.fullmatch(folder) is not None and not paths.DEVICE.fullmatch(folder),'unsafe local sibling name')
    cards=tasks(files,launch_pin)
    sections=[]
    for i,t in enumerate(cards,1):
        target=escape(f'{folder}/demo/{t["source"]}',quote=True)
        if presentation=='accessible':
            # Unique visible names remain useful when an assistive-technology link
            # or control list is read out of the surrounding card context.
            heading=f' id="task-{i}"'
            landmark=f' aria-labelledby="task-{i}"'
            link_text=f'Open evidence for task {i}: {t["title"]} ({t["source"].rsplit(".",1)[-1].upper()})'
            reveal_text=f'Reveal interpretation for task {i}: {t["title"]}'
        else:
            heading=landmark=''
            link_text='Open exact generated evidence'
            reveal_text='Reveal the supported interpretation'
        sections.append(f'<article class="card"{landmark}><h2{heading}>{i}. {escape(t["title"])}</h2><p><a href="{target}">{escape(link_text)}</a></p><p><strong>Think before you reveal:</strong> {escape(t["prompt"])}</p><details><summary>{escape(reveal_text)}</summary><p><strong>{escape(t["correct"])}</strong></p><p>{escape(t["reason"])}</p><p class="notice">{escape(t["boundary"])}</p></details></article>')
    body=''.join(sections)
    focus=' tabindex="-1"' if presentation=='accessible' else ''
    html=f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-src 'none'"><title>QuantAI | Interpret generated outcomes</title><style>{nav.CSS}</style></head><body><a class="skip" href="#main">Skip to exercises</a><header><div><span class="badge">Private self-guided practice</span><h1>Interpret the pilot evidence</h1><p>Start with the exact generated example, choose your own interpretation, then reveal the supported answer. No answers are collected, timed or scored.</p></div></header><main id="main"{focus}><p><a href="{escape(folder,quote=True)}/index.html">Return to the pilot walkthrough</a></p><p class="notice">Generated examples only. This page distinguishes arithmetic agreement, expected refusal and negative synthetic outcomes. It does not demonstrate real customer adoption, financial advice, market performance or source rights.</p>{body}<footer>After practice, consult the original native reports. An actual evaluator and their feedback remain unobserved; rights and owner review remain separate. This page performs no new native source test.</footer></main></body></html>'''.encode()
    must(0<len(html)<=CAP,'bounded exercise output required')
    parser=nav.IndexParser()
    parser.feed(html.decode())
    expected=['#main',f'{folder}/index.html',*[f'{folder}/demo/{x["source"]}' for x in cards]]
    must(not parser.unsafe and 'main' in parser.ids and parser.links==expected,'exercise link inventory differs')
    return html,len(cards)


def compose(archive,archive_pin,launch_pin,navigation,index_pin,presentation='accessible'):
    navigation=paths._output_path(navigation)
    must(nav.verify(archive,archive_pin,launch_pin,navigation,index_pin)['verified'],'exact navigation readback failed')
    _,files=handoff.archive_read(archive,archive_pin,launch_pin)
    return render(files,launch_pin,navigation.name,presentation)


def target(navigation,output,exists):
    navigation=paths._output_path(navigation)
    output=_checked_local_path(output,exists=exists)
    must(output.name==NAME and output.parent==navigation.parent,'exercise must be a fixed sibling of the verified navigation folder')
    return output


def create(archive,archive_pin,launch_pin,navigation,index_pin,output):
    output=target(navigation,output,False)
    if output.exists() or output.is_symlink():
        raise FileExistsError('fresh exercise file needed')
    html,count=compose(archive,archive_pin,launch_pin,navigation,index_pin)
    write_receipt(output,html)
    must(paths.read_bounded(output,CAP)==html,'exercise readback differs')
    return {'exercise_sha256':paths._sha(html),'guided_tasks':count,'human_results_collected':0,'native_source_replay_performed':False,'external_sharing':False}


def verify(archive,archive_pin,launch_pin,navigation,index_pin,output,expected):
    output=target(navigation,output,True)
    observed=paths._read_pin(output,expected,CAP)
    html,count=compose(archive,archive_pin,launch_pin,navigation,index_pin)
    if observed!=html:
        # Preserve exact previous v1 artifact verification; do not accept arbitrary
        # altered markup or silently relabel an older saved artifact as accessible.
        html,count=compose(archive,archive_pin,launch_pin,navigation,index_pin,'legacy')
    must(observed==html,'exercise result differs from independent rendering')
    return {'verified':True,'exercise_sha256':expected,'guided_tasks':count,'human_results_collected':0,'native_source_replay_performed':False,'external_sharing':False}
