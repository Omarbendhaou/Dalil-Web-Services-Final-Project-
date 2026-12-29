"""Proof check engine, scheduled health runner, and GitHub repository activity signal."""

import asyncio
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone
import logging
import time
import uuid

import httpx
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.redis_client import try_acquire_distributed_lock
from app.core.ssrf import ResolverFn, safe_fetch_public_https
from app.db.session import SessionLocal
from app.models.tables import ApiEntry, Check, User

logger = logging.getLogger(__name__)


def _normalize_dt(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def build_check_window(first_dt: datetime, last_dt: datetime) -> dict:
    """Build normalized UTC check time-window metadata from boundary timestamps."""
    norm_first = _normalize_dt(first_dt)
    norm_last = _normalize_dt(last_dt)
    return {
        "first_checked_at": norm_first.isoformat(),
        "last_checked_at": norm_last.isoformat(),
        "window_seconds": max(0, int((norm_last - norm_first).total_seconds())),
    }


def compute_check_window(checks: Sequence[Check]) -> dict | None:
    """Return check count time-window metadata (first/last checked and span in seconds)."""
    if not checks:
        return None
    timestamps = [_normalize_dt(c.checked_at) for c in checks]
    return build_check_window(min(timestamps), max(timestamps))


def _describe_http_outcome(
    *,
    target_url: str,
    status_code: int | None,
    content_type: str | None,
    latency_ms: int | None,
    error_reason: str | None,
    failure_kind: str | None = None,
) -> tuple[bool, str, str]:
    """Return (is_up, result_kind, what_tested) stating exactly what each result proves."""
    if status_code is not None:
        ct_lower = (content_type or "").lower()
        ct_label = content_type or "unknown content-type"

        if status_code in (401, 403):
            return (
                True,
                "reachable_auth_required",
                f"GET {target_url} returned HTTP {status_code} in {latency_ms}ms. "
                "Proves the HTTPS server is reachable and sign-in/API credentials are required; "
                "unauthenticated API responses were not tested.",
            )

        if 200 <= status_code < 300:
            is_machine_api = any(
                token in ct_lower
                for token in ("json", "yaml", "yml", "xml", "raml", "openapi", "swagger")
            )
            if is_machine_api and "html" not in ct_lower:
                return (
                    True,
                    "live_api_responded",
                    f"GET {target_url} returned HTTP {status_code} ({ct_label}) in {latency_ms}ms. "
                    "Proves the live API responded over HTTPS with structured data; "
                    "does not verify authenticated or write endpoints.",
                )
            return (
                True,
                "documentation_reachable",
                f"GET {target_url} returned HTTP {status_code} ({ct_label}) in {latency_ms}ms. "
                "Documentation reachable over HTTPS (no uptime percentage calculated); "
                "does not prove live API endpoints responded.",
            )

        return (
            False,
            "error",
            f"GET {target_url} returned HTTP {status_code}. "
            "Proves the target responded with an error status and is not healthy for this public GET check.",
        )

    kind = failure_kind or "error"
    return (
        False,
        kind,
        f"GET {target_url} did not complete ({error_reason}). "
        "Proves Dalil could not verify live availability from this network/TLS check.",
    )


_DNS_FAILURE_CODES = {"dns_resolution_failed", "unsafe_or_unresolvable_url"}
_REAL_API_FAILURE_KINDS = {"error", "timeout", "blocked"}
_MACHINE_SPEC_FORMATS = {"openapi", "blueprint", "raml", "wadl", "discovery"}


def _checks_counting_for_api_uptime(api: ApiEntry, checks: Sequence[Check]) -> list[Check]:
    """Return only checks that tested a real API endpoint (exclude docs & unauth rejections)."""
    by_target: dict[str, list[Check]] = {}
    for chk in checks:
        by_target.setdefault(chk.target_url, []).append(chk)

    counted: list[Check] = []
    for chk in checks:
        if chk.result_kind == "live_api_responded":
            counted.append(chk)
            continue
        if chk.result_kind in _REAL_API_FAILURE_KINDS:
            target_checks = by_target.get(chk.target_url, ())
            has_live_response = any(
                c.result_kind == "live_api_responded" for c in target_checks
            )
            has_docs_check = any(
                c.result_kind in ("documentation_reachable", "reachable_auth_required")
                for c in target_checks
            )
            if has_live_response or (
                not has_docs_check and api.definition_format in _MACHINE_SPEC_FORMATS
            ):
                counted.append(chk)
    return counted


def recalculate_api_health_summary(api: ApiEntry, db: Session) -> None:
    """Recompute uptime_pct and avg_latency_ms strictly from real API endpoint checks."""
    checks = db.scalars(select(Check).where(Check.api_id == api.id)).all()
    if not checks:
        api.uptime_pct = None
        api.avg_latency_ms = None
        return

    api_checks = _checks_counting_for_api_uptime(api, checks)
    if not api_checks:
        api.uptime_pct = None
        api.avg_latency_ms = None
        return

    live_checks = [c for c in api_checks if c.result_kind == "live_api_responded"]
    api.uptime_pct = round((len(live_checks) / len(api_checks)) * 100.0, 2)

    latencies = [c.latency_ms for c in live_checks if c.latency_ms is not None]
    api.avg_latency_ms = round(sum(latencies) / len(latencies)) if latencies else None


def _recalculate_api_health_summary(api: ApiEntry, db: Session) -> None:
    recalculate_api_health_summary(api, db)


def recalculate_all_api_health_summaries(db: Session) -> int:
    """Recalculate uptime_pct and avg_latency_ms for every API row in the database."""
    apis = db.scalars(select(ApiEntry)).all()
    for api in apis:
        recalculate_api_health_summary(api, db)
    db.commit()
    return len(apis)


async def run_http_proof_check(
    api: ApiEntry,
    db: Session,
    *,
    resolver: ResolverFn | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
    timeout_seconds: float | None = None,
    max_bytes: int | None = None,
) -> Check:
    """Execute a safe bounded GET Proof check on an API and store the historical Check row."""
    settings = get_settings()
    timeout = timeout_seconds or settings.HEALTH_CHECK_TIMEOUT_SECONDS
    response_limit = max_bytes or settings.MAX_CHECK_RESPONSE_BYTES
    target_url = api.definition_url or api.base_url

    status_code: int | None = None
    latency_ms: int | None = None
    content_type: str | None = None
    error_message: str | None = None
    error_reason: str | None = None
    failure_kind: str | None = None
    is_local_self_check = False

    if (
        api.slug == "dalil-catalog-api"
        and target_url == "https://dalil-api.onrender.com/openapi.json"
        and transport is None
    ):
        curator_id = db.scalar(
            select(User.id).where(User.email == "catalog-curator@dalil.tn")
        )
        is_local_self_check = curator_id is not None and api.owner_id == curator_id

    started = time.perf_counter()
    try:
        if is_local_self_check:
            from app.main import app as fastapi_app

            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=fastapi_app),
                base_url="https://dalil-api.onrender.com",
                timeout=timeout,
            ) as asgi_client:
                response = await asgi_client.get(
                    "/openapi.json",
                    headers={"Accept": "application/json", "User-Agent": "Dalil-SelfCheck/0.1"},
                )
        else:
            response = await safe_fetch_public_https(
                target_url,
                method="GET",
                timeout=timeout,
                max_bytes=response_limit,
                headers={
                    "Accept": "application/json, text/html;q=0.9, */*;q=0.8",
                    "User-Agent": "Dalil-Proof/0.1",
                },
                resolver=resolver,
                transport=transport,
            )
        latency_ms = max(1, int((time.perf_counter() - started) * 1000))
        status_code = response.status_code
        raw_ct = response.headers.get("content-type", "")
        content_type = raw_ct.split(";")[0].strip() if raw_ct else None
        if status_code in (401, 403):
            error_message = f"HTTP {status_code} (sign-in or API credentials required)"
        elif not (200 <= status_code < 300):
            error_message = f"HTTP {status_code}"
    except httpx.TimeoutException:
        failure_kind = "timeout"
        error_reason = f"timed out after {timeout}s"
        error_message = f"Request timed out after {timeout}s"
    except AppError as exc:
        if exc.code in _DNS_FAILURE_CODES:
            failure_kind = "error"
            error_reason = f"DNS lookup failed ({exc.code})"
            error_message = f"DNS lookup failed: {exc.message}"[:300]
        else:
            failure_kind = "blocked"
            error_reason = f"blocked by security policy ({exc.code})"
            error_message = exc.message[:300]
    except httpx.RequestError as exc:
        failure_kind = "error"
        error_reason = f"network/TLS error ({type(exc).__name__})"
        error_message = f"{type(exc).__name__}: {str(exc)}"[:300]

    is_up, result_kind, what_tested = _describe_http_outcome(
        target_url=target_url,
        status_code=status_code,
        content_type=content_type,
        latency_ms=latency_ms,
        error_reason=error_reason,
        failure_kind=failure_kind,
    )
    if is_local_self_check and status_code == 200:
        what_tested = (
            f"Self-check: GET /openapi.json against Dalil's local FastAPI ASGI app returned "
            f"HTTP {status_code} ({content_type or 'application/json'}) in {latency_ms}ms. "
            "Proves Dalil's local OpenAPI endpoint responds with structured JSON; remote Render host was not queried."
        )

    check = Check(
        api_id=api.id,
        target_url=target_url,
        http_method="GET",
        is_up=is_up,
        result_kind=result_kind,
        status_code=status_code,
        latency_ms=latency_ms,
        content_type=content_type,
        what_tested=what_tested[:300],
        error_message=error_message,
    )
    db.add(check)
    db.flush()
    _recalculate_api_health_summary(api, db)
    db.commit()
    db.refresh(check)
    return check


