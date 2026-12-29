"""Tests for Step 6: Proof checks, uptime/latency, failures/timeouts, GitHub signal, and scheduler."""

import asyncio
from datetime import datetime, timedelta, timezone
import ipaddress

from fastapi.testclient import TestClient
import httpx
import pytest
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app.core.bootstrap import ensure_admin_from_env
from app.core.config import Settings
from app.core.errors import AppError
from app.core.ssrf import safe_fetch_public_https
from app.models.tables import ApiEntry, Check, User
from app.services.proof import (
    fetch_github_activity,
    recalculate_all_api_health_summaries,
    run_http_proof_check,
    run_scheduled_checks_once,
)


def _public_resolver(_hostname: str, _port: int = 443):
    return [ipaddress.ip_address("93.184.216.34")]


def _register_and_token(client: TestClient, email: str) -> str:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongUserPass123", "full_name": "Tester"},
    )
    assert resp.status_code == 201
    return resp.json()["access_token"]


def _create_approved_api(
    db_session: Session,
    owner: User,
    *,
    slug: str = "sample-tn-api",
    url: str = "https://api.example.tn/v1/data",
    github_repo: str | None = "mn-youssef/tn-municipality-api",
    status: str = "approved",
) -> ApiEntry:
    entry = ApiEntry(
        owner_id=owner.id,
        name=f"API {slug}",
        slug=slug,
        description="A" * 160,
        base_url="https://api.example.tn",
        definition_url=url,
        definition_format="other",
        is_official=False,
        category="Transport & Maps",
        platform="all",
        environment="production",
        tags=["tunisia"],
        auth_method="none",
        status=status,
        is_verified_source=True,
        source_reference=url,
        github_repo=github_repo,
    )
    db_session.add(entry)
    db_session.commit()
    db_session.refresh(entry)
    return entry


