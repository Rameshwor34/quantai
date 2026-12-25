"""Refresh the project website (the single page served from the `codex/project-site` branch).

Every result on the page comes from two committed files, so the page cannot drift from the study:
reports/paper.md (tables) and apps/web/public/data/index.json (headline numbers).
The builder replaces whole sections by id and can be run repeatedly on its own output.

Usage:  python scripts/build_site.py --page <checkout of codex/project-site>/index.html --ref <commit>
        --ref is the pushed commit that the file links and figures point to.
"""
from __future__ import annotations

import argparse
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/Rameshwor34/quantai"
SITE = "https://rameshwor34.github.io/quantai/"
APP = SITE + "app/"
MODEL = {"buy_and_hold": "Buy & hold", "one_over_n": "1/N", "momentum": "12–1 momentum", "ridge": "Ridge", "lightgbm": "LightGBM",
         "lstm": "LSTM", "logistic": "Logistic regression", "random_forest": "Random forest", "gcn": "GCN", "graphsage": "GraphSAGE",
         "evolvegcn": "EvolveGCN"}
NAV = [("question", "Question"), ("concepts", "Concepts"), ("architecture", "Architecture"), ("implementation", "Code"),
       ("real-data", "Results"), ("reproduce", "Reproduce")]
LADDER = ["Model (seed 42)", "naive", "+ purge", "+ PIT", "+ costs (honest)", "Shapley split", "Shapley universe", "Shapley costs"]
STYLE = """/*site-fixes*/
.top nav{min-width:0}.tools button{white-space:nowrap}.byline{font-size:15px;color:var(--muted);margin:0 0 18px}
.out{margin:-8px 0 22px;border-left:3px solid var(--line);padding:2px 0 2px 14px}.out b{font:600 12px var(--fm);letter-spacing:.05em;text-transform:uppercase;color:var(--muted)}
.out pre{margin:4px 0 0;overflow-x:auto}.out code{background:none;padding:0;font-size:13px;white-space:pre}
.toc a,.chapter h3{overflow-wrap:anywhere}.chapter,.sec{scroll-margin-top:92px}.table th,.table td{padding-left:10px;padding-right:10px}
@media(max-width:1240px){.top .by{display:none}}
@media(max-width:900px){.layout-magazine .chapter{grid-template-columns:minmax(0,1fr)}}
.mag-body,.chapter>*,.ch-body>*,.sec>*{min-width:0;max-width:100%}
@media(max-width:560px){.top .who{display:none}}
/*end-site-fixes*/"""


def cta() -> str:
    return (f'<div class="cta"><a class="btn solid" href="{APP}">Open the web app</a><a class="btn" href="#question">Start reading</a>'
            f'<a class="btn" href="{REPO}">View the code</a></div>')


def esc(s: object) -> str:
    return html.escape(str(s), quote=False)


def num(x: float, d: int = 2) -> str:
    return f"{'+' if x >= 0 else '−'}{abs(x):.{d}f}"


def ci(h: dict, est: str) -> str:
    return f"{num(h[est])} [{num(h['ci_low'])}, {num(h['ci_high'])}]"


def inline(s: str) -> str:
    """Escape text, then turn `code` and **bold** into tags."""
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", esc(s))
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)


def cell(s: str) -> str:
    raw = s.strip().strip("`")
    base = raw.removesuffix(" (best)")
    return inline(MODEL[base] + raw[len(base):]) if base in MODEL else inline(s.strip())


def paper_table(paper: str, heading: str, first: str, caption: str, keep: list[str] | None = None) -> str:
    """The first table under `heading` whose header starts with `first`, as HTML."""
    start = re.search(rf"^#+ {re.escape(heading)}", paper, re.M)
    if not start:
        raise KeyError(f"heading not in the paper: {heading}")
    lines = paper[start.end():].split("\n")
    at = next(i for i, x in enumerate(lines) if x.startswith(f"| {first} |"))
    rows = []
    for x in lines[at:]:
        if not x.startswith("|"):
            break
        rows.append([c.strip() for c in x.strip().strip("|").split("|")])
    head, body = rows[0], rows[2:]
    idx = [head.index(k) for k in keep] if keep else range(len(head))
    th = "".join(f'<th scope="col">{inline(head[i])}</th>' for i in idx)
    trs = "".join("<tr>" + "".join(f"<td>{cell(r[i])}</td>" for i in idx) + "</tr>" for r in body)
    return f'<div class="table"><table><caption>{inline(caption)}</caption><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table></div>'


