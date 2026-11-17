"""
CRUD operations for dives.

This module contains core CRUD operations for dives:
- create_dive
- get_dives_count
- get_dives
- get_dive
- get_dive_details
- update_dive
- delete_dive
"""

from datetime import UTC, datetime

from fastapi import BackgroundTasks, Depends, HTTPException, Query, Request, status
from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models import (
    DifficultyLevel,
    DiveSite,
    DiveSiteAlias,
    DivingCenter,
    get_difficulty_id_by_code,
)
from app.schemas import (
    AddBuddiesRequest,
    DiveCreate,
    DiveDuplicateCheckItem,
    DiveDuplicateCheckRequest,
    DiveDuplicateCheckResponse,
    DiveDuplicateMatchItem,
    DiveListResponse,
    DiveResponse,
    DiveUpdate,
    ReplaceBuddiesRequest,
)
from app.services.dive_profile_parser import parse_dive_information_text
from app.services.entity_audit_service import log_entity_mutation, snapshot_orm_fields
from app.utils import _get_cached_avatar_url, get_unified_fuzzy_trigger_conditions

from .dives_search import search_dives_with_fuzzy
from .dives_shared import (
    UNIFIED_TYPO_TOLERANCE,
    AvailableTag,
    Dive,
    DiveBuddy,
    DiveMedia,
    DiveTag,
    User,
    get_current_user,
    get_current_user_optional,
    get_db,
    r2_storage,
    router,
)
from .dives_utils import _build_user_public_info, generate_dive_name
from .imports.common import find_existing_dive


def _format_dive_response(
    db: Session,
    dive_id: int,
    sync_status: str | None = "created",
    is_duplicate: bool | None = False,
    existing_dive_id: int | None = None,
    existing_dive_name: str | None = None,
    message: str | None = None,
) -> DiveResponse:
    """Helper to query dive with all eager relationships and format as DiveResponse."""
    db_dive = (
        db.query(Dive)
        .options(
            joinedload(Dive.difficulty),
            joinedload(Dive.user),
            joinedload(Dive.dive_site),
            joinedload(Dive.diving_center),
            selectinload(Dive.buddies),
            selectinload(Dive.tags).joinedload(DiveTag.tag),
        )
        .filter(Dive.id == dive_id)
        .first()
    )

    if not db_dive:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dive not found"
        )

    # Parse dive information
    parsed_info = parse_dive_information_text(db_dive.dive_information)

    dive_site_info = None
    if db_dive.dive_site:
        dive_site_info = {
            "id": db_dive.dive_site.id,
            "name": db_dive.dive_site.name,
            "description": db_dive.dive_site.description,
            "latitude": float(db_dive.dive_site.latitude)
            if db_dive.dive_site.latitude
            else None,
            "longitude": float(db_dive.dive_site.longitude)
            if db_dive.dive_site.longitude
            else None,
            "country": db_dive.dive_site.country,
            "region": db_dive.dive_site.region,
            "deleted_at": db_dive.dive_site.deleted_at.isoformat()
            if db_dive.dive_site.deleted_at
            else None,
        }

    diving_center_info = None
    if db_dive.diving_center:
        diving_center_info = {
            "id": db_dive.diving_center.id,
            "name": db_dive.diving_center.name,
            "description": db_dive.diving_center.description,
            "email": db_dive.diving_center.email,
            "phone": db_dive.diving_center.phone,
            "website": db_dive.diving_center.website,
            "latitude": float(db_dive.diving_center.latitude)
            if db_dive.diving_center.latitude
            else None,
            "longitude": float(db_dive.diving_center.longitude)
            if db_dive.diving_center.longitude
            else None,
            "logo_url": db_dive.diving_center.logo_url,
            "logo_full_url": r2_storage.get_photo_url(db_dive.diving_center.logo_url)
            if db_dive.diving_center.logo_url
            else None,
        }

    # Selected route info if available
    selected_route_info = None
    if db_dive.selected_route_id:
        from app.models import DiveRoute

        selected_route = (
            db.query(DiveRoute)
            .options(joinedload(DiveRoute.creator))
            .filter(DiveRoute.id == db_dive.selected_route_id)
            .first()
        )
        if selected_route:
            selected_route_info = {
                "id": selected_route.id,
                "name": selected_route.name,
                "description": selected_route.description,
                "route_type": selected_route.route_type,
                "route_data": selected_route.route_data,
                "created_by": selected_route.created_by,
                "creator_username": selected_route.creator.username
                if selected_route.creator
                else None,
                "created_at": selected_route.created_at,
            }

    # Build response manually to ensure all fields are correctly populated
    dive_dict = {
        "id": db_dive.id,
        "user_id": db_dive.user_id,
        "dive_site_id": db_dive.dive_site_id,
        "unlinked_site_name": db_dive.unlinked_site_name,
        "diving_center_id": db_dive.diving_center_id,
        "selected_route_id": db_dive.selected_route_id,
        "name": db_dive.name,
        "is_private": db_dive.is_private,
        "dive_information": db_dive.dive_information,
        "max_depth": float(db_dive.max_depth) if db_dive.max_depth else None,
        "average_depth": float(db_dive.average_depth)
        if db_dive.average_depth
        else None,
        "gas_bottles_used": db_dive.gas_bottles_used,
        "suit_type": db_dive.suit_type.value if db_dive.suit_type else None,
        "difficulty_code": db_dive.difficulty.code if db_dive.difficulty else None,
        "difficulty_label": db_dive.difficulty.label if db_dive.difficulty else None,
        "visibility_rating": db_dive.visibility_rating,
        "user_rating": db_dive.user_rating,
        "dive_date": db_dive.dive_date.strftime("%Y-%m-%d"),
        "dive_time": db_dive.dive_time.strftime("%H:%M:%S")
        if db_dive.dive_time
        else None,
        "duration": db_dive.duration,
        "view_count": db_dive.view_count,
        "created_at": db_dive.created_at,
        "updated_at": db_dive.updated_at,
        "dive_site": dive_site_info,
        "diving_center": diving_center_info,
        "selected_route": selected_route_info,
        "media": [],
        "tags": [{"id": t.tag.id, "name": t.tag.name} for t in db_dive.tags if t.tag],
        "buddies": [
            {
                "id": buddy.id,
                "username": buddy.username,
                "name": buddy.name,
                "avatar_url": buddy.avatar_url,
                "avatar_full_url": _get_cached_avatar_url(
                    buddy.avatar_url,
                    buddy.avatar_type.value
                    if hasattr(buddy.avatar_type, "value")
                    else str(buddy.avatar_type),
                )
                if buddy.avatar_url
                else None,
            }
            for buddy in db_dive.buddies
        ],
        "user_username": db_dive.user.username if db_dive.user else None,
        "user": _build_user_public_info(db_dive.user)[0],
        "avatar_url": _build_user_public_info(db_dive.user)[1],
        "avatar_full_url": _build_user_public_info(db_dive.user)[2],
        "buddy": parsed_info.get("buddy"),
        "sac": parsed_info.get("sac"),
        "otu": parsed_info.get("otu"),
        "cns": parsed_info.get("cns"),
        "water_temperature": parsed_info.get("water_temperature"),
        "deco_model": parsed_info.get("deco_model"),
        "weights": parsed_info.get("weights"),
        "sync_status": sync_status,
        "is_duplicate": is_duplicate,
        "existing_dive_id": existing_dive_id,
        "existing_dive_name": existing_dive_name,
        "message": message,
    }

    return DiveResponse(**dive_dict)


