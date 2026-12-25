"""Second source-pinned documentary ledger: M721–M920 evidence and replay admission.

This adds later findings without editing the original M680 ledger, paper,
preregistration, model results, or the 323 historical public evidence files.
"""
from __future__ import annotations

from pathlib import Path

from quantai.research.claim_ledger import encode, require, sha
from quantai.research.evidence_bundle import FINGERPRINT, _strict_json
from quantai.research.release_preflight import _batch_blobs, inspect_tree

PIN = "44ac2f7cb9d79ddeb53ec5d79173000c72db0bab"
SCOPE = "curated M721-M920 documentary evidence and bounded replay admission; not independent empirical validity, legal clearance, or real-market forecasting skill"
MAX_BYTES = 1024 * 1024

# Every finding is pinned to exactly one report line; a receipt SHA binds a
# reported aggregate, not independently observed execution. Local source files
# are never bundled or auto-run. Synthetic defaults only where fixed/verified.
# id, class, report number, source needle, summary, limitation, module, script,
# aggregate digest, replay mode, input scope
DEFINITIONS = (
    ("crypto-joint-availability", "actual_local_metadata_audit", 800, "- Joint archive audit:",
     "Mean rank selects 4,290 asset-months ungated at lag0, zero gated at lag0 and 2,522 gated at lag1/2.",
     "Retrospective completion is not first publication, historical vintage, liquidity or market skill.",
     "data/crypto_joint_rank_availability.py", "audit_crypto_joint_rank_availability.py",
     "9a6f53e94d1be6bbc2c2b92de6a98874c0e14bab2a4507504831d67588b70f4d", "authorized-local-data",
     "Existing 2,258-file local crypto archive; fixed 113-month scope and source hash inventory."),
    ("btc-monthly-clock", "actual_local_metadata_audit", 840, "- BTC monthly provenance:",
     "189 complete BTC aggregates match; completion proxy supports 0/63/63/64 joint months at +0/1/7/30 days.",
     "Last full asset calculation is not publication; positive offsets lie inside the target month.",
     "data/btc_monthly_availability.py", "audit_btc_monthly_availability.py",
     "828d5847ec2612ee6ee745baa4546487a8b2f49dba4815f6df33e47763eac0fd", "authorized-local-data",
     "Two existing BTC daily source copies plus stored monthly parquet; fixed reported date scope."),
    ("equity-vendor-basis", "actual_local_metadata_audit", 880, "- Equity vendor basis read-only actual audit:",
     "6,646 matched positive-volume observations; 547 opposite-sign price/volume differences beyond log2, 260 products within log1.05.",
     "Vendor level/volume disagreement is not proof of corporate actions, tradable liquidity or historical accuracy.",
     "data/equity_vendor_notional_compatibility.py", "audit_equity_vendor_notional_compatibility.py",
     "936ba4267f996a2c085bdaa3ba57e7d2b57868b66c175d5c048f87a994434514", "authorized-local-data",
     "Existing source-gated equity archive, deterministic 40-name candidate sample, 2016–17 sessions."),
    ("equity-supervised-cohort", "actual_local_metadata_audit", 920, "- Actual retrospective equity supervised cohort observability:",
     "2018 L20/H20: 106,551 decisions, 91,338 feature/target-ready, 91,140 with future membership; strict basis zero.",
     "Continued future membership can select outcomes; archive observability is not verified first availability or adjusted price lineage.",
     "data/equity_supervised_cohort_coverage.py", "audit_equity_supervised_cohort_coverage.py",
     "1796e9521306a157ac51ec09f7ba915c71de569a9097dd900f52e3d401ff6785", "authorized-local-data",
     "Existing source-gated equity reconstruction, fixed 2018/2025 horizons; no labels exported."),
    ("selective-shift", "synthetic_methodology", 760, "- Selective prediction fixed synthetic",
     "Stationary accepted ~43% at known risk .08; concept-ranking shift accepted ~43% at known risk .40.",
     "Fixed generated shift, not empirical or operational confidence calibration.",
     "validate/selective_abstention.py", "run_selective_abstention.py",
     "f9da847496225dea8cd2ae10dc0e20f91f19b090d1fca29ca9e2e7b25ab8667e", "synthetic-default",
     "Fixed generated cohorts; no local data."),
    ("conformal-coverage", "synthetic_methodology", 800, "- Synthetic conformal stress:",
     "Under covariate shift weighted coverage ~93%, but 12% of intervals infinite; concept shift still breaks coverage.",
     "Known density ratio and invariant conditional law required; no universal conditional or time-series guarantee.",
     "validate/conformal_shift.py", "run_conformal_shift.py",
     "c0be1b5e47777ddd82aefefdb7cf56d329c2f3f0193e5b8164a76b831dd40a01", "synthetic-default",
     "Fixed generated Gaussian cohorts; no local data."),
    ("covariance-stability", "conditional_mathematical_witness", 800, "- Covariance stability:",
     "48 synthetic certified targets; better covariance conditioning did not establish lower held-out variance.",
     "Optimization certificate conditional on a stipulated sample estimator, not population future risk.",
     "portfolio/covariance_stability.py", "audit_covariance_stability.py",
     "1c57e1e37a62197a6290fe60253affc94a29ef2dd453acc24df9fa39497af8c4", "synthetic-default",
     "Three exact committed synthetic return panels; default public panel root."),
    ("joint-dependence", "synthetic_methodology", 840, "- Joint forecast dependence:",
     "Equal marginals with true rho .6 versus independence imply synthetic equal-weight breach ~16% versus intended 5%.",
     "Known Gaussian DGP and fixed portfolios, not a real market risk estimate.",
     "validate/joint_forecast_dependence.py", "run_joint_forecast_dependence.py",
     "bbeb99846dbf260f45fba397ecce5dad77d5f66827ad486a4c040586ad78c0ad", "synthetic-default",
     "Fixed generated Gaussian observations and ensembles."),
    ("nested-h4", "retrospective_real_sensitivity", 840, "- Nested H4 exploratory inference:",
     "Price versus drift passes adjusted comparison despite worse raw MSE; price added to AR1 not established, Holm p .53273.",
     "Fixed exploratory retrospective 165 OOS dates, approximate HAC reference; registered H4 unchanged.",
     "mine/h4_nested_inference.py", "audit_h4_nested_inference.py",
     "5e97e69fb9560aab56699b4026f10bd645a1d310731e91a5e4202b4cbcdbda6d", "authorized-local-data",
     "Existing authorized Coin Metrics BTC daily archive; complete-month fixed comparisons."),
    ("graph-conformal-shift", "synthetic_methodology", 800, "- Generated graph conformal:",
     "Nominal 90%-target coverage stable .966667 versus shifted .155556; singleton error .029579 versus .956262.",
     "Generated as-issued graph only; delayed label selection and drift violate exchangeability.",
     "btcx/as_issued_conformal.py", "audit_btcx_as_issued_conformal.py",
     "8c38943d1190db93ff809ba9dfdd98e22e776fca948f996273f6d0ab3e5a8355", "synthetic-default",
     "Fixed generated graph and label clocks; no registered data."),
    ("label-selection-weighting", "synthetic_methodology", 840, "- Generated selection weighting:",
     "MNAR generated true prevalence .300 vs observed .150512, oracle HT .291436, incorrect MCAR HT .160808.",
     "Known oracle selection probabilities not established for real graph labels; positivity required.",
     "btcx/selection_weighting.py", "audit_btcx_selection_weighting.py",
     "eaf77b8f63a88c3a2edec32e425afa672f2601e09171aa7d2eb9c776f7ccd468", "synthetic-default",
     "Fixed generated population and selection masks."),
    ("cluster-selection-variance", "synthetic_methodology", 880, "- Clustered label selection:",
     "Clustered design variance 4.214x IID with equal marginal inclusion; naive Brier normal coverage 57.7% vs oracle 96%.",
     "Known synthetic design, not evidence of real Elliptic component sampling or universal normal coverage.",
     "btcx/cluster_selection.py", "audit_btcx_cluster_selection.py",
     "a1743437cbee6e64eca02f560901ba50c777a61ca1a22367be34f33a4bf2fe79", "synthetic-default",
     "Fixed generated components and repeated masks."),
    ("group-rank-reliability", "synthetic_methodology", 880, "- Cross-sectional rank reliability:",
     "Group-only factor global IC ~.51, within-group IC undefined and group-neutral spread zero.",
     "Generated groups and fixed exposure assumptions, not trade skill or return forecasts.",
     "validate/rank_reliability.py", "run_rank_reliability.py",
     "6ada126e2c0178ae68908f3e13807d87196cc9325b148bba4db6a04ca6d3f160", "synthetic-default",
     "Fixed generated rank and return-loss cohorts."),
    ("missing-tail-identification", "conditional_mathematical_witness", 880, "- Partial-identification tail risk:",
     "18 synthetic cases' withheld scalar truth contained under stipulated support; crypto wide ES width .908397 vs narrow .158397.",
     "Sharp conditional completion bounds are not population intervals or authentication of missing return support.",
     "portfolio/missing_tail_bounds.py", "audit_missing_tail_bounds.py",
     "96f64b6f89b510b6ea5b5e0864e67c6911f44b0d5077f8e252e1dc45be27f12c", "synthetic-default",
     "Three exact committed synthetic return panels and fixed masks/supports."),
    ("state-conditional-ability", "synthetic_methodology", 920, "- Conditional synthetic forecast ability:",
     "Opposing-state unconditional rejection 5%/9% versus conditional 100%/92%; null conditional rejects 9%/12%.",
     "Approximate HAC/Wald and finite DGP, not universal calibration or exact named GW test.",
     "validate/conditional_forecast_ability.py", "run_conditional_forecast_ability.py",
     "87184b36f98e5db9ebd6dd3b4401a4f1c49b30334354aa640d1621ec1bce6743", "synthetic-default",
     "Fixed generated state and loss-difference cohorts."),
    ("expected-shortfall-attribution", "conditional_mathematical_witness", 920, "- Exact ES attribution:",
     "48 paired synthetic targets/96 attributions, 14 nonunique active faces, top contributor changes 32/48.",
     "Individually sharp component ranges need not be simultaneously attainable; retrospective synthetic risk only.",
     "portfolio/es_attribution.py", "audit_es_attribution.py",
     "fe3fcf17d880ad7526dec01fd1d3c1cb171eebc5b3d1c6a26f0f1b845b821a88", "synthetic-default",
     "Three exact committed synthetic return panels, prior/held-out fixed targets."),
    ("community-transfer", "synthetic_methodology", 920, "- Generated community interpolation vs transfer:",
     "Local Brier .18722, stable warm blend .14288, reversed warm .29205, no superiority in cold transfer.",
     "Historical labels legitimately available are not automatically leakage; warm interpolation cannot prove cold transfer.",
     "btcx/community_transfer.py", "audit_btcx_community_transfer.py",
     "f5377e1a4b40635f2815787d8d564355d091c4718657e25ba255a9b79a373f82", "synthetic-default",
     "Fixed generated communities, historical labels and matched test nodes."),
    ("cross-runtime-replay", "engineering_verification", 920, "- M880 hosted run51829772658",
     "Four exact discrete design/support signatures agree; covariance summary max abs6.01e-12, remaining selected summaries identical.",
     "Checks fixed reduced scientific summaries, not full byte equivalence or independent empirical research.",
     "research/synthetic_replay_comparison.py", "compare_synthetic_annexes.py",
     "8b262e46efaa2da9a32f21ff031533f867a1da3b755ebdd21a89378134ad1f41", "hosted-aggregate-verification",
     "Existing pinned historical synthetic annex and independently rebuilt Linux candidate; exact workflow inputs."),
    ("cli-startup", "engineering_verification", 920, "- CLI startup:",
     "Seven help commands summed median time 50.79s versus 1.21s, exact help bytes and three valid-path outputs.",
     "Descriptive same-host startup timings, not a deterministic wall-time receipt or empirical scientific result.",
     "research/cli_startup.py", "audit_cli_startup.py",
     None, "same-host-timing", "Pinned historical source plus current approved CLI scripts, no market data."),
)