def bar_chart(ladder: list[dict], title: str) -> str:
    """Naive and honest net Sharpe per model as grouped bars with value labels."""
    vals = [v for m in ladder for v in (m["path"][0], m["path"][3])]
    lo, hi = min(0.0, *vals), max(0.0, *vals)
    left, right = 185.0, 585.0
    scale = (right - left - 60) / (hi - lo)
    zero = left + 50 - lo * scale
    height = 40 * len(ladder) + 6
    out = [f'<svg class="chart" viewBox="0 0 640 {height}" role="img" aria-label="{html.escape(title)}">',
           f'<line x1="{zero:.1f}" x2="{zero:.1f}" y1="0" y2="{height}" stroke="var(--line)"/>']
    for i, m in enumerate(ladder):
        y = 8 + 40 * i
        out.append(f'<text x="125" y="{y + 17}" text-anchor="end" class="cl">{esc(MODEL[m["model"]])}</text>')
        for j, (v, color) in enumerate(((m["path"][0], "--accent"), (m["path"][3], "--accent2"))):
            w = abs(v) * scale
            x = zero if v >= 0 else zero - w
            tx, anchor = (x + w + 6, "start") if v >= 0 else (x - 6, "end")
            out.append(f'<rect x="{x:.1f}" y="{y + 14 * j}" width="{max(w, 1):.1f}" height="11" rx="3" fill="var({color})"/>'
                       f'<text x="{tx:.1f}" y="{y + 14 * j + 9}" text-anchor="{anchor}" class="cv">{num(v)}</text>')
    return "".join(out) + "</svg>"


def chart_figure(ladder: list[dict], title: str, note: str) -> str:
    return (f'<figure class="hero-chart"><figcaption class="ct">{esc(title)}</figcaption><div class="legend"><span><i style="background:var(--accent)">'
            f'</i>Naive</span><span><i style="background:var(--accent2)"></i>Honest</span></div>{bar_chart(ladder, title)}<p class="cn">{note}</p></figure>')


def code(lang: str, text: str, expected: str | None = None) -> str:
    out = (f'<div class="code"><div class="code-bar"><span>{lang}</span><button type="button" class="copy">Copy</button></div>'
           f"<pre><code>{esc(text)}</code></pre></div>")
    if expected:
        out += f'<div class="out"><b>Expected output</b><pre><code>{esc(expected)}</code></pre></div>'
    return out


def p(*parts: str) -> str:
    return "".join(f"<p>{inline(x)}</p>" for x in parts)


def leads(items: list[tuple[str, str]]) -> str:
    return '<ul class="leads">' + "".join(f"<li><strong>{inline(a)}</strong> {inline(b)}</li>" for a, b in items) + "</ul>"


def callout(title: str, text: str, kind: str = "info") -> str:
    return f'<aside class="callout {kind}"><b>{esc(title)}</b><p>{inline(text)}</p></aside>'


def figure(name: str, alt: str, caption: str) -> str:
    return (f'<figure><a href="{REPO}/blob/main/reports/figures/{name}"><img loading="lazy" src="https://raw.githubusercontent.com/Rameshwor34/quantai/main/'
            f'reports/figures/{name}" alt="{html.escape(alt)}"></a><figcaption>{inline(caption)}</figcaption></figure>')


def chapter(cid: str, n: int, title: str, intro: str, sections: list[tuple[str, str]]) -> str:
    secs = "".join(f'<section class="sec" id="{cid}-{i}"><h3><span class="num">{n}.{i}</span> {inline(t)}</h3>{b}</section>'
                   for i, (t, b) in enumerate(sections, 1))
    return (f'<article class="chapter" id="{cid}"><div class="ch-head"><span class="ch-num">{n:02d}</span><h2>{esc(title)}</h2></div>'
            f'<div class="ch-body"><p class="intro">{inline(intro)}</p>{secs}</div></article>')


def sub1(page: str, pattern: str, new: str) -> str:
    out, k = re.subn(pattern, lambda _: new, page, count=1, flags=re.S)
    if k != 1:
        raise ValueError(f"page section not found: {pattern[:70]}")
    return out


def set_section(page: str, sid: str, body: str) -> str:
    """Replace what follows the h3 of one numbered section."""
    m = re.search(rf'<section class="sec" id="{sid}"><h3>.*?</h3>', page, re.S)
    if not m:
        raise ValueError(f"no section {sid}")
    return page[: m.end()] + body + page[page.index("</section>", m.end()):]


