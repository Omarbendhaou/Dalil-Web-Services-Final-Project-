"""Enriched Auth Passport generator aligned with IT325 Chapter 3 & RFC 6749/9700."""

from __future__ import annotations

from urllib.parse import urlparse

_METHOD_DEFAULTS: dict[str, dict] = {
    "none": {
        "header": None,
        "notes": "Public endpoint; no authentication credentials required.",
        "warnings": [
            "Use HTTPS only even for unauthenticated endpoints to preserve transport integrity.",
            "Expect IP-based rate limiting on public endpoints; cache responses where appropriate.",
        ],
    },
    "api_key": {
        "header": "x-api-key: <API_KEY>",
        "notes": "Send your API key in the request header from your backend server.",
        "warnings": [
            "Never expose API keys in browser JavaScript, mobile binaries, or URL query strings.",
            "Rotate keys periodically and store them in environment variables, not Git.",
        ],
    },
    "basic": {
        "header": "Authorization: Basic <BASE64_USERNAME_PASSWORD>",
        "notes": "HTTP Basic authentication encodes credentials as base64(username:password).",
        "warnings": [
            "Base64 is encoding, NOT encryption — strictly require HTTPS (RFC 7617).",
            "Prefer scoped API tokens or OAuth 2.0 over long-lived Basic passwords where supported.",
        ],
    },
    "hmac": {
        "header": "X-Signature: <HMAC_SHA256_SIGNATURE>",
        "notes": "Sign request payloads with HMAC-SHA256 and include a fresh timestamp header.",
        "warnings": [
            "Verify HMAC signatures using constant-time comparison (hmac.compare_digest) to prevent timing attacks.",
            "Include a timestamp and reject stale requests to defend against replay attacks.",
        ],
    },
    "oauth2": {
        "header": "Authorization: Bearer <ACCESS_TOKEN>",
        "notes": "Obtain short-lived Bearer access tokens via OAuth 2.0 Authorization Code + PKCE.",
        "warnings": [
            "Use Authorization Code + PKCE (S256) with state & nonce; never use Implicit or Password grants (RFC 6749, RFC 9700).",
            "Validate issuer, audience, and expiry on tokens, and transmit Bearer tokens over HTTPS only.",
        ],
    },
}


def _sample_code(method: str, target_url: str, header: str | None) -> dict[str, str]:
    if header and ":" in header:
        hdr_name, hdr_val = [p.strip() for p in header.split(":", 1)]
        curl = (
            f'curl -sS -X GET "{target_url}" \\\n'
            f'  -H "Accept: application/json" \\\n'
            f'  -H "{hdr_name}: {hdr_val}"'
        )
        py = (
            "import httpx\n\n"
            f'headers = {{"Accept": "application/json", "{hdr_name}": "{hdr_val}"}}\n'
            f'resp = httpx.get("{target_url}", headers=headers, timeout=10.0)\n'
            "resp.raise_for_status()\n"
            "print(resp.json())"
        )
    elif method == "hmac":
        curl = (
            f'curl -sS -X GET "{target_url}" \\\n'
            '  -H "Accept: application/json" \\\n'
            '  -H "X-Timestamp: <UNIX_TIMESTAMP>" \\\n'
            '  -H "X-Signature: <HMAC_SHA256_HEX>"'
        )
        py = (
            "import hashlib, hmac, time, httpx\n\n"
            'ts = str(int(time.time()))\n'
            'sig = hmac.new(b"YOUR_SECRET", ts.encode(), hashlib.sha256).hexdigest()\n'
            f'resp = httpx.get("{target_url}", headers={{"X-Timestamp": ts, "X-Signature": sig}}, timeout=10.0)\n'
            "resp.raise_for_status()"
        )
    else:
        curl = (
            f'curl -sS -X GET "{target_url}" \\\n'
            '  -H "Accept: application/json"'
        )
        py = (
            "import httpx\n\n"
            f'resp = httpx.get("{target_url}", headers={{"Accept": "application/json"}}, timeout=10.0)\n'
            "resp.raise_for_status()\n"
            "print(resp.json())"
        )
    return {"curl": curl, "python": py}


def resolve_snippet_target_url(
    *,
    definition_url: str,
    base_url: str,
    definition_format: str = "other",
    auth_passport: dict | None = None,
) -> str:
    """Choose the best API endpoint URL for runnable starter snippets.

    Avoids directing developer auth headers to HTML documentation portals
    (e.g., docs.konnect.network or flouci.mintlify.site) when base_url is the API host.
    """
    sample_ep = (
        str(auth_passport.get("sample_endpoint") or "").strip()
        if isinstance(auth_passport, dict)
        else ""
    )
    if sample_ep.startswith("https://"):
        return sample_ep

    def_clean = (definition_url or "").strip()
    base_clean = (base_url or "").strip()
    if not def_clean:
        return base_clean
    if not base_clean:
        return def_clean

    def_parsed = urlparse(def_clean)
    base_parsed = urlparse(base_clean)
    same_host = def_parsed.netloc.lower() == base_parsed.netloc.lower()
    if definition_format == "openapi" or (same_host and def_parsed.path not in ("", "/")):
        return def_clean
    return base_clean


def build_auth_passport(
    *,
    auth_method: str,
    definition_url: str,
    base_url: str,
    definition_format: str = "other",
    existing: dict | None = None,
) -> dict:
    """Build or enrich an Auth Passport dict preserving custom header/warnings."""
    defaults = _METHOD_DEFAULTS.get(auth_method, _METHOD_DEFAULTS["none"])
    current = dict(existing or {})

    header = current.get("header") if "header" in current else defaults["header"]
    notes = str(current.get("notes") or defaults["notes"])

    raw_warnings = list(current.get("warnings") or [])
    merged_warnings: list[str] = []
    for item in [*raw_warnings, *defaults["warnings"]]:
        text = str(item).strip()
        if text and text not in merged_warnings:
            merged_warnings.append(text)

    target_url = resolve_snippet_target_url(
        definition_url=definition_url,
        base_url=base_url,
        definition_format=definition_format,
        auth_passport=current,
    )
    passport = {
        "method": auth_method,
        "header": header,
        "notes": notes,
        "sample_code": _sample_code(auth_method, target_url, header),
        "warnings": merged_warnings,
    }
    if current.get("sample_endpoint"):
        passport["sample_endpoint"] = str(current["sample_endpoint"])
    return passport