@router.post("/", response_model=DiveResponse)
async def create_dive(
    dive: DiveCreate,
    request: Request = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new dive log entry"""
    if not current_user.enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled"
        )

    # Validate dive site if provided
    dive_site = None
    if dive.dive_site_id:
        dive_site = db.query(DiveSite).filter(DiveSite.id == dive.dive_site_id).first()
        if not dive_site:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Dive site not found"
            )

    # Validate diving center if provided
    diving_center = None
    if dive.diving_center_id:
        diving_center = (
            db.query(DivingCenter)
            .filter(DivingCenter.id == dive.diving_center_id)
            .first()
        )
        if not diving_center:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Diving center not found"
            )

    # Validate selected route if provided
    selected_route = None
    if dive.selected_route_id:
        from app.models import DiveRoute

        selected_route = (
            db.query(DiveRoute).filter(DiveRoute.id == dive.selected_route_id).first()
        )
        if not selected_route:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Selected route not found"
            )
        # Ensure the route belongs to the same dive site if dive site is specified
        if dive.dive_site_id and selected_route.dive_site_id != dive.dive_site_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected route must belong to the same dive site",
            )

    # Parse date and time
    try:
        dive_date = datetime.strptime(dive.dive_date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid date format. Use YYYY-MM-DD",
        )

    dive_time = None
    if dive.dive_time:
        try:
            dive_time = datetime.strptime(dive.dive_time, "%H:%M:%S").time()
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid time format. Use HH:MM:SS",
            )

    # Generate automatic name if not provided
    dive_name = dive.name
    if not dive_name:
        if dive_site:
            dive_name = generate_dive_name(dive_site.name, dive_date)
        else:
            # Generate a generic name if no dive site is provided
            dive_name = f"Dive - {dive_date.strftime('%Y/%m/%d')}"

    # Create dive object
    # Map difficulty_code to difficulty_id (nullable)
    difficulty_id = None
    if hasattr(dive, "difficulty_code"):
        difficulty_id = get_difficulty_id_by_code(db, dive.difficulty_code)

    # Check if an identical dive already exists for the authenticated user
    existing_dive = find_existing_dive(
        db=db,
        user_id=current_user.id,
        dive_date=str(dive_date),
        dive_time=dive.dive_time,
        duration=dive.duration,
        max_depth=float(dive.max_depth) if dive.max_depth is not None else None,
    )

    if existing_dive:
        # Optionally enrich empty fields on existing dive if incoming dive has data
        updated_fields = False
        if (
            not existing_dive.unlinked_site_name
            and not existing_dive.dive_site_id
            and dive.unlinked_site_name
        ):
            existing_dive.unlinked_site_name = dive.unlinked_site_name
            updated_fields = True
        if not existing_dive.dive_site_id and dive.dive_site_id:
            existing_dive.dive_site_id = dive.dive_site_id
            existing_dive.unlinked_site_name = None
            updated_fields = True
        if not existing_dive.diving_center_id and dive.diving_center_id:
            existing_dive.diving_center_id = dive.diving_center_id
            updated_fields = True
        if not existing_dive.selected_route_id and dive.selected_route_id:
            existing_dive.selected_route_id = dive.selected_route_id
            updated_fields = True
        if not existing_dive.dive_information and dive.dive_information:
            existing_dive.dive_information = dive.dive_information
            updated_fields = True
        if not existing_dive.gas_bottles_used and dive.gas_bottles_used:
            existing_dive.gas_bottles_used = dive.gas_bottles_used
            updated_fields = True
        if not existing_dive.suit_type and dive.suit_type:
            existing_dive.suit_type = dive.suit_type
            updated_fields = True
        if not existing_dive.difficulty_id and difficulty_id:
            existing_dive.difficulty_id = difficulty_id
            updated_fields = True
        if (
            existing_dive.visibility_rating is None
            and dive.visibility_rating is not None
        ):
            existing_dive.visibility_rating = dive.visibility_rating
            updated_fields = True
        if existing_dive.user_rating is None and dive.user_rating is not None:
            existing_dive.user_rating = dive.user_rating
            updated_fields = True
        if existing_dive.average_depth is None and dive.average_depth is not None:
            existing_dive.average_depth = dive.average_depth
            updated_fields = True
        if existing_dive.duration is None and dive.duration is not None:
            existing_dive.duration = dive.duration
            updated_fields = True

        if updated_fields:
            log_entity_mutation(
                db,
                "dive",
                existing_dive.id,
                "update",
                current_user,
                request=request,
                after_state=dive.model_dump(),
            )
            db.commit()
            db.refresh(existing_dive)

        message = (
            f"Dive on {existing_dive.dive_date} was recognized as a duplicate and merged with "
            f"existing Dive #{existing_dive.id} ('{existing_dive.name}')."
        )
        return _format_dive_response(
            db,
            existing_dive.id,
            sync_status="duplicate_merged",
            is_duplicate=True,
            existing_dive_id=existing_dive.id,
            existing_dive_name=existing_dive.name,
            message=message,
        )

    db_dive = Dive(
        user_id=current_user.id,
        dive_site_id=dive.dive_site_id,
        unlinked_site_name=dive.unlinked_site_name if not dive.dive_site_id else None,
        diving_center_id=dive.diving_center_id,
        selected_route_id=dive.selected_route_id,
        name=dive_name,
        is_private=dive.is_private,
        dive_information=dive.dive_information,
        max_depth=dive.max_depth,
        average_depth=dive.average_depth,
        gas_bottles_used=dive.gas_bottles_used,
        suit_type=dive.suit_type,
        difficulty_id=difficulty_id,
        visibility_rating=dive.visibility_rating,
        user_rating=dive.user_rating,
        dive_date=dive_date,
        dive_time=dive_time,
        duration=dive.duration,
    )

    db.add(db_dive)
    db.flush()
    log_entity_mutation(
        db,
        "dive",
        db_dive.id,
        "create",
        current_user,
        request=request,
        after_state=dive.model_dump(),
    )
    db.commit()
    db.refresh(db_dive)

    # Notify users about new dive
    try:
        from app.services.notification_service import NotificationService

        notification_service = NotificationService()
        await notification_service.notify_users_for_new_dive(db_dive.id, db)
    except Exception as e:
        # Log error but don't fail dive creation
        import logging

        logger = logging.getLogger(__name__)
        logger.warning(f"Failed to send notifications for new dive: {e}")

    # Handle buddies if provided
    if dive.buddies:
        # Validate all buddy user IDs exist and have public visibility
        buddy_ids = list(set(dive.buddies))  # Remove duplicates
        buddy_users = (
            db.query(User)
            .filter(
                User.id.in_(buddy_ids),
                User.enabled == True,
                User.buddy_visibility == "public",
            )
            .all()
        )

        # Check if all requested buddies were found and valid
        found_buddy_ids = {user.id for user in buddy_users}
        missing_buddy_ids = set(buddy_ids) - found_buddy_ids

        if missing_buddy_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Some user IDs are invalid or users have private visibility. {len(missing_buddy_ids)} user(s) could not be added.",
            )

        # Prevent adding yourself as a buddy
        if current_user.id in buddy_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot add yourself as a buddy",
            )

        # Create DiveBuddy records
        for buddy_user in buddy_users:
            # Check if buddy relationship already exists (shouldn't happen due to unique constraint, but check anyway)
            existing_buddy = (
                db.query(DiveBuddy)
                .filter(
                    DiveBuddy.dive_id == db_dive.id, DiveBuddy.user_id == buddy_user.id
                )
                .first()
            )

            if not existing_buddy:
                dive_buddy = DiveBuddy(dive_id=db_dive.id, user_id=buddy_user.id)
                db.add(dive_buddy)

        db.commit()

    return _format_dive_response(
        db,
        db_dive.id,
        sync_status="created",
        is_duplicate=False,
    )


@router.post("/check-duplicates", response_model=DiveDuplicateCheckResponse)
def check_dive_duplicates(
    payload: DiveDuplicateCheckRequest | list[DiveDuplicateCheckItem],
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Check a list of dives against existing logbook entries for duplicates.
    Accepts either {"dives": [...]} or a raw JSON array of dive descriptors.
    """
    if not current_user.enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled"
        )

    items = payload.dives if isinstance(payload, DiveDuplicateCheckRequest) else payload
    if not items:
        return DiveDuplicateCheckResponse(duplicates=[])

    user_dives = db.query(Dive).filter(Dive.user_id == current_user.id).all()
    duplicates: list[DiveDuplicateMatchItem] = []

    for idx, item in enumerate(items):
        existing = find_existing_dive(
            db=db,
            user_id=current_user.id,
            dive_date=item.dive_date,
            dive_time=item.dive_time,
            duration=item.duration,
            max_depth=item.max_depth,
            user_dives=user_dives,
        )
        if existing:
            duplicates.append(
                DiveDuplicateMatchItem(
                    index=idx,
                    existing_dive_id=existing.id,
                    existing_dive_name=existing.name,
                    dive_date=item.dive_date,
                )
            )

    return DiveDuplicateCheckResponse(duplicates=duplicates)