def test_http_proof_check_success_failures_and_timeouts(db_session: Session) -> None:
    """Separate live API vs docs vs 401/403 auth-required; test 500, timeout, network, SSRF, and size cap."""
    user = User(email="proofowner@dalil.tn", role="provider")
    db_session.add(user)
    db_session.commit()
    api = _create_approved_api(db_session, user)

    # 1. 200 JSON -> live_api_responded (is_up=True)
    ok_transport = httpx.MockTransport(lambda _req: httpx.Response(200, json={"ok": True}))
    c1 = asyncio.run(
        run_http_proof_check(api, db_session, resolver=_public_resolver, transport=ok_transport)
    )
    assert c1.is_up is True
    assert c1.result_kind == "live_api_responded"
    assert c1.status_code == 200
    assert c1.latency_ms is not None and c1.latency_ms >= 1
    assert c1.content_type == "application/json"
    assert "live API responded" in c1.what_tested
    assert api.uptime_pct == 100.0
    assert api.avg_latency_ms is not None

    # 1b. Gzip-encoded JSON response -> decoded once cleanly (no double-decompression error)
    import gzip

    gz_body = gzip.compress(b'{"ok": true}')
    gz_transport = httpx.MockTransport(
        lambda _req: httpx.Response(
            200,
            content=gz_body,
            headers={"Content-Encoding": "gzip", "Content-Type": "application/json"},
        )
    )
    gz_resp = asyncio.run(
        safe_fetch_public_https(
            "https://api.example.tn/gzip",
            resolver=_public_resolver,
            transport=gz_transport,
        )
    )
    assert gz_resp.status_code == 200
    assert gz_resp.json() == {"ok": True}

    # 2. 200 HTML docs -> documentation_reachable (excluded from uptime_pct and latency)
    docs_transport = httpx.MockTransport(
        lambda _req: httpx.Response(200, html="<html><body>API Docs</body></html>")
    )
    c_docs = asyncio.run(
        run_http_proof_check(api, db_session, resolver=_public_resolver, transport=docs_transport)
    )
    assert c_docs.is_up is True
    assert c_docs.result_kind == "documentation_reachable"
    assert "documentation reachable" in c_docs.what_tested.lower()
    assert "does not prove live API endpoints responded" in c_docs.what_tested
    # Docs check must not alter live API uptime/latency
    assert api.uptime_pct == 100.0

    # 3. 401 Auth-gated response -> reachable_auth_required (sign-in required, not counted as live API uptime)
    err401_transport = httpx.MockTransport(lambda _req: httpx.Response(401, json={"err": "unauth"}))
    c_auth = asyncio.run(
        run_http_proof_check(api, db_session, resolver=_public_resolver, transport=err401_transport)
    )
    assert c_auth.is_up is True
    assert c_auth.result_kind == "reachable_auth_required"
    assert c_auth.status_code == 401
    assert "sign-in/API credentials are required" in c_auth.what_tested
    assert api.uptime_pct == 100.0

    # 4. 500 Internal Server Error -> is_up=False, result_kind=error (1 live / 2 real-API checks = 50%)
    err500_transport = httpx.MockTransport(lambda _req: httpx.Response(500, text="boom"))
    c2 = asyncio.run(
        run_http_proof_check(api, db_session, resolver=_public_resolver, transport=err500_transport)
    )
    assert c2.is_up is False
    assert c2.result_kind == "error"
    assert c2.status_code == 500
    assert c2.error_message == "HTTP 500"
    assert api.uptime_pct == 50.0

    # 5. Timeout -> is_up=False, result_kind=timeout, status_code=None, latency_ms=None
    def raise_timeout(_req):
        raise httpx.ReadTimeout("timed out")

    timeout_transport = httpx.MockTransport(raise_timeout)
    c4 = asyncio.run(
        run_http_proof_check(
            api, db_session, resolver=_public_resolver, transport=timeout_transport, timeout_seconds=2.0
        )
    )
    assert c4.is_up is False
    assert c4.result_kind == "timeout"
    assert c4.status_code is None
    assert c4.latency_ms is None
    assert "timed out" in (c4.error_message or "").lower()

    # 6. ConnectError / TLS failure -> is_up=False, result_kind=error
    def raise_connect(_req):
        raise httpx.ConnectError("SSL: CERTIFICATE_VERIFY_FAILED")

    connect_transport = httpx.MockTransport(raise_connect)
    c5 = asyncio.run(
        run_http_proof_check(api, db_session, resolver=_public_resolver, transport=connect_transport)
    )
    assert c5.is_up is False
    assert c5.result_kind == "error"
    assert "ConnectError" in (c5.error_message or "")
    assert "blocked by security policy" not in c5.what_tested.lower()
    assert "blocked by security policy" not in (c5.error_message or "").lower()

    # 7. Redirect attempt -> blocked by SSRF guard, result_kind=blocked
    redirect_transport = httpx.MockTransport(
        lambda _req: httpx.Response(302, headers={"Location": "http://127.0.0.1/"})
    )
    c6 = asyncio.run(
        run_http_proof_check(api, db_session, resolver=_public_resolver, transport=redirect_transport)
    )
    assert c6.is_up is False
    assert c6.result_kind == "blocked"
    assert "redirect_blocked" in c6.what_tested

    # 8. Oversized response body blocked by max_bytes cap
    huge_transport = httpx.MockTransport(lambda _req: httpx.Response(200, content=b"x" * 2048))
    with pytest.raises(AppError) as size_exc:
        asyncio.run(
            safe_fetch_public_https(
                "https://api.example.tn/huge",
                max_bytes=512,
                resolver=_public_resolver,
                transport=huge_transport,
            )
        )
    assert size_exc.value.code == "response_too_large"

    c7 = asyncio.run(
        run_http_proof_check(
            api, db_session, resolver=_public_resolver, transport=huge_transport, max_bytes=512
        )
    )
    assert c7.is_up is False
    assert c7.result_kind == "blocked"
    assert "response_too_large" in c7.what_tested
    # 1 live response (c1) out of 6 real-API checks (c1, c2, c4, c5, c6, c7) -> 16.67%
    assert api.uptime_pct == 16.67


