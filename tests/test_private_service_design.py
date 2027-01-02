"""Synthetic decision matrix; no live identity, browser, credential or service."""
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from quantai.private_service_design import (
    FuturePolicy,
    Principal,
    ProviderReference,
    Resource,
    TenantUsage,
    browser_policy,
    evaluate_access,
    evaluate_provider_reference,
    valid_origin,
)

ORIGIN = "https://research.example.invalid"
POLICY = FuturePolicy("offline-future-witness", frozenset({ORIGIN}))
PRINCIPAL = Principal("tenant-a", "member-a", frozenset({
    "job:create", "job:read", "job:cancel", "archive:read", "archive:export", "archive:delete",
    "provider:market-data:read",
}))
NOW = datetime(2026, 12, 27, tzinfo=UTC)
REF = ProviderReference("tenant-a", "member-a", "fixture-provider", "os-protected-store",
                        frozenset({"market-data:read"}), NOW - timedelta(days=1),
                        NOW + timedelta(days=30), False)


def access(**overrides):
    kwargs = dict(principal=PRINCIPAL, resource=Resource("tenant-a", "archive", "sample"),
                  requested_tenant="tenant-a", requested_id="sample", action="archive:read",
                  origin=ORIGIN, method="GET", headers=frozenset({"authorization"}),
                  ambient_credentials=False)
    kwargs.update(overrides)
    policy = kwargs.pop("policy", POLICY)
    return evaluate_access(policy, **kwargs)


def reference(**overrides):
    kwargs = dict(principal=PRINCIPAL, reference=REF, expected_provider="fixture-provider",
                  requested_scope="market-data:read", now=NOW)
    kwargs.update(overrides)
    policy = kwargs.pop("policy", POLICY)
    return evaluate_provider_reference(policy, **kwargs)


def test_local_default_denies_every_future_capability():
    assert not access(policy=FuturePolicy()).allowed_in_model
    assert not reference(policy=FuturePolicy()).allowed_in_model
    assert not browser_policy(FuturePolicy(), ORIGIN, "GET", frozenset(),
                              ambient_credentials=False).allowed_in_model


@pytest.mark.parametrize("action,method,kind", [
    ("job:read", "GET", "job"), ("job:cancel", "POST", "job"),
    ("archive:read", "GET", "archive"), ("archive:export", "POST", "archive"),
    ("archive:delete", "DELETE", "archive"),
])
def test_same_tenant_per_action_scope_and_cross_tenant_refusal(action, method, kind):
    own = Resource("tenant-a", kind, "sample")
    other = replace(own, tenant="tenant-b")
    narrow = replace(PRINCIPAL, scopes=frozenset({action}))
    args = dict(action=action, method=method, principal=narrow)
    assert access(resource=own, **args).allowed_in_model
    rejected = access(resource=other, **args)
    assert not rejected.allowed_in_model
    assert rejected == access(resource=None, **args)
    assert not access(resource=own, requested_tenant="tenant-b", **args).allowed_in_model
    assert not access(resource=own, requested_id="guess", **args).allowed_in_model


@pytest.mark.parametrize("overrides", [
    {"principal": None}, {"principal": replace(PRINCIPAL, scopes=frozenset())},
    {"principal": replace(PRINCIPAL, scopes=frozenset({"archive:read", "*"}))},
    {"principal": replace(PRINCIPAL, scopes=frozenset({"job:read"}))},
    {"principal": replace(PRINCIPAL, tenant="tenant-b")},
    {"principal": replace(PRINCIPAL, subject="")}, {"headers": frozenset()},
    {"headers": frozenset({"authorization", "x-tenant"})},
    {"method": "POST"}, {"action": "archive:*"}, {"ambient_credentials": True},
    {"requested_id": "../sample"}, {"resource": Resource("tenant-a", "job", "sample")},
    {"reserved_bytes": 1},
])
def test_ambiguous_identity_scope_request_or_resource_denied(overrides):
    assert not access(**overrides).allowed_in_model


@pytest.mark.parametrize("origin", [
    "*", "null", "", "http://research.example.invalid", ORIGIN + "/",
    ORIGIN + "?x=1", ORIGIN + "#fragment", ORIGIN + ":443", ORIGIN + ":0",
    ORIGIN + ":65536", ORIGIN + ":0444", "https://user@research.example.invalid",
    "https://Research.example.invalid", "https://research.example.invalid.",
    "https://127.0.0.1", "https://[::1]", "https://research%2eexample.invalid", ORIGIN + "\n",
])
def test_rejects_noncanonical_origins(origin):
    assert not valid_origin(origin)
    assert not browser_policy(POLICY, origin, "GET", frozenset(), ambient_credentials=False).allowed_in_model


