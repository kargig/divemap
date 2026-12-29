import base64
import json
import re
import secrets
import uuid

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from pydantic import BaseModel, Field
from sqlalchemy import desc, distinct, extract, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.apple_auth import (
    AppleAuthError,
    is_apple_auth_configured,
    verify_apple_token,
)
from app.auth import (
    get_current_active_user,
    get_current_admin_user,
    get_current_user_optional,
    get_password_hash,
    verify_password,
)
from app.database import get_db
from app.facebook_auth import (
    FacebookAuthError,
    is_facebook_auth_configured,
    verify_facebook_token,
)
from app.limiter import skip_rate_limit_for_admin
from app.models import (
    ApiKey,
    AuthAuditLog,
    CenterComment,
    Dive,
    DiveBuddy,
    DiveSite,
    DiveSiteList,
    DiveSiteListItem,
    DiveSiteTag,
    DivingCenter,
    PersonalAccessToken,
    RefreshToken,
    SiteComment,
    SiteRating,
    User,
    UserSocialLink,
)
from app.schemas import (
    AdvancedAnalyticsResponse,
    ApiKeyCreate,
    ApiKeyCreateResponse,
    ApiKeyResponse,
    ApiKeyUpdate,
    AppleLinkRequest,
    AvatarType,
    AvatarUpdate,
    CertificationStats,
    DivingStatsResponse,
    MyCommentsListResponse,
    MyRatingsListResponse,
    PasswordChangeRequest,
    PATCreate,
    PATCreateResponse,
    PATResponse,
    UserCreateAdmin,
    UserDiveSiteListResponse,
    UserListResponse,
    UserProfileStats,
    UserPublicProfileResponse,
    UserResponse,
    UserSearchResponse,
    UserSocialLinkCreate,
    UserSocialLinkResponse,
    UserUpdate,
    UserUpdateAdmin,
    VisitedDiveSiteResponse,
)
from app.services.image_processing import image_processing
from app.services.nitrox_service import is_instructor_certification
from app.services.r2_storage_service import r2_storage
from app.utils import (
    RESERVED_USERNAMES,
    get_client_ip,
    get_dive_site_slug,
    populate_avatar_full_url,
    utcnow,
)

router = APIRouter()


def calculate_certification_stats(certifications) -> CertificationStats | None:
    if not certifications:
        return None

    max_depth_val = 0.0
    max_depth_str = None
    all_gases = set()
    all_tanks = set()
    max_deco_minutes = -1
    max_deco_str = None
    is_unlimited_deco = False

    max_nitrox = 21  # Default to Air
    max_trimix = None  # None means no trimix
    max_stages = 0

    # Keywords to look for (naive normalization)
    gas_keywords = ["Trimix", "Helitrox", "Helium", "Oxygen", "Nitrox", "Air"]
    tank_keywords = [
        "CCR",
        "Rebreather",
        "Double",
        "Twinset",
        "Sidemount",
        "Stage",
        "Pony",
        "Single",
    ]

    for user_cert in certifications:
        cert_level = user_cert.certification_level_link
        if not cert_level:
            continue

        # Max Depth
        if cert_level.max_depth:
            # Extract all numbers preceding 'm'
            matches = re.findall(r"(\d+(?:\.\d+)?)m", cert_level.max_depth)
            if matches:
                # Take the largest value found in the string
                local_max = max(float(m) for m in matches)
                if local_max > max_depth_val:
                    max_depth_val = local_max
                    max_depth_str = cert_level.max_depth
            elif "Beyond" in cert_level.max_depth:
                # Fallback for "Beyond Xm" if regex failed or to handle specific cases
                # But the regex above (\d+)m should catch "65m" in "Beyond 65m"
                pass

        # Gases
        if cert_level.gases:
            val = cert_level.gases
            # Check for keywords
            for kw in gas_keywords:
                if kw.lower() in val.lower():
                    # Normalize to capitalized keyword
                    all_gases.add(kw)

            # Nitrox / O2 Calculation
            if "Oxygen" in val or "O2" in val or "100%" in val:
                max_nitrox = 100
            elif "Nitrox" in val:
                # Look for percentage
                matches = re.findall(r"(\d+)%", val)
                if matches:
                    local_max = max(int(m) for m in matches)
                    if local_max > max_nitrox:
                        max_nitrox = local_max
                elif (
                    max_nitrox < 40
                ):  # Default assumption for "Nitrox" without % is usually EAN40 max for recreational
                    max_nitrox = 40

            # Trimix Calculation
            if "Trimix" in val or "Helitrox" in val or "Triox" in val:
                # Check for Hypoxic vs Normoxic
                if "Hypoxic" in val:
                    max_trimix = "Hypoxic"
                elif "Normoxic" in val or "Triox" in val or "Helitrox" in val:
                    if max_trimix != "Hypoxic":  # Hypoxic is "higher" level
                        max_trimix = "Normoxic"
                else:
                    if max_trimix is None:
                        max_trimix = "Trimix"

        # Instructor level check: de facto Nitrox 40 qualified under SSI / ISO 24802
        is_inst = False
        if getattr(cert_level, "name", None) and is_instructor_certification(
            cert_level.name
        ):
            is_inst = True
        elif hasattr(user_cert, "certification_level") and is_instructor_certification(
            user_cert.certification_level
        ):
            is_inst = True

        if is_inst:
            all_gases.add("Nitrox")
            if max_nitrox < 40:
                max_nitrox = 40

        # Tanks & Stages
        if cert_level.tanks:
            val = cert_level.tanks
            for kw in tank_keywords:
                if kw.lower() in val.lower():
                    if kw == "Twinset":
                        kw = "Double"  # Normalize
                    if kw == "Rebreather":
                        kw = "CCR"  # Normalize
                    all_tanks.add(kw)

            # Count stages
            # Look for "X stages" or "X+ stages"
            stage_matches = re.findall(r"(\d+)\+?\s*stages?", val.lower())
            if stage_matches:
                local_stages = max(int(m) for m in stage_matches)
                if local_stages > max_stages:
                    max_stages = local_stages
            elif "stage" in val.lower():  # Single "stage" mentioned without number
                if max_stages < 1:
                    max_stages = 1

        # Deco Time
        val = cert_level.deco_time_limit
        if val:
            if "Unlimited" in val:
                is_unlimited_deco = True
                max_deco_str = val
            elif not is_unlimited_deco:
                # Extract minutes
                matches = re.findall(r"(\d+)\s*minutes?", val)
                if matches:
                    local_minutes = max(int(m) for m in matches)
                    if local_minutes > max_deco_minutes:
                        max_deco_minutes = local_minutes
                        max_deco_str = val
                elif "No decompression" in val and max_deco_minutes == -1:
                    if max_deco_str is None:
                        max_deco_str = val

    # Sort sets to lists
    # Custom sort for gases: Trimix > Helitrox > Oxygen > Nitrox > Air
    gas_order = {
        k: i
        for i, k in enumerate(
            ["Trimix", "Helitrox", "Helium", "Oxygen", "Nitrox", "Air"]
        )
    }
    sorted_gases = sorted(list(all_gases), key=lambda x: gas_order.get(x, 99))

    # Custom sort for tanks: CCR > Double > Sidemount > Stage > Pony > Single
    tank_order = {
        k: i
        for i, k in enumerate(["CCR", "Double", "Sidemount", "Stage", "Pony", "Single"])
    }
    sorted_tanks = sorted(list(all_tanks), key=lambda x: tank_order.get(x, 99))

    return CertificationStats(
        max_depth=max_depth_val if max_depth_val > 0 else None,
        max_depth_str=max_depth_str,
        best_gases=sorted_gases,
        largest_tanks=sorted_tanks,
        max_deco_time=max_deco_str,
        max_nitrox_pct=max_nitrox,
        max_trimix_pct=max_trimix,
        max_stages=max_stages,
    )


