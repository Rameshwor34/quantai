"""Offline policy witness for a possible private service; never an auth middleware.

All identities, resource records and credential metadata are synthetic inputs to
a pure function. No server, credential resolution, data operation or I/O.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

_IDENTIFIER = re.compile(r"[a-z][a-z0-9-]{0,47}\Z", re.ASCII)
# Deliberately narrow browser origin dialect: HTTPS DNS names with a lowercase,
# canonical serialization. No IP literals, wildcards or alternate encodings.
_DNS_LABEL = r"[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?"
_ORIGIN = re.compile(rf"https://(?:{_DNS_LABEL}\.)+{_DNS_LABEL}(?::([1-9][0-9]{{0,4}}))?\Z", re.ASCII)
_METHODS = {
    "job:create": "POST", "job:read": "GET", "job:cancel": "POST",
    "archive:read": "GET", "archive:export": "POST", "archive:delete": "DELETE",
}
_HEADERS = frozenset({"authorization", "content-type"})
_READ_ONLY = frozenset({"market-data:read", "account-snapshot:read"})
_PRINCIPAL_SCOPES = frozenset(_METHODS) | frozenset(f"provider:{scope}" for scope in _READ_ONLY)


def valid_identifier(value: object) -> bool:
    return type(value) is str and _IDENTIFIER.fullmatch(value) is not None


def valid_origin(value: object) -> bool:
    if type(value) is not str or len(value) > 255:
        return False
    match = _ORIGIN.fullmatch(value)
    if not match:
        return False
    port = match.group(1)
    # Browser serialization omits the default port. One representation only.
    return port is None or (int(port) != 443 and int(port) <= 65535)


def _scope_set(value: object, allowed: frozenset[str]) -> bool:
    return (
        type(value) is frozenset and bool(value)
        and all(type(s) is str and s in allowed for s in value)
    )


def _utc(value: object) -> bool:
    return type(value) is datetime and value.tzinfo is UTC


@dataclass(frozen=True)
class FuturePolicy:
    """Example design configuration, not actual trusted release approval."""
    mode: str = "local-only"
    origins: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Principal:
    """Would be derived by a reviewed server identity boundary, never a request body."""
    tenant: str
    subject: str
    scopes: frozenset[str]


@dataclass(frozen=True)
class Resource:
    """Would be read from a tenant-bound authoritative store, never request-owned."""
    tenant: str
    kind: str
    object_id: str


@dataclass(frozen=True)
class TenantUsage:
    """Would be a transactionally maintained quota counter, never client supplied."""
    tenant: str
    active_jobs: int
    archive_bytes: int


@dataclass(frozen=True)
class Decision:
    allowed_in_model: bool
    internal_reason: str


def _deny(reason: str) -> Decision:
    return Decision(False, reason)


def _open(policy: FuturePolicy) -> bool:
    return (
        type(policy) is FuturePolicy and policy.mode == "offline-future-witness"
        and type(policy.origins) is frozenset and 1 <= len(policy.origins) <= 8
        and all(valid_origin(o) for o in policy.origins)
    )


def browser_policy(
    policy: FuturePolicy, origin: str, proposed_method: str,
    requested_headers: frozenset[str], *, ambient_credentials: bool,
) -> Decision:
    """Evaluate origin/method/headers only; preflight never grants object access.

    Header names are normalized lowercase by a future HTTP adapter; this model
    demands that canonical form. No cookie/ambient authentication is supported.
    """
    if not _open(policy):
        return _deny("local_only_or_invalid_policy")
    if not valid_origin(origin) or origin not in policy.origins:
        return _deny("origin_not_allowed")
    if type(proposed_method) is not str or proposed_method not in _METHODS.values():
        return _deny("method_not_allowed")
    if type(requested_headers) is not frozenset or not requested_headers <= _HEADERS:
        return _deny("headers_not_allowed")
    if ambient_credentials is not False:
        return _deny("ambient_credentials_not_allowed")
    return Decision(True, "origin_method_headers_only")


def evaluate_access(
    policy: FuturePolicy, *, principal: Principal | None, resource: Resource | None,
    requested_tenant: str, requested_id: str, action: str, origin: str,
    method: str, headers: frozenset[str], ambient_credentials: bool,
    usage: TenantUsage | None = None, reserved_bytes: int = 0,
) -> Decision:
    """Hypothetical access decision for a resolved browser request; does no work."""
    browser = browser_policy(policy, origin, method, headers,
                             ambient_credentials=ambient_credentials)
    if not browser.allowed_in_model:
        return browser
    if (type(principal) is not Principal or not valid_identifier(principal.tenant)
            or not valid_identifier(principal.subject)
            or not _scope_set(principal.scopes, _PRINCIPAL_SCOPES)):
        return _deny("principal_or_scopes_invalid")
    if (type(action) is not str or action not in _METHODS or method != _METHODS[action]
            or action not in principal.scopes or "authorization" not in headers):
        return _deny("action_not_authorized")
    if (not valid_identifier(requested_tenant) or requested_tenant != principal.tenant
            or not valid_identifier(requested_id)):
        return _deny("tenant_or_object_not_authorized")
    kind = action.split(":")[0]
    if action == "job:create":
        # New ID must be absent in the *authoritative* tenant-scoped lookup.
        # Production must allocate atomically; None here is only a fixture.
        if resource is not None:
            return _deny("object_not_available")
        if (type(usage) is not TenantUsage or usage.tenant != principal.tenant
                or type(usage.active_jobs) is not int or not 0 <= usage.active_jobs < 4
                or type(usage.archive_bytes) is not int or not 0 <= usage.archive_bytes <= 2**30
                or type(reserved_bytes) is not int or not 1 <= reserved_bytes <= 2**28
                or usage.archive_bytes + reserved_bytes > 2**30):
            return _deny("quota_not_supported")
    elif (type(resource) is not Resource or resource.tenant != principal.tenant
            or resource.kind != kind or resource.object_id != requested_id):
        # Missing and cross-tenant are the same internal category as well.
        return _deny("tenant_or_object_not_authorized")
    elif usage is not None or type(reserved_bytes) is not int or reserved_bytes != 0:
        return _deny("unexpected_quota_input")
    return Decision(True, "synthetic_access_policy_only")


@dataclass(frozen=True)
class ProviderReference:
    """Metadata only: deliberately no credential value, URI, handle or file path."""
    tenant: str
    owner: str
    provider: str
    store_kind: str
    scopes: frozenset[str]
    rotated_at: datetime
    expires_at: datetime
    revoked: bool


def evaluate_provider_reference(
    policy: FuturePolicy, *, principal: Principal | None,
    reference: ProviderReference | None, expected_provider: str,
    requested_scope: str, now: datetime,
) -> Decision:
    """Read-only reference policy example; cannot retrieve or use any secret."""
    if not _open(policy):
        return _deny("local_only_or_invalid_policy")
    if (type(principal) is not Principal or not valid_identifier(principal.tenant)
            or not valid_identifier(principal.subject)
            or not _scope_set(principal.scopes, _PRINCIPAL_SCOPES)
            or type(reference) is not ProviderReference):
        return _deny("reference_not_authorized")
    if (reference.tenant != principal.tenant or reference.owner != principal.subject
            or not valid_identifier(reference.provider) or reference.provider != expected_provider
            or reference.store_kind not in ("os-protected-store", "managed-secret-store")
            or not _scope_set(reference.scopes, _READ_ONLY)
            or type(requested_scope) is not str or requested_scope not in reference.scopes
            or f"provider:{requested_scope}" not in principal.scopes
            or reference.revoked is not False):
        return _deny("reference_not_authorized")
    if (not _utc(now) or not _utc(reference.rotated_at) or not _utc(reference.expires_at)
            or not reference.rotated_at <= now < reference.expires_at
            or reference.expires_at - reference.rotated_at > timedelta(days=90)):
        return _deny("reference_lifecycle_invalid")
    return Decision(True, "synthetic_reference_metadata_only")