@pytest.mark.parametrize("origin", [
    ORIGIN + ".evil.invalid", "https://evil.research.example.invalid",
    "https://research.example.invalid:8443", "https://other.example.invalid",
])
def test_canonical_but_unapproved_origin_denied(origin):
    assert valid_origin(origin)
    assert not browser_policy(POLICY, origin, "GET", frozenset(), ambient_credentials=False).allowed_in_model


def test_preflight_only_and_explicit_alternate_port():
    port_origin = ORIGIN + ":8443"
    policy = replace(POLICY, origins=frozenset({port_origin}))
    result = browser_policy(policy, port_origin, "POST", frozenset({"authorization", "content-type"}),
                            ambient_credentials=False)
    assert result.allowed_in_model and result.internal_reason == "origin_method_headers_only"
    assert not access(policy=policy, origin=port_origin, principal=None).allowed_in_model
    for method in ("OPTIONS", "PUT", "PATCH", "TRACE", "get"):
        assert not browser_policy(policy, port_origin, method, frozenset(),
                                  ambient_credentials=False).allowed_in_model
    for headers in (frozenset({"cookie"}), frozenset({"Authorization"}), frozenset({"*"})):
        assert not browser_policy(policy, port_origin, "GET", headers,
                                  ambient_credentials=False).allowed_in_model
    assert not browser_policy(policy, port_origin, "GET", frozenset(),
                              ambient_credentials=True).allowed_in_model
    assert not access(policy=replace(POLICY, origins=frozenset({ORIGIN, "*"}))).allowed_in_model


def create(**overrides):
    args = dict(action="job:create", method="POST", resource=None,
                usage=TenantUsage("tenant-a", 3, 2**30 - 10), reserved_bytes=10)
    args.update(overrides)
    return access(**args)


def test_quota_boundary():
    assert create().allowed_in_model
    for overrides in (
        {"resource": Resource("tenant-a", "job", "sample")},
        {"usage": None}, {"usage": TenantUsage("tenant-b", 0, 0)},
        {"usage": TenantUsage("tenant-a", 4, 0)}, {"usage": TenantUsage("tenant-a", -1, 0)},
        {"usage": TenantUsage("tenant-a", True, 0)}, {"usage": TenantUsage("tenant-a", 0, -1)},
        {"reserved_bytes": 11}, {"reserved_bytes": 0}, {"reserved_bytes": True},
        {"reserved_bytes": 2**28 + 1},
    ):
        assert not create(**overrides).allowed_in_model


def test_provider_reference_lifecycle_strict_expiry_and_rotation_boundaries():
    assert reference().allowed_in_model
    assert reference(reference=replace(REF, rotated_at=NOW, expires_at=NOW + timedelta(days=90))).allowed_in_model
    for ref in (
        replace(REF, revoked=True), replace(REF, revoked=None),
        replace(REF, expires_at=NOW), replace(REF, rotated_at=NOW + timedelta(seconds=1)),
        replace(REF, expires_at=REF.rotated_at + timedelta(days=90, seconds=1)),
        replace(REF, rotated_at=NOW.replace(tzinfo=None)),
        replace(REF, expires_at=NOW.replace(tzinfo=None)), replace(REF, tenant="tenant-b"),
        replace(REF, owner="member-b"), replace(REF, provider="other-provider"),
        replace(REF, store_kind="plaintext"), replace(REF, scopes=frozenset()),
        replace(REF, scopes=frozenset({"market-data:read", "order:write"})),
    ):
        assert not reference(reference=ref).allowed_in_model


def test_provider_reference_missing_permission_or_scope_denied():
    for overrides in (
        {"principal": None}, {"reference": None}, {"requested_scope": "account-snapshot:read"},
        {"principal": replace(PRINCIPAL, scopes=frozenset({"archive:read"}))},
        {"reference": replace(REF, scopes=frozenset({"account-snapshot:read"})),
         "requested_scope": "account-snapshot:read"},
        {"requested_scope": "order:write"}, {"expected_provider": "wrong"},
        {"now": NOW.replace(tzinfo=None)},
        {"principal": replace(PRINCIPAL, tenant="tenant-b")},
        {"principal": replace(PRINCIPAL, subject="member-b")},
    ):
        assert not reference(**overrides).allowed_in_model
