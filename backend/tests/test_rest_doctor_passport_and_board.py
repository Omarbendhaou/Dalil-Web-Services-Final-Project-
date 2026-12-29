"""Tests for Step 10: REST Doctor (with reasons), Auth Passport, and Missing-API Board."""

import asyncio
import ipaddress

from fastapi.testclient import TestClient
import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.bootstrap import ensure_admin_from_env
from app.core.config import Settings
from app.db.seed import seed_tunisian_apis
from app.models.tables import ApiEntry
from app.services.auth_passport import build_auth_passport
from app.services.rest_doctor import analyze_openapi_spec, run_rest_doctor_check


def _public_resolver(_hostname: str, _port: int = 443):
    return [ipaddress.ip_address("93.184.216.34")]


def _register_and_token(client: TestClient, email: str) -> str:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongUserPass123", "full_name": "Tester"},
    )
    assert resp.status_code == 201
    return resp.json()["access_token"]


def test_rest_doctor_scores_five_rules_with_reasons_and_never_calls_endpoints(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """REST Doctor statically scores 5 IT325 rules with per-check reasons and zero risky endpoint calls."""
    monkeypatch.setattr("app.core.ssrf.default_resolve_host_ips", _public_resolver)

    clean_spec = {
        "openapi": "3.0.3",
        "info": {"title": "Clean Tunisian API", "version": "1.0.0"},
        "servers": [{"url": "https://api.example.tn/v1"}],
        "paths": {
            "/orders": {
                "get": {
                    "operationId": "listOrders",
                    "responses": {
                        "200": {"description": "OK", "content": {"application/json": {}}},
                        "401": {"description": "Unauthorized", "content": {"application/json": {}}},
                    },
                },
                "post": {
                    "operationId": "createOrder",
                    "requestBody": {"content": {"application/json": {}}},
                    "responses": {
                        "201": {"description": "Created", "content": {"application/json": {}}},
                        "422": {"description": "Validation Error", "content": {"application/json": {}}},
                    },
                },
                "delete": {
                    "operationId": "deleteOrder",
                    "responses": {
                        "204": {"description": "No Content"},
                    },
                },
            },
            "/orders/cache": {
                "get": {
                    "operationId": "getCachedOrders",
                    "responses": {
                        "304": {"description": "Not Modified"},
                    },
                }
            },
        },
    }
    clean_report = analyze_openapi_spec(
        clean_spec,
        definition_url="https://api.example.tn/openapi.json",
        base_url="https://api.example.tn",
    )
    assert clean_report["status"] == "analyzed"
    assert clean_report["score"] == 100
    assert len(clean_report["checks"]) == 5
    assert len(clean_report["reasons"]) == 5
    assert all(c["status"] == "pass" and c["reason"] for c in clean_report["checks"])

    # Flawed YAML/JSON spec: HTTP server URL, action verbs in paths, mutating GET, missing error codes & Content-Type
    flawed_yaml = """
openapi: "3.0.1"
info:
  title: Flawed Legacy API
  version: "1.0"
servers:
  - url: http://insecure.example.tn/api
paths:
  /getUsers:
    get:
      operationId: fetchUsers
      responses:
        "200":
          description: OK
  /deleteOrder:
    get:
      operationId: deleteOrderViaGet
      responses:
        "200":
          description: Deleted via GET!
"""
    owner_tok = _register_and_token(client, "doc-owner@dalil.tn")
    other_tok = _register_and_token(client, "doc-other@dalil.tn")

    pub = client.post(
        "/api/v1/apis",
        headers={"Authorization": f"Bearer {owner_tok}"},
        json={
            "name": "Flawed Spec Tunisian API",
            "definition_url": "https://api.example.tn/openapi.yaml",
            "definition_format": "openapi",
            "is_official": True,
            "category": "Other",
            "tags": ["rest-doctor"],
            "description": "A" * 160,
        },
    )
    assert pub.status_code == 201
    slug = pub.json()["slug"]
    assert pub.json()["rest_doctor_report"]["score"] is None

    # Non-owner cannot trigger REST Doctor
    assert (
        client.post(
            f"/api/v1/apis/{slug}/rest-doctor",
            headers={"Authorization": f"Bearer {other_tok}"},
        ).status_code
        == 403
    )

    fetched_urls: list[str] = []

    def spec_only_handler(request: httpx.Request) -> httpx.Response:
        fetched_urls.append(str(request.url))
        if str(request.url) == "https://api.example.tn/openapi.yaml":
            return httpx.Response(200, text=flawed_yaml, headers={"Content-Type": "application/yaml"})
        raise AssertionError(f"REST Doctor must NEVER call endpoint {request.url}")

    api_row = db_session.scalar(select(ApiEntry).where(ApiEntry.slug == slug))
    assert api_row is not None
    report = asyncio.run(
        run_rest_doctor_check(
            api_row,
            db_session,
            resolver=_public_resolver,
            transport=httpx.MockTransport(spec_only_handler),
        )
    )
    # Only the OpenAPI URL was fetched — /getUsers and /deleteOrder were never called
    assert fetched_urls == ["https://api.example.tn/openapi.yaml"]
    assert report["status"] == "analyzed"
    assert report["score"] == 10  # 0 (https) + 10 (warn status codes) + 0 (content_type) + 0 (verbs) + 0 (unsafe GET)
    by_id = {c["id"]: c for c in report["checks"]}
    assert by_id["https_only"]["status"] == "fail"
    assert "http://insecure.example.tn/api" in by_id["https_only"]["reason"]
    assert by_id["no_action_verbs"]["status"] == "fail"
    assert "/getUsers" in by_id["no_action_verbs"]["reason"]
    assert by_id["safe_get_methods"]["status"] == "fail"
    assert "GET /deleteOrder" in by_id["safe_get_methods"]["reason"]
    assert by_id["content_type"]["status"] == "fail"
    assert by_id["status_codes"]["status"] == "warn"
    assert len(report["reasons"]) == 5

    # Non-OpenAPI format returns honest not_analyzed report (never faked)
    other_pub = client.post(
        "/api/v1/apis",
        headers={"Authorization": f"Bearer {owner_tok}"},
        json={
            "name": "HTML Docs Only API",
            "definition_url": "https://docs.example.tn/guide",
            "definition_format": "other",
            "is_official": False,
            "category": "Other",
            "tags": ["docs"],
            "description": "B" * 160,
        },
    )
    other_slug = other_pub.json()["slug"]
    other_doc_resp = client.post(
        f"/api/v1/apis/{other_slug}/rest-doctor",
        headers={"Authorization": f"Bearer {owner_tok}"},
    )
    assert other_doc_resp.status_code == 200
    assert other_doc_resp.json()["rest_doctor_report"]["status"] == "not_analyzed"
    assert other_doc_resp.json()["rest_doctor_report"]["score"] is None
    assert other_doc_resp.json()["rest_doctor_report"]["reasons"]


def test_auth_passport_enriched_for_all_methods_and_seeded_apis(db_session: Session) -> None:
    """Auth Passport covers none, api_key, basic, hmac, and oauth2 with code samples & warnings."""
    for method in ("none", "api_key", "basic", "hmac", "oauth2"):
        passport = build_auth_passport(
            auth_method=method,
            definition_url="https://api.example.tn/v1/data",
            base_url="https://api.example.tn",
        )
        assert passport["method"] == method
        assert "curl" in passport["sample_code"]
        assert "python" in passport["sample_code"]
        assert len(passport["warnings"]) >= 2

    oauth_p = build_auth_passport(
        auth_method="oauth2",
        definition_url="https://api.example.tn/v1/data",
        base_url="https://api.example.tn",
    )
    assert any("PKCE" in w for w in oauth_p["warnings"])

    seed_tunisian_apis(db_session)
    flouci = db_session.scalar(select(ApiEntry).where(ApiEntry.slug == "flouci-payment-api"))
    assert flouci is not None
    assert "curl" in flouci.auth_passport["sample_code"]
    assert "Authorization: Bearer <PUBLIC_KEY>:<PRIVATE_KEY>" == flouci.auth_passport["header"]
    assert flouci.rest_doctor_report["score"] is None

    self_check = db_session.scalar(select(ApiEntry).where(ApiEntry.slug == "dalil-catalog-api"))
    assert self_check is not None
    assert self_check.definition_format == "openapi"
    assert "self-check" in self_check.tags
    assert self_check.rest_doctor_report["status"] == "analyzed"
    assert self_check.rest_doctor_report["score"] == 100
    assert len(self_check.rest_doctor_report["checks"]) == 5
    assert len(self_check.rest_doctor_report["reasons"]) == 5


def test_missing_api_board_capture_dedup_voting_and_fulfillment(
    client: TestClient,
    db_session: Session,
) -> None:
    """Missing-API board records searches, deduplicates, enforces 1 vote/user, and allows admin fulfillment."""
    seed_tunisian_apis(db_session)
    ensure_admin_from_env(
        db_session,
        Settings(
            DATABASE_URL="sqlite:///:memory:",
            ADMIN_EMAIL="board-admin@dalil.tn",
            ADMIN_PASSWORD="BoardAdminPass2027!",
        ),
    )
    admin_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "board-admin@dalil.tn", "password": "BoardAdminPass2027!"},
    ).json()["access_token"]
    user1_tok = _register_and_token(client, "voter1@dalil.tn")
    user2_tok = _register_and_token(client, "voter2@dalil.tn")

    # 1. Anonymous caller cannot create or bump Missing-API requests (401)
    anon_create = client.post(
        "/api/v1/search-requests",
        json={"query_text": "STEG electricity billing"},
    )
    assert anon_create.status_code == 401

    # 1b. Signed-in user1 creates the missing-API request (votes=1)
    created = client.post(
        "/api/v1/search-requests",
        headers={"Authorization": f"Bearer {user1_tok}"},
        json={"query_text": "STEG electricity billing"},
    )
    assert created.status_code == 201
    req_id = created.json()["id"]
    assert created.json()["votes"] == 1
    assert created.json()["status"] == "open"

    # 2. Same user1 submitting the query again does NOT increase votes (stays 1)
    user1_dup = client.post(
        "/api/v1/search-requests",
        headers={"Authorization": f"Bearer {user1_tok}"},
        json={"query_text": "  steg   electricity billing "},
    )
    assert user1_dup.status_code == 200
    assert user1_dup.json()["id"] == req_id
    assert user1_dup.json()["votes"] == 1

    # 2b. Signed-in user2 submitting the same query counts once (1 -> 2), repeat stays 2
    bumped = client.post(
        "/api/v1/search-requests",
        headers={"Authorization": f"Bearer {user2_tok}"},
        json={"query_text": "  steg   electricity billing "},
    )
    assert bumped.status_code == 200
    assert bumped.json()["id"] == req_id
    assert bumped.json()["votes"] == 2
    bumped_repeat = client.post(
        "/api/v1/search-requests",
        headers={"Authorization": f"Bearer {user2_tok}"},
        json={"query_text": "steg electricity billing"},
    )
    assert bumped_repeat.status_code == 200
    assert bumped_repeat.json()["votes"] == 2

    # 3. Unauthenticated user cannot call /votes directly
    assert client.post(f"/api/v1/search-requests/{req_id}/votes").status_code == 401

    # 4. Duplicate vote via /votes from user1 -> 409 Conflict (already voted when creating)
    dup_vote = client.post(
        f"/api/v1/search-requests/{req_id}/votes",
        headers={"Authorization": f"Bearer {user1_tok}"},
    )
    assert dup_vote.status_code == 409
    assert dup_vote.json()["error"]["code"] == "already_voted"

    # Signed-in user3 can upvote via /votes -> votes becomes 3
    user3_tok = _register_and_token(client, "voter3@dalil.tn")
    v3 = client.post(
        f"/api/v1/search-requests/{req_id}/votes",
        headers={"Authorization": f"Bearer {user3_tok}"},
    )
    assert v3.status_code == 201
    assert v3.json()["votes"] == 3
    assert v3.json()["user_has_voted"] is True

    # Second item with lower votes sorts after higher-voted item
    other = client.post(
        "/api/v1/search-requests",
        headers={"Authorization": f"Bearer {user2_tok}"},
        json={"query_text": "SONEDE water bill"},
    )
    assert other.status_code == 201
    board = client.get("/api/v1/search-requests")
    assert board.status_code == 200
    assert board.json()["items"][0]["id"] == req_id
    assert board.json()["items"][0]["votes"] == 3

    # 5. Non-admin cannot mark fulfilled (403); admin marks fulfilled linked to an API (200)
    assert (
        client.patch(
            f"/api/v1/search-requests/{req_id}",
            headers={"Authorization": f"Bearer {user1_tok}"},
            json={"status": "fulfilled"},
        ).status_code
        == 403
    )
    fulfilled = client.patch(
        f"/api/v1/search-requests/{req_id}",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"status": "fulfilled", "fulfilled_api_slug": "tunisia-open-data-ckan"},
    )
    assert fulfilled.status_code == 200
    assert fulfilled.json()["status"] == "fulfilled"
    assert fulfilled.json()["fulfilled_api_slug"] == "tunisia-open-data-ckan"
