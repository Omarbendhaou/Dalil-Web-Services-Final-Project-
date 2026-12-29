"""Tests for Step 4: API publishing, 150-char rule, SSRF & DNS rebinding, owner edit, admin moderation."""

import asyncio
import ipaddress

from fastapi.testclient import TestClient
import httpx
import pytest
from sqlalchemy.orm import Session

from app.core.bootstrap import ensure_admin_from_env
from app.core.config import Settings
from app.core.errors import AppError
from app.core.ssrf import _PinnedPublicIPBackend, safe_fetch_public_https

VALID_DESCRIPTION = (
    "Sample Tunisian public service API specification for testing catalog publishing, "
    "REST validation rules, minimum description length enforcement, and SSRF-safe "
    "HTTPS URL verification across Dalil."
)


def _public_resolver(_hostname: str, _port: int = 443) -> list[ipaddress.IPv4Address]:
    return [ipaddress.ip_address("93.184.216.34")]


def _register_and_token(client: TestClient, email: str) -> str:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongUserPass123", "full_name": "Publisher"},
    )
    assert resp.status_code == 201
    return resp.json()["access_token"]


def _valid_publish_payload(**overrides) -> dict:
    payload = {
        "name": "Sample Tunisian Open Data API",
        "definition_url": "https://api.example.tn/openapi.json",
        "definition_format": "openapi",
        "is_official": True,
        "logo_url": "https://api.example.tn/logo.png",
        "category": "Government & Open Data",
        "tags": ["Open Data", "CKAN", "open data", "Tunisia"],
        "description": VALID_DESCRIPTION,
        "platform": "web",
        "environment": "production",
        "auth_method": "none",
    }
    payload.update(overrides)
    return payload