@router.get("/count")
def get_dives_count(
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user_optional),
    user_id: int | None = Query(None, description="Filter by specific user ID"),
    username: str | None = Query(
        None, description="Filter by username (partial match)"
    ),
    my_dives: bool | None = Query(
        None, description="Filter to show only current user's dives"
    ),
    dive_site_id: int | None = Query(None),
    dive_site_name: str | None = Query(
        None, description="Filter by dive site name (partial match)"
    ),
    search: str | None = Query(
        None, description="Unified search across dive site name, description, notes"
    ),
    difficulty_code: str | None = Query(
        None,
        description="Difficulty code: OPEN_WATER, ADVANCED_OPEN_WATER, DEEP_NITROX, TECHNICAL_DIVING",
    ),
    exclude_unspecified_difficulty: bool = Query(
        False, description="Exclude dives with unspecified difficulty"
    ),
    suit_type: str | None = Query(None, pattern=r"^(wet_suit|dry_suit|shortie|)$"),
    min_depth: float | None = Query(None, ge=0, le=1000),
    max_depth: float | None = Query(None, ge=0, le=1000),
    min_visibility: int | None = Query(None, ge=1, le=5),
    max_visibility: int | None = Query(None, ge=1, le=5),
    min_rating: float | None = Query(None, ge=1, le=5),
    max_rating: float | None = Query(None, ge=1, le=5),
    start_date: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    end_date: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    tag_ids: list[int] | None = Query(None),  # Multiple tag IDs
    buddy_id: int | None = Query(None, description="Filter by buddy user ID"),
    buddy_username: str | None = Query(None, description="Filter by buddy username"),
    north: float | None = Query(
        None, ge=-90, le=90, description="North bound for viewport filtering"
    ),
    south: float | None = Query(
        None, ge=-90, le=90, description="South bound for viewport filtering"
    ),
    east: float | None = Query(
        None, ge=-180, le=180, description="East bound for viewport filtering"
    ),
    west: float | None = Query(
        None, ge=-180, le=180, description="West bound for viewport filtering"
    ),
):
    """Get total count of dives matching the filters."""
    query = db.query(Dive).join(User, Dive.user_id == User.id)

    # Filter by user if specified
    if user_id:
        query = query.filter(Dive.user_id == user_id)
    # Filter by username (partial match)
    elif username:
        sanitized_username = username.strip()
        query = query.filter(User.username.ilike(f"%{sanitized_username}%"))
    elif my_dives:
        # Filter to show only current user's dives
        if not current_user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required to filter by my_dives",
            )
        query = query.filter(Dive.user_id == current_user.id)
    elif not current_user or not current_user.is_admin:
        # Non-admin users can only see their own dives and public dives
        query = query.filter(
            or_(
                Dive.user_id == current_user.id if current_user else False,
                Dive.is_private == False,
            )
        )

    # Apply filters
    if dive_site_id:
        query = query.filter(Dive.dive_site_id == dive_site_id)

    # Apply bounds filtering if provided
    if all(x is not None for x in [north, south, east, west]):
        from app.utils import get_rounded_buffered_bounds

        north, south, east, west = get_rounded_buffered_bounds(north, south, east, west)

        # Join DiveSite to access latitude and longitude if not already joined
        if not dive_site_name and not search:
            query = query.join(DiveSite, Dive.dive_site_id == DiveSite.id)

        bind = db.get_bind()
        dialect = bind.dialect.name if bind is not None else None

        if dialect == "mysql":
            # Create a Polygon representing the bounding box using ST_GeomFromText
            # MySQL Polygons must be closed (start point == end point)

            if east >= west:
                # Normal bounding box
                polygon_wkt = f"POLYGON(({west} {south}, {east} {south}, {east} {north}, {west} {north}, {west} {south}))"
                query = query.filter(
                    func.ST_Within(
                        DiveSite.location,
                        func.ST_SRID(func.ST_GeomFromText(polygon_wkt), 4326),
                    )
                )
            else:
                # Anti-meridian crossing (split into two polygons and check if within either)
                poly1_wkt = f"POLYGON(({west} {south}, 180 {south}, 180 {north}, {west} {north}, {west} {south}))"
                poly2_wkt = f"POLYGON((-180 {south}, {east} {south}, {east} {north}, -180 {north}, -180 {south}))"

                query = query.filter(
                    (
                        func.ST_Within(
                            DiveSite.location,
                            func.ST_SRID(func.ST_GeomFromText(poly1_wkt), 4326),
                        )
                    )
                    | (
                        func.ST_Within(
                            DiveSite.location,
                            func.ST_SRID(func.ST_GeomFromText(poly2_wkt), 4326),
                        )
                    )
                )
        else:
            # Fallback for SQLite testing (no robust spatial functions, keep slow BETWEEN)
            query = query.filter(DiveSite.latitude.between(south, north))
            if east >= west:
                query = query.filter(DiveSite.longitude.between(west, east))
            else:
                query = query.filter(
                    (DiveSite.longitude >= west) | (DiveSite.longitude <= east)
                )

    if dive_site_name:
        # Join with DiveSite table to filter by dive site name
        query = query.join(DiveSite, Dive.dive_site_id == DiveSite.id)
        # Use ILIKE for case-insensitive partial matching
        sanitized_name = dive_site_name.strip()
        # Search in both dive site names and aliases
        query = query.filter(
            or_(
                DiveSite.name.ilike(f"%{sanitized_name}%"),
                DiveSite.id.in_(
                    db.query(DiveSiteAlias.dive_site_id).filter(
                        DiveSiteAlias.alias.ilike(f"%{sanitized_name}%")
                    )
                ),
            )
        )

    if difficulty_code:
        difficulty_id = get_difficulty_id_by_code(db, difficulty_code)
        if difficulty_id:
            query = query.filter(Dive.difficulty_id == difficulty_id)
        elif exclude_unspecified_difficulty:
            query = query.filter(False)
    elif exclude_unspecified_difficulty:
        query = query.filter(Dive.difficulty_id.isnot(None))

    if suit_type:
        query = query.filter(Dive.suit_type == suit_type)

    if min_depth is not None:
        query = query.filter(Dive.max_depth >= min_depth)

    if max_depth is not None:
        query = query.filter(Dive.max_depth <= max_depth)

    if min_visibility is not None:
        query = query.filter(Dive.visibility_rating >= min_visibility)

    if max_visibility is not None:
        query = query.filter(Dive.visibility_rating <= max_visibility)

    if min_rating is not None:
        query = query.filter(Dive.user_rating >= min_rating)

    if max_rating is not None:
        query = query.filter(Dive.user_rating <= max_rating)

    if start_date:
        try:
            start_date_obj = datetime.strptime(start_date, "%Y-%m-%d").date()
            query = query.filter(Dive.dive_date >= start_date_obj)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid start_date format. Use YYYY-MM-DD",
            )

    if end_date:
        try:
            end_date_obj = datetime.strptime(end_date, "%Y-%m-%d").date()
            query = query.filter(Dive.dive_date <= end_date_obj)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid end_date format. Use YYYY-MM-DD",
            )

    # Apply tag filtering
    if tag_ids:
        # tag_ids is already a List[int] from FastAPI Query
        # Filter dives that have ALL of the specified tags
        for tag_id in tag_ids:
            from sqlalchemy.orm import aliased

            DiveTagAlias = aliased(DiveTag)
            query = query.join(DiveTagAlias, Dive.id == DiveTagAlias.dive_id).filter(
                DiveTagAlias.tag_id == tag_id
            )

    # Apply buddy filtering
    if buddy_username:
        # Convert username to user ID
        # Don't reveal if username exists to prevent enumeration attacks
        buddy_user = (
            db.query(User)
            .filter(User.username == buddy_username, User.enabled == True)
            .first()
        )
        if not buddy_user:
            # Return empty results instead of error to prevent username enumeration
            buddy_id = None
        else:
            buddy_id = buddy_user.id

    if buddy_id:
        # Filter dives that have this user as a buddy
        query = query.join(DiveBuddy, Dive.id == DiveBuddy.dive_id)
        query = query.filter(DiveBuddy.user_id == buddy_id)

    # Get total count
    total_count = query.distinct().count()

    return {"total": total_count}


