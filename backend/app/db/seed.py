"""Idempotent seed data for real Tunisian APIs verified against official documentation."""

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.tables import ApiEntry, User
from app.services.auth_passport import build_auth_passport
from app.services.rest_doctor import (
    DALIL_SELF_CHECK_SLUG,
    build_dalil_self_check_report,
    build_not_analyzed_report,
)

logger = logging.getLogger(__name__)

SEED_SYSTEM_EMAIL = "catalog-curator@dalil.tn"

VERIFIED_TUNISIAN_APIS: tuple[dict, ...] = (
    {
        "name": "Tunisia National Open Data Portal (CKAN)",
        "slug": "tunisia-open-data-ckan",
        "description": (
            "Official national open data catalog of Tunisia (data.gov.tn) powered by CKAN v3. "
            "Allows developers to search public government datasets, filter by ministry or format "
            "(CSV, JSON, XML), and read Arabic and French metadata via package_list and package_search."
        ),
        "base_url": "https://catalog.data.gov.tn",
        "definition_url": "https://catalog.data.gov.tn/api/3/action/package_list",
        "definition_format": "other",
        "is_official": True,
        "logo_url": None,
        "category": "Government & Open Data",
        "platform": "web",
        "environment": "production",
        "tags": ["open data", "ckan", "government", "datasets", "tunisia"],
        "auth_method": "none",
        "auth_passport": {
            "method": "none",
            "notes": "Public read-only CKAN Action API; no API key required for package_list or package_search.",
            "warnings": [
                "Portal TLS intermediate certificate chain is incomplete and may require OS CA store AIA fetching.",
                "Main domain data.gov.tn redirects 302 to WordPress; live JSON CKAN API is hosted at catalog.data.gov.tn.",
                "No official machine-readable OpenAPI/Swagger document published.",
            ],
        },
        "status": "approved",
        "is_verified_source": True,
        "source_reference": (
            "Verified live HTTP 200 JSON CKAN v3 Action API at "
            "https://catalog.data.gov.tn/api/3/action/package_list "
            "(also /api/3/action/package_search). Main portal https://data.gov.tn/ redirects 302 to /fr/. "
            "Machine-readable OpenAPI spec unverified."
        ),
    },
    {
        "name": "Flouci Payment API",
        "slug": "flouci-payment-api",
        "description": (
            "Tunisian mobile wallet and card payment gateway licensed by the Central Bank of Tunisia. "
            "Supports initiating payments in millimes via POST /api/v2/generate_payment and verifying "
            "transaction status via GET /api/v2/verify_payment/{payment_id} with webhook callbacks."
        ),
        "base_url": "https://developers.flouci.com",
        "definition_url": "https://flouci.mintlify.site/introduction",
        "definition_format": "other",
        "is_official": True,
        "logo_url": None,
        "category": "Payments & FinTech",
        "platform": "web",
        "environment": "both",
        "tags": ["payments", "fintech", "wallet", "cards", "tnd"],
        "auth_method": "api_key",
        "auth_passport": {
            "method": "api_key",
            "header": "Authorization: Bearer <PUBLIC_KEY>:<PRIVATE_KEY>",
            "warnings": [
                "Keep PRIVATE_KEY strictly on your backend server; never expose it in frontend code.",
                "Always verify payment_id server-side before fulfilling orders.",
                "Public OpenAPI JSON file URL unverified; documented on Mintlify.",
            ],
        },
        "status": "approved",
        "is_verified_source": True,
        "source_reference": (
            "Verified official developer docs at https://flouci.mintlify.site/introduction "
            "(base URL https://developers.flouci.com). Public OpenAPI spec URL unverified."
        ),
    },
    {
        "name": "Konnect Payment Gateway API",
        "slug": "konnect-payment-api",
        "description": (
            "Central Bank-certified Tunisian payment gateway supporting bank cards, e-DINAR, and wallets "
            "with a dedicated sandbox environment. Exposes POST /api/v2/payments/init-payment and "
            "GET /api/v2/payments/:paymentId authenticated using the x-api-key header."
        ),
        "base_url": "https://api.sandbox.konnect.network",
        "definition_url": "https://docs.konnect.network/docs/en/overview/getting-started",
        "definition_format": "other",
        "is_official": True,
        "logo_url": None,
        "category": "Payments & FinTech",
        "platform": "web",
        "environment": "both",
        "tags": ["payments", "fintech", "e-dinar", "sandbox", "tnd"],
        "auth_method": "api_key",
        "auth_passport": {
            "method": "api_key",
            "header": "x-api-key: <API_KEY>",
            "warnings": [
                "Amounts in TND are passed in millimes (1 TND = 1000 millimes).",
                "Public OpenAPI JSON file URL unverified; documented at docs.konnect.network.",
            ],
        },
        "status": "approved",
        "is_verified_source": True,
        "source_reference": (
            "Verified official docs at https://docs.konnect.network/docs/en/overview/getting-started "
            "(HTTP 200; sandbox base https://api.sandbox.konnect.network/api/v2). OpenAPI spec unverified."
        ),
    },
    {
        "name": "Paymee Tunisia Payment API",
        "slug": "paymee-tunisia-payment-api",
        "description": (
            "Tunisian online payment aggregator built for SMEs and e-commerce stores supporting Tunisian "
            "bank cards and e-Dinar. Offers REST endpoints including POST /api/v2/payments/create with "
            "sandbox testing, iframe/redirect checkout, and QR-on-delivery flows."
        ),
        "base_url": "https://www.paymee.tn",
        "definition_url": "https://www.paymee.tn/",
        "definition_format": "other",
        "is_official": True,
        "logo_url": None,
        "category": "Payments & FinTech",
        "platform": "web",
        "environment": "both",
        "tags": ["payments", "fintech", "gateway", "sandbox", "tnd"],
        "auth_method": "api_key",
        "auth_passport": {
            "method": "api_key",
            "header": "Authorization: Token <API_KEY>",
            "warnings": [
                "Full sandbox/live API specification requires registering a Paymee merchant account.",
            ],
        },
        "status": "approved",
        "is_verified_source": True,
        "source_reference": (
            "Verified official website https://www.paymee.tn/ (HTTP 200). "
            "Machine-readable OpenAPI spec URL unverified (requires merchant login)."
        ),
    },
    {
        "name": "Tunisian Municipality & Postal Code API",
        "slug": "tunisian-municipality-api",
        "description": (
            "Community-maintained public REST JSON API returning Tunisia's 24 governorates, delegations, "
            "localities, and official postal codes. Ideal for delivery checkout forms, address autocomplete, "
            "and geographic validation across Tunisia without authentication."
        ),
        "base_url": "https://tn-municipality-api.vercel.app",
        "definition_url": "https://tn-municipality-api.vercel.app/api/municipalities",
        "definition_format": "other",
        "is_official": False,
        "logo_url": None,
        "category": "Transport & Maps",
        "platform": "all",
        "environment": "production",
        "tags": ["geography", "municipalities", "postal-codes", "delivery", "tunisia"],
        "auth_method": "none",
        "auth_passport": {
            "method": "none",
            "notes": "Open GET JSON endpoint with no API key required.",
            "warnings": [
                "Third-party community API (not an official government endpoint).",
                "No machine-readable OpenAPI spec published.",
            ],
        },
        "status": "approved",
        "is_verified_source": True,
        "source_reference": (
            "Verified live HTTP 200 JSON endpoint at "
            "https://tn-municipality-api.vercel.app/api/municipalities "
            "and official GitHub repository https://github.com/mn-youssef/tn-municipality-api. "
            "3rd-party community source; OpenAPI spec unverified."
        ),
        "github_repo": "mn-youssef/tn-municipality-api",
    },
    {
        "name": "BCT Reference Exchange Rate API (AllRatesToday)",
        "slug": "bct-exchange-rate-api",
        "description": (
            "Open-source OpenAPI 3.0.3 service and TypeScript SDK serving official daily Central Bank of Tunisia "
            "(BCT) reference exchange rates for ~20 currencies against TND, with published vs. derived "
            "flags and historical series back to 2004."
        ),
        "base_url": "https://allratestoday.com",
        "definition_url": "https://allratestoday.com/openapi.json",
        "definition_format": "openapi",
        "is_official": False,
        "logo_url": None,
        "category": "Payments & FinTech",
        "platform": "all",
        "environment": "production",
        "tags": ["currency", "exchange-rate", "bct", "tnd", "fintech", "openapi"],
        "auth_method": "none",
        "auth_passport": {
            "method": "none",
            "sample_endpoint": "https://allratestoday.com/api/open/central-bank/bct?source=USD&target=TND",
            "notes": "Public key-less endpoint available for single-pair queries; full table uses optional API key.",
            "warnings": [
                "Third-party open-source wrapper around official BCT published rates (not hosted by bct.gov.tn).",
                "Verified OpenAPI 3.0.3 specification published at https://allratestoday.com/openapi.json.",
            ],
        },
        "status": "approved",
        "is_verified_source": True,
        "source_reference": (
            "Verified OpenAPI 3.0.3 spec at https://allratestoday.com/openapi.json, live endpoint "
            "https://allratestoday.com/api/open/central-bank/bct?source=USD&target=TND, and "
            "GitHub repo https://github.com/AllRates-Today/bct-exchange-rate."
        ),
        "github_repo": "AllRates-Today/bct-exchange-rate",
    },
    {
        "name": "ClicToPay Payment Gateway (Unofficial OpenAPI Wrapper)",
        "slug": "clictopay-unofficial-api",
        "description": (
            "Community-maintained OpenAPI 3.0.3 specification documenting Tunisia's SMT ClicToPay "
            "interbank card payment gateway (register order, deposit pre-authorization, and order status checks). "
            "Marked as a 3rd-party community specification; REST Doctor surfaces legacy RPC action paths."
        ),
        "base_url": "https://ipay.clictopay.com",
        "definition_url": "https://raw.githubusercontent.com/McZen-Technologies/clictopay-api/main/spec.json",
        "definition_format": "openapi",
        "is_official": False,
        "logo_url": None,
        "category": "Payments & FinTech",
        "platform": "web",
        "environment": "both",
        "tags": ["payments", "fintech", "clictopay", "smt", "tnd", "openapi"],
        "auth_method": "api_key",
        "auth_passport": {
            "method": "api_key",
            "notes": "SMT ClicToPay authenticates merchant requests using issued API credentials over HTTPS.",
            "warnings": [
                "Unofficial community OpenAPI 3.0.3 documentation on GitHub (not hosted by SMT/ClicToPay).",
                "REST Doctor flags RPC-style action paths (/getOrderStatus.do) inherited from the legacy gateway.",
            ],
        },
        "status": "approved",
        "is_verified_source": True,
        "source_reference": (
            "Verified community OpenAPI 3.0.3 file at "
            "https://raw.githubusercontent.com/McZen-Technologies/clictopay-api/main/spec.json "
            "documenting https://ipay.clictopay.com (3rd-party repo, not official SMT docs)."
        ),
        "github_repo": "McZen-Technologies/clictopay-api",
    },
    {
        "name": "First Delivery Group Merchant API",
        "slug": "first-delivery-group-api",
        "description": (
            "Tunisian courier and last-mile parcel delivery integration for creating shipments, generating "
            "tracking barcodes and shipping labels (bordereaux), and syncing cash-on-delivery statuses. "
            "UNVERIFIED PUBLIC SPEC: endpoint paths require a merchant dashboard account."
        ),
        "base_url": "https://firstdeliverygroup.com",
        "definition_url": "https://firstdeliverygroup.com",
        "definition_format": "other",
        "is_official": True,
        "logo_url": None,
        "category": "Logistics & Delivery",
        "platform": "web",
        "environment": "production",
        "tags": ["delivery", "logistics", "cod", "shipping", "unverified-spec"],
        "auth_method": "api_key",
        "auth_passport": {
            "method": "api_key",
            "header": "Authorization: Bearer <MERCHANT_TOKEN>",
            "warnings": [
                "UNVERIFIED: Full Postman/API documentation requires a merchant account; homepage returned HTTP 403 to automated probes.",
            ],
        },
        "status": "approved",
        "is_verified_source": False,
        "source_reference": (
            "UNVERIFIED PUBLIC SPEC: Official website https://firstdeliverygroup.com offers merchant "
            "Bearer token API & Postman collection behind login (homepage returned HTTP 403)."
        ),
    },
    {
        "name": "Intigo Delivery Partner API",
        "slug": "intigo-delivery-api",
        "description": (
            "Tunisian on-demand and e-commerce parcel delivery platform supporting automated pickup/drop-off "
            "creation, Tunisian delegation mapping, and tracking IDs. UNVERIFIED PUBLIC SPEC: partner "
            "documentation and exact production endpoints require a registered partner account."
        ),
        "base_url": "https://intigo.net",
        "definition_url": "https://intigo.net",
        "definition_format": "other",
        "is_official": True,
        "logo_url": None,
        "category": "Logistics & Delivery",
        "platform": "web",
        "environment": "production",
        "tags": ["delivery", "last-mile", "cod", "tracking", "unverified-spec"],
        "auth_method": "api_key",
        "auth_passport": {
            "method": "api_key",
            "notes": "Partner integration passes apiKey; full schema requires partner onboarding.",
            "warnings": [
                "UNVERIFIED: Full API specification is gated behind a partner account at intigo.net.",
            ],
        },
        "status": "approved",
        "is_verified_source": False,
        "source_reference": (
            "UNVERIFIED PUBLIC SPEC: Official partner portal https://intigo.net requires account "
            "registration for full documentation (referenced path: /api/v1/externalapi/adddelivery)."
        ),
    },
    {
        "name": "INS Tunisia Statistical Portal",
        "slug": "ins-tunisia-statistics",
        "description": (
            "Official National Institute of Statistics (Institut National de la Statistique) portal "
            "publishing Tunisian macroeconomic indicators, consumer price indices, trade data, and "
            "demographics. UNVERIFIED REST ENDPOINTS: portal is verified online, query API requires portal lookup."
        ),
        "base_url": "https://www.ins.tn",
        "definition_url": "https://www.ins.tn",
        "definition_format": "other",
        "is_official": True,
        "logo_url": None,
        "category": "Government & Open Data",
        "platform": "web",
        "environment": "production",
        "tags": ["statistics", "macroeconomics", "demographics", "government", "unverified-spec"],
        "auth_method": "none",
        "auth_passport": {
            "method": "none",
            "warnings": [
                "UNVERIFIED REST SPEC: Official portal https://www.ins.tn is live (HTTP 200), but exact machine-readable OpenAPI/REST endpoint paths are not verified.",
            ],
        },
        "status": "approved",
        "is_verified_source": False,
        "source_reference": (
            "Portal verified HTTP 200 at https://www.ins.tn; exact machine-readable REST/OpenAPI "
            "endpoints are UNVERIFIED without interactive portal data query export."
        ),
    },
    {
        "name": "Dalil Catalog API (Self-Check)",
        "slug": DALIL_SELF_CHECK_SLUG,
        "description": (
            "Self-check listing of Dalil's own FastAPI OpenAPI 3.1 service (/openapi.json). "
            "Exposes Tunisian API catalog discovery, Proof checks, Auth Passports, REST Doctor "
            "static analysis, Goal-to-Stack recipes, and the Missing-API board."
        ),
        "base_url": "https://dalil-api.onrender.com",
        "definition_url": "https://dalil-api.onrender.com/openapi.json",
        "definition_format": "openapi",
        "is_official": True,
        "logo_url": None,
        "category": "Other",
        "platform": "all",
        "environment": "both",
        "tags": ["self-check", "openapi", "rest", "catalog", "mcp"],
        "auth_method": "none",
        "auth_passport": {
            "method": "none",
            "notes": (
                "Public catalog discovery and OpenAPI schema require no token; publishing, "
                "moderation, and owner actions use Bearer JWT (or Google/GitHub PKCE)."
            ),
            "warnings": [
                "Self-check entry representing Dalil's own REST API (not an external Tunisian third-party service).",
                "Write endpoints (publish, moderate, rate, delete) enforce Bearer JWT + RBAC.",
            ],
        },
        "status": "approved",
        "is_verified_source": True,
        "source_reference": (
            "SELF-CHECK (Dalil Catalog API): REST Doctor report analyzed directly from Dalil's "
            "own verified FastAPI OpenAPI schema (/openapi.json, https://dalil-api.onrender.com/openapi.json)."
        ),
    },
)