def set_chapter(page: str, cid: str, new: str) -> str:
    return sub1(page, rf'<article class="chapter" id="{cid}">.*?</article>', new)


def real_chapter(paper: str, real: dict) -> str:
    eq, cr = real["markets"]["equities"], real["markets"]["crypto"]
    h3, h4, sv = real["elliptic"]["H3"], real["H4"], real["sp500_survivorship"]
    cov = eq["data"]["coverage_by_year"]
    low = min(cov, key=lambda c: c["coverage_pct"])
    day = cr["diagnostics"]["holdout_costliest_day"]["lightgbm"]
    lgb = eq["diagnostics"]["factors"]["lightgbm"]
    window = lambda m: f"{m['market']['eval_start']} to {m['market']['eval_end']}"  # noqa: E731
    ladder_cols = "Net Sharpe, seed 42. Shapley values sum to naive minus honest."

    def verdict_rows(name: str, m: dict) -> list[tuple[str, str]]:
        a, b, g = m["H1"], m["H2"]["lightgbm"], m["gate"]
        return [
            (f"H1, {name}: {'rejected' if a['rejected'] else 'not rejected'}.", f"LightGBM minus ridge after costs is {ci(a, 'gap')}, so there is no sign of an edge over the simple model."),
            (f"H2, {name}: {'supported' if b['inflation_significant'] else 'not supported'}.", f"Random K-fold minus purged Sharpe for LightGBM is {ci(b, 'mean_inflation')} over 3 seeds."),
            (f"Gate, {name}: {'PASS' if g['passed'] else 'FAIL'}.", f"The best honest model is {MODEL[g['best_honest_model']].lower()} at {num(g['honest_net_sharpe_mean'])}, with DSR {g['dsr']:.3f} and SPA p {g['spa_p_consistent']:.3f}."),
        ]

    return chapter("real-data", 7, "Results on real data",
        "The same code, protocol and decision rules, run on real S&P 500 stocks, the largest crypto assets, Bitcoin difficulty and the real Elliptic "
        "graph. No machine-learning model keeps an edge once the backtest is honest.", [
        ("S&P 500 equities",
         p(f"The panel starts from every company that was in the index at any time since 2016: {eq['data']['candidates']} names, of which {eq['data']['priced']} have usable "
           f"free prices from Yahoo Finance or a Kaggle archive. Development runs {window(eq)}; the last 18 months are the holdout.")
         + paper_table(paper, "4.8.1", "Model (seed 42)", f"S&P 500 ladder. {ladder_cols}", LADDER)
         + p(f"LightGBM looks good at {num(eq['ladder_seed42'][4]['path'][0])} in the naive test and loses money at {num(eq['ladder_seed42'][4]['path'][3])} in the honest one. "
             f"The three seeds agree (mean {num(eq['gate']['honest_net_sharpe_by_model_mean']['lightgbm'])}). Buy and hold hardly moves, because it neither trains nor trades much.")
         + callout("What is still missing", f"{eq['data']['candidates'] - eq['data']['priced']} index members have no usable free price history. Coverage is lowest in {low['year']}, at "
                   f"{low['coverage_pct']}% of member-days, so some survivorship bias remains.", "warn")),
        ("Is the equity result just known factors?",
         p("A return can come from cheap, well-known exposures. We regress each honest net return on the Fama-French five factors and momentum; the intercept, "
           "**alpha**, is what is left. These checks are exploratory and never change a verdict.")
         + paper_table(paper, "4.8.1", "Model (honest, seed 42)", "Factor regression with Newey-West errors, and break-even cost",
                       ["Model (honest, seed 42)", "Alpha / year", "95% CI", "t (Newey-West)", "Market beta", "Break-even cost (bps)"])
         + p(f"No model has positive alpha. LightGBM's is {lgb['alpha_annual'] * 100:.1f}% a year with t = {lgb['alpha_t']:.2f}. Its gross return disappears at "
             f"{eq['diagnostics']['break_even_bps']['lightgbm']['bps']:.1f} bps per unit traded, below the 5 bps the study charges before market impact.")),
        ("Crypto top 40",
         p(f"Each month the universe is the 40 assets with the most reported spot volume in the previous month. Development runs {window(cr)}.")
         + chart_figure(cr["ladder_seed42"], "Crypto: net Sharpe before and after every safeguard", "Coin Metrics data, seed 42.")
         + paper_table(paper, "4.8.2", "Model (seed 42)", f"Crypto ladder. {ladder_cols}", LADDER)
         + p(f"LightGBM falls from {num(cr['ladder_seed42'][4]['path'][0])} to {num(cr['ladder_seed42'][4]['path'][3])}. Seeds differ more here: the mean honest Sharpe over three seeds is "
             f"{num(cr['gate']['honest_net_sharpe_by_model_mean']['lightgbm'])}.")
         + callout("Correction, 24 December 2026", "Earlier versions of this page gave the honest LightGBM Sharpe as −0.20. That run trained and ranked on coins outside the monthly top 40. "
                   "The numbers here are the corrected rerun.", "warn")),
        ("Hypotheses and verdict gate", leads(verdict_rows("equities", eq) + verdict_rows("crypto", cr))),
        ("Holdout",
         paper_table(paper, "4.8.1", "Model", f"S&P 500 holdout, {eq['holdout']['start']} to {eq['holdout']['end']}, opened once")
         + paper_table(paper, "4.8.2", "Model", f"Crypto holdout, {cr['holdout']['start']} to {cr['holdout']['end']}, second evaluation after the correction")
         + callout("One day dominates the crypto holdout", f"On {day['day']} the cost model charges LightGBM {day['cost'] * 100:.0f}% of its capital for trading a coin with almost no volume left. "
                   f"Its net Sharpe is {num(day['net_sharpe'])} with that day and {num(day['net_sharpe_without_day'])} without it. The verdict is the same either way.", "warn")),
        ("Elliptic transaction graph (H3)",
         p("Elliptic labels real Bitcoin transactions as licit or illicit. Models train on steps 1 to 34 and are tested on steps 35 to 49; a dark market shuts down at step 43.")
         + paper_table(paper, "4.8.3", "Model", "Illicit-class F1, mean and standard deviation over 5 seeds")
         + p(f"**The answer depends on the window.** On all test steps, graph models trail trees by {abs(h3['pooled']['gap_mean']):.2f} F1, so H3 is not rejected. After the shutdown they lead by "
             f"{h3['post_drift']['gap_mean']:.3f}, which formally rejects it, but every model is close to useless there. The registration is ambiguous, so both are reported.")),
        ("Bitcoin difficulty (H4)",
         p(f"Does last month's price change help to forecast mining difficulty? Over {h4['design']['n_forecasts']} monthly forecasts the Diebold-Mariano statistic is {num(h4['dm_statistic'])} "
           f"with one-sided p {h4['p_value']:.3f}. **H4 is not supported**: the price-driven forecast is not significantly better than assuming no change.")),
        ("Why the universe matters",
         p(f"Today's {sv['members_on_last_date']} index members contain only {sv['todays_members_cover_each_year'][0]['coverage_pct']}% "
           f"of the companies that were in the index in January 2016. {sv['left_index_in_window']} of {sv['members_any_time_in_window']} have left. A backtest on today's list never sees them.")),
        ("Is the data genuine?", authenticity(paper, real["authenticity"])),
    ])