@router.get("/", response_model=DiveListResponse, response_model_exclude_none=True)
def get_dives(
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user_optional),
    user_id: int | None = Query(None, description="Filter by specific user ID"),
    username: str | None = Query(
        None, description="Filter by username (partial match)"
    ),
    my_dives: bool | None = Query(
        None, description="Filter to show only current user's dives"
    ),
    dive_site_id: int | None = Query(None),
    dive_site_name: str | None = Query(
        None, description="Filter by dive site name (partial match)"
    ),
    search: str | None = Query(
        None, description="Unified search across dive site name, description, notes"
    ),
    difficulty_code: str | None = Query(
        None,
        description="Difficulty code: OPEN_WATER, ADVANCED_OPEN_WATER, DEEP_NITROX, TECHNICAL_DIVING",
    ),
    exclude_unspecified_difficulty: bool = Query(
        False, description="Exclude dives with unspecified difficulty"
    ),
    suit_type: str | None = Query(None, pattern=r"^(wet_suit|dry_suit|shortie|)$"),
    min_depth: float | None = Query(None, ge=0, le=1000),
    max_depth: float | None = Query(None, ge=0, le=1000),
    min_visibility: int | None = Query(None, ge=1, le=5),
    max_visibility: int | None = Query(None, ge=1, le=5),
    min_rating: float | None = Query(None, ge=1, le=5),
    max_rating: float | None = Query(None, ge=1, le=5),
    start_date: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    end_date: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    tag_ids: list[int] | None = Query(None),  # Multiple tag IDs
    buddy_id: int | None = Query(None, description="Filter by buddy user ID"),
    buddy_username: str | None = Query(None, description="Filter by buddy username"),
    sort_by: str | None = Query(
        None,
        description="Sort field (dive_date, max_depth, duration, difficulty_level, visibility_rating, user_rating, created_at, updated_at). Admin users can also sort by view_count.",
    ),
    sort_order: str | None = Query("desc", description="Sort order (asc/desc)"),
    page: int = Query(1, ge=1, description="Page number (1-based)"),
    page_size: int = Query(25, description="Page size (25, 50, 100, or 1000)"),
    north: float | None = Query(
        None, ge=-90, le=90, description="North bound for viewport filtering"
    ),
    south: float | None = Query(
        None, ge=-90, le=90, description="South bound for viewport filtering"
    ),
    east: float | None = Query(
        None, ge=-180, le=180, description="East bound for viewport filtering"
    ),
    west: float | None = Query(
        None, ge=-180, le=180, description="West bound for viewport filtering"
    ),
    detail_level: str | None = Query(
        "full",
        description="Data detail level: 'minimal' (id, name only), 'basic' (id, name), 'full' (all fields)",
    ),
):
    """Get dives with filtering options. Can view own dives and public dives from other users. Unauthenticated users can view public dives."""

    # Validate bounds if provided
    if all(x is not None for x in [north, south, east, west]):
        if north <= south:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="north must be greater than south",
            )
    # Validate page_size
    if page_size not in [1, 3, 5, 10, 15, 20, 25, 50, 100, 250, 1000]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="page_size must be one of: 1, 3, 5, 10, 15, 20, 25, 50, 100, 250, 1000",
        )

    # Check if user is authenticated and enabled
    if current_user and not current_user.enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled"
        )

    # Build query - user can see their own dives and public dives from others
    query = db.query(Dive).join(User, Dive.user_id == User.id)

    # Filter by user if specified, otherwise show own dives and public dives from others
    if user_id:
        if current_user and user_id == current_user.id:
            # Authenticated user viewing their own dives
            query = query.filter(Dive.user_id == user_id)
        else:
            # Unauthenticated user or viewing other user's dives - only show public ones
            query = query.filter(
                and_(Dive.user_id == user_id, Dive.is_private == False)
            )
    elif my_dives:
        # Filter to show only current user's dives
        if not current_user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required to filter by my_dives",
            )
        query = query.filter(Dive.user_id == current_user.id)
    else:
        if current_user:
            # Authenticated user - show own dives and public dives from others
            query = query.filter(
                or_(
                    Dive.user_id == current_user.id,
                    and_(Dive.user_id != current_user.id, Dive.is_private == False),
                )
            )
        else:
            # Unauthenticated user - only show public dives
            query = query.filter(Dive.is_private == False)

    # Apply filters
    if dive_site_id:
        query = query.filter(Dive.dive_site_id == dive_site_id)

    # Apply bounds filtering if provided
    if all(x is not None for x in [north, south, east, west]):
        from app.utils import get_rounded_buffered_bounds

        north, south, east, west = get_rounded_buffered_bounds(north, south, east, west)

        # Join DiveSite to access latitude and longitude if not already joined
        if not dive_site_name and not search:
            query = query.join(DiveSite, Dive.dive_site_id == DiveSite.id)

        bind = db.get_bind()
        dialect = bind.dialect.name if bind is not None else None

        if dialect == "mysql":
            # Create a Polygon representing the bounding box using ST_GeomFromText
            # MySQL Polygons must be closed (start point == end point)

            if east >= west:
                # Normal bounding box
                polygon_wkt = f"POLYGON(({west} {south}, {east} {south}, {east} {north}, {west} {north}, {west} {south}))"
                query = query.filter(
                    func.ST_Within(
                        DiveSite.location,
                        func.ST_SRID(func.ST_GeomFromText(polygon_wkt), 4326),
                    )
                )
            else:
                # Anti-meridian crossing (split into two polygons and check if within either)
                poly1_wkt = f"POLYGON(({west} {south}, 180 {south}, 180 {north}, {west} {north}, {west} {south}))"
                poly2_wkt = f"POLYGON((-180 {south}, {east} {south}, {east} {north}, -180 {north}, -180 {south}))"

                query = query.filter(
                    (
                        func.ST_Within(
                            DiveSite.location,
                            func.ST_SRID(func.ST_GeomFromText(poly1_wkt), 4326),
                        )
                    )
                    | (
                        func.ST_Within(
                            DiveSite.location,
                            func.ST_SRID(func.ST_GeomFromText(poly2_wkt), 4326),
                        )
                    )
                )
        else:
            # Fallback for SQLite testing (no robust spatial functions, keep slow BETWEEN)
            query = query.filter(DiveSite.latitude.between(south, north))
            if east >= west:
                query = query.filter(DiveSite.longitude.between(west, east))
            else:
                query = query.filter(
                    (DiveSite.longitude >= west) | (DiveSite.longitude <= east)
                )

    # Filter by username (partial match)
    if username:
        # User table is already joined, filter by username
        sanitized_username = username.strip()
        # Use ILIKE for case-insensitive partial matching
        query = query.filter(User.username.ilike(f"%{sanitized_username}%"))

    # Filter by dive site name (partial match)
    if dive_site_name:
        # Join with DiveSite table to filter by dive site name
        query = query.join(DiveSite, Dive.dive_site_id == DiveSite.id)
        # Use ILIKE for case-insensitive partial matching
        sanitized_name = dive_site_name.strip()
        # Search in both dive site names and aliases
        query = query.filter(
            or_(
                DiveSite.name.ilike(f"%{sanitized_name}%"),
                DiveSite.id.in_(
                    db.query(DiveSiteAlias.dive_site_id).filter(
                        DiveSiteAlias.alias.ilike(f"%{sanitized_name}%")
                    )
                ),
            )
        )

    # Apply unified search across multiple fields (case-insensitive)
    if search:
        # Sanitize search input to prevent injection
        sanitized_search = search.strip()[:200]
        search_query_for_fuzzy = sanitized_search

        # Always join with DiveSite for search to ensure we have access to dive site fields
        query = query.join(DiveSite, Dive.dive_site_id == DiveSite.id)

        # Search across dive site name, dive site description, and dive information
        query = query.filter(
            or_(
                DiveSite.name.ilike(f"%{sanitized_search}%"),
                DiveSite.description.ilike(f"%{sanitized_search}%"),
                Dive.dive_information.ilike(f"%{sanitized_search}%"),
            )
        )

    if difficulty_code:
        difficulty_id = get_difficulty_id_by_code(db, difficulty_code)
        if difficulty_id:
            query = query.filter(Dive.difficulty_id == difficulty_id)
        elif exclude_unspecified_difficulty:
            query = query.filter(False)
    elif exclude_unspecified_difficulty:
        query = query.filter(Dive.difficulty_id.isnot(None))

    if suit_type:
        query = query.filter(Dive.suit_type == suit_type)

    if min_depth is not None:
        query = query.filter(Dive.max_depth >= min_depth)

    if max_depth is not None:
        query = query.filter(Dive.max_depth <= max_depth)

    if min_visibility is not None:
        query = query.filter(Dive.visibility_rating >= min_visibility)

    if max_visibility is not None:
        query = query.filter(Dive.visibility_rating <= max_visibility)

    if min_rating is not None:
        query = query.filter(Dive.user_rating >= min_rating)

    if max_rating is not None:
        query = query.filter(Dive.user_rating <= max_rating)

    if start_date:
        try:
            start_date_obj = datetime.strptime(start_date, "%Y-%m-%d").date()
            query = query.filter(Dive.dive_date >= start_date_obj)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid start_date format",
            )

    if end_date:
        try:
            end_date_obj = datetime.strptime(end_date, "%Y-%m-%d").date()
            query = query.filter(Dive.dive_date <= end_date_obj)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid end_date format",
            )

    if tag_ids:
        # tag_ids is already a List[int] from FastAPI Query
        # Filter dives that have ALL of the specified tags
        for tag_id in tag_ids:
            # We need to alias DiveTag for each tag we're checking to ensure it has all of them
            from sqlalchemy.orm import aliased

            DiveTagAlias = aliased(DiveTag)
            query = query.join(DiveTagAlias, Dive.id == DiveTagAlias.dive_id).filter(
                DiveTagAlias.tag_id == tag_id
            )

    # Apply buddy filtering
    if buddy_username:
        # Convert username to user ID
        # Don't reveal if username exists to prevent enumeration attacks
        buddy_user = (
            db.query(User)
            .filter(User.username == buddy_username, User.enabled == True)
            .first()
        )
        if not buddy_user:
            # Return empty results instead of error to prevent username enumeration
            buddy_id = None
        else:
            buddy_id = buddy_user.id

    if buddy_id:
        # Filter dives that have this user as a buddy
        query = query.join(DiveBuddy, Dive.id == DiveBuddy.dive_id)
        query = query.filter(DiveBuddy.user_id == buddy_id)

    # Get total count for pagination headers
    # Use distinct() to avoid inflated counts when joins are present (e.g., tags, buddies)
    total_count = query.distinct().count()

    # Apply dynamic sorting based on parameters
    if sort_by:
        # All valid sort fields (including admin-only ones)
        valid_sort_fields = {
            "dive_date",
            "max_depth",
            "duration",
            "difficulty_level",
            "visibility_rating",
            "user_rating",
            "view_count",
            "created_at",
            "updated_at",
        }

        if sort_by not in valid_sort_fields:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid sort_by field. Must be one of: {', '.join(valid_sort_fields)}",
            )

        # Validate sort_order parameter
        if sort_order not in ["asc", "desc"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="sort_order must be 'asc' or 'desc'",
            )

        # Apply sorting based on field
        if sort_by == "dive_date":
            sort_field = Dive.dive_date
        elif sort_by == "max_depth":
            sort_field = Dive.max_depth
        elif sort_by == "duration":
            sort_field = Dive.duration
        elif sort_by == "difficulty_level":
            # Sort by difficulty order_index via LEFT JOIN
            query = query.outerjoin(
                DifficultyLevel, Dive.difficulty_id == DifficultyLevel.id
            )
            sort_field = DifficultyLevel.order_index
        elif sort_by == "visibility_rating":
            sort_field = Dive.visibility_rating
        elif sort_by == "user_rating":
            sort_field = Dive.user_rating
        elif sort_by == "view_count":
            # Only admin users can sort by view_count
            if not current_user or not current_user.is_admin:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Sorting by view_count is only available for admin users",
                )
            sort_field = Dive.view_count
        elif sort_by == "created_at":
            sort_field = Dive.created_at
        elif sort_by == "updated_at":
            sort_field = Dive.updated_at

        # Apply the sorting
        if sort_order == "desc":
            query = query.order_by(sort_field.desc())
        else:
            query = query.order_by(sort_field.asc())
    else:
        # Default sorting by dive date (newest first)
        query = query.order_by(Dive.dive_date.desc(), Dive.dive_time.desc())

    # Calculate pagination
    offset = (page - 1) * page_size
    total_pages = (total_count + page_size - 1) // page_size
    has_next_page = page < total_pages
    has_prev_page = page > 1

    # Apply pagination and eager load relationships for efficient access
    dives = (
        query.options(
            joinedload(Dive.difficulty),
            joinedload(Dive.user),
            joinedload(Dive.dive_site),
            joinedload(Dive.diving_center),
            selectinload(Dive.buddies),
            selectinload(Dive.tags).joinedload(DiveTag.tag),
        )
        .offset(offset)
        .limit(page_size)
        .all()
    )

    # Apply fuzzy search if we have a search query and should use fuzzy search
    match_types = {}
    if search:
        # Check if we should use fuzzy search based on unified conditions
        # Also force fuzzy search if we have zero exact results to allow geographic matching
        should_use_fuzzy = (
            get_unified_fuzzy_trigger_conditions(search, len(dives)) or len(dives) == 0
        )

        if should_use_fuzzy:
            # Get the search query for fuzzy search
            search_query_for_fuzzy = search.strip()[:200]

            # Perform fuzzy search to enhance results
            enhanced_results = search_dives_with_fuzzy(
                search_query_for_fuzzy,
                dives,
                db,
                similarity_threshold=UNIFIED_TYPO_TOLERANCE["overall_threshold"],
                max_fuzzy_results=10,
                exclude_unspecified_difficulty=exclude_unspecified_difficulty,
            )

            # Update dives with enhanced results
            dives = [result["dive"] for result in enhanced_results]

            # Create match types mapping for frontend
            for result in enhanced_results:
                match_types[result["dive"].id] = {
                    "type": result["match_type"],
                    "score": result["score"],
                }

    # Convert SQLAlchemy objects to dictionaries for DiveListResponse
    dive_list = []
    for dive in dives:
        # Get dive site information (already eagerly loaded)
        dive_site_info = None
        if dive.dive_site:
            dive_site_info = {
                "id": dive.dive_site.id,
                "name": dive.dive_site.name,
                "description": dive.dive_site.description,
                "latitude": float(dive.dive_site.latitude)
                if dive.dive_site.latitude
                else None,
                "longitude": float(dive.dive_site.longitude)
                if dive.dive_site.longitude
                else None,
                "country": dive.dive_site.country,
                "region": dive.dive_site.region,
                "deleted_at": dive.dive_site.deleted_at.isoformat()
                if dive.dive_site.deleted_at
                else None,
            }

        # Get diving center information (already eagerly loaded)
        diving_center_info = None
        if dive.diving_center:
            diving_center_info = {
                "id": dive.diving_center.id,
                "name": dive.diving_center.name,
                "description": dive.diving_center.description,
                "email": dive.diving_center.email,
                "phone": dive.diving_center.phone,
                "website": dive.diving_center.website,
                "latitude": float(dive.diving_center.latitude)
                if dive.diving_center.latitude
                else None,
                "longitude": float(dive.diving_center.longitude)
                if dive.diving_center.longitude
                else None,
                "logo_url": dive.diving_center.logo_url,
                "logo_full_url": r2_storage.get_photo_url(dive.diving_center.logo_url)
                if getattr(dive.diving_center, "logo_url", None)
                else None,
            }

        # Get tags (already eagerly loaded via selectinload)
        tags_list = [{"id": t.tag.id, "name": t.tag.name} for t in dive.tags if t.tag]

        # Get buddies (already eagerly loaded)
        buddies_list = [
            {
                "id": buddy.id,
                "username": buddy.username,
                "name": buddy.name,
                "avatar_url": buddy.avatar_url,
                "avatar_full_url": _get_cached_avatar_url(
                    buddy.avatar_url,
                    buddy.avatar_type.value
                    if hasattr(buddy.avatar_type, "value")
                    else str(buddy.avatar_type),
                )
                if buddy.avatar_url
                else None,
            }
            for buddy in dive.buddies
        ]

        # Parse dive information
        parsed_info = parse_dive_information_text(dive.dive_information)

        user_info, user_avatar_url, user_avatar_full_url = _build_user_public_info(
            dive.user
        )

        dive_dict = {
            "id": dive.id,
            "user_id": dive.user_id,
            "dive_site_id": dive.dive_site_id,
            "diving_center_id": dive.diving_center_id,
            "selected_route_id": dive.selected_route_id,
            "name": dive.name,
            "is_private": dive.is_private,
            "dive_information": dive.dive_information,
            "max_depth": float(dive.max_depth) if dive.max_depth else None,
            "average_depth": float(dive.average_depth) if dive.average_depth else None,
            "gas_bottles_used": dive.gas_bottles_used,
            "suit_type": dive.suit_type.value if dive.suit_type else None,
            "difficulty_code": dive.difficulty.code if dive.difficulty else None,
            "difficulty_label": dive.difficulty.label if dive.difficulty else None,
            "visibility_rating": dive.visibility_rating,
            "user_rating": dive.user_rating,
            "dive_date": dive.dive_date.strftime("%Y-%m-%d"),
            "dive_time": dive.dive_time.strftime("%H:%M:%S")
            if dive.dive_time
            else None,
            "duration": dive.duration,
            "view_count": dive.view_count,
            "created_at": dive.created_at,
            "updated_at": dive.updated_at,
            "dive_site": dive_site_info,
            "diving_center": diving_center_info,
            "media": [],
            "tags": tags_list,
            "buddies": buddies_list,
            "user_username": dive.user.username if dive.user else None,
            "user": user_info,
            "avatar_url": user_avatar_url,
            "avatar_full_url": user_avatar_full_url,
            "buddy": parsed_info.get("buddy"),
            "sac": parsed_info.get("sac"),
            "otu": parsed_info.get("otu"),
            "cns": parsed_info.get("cns"),
            "water_temperature": parsed_info.get("water_temperature"),
            "deco_model": parsed_info.get("deco_model"),
            "weights": parsed_info.get("weights"),
        }
        dive_list.append(dive_dict)

    # Create and return the response object directly
    # Ensure match_types keys are strings for Pydantic validation
    str_match_types = None
    if match_types:
        str_match_types = {str(k): v for k, v in match_types.items()}

    return DiveListResponse(
        items=dive_list,
        total=total_count,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        has_next_page=has_next_page,
        has_prev_page=has_prev_page,
        match_types=str_match_types,
    )


