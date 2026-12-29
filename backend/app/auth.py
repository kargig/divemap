import logging
import os
import re
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import InvalidTokenError
from passlib.context import CryptContext
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import PersonalAccessToken, User
from app.schemas import TokenData

logger = logging.getLogger(__name__)

# Configuration
SECRET_KEY = os.getenv("SECRET_KEY", "your-secret-key-change-in-production")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))

# Password hashing with stronger configuration
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__rounds=12)

# JWT token security
security = HTTPBearer()


def validate_password_strength(password: str) -> bool:
    """Validate password strength requirements."""
    if len(password) < 8:
        return False
    if not re.search(r"[A-Z]", password):
        return False
    if not re.search(r"[a-z]", password):
        return False
    if not re.search(r"\d", password):
        return False
    if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
        return False
    return True


from app.models import Dive, DiveRoute, DiveSite, DivingCenter, OwnershipStatus


def is_trusted_contributor(db: Session, user: User, dive_site: DiveSite) -> bool:
    if user.is_admin or user.is_moderator:
        return True
    if dive_site.created_by == user.id:
        return True

    # Explicit DB counts for lightweight activity check
    dive_count = db.query(Dive).filter(Dive.user_id == user.id).count()
    site_count = db.query(DiveSite).filter(DiveSite.created_by == user.id).count()
    center_count = (
        db.query(DivingCenter)
        .filter(
            DivingCenter.owner_id == user.id,
            DivingCenter.ownership_status == OwnershipStatus.approved,
        )
        .count()
    )
    route_count = db.query(DiveRoute).filter(DiveRoute.created_by == user.id).count()

    return (dive_count + site_count + center_count + route_count) >= 1


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    # Ensure password is not longer than 72 bytes (bcrypt limitation)
    if len(password.encode("utf-8")) > 72:
        password = password[:72]
    return pwd_context.hash(password)


def authenticate_user(db: Session, username: str, password: str) -> User | None:
    # Try to find user by username first, then by email
    user = db.query(User).filter(User.username == username).first()
    if not user:
        # If not found by username, try email
        user = db.query(User).filter(User.email == username).first()

    if not user:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


def create_access_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    now = datetime.now(UTC)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=15)
    to_encode.update({"exp": expire, "iat": now})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def verify_token(token: str) -> TokenData | None:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            return None
        token_data = TokenData(username=username)
        return token_data
    except InvalidTokenError:
        return None


def verify_pat_record(token: str, db: Session) -> PersonalAccessToken | None:
    """Verify a Personal Access Token (PAT) and return the token model instance."""
    if not token.startswith("dm_pat_"):
        return None

    try:
        # Extract prefix (first 12 chars of the part after 'dm_pat_')
        token_suffix = token[7:]
        prefix = token_suffix[:12]

        # Look up tokens matching this prefix (using index)
        # We also filter for is_active here for efficiency
        matching_pats = (
            db.query(PersonalAccessToken)
            .options(joinedload(PersonalAccessToken.user))
            .filter(
                PersonalAccessToken.token_prefix == prefix,
                PersonalAccessToken.is_active == True,
            )
            .all()
        )

        if not matching_pats:
            return None

        from app.utils import normalize_datetime_to_utc, utcnow

        now = utcnow()
        for pat in matching_pats:
            # 1. Check expiration
            expires_at = normalize_datetime_to_utc(pat.expires_at)
            if expires_at and expires_at < now:
                continue

            # 2. Verify slow Bcrypt hash (only for prefix matches)
            if verify_password(token, pat.token_hash):
                if not pat.user or not pat.user.enabled:
                    return None
                # Update last used timestamp
                pat.last_used_at = now
                db.commit()
                return pat

    except Exception as e:
        logger.error(f"Error in verify_pat_record: {e}", exc_info=True)
        return None

    return None


