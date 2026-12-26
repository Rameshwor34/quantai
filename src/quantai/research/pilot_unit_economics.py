"""Local hypothetical pilot pricing unit economics, exact arithmetic only."""
from __future__ import annotations

import re
from fractions import Fraction
from html import escape
from pathlib import Path

from quantai.paper.model import canonical
from quantai.research import private_validation_project as paths
from quantai.research.external_strategy_validation import write_receipt

SCHEMA="quantai-pilot-unit-economics-input-v1"
RECEIPT="quantai-pilot-unit-economics-receipt-v1"
JSON="unit-economics.json"
HTML="unit-economics.html"
MAX_INPUT=16*1024
MAX_OUTPUT=64*1024
MAX_ACCOUNTS=1_000_000
MAX_MINOR=10**12
MINOR_DIGITS={"NPR":2,"USD":2,"EUR":2,"GBP":2,"JPY":0}
AUTH=dict.fromkeys(("actual_customer_adoption","actual_revenue","pricing_recommendation","financial_guarantee",
                    "valuation_or_appraisal","commercial_release","data_rights_granted","external_sharing",
                    "investment_advice","actual_orders"),False)
LIMITS=[
    "All amounts are hypothetical explicit inputs, not current prices, actual revenue, costs or customer adoption.",
    "One monthly period, single declared currency in minor units; no FX conversion, tax, discount or timing simulation.",
    "Current paid accounts pay one full month; trial accounts pay no fee. Next-month expected paid accounts use explicit retention and trial conversion assumptions.",
    "Fractional expected accounts are arithmetic expectations, not contracted customers; no cohort uncertainty or probability validation.",
    "Fixed/variable cash costs and support opportunity value are separate; economic surplus is cash surplus less opportunity cost.",
    "Unknown rights costs withhold full cash/economic margins and break-even; declared zero is a hypothetical cost only, not rights clearance.",
    "Break-even is conditional on fixed monthly and trial burden, constant per-paid contribution, and nonnegative costs; not a demand prediction.",
    "No investment advice, valuation, price recommendation, legal clearance or authorization to purchase, sell or distribute.",
]


def _must(condition,message):
    if not condition:
        raise ValueError(message)


def _int(value,maximum):
    return paths._integer(value,0,maximum)


def _hours(value):
    _must(type(value) is str and re.fullmatch(r"(?:0|[1-9][0-9]{0,5})(?:\.[0-9]{1,4})?",value),
          "hours require bounded nonnegative decimal strings")
    amount=Fraction(value)
    _must(amount<=100_000,"hours exceed bound")
    return amount


def parse(raw):
    _must(type(raw) is bytes and 0<len(raw)<=MAX_INPUT,"bounded hypothetical input required")
    p=paths._fields(paths._checked_json(raw),{"schema","mode","currency","accounts","monthly_fee_minor",
                                             "cash","support","rights"})
    _must(p["schema"]==SCHEMA and p["mode"] in ("generated_hypothetical_example","user_declared_hypothetical"),
          "explicit hypothetical scope required")
    cur=paths._fields(p["currency"],{"code","minor_digits","fx_policy"})
    code=cur["code"]
    _must(type(code) is str and code in MINOR_DIGITS and type(cur["minor_digits"]) is int
          and cur["minor_digits"]==MINOR_DIGITS[code] and cur["fx_policy"]=="none_single_currency",
          "supported exact single currency units required; no conversion")
    _int(p["monthly_fee_minor"],MAX_MINOR)
    a=paths._fields(p["accounts"],{"existing_paid","current_trial","next_month_trial","paid_retention_bps",
                                   "trial_conversion_bps"})
    for key in ("existing_paid","current_trial","next_month_trial"):
        _int(a[key],MAX_ACCOUNTS)
    for key in ("paid_retention_bps","trial_conversion_bps"):
        _int(a[key],10_000)
    cash=paths._fields(p["cash"],{"fixed_monthly_minor","paid_infrastructure_minor","trial_infrastructure_minor"})
    for value in cash.values():
        _int(value,MAX_MINOR)
    support=paths._fields(p["support"],{"fixed_hours","paid_hours_per_account","trial_hours_per_account",
                                       "hourly_opportunity_cost_minor"})
    for key in ("fixed_hours","paid_hours_per_account","trial_hours_per_account"):
        _hours(support[key])
    _int(support["hourly_opportunity_cost_minor"],MAX_MINOR)
    rights=paths._fields(p["rights"],{"fixed_monthly_minor","paid_per_account_minor","trial_per_account_minor",
                                     "rights_clearance"})
    _must(rights["rights_clearance"]=="not_established","cannot claim rights clearance through calculator")
    for key in ("fixed_monthly_minor","paid_per_account_minor","trial_per_account_minor"):
        if rights[key] is not None:
            _int(rights[key],MAX_MINOR)
    return p