# Admin user management endpoints - must be defined before regular routes
@router.get("/admin/users", response_model=list[UserListResponse])
async def list_all_users(
    response: Response,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
    search: str | None = Query(
        None, max_length=200, description="Unified search across username and email"
    ),
    is_admin: bool | None = Query(None, description="Filter by admin role"),
    is_moderator: bool | None = Query(None, description="Filter by moderator role"),
    enabled: bool | None = Query(None, description="Filter by enabled status"),
    email_verified: bool | None = Query(
        None, description="Filter by email verified status"
    ),
    sort_by: str | None = Query(
        None,
        description="Sort field (id, username, email, created_at, is_admin, enabled, email_verified)",
    ),
    sort_order: str | None = Query("asc", description="Sort order (asc/desc)"),
    page: int = Query(1, ge=1, description="Page number (1-based)"),
    page_size: int = Query(25, description="Page size (25, 50, 100, or 1000)"),
):
    """List all users (admin only) with pagination, sorting, search, and filters"""
    # Validate page_size
    valid_page_sizes = [1, 3, 5, 10, 15, 20, 25, 50, 100, 250, 1000]
    if page_size not in valid_page_sizes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"page_size must be one of: {', '.join(map(str, valid_page_sizes))}",
        )

    # Build query
    query = db.query(User)

    # Apply search filter
    if search:
        search_term = f"%{search.strip()}%"
        query = query.filter(
            or_(User.username.ilike(search_term), User.email.ilike(search_term))
        )

    # Apply filters
    if is_admin is not None:
        query = query.filter(User.is_admin == is_admin)

    if is_moderator is not None:
        query = query.filter(User.is_moderator == is_moderator)

    if enabled is not None:
        query = query.filter(User.enabled == enabled)

    if email_verified is not None:
        query = query.filter(User.email_verified == email_verified)

    # Apply sorting
    if sort_by:
        valid_sort_fields = {
            "id",
            "username",
            "email",
            "created_at",
            "is_admin",
            "enabled",
            "email_verified",
            "last_accessed_at",
        }
        if sort_by not in valid_sort_fields:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid sort_by field. Must be one of: {', '.join(valid_sort_fields)}",
            )

        if sort_order not in ["asc", "desc"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="sort_order must be 'asc' or 'desc'",
            )

        # Map sort fields to database columns
        if sort_by == "id":
            sort_field = User.id
        elif sort_by == "username":
            sort_field = func.lower(User.username)
        elif sort_by == "email":
            sort_field = func.lower(User.email)
        elif sort_by == "created_at":
            sort_field = User.created_at
        elif sort_by == "is_admin":
            sort_field = User.is_admin
        elif sort_by == "enabled":
            sort_field = User.enabled
        elif sort_by == "email_verified":
            sort_field = User.email_verified
        elif sort_by == "last_accessed_at":
            sort_field = User.last_accessed_at

        if sort_order == "desc":
            query = query.order_by(sort_field.desc())
        else:
            query = query.order_by(sort_field.asc())
    else:
        # Default sorting by id
        query = query.order_by(User.id.asc())

    # Get total count before pagination
    total_count = query.count()

    # Calculate pagination
    offset = (page - 1) * page_size
    total_pages = (total_count + page_size - 1) // page_size
    has_next_page = page < total_pages
    has_prev_page = page > 1

    # Apply pagination
    users = query.offset(offset).limit(page_size).all()

    user_list = []
    for user in users:
        dict_val = UserListResponse.model_validate(user).model_dump()
        user_list.append(populate_avatar_full_url(user, dict_val))

    # Pagination metadata goes into headers; the body is serialized through
    # response_model (list[UserListResponse]) + the default response class.
    response.headers["X-Total-Count"] = str(total_count)
    response.headers["X-Total-Pages"] = str(total_pages)
    response.headers["X-Current-Page"] = str(page)
    response.headers["X-Page-Size"] = str(page_size)
    response.headers["X-Has-Next-Page"] = str(has_next_page).lower()
    response.headers["X-Has-Prev-Page"] = str(has_prev_page).lower()

    return user_list


@router.post("/admin/users", response_model=UserListResponse)
async def create_user(
    user_data: UserCreateAdmin,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Create a new user (admin only)"""
    # Check if user already exists
    existing_user = (
        db.query(User)
        .filter((User.username == user_data.username) | (User.email == user_data.email))
        .first()
    )

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username or email already registered",
        )

    # Create new user
    hashed_password = get_password_hash(user_data.password)
    db_user = User(
        username=user_data.username,
        email=user_data.email,
        password_hash=hashed_password,
        has_local_password=True,
        is_admin=user_data.is_admin,
        is_moderator=user_data.is_moderator,
        enabled=user_data.enabled,
        email_verified=user_data.email_verified,
    )

    if user_data.email_verified:
        db_user.email_verified_at = utcnow()

    db.add(db_user)
    db.commit()
    db.refresh(db_user)

    # Create default notification preferences for new user
    try:
        from app.utils import create_default_notification_preferences

        create_default_notification_preferences(db_user.id, db)
    except Exception as e:
        # Log error but don't fail user creation if preference creation fails
        import logging

        logger = logging.getLogger(__name__)
        logger.warning(
            f"Failed to create default notification preferences for user {db_user.id}: {e}"
        )

    response_dict = UserListResponse.model_validate(db_user).model_dump()
    return populate_avatar_full_url(db_user, response_dict)


@router.put("/admin/users/{user_id}", response_model=UserListResponse)
async def update_user(
    user_id: int,
    user_update: UserUpdateAdmin,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Update a user (admin only)"""
    db_user = db.query(User).filter(User.id == user_id).first()

    if not db_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    # Update only provided fields
    update_data = user_update.model_dump(exclude_unset=True)

    # Handle password update separately
    if "password" in update_data:
        password = update_data.pop("password")
        db_user.password_hash = get_password_hash(password)
        db_user.has_local_password = True

    # Handle email_verified specifically to update email_verified_at
    if "email_verified" in update_data:
        new_verified_status = update_data["email_verified"]
        if new_verified_status and not db_user.email_verified:
            db_user.email_verified_at = utcnow()
        elif not new_verified_status:
            db_user.email_verified_at = None

    was_enabled = db_user.enabled
    for field, value in update_data.items():
        setattr(db_user, field, value)

    if was_enabled and not db_user.enabled:
        db.query(RefreshToken).filter(
            RefreshToken.user_id == db_user.id, RefreshToken.is_revoked == False
        ).update({"is_revoked": True})
        db.query(PersonalAccessToken).filter(
            PersonalAccessToken.user_id == db_user.id,
            PersonalAccessToken.is_active == True,
        ).update({"is_active": False})

    db.commit()
    db.refresh(db_user)

    response_dict = UserListResponse.model_validate(db_user).model_dump()
    return populate_avatar_full_url(db_user, response_dict)


@router.delete("/admin/users/{user_id}")
async def delete_user(
    user_id: int,
    force: bool = Query(False, description="Hard delete (admin only)"),
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Delete a user (admin only)"""
    db_user = db.query(User).filter(User.id == user_id).first()

    if not db_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    # Prevent admin from deleting themselves
    if db_user.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete your own account",
        )

    if force:
        # Delete related email verification tokens first to avoid foreign key issues
        from app.models import EmailVerificationToken

        db.query(EmailVerificationToken).filter(
            EmailVerificationToken.user_id == db_user.id
        ).delete()

        db.delete(db_user)
        message = "User permanently deleted"
    else:
        db_user.deleted_at = utcnow()
        db_user.enabled = False
        db.query(RefreshToken).filter(
            RefreshToken.user_id == db_user.id, RefreshToken.is_revoked == False
        ).update({"is_revoked": True})
        db.query(PersonalAccessToken).filter(
            PersonalAccessToken.user_id == db_user.id,
            PersonalAccessToken.is_active == True,
        ).update({"is_active": False})
        message = "User archived successfully"

    db.commit()

    return {"message": message}


@router.post("/admin/users/{user_id}/restore")
async def restore_user(
    user_id: int,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Restore an archived user (admin only)"""
    db_user = db.query(User).filter(User.id == user_id).first()

    if not db_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    if db_user.deleted_at is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="User is not archived"
        )

    db_user.deleted_at = None
    db_user.enabled = True
    db.commit()

    return {"message": "User restored successfully"}


# Regular user endpoints
@router.delete("/me")
async def delete_current_user(
    current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)
):
    """Archive current user account (soft delete)"""
    current_user.deleted_at = utcnow()
    current_user.enabled = False
    db.query(RefreshToken).filter(
        RefreshToken.user_id == current_user.id, RefreshToken.is_revoked == False
    ).update({"is_revoked": True})
    db.query(PersonalAccessToken).filter(
        PersonalAccessToken.user_id == current_user.id,
        PersonalAccessToken.is_active == True,
    ).update({"is_active": False})
    db.commit()
    return {"message": "Account archived successfully"}


@router.put("/me", response_model=UserResponse)
async def update_current_user_profile(
    user_update: UserUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    import logging

    logger = logging.getLogger(__name__)

    # Update only provided fields
    update_data = user_update.model_dump(exclude_unset=True)
    email_upgraded = False

    # Handle username update separately to enforce uniqueness and restrictions
    if "username" in update_data:
        new_username = update_data["username"]
        # Skip validation if it's the same username
        if new_username != current_user.username:
            # 1. Blacklist Check
            if new_username.lower() in RESERVED_USERNAMES:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="This username is reserved and cannot be used.",
                )
            # 2. Uniqueness Check
            existing_user = db.query(User).filter(User.username == new_username).first()
            if existing_user:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Username already registered",
                )

    # Allow upgrading synthetic social emails to a real address only.
    # For normal accounts, ignore email in the payload (immutable).
    if "email" in update_data:
        new_email = update_data.pop("email")
        if new_email != current_user.email:
            is_synthetic = bool(
                current_user.email and current_user.email.endswith(".invalid")
            )
            if is_synthetic:
                existing_email = db.query(User).filter(User.email == new_email).first()
                if existing_email:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Email already registered",
                    )
                current_user.email = new_email
                current_user.email_verified = False
                current_user.email_verified_at = None
                current_user.email_notifications_opted_out = False
                email_upgraded = True

    # Handle password update separately
    current_password = update_data.pop("current_password", None)
    if "password" in update_data:
        password = update_data.pop("password")
        if current_user.has_local_password and (
            not current_password
            or not verify_password(current_password, current_user.password_hash)
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect",
            )
        current_user.password_hash = get_password_hash(password)
        current_user.has_local_password = True
        db.query(RefreshToken).filter(
            RefreshToken.user_id == current_user.id, RefreshToken.is_revoked == False
        ).update({"is_revoked": True})

    for field, value in update_data.items():
        setattr(current_user, field, value)

    db.commit()
    db.refresh(current_user)

    if email_upgraded:
        try:
            from app.services.email_service import EmailService
            from app.services.email_verification_service import (
                email_verification_service,
            )

            verification_token_obj = (
                email_verification_service.create_verification_token(
                    current_user.id, db
                )
            )
            EmailService().send_verification_email(
                current_user.email, verification_token_obj.token
            )
        except Exception as e:
            logger.warning(
                f"Failed to send verification email after upgrade for user {current_user.id}: {e}"
            )

    response_dict = UserResponse.model_validate(current_user).model_dump()
    return populate_avatar_full_url(current_user, response_dict)