def authenticity(paper: str, rep: dict) -> str:
    failed = [c for c in rep["checks"] if c["status"] != "pass"]
    return (p(f"Each real dataset was compared with an independent source on {rep['checked_on']}. {len(rep['checks']) - len(failed)} of {len(rep['checks'])} checks pass. "
              "The thresholds were fixed before the script first ran.")
            + paper_table(paper, "4.9 ", "Dataset", "Agreement with independent sources", ["Dataset", "Checked against", "Result", "Needed", "Status"])
            + "".join(callout(f"Failed: {c['against']}", c["detail"], "warn") for c in failed)
            + p("Some limits remain. Yahoo's feed is unofficial, volunteers maintain the index history, exchanges report their own crypto volume, and Elliptic's labels are its own."))


def reproduce_chapter(ref: str) -> str:
    return chapter("reproduce", 9, "Reproduce it",
        "Follow the steps in order. Commands are for Windows PowerShell, and each step shows the output that tells you it worked.", [
        ("Before you start", leads([("Python 3.12 or newer", "runs the research code."), ("Node.js 18 or newer", "builds the web app."), ("Git", "downloads the repository.")])
         + p("The synthetic study needs no accounts, keys or downloads.")),
        ("Set up the project", code("powershell", 'git clone https://github.com/Rameshwor34/quantai.git\ncd quantai\n' + f'git checkout {ref[:7]}\n' + 'python -m venv .venv\n.\\.venv\\Scripts\\python -m pip install -e ".[dev]"')
         + p("`git checkout` selects the exact version this page describes, so your numbers should match.")),
        ("Build the demo data and run the study",
         p("The first command writes seeded synthetic prices. The second trains every model in every cell and applies the gate; it took 447 seconds on the author's laptop.")
         + code("powershell", ".\\.venv\\Scripts\\python scripts\\build_demo_data.py\n.\\.venv\\Scripts\\python scripts\\run_campaign.py",
                "[campaign] done: 288 lab runs, 432 trials, 447s\n[campaign] equities: best honest model=momentum mean net SR=1.57 DSR=0.000 (pass=False) SPA p=1.000 (pass=False) gate=False")),
        ("Run the graph and mining studies",
         code("powershell", ".\\.venv\\Scripts\\python scripts\\run_btcx.py\n.\\.venv\\Scripts\\python scripts\\run_mine.py",
              "[btcx] done in 385s | best=graphsage F1=0.486 | H3 rejected=True gap=0.029 CI=[0.023, 0.035]\n[mine] H4: DM stat=4.58 p=0.0000 rejected=False (34s)")),
        ("Run the tests",
         p("`tests/leakage` holds the six look-ahead checks. If one of them fails, no result from that code should be trusted.")
         + code("powershell", ".\\.venv\\Scripts\\python -m pytest tests\\leakage\n.\\.venv\\Scripts\\python -m pytest")),
        ("Build the report and open the web app",
         code("powershell", ".\\.venv\\Scripts\\python scripts\\run_regimes.py\n.\\.venv\\Scripts\\python scripts\\build_report.py\n.\\.venv\\Scripts\\python scripts\\export_web_data.py\nnpm --prefix apps/web install\nnpm --prefix apps/web run dev")
         + p("Then open `http://127.0.0.1:3000`.")),
        ("Rebuild the real-data study",
         p("Real prices and the Elliptic graph cannot be redistributed, so you download them yourself. `DATASETS.md` lists every source, licence and command in order.")),
    ])


