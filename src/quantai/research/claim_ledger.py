"""Source-pinned research claim ledger for the declared public evidence record.

Verification establishes exact documentary lineage, not truth of empirical claims,
peer-review status, raw-score validity or prospective market performance.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from quantai.research.evidence_bundle import FINGERPRINT, REVISION, _strict_json
from quantai.research.npm_lock_audit import git_blob

SCOPE="curated documentary claim ledger; exact source text and revision only, not independent empirical or scientific validation"
MAX_BYTES=2*1024*1024

# Evidence classes explicitly prevent engineering tests from serving as forecast skill.
CLAIMS=(
    ("historical-real", "historical_real_snapshot", "README.md", ("Historical evidence snapshot (December 24, 2026)","Full real-equity and crypto model campaigns have not been rerun"),
     "Real equity and crypto headline tables are historical, not corrected reruns.","Do not infer current real-market skill from old public JSON."),
    ("equity-synthetic-replay","corrected_synthetic_reopened","reports/extension_120_milestones.md",("| H1 seed 42 net Sharpe difference","| H2 mean LightGBM random-fold inflation","| DSR/SPA gate | FAIL | FAIL |","Reopened synthetic holdout 2025-07-22"),
     "Corrected equity synthetic H1 gap -2.01846; H2 inflation +1.80719; DSR/SPA fail.","Reopened synthetic holdout, not prospective or real-market validation."),
    ("crypto-synthetic-replay","corrected_synthetic_reopened","reports/extension_240_milestones.md",("| H1 seed 42 LightGBM minus ridge Sharpe","| H2 mean LightGBM random-fold inflation","| DSR/SPA gate | FAIL | FAIL |","Reopened synthetic holdout: 2025-07-02"),
     "Corrected crypto synthetic H1 gap -.00666; H2 inflation +2.67525; DSR/SPA fail.","H1 interval contains zero; not equivalence or new untouched real holdout."),
    ("real-graph-corrected","corrected_registered_real_replay","reports/extension_280_milestones.md",("| Pooled 35-49 |","| Post-drift 43-49 |","The corrected post-drift result no longer supports rejecting H3."),
     "Complete six-model/five-seed revised real Elliptic H3: neither pooled nor post-drift rejected.","Conditional seed variability, anonymous feature timing unresolved and unknown labels excluded; not operational AML."),
    ("real-equity-reconstruction","actual_local_metadata_audit","reports/extension_280_milestones.md",("Full strict local offline equity rebuild in 87.81 seconds",),
     "1,728,300 reconstructed rows and 53 missing price histories; adjustment basis remains unverified.","A reconstructed price panel is not historical point-in-time truth or model skill."),
    ("real-crypto-clock","actual_local_metadata_audit","reports/extension_560_milestones.md",("Actual full Coin Metrics archive completion sensitivity",),
     "Date-only 4,290 selected asset-months versus zero under strict same-window completion gate and 2,522 with either fixed lag.","Asset-wide recorded completion is not metric-specific first publication or immutable historical vintage."),
    ("real-equity-missingness","actual_local_metadata_audit","reports/extension_600_milestones.md",("Real local reconstruction partial identification:",),
     "2018 17,571 unknown intervals; 2025 4,510; strict provider-declared adjusted basis admits zero known intervals.","Conditional missing-return bounds are not realized returns; no finite upper bound absent explicit cap."),
    ("real-membership-vintage","actual_local_metadata_audit","reports/extension_640_milestones.md",("Actual local S&P membership archive comparison:",),
     "Two archived membership sources differ on 787 of 2,671 common observed sessions.","Neither source independently verifies historical membership or publication timing."),
    ("real-restatement","actual_local_metadata_audit","reports/extension_680_milestones.md",("Retrospective price-restatement footprint:",),
     "Eleven recorded adjustment events affect 3,363 earlier member price levels; $20 has 461 threshold crossings.","No as-issued prices, true dollar liquidity, corporate-action authenticity or return-performance claim."),
    ("difficulty-retrospective","retrospective_real_sensitivity","reports/extension_400_milestones.md",("Actual local Coin Metrics BTC series:",),
     "189 complete months and 165 OOS months: price lag not supported over naive or drift in the specified comparison.","Retrospective complete-month sensitivity; primary H4 unchanged, no prospective difficulty skill."),
    ("inference-dependence","synthetic_methodology","reports/extension_520_milestones.md",("Finite-sample calibration:",),
     "Difficult fixed joint-null cell showed 85% naive IID Holm family error and 17% for longer tested block bootstrap.","Per-cell Monte Carlo uncertainty; dependence-aware methods not universally calibrated."),
    ("adaptive-selection","synthetic_methodology","reports/extension_560_milestones.md",("Controlled adaptive selection:",),
     "64-candidate synthetic null repeated peek optimism +.72 versus honest tune-locked +.02.","Descriptive synthetic optimism, not a universal test or market result."),
    ("ragged-estimand","synthetic_methodology","reports/extension_600_milestones.md",("Ragged panel known-truth inference:",),
     "Naive row IID intervals covered equal-calendar-date target 6% in one ragged null cell versus date-block4 98%.","Explicit estimand and simulation cell; dependence can still reduce coverage."),
    ("practical-equivalence","synthetic_methodology","reports/extension_640_milestones.md",("Practical equivalence controlled DGP:",),
     "IID n64 true-zero simulation ordinary nonrejection 94%, practical equivalence 1% at margin .20.","Nonrejection is not equivalence; finite Monte Carlo, fixed synthetic design."),
    ("anytime-evidence","synthetic_methodology","reports/extension_680_milestones.md",("Sequential inference:",),
     "IID null naive repeated looks 16.4%, fixed-mixture e-process 2.9%; sticky marginal-zero conditional-null violation 39.3%.","Anytime guarantee depends on the conditional null and predictable strategy, not marginal zero."),
    ("shared-unknown-labels","synthetic_methodology","reports/extension_600_milestones.md",("Joint A/B unknown-label partial identification:",),
     "Generated shared-assignment F1 contrast [-.448,+.252], both signs possible.","Toy aggregate bounds; not real policy/operational claims."),
    ("dependence-portfolio","hypothetical_execution_study","reports/extension_560_milestones.md",("Conditional dependence ES:",),
     "Comonotonic fixed empirical marginals attain the ES upper bound, but held-out empirical marginals can change.","Conditional finite marginal mathematical witness, not prospective risk protection."),
    ("path-order-risk","hypothetical_execution_study","reports/extension_600_milestones.md",("Path-order risk:",),
     "Synthetic equal-weight equity path drawdown .055943 to .310207 under worst permutation, terminal wealth unchanged.","Reordering fixed returns is not an executable counterfactual trading ledger."),
    ("nonlinear-fillability","hypothetical_execution_study","reports/extension_680_milestones.md",("Conditional nonlinear fillability:",),
     "72 conditional order brackets reconcile; six feasible conservative candidates increase gross fill over heuristic.","Gross fill is not portfolio quality, realized market capacity or investment advice."),
    ("portable-release","engineering_verification","reports/extension_680_milestones.md",("After final source integration, two additional independent local no-index wheel builds", "All 1,543 local tests passed:"),
     "Same-host final Python wheels byte-identical; 1,543 local tests passed with exact selected/reported identity matching.","Software verification is not scientific validation, legal permission or universal build reproducibility."),
    ("declared-dependency-inventory","engineering_verification","reports/extension_640_milestones.md",("Deterministic declared-lock CycloneDX 1.6-format inventory",),
     "Declared inventory has 112 Python packages and 122 npm lock entries; exact repository replay verified.","Not a complete installed/build SBOM, formal schema certification, vulnerability scan or legal clearance."),
)


def require(condition,message):
    if not condition:
        raise ValueError(message)


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def encode(obj):
    return json.dumps(obj,indent=2,sort_keys=True,ensure_ascii=True,allow_nan=False).encode()+b"\n"


def build_registry(repo,revision):
    require(isinstance(revision,str) and REVISION.fullmatch(revision),"exact source revision required")
    cache={}
    entries=[]
    for ident,category,path,needles,summary,limit in CLAIMS:
        if path not in cache:
            blob=git_blob(Path(repo),revision,path)
            cache[path]=(sha(blob),blob.decode("utf-8-sig").splitlines())
        source_hash,lines=cache[path]
        anchors=[]
        for needle in needles:
            matches=[(i,line) for i,line in enumerate(lines,1) if needle in line]
            require(len(matches)==1,f"missing or ambiguous documentary anchor: {ident}: {needle}")
            index,line=matches[0]
            anchors.append({"anchor":needle,"line":index,"line_sha256":sha(line.encode("utf-8"))})
        entries.append({"id":ident,"evidence_class":category,"source_path":path,"source_blob_sha256":source_hash,
                        "anchors":anchors,"summary":summary,"limit":limit})
    body={"schema":"quantai-research-claim-ledger-v1","scope":SCOPE,"revision":revision,"claim_count":len(entries),
          "evidence_classes":sorted({x["evidence_class"] for x in entries}),"claims":entries}
    return body|{"content_sha256":sha(encode(body))}


def verify_registry(repo,path,expected_sha256):
    path=Path(path)
    require(path.is_file() and not path.is_symlink() and 0<path.stat().st_size<=MAX_BYTES,"invalid claim ledger file")
    blob=path.read_bytes()
    require(len(blob)<=MAX_BYTES and isinstance(expected_sha256,str) and FINGERPRINT.fullmatch(expected_sha256) and sha(blob)==expected_sha256,"independently pinned claim-ledger digest mismatch")
    value=_strict_json(blob)
    require(isinstance(value,dict) and value.get("schema")=="quantai-research-claim-ledger-v1" and value.get("scope")==SCOPE,"unexpected claim-ledger schema or scope")
    reproduced=build_registry(repo,value.get("revision"))
    require(encode(reproduced)==blob,"claim ledger differs from exact source anchors or declared claim definitions")
    return {"verified_documentary_lineage":True,"revision":reproduced["revision"],"claims":reproduced["claim_count"],
            "classes":reproduced["evidence_classes"],"source_paths":len({x["source_path"] for x in reproduced["claims"]}),
            "sha256":sha(blob),"scope":SCOPE}
