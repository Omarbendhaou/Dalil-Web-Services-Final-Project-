"""Transactional email helper for verification and password reset with SMTP and safe outbox fallback."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone
from email.message import EmailMessage
import json
import logging
from pathlib import Path
import smtplib
from urllib.parse import quote

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_TEST_MAIL_SINK: Callable[[dict], None] | None = None


def set_test_mail_sink(sink: Callable[[dict], None] | None) -> None:
    """Register or clear an in-process test sink (used strictly in automated tests)."""
    global _TEST_MAIL_SINK
    _TEST_MAIL_SINK = sink


def _append_outbox_audit(record: dict) -> None:
    settings = get_settings()
    raw_path = Path(settings.EMAIL_OUTBOX_PATH)
    outbox_path = raw_path if raw_path.is_absolute() else (Path.cwd() / raw_path)
    try:
        outbox_path.parent.mkdir(parents=True, exist_ok=True)
        with outbox_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError as exc:
        logger.warning("Could not write email outbox log to %s: %s", outbox_path, exc)
    logger.info(
        "EMAIL_AUDIT action=%s delivery=%s to=%s",
        record.get("action_type"),
        record.get("delivery"),
        record.get("to"),
    )


def send_auth_email(*, to_email: str, action_type: str, token: str) -> bool:
    """Deliver verification or password-reset email via SMTP or log redacted outbox fallback.

    Never writes raw tokens to persisted log files.
    """
    settings = get_settings()
    base = settings.FRONTEND_BASE_URL.rstrip("/")
    if action_type == "email_verify":
        subject = "Dalil — Verify your email address"
        action_url = f"{base}/auth?verify_token={quote(token, safe='')}"
        body = (
            "Welcome to Dalil (دليل)!\n\n"
            "Verify your email address by opening this link (valid for 24 hours):\n"
            f"{action_url}\n\n"
            "If you did not create a Dalil account, you can safely ignore this message."
        )
    else:
        subject = "Dalil — Reset your password"
        action_url = f"{base}/auth?reset_token={quote(token, safe='')}"
        body = (
            "We received a password reset request for your Dalil account.\n\n"
            "Choose a new password using this link (valid for 15 minutes, single-use):\n"
            f"{action_url}\n\n"
            "If you did not request a password reset, no action is needed."
        )

    if _TEST_MAIL_SINK is not None:
        _TEST_MAIL_SINK(
            {
                "to": to_email,
                "action_type": action_type,
                "subject": subject,
                "token": token,
                "action_url": action_url,
            }
        )

    smtp_host = settings.SMTP_HOST.strip()
    if not smtp_host:
        _append_outbox_audit(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "to": to_email,
                "action_type": action_type,
                "subject": subject,
                "delivery": "queued_no_smtp",
            }
        )
        return False

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.SMTP_FROM
    msg["To"] = to_email
    msg.set_content(body)

    try:
        with smtplib.SMTP(smtp_host, settings.SMTP_PORT, timeout=10.0) as server:
            if settings.SMTP_USE_TLS:
                server.starttls()
            if settings.SMTP_USER.strip() and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USER.strip(), settings.SMTP_PASSWORD)
            server.send_message(msg)
        _append_outbox_audit(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "to": to_email,
                "action_type": action_type,
                "subject": subject,
                "delivery": "smtp_sent",
            }
        )
        return True
    except Exception as exc:
        logger.warning("SMTP delivery failed (%s); falling back to audit log.", type(exc).__name__)
        _append_outbox_audit(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "to": to_email,
                "action_type": action_type,
                "subject": subject,
                "delivery": "smtp_error",
            }
        )
        return False