def verify_pat(token: str, db: Session) -> User | None:
    """Verify a Personal Access Token (PAT) using efficient prefix lookup."""
    pat = verify_pat_record(token, db)
    return pat.user if pat else None


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    token = credentials.credentials

    # Try PAT first if it has the prefix
    if token.startswith("dm_pat_"):
        pat = verify_pat_record(token, db)
        if pat:
            if not pat.user or not pat.user.enabled:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="User account is disabled",
                )
            if hasattr(request, "state"):
                request.state.auth_method = "pat"
                request.state.pat_id = pat.id
                request.state.pat_name = pat.name
            return pat.user
        raise credentials_exception

    # Otherwise try JWT
    token_data = verify_token(token)
    if token_data is None:
        raise credentials_exception

    user = db.query(User).filter(User.username == token_data.username).first()
    if user is None:
        raise credentials_exception
    if not user.enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled",
        )

    if hasattr(request, "state"):
        request.state.auth_method = "jwt"
        request.state.pat_id = None
        request.state.pat_name = None

    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    if not current_user.enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="User account is disabled"
        )
    return current_user


async def get_current_admin_user(
    current_user: User = Depends(get_current_active_user),
) -> User:
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions"
        )
    return current_user


async def get_current_moderator_user(
    current_user: User = Depends(get_current_active_user),
) -> User:
    if not (current_user.is_admin or current_user.is_moderator):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions"
        )
    return current_user


async def is_admin_or_moderator(
    current_user: User = Depends(get_current_active_user),
) -> User:
    """Check if user is admin or moderator"""
    if not (current_user.is_admin or current_user.is_moderator):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions"
        )
    return current_user


# Optional bearer for endpoints that don't require authentication
async def get_optional_bearer_token(
    authorization: str | None = Header(None),
) -> str | None:
    if not authorization:
        return None
    if not authorization.startswith("Bearer "):
        return None
    return authorization[7:]  # Remove "Bearer " prefix


async def get_current_user_optional(
    request: Request,
    token: str | None = Depends(get_optional_bearer_token),
    db: Session = Depends(get_db),
) -> User | None:
    if not token:
        if hasattr(request, "state"):
            request.state.auth_method = "guest"
            request.state.pat_id = None
            request.state.pat_name = None
        return None
    try:
        # Try PAT first if it has the prefix
        if token.startswith("dm_pat_"):
            pat = verify_pat_record(token, db)
            if pat and pat.user and pat.user.enabled:
                if hasattr(request, "state"):
                    request.state.auth_method = "pat"
                    request.state.pat_id = pat.id
                    request.state.pat_name = pat.name
                return pat.user
            return None

        # Otherwise try JWT
        token_data = verify_token(token)
        if token_data is None:
            return None
        user = db.query(User).filter(User.username == token_data.username).first()
        if not user or not user.enabled:
            return None
        if hasattr(request, "state"):
            request.state.auth_method = "jwt"
            request.state.pat_id = None
            request.state.pat_name = None
        return user
    except Exception:
        return None


async def can_manage_diving_center(
    diving_center_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    """Check if user can manage a diving center (admin, moderator, owner, or manager)"""
    # Admins and moderators can manage any diving center
    if current_user.is_admin or current_user.is_moderator:
        return current_user

    # Check if user is the owner or manager of this diving center
    from app.models import DivingCenter, DivingCenterManager, OwnershipStatus

    diving_center = (
        db.query(DivingCenter).filter(DivingCenter.id == diving_center_id).first()
    )

    if not diving_center:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Diving center not found"
        )

    # Owner check
    if (
        diving_center.owner_id == current_user.id
        and diving_center.ownership_status == OwnershipStatus.approved
    ):
        return current_user

    # Manager check
    is_manager = (
        db.query(DivingCenterManager)
        .filter(
            DivingCenterManager.diving_center_id == diving_center_id,
            DivingCenterManager.user_id == current_user.id,
        )
        .first()
        is not None
    )

    if is_manager:
        return current_user

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Not enough permissions to manage this diving center",
    )


def create_can_manage_diving_center_dep(diving_center_id: int):
    """Create a dependency function for a specific diving center ID"""

    async def dependency(
        current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
    ) -> User:
        return await can_manage_diving_center(diving_center_id, current_user, db)

    return dependency
