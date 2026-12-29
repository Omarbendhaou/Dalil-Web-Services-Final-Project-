"""Read-only MCP tool implementations and redacted tool-call audit logging."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import time

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.tables import ApiEntry, Check, Rating
from app.services.ai import build_goal_to_stack_plan, redact_secrets
from app.services.proof import compute_check_window

logger = logging.getLogger(__name__)


def _sanitize_arguments(args: dict) -> tuple[dict, list[str]]:
    sanitized: dict[str, object] = {}
    redacted_types: list[str] = []
    for key, val in args.items():
        if isinstance(val, str):
            clean, types = redact_secrets(val)
            sanitized[key] = clean[:300]
            for item in types:
                if item not in redacted_types:
                    redacted_types.append(item)
        else:
            sanitized[key] = val
    return sanitized, redacted_types


def append_mcp_log(entry: dict) -> None:
    """Append a redacted MCP tool invocation record to MCP_LOG_PATH and Python logger."""
    settings = get_settings()
    raw_path = Path(settings.MCP_LOG_PATH)
    log_path = raw_path if raw_path.is_absolute() else (Path.cwd() / raw_path)
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError as exc:
        logger.warning("Could not write MCP log entry to %s: %s", log_path, exc)
    logger.info(
        "MCP_TOOL_CALL tool=%s transport=%s status=%s latency_ms=%s redacted=%s",
        entry.get("tool_name"),
        entry.get("transport"),
        entry.get("status"),
        entry.get("latency_ms"),
        entry.get("redacted_types"),
    )


def _record_tool_call(
    *,
    tool_name: str,
    transport: str,
    raw_args: dict,
    started: float,
    status: str,
    result_summary: str,
) -> None:
    safe_args, redacted_types = _sanitize_arguments(raw_args)
    latency_ms = max(1, int((time.perf_counter() - started) * 1000))
    append_mcp_log(
        {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "tool_name": tool_name,
            "transport": transport,
            "arguments": safe_args,
            "redacted_types": redacted_types,
            "status": status,
            "latency_ms": latency_ms,
            "result_summary": result_summary[:240],
        }
    )


def mcp_search_apis(
    db: Session,
    *,
    query: str = "",
    category: str = "",
    platform: str = "",
    tag: str = "",
    environment: str = "",
    limit: int = 10,
    transport: str = "mcp",
) -> dict:
    """Search approved Tunisian APIs in Dalil's catalog (read-only)."""
    started = time.perf_counter()
    bounded_limit = max(1, min(limit, 25))
    raw_args = {
        "query": query,
        "category": category,
        "platform": platform,
        "tag": tag,
        "environment": environment,
        "limit": bounded_limit,
    }

    try:
        stmt = select(ApiEntry).where(ApiEntry.status == "approved").order_by(ApiEntry.name.asc())
        if category.strip():
            stmt = stmt.where(ApiEntry.category == category.strip())
        if platform.strip():
            stmt = stmt.where(ApiEntry.platform == platform.strip())
        if environment.strip():
            stmt = stmt.where(ApiEntry.environment == environment.strip())

        candidates = db.scalars(stmt).all()
        q_lower = query.strip().lower()
        tag_lower = tag.strip().lower()

        matched: list[ApiEntry] = []
        for api in candidates:
            api_tags = [str(t).lower() for t in (api.tags or [])]
            if tag_lower and tag_lower not in api_tags:
                continue
            if q_lower:
                tokens = [tok for tok in q_lower.split() if tok]
                haystack = " ".join(
                    [
                        api.name.lower(),
                        api.description.lower(),
                        api.category.lower(),
                        " ".join(api_tags),
                    ]
                )
                if not any(tok in haystack for tok in tokens):
                    continue
            matched.append(api)

        sliced = matched[:bounded_limit]
        api_ids = [a.id for a in sliced]

        check_counts: dict = {}
        latest_kinds: dict = {}
        rating_counts: dict = {}
        if api_ids:
            for row in db.execute(
                select(Check.api_id, func.count(Check.id))
                .where(Check.api_id.in_(api_ids))
                .group_by(Check.api_id)
            ).all():
                check_counts[row[0]] = int(row[1])

            for chk in db.scalars(
                select(Check)
                .where(Check.api_id.in_(api_ids))
                .order_by(desc(Check.checked_at), desc(Check.id))
            ).all():
                if chk.api_id not in latest_kinds:
                    latest_kinds[chk.api_id] = chk.result_kind

            for row in db.execute(
                select(Rating.api_id, func.count(Rating.id))
                .where(Rating.api_id.in_(api_ids))
                .group_by(Rating.api_id)
            ).all():
                rating_counts[row[0]] = int(row[1])

        items = [
            {
                "slug": api.slug,
                "name": api.name,
                "category": api.category,
                "platform": api.platform,
                "environment": api.environment,
                "is_official": api.is_official,
                "is_verified_source": api.is_verified_source,
                "auth_method": api.auth_method,
                "tags": api.tags or [],
                "description": api.description[:240],
                "latest_result_kind": latest_kinds.get(api.id),
                "uptime_pct": api.uptime_pct,
                "avg_latency_ms": api.avg_latency_ms,
                "check_count": check_counts.get(api.id, 0),
                "avg_rating": api.avg_rating if rating_counts.get(api.id, 0) > 0 else None,
                "rating_count": rating_counts.get(api.id, 0),
            }
            for api in sliced
        ]

        _record_tool_call(
            tool_name="search_apis",
            transport=transport,
            raw_args=raw_args,
            started=started,
            status="ok",
            result_summary=f"Returned {len(items)} of {len(matched)} approved APIs.",
        )
        return {
            "total_matched": len(matched),
            "returned": len(items),
            "items": items,
            "read_only": True,
        }
    except Exception as exc:
        _record_tool_call(
            tool_name="search_apis",
            transport=transport,
            raw_args=raw_args,
            started=started,
            status="error",
            result_summary=f"{type(exc).__name__}: {exc}",
        )
        raise


