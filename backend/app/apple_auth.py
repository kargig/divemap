import logging
import os
import time
from datetime import UTC, datetime
from typing import Any

import jwt
from jwt import PyJWKClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import get_password_hash
from app.models import User
from app.utils import generate_available_username

# Apple OAuth configuration
APPLE_CLIENT_ID = os.getenv("APPLE_CLIENT_ID")
APPLE_APP_BUNDLE_ID = os.getenv("APPLE_APP_BUNDLE_ID", "blue.divemap.app")
APPLE_JWKS_URL = "https://appleid.apple.com/auth/keys"

logger = logging.getLogger(__name__)


def is_apple_auth_configured() -> bool:
    """Check if Apple OAuth is configured."""
    client_id = os.getenv("APPLE_CLIENT_ID")
    bundle_id = os.getenv("APPLE_APP_BUNDLE_ID")
    return bool((client_id and client_id.strip()) or (bundle_id and bundle_id.strip()))


def get_apple_client_id() -> str | None:
    """Get Apple OAuth client ID (Services ID) if configured."""
    client_id = os.getenv("APPLE_CLIENT_ID")
    if client_id and client_id.strip():
        return client_id.strip()
    return None


class AppleAuthError(Exception):
    """Custom exception for Apple authentication errors"""

    pass


def get_allowed_audiences() -> list[str]:
    """Return list of valid audiences (Services ID and App Bundle ID)."""
    audiences = []
    client_id = os.getenv("APPLE_CLIENT_ID")
    bundle_id = os.getenv("APPLE_APP_BUNDLE_ID")
    if client_id and client_id.strip():
        audiences.append(client_id.strip())
    if bundle_id and bundle_id.strip():
        audiences.append(bundle_id.strip())
    return audiences


def verify_apple_token(
    token: str, jwks_client: PyJWKClient | None = None
) -> dict[str, Any]:
    """
    Verify Apple ID token and return claims.

    Args:
        token: Apple ID token (JWT) from frontend
        jwks_client: Optional PyJWKClient instance (for dependency injection/testing)

    Returns:
        Dict containing decoded token claims from Apple

    Raises:
        AppleAuthError: If token verification fails
    """
    if not token or not isinstance(token, str):
        raise AppleAuthError("Token is required and must be a string")

    token_parts = token.split(".")
    if len(token_parts) != 3:
        raise AppleAuthError(
            "Invalid token format: JWT token must have 3 parts separated by dots"
        )

    allowed_audiences = get_allowed_audiences()
    if not allowed_audiences:
        raise AppleAuthError("Apple authentication is not configured on this server")

    try:
        client = jwks_client or PyJWKClient(APPLE_JWKS_URL)
        signing_key = client.get_signing_key_from_jwt(token)

        decoded = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=allowed_audiences,
            issuer="https://appleid.apple.com",
            options={"verify_exp": True},
        )
        return decoded
    except jwt.ExpiredSignatureError as e:
        logger.error(f"Apple token expired: {e}")
        raise AppleAuthError("Apple token has expired") from e
    except jwt.InvalidTokenError as e:
        logger.error(f"Invalid Apple token: {e}")
        raise AppleAuthError(f"Invalid Apple token: {str(e)}") from e
    except Exception as e:
        logger.error(f"Unexpected error verifying Apple token: {e}")
        raise AppleAuthError(f"Token verification failed: {str(e)}") from e


def _generate_valid_username(db: Session, email: str) -> str:
    """Generate a valid username from the email address.

    Emails from custom (non-consumer) domains also carry the domain name,
    e.g. sales@scubafoobar.com -> sales_scubafoobar. Taken usernames fall
    back to the domain variant (george@icloud.com -> george_icloud) and
    then to a counter (george_icloud_1).
    """
    return generate_available_username(db, email, fallback="apple_diver")


def get_or_create_apple_user(
    db: Session,
    apple_token_data: dict[str, Any],
    user_payload: dict[str, Any] | None = None,
) -> User:
    """
    Get existing user or create a new user from Apple identity token claims.

    Args:
        db: Database session
        apple_token_data: Decoded Apple JWT claims
        user_payload: Optional client-submitted user details (passed on first login)

    Returns:
        User object
    """
    apple_id = apple_token_data.get("sub")
    if not apple_id:
        raise AppleAuthError("Invalid Apple token: missing 'sub' claim")

    email = apple_token_data.get("email")

    # Extract name if supplied in first-time user_payload
    full_name = ""
    if user_payload and isinstance(user_payload, dict):
        name_info = user_payload.get("name", {})
        if isinstance(name_info, dict):
            first = name_info.get("firstName", "").strip()
            last = name_info.get("lastName", "").strip()
            full_name = f"{first} {last}".strip()

    # 1. Lookup by Apple ID
    existing_user = db.query(User).filter(User.apple_id == apple_id).first()
    if existing_user:
        if not existing_user.name and full_name:
            existing_user.name = full_name
            db.commit()
        return existing_user

    # 2. Lookup by email if provided
    if email:
        existing_user = db.query(User).filter(User.email == email).first()
        if existing_user:
            # Never auto-adopt an account whose email ownership was never
            # proven (account pre-hijacking); require explicit sign-in or
            # password reset first, then link Apple from profile settings.
            if not existing_user.email_verified and existing_user.has_local_password:
                raise AppleAuthError(
                    "An account with this email exists but its email address "
                    "has not been verified. Sign in with that account (or "
                    "reset its password), then link Apple from your profile "
                    "settings."
                )
            if not existing_user.apple_id:
                existing_user.apple_id = apple_id
            if not existing_user.name and full_name:
                existing_user.name = full_name
            if not existing_user.email_verified:
                if str(apple_token_data.get("email_verified", "")).lower() != "true":
                    raise AppleAuthError("Apple has not verified this email address.")
                existing_user.email_verified = True
                existing_user.email_verified_at = datetime.now(UTC)
            db.commit()
            return existing_user

    # 3. If neither found and email is missing, we cannot create an account safely
    if not email:
        raise AppleAuthError("Email is required for initial account creation")

    # 4. Create new user
    username = _generate_valid_username(db, email)
    random_password = f"apple_oauth_{apple_id}_{int(time.time())}"
    password_hash = get_password_hash(random_password)

    new_user = User(
        username=username,
        name=full_name or None,
        email=email,
        password_hash=password_hash,
        has_local_password=False,
        apple_id=apple_id,
        enabled=True,
        email_verified=True,
        email_verified_at=datetime.now(UTC),
        is_admin=False,
        is_moderator=False,
    )

    try:
        db.add(new_user)
        db.commit()
        db.refresh(new_user)

        try:
            from app.utils import create_default_notification_preferences

            create_default_notification_preferences(new_user.id, db)
        except Exception as e:
            logger.warning(
                f"Failed to create default notification preferences for Apple user {new_user.id}: {e}"
            )

        return new_user
    except IntegrityError as e:
        db.rollback()
        raise AppleAuthError(f"Failed to create user: {str(e)}") from e
