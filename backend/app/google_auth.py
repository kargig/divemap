import logging
import os
import time
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import HTTPException, status
from google.auth.exceptions import GoogleAuthError as GoogleAuthLibraryError
from google.auth.transport import requests
from google.oauth2 import id_token
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import ACCESS_TOKEN_EXPIRE_MINUTES, create_access_token, get_password_hash
from app.models import User
from app.schemas import AvatarType
from app.utils import find_base_email_account, generate_available_username

# Google OAuth configuration
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET")
GOOGLE_MOBILE_CLIENT_ID = os.getenv("GOOGLE_MOBILE_CLIENT_ID")
GOOGLE_ALLOWED_CLIENT_IDS = os.getenv("GOOGLE_ALLOWED_CLIENT_IDS")

# Set up logging
logger = logging.getLogger(__name__)


def is_google_auth_configured() -> bool:
    """Check if Google OAuth is configured."""
    client_ids = get_allowed_google_client_ids()
    return bool(client_ids)


def get_google_client_id() -> str | None:
    """Get Google OAuth web client ID if configured."""
    client_id = os.getenv("GOOGLE_CLIENT_ID")
    if client_id and client_id.strip():
        return client_id.strip()
    return None


def get_google_mobile_client_id() -> str | None:
    """Get Google OAuth mobile client ID if configured."""
    mobile_client_id = os.getenv("GOOGLE_MOBILE_CLIENT_ID")
    if mobile_client_id and mobile_client_id.strip():
        return mobile_client_id.strip()
    return None


def get_allowed_google_client_ids() -> set[str]:
    """Get set of all allowed Google OAuth client IDs."""
    client_ids = set()

    web_id = os.getenv("GOOGLE_CLIENT_ID")
    if web_id and web_id.strip():
        client_ids.add(web_id.strip())

    mobile_id = os.getenv("GOOGLE_MOBILE_CLIENT_ID")
    if mobile_id and mobile_id.strip():
        client_ids.add(mobile_id.strip())

    extra_ids = os.getenv("GOOGLE_ALLOWED_CLIENT_IDS", "")
    if extra_ids and extra_ids.strip():
        for cid in extra_ids.split(","):
            if cid.strip():
                client_ids.add(cid.strip())

    return client_ids


# Validate Google OAuth configuration (only when actually using Google OAuth)
def validate_google_config():
    """Validate that Google OAuth configuration is available"""
    if not is_google_auth_configured():
        logger.error("No Google Client ID environment variable is set")
        raise ValueError(
            "GOOGLE_CLIENT_ID environment variable is required for Google OAuth"
        )


class GoogleAuthError(Exception):
    """Custom exception for Google authentication errors"""

    pass


def verify_google_token(token: str) -> dict[str, Any]:
    """
    Verify Google ID token and return user information

    Args:
        token: Google ID token from frontend or mobile client

    Returns:
        Dict containing user information from Google

    Raises:
        GoogleAuthError: If token verification fails
    """
    try:
        # Validate Google OAuth configuration
        validate_google_config()

        # Basic token format validation
        if not token or not isinstance(token, str):
            raise GoogleAuthError("Token is required and must be a string")

        # Check if token has the basic JWT structure (3 parts separated by dots)
        token_parts = token.split(".")
        if len(token_parts) != 3:
            raise GoogleAuthError(
                "Invalid token format: JWT token must have 3 parts separated by dots"
            )

        allowed_client_ids = get_allowed_google_client_ids()

        # Verify the token without upfront audience restriction so multi-client IDs are handled
        idinfo = id_token.verify_oauth2_token(token, requests.Request())

        # Validate that token audience matches one of the allowed client IDs
        token_aud = idinfo.get("aud")
        if token_aud not in allowed_client_ids:
            raise GoogleAuthError(
                f"Wrong audience: {token_aud} not in allowed client IDs"
            )

        if idinfo.get("iss") not in [
            "accounts.google.com",
            "https://accounts.google.com",
        ]:
            raise GoogleAuthError("Wrong issuer.")

        if idinfo.get("email_verified") is not True:
            raise GoogleAuthError("Google has not verified this email address.")

        return idinfo

    except GoogleAuthLibraryError as e:
        logger.error(f"Google library error during token verification: {str(e)}")
        raise GoogleAuthError(f"Invalid Google token: {str(e)}") from e
    except Exception as e:
        logger.error(f"Unexpected error during token verification: {str(e)}")
        raise GoogleAuthError(f"Token verification failed: {str(e)}") from e


