"""Static OpenAPI REST Doctor analyzer based on IT325 REST course principles."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import re
from urllib.parse import urlparse

import httpx
from sqlalchemy.orm import Session
import yaml

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.ssrf import ResolverFn, safe_fetch_public_https
from app.models.tables import ApiEntry

_HTTP_METHODS = ("get", "post", "put", "patch", "delete", "options", "head")
_ACTION_VERBS = {
    "get",
    "fetch",
    "retrieve",
    "list",
    "read",
    "create",
    "add",
    "insert",
    "update",
    "edit",
    "modify",
    "delete",
    "remove",
    "submit",
    "process",
    "execute",
    "do",
    "make",
}
_MUTATING_GET_HINTS = {
    "create",
    "add",
    "insert",
    "update",
    "edit",
    "delete",
    "remove",
    "destroy",
    "cancel",
    "approve",
    "reject",
    "pay",
    "charge",
    "transfer",
    "submit",
    "reset",
}


def build_not_analyzed_report(reason: str, *, status: str = "not_analyzed") -> dict:
    """Return an honest non-scored REST Doctor payload when no OpenAPI spec can be parsed."""
    return {
        "status": status,
        "spec_version": None,
        "endpoint_count": 0,
        "score": None,
        "max_score": 100,
        "summary": reason,
        "reasons": [reason],
        "checks": [],
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }


def _split_identifier_tokens(raw: str) -> list[str]:
    # Split camelCase/PascalCase, snake_case, and kebab-case into lowercase words
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", raw)
    return [tok.lower() for tok in re.findall(r"[A-Za-z0-9]+", spaced) if tok]


def _extract_server_urls(spec: dict) -> list[str]:
    urls: list[str] = []
    servers = spec.get("servers")
    if isinstance(servers, list):
        for srv in servers:
            if isinstance(srv, dict) and isinstance(srv.get("url"), str):
                urls.append(srv["url"].strip())
    schemes = spec.get("schemes")
    if isinstance(schemes, list) and not urls:
        host = str(spec.get("host") or "example.com").strip()
        for scheme in schemes:
            if isinstance(scheme, str):
                urls.append(f"{scheme.strip()}://{host}")
    return urls


def analyze_openapi_spec(
    spec: dict,
    *,
    definition_url: str,
    base_url: str,
) -> dict:
    """Run 5 static explainable IT325 REST checks on a parsed OpenAPI/Swagger dict.

    Never invokes live API endpoints. Every check returns its exact points and reason.
    """
    is_openapi = isinstance(spec.get("openapi"), str) or isinstance(spec.get("swagger"), str)
    paths = spec.get("paths")
    if not is_openapi or not isinstance(paths, dict):
        return build_not_analyzed_report(
            "Fetched document is not a valid OpenAPI 3.x or Swagger 2.0 specification.",
            status="not_analyzed",
        )

    spec_version = str(spec.get("openapi") or spec.get("swagger"))

    # 1. HTTPS Check (20 pts)
    candidate_urls = [definition_url, base_url, *_extract_server_urls(spec)]
    insecure_urls = [
        u
        for u in candidate_urls
        if u and "://" in u and urlparse(u).scheme.lower() != "https"
    ]
    if not insecure_urls:
        https_check = {
            "id": "https_only",
            "label": "HTTPS Transport Security",
            "status": "pass",
            "points": 20,
            "max_points": 20,
            "reason": "All declared base, definition, and server URLs use https://.",
        }
    else:
        https_check = {
            "id": "https_only",
            "label": "HTTPS Transport Security",
            "status": "fail",
            "points": 0,
            "max_points": 20,
            "reason": f"Non-HTTPS URL(s) found: {', '.join(insecure_urls[:3])}.",
        }

    # Collect path operations
    operations: list[tuple[str, str, dict]] = []
    for path_str, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue
        for method in _HTTP_METHODS:
            op = path_item.get(method)
            if isinstance(op, dict):
                operations.append((str(path_str), method, op))

    op_count = len(operations)

    # 2. Status Codes Check (20 pts)
    ops_with_2xx = 0
    ops_with_error = 0
    for _p, _m, op in operations:
        responses = op.get("responses")
        if not isinstance(responses, dict):
            continue
        codes = [str(k) for k in responses.keys()]
        if any(c.startswith("2") or c == "304" for c in codes):
            ops_with_2xx += 1
        if any(c.startswith(("4", "5")) or c == "default" for c in codes):
            ops_with_error += 1

    if op_count == 0:
        status_check = {
            "id": "status_codes",
            "label": "Explicit HTTP Status Codes",
            "status": "fail",
            "points": 0,
            "max_points": 20,
            "reason": "No HTTP operations found under paths to verify status codes.",
        }
    elif ops_with_2xx == op_count and ops_with_error >= max(1, op_count // 2):
        status_check = {
            "id": "status_codes",
            "label": "Explicit HTTP Status Codes",
            "status": "pass",
            "points": 20,
            "max_points": 20,
            "reason": f"All {op_count} operation(s) define 2xx/304 responses and {ops_with_error}/{op_count} define 4xx/5xx error codes.",
        }
    elif ops_with_2xx > 0:
        status_check = {
            "id": "status_codes",
            "label": "Explicit HTTP Status Codes",
            "status": "warn",
            "points": 10,
            "max_points": 20,
            "reason": f"{ops_with_2xx}/{op_count} operation(s) declare 2xx responses, but only {ops_with_error}/{op_count} document 4xx/5xx error responses.",
        }
    else:
        status_check = {
            "id": "status_codes",
            "label": "Explicit HTTP Status Codes",
            "status": "fail",
            "points": 0,
            "max_points": 20,
            "reason": "Operations are missing standard 2xx and 4xx/5xx HTTP status declarations.",
        }

    # 3. Content-Type / Representation Check (20 pts)
    ops_with_ct = 0
    spec_produces = spec.get("produces") if isinstance(spec.get("produces"), list) else []
    for _p, _m, op in operations:
        has_ct = False
        has_bodyless_only = False
        responses = op.get("responses")
        if isinstance(responses, dict) and responses:
            for resp_obj in responses.values():
                if isinstance(resp_obj, dict) and isinstance(resp_obj.get("content"), dict) and resp_obj["content"]:
                    has_ct = True
                    break
            if not has_ct:
                response_codes = [str(code).strip() for code in responses.keys()]
                non_error_codes = [
                    c
                    for c in response_codes
                    if not c.startswith(("4", "5")) and c != "default"
                ]
                if non_error_codes and all(c in ("204", "304") for c in non_error_codes):
                    has_bodyless_only = True
        req_body = op.get("requestBody")
        if isinstance(req_body, dict) and isinstance(req_body.get("content"), dict) and req_body["content"]:
            has_ct = True
        if not has_ct and (spec_produces or (isinstance(op.get("produces"), list) and op["produces"])):
            has_ct = True
        if has_ct or has_bodyless_only:
            ops_with_ct += 1

    if op_count == 0:
        ct_check = {
            "id": "content_type",
            "label": "Explicit Content-Type Declarations",
            "status": "fail",
            "points": 0,
            "max_points": 20,
            "reason": "No HTTP operations found to verify media type representations.",
        }
    elif ops_with_ct == op_count:
        ct_check = {
            "id": "content_type",
            "label": "Explicit Content-Type Declarations",
            "status": "pass",
            "points": 20,
            "max_points": 20,
            "reason": f"All {op_count} operation(s) declare explicit Content-Type media representations.",
        }
    elif ops_with_ct > 0:
        ct_check = {
            "id": "content_type",
            "label": "Explicit Content-Type Declarations",
            "status": "warn",
            "points": 10,
            "max_points": 20,
            "reason": f"Only {ops_with_ct}/{op_count} operation(s) declare explicit Content-Type media types.",
        }
    else:
        ct_check = {
            "id": "content_type",
            "label": "Explicit Content-Type Declarations",
            "status": "fail",
            "points": 0,
            "max_points": 20,
            "reason": "Operations omit explicit Content-Type declarations (e.g., application/json).",
        }

    # 4. No Action Verbs in Paths Check (20 pts)
    verb_paths: list[str] = []
    for path_str in paths.keys():
        segments = [seg for seg in str(path_str).split("/") if seg and not (seg.startswith("{") and seg.endswith("}"))]
        for seg in segments:
            tokens = _split_identifier_tokens(seg)
            if tokens and tokens[0] in _ACTION_VERBS:
                verb_paths.append(str(path_str))
                break

    if not paths:
        verb_check = {
            "id": "no_action_verbs",
            "label": "Noun-Based Resource Paths",
            "status": "warn",
            "points": 10,
            "max_points": 20,
            "reason": "No paths declared in specification.",
        }
    elif not verb_paths:
        verb_check = {
            "id": "no_action_verbs",
            "label": "Noun-Based Resource Paths",
            "status": "pass",
            "points": 20,
            "max_points": 20,
            "reason": f"All {len(paths)} path(s) use noun-oriented naming without action verbs.",
        }
    else:
        verb_check = {
            "id": "no_action_verbs",
            "label": "Noun-Based Resource Paths",
            "status": "fail",
            "points": 0,
            "max_points": 20,
            "reason": f"Action verb(s) found in {len(verb_paths)} path(s): {', '.join(verb_paths[:4])}. Prefer HTTP methods on plural nouns.",
        }

    # 5. No State Changes via GET Check (20 pts) — static inspection only
    get_ops = [(p, op) for p, m, op in operations if m == "get"]
    unsafe_gets: list[str] = []
    for p, op in get_ops:
        combined_tokens: list[str] = []
        for seg in p.split("/"):
            if not (seg.startswith("{") and seg.endswith("}")):
                combined_tokens.extend(_split_identifier_tokens(seg))
        op_id = str(op.get("operationId") or "")
        combined_tokens.extend(_split_identifier_tokens(op_id))
        if any(tok in _MUTATING_GET_HINTS for tok in combined_tokens):
            unsafe_gets.append(f"GET {p}")

    if not unsafe_gets:
        safe_get_check = {
            "id": "safe_get_methods",
            "label": "Safe Read-Only GET Operations",
            "status": "pass",
            "points": 20,
            "max_points": 20,
            "reason": f"Static inspection of {len(get_ops)} GET operation(s) found no state-changing semantics.",
        }
    else:
        safe_get_check = {
            "id": "safe_get_methods",
            "label": "Safe Read-Only GET Operations",
            "status": "fail",
            "points": 0,
            "max_points": 20,
            "reason": f"Potentially state-changing GET operation(s): {', '.join(unsafe_gets[:3])}. Use POST/PATCH/DELETE instead.",
        }

    checks = [https_check, status_check, ct_check, verb_check, safe_get_check]
    total_score = sum(int(c["points"]) for c in checks)
    reasons = [
        f"{c['label']} ({c['points']}/{c['max_points']}): {c['reason']}"
        for c in checks
    ]
    passed = sum(1 for c in checks if c["status"] == "pass")
    summary = (
        f"Score {total_score}/100 across {len(checks)} static REST checks "
        f"({passed} passed, {len(paths)} path(s), {op_count} operation(s))."
    )

    return {
        "status": "analyzed",
        "spec_version": spec_version,
        "endpoint_count": op_count,
        "score": total_score,
        "max_score": 100,
        "summary": summary,
        "reasons": reasons,
        "checks": checks,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }


DALIL_SELF_CHECK_SLUG = "dalil-catalog-api"


def build_dalil_self_check_report(*, definition_url: str, base_url: str) -> dict:
    """Run static REST Doctor checks against Dalil's own live FastAPI OpenAPI schema."""
    from app.main import app as fastapi_app

    spec = fastapi_app.openapi()
    report = analyze_openapi_spec(
        spec,
        definition_url=definition_url,
        base_url=base_url,
    )
    report["summary"] = f"Self-check (Dalil /openapi.json): {report['summary']}"
    return report


