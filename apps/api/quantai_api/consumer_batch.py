"""Bounded, read-only local consumer batches, partial failures and snapshot lineage."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from quantai_api import schemas
from quantai_api.consumer_contract import ConsumerContract, execute_local_declared, verify_consumer_report
from quantai_api.contract import canonical_json
from quantai_api.offline_client import ClientContractError, RequestRecipe, _parse_json, _validate_local_client
from quantai_api.recipe_document import conditional_document, import_document
from quantai_api.result_document import aggregate_result, compare_results, verify_result
from quantai_api.semantic_recipe import effective_fingerprint

MANIFEST_VERSION = "quantai-consumer-batch-v1"
REPORT_VERSION = "quantai-consumer-batch-report-v1"
DIFF_VERSION = "quantai-consumer-batch-diff-v1"
CHECKPOINT_VERSION = "quantai-consumer-batch-checkpoint-v1"
MAX_BATCH_ITEMS = 6
MAX_BATCH_BYTES = 256 * 1024
MAX_BATCH_ENVELOPE = 1024 * 1024
MAX_CHECKPOINT_BYTES = MAX_BATCH_ENVELOPE - MAX_BATCH_BYTES - 1024
BUDGETS = {
    "simulation_cells": 1_000_000,
    "bootstrap_draws": 2000,
    "execution_observation_scenarios": 360,
    "stress_scenarios": 18,
    "portfolio_optimisations": 2,
}
_SCOPE = ("Sequential local research only; no network, automatic retries or numerical outcome comparisons. "
          "Aggregate receipts retain no raw request/response bodies, queries or header values. "
          "Digest metadata is not proof of execution or the omitted original bytes.")


def _sha(value: dict | bytes) -> str:
    return hashlib.sha256(value if isinstance(value, bytes) else canonical_json(value)).hexdigest()


def parse_batch_input(raw: bytes) -> dict:
    return _parse_json(raw, max_bytes=MAX_BATCH_ENVELOPE)


def _semantic(recipe: RequestRecipe) -> str:
    return _sha({"method": recipe.method, "route": recipe.route, "target": recipe.target,
                 "body_sha256": _sha(recipe.body), "contract_sha256": recipe.contract_sha256,
                 "operation_id": recipe.operation_id})


def _cost(recipe: RequestRecipe) -> dict:
    cost = dict.fromkeys(BUDGETS, 0)
    if recipe.method != "POST":
        return cost
    data = json.loads(recipe.body)
    route = recipe.route
    if route == "/mine/simulate":
        req = schemas.MineRequest.model_validate(data)
        cost["simulation_cells"] = req.horizon_months * req.n_paths
    elif route == "/mine/sensitivity":
        req = schemas.MineSensitivityRequest.model_validate(data)
        cost["simulation_cells"] = req.baseline.horizon_months * req.baseline.n_paths * (1 + len(req.variants))
    elif route in ("/mine/economics", "/mine/economics/compare", "/mine/economics/export"):
        model = schemas.MineEconomicRequest if route == "/mine/economics" else schemas.MinePairedEconomicRequest
        req = model.model_validate(data)
        cost["simulation_cells"] = req.witness.days * req.witness.paths * (1 if route == "/mine/economics" else 2)
    elif route in ("/portfolio/forecast/bootstrap", "/portfolio/tail-compare"):
        model = schemas.ForecastBootstrapRequest if route.endswith("/bootstrap") else schemas.TailComparisonRequest
        cost["bootstrap_draws"] = model.model_validate(data).n_boot
    elif route == "/execution/capacity":
        req = schemas.ExecutionCapacityRequest.model_validate(data)
        cost["execution_observation_scenarios"] = req.observations * len(req.participation_limits)
    elif route == "/portfolio/coverage-stress":
        cost["stress_scenarios"] = len(schemas.CoverageStressRequest.model_validate(data).shocks)
    elif route == "/portfolio/optimise":
        cost["portfolio_optimisations"] = 1
    return cost


@dataclass(frozen=True)
class _Prepared:
    document: dict
    recipe: RequestRecipe
    parent_document: dict | None
    parent_result: dict | None

    def result_kwargs(self, success: bool) -> dict:
        return {"parent_document": self.parent_document, "parent_result": self.parent_result} if success else {}


def _prepare(consumer: ConsumerContract, entries: list[dict], policy: str) -> tuple[list[_Prepared], dict]:
    if policy not in ("stop", "continue") or not isinstance(entries, list) or not 1 <= len(entries) <= MAX_BATCH_ITEMS:
        raise ClientContractError("invalid batch count or failure policy")
    if len(canonical_json({"entries": entries})) > MAX_BATCH_BYTES:
        raise ClientContractError("batch recipe settings exceed size limit")
    prepared, seen = [], set()
    total = dict.fromkeys(BUDGETS, 0)
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) not in ({"document"}, {"document", "parent_document", "parent_result"}):
            raise ClientContractError("invalid batch entry")
        doc = entry["document"]
        recipe = import_document(consumer.admitted, doc)
        consumer.rule(recipe, 200)
        semantic = _semantic(recipe)
        if semantic in seen:
            raise ClientContractError("duplicate normalized batch recipe")
        seen.add(semantic)
        pdoc, presult = entry.get("parent_document"), entry.get("parent_result")
        if recipe.if_none_match is not None:
            if not isinstance(pdoc, dict) or not isinstance(presult, dict):
                raise ClientContractError("conditional batch recipe requires prior snapshot lineage")
            parent = import_document(consumer.admitted, pdoc)
            if parent.if_none_match is not None or _semantic(parent) != semantic:
                raise ClientContractError("conditional lineage requires matching unconditional recipe")
            verified = verify_result(consumer.admitted, pdoc, presult)
            expected = conditional_document(consumer.admitted, pdoc, verified["receipt"])
            if canonical_json(expected) != canonical_json(doc):
                raise ClientContractError("conditional batch recipe does not bind to parent ETag")
        elif pdoc is not None or presult is not None or set(entry) != {"document"}:
            raise ClientContractError("unexpected lineage for unconditional batch recipe")
        for name, amount in _cost(recipe).items():
            total[name] += amount
            if total[name] > BUDGETS[name]:
                raise ClientContractError("aggregate research batch budget exceeded")
        prepared.append(_Prepared(doc, recipe, pdoc, presult))
    return prepared, total


def _manifest(consumer: ConsumerContract, entries: list[dict], policy: str) -> dict:
    _, cost = _prepare(consumer, entries, policy)
    result = {"version": MANIFEST_VERSION, "contract_sha256": consumer.admitted.schema_sha256,
              "rules_sha256": consumer.rules_sha256, "failure_policy": policy,
              "entries": json.loads(canonical_json(entries)), "aggregate_budget": cost,
              "scope": "Explicit portable synthetic settings; no raw response, credentials or arbitrary URLs."}
    result["manifest_sha256"] = _sha(result)
    if len(canonical_json(result)) > MAX_BATCH_BYTES:
        raise ClientContractError("batch manifest exceeds size limit")
    return result


def draft_batch(consumer: ConsumerContract, documents: list[dict], *, policy: str = "stop") -> dict:
    if not isinstance(documents, list) or not 1 <= len(documents) <= MAX_BATCH_ITEMS:
        raise ClientContractError("invalid batch document count")
    entries = [{"document": doc} for doc in documents]
    prepared, _ = _prepare(consumer, entries, policy)
    identities = [effective_fingerprint(item.recipe) for item in prepared]
    if len(identities) != len(set(identities)):
        raise ClientContractError("duplicate effective batch inputs")
    return _manifest(consumer, entries, policy)


def verify_manifest(consumer: ConsumerContract, manifest: dict) -> list[_Prepared]:
    if not isinstance(manifest, dict) or set(manifest) != {
        "version", "contract_sha256", "rules_sha256", "failure_policy", "entries",
        "aggregate_budget", "scope", "manifest_sha256",
    } or manifest.get("version") != MANIFEST_VERSION:
        raise ClientContractError("invalid batch manifest")
    rebuilt = _manifest(consumer, manifest["entries"], manifest["failure_policy"])
    if canonical_json(rebuilt) != canonical_json(manifest):
        raise ClientContractError("batch manifest digest, contract or budget mismatch")
    return _prepare(consumer, manifest["entries"], manifest["failure_policy"])[0]


def review_effective_batch(consumer: ConsumerContract, manifest: dict) -> dict:
    """Flag equivalent prior recipes without rewriting historic valid manifests."""
    items = verify_manifest(consumer, manifest)
    groups = {}
    for index,item in enumerate(items):
        groups.setdefault(effective_fingerprint(item.recipe), []).append(index)
    value = {"version":"quantai-effective-batch-review-v1","manifest_sha256":manifest["manifest_sha256"],
             "effective_input_count":len(groups),"item_count":len(items),
             "duplicate_groups":[{"effective_sha256":key,"indexes":indexes}
                                 for key,indexes in groups.items() if len(indexes)>1],
             "scope":"Metadata review of declared effective inputs only. Existing manifest and receipt bindings unchanged."}
    return value | {"review_sha256":_sha(value)}


def review_batch(consumer: ConsumerContract, manifest: dict) -> dict:
    items = verify_manifest(consumer, manifest)
    return {
        "version": MANIFEST_VERSION, "manifest_sha256": manifest["manifest_sha256"],
        "contract_sha256": manifest["contract_sha256"], "rules_sha256": manifest["rules_sha256"],
        "failure_policy": manifest["failure_policy"], "aggregate_budget": manifest["aggregate_budget"],
        "budget_limits": dict(BUDGETS), "items": [
            {"index": i, "recipe_sha256": item.recipe.recipe_sha256, "method": item.recipe.method,
             "route_template": item.recipe.route, "conditional_snapshot": item.parent_document is not None}
            for i, item in enumerate(items)
        ],
        "executed": False,
        "scope": "All entries preflight validated. Budget estimates are bounded input counts, not runtime guarantees.",
    }


def _outcome(index: int, item: _Prepared, state: str, *, report=None, result=None, code=None) -> dict:
    return {"index": index, "recipe_sha256": item.recipe.recipe_sha256, "state": state,
            "consumer_report": report, "aggregate_result": result, "failure_code": code}


def _batch_report(manifest: dict, outcomes: list[dict]) -> dict:
    states = ("verified_success", "verified_error", "verification_failure", "skipped")
    counts = {state: sum(row["state"] == state for row in outcomes) for state in states}
    value = {
        "version": REPORT_VERSION, "manifest_sha256": manifest["manifest_sha256"],
        "contract_sha256": manifest["contract_sha256"], "rules_sha256": manifest["rules_sha256"],
        "failure_policy": manifest["failure_policy"], "counts": counts,
        "attempted_count": len(outcomes) - counts["skipped"], "outcomes": outcomes,
        "scope": _SCOPE,
    }
    return value | {"batch_report_sha256": _sha(value)}


def _execute_item(client, consumer: ConsumerContract, i: int, item: _Prepared) -> dict:
    try:
        report = execute_local_declared(client, consumer, item.recipe)
        success = report["receipt"]["status_code"] in (200, 304)
        result = aggregate_result(consumer.admitted, item.document, report["receipt"], **item.result_kwargs(success))
        return _outcome(i, item, "verified_success" if success else "verified_error", report=report, result=result)
    except Exception:
        # Never leak exception strings or response bytes, and never retry.
        return _outcome(i, item, "verification_failure", code="local_verification_failed")


def execute_batch(client, consumer: ConsumerContract, manifest: dict) -> dict:
    """Verify every request before issuing one sequential attempt per admitted item."""
    items = verify_manifest(consumer, manifest)
    _validate_local_client(client)
    outcomes = []
    stopped = False
    for i, item in enumerate(items):
        row = _outcome(i, item, "skipped", code="prior_item_failed") if stopped else _execute_item(client, consumer, i, item)
        outcomes.append(row)
        if row["state"] != "verified_success" and manifest["failure_policy"] == "stop":
            stopped = True
    return _batch_report(manifest, outcomes)


def _verify_outcomes(consumer: ConsumerContract, manifest: dict, items: list[_Prepared],
                     rows: list[dict], *, complete: bool) -> list[dict]:
    if (not isinstance(rows, list) or len(rows) > len(items)
            or (complete and len(rows) != len(items))):
        raise ClientContractError("invalid batch outcome prefix")
    outcomes = []
    stopped = False
    for i, (item, row) in enumerate(zip(items[:len(rows)], rows, strict=True)):
        if not isinstance(row, dict) or set(row) != {
            "index", "recipe_sha256", "state", "consumer_report", "aggregate_result", "failure_code",
        }:
            raise ClientContractError("invalid batch outcome")
        state = row["state"]
        if stopped:
            expected = _outcome(i, item, "skipped", code="prior_item_failed")
        elif state == "verification_failure":
            expected = _outcome(i, item, state, code="local_verification_failed")
        elif state in ("verified_success", "verified_error"):
            consumer_report = row["consumer_report"]
            verify_consumer_report(consumer, item.document, consumer_report)
            success = consumer_report["receipt"]["status_code"] in (200, 304)
            result = verify_result(consumer.admitted, item.document, row["aggregate_result"],
                                   **item.result_kwargs(success))
            if canonical_json(result["receipt"]) != canonical_json(consumer_report["receipt"]):
                raise ClientContractError("consumer and aggregate result receipts differ")
            expected = _outcome(i, item, "verified_success" if success else "verified_error",
                                report=consumer_report, result=result)
        else:
            raise ClientContractError("unexpected skipped or unknown batch outcome")
        if canonical_json(expected) != canonical_json(row):
            raise ClientContractError("batch outcome ordering, policy or receipt mismatch")
        outcomes.append(expected)
        if expected["state"] != "verified_success" and manifest["failure_policy"] == "stop":
            stopped = True
    if stopped and len(rows) != len(items):
        raise ClientContractError("stopped prefix must include terminal skipped suffix")
    return outcomes


def verify_batch_report(consumer: ConsumerContract, manifest: dict, report: dict) -> dict:
    items = verify_manifest(consumer, manifest)
    if not isinstance(report, dict):
        raise ClientContractError("invalid batch report")
    outcomes = _verify_outcomes(consumer, manifest, items, report.get("outcomes"), complete=True)
    rebuilt = _batch_report(manifest, outcomes)
    if canonical_json(rebuilt) != canonical_json(report):
        raise ClientContractError("batch report aggregate or digest mismatch")
    return {"version": REPORT_VERSION, "batch_report_sha256": report["batch_report_sha256"],
            "metadata_integrity_verified": True, "raw_response_reverified": False,
            "counts": rebuilt["counts"], "scope": _SCOPE}


_CHECKPOINT_SCOPE = (
    "Verified ordered aggregate prefix only; no raw requests or responses. "
    "Resume never repeats recorded outcomes, including errors; no automatic retries. "
    "Cannot prove execution authenticity or exactly-once work if interrupted before a checkpoint is saved."
)


def _checkpoint(manifest: dict, outcomes: list[dict]) -> dict:
    report = _batch_report(manifest, outcomes)
    ids = [row["consumer_report"]["receipt"]["request_id"] for row in outcomes
           if row["consumer_report"] is not None]
    if len(ids) != len(set(ids)):
        raise ClientContractError("duplicate reported request IDs within checkpoint")
    # Detach the new checkpoint from caller-owned nested prior receipt objects.
    outcomes = json.loads(canonical_json(outcomes))
    value = {
        "version": CHECKPOINT_VERSION, "manifest_sha256": manifest["manifest_sha256"],
        "contract_sha256": manifest["contract_sha256"], "rules_sha256": manifest["rules_sha256"],
        "failure_policy": manifest["failure_policy"], "item_count": len(manifest["entries"]),
        "next_index": len(outcomes), "complete": len(outcomes) == len(manifest["entries"]),
        "attempted_count": report["attempted_count"], "counts": report["counts"], "outcomes": outcomes,
        "scope": _CHECKPOINT_SCOPE,
    }
    checkpoint = value | {"checkpoint_sha256": _sha(value)}
    if len(canonical_json(checkpoint)) > MAX_CHECKPOINT_BYTES:
        raise ClientContractError("batch checkpoint exceeds envelope bound")
    return checkpoint


def _admit_checkpoint(consumer: ConsumerContract, manifest: dict, checkpoint: dict,
                      items: list[_Prepared]) -> list[dict]:
    if not isinstance(checkpoint, dict) or checkpoint.get("version") != CHECKPOINT_VERSION:
        raise ClientContractError("unsupported batch checkpoint")
    outcomes = _verify_outcomes(consumer, manifest, items, checkpoint.get("outcomes"), complete=False)
    expected = _checkpoint(manifest, outcomes)
    if canonical_json(expected) != canonical_json(checkpoint):
        raise ClientContractError("checkpoint binding, cursor, counts or digest mismatch")
    return outcomes


def review_checkpoint(consumer: ConsumerContract, manifest: dict, checkpoint: dict) -> dict:
    """Dry-run verification of metadata; no TestClient or raw bytes needed."""
    items = verify_manifest(consumer, manifest)
    _admit_checkpoint(consumer, manifest, checkpoint, items)
    return {
        "version": CHECKPOINT_VERSION, "checkpoint_sha256": checkpoint["checkpoint_sha256"],
        "manifest_sha256": checkpoint["manifest_sha256"], "next_index": checkpoint["next_index"],
        "item_count": checkpoint["item_count"], "complete": checkpoint["complete"],
        "attempted_count": checkpoint["attempted_count"], "counts": checkpoint["counts"],
        "metadata_integrity_verified": True, "execution_authenticity_verified": False,
        "raw_response_reverified": False, "scope": _CHECKPOINT_SCOPE,
    }


def execute_batch_chunk(client, consumer: ConsumerContract, manifest: dict, *,
                        checkpoint: dict | None = None, max_attempts: int = 1) -> dict:
    """Explicit bounded execution of unrecorded items only; no automatic persistence."""
    if type(max_attempts) is not int or not 1 <= max_attempts <= MAX_BATCH_ITEMS:
        raise ClientContractError("invalid checkpoint chunk attempt limit")
    items = verify_manifest(consumer, manifest)
    outcomes = [] if checkpoint is None else _admit_checkpoint(consumer, manifest, checkpoint, items)
    if len(outcomes) == len(items):
        raise ClientContractError("completed checkpoint cannot be executed again")
    _validate_local_client(client)
    start = len(outcomes)
    for i in range(start, min(start + max_attempts, len(items))):
        row = _execute_item(client, consumer, i, items[i])
        outcomes.append(row)
        if row["state"] != "verified_success" and manifest["failure_policy"] == "stop":
            outcomes.extend(_outcome(j, items[j], "skipped", code="prior_item_failed")
                            for j in range(i+1, len(items)))
            break
    return _checkpoint(manifest, outcomes)


def finish_checkpoint(consumer: ConsumerContract, manifest: dict, checkpoint: dict) -> dict:
    """Export the existing report format only for a complete verified checkpoint."""
    items = verify_manifest(consumer, manifest)
    outcomes = _admit_checkpoint(consumer, manifest, checkpoint, items)
    if len(outcomes) != len(items):
        raise ClientContractError("cannot finish incomplete batch checkpoint")
    report = _batch_report(manifest, outcomes)
    verify_batch_report(consumer, manifest, report)
    return report


def prepare_conditional_batch(consumer: ConsumerContract, manifest: dict, report: dict, indexes: list[int]) -> dict:
    items = verify_manifest(consumer, manifest)
    verify_batch_report(consumer, manifest, report)
    if (not isinstance(indexes, list) or not indexes or any(type(i) is not int or not 0 <= i < len(items) for i in indexes)
            or len(indexes) != len(set(indexes))):
        raise ClientContractError("invalid conditional batch selection")
    entries = json.loads(canonical_json(manifest["entries"]))
    for i in indexes:
        item, outcome = items[i], report["outcomes"][i]
        if item.parent_document is not None or outcome["state"] != "verified_success":
            raise ClientContractError("conditional selection requires verified unconditional snapshot")
        result = outcome["aggregate_result"]
        conditional = conditional_document(consumer.admitted, item.document, result["receipt"])
        entries[i] = {"document": conditional, "parent_document": item.document, "parent_result": result}
    return _manifest(consumer, entries, manifest["failure_policy"])


def _entry(item: _Prepared, result: dict) -> dict:
    return {"document": item.document, "result": result, **item.result_kwargs(True)}


def compare_batches(consumer: ConsumerContract, left_manifest: dict, left_report: dict,
                    right_manifest: dict, right_report: dict) -> dict:
    aitems, bitems = verify_manifest(consumer, left_manifest), verify_manifest(consumer, right_manifest)
    verify_batch_report(consumer, left_manifest, left_report)
    verify_batch_report(consumer, right_manifest, right_report)
    if [_semantic(item.recipe) for item in aitems] != [_semantic(item.recipe) for item in bitems]:
        raise ClientContractError("batch comparison requires identical ordered semantic recipes")
    rows = []
    for i, (a, b, ar, br) in enumerate(zip(aitems, bitems, left_report["outcomes"], right_report["outcomes"], strict=True)):
        comparison = None
        if ar["state"] == br["state"] == "verified_success":
            try:
                comparison = compare_results(consumer.admitted, _entry(a, ar["aggregate_result"]), _entry(b, br["aggregate_result"]))
                state = "metadata_compared"
            except ClientContractError:
                state = "incompatible_provenance_or_metadata"
        else:
            state = "unavailable_result"
        rows.append({"index": i, "semantic_recipe_sha256": _semantic(a.recipe),
                     "left_state": ar["state"], "right_state": br["state"], "comparison_state": state,
                     "comparison": comparison})
    value = {"version": DIFF_VERSION, "contract_sha256": consumer.admitted.schema_sha256,
             "left_batch_report_sha256": left_report["batch_report_sha256"],
             "right_batch_report_sha256": right_report["batch_report_sha256"],
             "items": rows, "numeric_outcome_comparison_available": False, "scope": _SCOPE}
    return value | {"comparison_sha256": _sha(value)}