@router.post("/me/change-password")
async def change_password(
    password_change: PasswordChangeRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Change user password"""
    # Verify current password
    if not verify_password(
        password_change.current_password, current_user.password_hash
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )

    # Update password and revoke all existing refresh tokens
    current_user.password_hash = get_password_hash(password_change.new_password)
    current_user.has_local_password = True
    db.query(RefreshToken).filter(
        RefreshToken.user_id == current_user.id, RefreshToken.is_revoked == False
    ).update({"is_revoked": True})
    db.commit()

    return {"message": "Password changed successfully"}


@router.post("/me/social-links", response_model=UserSocialLinkResponse)
async def add_social_link(
    link_data: UserSocialLinkCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Add or update a social media link for the current user."""
    # Check if link for this platform already exists
    existing_link = (
        db.query(UserSocialLink)
        .filter(
            UserSocialLink.user_id == current_user.id,
            UserSocialLink.platform == link_data.platform,
        )
        .first()
    )

    if existing_link:
        # Update existing link
        existing_link.url = link_data.url
        db.commit()
        db.refresh(existing_link)
        return existing_link
    else:
        # Create new link
        new_link = UserSocialLink(
            user_id=current_user.id, platform=link_data.platform, url=link_data.url
        )
        db.add(new_link)
        db.commit()
        db.refresh(new_link)
        return new_link


@router.delete("/me/social-links/{platform}")
async def remove_social_link(
    platform: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Remove a social media link for the current user."""
    link = (
        db.query(UserSocialLink)
        .filter(
            UserSocialLink.user_id == current_user.id,
            UserSocialLink.platform == platform,
        )
        .first()
    )

    if not link:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Social link not found"
        )

    db.delete(link)
    db.commit()
    return {"message": "Social link removed successfully"}


@router.get("/search", response_model=list[UserSearchResponse])
@skip_rate_limit_for_admin("60/minute")
async def search_users(
    request: Request,
    query: str = Query(
        ...,
        min_length=1,
        max_length=100,
        description="Search term for username or name (max 100 characters)",
    ),
    limit: int = Query(25, ge=1, le=100, description="Maximum number of results"),
    include_self: bool = Query(
        False, description="Include current user in results (useful for filtering)"
    ),
    current_user: User | None = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Search for users by username or name. Only returns users with buddy_visibility='public' and enabled=True.
    By default excludes the current user from results, but can include with include_self=True."""
    if not current_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required"
        )

    # Search for users matching query in username or name
    # Only include users with buddy_visibility='public' and enabled=True
    # Exclude current user unless include_self=True
    # When include_self=True, include current user regardless of buddy_visibility
    search_term = f"%{query.strip()}%"

    if include_self:
        # When including self, we need to handle current user separately
        # Current user should be included even if buddy_visibility is not 'public'
        # Other users still need buddy_visibility='public'
        from sqlalchemy import and_

        query_filter = db.query(User).filter(
            User.enabled == True,
            or_(
                and_(
                    User.id == current_user.id,
                    or_(User.username.ilike(search_term), User.name.ilike(search_term)),
                ),
                and_(
                    User.buddy_visibility == "public",
                    User.id != current_user.id,
                    or_(User.username.ilike(search_term), User.name.ilike(search_term)),
                ),
            ),
        )
    else:
        # Default behavior: exclude current user and require buddy_visibility='public'
        query_filter = db.query(User).filter(
            User.enabled == True,
            User.buddy_visibility == "public",
            User.id != current_user.id,
            or_(User.username.ilike(search_term), User.name.ilike(search_term)),
        )

    users = query_filter.limit(limit).all()

    result = []
    for user in users:
        dict_val = UserSearchResponse.model_validate(user).model_dump()
        result.append(populate_avatar_full_url(user, dict_val))

    return result


@router.get("/{username}/public", response_model=UserPublicProfileResponse)
@skip_rate_limit_for_admin("60/minute")
async def get_user_public_profile(
    request: Request, username: str, db: Session = Depends(get_db)
):
    """Get public profile information for a user by username"""
    # Find user by username
    user = (
        db.query(User).filter(User.username == username, User.enabled == True).first()
    )

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    # Calculate user statistics for profile display
    # These queries are optimized with scalar() for single-value results

    # Rating and comment statistics
    dive_sites_rated = (
        db.query(func.count(SiteRating.id))
        .filter(SiteRating.user_id == user.id)
        .scalar()
    )

    site_comments_count = (
        db.query(func.count(SiteComment.id))
        .filter(SiteComment.user_id == user.id)
        .scalar()
    )

    center_comments_count = (
        db.query(func.count(CenterComment.id))
        .filter(CenterComment.user_id == user.id)
        .scalar()
    )

    # Total comments includes both dive site and diving center comments
    comments_posted = (site_comments_count or 0) + (center_comments_count or 0)

    # Content creation statistics
    dive_sites_created = (
        db.query(func.count(DiveSite.id))
        .filter(DiveSite.created_by == user.id)
        .scalar()
    )

    dives_created = (
        db.query(func.count(Dive.id)).filter(Dive.user_id == user.id).scalar()
    )

    diving_centers_owned = (
        db.query(func.count(DivingCenter.id))
        .filter(DivingCenter.owner_id == user.id)
        .scalar()
    )

    # Rating count is the same as dive_sites_rated (for consistency in stats display)
    site_ratings_count = dive_sites_rated or 0

    # User's claimed total dives (from their profile)
    total_dives_claimed = user.number_of_dives or 0

    # Count dives where this user is a buddy (not the owner)
    buddy_dives_count = (
        db.query(func.count(DiveBuddy.id)).filter(DiveBuddy.user_id == user.id).scalar()
    )

    # Calculate count of unique visited dive sites
    unique_dive_sites_logged = (
        db.query(func.count(distinct(Dive.dive_site_id)))
        .filter(Dive.user_id == user.id, Dive.dive_site_id.isnot(None))
        .scalar()
        or 0
    )

    # Calculate count of unique visited countries
    countries_visited_count = (
        db.query(func.count(distinct(DiveSite.country)))
        .join(Dive, Dive.dive_site_id == DiveSite.id)
        .filter(
            Dive.user_id == user.id,
            Dive.is_private == False,
            DiveSite.country.isnot(None),
            DiveSite.country != "",
        )
        .scalar()
        or 0
    )

    # Leaderboard and gamification data
    from app.routers.leaderboard import get_user_leaderboard_data

    total_points, leaderboard_rank = get_user_leaderboard_data(db, user.id)

    # Create stats object
    stats = UserProfileStats(
        dive_sites_rated=dive_sites_rated or 0,
        comments_posted=comments_posted or 0,
        dive_sites_created=dive_sites_created or 0,
        dives_created=dives_created or 0,
        diving_centers_owned=diving_centers_owned or 0,
        site_comments_count=site_comments_count or 0,
        site_ratings_count=site_ratings_count or 0,
        total_dives_claimed=total_dives_claimed,
        buddy_dives_count=buddy_dives_count or 0,
        unique_dive_sites_logged=unique_dive_sites_logged,
        countries_visited_count=countries_visited_count,
        total_points=total_points,
        leaderboard_rank=leaderboard_rank,
    )

    # Filter active certifications for public profile
    active_certifications = [cert for cert in user.certifications if cert.is_active]

    # Calculate certification stats using only active certifications
    cert_stats = calculate_certification_stats(active_certifications)

    # Calculate diving logbook stats
    from datetime import timedelta

    # 2. Max Depth, Longest Dive, TBT
    # first() on an aggregate query returns a Row object with the values
    stats_row = (
        db.query(
            func.max(Dive.max_depth).label("max_depth"),
            func.max(Dive.duration).label("longest_dive_minutes"),
            func.sum(Dive.duration).label("total_bottom_time_minutes"),
        )
        .filter(Dive.user_id == user.id, Dive.is_private == False)
        .first()
    )

    # 3. Favorite Dive Sites (Top 3)
    favorite_sites_query = (
        db.query(
            DiveSite.id,
            DiveSite.name,
            DiveSite.country,
            DiveSite.region,
            func.count(Dive.id).label("visit_count"),
        )
        .join(Dive, Dive.dive_site_id == DiveSite.id)
        .filter(Dive.user_id == user.id, Dive.is_private == False)
        .group_by(DiveSite.id, DiveSite.name, DiveSite.country, DiveSite.region)
        .order_by(desc(func.count(Dive.id)))
        .limit(3)
        .all()
    )

    favorite_sites = [
        {
            "id": site.id,
            "name": site.name,
            "visit_count": site.visit_count,
            "country": site.country,
            "region": site.region,
            "slug": get_dive_site_slug(site),
        }
        for site in favorite_sites_query
    ]

    # 4. Activity Heatmap (Last 365 days)
    # Get dives from the last year
    one_year_ago = utcnow().date() - timedelta(days=365)

    heatmap_query = (
        db.query(Dive.dive_date, func.count(Dive.id).label("dive_count"))
        .filter(
            Dive.user_id == user.id,
            Dive.is_private == False,
            Dive.dive_date >= one_year_ago,
        )
        .group_by(Dive.dive_date)
        .all()
    )

    activity_heatmap = {
        date_obj.strftime("%Y-%m-%d"): count
        for date_obj, count in heatmap_query
        if date_obj
    }

    # 5. Most Active Month (All time)
    year_expr = extract("year", Dive.dive_date)
    month_expr = extract("month", Dive.dive_date)
    most_active_month_query = (
        db.query(
            year_expr.label("year"),
            month_expr.label("month"),
            func.count(Dive.id).label("dive_count"),
        )
        .filter(Dive.user_id == user.id, Dive.is_private == False)
        .group_by(year_expr, month_expr)
        .order_by(desc(func.count(Dive.id)))
        .first()
    )

    most_active_month = None
    if most_active_month_query:
        import calendar

        month_name = calendar.month_name[int(most_active_month_query.month)]
        most_active_month = f"{month_name} {int(most_active_month_query.year)} ({most_active_month_query.dive_count} dives)"

    # 6. Suit/Gear Preferences
    suit_query = (
        db.query(Dive.suit_type, func.count(Dive.id).label("count"))
        .filter(
            Dive.user_id == user.id,
            Dive.is_private == False,
            Dive.suit_type.isnot(None),
        )
        .group_by(Dive.suit_type)
        .all()
    )

    suit_preferences = {}
    for suit_type, count in suit_query:
        if suit_type:
            # Handle both Enum members and strings
            key = suit_type.value if hasattr(suit_type, "value") else str(suit_type)
            suit_preferences[key] = count

    # 7. Gear Preferences (Singles vs Doubles vs Doubles+Stage)
    gear_query = (
        db.query(Dive.gas_bottles_used)
        .filter(
            Dive.user_id == user.id,
            Dive.is_private == False,
            Dive.gas_bottles_used.isnot(None),
        )
        .all()
    )

    gear_preferences = {
        "Singles": 0,
        "Doubles": 0,
        "Doubles + Stage": 0,
        "Singles + Stage": 0,
    }

    def is_doubles_check(name):
        if not name:
            return False
        n = str(name).lower()
        # Explicit names
        if "double" in n or "twin" in n or n.startswith("d"):
            return True
        # Volumes that are definitely doubles (14=2x7, 16=2x8, 20=2x10, 24=2x12, 30=2x15)
        if n in ["14", "16", "20", "24", "30"]:
            return True
        return False

    for (gear_str,) in gear_query:
        if not gear_str:
            continue

        try:
            # Check for structured JSON
            if gear_str.startswith("{"):
                import json

                data = json.loads(gear_str)
                if data.get("mode") == "structured":
                    back_gas = data.get("back_gas", {})
                    tank_name = back_gas.get("tank", "")
                    stages = data.get("stages", [])

                    is_doubles = is_doubles_check(tank_name)

                    if is_doubles:
                        if stages:
                            gear_preferences["Doubles + Stage"] += 1
                        else:
                            gear_preferences["Doubles"] += 1
                    else:
                        if stages:
                            gear_preferences["Singles + Stage"] += 1
                        else:
                            gear_preferences["Singles"] += 1
                    continue
        except Exception:
            pass

        # Fallback for simple string format
        lower_gear = gear_str.lower()
        is_doubles = is_doubles_check(lower_gear)
        has_stage = "stage" in lower_gear or "+" in lower_gear

        if is_doubles:
            if has_stage:
                gear_preferences["Doubles + Stage"] += 1
            else:
                gear_preferences["Doubles"] += 1
        else:
            if has_stage:
                gear_preferences["Singles + Stage"] += 1
            else:
                gear_preferences["Singles"] += 1

    # Remove empty categories
    gear_preferences = {k: v for k, v in gear_preferences.items() if v > 0}

    diving_stats = DivingStatsResponse(
        max_depth=float(stats_row.max_depth)
        if stats_row and stats_row.max_depth
        else None,
        longest_dive_minutes=int(stats_row.longest_dive_minutes)
        if stats_row and stats_row.longest_dive_minutes
        else None,
        total_bottom_time_minutes=int(stats_row.total_bottom_time_minutes)
        if stats_row and stats_row.total_bottom_time_minutes
        else None,
        most_active_month=most_active_month,
        favorite_sites=favorite_sites,
        activity_heatmap=activity_heatmap,
        suit_preferences=suit_preferences,
        gear_preferences=gear_preferences,
    )

    # Create response object
    response_dict = UserPublicProfileResponse(
        id=user.id,
        username=user.username,
        avatar_url=user.avatar_url,
        avatar_type=user.avatar_type or AvatarType.google,
        is_admin=user.is_admin,
        is_moderator=user.is_moderator,
        number_of_dives=user.number_of_dives,
        member_since=user.created_at,
        certifications=active_certifications,
        social_links=user.social_links,
        stats=stats,
        certification_stats=cert_stats,
        diving_stats=diving_stats,
    ).model_dump()

    return populate_avatar_full_url(user, response_dict)


@router.get("/{username}/lists", response_model=list[UserDiveSiteListResponse])
@skip_rate_limit_for_admin("60/minute")
async def get_user_public_lists(
    request: Request,
    username: str,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user_optional),
):
    """Get all public lists for a specific user (Option A delegation)"""
    user = (
        db.query(User).filter(User.username == username, User.enabled == True).first()
    )
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    from app.routers.lists import ensure_default_lists, sanitize_list_for_response

    ensure_default_lists(db, user.id)

    from app.models import DiveSiteListCollaborator

    # Subquery to find list IDs where this profile user is a collaborator and show_on_profile is True
    collab_list_ids_stmt = select(DiveSiteListCollaborator.list_id).where(
        DiveSiteListCollaborator.user_id == user.id,
        DiveSiteListCollaborator.show_on_profile == True,
    )

    # Query public lists owned by the user, or public lists where the user is a collaborator
    query = db.query(DiveSiteList).filter(
        DiveSiteList.is_public == True,
        or_(
            (DiveSiteList.user_id == user.id) & (DiveSiteList.show_on_profile == True),
            DiveSiteList.id.in_(collab_list_ids_stmt),
        ),
    )

    lists = query.options(
        joinedload(DiveSiteList.items)
        .joinedload(DiveSiteListItem.dive_site)
        .options(selectinload(DiveSite.tags).joinedload(DiveSiteTag.tag)),
        joinedload(DiveSiteList.collaborators).joinedload(
            DiveSiteListCollaborator.user
        ),
        joinedload(DiveSiteList.user),
    ).all()

    for lst in lists:
        lst.username = lst.user.username if lst.user else "unknown"
        lst.is_collaborator = lst.user_id != user.id
        lst.role = "owner" if lst.user_id == user.id else "editor"
        sanitize_list_for_response(lst)
    return lists


