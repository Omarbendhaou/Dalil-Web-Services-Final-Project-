"""Safe environment-driven initial admin account bootstrap."""

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import hash_password
from app.models.tables import User

logger = logging.getLogger(__name__)
MIN_ADMIN_PASSWORD_LENGTH = 12


def ensure_admin_from_env(db: Session, settings: Settings) -> bool:
    """Create the initial admin account from ADMIN_EMAIL and ADMIN_PASSWORD if set.

    Never promotes an existing account to admin automatically and never logs secrets.
    Returns True only if a brand-new admin account was created.
    """
    email = settings.ADMIN_EMAIL.strip().lower()
    password = settings.ADMIN_PASSWORD

    if not email and not password:
        return False
    if not email or not password:
        raise ValueError("Both ADMIN_EMAIL and ADMIN_PASSWORD must be set together.")
    if len(password) < MIN_ADMIN_PASSWORD_LENGTH:
        raise ValueError(
            f"ADMIN_PASSWORD must be at least {MIN_ADMIN_PASSWORD_LENGTH} characters long."
        )

    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        if existing.role != "admin":
            logger.warning(
                "Configured ADMIN_EMAIL %s already exists with role=%s; refusing automatic promotion.",
                email,
                existing.role,
            )
        return False

    admin_user = User(
        email=email,
        password_hash=hash_password(password),
        full_name=settings.ADMIN_FULL_NAME.strip() or "Dalil Admin",
        role="admin",
        oauth_provider="local",
        preferred_lang="en",
        email_verified=True,
        is_active=True,
    )
    db.add(admin_user)
    db.commit()
    logger.info("Bootstrapped initial admin account from environment variables.")
    return True