def _q(value):
    return None if value is None else str(Fraction(value))


def _break_even(contribution,burden):
    if contribution is None or burden is None:
        return {"status":"withheld_unknown_rights_cost","minimum_integer_paid_accounts":None,
                "positive_contribution":None}
    if burden==0 and contribution<=0:
        return {"status":"zero_burden_nonpositive_contribution","minimum_integer_paid_accounts":0,
                "positive_contribution":False}
    if contribution<=0:
        return {"status":"no_finite_threshold_nonpositive_contribution","minimum_integer_paid_accounts":None,
                "positive_contribution":False}
    ratio=burden/contribution
    return {"status":"defined_minimum_nonnegative_surplus",
            "minimum_integer_paid_accounts":(ratio.numerator+ratio.denominator-1)//ratio.denominator,
            "positive_contribution":True}


def _period(p,paid,trial):
    fee=p["monthly_fee_minor"]
    cash,support,rights=p["cash"],p["support"],p["rights"]
    revenue=paid*fee
    infra=paid*cash["paid_infrastructure_minor"]+trial*cash["trial_infrastructure_minor"]
    hours=_hours(support["fixed_hours"])+paid*_hours(support["paid_hours_per_account"])+trial*_hours(support["trial_hours_per_account"])
    opportunity=hours*support["hourly_opportunity_cost_minor"]
    known_rights=sum((Fraction(mult)*rights[key] for key,mult in (
        ("fixed_monthly_minor",1),("paid_per_account_minor",paid),("trial_per_account_minor",trial))
        if rights[key] is not None),Fraction(0))
    known_cash=infra+cash["fixed_monthly_minor"]+known_rights
    complete=all(rights[key] is not None for key in ("fixed_monthly_minor","paid_per_account_minor","trial_per_account_minor"))
    total=known_cash if complete else None
    cash_surplus=revenue-total if complete else None
    economic_surplus=cash_surplus-opportunity if complete else None
    per_paid_cash=Fraction(cash["paid_infrastructure_minor"]+rights["paid_per_account_minor"]) if complete else None
    contribution=fee-per_paid_cash if complete else None
    per_paid_opportunity=_hours(support["paid_hours_per_account"])*support["hourly_opportunity_cost_minor"]
    economic_contribution=contribution-per_paid_opportunity if complete else None
    cash_burden=(Fraction(cash["fixed_monthly_minor"]+rights["fixed_monthly_minor"])
                 +trial*(cash["trial_infrastructure_minor"]+rights["trial_per_account_minor"])) if complete else None
    opportunity_burden=(_hours(support["fixed_hours"])+trial*_hours(support["trial_hours_per_account"]))*support["hourly_opportunity_cost_minor"]
    return {"paid_accounts_exact":_q(paid),"trial_accounts_exact":_q(trial),"recurring_revenue_minor":_q(revenue),
            "infrastructure_cash_minor":_q(infra),"fixed_cash_minor":_q(cash["fixed_monthly_minor"]),
            "known_rights_cash_subtotal_minor":_q(known_rights),"known_cash_subtotal_minor":_q(known_cash),
            "rights_cost_status":"hypothetical_complete" if complete else "unknown_withheld",
            "full_cash_cost_minor":_q(total),"support_hours_exact":_q(hours),
            "support_opportunity_cost_minor":_q(opportunity),
            "economic_total_cost_minor":_q(total+opportunity if complete else None),
            "cash_surplus_minor":_q(cash_surplus),"economic_surplus_minor":_q(economic_surplus),
            "cash_margin_fraction":_q(cash_surplus/revenue if complete and revenue>0 else None),
            "economic_margin_fraction":_q(economic_surplus/revenue if complete and revenue>0 else None),
            "margin_status":"withheld_unknown_rights_cost" if not complete else
                            "undefined_zero_revenue" if revenue==0 else "hypothetical_defined",
            "per_paid_cash_contribution_minor":_q(contribution),
            "per_paid_economic_contribution_minor":_q(economic_contribution),
            "cash_break_even":_break_even(contribution,cash_burden),
            "economic_break_even":_break_even(economic_contribution,cash_burden+opportunity_burden if complete else None)}


