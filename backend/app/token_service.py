import hashlib
import os
import secrets
import uuid
from datetime import timedelta
from typing import Any

import jwt
from fastapi import Request
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import AuthAuditLog, RefreshToken, User
from app.utils import utcnow


class TokenService:
    """Enhanced token service for managing access and refresh tokens"""

    def __init__(self):
        self.secret_key = os.getenv(
            "SECRET_KEY", "your-secret-key-change-in-production"
        )
        self.algorithm = os.getenv("ALGORITHM", "HS256")
        self.access_token_expire = timedelta(
            minutes=int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15"))
        )
        self.refresh_token_expire = timedelta(
            days=int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "30"))
        )
        self.enable_token_rotation = (
            os.getenv("ENABLE_TOKEN_ROTATION", "true").lower() == "true"
        )
        self.enable_audit_logging = (
            os.getenv("ENABLE_AUDIT_LOGGING", "true").lower() == "true"
        )
        self.max_active_sessions = int(os.getenv("MAX_ACTIVE_SESSIONS_PER_USER", "5"))

    def create_token_pair(
        self, user: User, request: Request, db: Session
    ) -> dict[str, Any]:
        """Create both access and refresh tokens"""
        if not user.enabled:
            raise ValueError("Cannot issue tokens for a disabled account")

        # Clean up old expired tokens
        self._cleanup_expired_tokens(user.id, db)

        # Check if user has too many active sessions
        if self._has_too_many_sessions(user.id, db):
            self._revoke_oldest_session(user.id, db)

        access_token = self.create_access_token({"sub": user.username})
        refresh_token = self.create_refresh_token(user, request, db)

        # Log successful token creation
        if self.enable_audit_logging:
            self._log_auth_action(
                db,
                user.id,
                "token_created",
                request,
                True,
                f"Created token pair for user {user.username}",
            )

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "expires_in": int(self.access_token_expire.total_seconds()),
        }

    def create_access_token(self, data: dict[str, Any]) -> str:
        """Create short-lived access token"""
        to_encode = data.copy()
        expire = utcnow() + self.access_token_expire
        to_encode.update({"exp": expire, "iat": utcnow(), "type": "access"})
        return jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)

    @staticmethod
    def _hash_token(refresh_token: str) -> str:
        return hashlib.sha256(refresh_token.encode()).hexdigest()

    def _find_active_token(
        self, refresh_token: str, db: Session
    ) -> RefreshToken | None:
        if not refresh_token or not isinstance(refresh_token, str):
            return None
        presented_hash = self._hash_token(refresh_token)
        db_token = (
            db.query(RefreshToken)
            .filter(
                RefreshToken.token_hash == presented_hash,
                RefreshToken.is_revoked == False,
                RefreshToken.expires_at > utcnow(),
            )
            .first()
        )
        if not db_token or not secrets.compare_digest(
            presented_hash, db_token.token_hash
        ):
            return None
        return db_token

    def create_refresh_token(self, user: User, request: Request, db: Session) -> str:
        """Create long-lived opaque refresh token"""
        # Clean up old expired tokens
        self._cleanup_expired_tokens(user.id, db)

        # Check if user has too many active sessions
        if self._has_too_many_sessions(user.id, db):
            self._revoke_oldest_session(user.id, db)

        token_id = str(uuid.uuid4())
        token_value = secrets.token_urlsafe(32)
        token_hash = self._hash_token(token_value)

        # Store hash in database; id remains an internal surrogate key for session listing/revocation
        refresh_token = RefreshToken(
            id=token_id,
            user_id=user.id,
            token_hash=token_hash,
            expires_at=utcnow() + self.refresh_token_expire,
            device_info=request.headers.get("User-Agent", ""),
            ip_address=request.client.host if request.client else None,
        )

        db.add(refresh_token)
        db.commit()

        return token_value

    def refresh_access_token(
        self, refresh_token: str, request: Request, db: Session
    ) -> str | None:
        """Renew access token using opaque refresh token (hash lookup)"""
        try:
            db_token = self._find_active_token(refresh_token, db)
            if not db_token:
                return None

            # Verify user and account status
            user = db.query(User).filter(User.id == db_token.user_id).first()
            if not user or not user.enabled:
                return None

            # Update last used timestamp
            db_token.last_used_at = utcnow()

            # Update user last accessed
            user.last_accessed_at = func.now()

            db.commit()

            # Log successful token refresh
            if self.enable_audit_logging:
                self._log_auth_action(
                    db,
                    user.id,
                    "token_refresh",
                    request,
                    True,
                    f"Refreshed access token for user {user.username}",
                )

            # Create new access token
            return self.create_access_token({"sub": user.username})

        except Exception as e:
            # Log failed token refresh
            if self.enable_audit_logging:
                self._log_auth_action(
                    db,
                    None,
                    "token_refresh_failed",
                    request,
                    False,
                    f"Token refresh failed: {str(e)}",
                )
            return None

    def rotate_refresh_token(
        self, old_refresh_token: str, request: Request, db: Session
    ) -> dict[str, Any] | None:
        """Atomically rotate refresh token for security"""
        try:
            db_token = self._find_active_token(old_refresh_token, db)
            if not db_token:
                return None

            user = db.query(User).filter(User.id == db_token.user_id).first()
            if not user or not user.enabled:
                return None

            # Atomically revoke old token so concurrent refreshes cannot both succeed
            revoked = (
                db.query(RefreshToken)
                .filter(
                    RefreshToken.id == db_token.id,
                    RefreshToken.is_revoked == False,
                )
                .update(
                    {"is_revoked": True, "last_used_at": utcnow()},
                    synchronize_session=False,
                )
            )
            if revoked != 1:
                db.rollback()
                return None

            user.last_accessed_at = func.now()
            db.commit()

            new_access_token = self.create_access_token({"sub": user.username})
            new_refresh_token = self.create_refresh_token(user, request, db)

            # Log token rotation
            if self.enable_audit_logging:
                self._log_auth_action(
                    db,
                    user.id,
                    "token_rotated",
                    request,
                    True,
                    f"Rotated refresh token for user {user.username}",
                )

            return {
                "access_token": new_access_token,
                "refresh_token": new_refresh_token,
                "token_type": "bearer",
                "expires_in": int(self.access_token_expire.total_seconds()),
            }
        except Exception as e:
            db.rollback()
            if self.enable_audit_logging:
                self._log_auth_action(
                    db,
                    None,
                    "token_rotation_failed",
                    request,
                    False,
                    f"Token rotation failed: {str(e)}",
                )
            return None

    def revoke_refresh_token(self, refresh_token: str, db: Session) -> bool:
        """Revoke a specific refresh token by hash lookup"""
        try:
            if not refresh_token or not isinstance(refresh_token, str):
                return False

            presented_hash = self._hash_token(refresh_token)
            db_token = (
                db.query(RefreshToken)
                .filter(RefreshToken.token_hash == presented_hash)
                .first()
            )

            if not db_token or not secrets.compare_digest(
                presented_hash, db_token.token_hash
            ):
                return False

            db_token.is_revoked = True
            db.commit()
            return True
        except Exception:
            return False

    def revoke_all_user_tokens(self, user_id: int, db: Session) -> bool:
        """Revoke all refresh tokens for a user"""
        try:
            db.query(RefreshToken).filter(
                RefreshToken.user_id == user_id, RefreshToken.is_revoked == False
            ).update({"is_revoked": True})
            db.commit()
            return True
        except Exception:
            return False

    def _cleanup_expired_tokens(self, user_id: int, db: Session):
        """Remove expired tokens for a user"""
        try:
            db.query(RefreshToken).filter(
                RefreshToken.user_id == user_id,
                RefreshToken.expires_at < utcnow(),
            ).delete()
            db.commit()
        except Exception:
            pass

    def _has_too_many_sessions(self, user_id: int, db: Session) -> bool:
        """Check if user has too many active sessions"""
        try:
            active_count = (
                db.query(RefreshToken)
                .filter(
                    RefreshToken.user_id == user_id,
                    RefreshToken.is_revoked == False,
                    RefreshToken.expires_at > utcnow(),
                )
                .count()
            )
            return active_count >= self.max_active_sessions
        except Exception:
            return False

    def _revoke_oldest_session(self, user_id: int, db: Session):
        """Revoke the oldest active session for a user"""
        try:
            oldest_token = (
                db.query(RefreshToken)
                .filter(
                    RefreshToken.user_id == user_id,
                    RefreshToken.is_revoked == False,
                    RefreshToken.expires_at > utcnow(),
                )
                .order_by(RefreshToken.created_at.asc())
                .first()
            )

            if oldest_token:
                oldest_token.is_revoked = True
                db.commit()
        except Exception:
            pass

    def _log_auth_action(
        self,
        db: Session,
        user_id: int | None,
        action: str,
        request: Request,
        success: bool,
        details: str,
    ):
        """Log authentication actions for audit purposes"""
        try:
            log_entry = AuthAuditLog(
                user_id=user_id,
                action=action,
                ip_address=request.client.host if request.client else None,
                user_agent=request.headers.get("User-Agent"),
                timestamp=utcnow(),
                success=success,
                details=details,
            )
            db.add(log_entry)
            db.commit()
        except Exception:
            # Don't fail if logging fails
            pass


# Global instance
token_service = TokenService()