def mcp_get_api_proof(
    db: Session,
    *,
    slug: str,
    limit: int = 10,
    transport: str = "mcp",
) -> dict:
    """Return live Proof verification history, Auth Passport, and GitHub signal for an approved API."""
    started = time.perf_counter()
    bounded_limit = max(1, min(limit, 25))
    cleaned_slug = slug.strip()
    raw_args = {"slug": cleaned_slug, "limit": bounded_limit}

    api = db.scalar(
        select(ApiEntry).where(ApiEntry.slug == cleaned_slug, ApiEntry.status == "approved")
    )
    if api is None:
        _record_tool_call(
            tool_name="get_api_proof",
            transport=transport,
            raw_args=raw_args,
            started=started,
            status="not_found",
            result_summary=f"Approved API '{cleaned_slug}' not found.",
        )
        return {
            "error": "api_not_found",
            "message": f"Approved API '{cleaned_slug}' was not found in Dalil's catalog.",
            "read_only": True,
        }

    all_checks = db.scalars(
        select(Check).where(Check.api_id == api.id).order_by(desc(Check.checked_at), desc(Check.id))
    ).all()
    recent_checks = [
        {
            "checked_at": chk.checked_at.isoformat(),
            "result_kind": chk.result_kind,
            "is_up": chk.is_up,
            "status_code": chk.status_code,
            "latency_ms": chk.latency_ms,
            "what_tested": chk.what_tested,
            "error_message": chk.error_message,
        }
        for chk in all_checks[:bounded_limit]
    ]

    _record_tool_call(
        tool_name="get_api_proof",
        transport=transport,
        raw_args=raw_args,
        started=started,
        status="ok",
        result_summary=f"Returned {len(recent_checks)}/{len(all_checks)} Proof checks for {api.slug}.",
    )
    return {
        "slug": api.slug,
        "name": api.name,
        "category": api.category,
        "base_url": api.base_url,
        "definition_url": api.definition_url,
        "is_verified_source": api.is_verified_source,
        "source_reference": api.source_reference,
        "check_count": len(all_checks),
        "latest_result_kind": all_checks[0].result_kind if all_checks else None,
        "time_window": compute_check_window(all_checks),
        "uptime_pct": api.uptime_pct,
        "avg_latency_ms": api.avg_latency_ms,
        "github_repo": api.github_repo,
        "github_activity": api.github_activity,
        "auth_method": api.auth_method,
        "auth_passport": api.auth_passport,
        "recent_checks": recent_checks,
        "read_only": True,
    }


async def mcp_goal_to_stack(
    db: Session,
    *,
    goal: str,
    transport: str = "mcp",
) -> dict:
    """Turn a goal into ordered integration steps using catalog APIs only (read-only)."""
    started = time.perf_counter()
    raw_args = {"goal": goal}
    try:
        plan = await build_goal_to_stack_plan(goal, db)
        result = {
            **plan,
            "read_only": True,
        }
        _record_tool_call(
            tool_name="goal_to_stack",
            transport=transport,
            raw_args=raw_args,
            started=started,
            status="ok",
            result_summary=(
                f"Built {len(plan['steps'])}-step stack ({plan['generation_mode']}) "
                f"for goal."
            ),
        )
        return result
    except Exception as exc:
        _record_tool_call(
            tool_name="goal_to_stack",
            transport=transport,
            raw_args=raw_args,
            started=started,
            status="error",
            result_summary=f"{type(exc).__name__}: {exc}",
        )
        raise