def calculate(raw):
    p=parse(raw)
    a=p["accounts"]
    retained=Fraction(a["existing_paid"]*a["paid_retention_bps"],10_000)
    converted=Fraction(a["current_trial"]*a["trial_conversion_bps"],10_000)
    return {"schema":RECEIPT,"mode":p["mode"],"currency":p["currency"]["code"],
            "minor_digits":p["currency"]["minor_digits"],
            "scope":"hypothetical_single_currency_monthly_scenario_only",
            "unknown_rights_cost_fields":sorted(k for k,v in p["rights"].items() if v is None),
            "current_month":_period(p,Fraction(a["existing_paid"]),Fraction(a["current_trial"])),
            "next_month_expected_accounts":{"retained_paid_exact":_q(retained),"converted_trial_exact":_q(converted),
                                            "expected_total_paid_exact":_q(retained+converted)},
            "next_month_expected":_period(p,retained+converted,Fraction(a["next_month_trial"])),
            "authorization":dict(AUTH),"limitations":LIMITS}


def _render(body):
    out=['<!doctype html><html lang="en"><head><meta charset="utf-8">',
         '<meta name="viewport" content="width=device-width,initial-scale=1">',
         """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">""",
         '<title>Hypothetical pilot unit economics</title><style>body{font:16px/1.5 system-ui,sans-serif;color:#173045;background:#eef4f6}',
         'main{max-width:900px;margin:auto;padding:20px}section,header{background:white;padding:16px;margin-bottom:12px;border:1px solid #c6d5df}',
         'table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:7px;border-bottom:1px solid #dce4eb}.warn{background:#fff0db;padding:8px}',
         '</style></head><body><main><header><h1>Hypothetical pilot unit economics</h1>',
         '<p class="warn">Illustrative arithmetic only. No pricing recommendation, customer forecast, investment advice or release clearance.</p>',
         '<p>Scenario mode: '+escape(body["mode"].replace("_"," "))+'</p>',
         '<p>Single currency: '+escape(body["currency"])+'. Amounts shown in minor units (exact rational strings); no FX.</p></header>']
    for key,label in (("current_month","Current hypothetical month"),("next_month_expected","Next-month expected scenario")):
        x=body[key]
        out.append('<section><h2>'+label+'</h2><table><tbody>')
        for field,value in x.items():
            if type(value) is dict:
                value=value["status"]+"; minimum paid accounts: "+str(value["minimum_integer_paid_accounts"])
            value="Withheld / unavailable" if value is None else str(value)
            out.append('<tr><th scope="row">'+escape(field.replace("_"," "))+'</th><td>'+escape(value)+'</td></tr>')
        out.append('</tbody></table></section>')
    out.append('<section><h2>Expected next-month account arithmetic</h2><ul>')
    out.extend('<li>'+escape(k.replace("_"," "))+': '+escape(v)+'</li>' for k,v in body["next_month_expected_accounts"].items())
    out.append('</ul><p>Unknown rights cost fields: '+escape(', '.join(body["unknown_rights_cost_fields"]) or 'none declared')+'</p></section>')
    out.extend(['<section><h2>Assumptions and limitations</h2><ul>',*('<li>'+escape(s)+'</li>' for s in body["limitations"]),
                '</ul></section></main></body></html>\n'])
    return ''.join(out).encode("utf-8")


def compose(source: Path,pin: str):
    source=paths._manifest_path(source)
    raw=paths._read_pin(source,pin,MAX_INPUT)
    body=calculate(raw)
    html=_render(body)
    body["source_sha256"]=pin
    body["html_sha256"]=paths._sha(html)
    receipt=canonical({**body,"content_sha256":paths._sha(canonical(body))})+b"\n"
    _must(paths._read_pin(source,pin,MAX_INPUT)==raw,"source changed")
    _must(all(0<len(x)<=MAX_OUTPUT for x in (html,receipt)),"output exceeds bound")
    return {HTML:html,JSON:receipt}


def _check(directory,files):
    paths._directory(directory)
    paths._inventory(directory,set(files))
    for name,blob in files.items():
        _must(paths.read_bounded(directory/name,MAX_OUTPUT)==blob,"output readback differs")


def _result(files):
    return {"verified":True,"receipt_sha256":paths._sha(files[JSON]),"html_sha256":paths._sha(files[HTML]),
            "commercial_release_cleared":False,"financial_guarantee":False,"pricing_recommendation":False}


def create(directory: Path,source: Path,pin: str):
    directory=paths._output_path(directory)
    if directory.exists() or directory.is_symlink():
        raise FileExistsError("fresh scenario directory required")
    files=compose(source,pin)
    directory.mkdir()
    write_receipt(directory/HTML,files[HTML])
    _check(directory,{HTML:files[HTML]})
    write_receipt(directory/JSON,files[JSON])
    _check(directory,files)
    return _result(files)


def verify(directory: Path,expected: str,source: Path,pin: str):
    directory=paths._output_path(directory)
    paths._directory(directory)
    observed=paths._read_pin(directory/JSON,expected,MAX_OUTPUT)
    files=compose(source,pin)
    _must(observed==files[JSON],"unit economics receipt differs from recomposition")
    _check(directory,files)
    return _result(files)