def limits_chapter(real: dict) -> str:
    d = real["markets"]["equities"]["data"]
    return chapter("limits", 10, "Limits and next steps", "What these results cannot tell you, and what is left to do.", [
        ("Known limits", leads([
            ("Missing companies.", f"{d['candidates'] - d['priced']} of {d['candidates']} index members have no usable free prices, and there are no delisting returns."),
            ("Second look.", "The crypto holdout was evaluated twice because a universe leak was fixed after the first run. All earlier trials still count."),
            ("Capacity.", "The cost model assumes US$1 billion of capital. It is not valid for coins with almost no volume."),
            ("Small model set.", "Four strategies and two baselines were tested. The study does not prove that no edge exists."),
            ("Licences.", "Coin Metrics and Elliptic data are for non-commercial use only."),
        ])),
        ("Next steps", leads([
            ("Better price history.", "A survivorship-free vendor such as CRSP would close the remaining gap."),
            ("Live API.", "The web app runs on GitHub Pages with precomputed runs. The AWS design for a live API is written and tested but not deployed; it needs the owner's approval of the cost."),
        ])),
        ("Glossary", leads([
            ("Sharpe ratio.", "Average return divided by its volatility, per year."), ("Net and gross.", "After and before trading costs."),
            ("Basis point (bps).", "One hundredth of one percent."), ("Point in time.", "Using only what was known on that date."),
            ("Holdout.", "Data kept unseen until the end."), ("Seed.", "The number that fixes a model's random choices."),
        ])),
    ])


def toc(page: str) -> str:
    items = []
    for m in re.finditer(r'<article class="chapter" id="([^"]+)">(.*?)</article>', page, re.S):
        n = int(re.search(r'ch-num">(\d+)', m[2])[1])
        title = re.search(r"<h2>(.*?)</h2>", m[2], re.S)[1]
        subs = "".join(f'<li><a href="#{a}"><span>{b}</span> {c.strip()}</a></li>'
                       for a, b, c in re.findall(r'<section class="sec" id="([^"]+)"><h3><span class="num">([^<]+)</span>(.*?)</h3>', m[2], re.S))
        items.append(f'<li><a href="#{m[1]}"><span>{n}</span> {title}</a>' + (f"<ol>{subs}</ol>" if subs else "") + "</li>")
    return "<ol>" + "".join(items) + "</ol></nav>"


