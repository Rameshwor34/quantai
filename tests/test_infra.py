"""Static guardrail checks on infra/template.yaml (no AWS account needed).

CLAUDE.md guardrail 7 and the guide's AWS footprint table, enforced in CI: only the allowed
services, everything taggable tagged project=quantai, private buckets behind CloudFront OAC,
POST never cached, Lambda well inside the 15-minute limit with capped concurrency, 7-day logs,
a budget alert, and an OIDC deploy role restricted to this repository's main branch.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "infra" / "template.yaml"

ALLOWED_TYPES = {
    "AWS::S3::Bucket",
    "AWS::S3::BucketPolicy",
    "AWS::CloudFront::Distribution",
    "AWS::CloudFront::OriginAccessControl",
    "AWS::CloudFront::Function",
    "AWS::ECR::Repository",
    "AWS::Serverless::Function",
    "AWS::Lambda::Url",
    "AWS::Lambda::Permission",
    "AWS::Logs::LogGroup",
    "AWS::CloudWatch::Alarm",
    "AWS::SNS::Topic",
    "AWS::Budgets::Budget",
    "AWS::IAM::Role",
    "AWS::IAM::OIDCProvider",
}
FORBIDDEN_PREFIXES = ("AWS::EC2::", "AWS::RDS::", "AWS::SageMaker::", "AWS::ElasticLoadBalancing")
# Resource types that accept tags in CloudFormation; every one of them must carry project=quantai.
TAGGABLE = {
    "AWS::S3::Bucket",
    "AWS::CloudFront::Distribution",
    "AWS::ECR::Repository",
    "AWS::Serverless::Function",
    "AWS::Logs::LogGroup",
    "AWS::CloudWatch::Alarm",
    "AWS::SNS::Topic",
    "AWS::IAM::Role",
    "AWS::IAM::OIDCProvider",
}
CACHING_DISABLED = "4135ea2d-6df8-44a3-9df3-4b5a84be39ad"


class _CfnLoader(yaml.SafeLoader):
    """SafeLoader that keeps CloudFormation short-form tags (!Ref, !Sub, ...) as {tag: value}."""


def _cfn_tag(loader: yaml.SafeLoader, tag_suffix: str, node: yaml.Node) -> dict[str, Any]:
    if isinstance(node, yaml.ScalarNode):
        value: Any = loader.construct_scalar(node)
    elif isinstance(node, yaml.SequenceNode):
        value = loader.construct_sequence(node, deep=True)
    else:
        value = loader.construct_mapping(node, deep=True)
    return {tag_suffix: value}


_CfnLoader.add_multi_constructor("!", _cfn_tag)


@pytest.fixture(scope="module")
def template() -> dict[str, Any]:
    with open(TEMPLATE, encoding="utf-8") as fh:
        return yaml.load(fh, Loader=_CfnLoader)  # noqa: S506 - SafeLoader subclass


@pytest.fixture(scope="module")
def resources(template: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return template["Resources"]


def _of_type(resources: dict[str, dict[str, Any]], typ: str) -> dict[str, dict[str, Any]]:
    return {k: v for k, v in resources.items() if v["Type"] == typ}


def _tags(res: dict[str, Any]) -> dict[str, Any]:
    tags = res.get("Properties", {}).get("Tags")
    if isinstance(tags, dict):  # SAM functions use a map
        return tags
    return {t["Key"]: t["Value"] for t in (tags or [])}


def test_only_allowed_services(resources: dict[str, dict[str, Any]]) -> None:
    types = {r["Type"] for r in resources.values()}
    assert types <= ALLOWED_TYPES, f"unexpected resource types: {sorted(types - ALLOWED_TYPES)}"
    assert not any(t.startswith(FORBIDDEN_PREFIXES) for t in types)


def test_every_taggable_resource_tagged_project(resources: dict[str, dict[str, Any]]) -> None:
    untagged = [name for name, r in resources.items() if r["Type"] in TAGGABLE and "project" not in _tags(r)]
    assert not untagged, f"missing project tag: {untagged}"


def test_two_private_encrypted_buckets(resources: dict[str, dict[str, Any]]) -> None:
    buckets = _of_type(resources, "AWS::S3::Bucket")
    assert len(buckets) == 2
    for name, b in buckets.items():
        pab = b["Properties"]["PublicAccessBlockConfiguration"]
        assert all(pab[k] is True for k in (
            "BlockPublicAcls", "BlockPublicPolicy", "IgnorePublicAcls", "RestrictPublicBuckets")), name
        assert "BucketEncryption" in b["Properties"], name


def test_web_bucket_readable_only_by_cloudfront(resources: dict[str, dict[str, Any]]) -> None:
    for pol in _of_type(resources, "AWS::S3::BucketPolicy").values():
        for stmt in pol["Properties"]["PolicyDocument"]["Statement"]:
            assert stmt["Principal"] == {"Service": "cloudfront.amazonaws.com"}
            assert "AWS:SourceArn" in stmt["Condition"]["StringEquals"]
    dist = next(iter(_of_type(resources, "AWS::CloudFront::Distribution").values()))
    s3_origins = [o for o in dist["Properties"]["DistributionConfig"]["Origins"] if "S3OriginConfig" in o]
    assert s3_origins and all("OriginAccessControlId" in o for o in s3_origins)


def test_https_only_and_post_never_cached(resources: dict[str, dict[str, Any]]) -> None:
    cfg = next(iter(_of_type(resources, "AWS::CloudFront::Distribution").values()))["Properties"]["DistributionConfig"]
    behaviours = [cfg["DefaultCacheBehavior"], *cfg.get("CacheBehaviors", [])]
    for b in behaviours:
        assert b["ViewerProtocolPolicy"] in {"https-only", "redirect-to-https"}
        assert "POST" not in b.get("CachedMethods", [])
        if "POST" in b.get("AllowedMethods", []):
            assert b["CachePolicyId"] == CACHING_DISABLED


def test_lambda_limits(resources: dict[str, dict[str, Any]]) -> None:
    fns = _of_type(resources, "AWS::Serverless::Function")
    assert fns
    for name, fn in fns.items():
        p = fn["Properties"]
        assert p["PackageType"] == "Image", name
        assert 0 < p["Timeout"] <= 60, f"{name}: no training in the request path (15-minute hard limit)"
        assert 1 <= p["ReservedConcurrentExecutions"] <= 10, name


def test_logs_kept_seven_days(resources: dict[str, dict[str, Any]]) -> None:
    groups = _of_type(resources, "AWS::Logs::LogGroup")
    assert groups and all(g["Properties"]["RetentionInDays"] == 7 for g in groups.values())


def test_budget_alert_defaults_to_five_dollars(template: dict[str, Any], resources: dict[str, dict[str, Any]]) -> None:
    assert template["Parameters"]["MonthlyBudgetUsd"]["Default"] == 5
    budgets = _of_type(resources, "AWS::Budgets::Budget")
    assert len(budgets) == 1
    b = next(iter(budgets.values()))["Properties"]
    assert b["Budget"]["BudgetLimit"]["Unit"] == "USD"
    kinds = {n["Notification"]["NotificationType"] for n in b["NotificationsWithSubscribers"]}
    assert {"ACTUAL", "FORECASTED"} <= kinds


def test_oidc_role_limited_to_this_repo_main(template: dict[str, Any], resources: dict[str, dict[str, Any]]) -> None:
    assert template["Parameters"]["GithubRepo"]["Default"] == "Rameshwor34/quantai"
    roles = [r for r in _of_type(resources, "AWS::IAM::Role").values()
             if any(s["Action"] == "sts:AssumeRoleWithWebIdentity"
                    for s in r["Properties"]["AssumeRolePolicyDocument"]["Statement"])]
    assert len(roles) == 1
    stmt = roles[0]["Properties"]["AssumeRolePolicyDocument"]["Statement"][0]
    cond = stmt["Condition"]
    assert cond["StringEquals"]["token.actions.githubusercontent.com:aud"] == "sts.amazonaws.com"
    subs = [v for k, v in {**cond.get("StringEquals", {}), **cond.get("StringLike", {})}.items() if k.endswith(":sub")]
    assert len(subs) == 1
    sub = subs[0]["Sub"] if isinstance(subs[0], dict) else subs[0]
    assert sub == "repo:${GithubRepo}:ref:refs/heads/main"
    assert "*" not in sub


def test_no_long_lived_keys(resources: dict[str, dict[str, Any]]) -> None:
    assert not [r for r in resources.values() if r["Type"] in {"AWS::IAM::AccessKey", "AWS::IAM::User"}]


def test_region_pinned_in_samconfig() -> None:
    text = (ROOT / "infra" / "samconfig.toml").read_text(encoding="utf-8")
    assert 'region = "ap-south-1"' in text