async def fetch_github_activity(
    github_repo: str,
    *,
    resolver: ResolverFn | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
    timeout_seconds: float | None = None,
    max_bytes: int | None = None,
    github_token: str | None = None,
) -> dict:
    """Fetch repository maintenance activity from GitHub's REST API safely."""
    settings = get_settings()
    timeout = timeout_seconds or settings.HEALTH_CHECK_TIMEOUT_SECONDS
    response_limit = max_bytes or settings.MAX_CHECK_RESPONSE_BYTES
    token = github_token if github_token is not None else settings.GITHUB_TOKEN
    checked_at = datetime.now(timezone.utc).isoformat()
    url = f"https://api.github.com/repos/{github_repo}"

    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "Dalil-API-Monitor/0.1",
    }
    if token.strip():
        headers["Authorization"] = f"Bearer {token.strip()}"

    try:
        response = await safe_fetch_public_https(
            url,
            method="GET",
            timeout=timeout,
            max_bytes=response_limit,
            headers=headers,
            resolver=resolver,
            transport=transport,
        )
    except httpx.TimeoutException:
        return {
            "status": "timeout",
            "repo": github_repo,
            "error": f"GitHub API timed out after {timeout}s",
            "checked_at": checked_at,
            "proves": "GitHub repository signal timed out; hosted API health must be judged from HTTP Proof checks.",
        }
    except (AppError, httpx.RequestError) as exc:
        return {
            "status": "error",
            "repo": github_repo,
            "error": str(exc)[:200],
            "checked_at": checked_at,
            "proves": "GitHub repository signal could not be reached; hosted API health must be judged from HTTP Proof checks.",
        }

    if response.status_code != 200:
        return {
            "status": "unavailable",
            "repo": github_repo,
            "status_code": response.status_code,
            "error": f"GitHub API returned HTTP {response.status_code}",
            "checked_at": checked_at,
            "proves": "GitHub repository metadata was unavailable or rate-limited; does not prove API downtime.",
        }

    payload = response.json()
    pushed_at_raw = payload.get("pushed_at")
    days_since_push: int | None = None
    if pushed_at_raw:
        pushed_dt = datetime.fromisoformat(str(pushed_at_raw).replace("Z", "+00:00"))
        days_since_push = max(0, (datetime.now(timezone.utc) - pushed_dt).days)

    archived = bool(payload.get("archived", False))
    if archived:
        activity_status = "archived"
    elif days_since_push is not None and days_since_push <= 90:
        activity_status = "active"
    elif days_since_push is not None and days_since_push <= 365:
        activity_status = "maintained"
    else:
        activity_status = "stale"

    stars = int(payload.get("stargazers_count", 0))
    license_info = payload.get("license") or {}
    proves = (
        f"GitHub repository {payload.get('full_name', github_repo)} was pushed "
        f"{days_since_push if days_since_push is not None else 'unknown'} day(s) ago "
        f"({stars} stars, status={activity_status}). "
        "Proves source-code maintenance recency only; does not prove the hosted API server is currently up."
    )

    return {
        "status": "ok",
        "repo": payload.get("full_name", github_repo),
        "html_url": payload.get("html_url", f"https://github.com/{github_repo}"),
        "stars": stars,
        "open_issues": int(payload.get("open_issues_count", 0)),
        "pushed_at": pushed_at_raw,
        "days_since_last_push": days_since_push,
        "archived": archived,
        "license": license_info.get("spdx_id"),
        "activity_status": activity_status,
        "checked_at": checked_at,
        "proves": proves,
    }