@router.get("/{username}/visited-sites", response_model=list[VisitedDiveSiteResponse])
@skip_rate_limit_for_admin("60/minute")
async def get_user_visited_sites(
    request: Request,
    username: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get unique dive sites visited/logged by the user, with visit count (Private to owner/admin)"""
    user = (
        db.query(User).filter(User.username == username, User.enabled == True).first()
    )

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    # Enforce privacy check: only the account owner or an Admin can access the list
    if current_user.username != username and not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view this user's visited sites list",
        )

    from app.models import AvailableTag, DiveRoute, DiveSiteAlias, DiveSiteTag

    # Query distinct dive sites with their visit count from the user's logged dives
    # If viewing own profile, show all logged dives; otherwise (Admin), show only public dives
    is_private_filter = [Dive.user_id == user.id]
    if current_user.username != username:
        is_private_filter.append(Dive.is_private == False)

    visited_sites_query = (
        db.query(DiveSite, func.count(Dive.id).label("visit_count"))
        .join(Dive, Dive.dive_site_id == DiveSite.id)
        .filter(*is_private_filter)
        .group_by(DiveSite.id)
        .order_by(desc(func.count(Dive.id)), DiveSite.name)
        .all()
    )

    results = []
    for site, count in visited_sites_query:
        # Calculate rating/comment stats for this site
        avg_rating = (
            db.query(func.avg(SiteRating.score))
            .filter(SiteRating.dive_site_id == site.id)
            .scalar()
        )

        total_ratings = (
            db.query(func.count(SiteRating.id))
            .filter(SiteRating.dive_site_id == site.id)
            .scalar()
            or 0
        )

        comment_count = (
            db.query(func.count(SiteComment.id))
            .filter(SiteComment.dive_site_id == site.id)
            .scalar()
            or 0
        )

        route_count = (
            db.query(func.count(DiveRoute.id))
            .filter(DiveRoute.dive_site_id == site.id, DiveRoute.deleted_at.is_(None))
            .scalar()
            or 0
        )

        # Get tags for this site
        tags = (
            db.query(AvailableTag)
            .join(DiveSiteTag)
            .filter(DiveSiteTag.dive_site_id == site.id)
            .order_by(AvailableTag.name.asc())
            .all()
        )

        tags_list = [
            {
                "id": tag.id,
                "name": tag.name,
                "description": tag.description,
                "created_by": tag.created_by,
                "created_at": tag.created_at,
            }
            for tag in tags
        ]

        # Get aliases
        aliases = (
            db.query(DiveSiteAlias).filter(DiveSiteAlias.dive_site_id == site.id).all()
        )

        aliases_list = [
            {
                "id": alias.id,
                "dive_site_id": alias.dive_site_id,
                "alias": alias.alias,
                "created_at": alias.created_at,
            }
            for alias in aliases
        ]

        # Get creator username
        creator_username = None
        if site.created_by:
            creator_user = (
                db.query(User.username).filter(User.id == site.created_by).first()
            )
            if creator_user:
                creator_username = creator_user.username

        results.append(
            {
                "dive_site": {
                    "id": site.id,
                    "name": site.name,
                    "latitude": site.latitude,
                    "longitude": site.longitude,
                    "description": site.description,
                    "country": site.country,
                    "region": site.region,
                    "difficulty_id": site.difficulty_id,
                    "difficulty_label": site.difficulty.label
                    if site.difficulty
                    else None,
                    "created_at": site.created_at,
                    "updated_at": site.updated_at,
                    "deleted_at": site.deleted_at,
                    "created_by": site.created_by,
                    "created_by_username": creator_username,
                    "status": site.status,
                    "average_rating": avg_rating,
                    "total_ratings": total_ratings,
                    "comment_count": comment_count,
                    "route_count": route_count,
                    "tags": tags_list,
                    "aliases": aliases_list,
                    "shore_direction": site.shore_direction,
                    "shore_direction_confidence": site.shore_direction_confidence,
                    "shore_direction_method": site.shore_direction_method,
                    "shore_direction_distance_m": site.shore_direction_distance_m,
                },
                "visit_count": count,
            }
        )

    return results


@router.get("/{username}/analytics", response_model=AdvancedAnalyticsResponse)
@skip_rate_limit_for_admin("60/minute")
async def get_user_advanced_analytics(
    request: Request, username: str, db: Session = Depends(get_db)
):
    user = (
        db.query(User).filter(User.username == username, User.enabled == True).first()
    )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    import json
    import re

    from app.physics import calculate_sac

    advanced_query = (
        db.query(
            Dive.id,
            Dive.max_depth,
            Dive.duration,
            Dive.suit_type,
            Dive.dive_information,
            Dive.gas_bottles_used,
            Dive.average_depth,
            Dive.dive_date,
        )
        .filter(Dive.user_id == user.id, Dive.is_private == False)
        .order_by(Dive.dive_date.asc())
        .all()
    )

    from app.models import AvailableTag, DiveTag

    deco_tag_query = (
        db.query(DiveTag.dive_id)
        .join(AvailableTag)
        .filter(
            AvailableTag.name.in_(["deco", "technical"]),
            DiveTag.dive_id.in_(
                [row[0] for row in advanced_query] if advanced_query else []
            ),
        )
        .all()
    )
    deco_dive_ids = {row[0] for row in deco_tag_query}

    # Data structures
    sac_vs_depth = []
    temp_vs_suit = []
    weight_over_time = []

    bubble_counts = {}
    year_counts = {}
    gas_config_counts = {}

    sac_monthly_acc = {}
    depth_monthly_acc = {}
    weight_suit_acc = {}
    heatmap_counts = {}

    def get_max_bucket(depth):
        if depth < 10:
            return "0-10"
        if depth < 20:
            return "10-20"
        if depth < 30:
            return "20-30"
        if depth < 40:
            return "30-40"
        if depth < 50:
            return "40-50"
        if depth < 60:
            return "50-60"
        if depth < 80:
            return "60-80"
        return "80+"

    def get_avg_bucket(depth):
        if depth < 5:
            return "0-5"
        if depth < 10:
            return "5-10"
        if depth < 15:
            return "10-15"
        if depth < 20:
            return "15-20"
        if depth < 25:
            return "20-25"
        if depth < 30:
            return "25-30"
        return "30+"

    def parse_tank_config(gas_str):
        if not gas_str:
            return None
        is_doubles = False
        has_stage = False
        size_label = ""

        try:
            if gas_str.startswith("{"):
                data = json.loads(gas_str)
                if data.get("mode") == "structured":
                    tank = str(data.get("back_gas", {}).get("tank", "")).lower()
                    stages = data.get("stages", [])
                    has_stage = len(stages) > 0

                    if (
                        "double" in tank
                        or "twin" in tank
                        or tank.startswith("d")
                        or tank in ["14", "16", "20", "24", "30"]
                    ):
                        is_doubles = True
                        if "14" in tank or "7" in tank:
                            size_label = "D7"
                        elif "24" in tank or "12" in tank:
                            size_label = "D12"
                        elif "16" in tank or "8" in tank:
                            size_label = "D8"
                        elif "20" in tank or "10" in tank:
                            size_label = "D10"
                        else:
                            size_label = "Doubles"
                    else:
                        if "80" in tank:
                            size_label = "S80"
                        elif "40" in tank:
                            size_label = "S40"
                        elif "15" in tank:
                            size_label = "Single 15L"
                        elif "12" in tank:
                            size_label = "Single 12L"
                        elif "10" in tank:
                            size_label = "Single 10L"
                        else:
                            size_label = f"Single {tank.upper()}" if tank else "Single"

                    return f"{size_label}{' + Stage' if has_stage else ''}"
        except Exception:
            pass

        # Text fallback
        lower_str = gas_str.lower()
        has_stage = "stage" in lower_str or "+" in lower_str
        is_doubles = (
            "double" in lower_str
            or "twin" in lower_str
            or "d12" in lower_str
            or "d7" in lower_str
        )

        if is_doubles:
            size_label = (
                "D12"
                if "12" in lower_str
                else ("D7" if "7" in lower_str else "Doubles")
            )
        else:
            size_label = (
                "S80"
                if "80" in lower_str
                else (
                    "Single 15L"
                    if "15" in lower_str
                    else ("Single 12L" if "12" in lower_str else "Single")
                )
            )

        return f"{size_label}{' + Stage' if has_stage else ''}"

    for d_id, d_max, d_dur, d_suit, d_info, d_gas, d_avg, d_date in advanced_query:
        date_str = d_date.strftime("%Y-%m-%d") if d_date else None
        month_str = d_date.strftime("%Y-%m") if d_date else None

        if d_date:
            year_str = str(d_date.year)
            year_counts[year_str] = year_counts.get(year_str, 0) + 1

        if d_max is not None and d_dur is not None:
            rounded_dur = int(round(float(d_dur) / 5.0) * 5)
            rounded_depth = int(round(float(d_max) / 5.0) * 5)

            is_deco = d_id in deco_dive_ids
            config_label = parse_tank_config(d_gas)
            if config_label and "Stage" in config_label:
                is_deco = True

            dive_type = "technical" if is_deco else "recreational"
            b_key = f"{rounded_dur}|{rounded_depth}|{dive_type}"
            bubble_counts[b_key] = bubble_counts.get(b_key, 0) + 1

        if d_max is not None and d_avg is not None:
            max_b = get_max_bucket(float(d_max))
            avg_b = get_avg_bucket(float(d_avg))
            key = f"{max_b}|{avg_b}"
            heatmap_counts[key] = heatmap_counts.get(key, 0) + 1

        extracted_sac = None
        extracted_temp = None
        extracted_weight = None

        if d_info:
            temp_match = re.search(r"Water Temp:\s*([0-9.]+)", str(d_info))
            if temp_match:
                extracted_temp = float(temp_match.group(1))

            sac_match = re.search(r"SAC:\s*([0-9.]+)", str(d_info))
            if sac_match:
                extracted_sac = float(sac_match.group(1))

            weight_match = re.search(
                r"Weight[s]?:\s*([0-9.]+)\s*kg", str(d_info), re.IGNORECASE
            )
            if weight_match:
                extracted_weight = float(weight_match.group(1))

        if d_gas and d_dur and d_avg:
            try:
                if str(d_gas).startswith("{"):
                    gas_data = json.loads(d_gas)
                    if gas_data.get("mode") == "structured":
                        bg = gas_data.get("back_gas", {})
                        t_vol = float(bg.get("tank", 0))
                        p_start = float(bg.get("start_pressure", 0))
                        p_end = float(bg.get("end_pressure", 0))
                        if t_vol > 0 and p_start > p_end > 0:
                            calculated_sac = calculate_sac(
                                float(d_avg), float(d_dur), t_vol, p_start, p_end
                            )
                            if calculated_sac > 0:
                                extracted_sac = calculated_sac
            except Exception:
                pass

        if extracted_sac and d_max:
            sac_val = round(extracted_sac, 2)
            sac_vs_depth.append({"depth": float(d_max), "sac": sac_val})
            if month_str:
                sac_monthly_acc.setdefault(month_str, []).append(sac_val)

        s_name = (
            d_suit.value
            if hasattr(d_suit, "value")
            else str(d_suit)
            if d_suit
            else None
        )
        config_label = parse_tank_config(d_gas)

        gear_combo = "Unknown"
        if s_name and config_label:
            gear_combo = f"{s_name} + {config_label}"
        elif s_name:
            gear_combo = s_name
        elif config_label:
            gear_combo = config_label

        if extracted_temp and s_name:
            temp_vs_suit.append({"suit": s_name, "temp": extracted_temp})

        if extracted_weight and gear_combo != "Unknown":
            weight_suit_acc.setdefault(gear_combo, []).append(extracted_weight)
            if date_str:
                weight_over_time.append(
                    {"date": date_str, "weight": extracted_weight, "gear": gear_combo}
                )

        if d_max and d_avg and month_str:
            acc = depth_monthly_acc.setdefault(month_str, {"max": [], "avg": []})
            acc["max"].append(float(d_max))
            acc["avg"].append(float(d_avg))

        if config_label:
            gas_config_counts[config_label] = gas_config_counts.get(config_label, 0) + 1

    depth_density_heatmap = [
        {"max_bin": k.split("|")[0], "avg_bin": k.split("|")[1], "count": v}
        for k, v in heatmap_counts.items()
    ]
    duration_vs_depth = [
        {
            "duration": int(k.split("|")[0]),
            "depth": int(k.split("|")[1]),
            "type": k.split("|")[2],
            "count": v,
        }
        for k, v in bubble_counts.items()
    ]
    dives_per_year = [{"year": k, "count": v} for k, v in sorted(year_counts.items())]
    dives_per_gas_config = [
        {"config": k, "count": v}
        for k, v in sorted(
            gas_config_counts.items(), key=lambda item: item[1], reverse=True
        )
    ]
    weight_vs_gear = sorted(
        [
            {"gear": k, "weight": round(sum(v) / len(v), 2)}
            for k, v in weight_suit_acc.items()
        ],
        key=lambda x: x["weight"],
        reverse=True,
    )
    sac_over_time = [
        {"date": k, "sac": round(sum(v) / len(v), 2)}
        for k, v in sorted(sac_monthly_acc.items())
    ]
    depth_over_time = [
        {
            "date": k,
            "max": round(sum(v["max"]) / len(v["max"]), 2),
            "avg": round(sum(v["avg"]) / len(v["avg"]), 2),
        }
        for k, v in sorted(depth_monthly_acc.items())
    ]

    # 1. Dive Style Radar Aggregation
    style_counts = {
        "Reef & Eco": 0,
        "Wreck & History": 0,
        "Deep & Technical": 0,
        "Drift & Wall": 0,
        "Cave & Overhead": 0,
        "Night & Shadow": 0,
        "Photography": 0,
        "Training": 0,
    }
    boat_dives = 0
    shore_dives = 0
    total_logistics_dives = 0

    # Query all tags associated with these dives
    dive_ids = [row[0] for row in advanced_query] if advanced_query else []
    all_dive_tags = []
    if dive_ids:
        from app.models import AvailableTag, DiveTag

        all_dive_tags = (
            db.query(DiveTag.dive_id, AvailableTag.name)
            .join(AvailableTag)
            .filter(DiveTag.dive_id.in_(dive_ids))
            .all()
        )

    # Map tag names to dimensions
    for _d_id, tag_name in all_dive_tags:
        lower_tag = tag_name.lower()
        if any(
            term in lower_tag
            for term in ["reef", "coral", "shallow", "fish", "flora", "marine"]
        ):
            style_counts["Reef & Eco"] += 1
        elif any(
            term in lower_tag
            for term in ["wreck", "shipwreck", "rust", "iron", "metal"]
        ):
            style_counts["Wreck & History"] += 1
        elif any(term in lower_tag for term in ["deep", "deco", "tech", "technical"]):
            style_counts["Deep & Technical"] += 1
        elif any(term in lower_tag for term in ["drift", "wall", "current"]):
            style_counts["Drift & Wall"] += 1
        elif any(
            term in lower_tag for term in ["cave", "cavern", "overhead", "cenote"]
        ):
            style_counts["Cave & Overhead"] += 1
        elif "night" in lower_tag:
            style_counts["Night & Shadow"] += 1
        elif "photography" in lower_tag or "photo" in lower_tag:
            style_counts["Photography"] += 1
        elif "training" in lower_tag or "course" in lower_tag:
            style_counts["Training"] += 1
        elif "boat" in lower_tag:
            boat_dives += 1
            total_logistics_dives += 1
        elif "shore" in lower_tag:
            shore_dives += 1
            total_logistics_dives += 1

    dive_style_radar = [
        {
            "subject": k,
            "value": v,
            "fullMark": max(style_counts.values())
            if style_counts.values() and max(style_counts.values()) > 0
            else 100,
        }
        for k, v in style_counts.items()
    ]

    boat_dive_pct = (
        round((boat_dives / total_logistics_dives) * 100.0, 1)
        if total_logistics_dives > 0
        else 0.0
    )
    shore_dive_pct = (
        round((shore_dives / total_logistics_dives) * 100.0, 1)
        if total_logistics_dives > 0
        else 0.0
    )

    # 2. Gas Mix vs Max Depth Heatmap
    gas_mix_counts = {}

    def parse_gas_mix(gas_str):
        if not gas_str:
            return "Air"
        try:
            if str(gas_str).startswith("{"):
                data = json.loads(gas_str)
                if data.get("mode") == "structured":
                    bg = data.get("back_gas", {})
                    gas = bg.get("gas", {})
                    o2 = gas.get("o2")
                    he = gas.get("he")

                    if o2 is not None:
                        o2_val = float(o2)
                        he_val = float(he) if he is not None else 0

                        if he_val > 0:
                            return "Trimix"
                        elif o2_val <= 21:
                            return "Air"
                        elif 22 <= o2_val <= 27:
                            return "Nitrox 22-27"
                        elif o2_val == 28:
                            return "Nitrox 28"
                        elif 29 <= o2_val <= 31:
                            return "Nitrox 29-31"
                        elif o2_val == 32:
                            return "Nitrox 32"
                        elif 33 <= o2_val <= 35:
                            return "Nitrox 33-35"
                        elif o2_val == 36:
                            return "Nitrox 36"
                        elif 37 <= o2_val <= 42:
                            return "Nitrox 37-42"
                        elif 43 <= o2_val <= 48:
                            return "Nitrox 43-48"
                        elif o2_val >= 49:
                            return "Deco Gas (49+)"
        except Exception:
            pass

        lower_str = str(gas_str).lower()
        if "trimix" in lower_str or "tx" in lower_str:
            return "Trimix"
        elif (
            "nitrox 22-27" in lower_str
            or "ean22" in lower_str
            or "ean25" in lower_str
            or "ean27" in lower_str
        ):
            return "Nitrox 22-27"
        elif "nitrox 28" in lower_str or "ean28" in lower_str or "nx28" in lower_str:
            return "Nitrox 28"
        elif (
            "nitrox 29-31" in lower_str or "ean30" in lower_str or "ean31" in lower_str
        ):
            return "Nitrox 29-31"
        elif "nitrox 32" in lower_str or "ean32" in lower_str or "nx32" in lower_str:
            return "Nitrox 32"
        elif (
            "nitrox 33-35" in lower_str or "ean34" in lower_str or "ean35" in lower_str
        ):
            return "Nitrox 33-35"
        elif "nitrox 36" in lower_str or "ean36" in lower_str or "nx36" in lower_str:
            return "Nitrox 36"
        elif "nitrox 37-42" in lower_str or "ean40" in lower_str or "nx40" in lower_str:
            return "Nitrox 37-42"
        elif "nitrox 43-48" in lower_str or "ean45" in lower_str or "nx45" in lower_str:
            return "Nitrox 43-48"
        elif (
            "deco" in lower_str
            or "ean50" in lower_str
            or "oxygen" in lower_str
            or "o2" in lower_str
            or "deco gas" in lower_str
        ):
            return "Deco Gas (49+)"
        elif "nitrox" in lower_str or "nx" in lower_str or "ean" in lower_str:
            return "Nitrox 32"  # default standard
        return "Air"

    def get_gas_depth_bin(depth):
        if depth is None:
            return None
        d = float(depth)
        if d <= 18:
            return "0-18m"
        if d <= 30:
            return "18-30m"
        if d <= 40:
            return "30-40m"
        if d <= 50:
            return "40-50m"
        return "50m+"

    for (
        _d_id,
        d_max,
        _d_dur,
        _d_suit,
        _d_info,
        d_gas,
        _d_avg,
        _d_date,
    ) in advanced_query:
        if d_max is not None:
            gas_mix_label = parse_gas_mix(d_gas)
            depth_bin = get_gas_depth_bin(d_max)
            if depth_bin:
                key = f"{gas_mix_label}|{depth_bin}"
                gas_mix_counts[key] = gas_mix_counts.get(key, 0) + 1

    gas_mix_heatmap = [
        {"mix": k.split("|")[0], "depth_bin": k.split("|")[1], "count": v}
        for k, v in gas_mix_counts.items()
    ]

    # 3. Country Distribution aggregation
    country_query = (
        db.query(DiveSite.country, func.count(Dive.id))
        .join(Dive, Dive.dive_site_id == DiveSite.id)
        .filter(
            Dive.user_id == user.id,
            Dive.is_private == False,
            DiveSite.country.isnot(None),
            DiveSite.country != "",
        )
        .group_by(DiveSite.country)
        .all()
    )

    country_distribution = [
        {"country": country, "count": count} for country, count in country_query
    ]

    return AdvancedAnalyticsResponse(
        depth_density_heatmap=depth_density_heatmap,
        sac_vs_depth=sac_vs_depth,
        duration_vs_depth=duration_vs_depth,
        temp_vs_suit=temp_vs_suit,
        dives_per_year=dives_per_year,
        sac_over_time=sac_over_time,
        depth_over_time=depth_over_time,
        dives_per_gas_config=dives_per_gas_config,
        weight_vs_gear=weight_vs_gear,
        weight_over_time=weight_over_time,
        dive_style_radar=dive_style_radar,
        boat_dive_pct=boat_dive_pct,
        shore_dive_pct=shore_dive_pct,
        gas_mix_heatmap=gas_mix_heatmap,
        country_distribution=country_distribution,
    )


# API Key Management Endpoints (Admin Only)
@router.get("/admin/api-keys", response_model=list[ApiKeyResponse])
async def list_api_keys(
    current_user: User = Depends(get_current_admin_user), db: Session = Depends(get_db)
):
    """List all API keys (admin only)"""
    api_keys = db.query(ApiKey).order_by(ApiKey.created_at.desc()).all()

    # Build response with created_by username
    result = []
    for key in api_keys:
        created_by_username = None
        if key.created_by_user_id:
            creator = db.query(User).filter(User.id == key.created_by_user_id).first()
            if creator:
                created_by_username = creator.username

        result.append(
            ApiKeyResponse(
                id=key.id,
                name=key.name,
                description=key.description,
                created_by_user_id=key.created_by_user_id,
                created_by_username=created_by_username,
                expires_at=key.expires_at,
                last_used_at=key.last_used_at,
                is_active=key.is_active,
                created_at=key.created_at,
                updated_at=key.updated_at,
            )
        )

    return result


@router.post("/admin/api-keys", response_model=ApiKeyCreateResponse)
async def create_api_key(
    request: Request,
    key_data: ApiKeyCreate,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """
    Create a new API key (admin only).
    The actual key value is only returned once on creation.
    """
    # Generate secure API key: "dm_" prefix + base64(32 random bytes)
    random_bytes = secrets.token_bytes(32)
    api_key_value = "dm_" + base64.urlsafe_b64encode(random_bytes).decode(
        "utf-8"
    ).rstrip("=")

    # Hash the key for storage (using bcrypt like passwords)
    key_hash = get_password_hash(api_key_value)

    # Create API key record
    db_api_key = ApiKey(
        name=key_data.name,
        key_hash=key_hash,
        description=key_data.description,
        created_by_user_id=current_user.id,
        expires_at=key_data.expires_at,
        is_active=True,
    )

    db.add(db_api_key)
    db.commit()
    db.refresh(db_api_key)

    # Record audit log (never store the raw secret key in logs!)
    audit_log = AuthAuditLog(
        user_id=current_user.id,
        action="api_key_created",
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
        success=True,
        details=json.dumps(
            {
                "key_id": db_api_key.id,
                "name": db_api_key.name,
                "expires_at": db_api_key.expires_at.isoformat()
                if db_api_key.expires_at
                else None,
            }
        ),
    )
    db.add(audit_log)
    db.commit()

    # Return response with the actual key (only time it's shown)
    return ApiKeyCreateResponse(
        id=db_api_key.id,
        name=db_api_key.name,
        api_key=api_key_value,
        description=db_api_key.description,
        expires_at=db_api_key.expires_at,
        created_at=db_api_key.created_at,
        warning="Store this API key securely. It will not be shown again.",
    )


@router.get("/admin/api-keys/{key_id}", response_model=ApiKeyResponse)
async def get_api_key(
    key_id: int,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Get API key details (admin only, key value not shown)"""
    api_key = db.query(ApiKey).filter(ApiKey.id == key_id).first()

    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="API key not found"
        )

    # Get created_by username
    created_by_username = None
    if api_key.created_by_user_id:
        creator = db.query(User).filter(User.id == api_key.created_by_user_id).first()
        if creator:
            created_by_username = creator.username

    return ApiKeyResponse(
        id=api_key.id,
        name=api_key.name,
        description=api_key.description,
        created_by_user_id=api_key.created_by_user_id,
        created_by_username=created_by_username,
        expires_at=api_key.expires_at,
        last_used_at=api_key.last_used_at,
        is_active=api_key.is_active,
        created_at=api_key.created_at,
        updated_at=api_key.updated_at,
    )