@router.get("/{dive_id}", response_model=DiveResponse)
def get_dive(
    dive_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user_optional),
):
    """Get a specific dive by ID. Can view own dives and public dives from other users. Unauthenticated users can view public dives."""
    # Check if user is authenticated and enabled
    if current_user and not current_user.enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled"
        )

    # Query dive with user information and eager load difficulty
    dive = (
        db.query(Dive)
        .options(joinedload(Dive.difficulty))
        .join(User, Dive.user_id == User.id)
        .filter(Dive.id == dive_id)
        .first()
    )

    if not dive:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dive not found"
        )

    # Check access permissions
    if current_user:
        # Authenticated user - can see own dives and public dives from others
        if dive.user_id != current_user.id and dive.is_private:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="This dive is private"
            )
    else:
        # Unauthenticated user - can only see public dives
        if dive.is_private:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="This dive is private"
            )

    # Increment view count (only for public dives or when viewing own dives)
    if not dive.is_private or (current_user and dive.user_id == current_user.id):
        # Increment view count in the background without blocking the response
        from app.utils import increment_view_count

        background_tasks.add_task(increment_view_count, db, Dive, dive.id)

    # Get dive site information if available
    dive_site_info = None
    if dive.dive_site_id:
        dive_site = db.query(DiveSite).filter(DiveSite.id == dive.dive_site_id).first()
        if dive_site:
            dive_site_info = {
                "id": dive_site.id,
                "name": dive_site.name,
                "description": dive_site.description,
                "latitude": float(dive_site.latitude) if dive_site.latitude else None,
                "longitude": float(dive_site.longitude)
                if dive_site.longitude
                else None,
                "country": dive_site.country,
                "region": dive_site.region,
                "deleted_at": dive_site.deleted_at.isoformat()
                if dive_site.deleted_at
                else None,
            }

    # Get diving center information if available
    diving_center_info = None
    if dive.diving_center_id:
        diving_center = (
            db.query(DivingCenter)
            .filter(DivingCenter.id == dive.diving_center_id)
            .first()
        )
        if diving_center:
            diving_center_info = {
                "id": diving_center.id,
                "name": diving_center.name,
                "description": diving_center.description,
                "email": diving_center.email,
                "phone": diving_center.phone,
                "website": diving_center.website,
                "latitude": float(diving_center.latitude)
                if diving_center.latitude
                else None,
                "longitude": float(diving_center.longitude)
                if diving_center.longitude
                else None,
                "logo_url": diving_center.logo_url,
                "logo_full_url": r2_storage.get_photo_url(diving_center.logo_url)
                if diving_center.logo_url
                else None,
            }

    # Get tags for this dive
    dive_tags = (
        db.query(AvailableTag)
        .join(DiveTag)
        .filter(DiveTag.dive_id == dive.id)
        .order_by(AvailableTag.name.asc())
        .all()
    )
    tags_dict = [
        {
            "id": tag.id,
            "name": tag.name,
            "description": tag.description,
            "created_by": tag.created_by,
            "created_at": tag.created_at.isoformat() if tag.created_at else None,
        }
        for tag in dive_tags
    ]

    # Get buddies for this dive
    dive_buddies = (
        db.query(User).join(DiveBuddy).filter(DiveBuddy.dive_id == dive.id).all()
    )
    buddies_list = [
        {
            "id": buddy.id,
            "username": buddy.username,
            "name": buddy.name,
            "avatar_url": buddy.avatar_url,
            "avatar_full_url": _get_cached_avatar_url(
                buddy.avatar_url,
                buddy.avatar_type.value
                if hasattr(buddy.avatar_type, "value")
                else str(buddy.avatar_type),
            )
            if buddy.avatar_url
            else None,
        }
        for buddy in dive_buddies
    ]

    # Parse dive information to extract individual fields
    parsed_info = parse_dive_information_text(dive.dive_information)

    # Get selected route information if available
    selected_route_info = None
    if dive.selected_route_id:
        from app.models import DiveRoute

        selected_route = (
            db.query(DiveRoute)
            .options(joinedload(DiveRoute.creator))
            .filter(DiveRoute.id == dive.selected_route_id)
            .first()
        )
        if selected_route:
            selected_route_info = {
                "id": selected_route.id,
                "name": selected_route.name,
                "description": selected_route.description,
                "route_type": selected_route.route_type,
                "route_data": selected_route.route_data,
                "created_by": selected_route.created_by,
                "creator_username": selected_route.creator.username
                if selected_route.creator
                else None,
                "created_at": selected_route.created_at,
            }

    # Convert SQLAlchemy object to dictionary to avoid serialization issues
    dive_dict = {
        "id": dive.id,
        "user_id": dive.user_id,
        "dive_site_id": dive.dive_site_id,
        "diving_center_id": dive.diving_center_id,
        "selected_route_id": dive.selected_route_id,
        "name": dive.name,
        "is_private": dive.is_private,
        "dive_information": dive.dive_information,
        "max_depth": float(dive.max_depth) if dive.max_depth else None,
        "average_depth": float(dive.average_depth) if dive.average_depth else None,
        "gas_bottles_used": dive.gas_bottles_used,
        "suit_type": dive.suit_type.value if dive.suit_type else None,
        "difficulty_code": dive.difficulty.code if dive.difficulty else None,
        "difficulty_label": dive.difficulty.label if dive.difficulty else None,
        "visibility_rating": dive.visibility_rating,
        "user_rating": dive.user_rating,
        "dive_date": dive.dive_date.strftime("%Y-%m-%d"),
        "dive_time": dive.dive_time.strftime("%H:%M:%S") if dive.dive_time else None,
        "duration": dive.duration,
        "view_count": dive.view_count,
        "profile_xml_path": dive.profile_xml_path,
        "profile_sample_count": dive.profile_sample_count,
        "profile_max_depth": float(dive.profile_max_depth)
        if dive.profile_max_depth
        else None,
        "profile_duration_minutes": dive.profile_duration_minutes,
        "created_at": dive.created_at,
        "updated_at": dive.updated_at,
        "dive_site": dive_site_info,
        "diving_center": diving_center_info,
        "selected_route": selected_route_info,
        "media": [],
        "tags": tags_dict,
        "buddies": buddies_list,
        "user_username": dive.user.username if dive.user else None,
        "user": _build_user_public_info(dive.user)[0],
        "avatar_url": _build_user_public_info(dive.user)[1],
        "avatar_full_url": _build_user_public_info(dive.user)[2],
        # Add parsed fields from dive_information
        "buddy": parsed_info.get("buddy"),
        "sac": parsed_info.get("sac"),
        "otu": parsed_info.get("otu"),
        "cns": parsed_info.get("cns"),
        "water_temperature": parsed_info.get("water_temperature"),
        "deco_model": parsed_info.get("deco_model"),
        "weights": parsed_info.get("weights"),
    }

    return dive_dict