async def run_scheduled_checks_once(
    db: Session,
    *,
    resolver: ResolverFn | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> int:
    """Run due Proof checks (and GitHub signals) for approved APIs."""
    settings = get_settings()
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=settings.HEALTH_CHECK_INTERVAL_SECONDS)
    approved_apis = db.scalars(select(ApiEntry).where(ApiEntry.status == "approved")).all()

    executed = 0
    for api in approved_apis:
        latest_check = db.scalar(
            select(Check).where(Check.api_id == api.id).order_by(desc(Check.checked_at)).limit(1)
        )
        if latest_check is not None and _normalize_dt(latest_check.checked_at) > cutoff:
            continue

        await run_http_proof_check(api, db, resolver=resolver, transport=transport)
        if api.github_repo:
            api.github_activity = await fetch_github_activity(
                api.github_repo, resolver=resolver, transport=transport
            )
            db.commit()
        if api.definition_format == "openapi" and (
            not api.rest_doctor_report or api.rest_doctor_report.get("status") != "analyzed"
        ):
            from app.services.rest_doctor import run_rest_doctor_check

            await run_rest_doctor_check(api, db, resolver=resolver, transport=transport)
        executed += 1

    return executed


_SCHEDULER_LOCK_OWNER = uuid.uuid4().hex


async def proof_scheduler_loop(interval_seconds: int) -> None:
    """Periodic background loop running scheduled Proof checks (single-runner locked when Redis is set)."""
    sleep_seconds = max(30, min(interval_seconds, 3600))
    lock_ttl = max(25, sleep_seconds - 5)
    while True:
        try:
            if try_acquire_distributed_lock(
                "dalil:scheduler:proof_loop",
                ttl_seconds=lock_ttl,
                owner_id=_SCHEDULER_LOCK_OWNER,
            ):
                with SessionLocal() as db:
                    await run_scheduled_checks_once(db)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("Scheduled proof check iteration failed: %s", exc)
        await asyncio.sleep(sleep_seconds)