@router.put("/admin/api-keys/{key_id}", response_model=ApiKeyResponse)
async def update_api_key(
    key_id: int,
    request: Request,
    key_update: ApiKeyUpdate,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Update API key (admin only)"""
    api_key = db.query(ApiKey).filter(ApiKey.id == key_id).first()

    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="API key not found"
        )

    # Update only provided fields
    update_data = key_update.model_dump(exclude_unset=True)

    # Detect specific action for audit log
    action = "api_key_updated"
    if "is_active" in update_data:
        if update_data["is_active"] is False and api_key.is_active is True:
            action = "api_key_revoked"
        elif update_data["is_active"] is True and api_key.is_active is False:
            action = "api_key_activated"

    for field, value in update_data.items():
        setattr(api_key, field, value)

    # Prepare safe serializable changes for audit log
    safe_changes = {
        k: (v.isoformat() if hasattr(v, "isoformat") else v)
        for k, v in update_data.items()
    }

    audit_log = AuthAuditLog(
        user_id=current_user.id,
        action=action,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
        success=True,
        details=json.dumps(
            {
                "key_id": api_key.id,
                "name": api_key.name,
                "changes": safe_changes,
            }
        ),
    )
    db.add(audit_log)

    db.commit()
    db.refresh(api_key)

    # Get created_by username
    created_by_username = None
    if api_key.created_by_user_id:
        creator = db.query(User).filter(User.id == api_key.created_by_user_id).first()
        if creator:
            created_by_username = creator.username

    return ApiKeyResponse(
        id=api_key.id,
        name=api_key.name,
        description=api_key.description,
        created_by_user_id=api_key.created_by_user_id,
        created_by_username=created_by_username,
        expires_at=api_key.expires_at,
        last_used_at=api_key.last_used_at,
        is_active=api_key.is_active,
        created_at=api_key.created_at,
        updated_at=api_key.updated_at,
    )


@router.delete("/admin/api-keys/{key_id}")
async def delete_api_key(
    key_id: int,
    request: Request,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Delete API key (admin only)"""
    api_key = db.query(ApiKey).filter(ApiKey.id == key_id).first()

    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="API key not found"
        )

    key_id_val = api_key.id
    key_name_val = api_key.name

    db.delete(api_key)

    audit_log = AuthAuditLog(
        user_id=current_user.id,
        action="api_key_deleted",
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
        success=True,
        details=json.dumps(
            {
                "key_id": key_id_val,
                "name": key_name_val,
            }
        ),
    )
    db.add(audit_log)
    db.commit()

    return {"message": "API key deleted successfully"}


