"""Tests for Step 5: catalog listing, search, filters, sorting, pagination, ratings, and Tunisian seed data."""

import math

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.bootstrap import ensure_admin_from_env
from app.core.config import Settings
from app.core.security import verify_password
from app.db.seed import SEED_SYSTEM_EMAIL, VERIFIED_TUNISIAN_APIS, seed_tunisian_apis
from app.models.tables import ApiEntry, User


def _register_and_token(client: TestClient, email: str) -> str:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongUserPass123", "full_name": "Tester"},
    )
    assert resp.status_code == 201
    return resp.json()["access_token"]


def test_seed_tunisian_apis_is_idempotent_and_marks_unverified(
    client: TestClient, db_session: Session
) -> None:
    """Seeding inserts 9 real Tunisian APIs, no invented ratings, and unprivileged inactive curator."""
    first = seed_tunisian_apis(db_session)
    assert first == len(VERIFIED_TUNISIAN_APIS)

    # Running seed a second time must insert 0 duplicates
    second = seed_tunisian_apis(db_session)
    assert second == 0

    curator = db_session.scalar(select(User).where(User.email == SEED_SYSTEM_EMAIL))
    assert curator is not None
    assert curator.role != "admin"
    assert curator.role == "visitor"
    assert curator.is_active is False
    assert curator.password_hash is None
    assert verify_password("Curator-Not-For-Direct-Login-99!", curator.password_hash) is False

    curator_login = client.post(
        "/api/v1/auth/login",
        json={"email": SEED_SYSTEM_EMAIL, "password": "Curator-Not-For-Direct-Login-99!"},
    )
    assert curator_login.status_code == 401

    all_apis = db_session.scalars(select(ApiEntry)).all()
    assert len(all_apis) == len(VERIFIED_TUNISIAN_APIS)
    ckan = next(a for a in all_apis if a.slug == "tunisia-open-data-ckan")
    assert ckan.definition_url == "https://catalog.data.gov.tn/api/3/action/package_list"
    for api in all_apis:
        assert api.avg_rating is None
        assert api.source_reference is not None and "http" in api.source_reference
        if not api.is_verified_source:
            assert "UNVERIFIED" in api.source_reference


def test_catalog_list_search_filters_sorting_pagination_and_links(
    client: TestClient, db_session: Session
) -> None:
    """GET /api/v1/apis supports q, category/platform/environment/tags filters, sort, pagination, and _links."""
    seed_tunisian_apis(db_session)

    # Default listing returns approved APIs with pagination and _links
    resp = client.get("/api/v1/apis?page=1&page_size=3")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == len(VERIFIED_TUNISIAN_APIS)
    assert len(data["items"]) == 3
    assert data["total_pages"] == math.ceil(len(VERIFIED_TUNISIAN_APIS) / 3)
    assert data["_links"]["next"] is not None
    assert data["_links"]["prev"] is None
    assert data["items"][0]["avg_rating"] is None
    assert data["items"][0]["rating_count"] == 0
    assert data["items"][0]["check_count"] == 0
    assert data["items"][0]["latest_result_kind"] is None
    assert data["items"][0]["time_window"] is None

    # Filter by category
    fintech = client.get("/api/v1/apis", params={"category": "Payments & FinTech"})
    assert fintech.status_code == 200
    expected_fintech = sum(
        1 for entry in VERIFIED_TUNISIAN_APIS if entry["category"] == "Payments & FinTech"
    )
    assert fintech.json()["total"] == expected_fintech

    # Filter by tag (both ?tag= and ?tags= supported)
    edinar = client.get("/api/v1/apis", params={"tag": "e-dinar"})
    assert edinar.status_code == 200
    assert edinar.json()["total"] == 1
    assert edinar.json()["items"][0]["slug"] == "konnect-payment-api"

    # Search by keyword q (matches description & tags)
    delivery = client.get("/api/v1/apis", params={"q": "delivery"})
    assert delivery.status_code == 200
    slugs = {item["slug"] for item in delivery.json()["items"]}
    assert "first-delivery-group-api" in slugs
    assert "intigo-delivery-api" in slugs
    assert "tunisian-municipality-api" in slugs

    # Sort by name and rating
    by_name = client.get("/api/v1/apis", params={"sort": "name", "page_size": 20})
    names = [item["name"] for item in by_name.json()["items"]]
    assert names == sorted(names, key=str.lower)

    by_rating = client.get("/api/v1/apis", params={"sort": "rating", "page_size": 20})
    ratings = [item["avg_rating"] for item in by_rating.json()["items"]]
    non_null_ratings = [r for r in ratings if r is not None]
    assert non_null_ratings == sorted(non_null_ratings, reverse=True)
    # Null (unrated) values always sort last
    first_null = next((i for i, r in enumerate(ratings) if r is None), len(ratings))
    assert all(r is None for r in ratings[first_null:])

    # /meta/filters includes unique tags from approved APIs
    meta = client.get("/api/v1/meta/filters")
    assert meta.status_code == 200
    assert "tags" in meta.json()
    assert "e-dinar" in meta.json()["tags"]
    assert "ckan" in meta.json()["tags"]

    # Invalid sort fails cleanly with 422 JSON error
    bad_sort = client.get("/api/v1/apis", params={"sort": "invalid_field"})
    assert bad_sort.status_code == 422
    assert bad_sort.json()["error"]["code"] == "validation_error"