@router.get("/{dive_id}/details", response_model=dict)
def get_dive_details(
    dive_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user_optional),
):
    """Get detailed dive information including location and minimap data. Unauthenticated users can view public dives."""
    # Check if user is authenticated and enabled
    if current_user and not current_user.enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled"
        )

    # Query dive with user and dive site information, eager load difficulty for dive and dive site
    dive = (
        db.query(Dive)
        .options(
            joinedload(Dive.difficulty),
            joinedload(Dive.dive_site).joinedload(DiveSite.difficulty),
        )
        .join(User, Dive.user_id == User.id)
        .join(DiveSite, Dive.dive_site_id == DiveSite.id, isouter=True)
        .filter(Dive.id == dive_id)
        .first()
    )

    if not dive:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dive not found"
        )

    # Check access permissions
    if current_user:
        # Authenticated user - can see own dives and public dives from others
        if dive.user_id != current_user.id and dive.is_private:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="This dive is private"
            )
    else:
        # Unauthenticated user - can only see public dives
        if dive.is_private:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="This dive is private"
            )

    # Increment view count (only for public dives or when viewing own dives)
    if not dive.is_private or (current_user and dive.user_id == current_user.id):
        # Increment view count in the background without blocking the response
        from app.utils import increment_view_count

        background_tasks.add_task(increment_view_count, db, Dive, dive.id)

    # Get dive site information if available
    dive_site_info = None
    if dive.dive_site:
        dive_site_info = {
            "id": dive.dive_site.id,
            "name": dive.dive_site.name,
            "description": dive.dive_site.description,
            "latitude": float(dive.dive_site.latitude)
            if dive.dive_site.latitude
            else None,
            "longitude": float(dive.dive_site.longitude)
            if dive.dive_site.longitude
            else None,
            "country": dive.dive_site.country,
            "region": dive.dive_site.region,
            "difficulty_code": dive.dive_site.difficulty.code
            if dive.dive_site and dive.dive_site.difficulty
            else None,
            "difficulty_label": dive.dive_site.difficulty.label
            if dive.dive_site and dive.dive_site.difficulty
            else None,
            "max_depth": float(dive.dive_site.max_depth)
            if dive.dive_site.max_depth
            else None,
            "marine_life": dive.dive_site.marine_life,
            "safety_information": dive.dive_site.safety_information,
            "access_instructions": dive.dive_site.access_instructions,
        }

    # Get dive media
    media = db.query(DiveMedia).filter(DiveMedia.dive_id == dive_id).all()
    media_list = []
    for m in media:
        media_list.append(
            {
                "id": m.id,
                "media_type": m.media_type.value,
                "url": m.url,
                "description": m.description,
                "title": m.title,
                "thumbnail_url": m.thumbnail_url,
                "created_at": m.created_at,
            }
        )

    # Get dive tags
    tags = (
        db.query(AvailableTag)
        .join(DiveTag, AvailableTag.id == DiveTag.tag_id)
        .filter(DiveTag.dive_id == dive_id)
        .order_by(AvailableTag.name.asc())
        .all()
    )
    tags_list = []
    for t in tags:
        tags_list.append({"id": t.id, "name": t.name, "description": t.description})

    # Build response
    dive_details = {
        "id": dive.id,
        "user_id": dive.user_id,
        "user_username": dive.user.username,
        "dive_site_id": dive.dive_site_id,
        "name": dive.name,
        "is_private": dive.is_private,
        "dive_information": dive.dive_information,
        "max_depth": float(dive.max_depth) if dive.max_depth else None,
        "average_depth": float(dive.average_depth) if dive.average_depth else None,
        "gas_bottles_used": dive.gas_bottles_used,
        "suit_type": dive.suit_type.value if dive.suit_type else None,
        "difficulty_code": dive.difficulty.code if dive.difficulty else None,
        "difficulty_label": dive.difficulty.label if dive.difficulty else None,
        "visibility_rating": dive.visibility_rating,
        "user_rating": dive.user_rating,
        "dive_date": dive.dive_date.strftime("%Y-%m-%d"),
        "dive_time": dive.dive_time.strftime("%H:%M:%S") if dive.dive_time else None,
        "duration": dive.duration,
        "view_count": dive.view_count,
        "created_at": dive.created_at,
        "updated_at": dive.updated_at,
        "dive_site": dive_site_info,
        "media": media_list,
        "tags": tags_list,
    }

    return dive_details