# User Profile Comments/Ratings History (Private to the user)
@router.get("/me/comments", response_model=MyCommentsListResponse)
async def get_my_comments(
    page: int = Query(1, ge=1),
    page_size: int = Query(15, ge=1, le=50),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Retrieve comments made by the current logged-in user with pagination"""
    query = db.query(SiteComment).filter(SiteComment.user_id == current_user.id)
    total_count = query.count()

    total_pages = (total_count + page_size - 1) // page_size
    offset = (page - 1) * page_size

    comments = (
        query.options(joinedload(SiteComment.dive_site))
        .order_by(SiteComment.created_at.desc())
        .offset(offset)
        .limit(page_size)
        .all()
    )

    return {
        "items": comments,
        "total": total_count,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "has_next_page": page < total_pages,
        "has_prev_page": page > 1,
    }


@router.get("/me/ratings", response_model=MyRatingsListResponse)
async def get_my_ratings(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Retrieve ratings submitted by the current logged-in user with pagination"""
    query = db.query(SiteRating).filter(SiteRating.user_id == current_user.id)
    total_count = query.count()

    total_pages = (total_count + page_size - 1) // page_size
    offset = (page - 1) * page_size

    ratings = (
        query.options(joinedload(SiteRating.dive_site))
        .order_by(SiteRating.created_at.desc())
        .offset(offset)
        .limit(page_size)
        .all()
    )

    return {
        "items": ratings,
        "total": total_count,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "has_next_page": page < total_pages,
        "has_prev_page": page > 1,
    }


# Personal Access Token (PAT) Management
@router.get("/me/tokens", response_model=list[PATResponse])
async def list_pats(
    current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)
):
    """List all Personal Access Tokens for the current user"""
    pats = (
        db.query(PersonalAccessToken)
        .filter(PersonalAccessToken.user_id == current_user.id)
        .order_by(PersonalAccessToken.created_at.desc())
        .all()
    )
    return pats


