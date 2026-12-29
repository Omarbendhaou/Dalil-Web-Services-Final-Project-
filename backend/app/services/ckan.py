"""Live Tunisian Open Data (data.gov.tn CKAN v3) search client using SSRF guard."""

from urllib.parse import urlencode

import httpx

from app.core.errors import AppError
from app.core.ssrf import ResolverFn, is_public_ip, safe_fetch_public_https

CKAN_SEARCH_URL = "https://catalog.data.gov.tn/api/3/action/package_search"


def _clean_resource_url(raw_url: str | None) -> str | None:
    if not raw_url:
        return None
    cleaned = raw_url.strip()
    if cleaned.startswith(("https://", "http://")):
        return cleaned
    return None


async def search_data_gov_tn_datasets(
    query: str,
    *,
    rows: int = 8,
    timeout: float = 10.0,
    resolver: ResolverFn | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict:
    """Search Tunisia's CKAN catalog (catalog.data.gov.tn) safely via GET."""
    cleaned_query = query.strip()
    bounded_rows = max(1, min(rows, 20))
    params = urlencode({"q": cleaned_query, "rows": bounded_rows})
    target_url = f"{CKAN_SEARCH_URL}?{params}"

    try:
        response = await safe_fetch_public_https(
            target_url,
            method="GET",
            timeout=timeout,
            max_bytes=1_048_576,
            headers={
                "Accept": "application/json",
                "User-Agent": "Dalil-Catalog/0.1",
            },
            resolver=resolver,
            transport=transport,
        )
    except httpx.TimeoutException as exc:
        raise AppError(
            status_code=504,
            code="data_gov_tn_timeout",
            message="data.gov.tn CKAN search timed out. Please retry shortly.",
        ) from exc
    except AppError:
        raise
    except httpx.RequestError as exc:
        raise AppError(
            status_code=502,
            code="data_gov_tn_unavailable",
            message=(
                f"Could not complete HTTPS request to catalog.data.gov.tn ({type(exc).__name__}). "
                "The portal serves an incomplete TLS intermediate certificate chain on some clients."
            ),
            details={"reason": str(exc)[:200]},
        ) from exc

    if response.status_code != 200:
        raise AppError(
            status_code=502,
            code="data_gov_tn_http_error",
            message=f"catalog.data.gov.tn returned HTTP {response.status_code}.",
        )

    try:
        payload = response.json()
    except ValueError as exc:
        raise AppError(
            status_code=502,
            code="data_gov_tn_invalid_json",
            message="catalog.data.gov.tn returned an invalid JSON payload.",
        ) from exc

    if not isinstance(payload, dict) or not payload.get("success"):
        raise AppError(
            status_code=502,
            code="data_gov_tn_error",
            message="catalog.data.gov.tn CKAN API reported an unsuccessful query.",
        )

    result = payload.get("result") or {}
    packages = result.get("results") or []
    items: list[dict] = []
    for pkg in packages:
        if not isinstance(pkg, dict):
            continue
        slug_name = str(pkg.get("name") or pkg.get("id") or "").strip()
        org = pkg.get("organization") if isinstance(pkg.get("organization"), dict) else {}
        raw_tags = pkg.get("tags") or []
        tag_names = [
            str(t.get("display_name") or t.get("name") or "").strip()
            for t in raw_tags
            if isinstance(t, dict)
        ]
        raw_resources = pkg.get("resources") or []
        resources = [
            {
                "name": str(r.get("name") or "Resource")[:120],
                "format": str(r.get("format") or "").upper() or "FILE",
                "url": _clean_resource_url(r.get("url")),
            }
            for r in raw_resources[:6]
            if isinstance(r, dict)
        ]
        notes = str(pkg.get("notes") or "").strip()
        if len(notes) > 280:
            notes = f"{notes[:277]}..."

        items.append(
            {
                "id": str(pkg.get("id") or slug_name),
                "name": slug_name,
                "title": str(pkg.get("title") or slug_name or "Untitled dataset"),
                "notes": notes or None,
                "organization": str(org.get("title") or org.get("name") or "").strip() or None,
                "tags": [t for t in tag_names if t][:8],
                "resources": resources,
                "portal_url": f"https://catalog.data.gov.tn/dataset/{slug_name}" if slug_name else "https://catalog.data.gov.tn",
            }
        )

    # Touch unused public IP check reference cleanly if imported elsewhere
    _ = is_public_ip

    return {
        "query": cleaned_query,
        "count": int(result.get("count") or len(items)),
        "source": "https://catalog.data.gov.tn/api/3/action/package_search",
        "items": items,
    }