async def run_rest_doctor_check(
    api: ApiEntry,
    db: Session,
    *,
    resolver: ResolverFn | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict:
    """Safely fetch and statically analyze an API's OpenAPI spec without calling risky endpoints."""
    if api.definition_format != "openapi":
        report = build_not_analyzed_report(
            f"Not scored: definition format is '{api.definition_format}', not a machine-readable OpenAPI/Swagger document.",
            status="not_analyzed",
        )
        api.rest_doctor_report = report
        db.commit()
        db.refresh(api)
        return report

    if api.slug == DALIL_SELF_CHECK_SLUG and transport is None:
        report = build_dalil_self_check_report(
            definition_url=api.definition_url,
            base_url=api.base_url,
        )
        api.rest_doctor_report = report
        db.commit()
        db.refresh(api)
        return report

    settings = get_settings()
    try:
        resp = await safe_fetch_public_https(
            api.definition_url,
            method="GET",
            timeout=settings.HEALTH_CHECK_TIMEOUT_SECONDS,
            max_bytes=settings.MAX_CHECK_RESPONSE_BYTES,
            headers={"Accept": "application/json, application/yaml, text/yaml;q=0.9"},
            resolver=resolver,
            transport=transport,
        )
    except (httpx.TimeoutException, httpx.RequestError, AppError) as exc:
        report = build_not_analyzed_report(
            f"Could not fetch OpenAPI specification ({type(exc).__name__}): {str(exc)[:180]}",
            status="error",
        )
        api.rest_doctor_report = report
        db.commit()
        db.refresh(api)
        return report

    if resp.status_code != 200:
        report = build_not_analyzed_report(
            f"OpenAPI URL returned HTTP {resp.status_code}; cannot score specification.",
            status="error",
        )
        api.rest_doctor_report = report
        db.commit()
        db.refresh(api)
        return report

    raw_text = resp.text
    parsed: object = None
    try:
        parsed = json.loads(raw_text)
    except ValueError:
        try:
            parsed = yaml.safe_load(raw_text)
        except yaml.YAMLError:
            parsed = None

    if not isinstance(parsed, dict):
        report = build_not_analyzed_report(
            "Fetched response was neither JSON nor YAML OpenAPI (likely HTML docs).",
            status="not_analyzed",
        )
    else:
        report = analyze_openapi_spec(
            parsed,
            definition_url=api.definition_url,
            base_url=api.base_url,
        )

    api.rest_doctor_report = report
    db.commit()
    db.refresh(api)
    return report