@router.post("/me/tokens", response_model=PATCreateResponse)
async def create_pat(
    token_data: PATCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Create a new Personal Access Token.
    The actual token value is only returned once on creation.
    """
    # Check current number of active tokens
    count = (
        db.query(PersonalAccessToken)
        .filter(
            PersonalAccessToken.user_id == current_user.id,
            PersonalAccessToken.is_active == True,
        )
        .count()
    )

    if count >= 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Maximum number of active tokens (10) reached. Please revoke an old token first.",
        )

    # Generate secure PAT: "dm_pat_" prefix + base64(32 random bytes)
    random_bytes = secrets.token_bytes(32)
    token_suffix = base64.urlsafe_b64encode(random_bytes).decode("utf-8").rstrip("=")
    token_value = "dm_pat_" + token_suffix

    # Prefix for lookup (e.g., first 12 chars of the suffix)
    token_prefix = token_suffix[:12]

    # Hash the token for storage
    token_hash = get_password_hash(token_value)

    # Calculate expiration
    expires_at = None
    if token_data.expires_in_days:
        from datetime import timedelta

        expires_at = utcnow() + timedelta(days=token_data.expires_in_days)

    # Create PAT record
    db_pat = PersonalAccessToken(
        user_id=current_user.id,
        name=token_data.name,
        token_prefix=token_prefix,
        token_hash=token_hash,
        expires_at=expires_at,
        is_active=True,
    )

    db.add(db_pat)
    db.commit()
    db.refresh(db_pat)

    return PATCreateResponse(
        id=db_pat.id,
        name=db_pat.name,
        token=token_value,
        expires_at=db_pat.expires_at,
        last_used_at=db_pat.last_used_at,
        is_active=db_pat.is_active,
        created_at=db_pat.created_at,
        updated_at=db_pat.updated_at,
    )


@router.delete("/me/tokens/{token_id}")
async def delete_pat(
    token_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Revoke/Delete a Personal Access Token"""
    pat = (
        db.query(PersonalAccessToken)
        .filter(
            PersonalAccessToken.id == token_id,
            PersonalAccessToken.user_id == current_user.id,
        )
        .first()
    )

    if not pat:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Token not found"
        )

    db.delete(pat)
    db.commit()

    return {"message": "Token revoked successfully"}