def seed_tunisian_apis(db: Session) -> int:
    """Idempotently insert verified/documented Tunisian APIs into the catalog.

    Returns the number of newly inserted API records.
    """
    curator = db.scalar(select(User).where(User.email == SEED_SYSTEM_EMAIL))
    if curator is None:
        curator = User(
            email=SEED_SYSTEM_EMAIL,
            password_hash=None,
            full_name="Dalil Catalog Curator",
            role="visitor",
            oauth_provider="local",
            preferred_lang="en",
            is_active=False,
        )
        db.add(curator)
        db.flush()
    else:
        curator.password_hash = None
        curator.role = "visitor"
        curator.is_active = False

    inserted = 0
    updated = False
    for item in VERIFIED_TUNISIAN_APIS:
        enriched_passport = build_auth_passport(
            auth_method=item["auth_method"],
            definition_url=item["definition_url"],
            base_url=item["base_url"],
            definition_format=item["definition_format"],
            existing=item.get("auth_passport"),
        )
        initial_doctor = (
            build_dalil_self_check_report(
                definition_url=item["definition_url"],
                base_url=item["base_url"],
            )
            if item["slug"] == DALIL_SELF_CHECK_SLUG
            else build_not_analyzed_report(
                "OpenAPI specification ready for static REST Doctor check (click Run REST Doctor)."
                if item["definition_format"] == "openapi"
                else "Not scored: no official machine-readable OpenAPI specification published/verified."
            )
        )
        existing = db.scalar(select(ApiEntry).where(ApiEntry.slug == item["slug"]))
        if existing is not None:
            if item["slug"] == DALIL_SELF_CHECK_SLUG and (
                not existing.rest_doctor_report
                or existing.rest_doctor_report.get("status") != "analyzed"
            ):
                existing.rest_doctor_report = initial_doctor
                updated = True
            if item["slug"] == "bct-exchange-rate-api" and existing.definition_format != "openapi":
                existing.definition_url = item["definition_url"]
                existing.definition_format = item["definition_format"]
                existing.tags = item["tags"]
                existing.source_reference = item["source_reference"]
                existing.auth_passport = enriched_passport
                existing.rest_doctor_report = initial_doctor
                updated = True
            if item.get("github_repo") and not existing.github_repo:
                existing.github_repo = item["github_repo"]
                updated = True
            if existing.slug == "tunisia-open-data-ckan" and existing.definition_url != item["definition_url"]:
                existing.base_url = item["base_url"]
                existing.definition_url = item["definition_url"]
                existing.source_reference = item["source_reference"]
                existing.auth_passport = enriched_passport
                updated = True
            rebuilt_passport = build_auth_passport(
                auth_method=existing.auth_method,
                definition_url=existing.definition_url,
                base_url=existing.base_url,
                definition_format=existing.definition_format,
                existing=existing.auth_passport or item.get("auth_passport"),
            )
            if existing.auth_passport != rebuilt_passport:
                existing.auth_passport = rebuilt_passport
                updated = True
            if not existing.rest_doctor_report:
                existing.rest_doctor_report = initial_doctor
                updated = True
            continue
        payload_item = {
            **item,
            "auth_passport": enriched_passport,
            "rest_doctor_report": initial_doctor,
        }
        entry = ApiEntry(owner_id=curator.id, **payload_item)
        db.add(entry)
        inserted += 1

    if inserted or updated:
        db.commit()
    else:
        db.commit()
    logger.info("Seeded %d Tunisian API entries (idempotent).", inserted)
    return inserted


if __name__ == "__main__":
    with SessionLocal() as session:
        count = seed_tunisian_apis(session)
        print(f"Seeded {count} new Tunisian API(s).")