def test_non_admin_cannot_list_pending_apis_but_admin_can(
    client: TestClient, db_session: Session, monkeypatch
) -> None:
    """Only admin can list pending APIs via ?status=pending."""
    import ipaddress

    monkeypatch.setattr(
        "app.core.ssrf.default_resolve_host_ips",
        lambda _h, _p=443: [ipaddress.ip_address("93.184.216.34")],
    )
    ensure_admin_from_env(
        db_session,
        Settings(
            DATABASE_URL="sqlite:///:memory:",
            ADMIN_EMAIL="admin@dalil.tn",
            ADMIN_PASSWORD="AdminSuperSecurePassword2027",
        ),
    )
    prov_token = _register_and_token(client, "prov@dalil.tn")
    admin_token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@dalil.tn", "password": "AdminSuperSecurePassword2027"},
    ).json()["access_token"]

    client.post(
        "/api/v1/apis",
        headers={"Authorization": f"Bearer {prov_token}"},
        json={
            "name": "Pending Tunisian API",
            "definition_url": "https://pending.example.tn/openapi.json",
            "definition_format": "openapi",
            "is_official": True,
            "category": "Other",
            "tags": ["pending"],
            "description": "A" * 155,
        },
    )

    assert client.get("/api/v1/apis?status=pending").status_code == 403
    assert (
        client.get(
            "/api/v1/apis?status=pending", headers={"Authorization": f"Bearer {prov_token}"}
        ).status_code
        == 403
    )
    admin_pending = client.get(
        "/api/v1/apis?status=pending", headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert admin_pending.status_code == 200
    assert admin_pending.json()["total"] == 1


def test_one_rating_per_user_per_api_and_blocks_self_rating(
    client: TestClient, db_session: Session, monkeypatch
) -> None:
    """Each provider can rate an approved API once; owners cannot rate their own API."""
    import ipaddress

    monkeypatch.setattr(
        "app.core.ssrf.default_resolve_host_ips",
        lambda _h, _p=443: [ipaddress.ip_address("93.184.216.34")],
    )
    seed_tunisian_apis(db_session)
    slug = "tunisian-municipality-api"

    # Unauthenticated visitor cannot rate
    assert client.post(f"/api/v1/apis/{slug}/ratings", json={"score": 5}).status_code == 401

    user1 = _register_and_token(client, "rater1@dalil.tn")
    user2 = _register_and_token(client, "rater2@dalil.tn")

    # Owner cannot rate their own approved API
    ensure_admin_from_env(
        db_session,
        Settings(
            DATABASE_URL="sqlite:///:memory:",
            ADMIN_EMAIL="mod@dalil.tn",
            ADMIN_PASSWORD="ModeratorSecurePassword2027",
        ),
    )
    admin_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "mod@dalil.tn", "password": "ModeratorSecurePassword2027"},
    ).json()["access_token"]
    own_pub = client.post(
        "/api/v1/apis",
        headers={"Authorization": f"Bearer {user1}"},
        json={
            "name": "User1 Own API",
            "definition_url": "https://own.example.tn/spec",
            "definition_format": "openapi",
            "is_official": True,
            "category": "Other",
            "tags": ["own"],
            "description": "B" * 160,
        },
    )
    own_slug = own_pub.json()["slug"]
    client.patch(
        f"/api/v1/apis/{own_slug}/moderation",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"status": "approved"},
    )
    self_rate = client.post(
        f"/api/v1/apis/{own_slug}/ratings",
        headers={"Authorization": f"Bearer {user1}"},
        json={"score": 5},
    )
    assert self_rate.status_code == 403
    assert self_rate.json()["error"]["code"] == "cannot_rate_own_api"

    # Invalid score rejected
    bad_score = client.post(
        f"/api/v1/apis/{slug}/ratings",
        headers={"Authorization": f"Bearer {user1}"},
        json={"score": 6},
    )
    assert bad_score.status_code == 422

    # Before any ratings, list/detail/ratings must show avg_rating=None and rating_count=0
    before_detail = client.get(f"/api/v1/apis/{slug}").json()
    assert before_detail["avg_rating"] is None
    assert before_detail["rating_count"] == 0
    before_ratings = client.get(f"/api/v1/apis/{slug}/ratings").json()
    assert before_ratings["avg_rating"] is None
    assert before_ratings["rating_count"] == 0

    # First rating succeeds
    r1 = client.post(
        f"/api/v1/apis/{slug}/ratings",
        headers={"Authorization": f"Bearer {user1}"},
        json={"score": 5, "comment": "Very useful for delivery address forms."},
    )
    assert r1.status_code == 201
    assert r1.json()["score"] == 5

    # Second rating by same user on same API -> 409 Conflict
    dup = client.post(
        f"/api/v1/apis/{slug}/ratings",
        headers={"Authorization": f"Bearer {user1}"},
        json={"score": 1},
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "rating_already_exists"

    # Different user can rate, and avg_rating + rating_count update accurately ((5 + 3) / 2 = 4.0)
    r2 = client.post(
        f"/api/v1/apis/{slug}/ratings",
        headers={"Authorization": f"Bearer {user2}"},
        json={"score": 3},
    )
    assert r2.status_code == 201

    ratings_list = client.get(f"/api/v1/apis/{slug}/ratings")
    assert ratings_list.status_code == 200
    assert ratings_list.json()["total"] == 2
    assert ratings_list.json()["rating_count"] == 2
    assert ratings_list.json()["avg_rating"] == 4.0

    detail_after = client.get(f"/api/v1/apis/{slug}").json()
    assert detail_after["avg_rating"] == 4.0
    assert detail_after["rating_count"] == 2

    # Rated API sorts ahead of unrated (null) APIs
    sorted_by_rating = client.get("/api/v1/apis", params={"sort": "rating", "page_size": 20}).json()
    assert sorted_by_rating["items"][0]["slug"] == slug
    assert sorted_by_rating["items"][0]["avg_rating"] == 4.0
    assert sorted_by_rating["items"][0]["rating_count"] == 2
    assert sorted_by_rating["items"][1]["avg_rating"] is None
    assert sorted_by_rating["items"][1]["rating_count"] == 0


def test_my_submissions_filter_and_owner_delete(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Signed-in users can list their own pending/approved/rejected APIs via mine=true and delete them."""
    import ipaddress

    monkeypatch.setattr(
        "app.core.ssrf.default_resolve_host_ips",
        lambda _host, _port=443: [ipaddress.ip_address("93.184.216.34")],
    )

    assert client.get("/api/v1/apis", params={"mine": "true"}).status_code == 401

    owner = _register_and_token(client, "mine-owner@dalil.tn")
    other = _register_and_token(client, "mine-other@dalil.tn")

    pub = client.post(
        "/api/v1/apis",
        headers={"Authorization": f"Bearer {owner}"},
        json={
            "name": "Owner Submission API",
            "definition_url": "https://api.example.tn/openapi.json",
            "definition_format": "openapi",
            "is_official": True,
            "category": "Payments & FinTech",
            "tags": ["owner-test"],
            "description": "O" * 160,
        },
    )
    assert pub.status_code == 201
    slug = pub.json()["slug"]

    mine_res = client.get(
        "/api/v1/apis",
        params={"mine": "true"},
        headers={"Authorization": f"Bearer {owner}"},
    )
    assert mine_res.status_code == 200
    assert mine_res.json()["total"] == 1
    assert mine_res.json()["items"][0]["slug"] == slug
    assert mine_res.json()["items"][0]["status"] == "pending"

    other_mine = client.get(
        "/api/v1/apis",
        params={"mine": "true"},
        headers={"Authorization": f"Bearer {other}"},
    )
    assert other_mine.status_code == 200
    assert other_mine.json()["total"] == 0

    assert (
        client.delete(
            f"/api/v1/apis/{slug}",
            headers={"Authorization": f"Bearer {other}"},
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"/api/v1/apis/{slug}",
            headers={"Authorization": f"Bearer {owner}"},
        ).status_code
        == 204
    )
    assert (
        client.get(
            f"/api/v1/apis/{slug}",
            headers={"Authorization": f"Bearer {owner}"},
        ).status_code
        == 404
    )


def test_format_verified_filters_and_rating_update_delete(
    client: TestClient, db_session: Session
) -> None:
    """GET /apis filters by definition_format/verified_only/auth_method, and users can edit/delete own rating."""
    seed_tunisian_apis(db_session)

    openapi_only = client.get("/api/v1/apis", params={"definition_format": "openapi", "page_size": 20})
    assert openapi_only.status_code == 200
    assert openapi_only.json()["total"] >= 3
    assert all(item["definition_format"] == "openapi" for item in openapi_only.json()["items"])

    verified_only = client.get("/api/v1/apis", params={"verified_only": "true", "page_size": 20})
    assert verified_only.status_code == 200
    assert all(item["is_verified_source"] is True for item in verified_only.json()["items"])

    no_auth_official = client.get(
        "/api/v1/apis",
        params={"auth_method": "none", "is_official": "true", "page_size": 20},
    )
    assert no_auth_official.status_code == 200
    assert all(
        item["auth_method"] == "none" and item["is_official"] is True
        for item in no_auth_official.json()["items"]
    )

    reviewer = _register_and_token(client, "reviewer-edit@dalil.tn")
    created = client.post(
        "/api/v1/apis/tunisia-open-data-ckan/ratings",
        headers={"Authorization": f"Bearer {reviewer}"},
        json={"score": 3, "comment": "Initial score"},
    )
    assert created.status_code == 201

    updated = client.patch(
        "/api/v1/apis/tunisia-open-data-ckan/ratings/me",
        headers={"Authorization": f"Bearer {reviewer}"},
        json={"score": 5, "comment": "Fast after retry"},
    )
    assert updated.status_code == 200
    assert updated.json()["score"] == 5
    assert updated.json()["comment"] == "Fast after retry"

    listed = client.get(
        "/api/v1/apis/tunisia-open-data-ckan/ratings",
        headers={"Authorization": f"Bearer {reviewer}"},
    )
    assert listed.status_code == 200
    assert listed.json()["avg_rating"] == 5.0
    assert listed.json()["my_rating"]["score"] == 5

    deleted = client.delete(
        "/api/v1/apis/tunisia-open-data-ckan/ratings/me",
        headers={"Authorization": f"Bearer {reviewer}"},
    )
    assert deleted.status_code == 204

    after_delete = client.get("/api/v1/apis/tunisia-open-data-ckan/ratings")
    assert after_delete.status_code == 200
    assert after_delete.json()["rating_count"] == 0
    assert after_delete.json()["avg_rating"] is None
    assert after_delete.json()["my_rating"] is None


def test_sort_by_rest_doctor_and_verified_first_default_order(
    client: TestClient, db_session: Session
) -> None:
    """Default newest ordering puts verified sources first, and sort=rest_doctor orders highest scores first."""
    seed_tunisian_apis(db_session)

    # Inject a lower scored analyzed entry so sort=rest_doctor places dalil-catalog-api (100) ahead of it
    bct = db_session.scalar(select(ApiEntry).where(ApiEntry.slug == "bct-exchange-rate-api"))
    assert bct is not None
    bct.rest_doctor_report = {"status": "analyzed", "score": 70, "max_score": 100}
    db_session.commit()

    by_doc = client.get("/api/v1/apis", params={"sort": "rest_doctor", "page_size": 20})
    assert by_doc.status_code == 200
    items = by_doc.json()["items"]
    assert items[0]["slug"] == "dalil-catalog-api"
    bct_idx = next(i for i, item in enumerate(items) if item["slug"] == "bct-exchange-rate-api")
    unscored_idx = next(
        i
        for i, item in enumerate(items)
        if item["rest_doctor_report"].get("score") is None
    )
    assert bct_idx < unscored_idx

    default_list = client.get("/api/v1/apis", params={"page_size": 20}).json()["items"]
    first_unverified = next(
        (i for i, item in enumerate(default_list) if not item["is_verified_source"]),
        len(default_list),
    )
    assert all(item["is_verified_source"] for item in default_list[:first_unverified])