def get_or_create_google_user(db: Session, google_user_info: dict[str, Any]) -> User:
    """
    Get existing user or create new user from Google OAuth data

    Args:
        db: Database session
        google_user_info: User information from Google

    Returns:
        User object (existing or newly created)
    """
    email = google_user_info.get("email")
    google_id = google_user_info.get("sub")  # Google's unique user ID

    if not email:
        raise GoogleAuthError("Email not provided by Google")

    # Check if user exists by email
    existing_user = db.query(User).filter(User.email == email).first()

    if existing_user:
        # Never auto-adopt an account whose email ownership was never proven:
        # an unverified local-password row may have been pre-registered by
        # another party (account pre-hijacking). Require explicit sign-in or
        # password reset first, then link Google from profile settings.
        if not existing_user.email_verified and existing_user.has_local_password:
            raise GoogleAuthError(
                "An account with this email exists but its email address has "
                "not been verified. Sign in with that account (or reset its "
                "password), then link Google from your profile settings."
            )
        # Update user's Google ID if not set
        if not existing_user.google_id:
            existing_user.google_id = google_id
        # Update name if not set and we have one from Google
        if not existing_user.name and google_user_info.get("name"):
            existing_user.name = google_user_info.get("name")
        # Always update/refresh the Google avatar URL
        if google_user_info.get("picture"):
            existing_user.google_avatar_url = google_user_info.get("picture")
        # Set email as verified only when Google asserts it is verified
        if not existing_user.email_verified:
            if google_user_info.get("email_verified") is not True:
                raise GoogleAuthError("Google has not verified this email address.")
            existing_user.email_verified = True
            existing_user.email_verified_at = datetime.now(UTC)
        db.commit()
        return existing_user

    # Check if user exists by Google ID
    existing_user = db.query(User).filter(User.google_id == google_id).first()
    if existing_user:
        # Update/refresh the Google avatar URL
        if google_user_info.get("picture"):
            existing_user.google_avatar_url = google_user_info.get("picture")
            db.commit()
        return existing_user

    # Prevent plus-addressing multi-accounts: george+foobar@gmail.com
    # delivers to the same mailbox as a registered george@gmail.com, so it
    # must not create a second account. A plus-addressed email whose base
    # has no account yet may still register.
    if find_base_email_account(db, email):
        raise GoogleAuthError(
            "An account with the base address of this email is already "
            "registered. Please sign in with that account or reset its "
            "password."
        )

    # Create new user
    # Generate username from first part of email
    username = _generate_valid_username(db, email)

    # Get profile picture URL and name if available
    picture_url = google_user_info.get("picture")
    full_name = google_user_info.get("name", "")

    # Create new user
    # Generate a random password hash for Google users (they won't use password login)
    random_password = f"google_oauth_{google_id}_{int(time.time())}"
    password_hash = get_password_hash(random_password)

    new_user = User(
        username=username,
        name=full_name,  # Store the full name from Google
        email=email,
        password_hash=password_hash,  # Required field - random password for Google users
        has_local_password=False,
        google_id=google_id,
        avatar_url=picture_url,
        google_avatar_url=picture_url,
        avatar_type=AvatarType.google,
        enabled=True,  # Google users are enabled by default
        email_verified=True,  # Google already verifies emails
        email_verified_at=datetime.now(UTC),  # Set verification timestamp
        is_admin=False,
        is_moderator=False,
    )

    try:
        db.add(new_user)
        db.commit()
        db.refresh(new_user)

        # Create default notification preferences for new user
        try:
            from app.utils import create_default_notification_preferences

            create_default_notification_preferences(new_user.id, db)
        except Exception as e:
            # Log error but don't fail user creation if preference creation fails
            import logging

            logger = logging.getLogger(__name__)
            logger.warning(
                f"Failed to create default notification preferences for Google user {new_user.id}: {e}"
            )

        # Notify admins about new Google OAuth user registration
        # Google users are auto-verified, so notify immediately
        # The notification service will check if notifications were already sent to prevent duplicates
        # Note: This is called from a sync context, but we're in an async endpoint
        # The notification will be handled by the async endpoint that calls this function
        # For now, we'll skip notification here and let the endpoint handle it
        # This avoids event loop conflicts
        pass

        return new_user
    except IntegrityError as e:
        db.rollback()
        raise GoogleAuthError(f"Failed to create user: {str(e)}") from e


def _generate_valid_username(db: Session, email: str) -> str:
    """
    Generate a valid username from the user's email address.

    Strips any content after a '+' sign to prevent multiple registrations from the same base email.
    Emails from custom (non-consumer) domains also carry the domain name,
    e.g. sales@scubafoobar.com -> sales_scubafoobar.
    If the derived username is taken, the domain-suffixed variant is tried
    (george@gmail.com -> george_gmail) and then a counter (george_gmail_1).
    Users can rename their account later from their profile.

    Args:
        db: Database session
        email: User's email address

    Returns:
        Available username string
    """
    return generate_available_username(db, email)


def authenticate_google_user(token: str, db: Session) -> str:
    """
    Authenticate user with Google OAuth and return JWT token

    Args:
        token: Google ID token
        db: Database session

    Returns:
        JWT access token
    """
    try:
        # Verify Google token
        google_user_info = verify_google_token(token)

        # Get or create user
        user = get_or_create_google_user(db, google_user_info)

        # Create JWT token
        access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"sub": user.username}, expires_delta=access_token_expires
        )

        return access_token

    except GoogleAuthError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication failed",
        )