def test_publish_requires_provider_and_validates_all_section_4_1_fields(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Publishing stores all Section 4.1 fields, normalizes tags, sets status=pending, and checks auth."""
    monkeypatch.setattr("app.core.ssrf.default_resolve_host_ips", _public_resolver)

    # Unauthenticated visitor cannot publish
    unauth = client.post("/api/v1/apis", json=_valid_publish_payload())
    assert unauth.status_code == 401

    token = _register_and_token(client, "owner@dalil.tn")
    resp = client.post(
        "/api/v1/apis",
        headers={"Authorization": f"Bearer {token}"},
        json=_valid_publish_payload(status="approved"),  # Attempted status override must be ignored
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["name"] == "Sample Tunisian Open Data API"
    assert body["slug"] == "sample-tunisian-open-data-api"
    assert body["definition_url"] == "https://api.example.tn/openapi.json"
    assert body["definition_format"] == "openapi"
    assert body["is_official"] is True
    assert body["logo_url"] == "https://api.example.tn/logo.png"
    assert body["category"] == "Government & Open Data"
    assert body["tags"] == ["open data", "ckan", "tunisia"]
    assert len(body["description"]) >= 150
    assert body["base_url"] == "https://api.example.tn"
    assert body["status"] == "pending"
    assert "_links" in body

    # Verify meta filters endpoint exposes dropdown options
    meta = client.get("/api/v1/meta/filters")
    assert meta.status_code == 200
    assert "Government & Open Data" in meta.json()["categories"]
    assert "wadl" in meta.json()["definition_formats"]


def test_publish_rejects_short_description_under_150_chars(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Descriptions shorter than 150 characters (or whitespace-padded) fail with 422."""
    monkeypatch.setattr("app.core.ssrf.default_resolve_host_ips", _public_resolver)
    token = _register_and_token(client, "shortdesc@dalil.tn")

    too_short = client.post(
        "/api/v1/apis",
        headers={"Authorization": f"Bearer {token}"},
        json=_valid_publish_payload(description="Too short for Dalil catalog."),
    )
    assert too_short.status_code == 422
    assert too_short.json()["error"]["code"] == "validation_error"

    whitespace_padded = client.post(
        "/api/v1/apis",
        headers={"Authorization": f"Bearer {token}"},
        json=_valid_publish_payload(description=("   " * 50) + "only 15 chars  "),
    )
    assert whitespace_padded.status_code == 422


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://catalog.data.gov.tn/openapi.json",  # Non-HTTPS scheme
        "file:///etc/passwd",  # Local file scheme
        "https://user:pass@catalog.data.gov.tn/openapi.json",  # Embedded credentials
        "https://localhost/openapi.json",  # Localhost hostname
        "https://metadata.google.internal/computeMetadata/v1/",  # Cloud metadata hostname
        "https://127.0.0.1/openapi.json",  # Loopback IPv4 literal
        "https://10.0.0.5/openapi.json",  # RFC1918 private IPv4
        "https://172.16.0.1/openapi.json",  # RFC1918 private IPv4
        "https://192.168.1.1/openapi.json",  # RFC1918 private IPv4
        "https://169.254.169.254/latest/meta-data/",  # Link-local / AWS metadata
        "https://[::1]/openapi.json",  # Loopback IPv6
        "https://[::ffff:127.0.0.1]/openapi.json",  # IPv4-mapped IPv6 loopback
    ],
)
def test_ssrf_blocks_unsafe_schemes_hosts_and_private_ips(
    client: TestClient, bad_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Reject HTTP, local/internal hostnames, credentials, and private/metadata IP literals."""
    monkeypatch.setattr("app.core.ssrf.default_resolve_host_ips", _public_resolver)
    token = _register_and_token(client, f"ssrf-{abs(hash(bad_url))}@dalil.tn")

    resp = client.post(
        "/api/v1/apis",
        headers={"Authorization": f"Bearer {token}"},
        json=_valid_publish_payload(definition_url=bad_url),
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"].startswith(("unsafe_", "ssrf_", "invalid_"))


def test_ssrf_blocks_domain_resolving_to_private_ip(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Even a normal-looking domain is rejected if DNS returns a private or metadata IP."""

    def sneaky_private_dns(_hostname: str, _port: int = 443):
        return [ipaddress.ip_address("93.184.216.34"), ipaddress.ip_address("10.0.0.42")]

    monkeypatch.setattr("app.core.ssrf.default_resolve_host_ips", sneaky_private_dns)
    token = _register_and_token(client, "dnsprivate@dalil.tn")

    resp = client.post(
        "/api/v1/apis",
        headers={"Authorization": f"Bearer {token}"},
        json=_valid_publish_payload(definition_url="https://tricky.example.tn/spec.json"),
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "ssrf_blocked_ip"


def test_ssrf_blocks_dns_rebinding_and_http_redirects() -> None:
    """safe_fetch_public_https detects DNS rebinding and blocks 3xx HTTP redirects."""
    call_count = 0

    def rebinding_resolver(_hostname: str, _port: int = 443):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return [ipaddress.ip_address("93.184.216.34")]
        return [ipaddress.ip_address("169.254.169.254")]

    with pytest.raises(AppError) as rebind_exc:
        asyncio.run(
            safe_fetch_public_https(
                "https://rebind.example.tn/openapi.json",
                resolver=rebinding_resolver,
            )
        )
    assert rebind_exc.value.code == "dns_rebinding_detected"

    # Also test redirect blocking using httpx.MockTransport
    redirect_transport = httpx.MockTransport(
        lambda request: httpx.Response(
            302, headers={"Location": "http://169.254.169.254/latest/meta-data/"}
        )
    )
    with pytest.raises(AppError) as redirect_exc:
        asyncio.run(
            safe_fetch_public_https(
                "https://redirector.example.tn/openapi.json",
                resolver=_public_resolver,
                transport=redirect_transport,
            )
        )
    assert redirect_exc.value.code == "redirect_blocked"

    # Valid public non-redirect response succeeds
    ok_transport = httpx.MockTransport(lambda request: httpx.Response(200, json={"openapi": "3.1.0"}))
    ok_resp = asyncio.run(
        safe_fetch_public_https(
            "https://valid.example.tn/openapi.json",
            resolver=_public_resolver,
            transport=ok_transport,
        )
    )
    assert ok_resp.status_code == 200


def test_owner_only_editing_and_admin_approval_workflow(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only owner/admin can edit/view pending APIs; only admin can approve; URL edit resets pending."""
    monkeypatch.setattr("app.core.ssrf.default_resolve_host_ips", _public_resolver)
    ensure_admin_from_env(
        db_session,
        Settings(
            DATABASE_URL="sqlite:///:memory:",
            ADMIN_EMAIL="moderator@dalil.tn",
            ADMIN_PASSWORD="ModeratorSecurePassword2027",
        ),
    )

    owner_token = _register_and_token(client, "alice@dalil.tn")
    other_token = _register_and_token(client, "bob@dalil.tn")
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "moderator@dalil.tn", "password": "ModeratorSecurePassword2027"},
    )
    admin_token = admin_login.json()["access_token"]

    # Owner publishes -> pending
    pub = client.post(
        "/api/v1/apis",
        headers={"Authorization": f"Bearer {owner_token}"},
        json=_valid_publish_payload(name="Sample Logistics API"),
    )
    assert pub.status_code == 201
    slug = pub.json()["slug"]

    # Pending API hidden from visitors and other providers, visible to owner & admin
    assert client.get(f"/api/v1/apis/{slug}").status_code == 403
    assert (
        client.get(
            f"/api/v1/apis/{slug}", headers={"Authorization": f"Bearer {other_token}"}
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/apis/{slug}", headers={"Authorization": f"Bearer {owner_token}"}
        ).status_code
        == 200
    )

    # Other provider cannot edit or delete owner's API
    other_edit = client.patch(
        f"/api/v1/apis/{slug}",
        headers={"Authorization": f"Bearer {other_token}"},
        json={"name": "Hijacked Name"},
    )
    assert other_edit.status_code == 403
    assert other_edit.json()["error"]["code"] == "not_api_owner"

    assert (
        client.delete(
            f"/api/v1/apis/{slug}", headers={"Authorization": f"Bearer {other_token}"}
        ).status_code
        == 403
    )

    # Provider cannot self-approve
    self_approve = client.patch(
        f"/api/v1/apis/{slug}/moderation",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"status": "approved"},
    )
    assert self_approve.status_code == 403
    assert self_approve.json()["error"]["code"] == "insufficient_permissions"

    # Admin approves -> now publicly visible
    approved = client.patch(
        f"/api/v1/apis/{slug}/moderation",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"status": "approved"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert client.get(f"/api/v1/apis/{slug}").status_code == 200

    # Owner changes ANY field (even non-URL like description/name) -> resets to pending
    name_edit = client.patch(
        f"/api/v1/apis/{slug}",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"name": "Sample Logistics API v2"},
    )
    assert name_edit.status_code == 200
    assert name_edit.json()["status"] == "pending"

    # Re-approve then test URL edit also resets to pending
    assert (
        client.patch(
            f"/api/v1/apis/{slug}/moderation",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"status": "approved"},
        ).status_code
        == 200
    )
    url_edit = client.patch(
        f"/api/v1/apis/{slug}",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"definition_url": "https://logistics.example.tn/openapi-v2.json"},
    )
    assert url_edit.status_code == 200
    assert url_edit.json()["status"] == "pending"

    # Owner can delete their own API
    deleted = client.delete(
        f"/api/v1/apis/{slug}", headers={"Authorization": f"Bearer {owner_token}"}
    )
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/apis/{slug}").status_code == 404


def test_pinned_backend_connects_to_pinned_ip_not_hostname(monkeypatch: pytest.MonkeyPatch) -> None:
    """_PinnedPublicIPBackend passes the validated IP directly to TCP connect."""
    called_hosts: list[str] = []

    async def fake_super_connect(self, host: str, port: int, **kwargs):
        called_hosts.append(host)
        return "mock-stream"

    monkeypatch.setattr("httpcore.AnyIOBackend.connect_tcp", fake_super_connect)
    backend = _PinnedPublicIPBackend("api.example.tn", ipaddress.ip_address("93.184.216.34"))
    result = asyncio.run(backend.connect_tcp("api.example.tn", 443))
    assert result == "mock-stream"
    assert called_hosts == ["93.184.216.34"]
