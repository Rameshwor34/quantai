"""Versioned effective recipe identity, separate from exact wire/receipt hashes.

Normalizes declared defaults and known aliases only; preserves ordered lists
and semantically significant omitted override keys. Not a proof that two
requests produce identical numerical results or observe the same data vintage.
"""
from __future__ import annotations

import hashlib
import json
from urllib.parse import parse_qsl, urlsplit

from quantai_api import schemas
from quantai_api.contract import canonical_json
from quantai_api.offline_client import (
    _GETS,
    _POSTS,
    AdmittedContract,
    ClientContractError,
    RequestRecipe,
    RunQuery,
    _assert_recipe,
)
from quantai_api.recipe_document import import_document

SEMANTIC_VERSION = "quantai-effective-recipe-v1"
_FULL_DEFAULT_TYPES = {
    schemas.RunRequest, schemas.PortfolioRequest, schemas.MineRequest, schemas.ForecastRequest,
    schemas.ForecastBootstrapRequest, schemas.DrawdownRequest, schemas.MineOperatingRequest,
    schemas.TailComparisonRequest, schemas.CoverageStressRequest, schemas.ExecutionCapacityRequest,
    schemas.MineEconomicRequest, schemas.MinePairedEconomicRequest,
}
_SCOPE = ("Declared effective input normalization only; exact wire/receipt hashes remain unchanged. "
          "Conditional matching is reported separately. No numerical equality or evidence-vintage assurance.")


def _sha(value: dict) -> str:
    return hashlib.sha256(canonical_json(value)).hexdigest()


def _effective_values(recipe: RequestRecipe) -> dict:
    if recipe.method == "GET" and recipe.route in _GETS:
        parts = urlsplit(recipe.target)
        values = dict(parse_qsl(parts.query, keep_blank_values=True, strict_parsing=True, max_num_fields=32))
        if recipe.route == "/runs":
            for key in ("offset","limit","seed","cost_bps"):
                if key in values:
                    values[key] = int(values[key])
            values = RunQuery.model_validate(values).model_dump(exclude_none=True)
            values.setdefault("offset",0)
            values.setdefault("limit",50)
            if "splitter" in values:
                values["splitter"] = {"purged_walk_forward":"pwf","random_kfold":"kfold"}.get(values["splitter"],values["splitter"])
        elif recipe.route == "/runs/{run_id}":
            values = {"run_id":parts.path[len("/runs/"):]}
        return values
    if recipe.method == "POST" and recipe.route in _POSTS:
        model = _POSTS[recipe.route]
        validated = model.model_validate(json.loads(recipe.body))
        if model is schemas.MineSensitivityRequest:
            # research.sensitivity consumes MineVariant.model_dump(exclude_unset=True).
            # In particular a missing subsidy inherits baseline, but explicit
            # subsidy:null resets to default. Never expand omitted variant keys.
            return {
                "baseline":validated.baseline.model_dump(mode="json"),
                "variants":{name:variant.model_dump(mode="json",exclude_unset=True)
                            for name,variant in validated.variants.items()},
            }
        if model in _FULL_DEFAULT_TYPES:
            return validated.model_dump(mode="json")
    raise ClientContractError("effective normalization is unsupported for operation")


def effective_fingerprint(recipe: RequestRecipe) -> str:
    try:
        _assert_recipe(recipe)
        return _sha({"version":SEMANTIC_VERSION,"contract_sha256":recipe.contract_sha256,
                     "method":recipe.method,"route":recipe.route,"operation_id":recipe.operation_id,
                     "values":_effective_values(recipe)})
    except (TypeError,ValueError,UnicodeError,AttributeError,RecursionError,OverflowError):
        raise ClientContractError("invalid effective recipe identity") from None


def recipe_equivalence(contract: AdmittedContract, left: dict, right: dict) -> dict:
    a,b = import_document(contract,left),import_document(contract,right)
    af,bf = effective_fingerprint(a),effective_fingerprint(b)
    report = {"version":SEMANTIC_VERSION,"contract_sha256":contract.schema_sha256,
              "recipe_sha256":[a.recipe_sha256,b.recipe_sha256],"effective_sha256":[af,bf],
              "same_effective_inputs":af==bf,"same_conditional_precondition":a.if_none_match==b.if_none_match,
              "same_exact_recipe":a.recipe_sha256==b.recipe_sha256,"scope":_SCOPE}
    return report | {"report_sha256":_sha(report)}