# Avatar Management Endpoints
@router.post("/me/avatar/upload", response_model=UserResponse)
async def upload_user_avatar(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Upload a custom avatar to R2/Local storage"""
    # 1. Read and process image
    content = await file.read()
    try:
        processed_stream = image_processing.process_avatar(content)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # 2. Upload to storage
    filename = f"{uuid.uuid4()}.webp"
    file_path = r2_storage.upload_avatar(
        current_user.id, filename, processed_stream.getvalue()
    )

    # 3. Update user model
    # Delete old custom avatar if exists (optional cleanup)

    current_user.avatar_url = file_path
    current_user.avatar_type = AvatarType.custom
    db.commit()
    db.refresh(current_user)

    response_dict = UserResponse.model_validate(current_user).model_dump()
    return populate_avatar_full_url(current_user, response_dict)


@router.post("/me/avatar/library", response_model=UserResponse)
async def set_library_avatar(
    avatar_data: AvatarUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Set avatar from the library"""
    if avatar_data.avatar_type != AvatarType.library:
        raise HTTPException(
            status_code=400, detail="Invalid avatar type for this endpoint"
        )

    # Basic security check: ensure it's a path we expect for library
    if not avatar_data.avatar_url.startswith("library/avatars/"):
        raise HTTPException(status_code=400, detail="Invalid library avatar path")

    current_user.avatar_url = avatar_data.avatar_url
    current_user.avatar_type = AvatarType.library
    db.commit()
    db.refresh(current_user)

    response_dict = UserResponse.model_validate(current_user).model_dump()
    return populate_avatar_full_url(current_user, response_dict)


@router.delete("/me/avatar", response_model=UserResponse)
async def remove_avatar(
    current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)
):
    """Reset avatar to Facebook, Google or None"""
    if (
        current_user.facebook_avatar_url
        and current_user.avatar_type == AvatarType.facebook
    ):
        current_user.avatar_url = current_user.facebook_avatar_url
    elif current_user.google_avatar_url:
        current_user.avatar_url = current_user.google_avatar_url
        current_user.avatar_type = AvatarType.google
    elif current_user.facebook_avatar_url:
        current_user.avatar_url = current_user.facebook_avatar_url
        current_user.avatar_type = AvatarType.facebook
    else:
        current_user.avatar_url = None
        current_user.avatar_type = None

    db.commit()
    db.refresh(current_user)

    response_dict = UserResponse.model_validate(current_user).model_dump()
    return populate_avatar_full_url(current_user, response_dict)


class FacebookLinkRequest(BaseModel):
    token: str = Field(..., min_length=1, description="Facebook user access token")


@router.post("/me/facebook/link", response_model=UserResponse)
async def link_facebook(
    link_data: FacebookLinkRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Link Facebook account to the current user."""
    if not is_facebook_auth_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Facebook authentication is not configured on this server",
        )

    try:
        fb_info = verify_facebook_token(link_data.token)
        fb_id = fb_info["id"]

        existing = (
            db.query(User)
            .filter(User.facebook_id == fb_id, User.id != current_user.id)
            .first()
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This Facebook account is already linked to another user.",
            )

        current_user.facebook_id = fb_id
        current_user.facebook_avatar_url = fb_info.get("picture_url")
        db.commit()
        db.refresh(current_user)

        response_dict = UserResponse.model_validate(current_user).model_dump()
        return populate_avatar_full_url(current_user, response_dict)
    except FacebookAuthError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.delete("/me/facebook/unlink", response_model=UserResponse)
async def unlink_facebook(
    current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)
):
    """Unlink Facebook account from current user."""
    # password_hash is always set for Facebook signups (random), so do not use it
    # as proof of another login method. Require Google or a real (non-synthetic) email.
    has_google = bool(current_user.google_id)
    has_real_email = bool(
        current_user.email and not current_user.email.endswith(".invalid")
    )
    if not has_google and not has_real_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot unlink Facebook because you have no other login method configured.",
        )

    current_user.facebook_id = None
    if current_user.avatar_type == AvatarType.facebook:
        current_user.avatar_url = None
        current_user.avatar_type = None
    current_user.facebook_avatar_url = None
    db.commit()
    db.refresh(current_user)

    response_dict = UserResponse.model_validate(current_user).model_dump()
    return populate_avatar_full_url(current_user, response_dict)


@router.post("/me/apple/link", response_model=UserResponse)
async def link_apple(
    link_data: AppleLinkRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Link Apple account to the current user."""
    if not is_apple_auth_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Apple authentication is not configured on this server",
        )

    try:
        claims = verify_apple_token(link_data.identity_token)
        apple_id = claims.get("sub")
        if not apple_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid Apple token: missing 'sub' claim",
            )

        existing = (
            db.query(User)
            .filter(User.apple_id == apple_id, User.id != current_user.id)
            .first()
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This Apple account is already linked to another user.",
            )

        current_user.apple_id = apple_id
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This Apple account is already linked to another user.",
            )
        db.refresh(current_user)

        response_dict = UserResponse.model_validate(current_user).model_dump()
        return populate_avatar_full_url(current_user, response_dict)
    except HTTPException:
        raise
    except AppleAuthError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.delete("/me/apple/unlink", response_model=UserResponse)
async def unlink_apple(
    current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)
):
    """Unlink Apple account from current user."""
    # password_hash is always set for OAuth signups (random), so do not use it.
    # Require another OAuth provider or a user-chosen local password.
    has_google = bool(current_user.google_id)
    has_facebook = bool(current_user.facebook_id)
    has_local_password = bool(current_user.has_local_password)
    if not has_google and not has_facebook and not has_local_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot unlink Apple because you have no other login method configured.",
        )

    current_user.apple_id = None
    db.commit()
    db.refresh(current_user)

    response_dict = UserResponse.model_validate(current_user).model_dump()
    return populate_avatar_full_url(current_user, response_dict)


@router.get("/avatars/library", response_model=list[dict])
async def get_library_avatars():
    """List available library avatars with full URLs"""
    keys = r2_storage.list_objects("library/avatars/")
    result = []
    for k in keys:
        if k.endswith(".webp"):
            result.append({"path": k, "full_url": r2_storage.get_library_avatar_url(k)})
    return result