def test_documentation_only_checks_leave_uptime_null_recalculation_and_dns_not_blocked(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Documentation checks have no uptime/latency; recalculation fixes stale rows; DNS errors are not security blocks."""
    import socket
    owner = User(email="docsproof@dalil.tn", role="provider")
    db_session.add(owner)
    db_session.commit()

    docs_api = _create_approved_api(
        db_session,
        owner,
        slug="docs-only-api",
        url="https://docs.example.tn/getting-started",
        github_repo=None,
    )
    # Seed stale legacy summary metrics to verify recalculation resets them
    docs_api.uptime_pct = 100.0
    docs_api.avg_latency_ms = 85
    db_session.commit()

    docs_transport = httpx.MockTransport(
        lambda _req: httpx.Response(200, html="<html><body>API Docs</body></html>")
    )
    chk_doc = asyncio.run(
        run_http_proof_check(
            docs_api, db_session, resolver=_public_resolver, transport=docs_transport
        )
    )
    assert chk_doc.result_kind == "documentation_reachable"
    assert "documentation reachable" in chk_doc.what_tested.lower()
    assert docs_api.uptime_pct is None
    assert docs_api.avg_latency_ms is None

    # Force stale rows back and verify batch recalculation clears docs-only summary fields
    docs_api.uptime_pct = 100.0
    docs_api.avg_latency_ms = 99
    db_session.commit()
    recalculate_all_api_health_summaries(db_session)
    db_session.refresh(docs_api)
    assert docs_api.uptime_pct is None
    assert docs_api.avg_latency_ms is None

    # DNS failure must be recorded as an error, NEVER "blocked by security policy"
    real_api = _create_approved_api(
        db_session,
        owner,
        slug="dns-fail-api",
        url="https://missing.example.tn/v1/items",
        github_repo=None,
    )

    def failing_dns(_hostname: str, _port: int = 443):
        raise AppError(
            status_code=422,
            code="dns_resolution_failed",
            message="DNS resolution failed for hostname 'missing.example.tn'.",
        )

    chk_dns = asyncio.run(
        run_http_proof_check(real_api, db_session, resolver=failing_dns)
    )
    assert chk_dns.is_up is False
    assert chk_dns.result_kind == "error"
    assert "dns" in chk_dns.what_tested.lower()
    assert "blocked by security policy" not in chk_dns.what_tested.lower()
    assert "blocked by security policy" not in (chk_dns.error_message or "").lower()

    # Verify default_resolve_host_ips when socket.getaddrinfo fails also records DNS error, not security block
    def raise_gaierror(*_args, **_kwargs):
        raise socket.gaierror(11001, "getaddrinfo failed")

    monkeypatch.setattr(socket, "getaddrinfo", raise_gaierror)
    chk_gai = asyncio.run(run_http_proof_check(real_api, db_session))
    assert chk_gai.is_up is False
    assert chk_gai.result_kind == "error"
    assert "dns" in chk_gai.what_tested.lower()
    assert "blocked by security policy" not in chk_gai.what_tested.lower()
    assert "blocked by security policy" not in (chk_gai.error_message or "").lower()


def test_github_activity_signal_success_and_failures() -> None:
    """GitHub signal parses active repo metadata and handles 404/403/timeouts gracefully."""
    recent_push = (datetime.now(timezone.utc) - timedelta(days=5)).isoformat().replace("+00:00", "Z")
    ok_transport = httpx.MockTransport(
        lambda _req: httpx.Response(
            200,
            json={
                "full_name": "mn-youssef/tn-municipality-api",
                "html_url": "https://github.com/mn-youssef/tn-municipality-api",
                "stargazers_count": 147,
                "open_issues_count": 3,
                "pushed_at": recent_push,
                "archived": False,
                "license": {"spdx_id": "MIT"},
            },
        )
    )
    signal = asyncio.run(
        fetch_github_activity(
            "mn-youssef/tn-municipality-api",
            resolver=_public_resolver,
            transport=ok_transport,
        )
    )
    assert signal["status"] == "ok"
    assert signal["stars"] == 147
    assert signal["activity_status"] == "active"
    assert signal["license"] == "MIT"
    assert "does not prove the hosted API server is currently up" in signal["proves"]

    # 404 / 403 rate-limit handled safely
    rate_limited = httpx.MockTransport(lambda _req: httpx.Response(403, json={"message": "rate limit"}))
    rl_signal = asyncio.run(
        fetch_github_activity("mn-youssef/tn-municipality-api", resolver=_public_resolver, transport=rate_limited)
    )
    assert rl_signal["status"] == "unavailable"
    assert rl_signal["status_code"] == 403
    assert "does not prove API downtime" in rl_signal["proves"]

    # Timeout handled safely
    def raise_timeout(_req):
        raise httpx.ConnectTimeout("timeout")

    to_signal = asyncio.run(
        fetch_github_activity(
            "mn-youssef/tn-municipality-api",
            resolver=_public_resolver,
            transport=httpx.MockTransport(raise_timeout),
        )
    )
    assert to_signal["status"] == "timeout"


def test_checks_endpoints_rbac_github_repo_validation_and_scheduler(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify POST/GET /checks permissions, github_repo normalization, and scheduled check execution."""
    monkeypatch.setattr("app.core.ssrf.default_resolve_host_ips", _public_resolver)
    ensure_admin_from_env(
        db_session,
        Settings(
            DATABASE_URL="sqlite:///:memory:",
            ADMIN_EMAIL="admin@dalil.tn",
            ADMIN_PASSWORD="AdminSuperSecurePassword2027",
        ),
    )

    owner_token = _register_and_token(client, "owner@dalil.tn")
    other_token = _register_and_token(client, "other@dalil.tn")
    admin_token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@dalil.tn", "password": "AdminSuperSecurePassword2027"},
    ).json()["access_token"]

    # Invalid github_repo URL and dot-only segments rejected
    for bad_github in ("http://github.com/owner/repo", ".", "..", "owner/..", "../repo", ".../..."):
        bad_repo = client.post(
            "/api/v1/apis",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={
                "name": "Bad Repo API",
                "definition_url": "https://api.example.tn/spec",
                "definition_format": "openapi",
                "is_official": True,
                "category": "Other",
                "tags": ["test"],
                "description": "A" * 160,
                "github_repo": bad_github,
            },
        )
        assert bad_repo.status_code == 422

    # Valid github_repo URL normalized to owner/repo
    pub = client.post(
        "/api/v1/apis",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "name": "Verified Repo API",
            "definition_url": "https://api.example.tn/spec",
            "definition_format": "other",
            "is_official": False,
            "category": "Transport & Maps",
            "tags": ["maps"],
            "description": "A" * 160,
            "github_repo": "https://github.com/mn-youssef/tn-municipality-api.git",
        },
    )
    assert pub.status_code == 201
    slug = pub.json()["slug"]
    assert pub.json()["github_repo"] == "mn-youssef/tn-municipality-api"

    # Pending checks hidden from visitors
    assert client.get(f"/api/v1/apis/{slug}/checks").status_code == 403

    # Approve API
    assert (
        client.patch(
            f"/api/v1/apis/{slug}/moderation",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"status": "approved"},
        ).status_code
        == 200
    )

    # Unauthenticated & non-owner cannot trigger POST /checks
    assert client.post(f"/api/v1/apis/{slug}/checks").status_code == 401
    assert (
        client.post(
            f"/api/v1/apis/{slug}/checks", headers={"Authorization": f"Bearer {other_token}"}
        ).status_code
        == 403
    )

    # Mock Proof & GitHub responses for live POST /checks endpoint test
    async def fake_http_check(api, db, **_kwargs):
        chk = Check(
            api_id=api.id,
            target_url=api.definition_url,
            http_method="GET",
            is_up=True,
            result_kind="live_api_responded",
            status_code=200,
            latency_ms=45,
            content_type="application/json",
            what_tested=f"GET {api.definition_url} returned HTTP 200. Proves public JSON endpoint is up.",
        )
        db.add(chk)
        api.uptime_pct = 100.0
        api.avg_latency_ms = 45
        db.commit()
        db.refresh(chk)
        return chk

    async def fake_gh(repo: str, **_kwargs):
        return {
            "status": "ok",
            "repo": repo,
            "stars": 147,
            "activity_status": "active",
            "proves": "Proves repository maintenance only.",
        }

    monkeypatch.setattr("app.api.v1.apis.run_http_proof_check", fake_http_check)
    monkeypatch.setattr("app.api.v1.apis.fetch_github_activity", fake_gh)

    triggered = client.post(
        f"/api/v1/apis/{slug}/checks",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert triggered.status_code == 201
    assert triggered.json()["uptime_pct"] == 100.0
    assert triggered.json()["github_activity"]["stars"] == 147

    history = client.get(f"/api/v1/apis/{slug}/checks")
    assert history.status_code == 200
    assert history.json()["total"] == 1
    assert history.json()["check_count"] == 1
    assert history.json()["latest_result_kind"] == "live_api_responded"
    assert history.json()["time_window"]["window_seconds"] == 0
    assert history.json()["items"][0]["status_code"] == 200

    # Scheduler only runs due approved APIs (skips pending and recently checked)
    owner_user = db_session.scalar(select(User).where(User.email == "owner@dalil.tn"))
    due_api = _create_approved_api(
        db_session, owner_user, slug="due-api", github_repo=None, status="approved"
    )
    _create_approved_api(
        db_session, owner_user, slug="pending-api", github_repo=None, status="pending"
    )
    mock_ok = httpx.MockTransport(lambda _req: httpx.Response(200, json={"ok": True}))
    ran_count = asyncio.run(
        run_scheduled_checks_once(db_session, resolver=_public_resolver, transport=mock_ok)
    )
    # `slug` already had a check from 0s ago, `pending-api` is pending -> only `due-api` runs
    assert ran_count == 1
    db_session.refresh(due_api)
    assert due_api.uptime_pct == 100.0

    # Detail and list endpoints both include check_count, latest_result_kind, and time_window
    detail = client.get(f"/api/v1/apis/{slug}").json()
    assert detail["check_count"] == 1
    assert detail["latest_result_kind"] == "live_api_responded"
    assert detail["time_window"] is not None
    assert detail["time_window"]["window_seconds"] == 0

    listing = client.get("/api/v1/apis", params={"page_size": 20}).json()
    by_slug = {item["slug"]: item for item in listing["items"]}
    assert by_slug[slug]["check_count"] == 1
    assert by_slug[slug]["latest_result_kind"] == "live_api_responded"
    assert by_slug[slug]["time_window"]["window_seconds"] == 0
    assert by_slug["due-api"]["check_count"] == 1
    assert by_slug["due-api"]["latest_result_kind"] == "live_api_responded"


def test_list_and_detail_stats_avoid_n_plus_one_queries(
    client: TestClient, db_session: Session
) -> None:
    """Listing multiple APIs uses constant O(1) batched queries regardless of API count."""
    from app.models.tables import Rating

    owner = User(email="batch-owner@dalil.tn", role="provider")
    rater = User(email="batch-rater@dalil.tn", role="provider")
    db_session.add_all([owner, rater])
    db_session.flush()

    now = datetime.now(timezone.utc)
    apis: list[ApiEntry] = []
    for idx in range(8):
        entry = _create_approved_api(
            db_session, owner, slug=f"batch-api-{idx}", github_repo=None, status="approved"
        )
        apis.append(entry)
        db_session.add_all(
            [
                Check(
                    api_id=entry.id,
                    target_url=entry.definition_url,
                    http_method="GET",
                    is_up=True,
                    result_kind="documentation_reachable",
                    status_code=200,
                    latency_ms=30,
                    content_type="text/html",
                    what_tested="Older docs check",
                    checked_at=now - timedelta(minutes=10),
                ),
                Check(
                    api_id=entry.id,
                    target_url=entry.definition_url,
                    http_method="GET",
                    is_up=True,
                    result_kind="reachable_auth_required",
                    status_code=401,
                    latency_ms=25,
                    content_type="application/json",
                    what_tested="Latest auth-required check",
                    checked_at=now,
                ),
                Rating(api_id=entry.id, user_id=rater.id, score=4, comment="Works well"),
            ]
        )
    db_session.commit()

    def count_selects(path: str, params: dict) -> tuple[int, dict]:
        select_count = 0

        def before_cursor_execute(_conn, _cursor, statement, _params, _ctx, _many):
            nonlocal select_count
            if statement.lstrip().upper().startswith("SELECT"):
                select_count += 1

        engine = db_session.get_bind()
        event.listen(engine, "before_cursor_execute", before_cursor_execute)
        try:
            resp = client.get(path, params=params)
        finally:
            event.remove(engine, "before_cursor_execute", before_cursor_execute)
        assert resp.status_code == 200
        return select_count, resp.json()

    queries_for_2, body_2 = count_selects("/api/v1/apis", {"page_size": 2})
    queries_for_8, body_8 = count_selects("/api/v1/apis", {"page_size": 8})

    assert len(body_2["items"]) == 2
    assert len(body_8["items"]) == 8
    # Query count must stay constant (no extra query per API row)
    assert queries_for_2 == queries_for_8
    assert queries_for_8 <= 4

    for item in body_8["items"]:
        assert item["check_count"] == 2
        assert item["latest_result_kind"] == "reachable_auth_required"
        assert item["time_window"]["window_seconds"] == 600
        assert item["rating_count"] == 1
        assert item["avg_rating"] == 4.0

    # Detail endpoint also returns full batched summary fields
    detail = client.get("/api/v1/apis/batch-api-0").json()
    assert detail["check_count"] == 2
    assert detail["latest_result_kind"] == "reachable_auth_required"
    assert detail["time_window"]["window_seconds"] == 600
    assert detail["rating_count"] == 1
    assert detail["avg_rating"] == 4.0


def test_dalil_self_check_proof_works_locally_without_weakening_ssrf(
    client: TestClient,
    db_session: Session,
) -> None:
    """Dalil's seeded self-check runs against local FastAPI ASGI while user-submitted URLs still enforce SSRF."""
    from app.db.seed import seed_tunisian_apis

    seed_tunisian_apis(db_session)
    self_api = db_session.scalar(
        select(ApiEntry).where(ApiEntry.slug == "dalil-catalog-api")
    )
    assert self_api is not None

    chk = asyncio.run(run_http_proof_check(self_api, db_session))
    assert chk.is_up is True
    assert chk.result_kind == "live_api_responded"
    assert chk.status_code == 200
    assert "self-check" in chk.what_tested.lower()
    assert self_api.uptime_pct == 100.0

    # User-submitted API pointing to localhost or private IP must STILL be rejected by SSRF
    user_tok = client.post(
        "/api/v1/auth/register",
        json={"email": "ssrf-check@dalil.tn", "password": "StrongUserPass123"},
    ).json()["access_token"]
    for blocked in (
        "http://localhost:8000/openapi.json",
        "https://localhost/openapi.json",
        "https://127.0.0.1/openapi.json",
    ):
        resp = client.post(
            "/api/v1/apis",
            headers={"Authorization": f"Bearer {user_tok}"},
            json={
                "name": "Localhost Probe API",
                "definition_url": blocked,
                "definition_format": "openapi",
                "is_official": False,
                "category": "Other",
                "tags": ["ssrf"],
                "description": "S" * 160,
            },
        )
        assert resp.status_code == 422