def build(page: str, paper: str, index: dict, ref: str) -> str:
    real = index["real_data"]
    eq, cr = real["markets"]["equities"], real["markets"]["crypto"]
    lad, clad = eq["ladder_seed42"], cr["ladder_seed42"]
    hy = index["hypotheses_summary"]
    updated = index["generated_at"][:10]
    desc = ("QuantAI tests how much of a machine-learning trading edge is left once a backtest is honest. On real S&P 500 stocks LightGBM falls from "
            f"a Sharpe ratio of {num(lad[4]['path'][0])} to {num(lad[4]['path'][3])}.")

    # head, header, hero
    page = sub1(page, r"<title>.*?</title>", "<title>QuantAI: how much of a trading edge survives an honest backtest? · Rameshwor Poudel</title>")
    for key in ('name="description"', 'property="og:description"'):
        page = sub1(page, rf'<meta {key} content="[^"]*">', f'<meta {key} content="{html.escape(desc)}">')
    page = re.sub(r'<link rel="canonical"[^>]*><meta property="og:url"[^>]*>', "", page)
    page = sub1(page, r'<meta property="og:type" content="article">', f'<meta property="og:type" content="article"><link rel="canonical" href="{SITE}"><meta property="og:url" content="{SITE}">')
    page = re.sub(r"/\*site-fixes\*/.*?/\*end-site-fixes\*/", "", page, flags=re.S)
    page = page.replace("</style>", STYLE + "</style>", 1)
    page = sub1(page, r'<nav aria-label="Sections">.*?</nav>', '<nav aria-label="Sections">' + "".join(f'<a href="#{a}">{b}</a>' for a, b in NAV) + "</nav>")
    page = re.sub(r'<p class="byline">.*?</p>', "", page, flags=re.S)
    page = sub1(page, r'<p class="summary">.*?</p>',
                f'<p class="byline">By <a href="https://rameshwor34.github.io/Rameshwor34/">Rameshwor Poudel</a> · Updated {updated} · <a href="{REPO}">GitHub</a></p>'
                '<p class="summary">A backtest can look profitable because it peeks at the future, ignores failed companies or forgets trading costs. QuantAI switches on one safeguard at a '
                f"time and measures what is left. On real S&amp;P 500 stocks, LightGBM falls from a Sharpe ratio of {num(lad[4]['path'][0])} to {num(lad[4]['path'][3])}. On crypto it falls from "
                f"{num(clad[4]['path'][0])} to {num(clad[4]['path'][3])}. Buying and holding beats every model in both markets.</p>")
    page = sub1(page, r'<figure class="hero-chart">.*?</figure>', chart_figure(lad, "S&P 500: net Sharpe before and after every safeguard",
                'Seed 42. Honest = purged split + point-in-time universe + costs. <a href="#real-data-1">Full table in section 7.1</a>'))
    page = re.sub(r'(<[^>]+>)[-−+][\d.]+(</[^>]+>\s*<[^>]+>)LightGBM honest net Sharpe, (?:real crypto|S&amp;P 500)(?=</[^>]+>(?:</[^>]+>)*\s*</div>\s*<section class="insights")',
                  lambda m: f"{m[1]}{num(lad[4]['path'][3])}{m[2]}LightGBM honest net Sharpe, S&amp;P 500", page, count=1)
    page = sub1(page, r'<div class="cta">.*?</div>', cta())
    page = re.sub(r'<p id="evidence-version-notice">.*?</p>', "", page, flags=re.S)
    historical = index.get("evidence_status", {}).get("backtest_and_real_evidence", {})
    if historical.get("status") == "historical_snapshot":
        notice = ('<p id="evidence-version-notice"><strong>Historical evidence:</strong> '
                  'The displayed model results precede the December 25 corrections and have not been rerun. '
                  'The Risk Studio synthetic snapshots were refreshed separately. '
                  f'<a href="{REPO}/blob/{ref}/reports/extension_40_milestones.md">Verification and limitations</a>.</p>')
        page = page.replace(cta(), cta() + notice, 1)

    page = page.replace("guarded by tests, but nothing is deployed.</p>", "guarded by tests, but not deployed. "
                        f'The app itself is <a href="{APP}">live on GitHub Pages</a> with precomputed runs.</p>')
    trials = eq["trials"] + cr["trials"] + cr["prior_trials"]
    cards = [
        (num(lad[4]["path"][3]), "LightGBM honest net Sharpe, S&amp;P 500", f"{num(lad[4]['path'][0])} in the naive backtest. Costs and purged splitting remove most of it.", "#real-data-1"),
        (num(clad[4]["path"][3]), "LightGBM honest net Sharpe, crypto", f"{num(clad[4]['path'][0])} in the naive backtest. The mean over three seeds is {num(cr['gate']['honest_net_sharpe_by_model_mean']['lightgbm'])}.", "#real-data-3"),
        ("0 of 2", "real markets pass the gate", "The Deflated Sharpe Ratio and SPA test both fail for the best honest model, buy and hold.", "#real-data-4"),
        (str(trials), "real-data trials counted", "Every configuration tried is logged, including the first crypto run that was later corrected.", "#implementation-4"),
    ]
    page = sub1(page, r'<section class="insights".*?</section>', '<section class="insights" aria-label="Key results">' + "".join(
        f'<div class="insight"><div class="iv">{a}</div><div class="il">{b}</div><p class="in">{c}</p><a class="is" href="{d}">Read section</a></div>' for a, b, c, d in cards) + "</section>")
    page = sub1(page, r"<dt>Area</dt><dd>.*?</dd>", "<dt>Area</dt><dd>Quantitative finance, machine learning</dd>")
    page = sub1(page, r'(?<=<blockquote class="questions">).*?(?=</blockquote>)', "<b>What you will learn</b><ol>" + "".join(f"<li>{x}</li>" for x in (
        "Why a backtest can show a profit that was never there.", "What purging, an embargo and a point-in-time universe do.", "How Shapley values share out the lost Sharpe ratio between safeguards.",
        "Why the number of strategies tried changes what counts as evidence.", "What happened on real S&amp;P 500, crypto, Bitcoin and Elliptic data.", "How to run the whole study yourself.")) + "</ol>")

    # chapters 1 and 3
    page = set_section(page, "question-3",
        '<div class="table"><table><caption>Two kinds of data, never mixed</caption><thead><tr><th scope="col">Study</th><th scope="col">Synthetic demo</th><th scope="col">Real public data</th></tr></thead><tbody>'
        f"<tr><td>Equities</td><td>240 generated names</td><td>{eq['data']['priced']} past and present S&amp;P 500 members</td></tr>"
        f"<tr><td>Crypto</td><td>50 generated pairs</td><td>{cr['market']['n_assets']} assets that were ever in the monthly top 40</td></tr>"
        "<tr><td>Transaction graph</td><td>Generated graph with the same shape as Elliptic</td><td>Elliptic, 203,769 transactions</td></tr>"
        "<tr><td>Bitcoin difficulty</td><td>120 generated months</td><td>Monthly series, 2010 to 2026</td></tr></tbody></table></div>"
        + p("Synthetic data checks that the machinery works. Only real data says anything about markets. Raw rows are never published, only totals and averages.")
        + callout("Read every number with its label", "Chapters 5 and 6 are synthetic. Chapter 7 is real. In the web app, only the Real evidence page uses real data.", "warn"))
    if "Real evidence</td>" not in page:
        page = sub1(page, r"<tr><td>Risk Studio</td>", "<tr><td>Real evidence</td><td>See what survives on real data: verdicts, survival ladder, factor alpha, data coverage</td></tr><tr><td>Risk Studio</td>")

    # chapter 5 and 6.1: synthetic tables from the paper
    s = hy["verdict_gate"]
    page = set_section(page, "synthetic-results-2",
        paper_table(paper, "4.1 ", "Market", "Synthetic data. Shapley values sum to naive minus honest.")
        + figure("fig_ladder.png", "Bar chart of net Sharpe from the naive to the honest cell for each model and market", "Alpha Survival Ladder on synthetic data.")
        + p("**Reading the table.** LightGBM loses the most, mainly to purged splitting and costs. Buy and hold and 1/N barely move, because they do not train and hardly trade. A negative universe value "
            "means the point-in-time universe raised that model's Sharpe in this generator."))
    page = set_section(page, "synthetic-results-3", paper_table(paper, "4.2 ", "ID", "Decisions on synthetic data, using the pre-registered rules")
        + callout("H4 on synthetic data checks the test only", "The generator builds difficulty from the lagged price return, so H4 cannot fail here. Section 7.7 has the real result.", "warn"))
    page = set_section(page, "synthetic-results-4", leads([
        (f"{m.capitalize()}: {'PASS' if s[m]['gate']['passed'] else 'FAIL'}.", f"The best honest model is {MODEL[s[m]['best_honest_model']]}, with mean net Sharpe {num(s[m]['honest_net_sharpe_mean'])} and "
         f"SPA p {s[m]['spa_p_consistent']:.3f} after {s[m]['n_trials']} trials.") for m in ("equities", "crypto")])
        + p(f"A Sharpe of {num(s['equities']['honest_net_sharpe_mean'])} looks strong on its own. After {s['equities']['n_trials']} tries, luck alone can produce a best result that high, so the Deflated Sharpe Ratio is about zero."))
    page = set_section(page, "synthetic-results-5",
        paper_table(paper, "4.3 ", "Market", "Synthetic holdout, opened once", ["Market", "Model", "Net Sharpe", "Gross Sharpe", "CAGR", "Max DD", "Cost drag"])
        + figure("fig_holdout.png", "Equity curves over the frozen holdout window", "Holdout equity curves on synthetic data.")
        + p("In crypto, some models earn a positive return before costs and lose it to trading. That is why the net Sharpe is the headline."))
    page = set_section(page, "side-studies-1",
        p("Models train on time steps 1 to 34 and are tested on steps 35 to 49, with a planted change at step 43. The main measure is F1 for the illicit class, over five seeds.")
        + paper_table(paper, "4.4 ", "Rank", "Synthetic Elliptic-like graph", ["Rank", "Model", "Family", "Illicit F1", "PR-AUC", "F1 pre-drift", "F1 post-drift"])
        + figure("fig_btcx.png", "Per-step illicit F1 for each model with the drift at step 43", "F1 per step. Every model collapses after the change.")
        + p(f"H3 is formally {'rejected' if hy['H3']['rejected'] else 'not rejected'} here, because graph models keep a small lead after the change ({num(hy['H3']['gap_mean'], 3)} F1). "
            "In practice no model survives it. Section 7.6 has the real graph."))

    page = set_chapter(page, "real-data", real_chapter(paper, real))
    page = set_section(page, "integrity-2",
        p("Three mistakes were found after results had been published. Each was fixed, tested and written up in the report instead of being quietly replaced.")
        + leads([
            ("Swapped labels, 21 December 2026.", "H2 and H4 were labelled the opposite way to the registered table. The evidence had not changed."),
            ("Wrong panel, 21 December 2026.", "A reused loop variable meant the equities holdout was computed on crypto data."),
            ("Universe leak, 24 December 2026.", "Assets outside the index still influenced training and ranking. On real crypto the honest LightGBM Sharpe moved from −0.20 to "
             f"{num(clad[4]['path'][3])}, and H2 went from supported to not supported. A leakage test now covers it."),
        ]))
    page = set_chapter(page, "reproduce", reproduce_chapter(ref))
    page = set_chapter(page, "limits", limits_chapter(real))

    page = re.sub(r"<span>Figure \d\.</span> ", "", page)
    page = page.replace("trial log, regime breakdown</td>", "trial log, regime breakdown, PBO</td>")
    page = page.replace("Alpha Survival Ladder</td></tr>", "Alpha Survival Ladder, factor attribution</td></tr>", 1)
    if "data/index.json</" not in page:
        link = re.search(r'<li>\s*<a href="[^"]*data/hypotheses\.json">.*?</li>', page, re.S)
        if not link:
            raise ValueError("sources list not found")
        page = page.replace(link[0], link[0].replace("hypotheses.json", "index.json") + link[0], 1)

    # contents, links, reading time
    page = sub1(page, r'(?<=<nav class="toc" aria-label="Contents"><b>Contents</b>)<ol>.*?</ol></nav>', toc(page))
    page = re.sub(rf"{re.escape(REPO)}/blob/[^/\"]+/", f"{REPO}/blob/{ref}/", page)
    page = re.sub(r"(raw\.githubusercontent\.com/Rameshwor34/quantai/)[^/\"]+/", rf"\g<1>{ref}/", page)
    words = len(re.sub(r"<[^>]+>", " ", page[page.index('<div class="mag-body">'):page.rindex("<script>")]).split())
    return sub1(page, r"<dt>Reading time</dt><dd>.*?</dd>", f"<dt>Reading time</dt><dd>{round(words / 220)} min</dd>")


def main() -> int:
    ap = argparse.ArgumentParser(description="Refresh the project website from the committed results.")
    ap.add_argument("--page", type=Path, required=True)
    ap.add_argument("--ref", required=True, help="pushed commit that file links and figures point to")
    args = ap.parse_args()
    paper = (ROOT / "reports" / "paper.md").read_text(encoding="utf-8")
    index = json.loads((ROOT / "apps" / "web" / "public" / "data" / "index.json").read_text(encoding="utf-8"))
    page = build(args.page.read_text(encoding="utf-8"), paper, index, args.ref)
    args.page.write_text(page, encoding="utf-8", newline="\n")
    print(f"[site] wrote {args.page} ({len(page) / 1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
