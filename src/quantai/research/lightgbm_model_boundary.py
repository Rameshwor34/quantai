"""Review guard for current in-memory LightGBM use, not a security sandbox.

This deliberately narrow static contract flags new direct imports/known model
loading or contribution-prediction patterns for manual review. It does not
establish absence across Python dynamic code, dependencies or all execution paths.
"""
from __future__ import annotations

import ast
from pathlib import Path

APPROVED = {
    "src/quantai/backtest/models.py": "LGBMRegressor",
    "src/quantai/btcx/models.py": "LGBMClassifier",
}
FORBIDDEN_KEYWORDS = {"model_file", "model_str", "init_model", "pred_contrib"}
FORBIDDEN_ATTRIBUTES = {"Booster", "model_from_string", "load_model", "load_model_from_string"}
SCOPES = ("src/quantai", "apps/api/quantai_api", "scripts")
MAX_SOURCE = 512 * 1024
MAX_FILES = 2000


def inspect_source(relative: str, source: str) -> tuple[str, ...]:
    tree = ast.parse(source)
    issues = set()
    expected = APPROVED.get(relative)
    aliases = set()
    approved_imports = 0
    allowed_names = set()
    approved_calls = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "lightgbm" or alias.name.startswith("lightgbm."):
                    if expected is None or alias.name != "lightgbm" or alias.asname != "lgb":
                        issues.add("unreviewed_lightgbm_import")
                    aliases.add(alias.asname or alias.name.split(".")[0])
                    approved_imports += 1
        elif isinstance(node, ast.ImportFrom) and (
            node.module == "lightgbm" or (node.module or "").startswith("lightgbm.")
        ):
            issues.add("unreviewed_lightgbm_import")
        elif isinstance(node, ast.Attribute) and node.attr in FORBIDDEN_ATTRIBUTES:
            issues.add("model_artifact_loader_pattern")
        elif isinstance(node, ast.Call):
            if any(k.arg in FORBIDDEN_KEYWORDS for k in node.keywords):
                issues.add("model_or_contribution_keyword_pattern")
            if isinstance(node.func, ast.Attribute) and node.func.attr in ("import_module", "find_spec") or (
                isinstance(node.func, ast.Name) and node.func.id == "__import__"
            ):
                if node.args and isinstance(node.args[0], ast.Constant) and type(node.args[0].value) is str:
                    if node.args[0].value.split(".")[0] == "lightgbm":
                        issues.add("dynamic_lightgbm_import_pattern")
            if isinstance(node.func, ast.Name) and node.func.id == "getattr" and len(node.args) >= 2:
                if isinstance(node.args[1], ast.Constant) and node.args[1].value in FORBIDDEN_ATTRIBUTES:
                    issues.add("dynamic_model_loader_pattern")
            if (isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "lgb"):
                allowed_names.add(id(node.func.value))
                if node.func.attr != expected or node.args or any(k.arg is None for k in node.keywords):
                    issues.add("unreviewed_lightgbm_call")
                approved_calls += 1
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id in aliases and isinstance(node.ctx, ast.Load):
            if id(node) not in allowed_names:
                issues.add("unreviewed_lightgbm_alias_use")
    if expected is not None:
        if approved_imports != 1 or approved_calls != 1:
            issues.add("reviewed_lightgbm_constructor_count_changed")
        if expected == "LGBMRegressor":
            classes = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == expected]
            targeted = classes[0] if len(classes) == 1 else None
            expected_methods = {"fit": 2, "predict": 1}
        else:
            functions = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "train_node_model"]
            targeted = functions[0] if len(functions) == 1 else None
            expected_methods = {"fit": 2, "predict_proba": 1}
        if targeted is None:
            issues.add("reviewed_training_wrapper_missing")
        else:
            found = {k: [] for k in expected_methods}
            for node in ast.walk(targeted):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in found:
                    found[node.func.attr].append(node)
            for name, count in expected_methods.items():
                calls = found[name]
                if len(calls) != 1 or len(calls[0].args) != count or calls[0].keywords or any(
                    isinstance(arg, ast.Starred) for arg in calls[0].args
                ):
                    issues.add("reviewed_fit_or_prediction_signature_changed")
    return tuple(sorted(issues))


def inspect_checkout(root: Path) -> dict:
    """Static explicit Python tree scan; changes require review, not a vulnerability proof."""
    findings = []
    observed = set()
    files = []
    for scope in SCOPES:
        root_dir = root / scope
        if not root_dir.is_dir() or root_dir.is_symlink():
            raise ValueError("scoped source directory unavailable")
        files.extend(root_dir.rglob("*.py"))
    if not 1 <= len(files) <= MAX_FILES:
        raise ValueError("source inventory exceeds review bound")
    for path in sorted(files):
        if path.is_symlink() or path.stat().st_size > MAX_SOURCE:
            raise ValueError("unsafe or oversized source path")
        relative = path.relative_to(root).as_posix()
        if relative in APPROVED:
            observed.add(relative)
        for category in inspect_source(relative, path.read_text(encoding="utf-8-sig")):
            findings.append({"scope_file": relative, "category": category})
    if observed != set(APPROVED):
        raise ValueError("reviewed model source files missing")
    return {
        "scope": "bounded_static_direct_import_and_model_loading_pattern_review",
        "python_file_count": len(files), "reviewed_training_callsites": sorted(observed), "findings": findings,
        "external_model_import_supported": False, "vulnerability_reachability_proven": False,
        "security_clearance": False,
    }