@router.put("/{dive_id}", response_model=DiveResponse)
def update_dive(
    dive_id: int,
    dive_update: DiveUpdate,
    request: Request = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update a dive log entry"""
    if not current_user.enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled"
        )

    # Check if user is admin or owns the dive
    if current_user.is_admin:
        # Admins can edit any dive
        dive = db.query(Dive).filter(Dive.id == dive_id).first()
    else:
        # Regular users can only edit their own dives
        dive = (
            db.query(Dive)
            .filter(Dive.id == dive_id, Dive.user_id == current_user.id)
            .first()
        )

    if not dive:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dive not found"
        )

    update_payload = dive_update.model_dump(exclude_unset=True)
    orm_field_names = [
        k
        for k in update_payload
        if k not in ("tags", "buddies", "difficulty_code") and hasattr(dive, k)
    ]
    before_state = snapshot_orm_fields(dive, orm_field_names)
    if "difficulty_code" in update_payload:
        before_state["difficulty_id"] = dive.difficulty_id
    if dive_update.tags is not None:
        before_state["tags"] = [
            t.tag_id for t in db.query(DiveTag).filter(DiveTag.dive_id == dive_id).all()
        ]
    if dive_update.buddies is not None:
        before_state["buddies"] = [
            b.user_id
            for b in db.query(DiveBuddy).filter(DiveBuddy.dive_id == dive_id).all()
        ]

    # Validate dive site if provided
    if dive_update.dive_site_id:
        dive_site = (
            db.query(DiveSite).filter(DiveSite.id == dive_update.dive_site_id).first()
        )
        if not dive_site:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Dive site not found"
            )

    # Validate diving center if provided
    if dive_update.diving_center_id:
        diving_center = (
            db.query(DivingCenter)
            .filter(DivingCenter.id == dive_update.diving_center_id)
            .first()
        )
        if not diving_center:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Diving center not found"
            )

    # Validate selected route if provided
    if dive_update.selected_route_id:
        from app.models import DiveRoute

        selected_route = (
            db.query(DiveRoute)
            .filter(DiveRoute.id == dive_update.selected_route_id)
            .first()
        )
        if not selected_route:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Selected route not found"
            )
        # Ensure the route belongs to the same dive site if dive site is specified
        dive_site_id = (
            dive_update.dive_site_id
            if dive_update.dive_site_id is not None
            else dive.dive_site_id
        )
        if dive_site_id and selected_route.dive_site_id != dive_site_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected route must belong to the same dive site",
            )

    # Parse date and time if provided
    if dive_update.dive_date:
        try:
            dive_date = datetime.strptime(dive_update.dive_date, "%Y-%m-%d").date()
            dive.dive_date = dive_date
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid date format. Use YYYY-MM-DD",
            )

    if dive_update.dive_time:
        try:
            dive_time = datetime.strptime(dive_update.dive_time, "%H:%M:%S").time()
            dive.dive_time = dive_time
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid time format. Use HH:MM:SS",
            )

    # Update name if provided, or regenerate if dive site changed
    if dive_update.name is not None and dive_update.name.strip():
        dive.name = dive_update.name
    elif dive_update.dive_site_id and dive_update.dive_site_id != dive.dive_site_id:
        # Regenerate name if dive site changed
        dive_site = (
            db.query(DiveSite).filter(DiveSite.id == dive_update.dive_site_id).first()
        )
        if dive_site:
            dive.name = generate_dive_name(dive_site.name, dive.dive_date)
    elif dive_update.name is not None and not dive_update.name.strip():
        # If name is explicitly set to empty/whitespace, regenerate it
        if dive.dive_site_id:
            dive_site = (
                db.query(DiveSite).filter(DiveSite.id == dive.dive_site_id).first()
            )
            if dive_site:
                dive.name = generate_dive_name(dive_site.name, dive.dive_date)

    # Update other fields (exclude difficulty_code - handle separately)
    update_data = dive_update.model_dump(exclude_unset=True)

    # Convert difficulty_code to difficulty_id if provided
    if "difficulty_code" in update_data:
        difficulty_code = update_data.pop("difficulty_code")
        dive.difficulty_id = get_difficulty_id_by_code(db, difficulty_code)

    for field, value in update_data.items():
        if field not in ["dive_date", "dive_time", "name", "tags", "buddies"]:
            setattr(dive, field, value)

    # Handle buddy updates if provided
    if dive_update.buddies is not None:
        # Get current buddies for this dive
        current_buddies = db.query(DiveBuddy).filter(DiveBuddy.dive_id == dive_id).all()
        current_buddy_ids = [buddy.user_id for buddy in current_buddies]

        # Validate all buddy user IDs exist and have public visibility
        buddy_ids = list(set(dive_update.buddies))  # Remove duplicates
        buddy_users = (
            db.query(User)
            .filter(
                User.id.in_(buddy_ids),
                User.enabled == True,
                User.buddy_visibility == "public",
            )
            .all()
        )

        # Check if all requested buddies were found and valid
        found_buddy_ids = {user.id for user in buddy_users}
        missing_buddy_ids = set(buddy_ids) - found_buddy_ids

        if missing_buddy_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Some user IDs are invalid or users have private visibility. {len(missing_buddy_ids)} user(s) could not be added.",
            )

        # Prevent adding yourself as a buddy
        if current_user.id in buddy_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot add yourself as a buddy",
            )

        # Add new buddies
        for buddy_user in buddy_users:
            if buddy_user.id not in current_buddy_ids:
                new_dive_buddy = DiveBuddy(dive_id=dive_id, user_id=buddy_user.id)
                db.add(new_dive_buddy)

        # Remove buddies that are no longer selected
        for current_buddy in current_buddies:
            if current_buddy.user_id not in buddy_ids:
                db.delete(current_buddy)

    # Handle tag updates if provided
    if dive_update.tags is not None:
        # Get current tags for this dive
        current_tags = db.query(DiveTag).filter(DiveTag.dive_id == dive_id).all()
        current_tag_ids = [tag.tag_id for tag in current_tags]

        # Add new tags
        for tag_id in dive_update.tags:
            if tag_id not in current_tag_ids:
                # Verify tag exists
                available_tag = (
                    db.query(AvailableTag).filter(AvailableTag.id == tag_id).first()
                )
                if not available_tag:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Tag with ID {tag_id} not found",
                    )

                # Create new dive tag
                new_dive_tag = DiveTag(dive_id=dive_id, tag_id=tag_id)
                db.add(new_dive_tag)

        # Remove tags that are no longer selected
        for current_tag in current_tags:
            if current_tag.tag_id not in dive_update.tags:
                db.delete(current_tag)

    after_state = snapshot_orm_fields(dive, orm_field_names)
    if "difficulty_code" in update_payload or "difficulty_id" in before_state:
        after_state["difficulty_id"] = dive.difficulty_id
    if dive_update.tags is not None:
        after_state["tags"] = list(dive_update.tags)
    if dive_update.buddies is not None:
        after_state["buddies"] = list(dive_update.buddies)

    log_entity_mutation(
        db,
        "dive",
        dive.id,
        "update",
        current_user,
        request=request,
        before_state=before_state,
        after_state=after_state,
    )

    dive.updated_at = datetime.now(UTC)
    db.commit()

    # Eager load difficulty for response
    dive = (
        db.query(Dive)
        .options(joinedload(Dive.difficulty))
        .filter(Dive.id == dive_id)
        .first()
    )

    # Get dive site information if available
    dive_site_info = None
    if dive.dive_site_id:
        dive_site = db.query(DiveSite).filter(DiveSite.id == dive.dive_site_id).first()
        if dive_site:
            dive_site_info = {
                "id": dive_site.id,
                "name": dive_site.name,
                "description": dive_site.description,
                "latitude": float(dive_site.latitude) if dive_site.latitude else None,
                "longitude": float(dive_site.longitude)
                if dive_site.longitude
                else None,
                "country": dive_site.country,
                "region": dive_site.region,
                "deleted_at": dive_site.deleted_at.isoformat()
                if dive_site.deleted_at
                else None,
            }

    # Get diving center information if available
    diving_center_info = None
    if dive.diving_center_id:
        diving_center = (
            db.query(DivingCenter)
            .filter(DivingCenter.id == dive.diving_center_id)
            .first()
        )
        if diving_center:
            diving_center_info = {
                "id": diving_center.id,
                "name": diving_center.name,
                "description": diving_center.description,
                "email": diving_center.email,
                "phone": diving_center.phone,
                "website": diving_center.website,
                "latitude": float(diving_center.latitude)
                if diving_center.latitude
                else None,
                "longitude": float(diving_center.longitude)
                if diving_center.longitude
                else None,
                "logo_url": diving_center.logo_url,
                "logo_full_url": r2_storage.get_photo_url(diving_center.logo_url)
                if diving_center.logo_url
                else None,
            }

    # Get tags for this dive
    dive_tags = (
        db.query(AvailableTag)
        .join(DiveTag)
        .filter(DiveTag.dive_id == dive.id)
        .order_by(AvailableTag.name.asc())
        .all()
    )
    tags_dict = [
        {
            "id": tag.id,
            "name": tag.name,
            "description": tag.description,
            "created_by": tag.created_by,
            "created_at": tag.created_at.isoformat() if tag.created_at else None,
        }
        for tag in dive_tags
    ]

    # Get buddies for this dive
    dive_buddies = (
        db.query(User).join(DiveBuddy).filter(DiveBuddy.dive_id == dive.id).all()
    )
    buddies_list = [
        {
            "id": buddy.id,
            "username": buddy.username,
            "name": buddy.name,
            "avatar_url": buddy.avatar_url,
            "avatar_full_url": _get_cached_avatar_url(
                buddy.avatar_url,
                buddy.avatar_type.value
                if hasattr(buddy.avatar_type, "value")
                else str(buddy.avatar_type),
            )
            if buddy.avatar_url
            else None,
        }
        for buddy in dive_buddies
    ]

    # Get selected route information if available
    selected_route_info = None
    if dive.selected_route_id:
        from app.models import DiveRoute

        selected_route = (
            db.query(DiveRoute)
            .options(joinedload(DiveRoute.creator))
            .filter(DiveRoute.id == dive.selected_route_id)
            .first()
        )
        if selected_route:
            selected_route_info = {
                "id": selected_route.id,
                "name": selected_route.name,
                "description": selected_route.description,
                "route_type": selected_route.route_type,
                "route_data": selected_route.route_data,
                "created_by": selected_route.created_by,
                "creator_username": selected_route.creator.username
                if selected_route.creator
                else None,
                "created_at": selected_route.created_at,
            }

    # Convert SQLAlchemy object to dictionary to avoid serialization issues
    dive_dict = {
        "id": dive.id,
        "user_id": dive.user_id,
        "dive_site_id": dive.dive_site_id,
        "diving_center_id": dive.diving_center_id,
        "selected_route_id": dive.selected_route_id,
        "name": dive.name,
        "is_private": dive.is_private,
        "dive_information": dive.dive_information,
        "max_depth": float(dive.max_depth) if dive.max_depth else None,
        "average_depth": float(dive.average_depth) if dive.average_depth else None,
        "gas_bottles_used": dive.gas_bottles_used,
        "suit_type": dive.suit_type.value if dive.suit_type else None,
        "difficulty_code": dive.difficulty.code if dive.difficulty else None,
        "difficulty_label": dive.difficulty.label if dive.difficulty else None,
        "visibility_rating": dive.visibility_rating,
        "user_rating": dive.user_rating,
        "dive_date": dive.dive_date.strftime("%Y-%m-%d"),
        "dive_time": dive.dive_time.strftime("%H:%M:%S") if dive.dive_time else None,
        "duration": dive.duration,
        "view_count": dive.view_count,
        "created_at": dive.created_at,
        "updated_at": dive.updated_at,
        "dive_site": dive_site_info,
        "diving_center": diving_center_info,
        "selected_route": selected_route_info,
        "media": [],
        "tags": tags_dict,
        "buddies": buddies_list,
        "user_username": current_user.username,
        "user": _build_user_public_info(current_user)[0],
        "avatar_url": _build_user_public_info(current_user)[1],
        "avatar_full_url": _build_user_public_info(current_user)[2],
    }

    return dive_dict


@router.delete("/{dive_id}")
def delete_dive(
    dive_id: int,
    request: Request = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a dive log entry"""
    if not current_user.enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled"
        )

    dive = (
        db.query(Dive)
        .filter(Dive.id == dive_id, Dive.user_id == current_user.id)
        .first()
    )
    if not dive:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dive not found"
        )

    before_state = {
        "name": dive.name,
        "dive_site_id": dive.dive_site_id,
        "diving_center_id": dive.diving_center_id,
        "max_depth": float(dive.max_depth) if dive.max_depth else None,
        "duration": dive.duration,
    }
    log_entity_mutation(
        db,
        "dive",
        dive.id,
        "delete",
        current_user,
        request=request,
        before_state=before_state,
    )

    db.delete(dive)
    db.commit()

    return {"message": "Dive deleted successfully"}