def build_registry(repo, revision=PIN):
    require(revision == PIN, "registry only admits fixed published M920 source")
    repo = Path(repo)
    tree = inspect_tree(repo, revision)
    paths = {f"reports/extension_{r[2]}_milestones.md" for r in DEFINITIONS}
    paths.update("src/quantai/" + r[6] for r in DEFINITIONS)
    paths.update("scripts/" + r[7] for r in DEFINITIONS)
    require(paths <= tree.keys(), "fixed source inventory incomplete")
    blobs = _batch_blobs(repo, {p: tree[p] for p in sorted(paths)})
    cache = {}
    entries = []

    def read(path):
        if path not in cache:
            blob = blobs[path]
            cache[path] = (sha(blob), blob.decode("utf-8-sig").splitlines())
        return cache[path]

    for ident, kind, batch, needle, statement, limit, module, script, receipt, mode, inputs in DEFINITIONS:
        report = f"reports/extension_{batch}_milestones.md"
        report_hash, lines = read(report)
        matches = [(i, s) for i, s in enumerate(lines, 1) if s.startswith(needle)]
        require(len(matches) == 1, f"missing or nonunique evidence anchor: {ident}")
        line_no, line = matches[0]
        require(receipt is None or (FINGERPRINT.fullmatch(receipt) and receipt in line),
                f"reported receipt not present on source anchor: {ident}")
        code = "src/quantai/" + module
        entrypoint = "scripts/" + script
        module_hash, _ = read(code)
        script_hash, _ = read(entrypoint)
        entries.append({
            "id": ident, "evidence_class": kind, "statement": statement, "limitation": limit,
            "anchor": {"report": report, "report_blob_sha256": report_hash,
                       "line": line_no, "line_sha256": sha(line.encode("utf-8")), "prefix": needle},
            "reported_aggregate_sha256": receipt,
            "replay": {"mode": mode, "inputs": inputs,
                       "module": {"path": code, "sha256": module_hash},
                       "entrypoint": {"path": entrypoint, "sha256": script_hash},
                       "help_command": ["python", entrypoint, "--help"],
                       "fixed_default_command": ["python", entrypoint] if mode == "synthetic-default" else None},
        })
    require(len({e["id"] for e in entries}) == len(entries), "duplicate claim identity")
    body = {"schema": "quantai-extension-claim-registry-v1", "revision": revision, "scope": SCOPE,
            "claim_count": len(entries), "classes": sorted({e["evidence_class"] for e in entries}),
            "replay_modes": sorted({e["replay"]["mode"] for e in entries}), "claims": entries,
            "note": "Documentary lineage, exact code/entrypoint paths and reported aggregates only. Commands are not executed by this verifier. Local licensed data require authorized provision; no source authenticity, real skill, legal clearance or publication acceptance inferred."}
    return body | {"content_sha256": sha(encode(body))}


def verify_registry(repo, path, expected_sha256):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= MAX_BYTES,
            "invalid extension ledger file")
    blob = path.read_bytes()
    require(isinstance(expected_sha256, str) and FINGERPRINT.fullmatch(expected_sha256)
            and len(blob) <= MAX_BYTES and sha(blob) == expected_sha256, "independent extension claim digest mismatch")
    value = _strict_json(blob)
    require(isinstance(value, dict) and value.get("schema") == "quantai-extension-claim-registry-v1"
            and value.get("scope") == SCOPE and value.get("revision") == PIN, "invalid extension registry identity")
    exact = build_registry(repo, PIN)
    require(encode(exact) == blob, "extension registry differs from fixed evidence or replay admission")
    rows = exact["claims"]
    return {"verified": True, "revision": PIN, "sha256": expected_sha256, "claims": exact["claim_count"],
            "classes": exact["classes"], "replay_modes": exact["replay_modes"],
            "explicit_synthetic_commands": sum(r["replay"]["fixed_default_command"] is not None for r in rows),
            "source_reports": len({r["anchor"]["report"] for r in rows}), "scope": SCOPE}