# Buddy Management Endpoints
@router.post("/{dive_id}/buddies")
def add_buddies_to_dive(
    dive_id: int,
    request: AddBuddiesRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Add one or more buddies to a dive. Only dive owner can add buddies."""
    if not current_user.enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled"
        )

    # Check if dive exists and user owns it
    dive = db.query(Dive).filter(Dive.id == dive_id).first()
    if not dive:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dive not found"
        )

    # Only dive owner can add buddies
    if dive.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the dive owner can add buddies",
        )

    # Validate all buddy user IDs exist and have public visibility
    # Remove duplicates to prevent adding the same buddy multiple times
    buddy_ids = list(set(request.buddy_ids))
    # Query all buddy users at once for efficient validation
    buddy_users = (
        db.query(User)
        .filter(
            User.id.in_(buddy_ids),
            User.enabled == True,
            User.buddy_visibility == "public",
        )
        .all()
    )

    # Check if all requested buddies were found and valid
    found_buddy_ids = {user.id for user in buddy_users}
    missing_buddy_ids = set(buddy_ids) - found_buddy_ids

    if missing_buddy_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Some user IDs are invalid or users have private visibility. {len(missing_buddy_ids)} user(s) could not be added.",
        )

    # Prevent adding yourself as a buddy
    if current_user.id in buddy_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot add yourself as a buddy",
        )

    # Add buddies (skip if already exists due to unique constraint)
    added_count = 0
    for buddy_user in buddy_users:
        existing_buddy = (
            db.query(DiveBuddy)
            .filter(DiveBuddy.dive_id == dive_id, DiveBuddy.user_id == buddy_user.id)
            .first()
        )

        if not existing_buddy:
            dive_buddy = DiveBuddy(dive_id=dive_id, user_id=buddy_user.id)
            db.add(dive_buddy)
            added_count += 1

    db.commit()

    return {
        "message": f"Added {added_count} buddy(ies) to dive",
        "added_count": added_count,
    }


@router.put("/{dive_id}/buddies")
def replace_dive_buddies(
    dive_id: int,
    request: ReplaceBuddiesRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Replace the entire buddy list for a dive. Only dive owner can use this."""
    if not current_user.enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled"
        )

    # Check if dive exists and user owns it
    dive = db.query(Dive).filter(Dive.id == dive_id).first()
    if not dive:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dive not found"
        )

    # Only dive owner can replace buddies
    if dive.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the dive owner can replace buddies",
        )

    # Validate all buddy user IDs exist and have public visibility
    buddy_ids = list(set(request.buddy_ids))  # Remove duplicates
    if buddy_ids:  # Only validate if list is not empty
        buddy_users = (
            db.query(User)
            .filter(
                User.id.in_(buddy_ids),
                User.enabled == True,
                User.buddy_visibility == "public",
            )
            .all()
        )

        # Check if all requested buddies were found and valid
        found_buddy_ids = {user.id for user in buddy_users}
        missing_buddy_ids = set(buddy_ids) - found_buddy_ids

        if missing_buddy_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Some user IDs are invalid or users have private visibility. {len(missing_buddy_ids)} user(s) could not be added.",
            )

        # Prevent adding yourself as a buddy
        if current_user.id in buddy_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot add yourself as a buddy",
            )

    # Get current buddies
    current_buddies = db.query(DiveBuddy).filter(DiveBuddy.dive_id == dive_id).all()
    current_buddy_ids = {buddy.user_id for buddy in current_buddies}

    # Remove buddies that are no longer in the list
    for current_buddy in current_buddies:
        if current_buddy.user_id not in buddy_ids:
            db.delete(current_buddy)

    # Add new buddies
    for buddy_id in buddy_ids:
        if buddy_id not in current_buddy_ids:
            dive_buddy = DiveBuddy(dive_id=dive_id, user_id=buddy_id)
            db.add(dive_buddy)

    db.commit()

    return {"message": "Buddies updated successfully"}


@router.delete("/{dive_id}/buddies/{user_id}")
def remove_buddy_from_dive(
    dive_id: int,
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Remove a buddy from a dive. Can be called by dive owner or the buddy themselves."""
    if not current_user.enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled"
        )

    # Check if dive exists
    dive = db.query(Dive).filter(Dive.id == dive_id).first()
    if not dive:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dive not found"
        )

    # Check if user is the dive owner or the buddy themselves
    is_owner = dive.user_id == current_user.id
    is_buddy = user_id == current_user.id

    if not (is_owner or is_buddy):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the dive owner or the buddy themselves can remove a buddy",
        )

    # Find the buddy relationship
    dive_buddy = (
        db.query(DiveBuddy)
        .filter(DiveBuddy.dive_id == dive_id, DiveBuddy.user_id == user_id)
        .first()
    )

    if not dive_buddy:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Buddy relationship not found"
        )

    # Remove the buddy
    db.delete(dive_buddy)
    db.commit()

    return {"message": "Buddy removed successfully"}
