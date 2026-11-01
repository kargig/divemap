"""
Dive Routes API Router

Handles CRUD operations for dive routes with proper authentication,
validation, and soft delete support.
"""

import html
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    Request,
    Response,
    status,
)
from slowapi.util import get_remote_address
from sqlalchemy import String, and_, asc, desc, func, or_
from sqlalchemy.orm import Session, joinedload

from app.auth import get_current_active_user, get_current_user_optional
from app.database import get_db
from app.limiter import skip_rate_limit_for_admin
from app.models import Dive, DiveRoute, DiveSite, User
from app.schemas import (
    DiveRouteCreate,
    DiveRouteListResponse,
    DiveRouteResponse,
    DiveRouteUpdate,
    DiveRouteWithDetails,
    RouteDeletionCheck,
)
from app.services.entity_audit_service import log_entity_mutation, snapshot_orm_fields
from app.services.route_analytics_service import RouteAnalyticsService
from app.services.route_deletion_service import RouteDeletionService
from app.services.route_export_service import RouteExportService
from app.utils import slugify

# Constants for rate limiting
RATE_LIMITS = {
    "export": "30/minute",
    "create": "10/minute",
    "update": "20/minute",
    "delete": "5/minute",
    "share": "30/minute",
    "view": "200/minute",
    "copy": "50/minute",
    "interaction": "100/minute",
}

# Constants for validation
MAX_ROUTE_NAME_LENGTH = 255
MAX_ROUTE_DESCRIPTION_LENGTH = 1000
VALID_INTERACTION_TYPES = [
    "view",
    "copy",
    "share",
    "download",
    "export",
    "like",
    "bookmark",
]
VALID_SHARE_METHODS = ["link", "email", "social"]
VALID_EXPORT_FORMATS = ["gpx", "kml"]

router = APIRouter()


def sanitize_input(text: str, max_length: int = None) -> str:
    """Sanitize user input to prevent XSS and other security issues"""
    if not text:
        return text

    # First unescape to handle any existing entities (prevents double-encoding)
    # Then escape to ensure a consistent single level of encoding
    sanitized = html.escape(html.unescape(text))

    # Limit length if specified
    if max_length and len(sanitized) > max_length:
        sanitized = sanitized[:max_length]

    return sanitized.strip()


def create_standard_response(
    data: Any, message: str = None, status_code: int = 200
) -> dict[str, Any]:
    """Create a standardized API response format"""
    response = {
        "success": True,
        "data": data,
        "timestamp": datetime.now(UTC).isoformat(),
    }

    if message:
        response["message"] = message

    return response


def create_error_response(
    message: str, status_code: int = 400, details: dict[str, Any] = None
) -> dict[str, Any]:
    """Create a standardized error response format"""
    response = {
        "success": False,
        "error": message,
        "timestamp": datetime.now(UTC).isoformat(),
    }

    if details:
        response["details"] = details

    return response


# Route Export Endpoints (must be before parameterized routes)


@router.get("/export-formats", response_model=list[dict])
async def get_export_formats():
    """Get list of available export formats"""
    export_service = RouteExportService()
    formats = export_service.get_export_formats()
    return formats


@router.get("/popular", response_model=DiveRouteListResponse)
async def get_popular_routes(
    limit: int = Query(
        10, ge=1, le=50, description="Number of popular routes to return"
    ),
    current_user: User = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Get most popular routes based on usage"""
    # Count dives per route
    route_usage = (
        db.query(Dive.selected_route_id, func.count(Dive.id).label("dive_count"))
        .filter(Dive.selected_route_id.isnot(None))
        .group_by(Dive.selected_route_id)
        .subquery()
    )

    # Get routes with usage counts
    routes_query = (
        db.query(DiveRoute)
        .options(joinedload(DiveRoute.creator))
        .join(route_usage, DiveRoute.id == route_usage.c.selected_route_id)
        .filter(DiveRoute.deleted_at.is_(None))
        .order_by(desc(route_usage.c.dive_count))
        .limit(limit)
    )

    routes = routes_query.all()

    return DiveRouteListResponse(
        routes=routes, total=len(routes), page=1, page_size=limit, total_pages=1
    )


@router.get("/{route_id}/export/{format}", response_class=Response)
@skip_rate_limit_for_admin(RATE_LIMITS["export"])
async def export_route(
    request: Request,
    route_id: int,
    format: str,
    current_user: User = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Export route to specified format (GPX, KML)"""

    # Get route with dive site
    route = (
        db.query(DiveRoute)
        .options(joinedload(DiveRoute.dive_site))
        .filter(and_(DiveRoute.id == route_id, DiveRoute.deleted_at.is_(None)))
        .first()
    )

    if not route:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Route not found"
        )

    # Validate format
    if format.lower() not in VALID_EXPORT_FORMATS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid format. Must be one of: {', '.join(VALID_EXPORT_FORMATS)}",
        )

    # Track export interaction
    analytics_service = RouteAnalyticsService(db)
    try:
        analytics_service.track_interaction(
            route_id=route_id,
            interaction_type="export",
            user_id=current_user.id if current_user else None,
            ip_address=get_remote_address(request),
            user_agent=request.headers.get("user-agent"),
            referrer=request.headers.get("referer"),
            extra_data={
                "export_format": format.lower(),
                "endpoint": str(request.url),
                "method": request.method,
            },
        )
    except Exception as e:
        # Log analytics failure but don't fail export
        print(f"Analytics tracking failed for export: {e}")

    # Export route
    export_service = RouteExportService()

    try:
        if format.lower() == "gpx":
            content = export_service.export_to_gpx(route, route.dive_site)
            media_type = "application/gpx+xml"
            filename = f"{sanitize_input(route.name).replace(' ', '_')}.gpx"
        elif format.lower() == "kml":
            content = export_service.export_to_kml(route, route.dive_site)
            media_type = "application/vnd.google-earth.kml+xml"
            filename = f"{sanitize_input(route.name).replace(' ', '_')}.kml"
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported export format",
            )

        return Response(
            content=content,
            media_type=media_type,
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Content-Type": f"{media_type}; charset=utf-8",
            },
        )

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Export failed: {str(e)}",
        )


@router.post("/", response_model=DiveRouteResponse)
@skip_rate_limit_for_admin(RATE_LIMITS["create"])
async def create_route(
    request: Request,
    route_data: DiveRouteCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Create a new dive route"""
    # Sanitize input data
    sanitized_name = sanitize_input(route_data.name, MAX_ROUTE_NAME_LENGTH)
    sanitized_description = sanitize_input(
        route_data.description, MAX_ROUTE_DESCRIPTION_LENGTH
    )

    # Validate input lengths
    if not sanitized_name or len(sanitized_name.strip()) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Route name is required and cannot be empty",
        )

    # Verify dive site exists
    dive_site = (
        db.query(DiveSite).filter(DiveSite.id == route_data.dive_site_id).first()
    )
    if not dive_site:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dive site not found"
        )

    # Create route
    db_route = DiveRoute(
        dive_site_id=route_data.dive_site_id,
        created_by=current_user.id,
        name=sanitized_name,
        description=sanitized_description,
        route_data=route_data.route_data,
        route_type=route_data.route_type,
    )

    db.add(db_route)
    db.flush()
    log_entity_mutation(
        db,
        "dive_route",
        db_route.id,
        "create",
        current_user,
        request=request,
        after_state={
            "name": db_route.name,
            "dive_site_id": db_route.dive_site_id,
            "route_type": db_route.route_type.value
            if hasattr(db_route.route_type, "value")
            else str(db_route.route_type),
        },
    )
    db.commit()
    db.refresh(db_route)

    return db_route


@router.get("/{route_id}", response_model=DiveRouteWithDetails)
async def get_route(
    route_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Get a specific dive route by ID"""
    route = (
        db.query(DiveRoute)
        .filter(and_(DiveRoute.id == route_id, DiveRoute.deleted_at.is_(None)))
        .first()
    )

    if not route:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Route not found"
        )

    if (
        route.dive_site
        and route.dive_site.deleted_at is not None
        and not (current_user and current_user.is_admin)
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Route not found"
        )

    # Increment view count in the background without blocking the response
    from app.utils import increment_view_count

    background_tasks.add_task(increment_view_count, db, DiveRoute, route.id)

    # Add related data
    route_dict = route.__dict__.copy()
    route_dict["dive_site"] = (
        {
            "id": route.dive_site.id,
            "name": route.dive_site.name,
            "country": route.dive_site.country,
            "region": route.dive_site.region,
            "deleted_at": route.dive_site.deleted_at,
        }
        if route.dive_site
        else None
    )

    route_dict["creator"] = (
        {
            "id": route.creator.id,
            "username": route.creator.username,
            "name": route.creator.name,
        }
        if route.creator
        else None
    )

    return route_dict


@router.put("/{route_id}", response_model=DiveRouteResponse)
@skip_rate_limit_for_admin(RATE_LIMITS["update"])
async def update_route(
    request: Request,
    route_id: int,
    route_data: DiveRouteUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Update a dive route (creator only)"""
    route = (
        db.query(DiveRoute)
        .filter(and_(DiveRoute.id == route_id, DiveRoute.deleted_at.is_(None)))
        .first()
    )

    if not route:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Route not found"
        )

    # Check permissions
    if route.created_by != current_user.id and not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this route",
        )

    # Update fields with sanitization
    update_data = route_data.model_dump(exclude_unset=True)
    before_state = snapshot_orm_fields(route, update_data.keys())
    for field, value in update_data.items():
        if field == "name" and value:
            sanitized_value = sanitize_input(value, MAX_ROUTE_NAME_LENGTH)
            if not sanitized_value or len(sanitized_value.strip()) == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Route name cannot be empty",
                )
            setattr(route, field, sanitized_value)
        elif field == "description" and value:
            sanitized_value = sanitize_input(value, MAX_ROUTE_DESCRIPTION_LENGTH)
            setattr(route, field, sanitized_value)
        else:
            setattr(route, field, value)

    after_state = snapshot_orm_fields(route, before_state.keys())
    log_entity_mutation(
        db,
        "dive_route",
        route.id,
        "update",
        current_user,
        request=request,
        before_state=before_state,
        after_state=after_state,
    )

    db.commit()
    db.refresh(route)

    return route


@router.post("/{route_id}/hide")
@skip_rate_limit_for_admin(RATE_LIMITS["delete"])
async def hide_route(
    request: Request,
    route_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Hide a route (soft delete) - can be done even if other users' dives use it"""
    deletion_service = RouteDeletionService(db)

    # Check if soft delete is allowed
    deletion_check = deletion_service.can_delete_route(
        route_id, current_user, soft_delete=True
    )
    if not deletion_check.can_delete:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=deletion_check.reason
        )

    route = (
        db.query(DiveRoute)
        .filter(and_(DiveRoute.id == route_id, DiveRoute.deleted_at.is_(None)))
        .first()
    )
    before_state = None
    if route:
        before_state = {
            "name": route.name,
            "description": route.description,
            "route_type": route.route_type.value
            if hasattr(route.route_type, "value")
            else str(route.route_type),
        }

    # Perform soft delete without committing so audit shares the transaction
    success = deletion_service.soft_delete_route(route_id, current_user, commit=False)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Failed to hide route"
        )

    log_entity_mutation(
        db,
        "dive_route",
        route_id,
        "soft_delete",
        current_user,
        request=request,
        before_state=before_state,
    )
    db.commit()

    return {"message": "Route hidden successfully"}


@router.delete("/{route_id}")
@skip_rate_limit_for_admin(RATE_LIMITS["delete"])
async def delete_route(
    request: Request,
    route_id: int,
    migration_route_id: int | None = Query(
        None, description="Route ID to migrate dives to"
    ),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Permanently delete a dive route - only if no other users' dives use it"""
    deletion_service = RouteDeletionService(db)

    # Check if hard delete is allowed
    deletion_check = deletion_service.can_delete_route(
        route_id, current_user, soft_delete=False
    )
    if not deletion_check.can_delete:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=deletion_check.reason
        )

    route = (
        db.query(DiveRoute)
        .filter(and_(DiveRoute.id == route_id, DiveRoute.deleted_at.is_(None)))
        .first()
    )
    before_state = None
    if route:
        before_state = {
            "name": route.name,
            "description": route.description,
            "route_type": route.route_type.value
            if hasattr(route.route_type, "value")
            else str(route.route_type),
            "route_data": route.route_data,
        }

    # Perform hard delete without committing so audit shares the transaction
    success = deletion_service.hard_delete_route(
        route_id=route_id,
        user=current_user,
        migrate_to_route_id=migration_route_id,
        commit=False,
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Failed to delete route"
        )

    log_entity_mutation(
        db,
        "dive_route",
        route_id,
        "hard_delete",
        current_user,
        request=request,
        before_state=before_state,
        metadata={"migration_route_id": migration_route_id},
    )
    db.commit()

    return {"message": "Route deleted successfully"}


@router.post("/{route_id}/restore", response_model=DiveRouteResponse)
@skip_rate_limit_for_admin(RATE_LIMITS["delete"])
async def restore_route(
    request: Request,
    route_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Restore a soft-deleted route (creator or admin only)"""
    deletion_service = RouteDeletionService(db)

    success = deletion_service.restore_route(
        route_id=route_id, user=current_user, commit=False
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to restore route or insufficient permissions",
        )

    db.flush()
    route = db.query(DiveRoute).filter(DiveRoute.id == route_id).first()
    log_entity_mutation(
        db,
        "dive_route",
        route_id,
        "restore",
        current_user,
        request=request,
        after_state={
            "name": route.name if route else None,
            "description": route.description if route else None,
        },
    )
    db.commit()
    if route:
        db.refresh(route)
    return route


@router.get("/{route_id}/deletion-check", response_model=RouteDeletionCheck)
async def check_route_deletion(
    route_id: int,
    soft_delete: bool = Query(False, description="Check for soft delete permission"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Check if a route can be deleted (soft or hard) and get migration options"""
    deletion_service = RouteDeletionService(db)
    deletion_check = deletion_service.can_delete_route(
        route_id, current_user, soft_delete=soft_delete
    )
    return deletion_check


@router.get("/", response_model=DiveRouteListResponse)
async def list_routes(
    dive_site_id: int | None = Query(None, description="Filter by dive site ID"),
    created_by: int | None = Query(None, description="Filter by creator ID"),
    route_type: str | None = Query(None, description="Filter by route type"),
    search: str | None = Query(
        None, description="Search in route names and descriptions"
    ),
    poi_types: list[str] | None = Query(
        None,
        description="Filter routes containing specific POI marker types (e.g., 'wreck', 'coral')",
    ),
    poi_search: str | None = Query(
        None, description="Search for text within POI comments"
    ),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    sort_by: str = Query("created_at", description="Sort field"),
    sort_order: str = Query("desc", description="Sort order (asc/desc)"),
    current_user: User = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """List dive routes with filtering and pagination"""
    # Sanitize search input
    sanitized_search = sanitize_input(search) if search else None
    sanitized_poi_search = sanitize_input(poi_search) if poi_search else None

    # Build query
    query = (
        db.query(DiveRoute)
        .options(joinedload(DiveRoute.creator), joinedload(DiveRoute.dive_site))
        .filter(DiveRoute.deleted_at.is_(None))
    )

    # Apply filters
    if dive_site_id:
        query = query.filter(DiveRoute.dive_site_id == dive_site_id)

    if created_by:
        query = query.filter(DiveRoute.created_by == created_by)

    if route_type:
        query = query.filter(DiveRoute.route_type == route_type)

    if sanitized_search:
        search_filter = or_(
            DiveRoute.name.ilike(f"%{sanitized_search}%"),
            DiveRoute.description.ilike(f"%{sanitized_search}%"),
        )
        query = query.filter(search_filter)

    if poi_types:
        poi_filters = []
        for marker_type in poi_types:
            search_fragment = f'{{"properties": {{"markerType": "{marker_type}"}}}}'
            poi_filters.append(
                func.json_contains(DiveRoute.route_data, search_fragment, "$.features")
            )
        query = query.filter(or_(*poi_filters))

    if sanitized_poi_search:
        # Since JSON_SEARCH with wildcards might be complex depending on MySQL version and SQLAlchemy dialects,
        # we can use a simpler approach of casting to string and using LIKE on lowercased values for comment searches.
        # This handles case-sensitivity issues with casted JSON in MySQL.
        query = query.filter(
            func.lower(DiveRoute.route_data.cast(String)).like(
                func.lower(f"%{sanitized_poi_search}%")
            )
        )

    # Apply sorting
    if sort_by == "name":
        sort_column = DiveRoute.name
    elif sort_by == "created_at":
        sort_column = DiveRoute.created_at
    elif sort_by == "updated_at":
        sort_column = DiveRoute.updated_at
    elif sort_by == "view_count":
        sort_column = DiveRoute.view_count
    else:
        sort_column = DiveRoute.created_at

    if sort_order == "asc":
        query = query.order_by(asc(sort_column))
    else:
        query = query.order_by(desc(sort_column))

    # Get total count
    total = query.count()

    # Apply pagination
    offset = (page - 1) * page_size
    routes = query.offset(offset).limit(page_size).all()

    # Transform to DiveRouteWithDetails format manually to ensure nested dicts are populated
    # Pydantic v2 usually handles ORM objects if from_attributes=True, but let's be explicit if needed.
    # Actually, schema handles it. Let's return the objects directly.
    # BUT, we need to make sure the Pydantic model DiveRouteWithDetails can serialize the SQLAlchemy objects.
    # The schema has from_attributes=True.

    # We might need to manually construct the dicts if Pydantic doesn't auto-resolve relationships for us
    # in the way DiveRouteWithDetails expects (it expects 'dive_site' key, which exists on the ORM object).

    # Let's try returning routes directly first, as they are ORM objects with loaded relationships.

    return DiveRouteListResponse(
        routes=routes,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size,
    )


@router.post("/{route_id}/share", response_model=dict)
@skip_rate_limit_for_admin(RATE_LIMITS["share"])
async def share_route(
    request: Request,
    route_id: int,
    share_type: str = Query(
        "public", description="Type of sharing: public, private, community"
    ),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Generate a shareable link for a route"""
    route = (
        db.query(DiveRoute)
        .filter(and_(DiveRoute.id == route_id, DiveRoute.deleted_at.is_(None)))
        .first()
    )

    if not route:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Route not found"
        )

    # Check permissions
    if route.created_by != current_user.id and not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only share your own routes",
        )

    # Generate shareable link using request host
    host = request.headers.get("host", "localhost")
    scheme = "https" if request.headers.get("x-forwarded-proto") == "https" else "http"
    base_url = f"{scheme}://{host}"
    slug = slugify(route.name)
    share_path = (
        f"/dive-routes/{route_id}/{slug}" if slug else f"/dive-routes/{route_id}"
    )
    share_url = f"{base_url}{share_path}"

    # Track share interaction
    analytics_service = RouteAnalyticsService(db)
    try:
        analytics_service.track_interaction(
            route_id=route_id,
            interaction_type="share",
            user_id=current_user.id,
            ip_address=get_remote_address(request),
            user_agent=request.headers.get("user-agent"),
            referrer=request.headers.get("referer"),
            extra_data={
                "share_type": share_type,
                "share_url": share_url,
                "endpoint": str(request.url),
                "method": request.method,
            },
        )
    except Exception as e:
        print(f"Analytics tracking failed for share: {e}")

    share_data = {
        "route_id": route_id,
        "route_name": sanitize_input(route.name),
        "share_url": share_url,
        "share_type": share_type,
        "shared_by": current_user.id,
        "shared_at": datetime.now(UTC).isoformat(),
        "expires_at": None,  # No expiration for now
        "access_count": 0,  # Would be tracked in a real implementation
    }

    share_data["message"] = f"Route '{sanitize_input(route.name)}' shared successfully"
    return share_data


@router.post("/{route_id}/interaction", response_model=dict)
@skip_rate_limit_for_admin(RATE_LIMITS["interaction"])
async def track_route_interaction(
    request: Request,
    route_id: int,
    interaction_type: str = Query(
        ..., description="Type of interaction: view, copy, share, download, export"
    ),
    current_user: User = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Track user interactions with routes for analytics"""
    route = (
        db.query(DiveRoute)
        .filter(and_(DiveRoute.id == route_id, DiveRoute.deleted_at.is_(None)))
        .first()
    )

    if not route:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Route not found"
        )

    # Validate interaction type
    if interaction_type not in VALID_INTERACTION_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid interaction type. Must be one of: {', '.join(VALID_INTERACTION_TYPES)}",
        )

    # Use analytics service to track interaction
    analytics_service = RouteAnalyticsService(db)

    try:
        analytics = analytics_service.track_interaction(
            route_id=route_id,
            interaction_type=interaction_type,
            user_id=current_user.id if current_user else None,
            ip_address=get_remote_address(request),
            user_agent=request.headers.get("user-agent"),
            referrer=request.headers.get("referer"),
            session_id=request.headers.get(
                "x-session-id"
            ),  # If you implement session tracking
            extra_data={"endpoint": str(request.url), "method": request.method},
        )

        interaction_data = {
            "route_id": route_id,
            "interaction_type": interaction_type,
            "user_id": current_user.id if current_user else None,
            "analytics_id": analytics.id,
            "timestamp": analytics.created_at.isoformat(),
        }
        interaction_data["message"] = (
            f"Interaction '{interaction_type}' tracked successfully"
        )
        return interaction_data

    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/{route_id}/community-stats", response_model=dict)
async def get_route_community_stats(
    route_id: int,
    current_user: User = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Get community statistics for a route (public endpoint)"""
    route = (
        db.query(DiveRoute)
        .filter(and_(DiveRoute.id == route_id, DiveRoute.deleted_at.is_(None)))
        .first()
    )

    if not route:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Route not found"
        )

    # Count dives using this route
    dive_count = db.query(Dive).filter(Dive.selected_route_id == route_id).count()

    # Count unique users who have used this route
    unique_users = (
        db.query(Dive.user_id)
        .filter(Dive.selected_route_id == route_id)
        .distinct()
        .count()
    )

    # Get recent usage (last 7 days)
    seven_days_ago = datetime.now(UTC) - timedelta(days=7)
    recent_dives = (
        db.query(Dive)
        .filter(
            and_(Dive.selected_route_id == route_id, Dive.created_at >= seven_days_ago)
        )
        .count()
    )

    # Calculate route complexity metrics
    waypoint_count = 0
    estimated_length = 0

    if route.route_data:
        if route.route_data.get("type") == "Feature":
            coords = route.route_data.get("geometry", {}).get("coordinates", [])
            waypoint_count = len(coords)
            estimated_length = waypoint_count * 0.1
        elif route.route_data.get("type") == "FeatureCollection":
            features = route.route_data.get("features", [])
            for feature in features:
                coords = feature.get("geometry", {}).get("coordinates", [])
                waypoint_count += len(coords)
            estimated_length = waypoint_count * 0.1

    stats_data = {
        "route_id": route_id,
        "route_name": sanitize_input(route.name),
        "community_stats": {
            "total_dives_using_route": dive_count,
            "unique_users_used_route": unique_users,
            "recent_dives_7_days": recent_dives,
            "waypoint_count": waypoint_count,
            "estimated_length_km": round(estimated_length, 2),
            "route_type": route.route_type,
            "has_description": bool(route.description),
            "created_at": route.created_at.isoformat(),
            "creator_username": sanitize_input(route.creator.username)
            if route.creator
            else "Unknown",
        },
        "generated_at": datetime.now(UTC).isoformat(),
    }
    return stats_data


@router.post("/{route_id}/view", response_model=dict)
@skip_rate_limit_for_admin(RATE_LIMITS["view"])
async def track_route_view(
    request: Request,
    route_id: int,
    current_user: User = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Track route view interaction"""
    route = (
        db.query(DiveRoute)
        .filter(and_(DiveRoute.id == route_id, DiveRoute.deleted_at.is_(None)))
        .first()
    )

    if not route:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Route not found"
        )

    # Track view interaction
    analytics_service = RouteAnalyticsService(db)
    try:
        analytics = analytics_service.track_interaction(
            route_id=route_id,
            interaction_type="view",
            user_id=current_user.id if current_user else None,
            ip_address=get_remote_address(request),
            user_agent=request.headers.get("user-agent"),
            referrer=request.headers.get("referer"),
            extra_data={
                "endpoint": str(request.url),
                "method": request.method,
                "view_timestamp": datetime.now(UTC).isoformat(),
            },
        )

        view_data = {
            "route_id": route_id,
            "interaction_type": "view",
            "user_id": current_user.id if current_user else None,
            "analytics_id": analytics.id,
            "timestamp": analytics.created_at.isoformat(),
        }
        view_data["message"] = "Route view tracked successfully"
        return view_data

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to track view: {str(e)}",
        )


@router.post("/{route_id}/copy", response_model=dict)
@skip_rate_limit_for_admin(RATE_LIMITS["copy"])
async def copy_route(
    request: Request,
    route_id: int,
    new_name: str = Query(..., description="Name for the copied route"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Copy an existing route to create a new one"""
    # Sanitize input
    sanitized_name = sanitize_input(new_name, MAX_ROUTE_NAME_LENGTH)

    if not sanitized_name or len(sanitized_name.strip()) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Route name is required and cannot be empty",
        )

    # Get original route
    original_route = (
        db.query(DiveRoute)
        .filter(and_(DiveRoute.id == route_id, DiveRoute.deleted_at.is_(None)))
        .first()
    )

    if not original_route:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Route not found"
        )

    # Create new route based on original
    new_route = DiveRoute(
        name=sanitized_name,
        description=f"Copied from: {sanitize_input(original_route.name)}",
        route_data=original_route.route_data,
        route_type=original_route.route_type,
        dive_site_id=original_route.dive_site_id,
        created_by=current_user.id,
    )

    db.add(new_route)
    db.commit()
    db.refresh(new_route)

    # Track copy interaction
    analytics_service = RouteAnalyticsService(db)
    try:
        analytics_service.track_interaction(
            route_id=route_id,
            interaction_type="copy",
            user_id=current_user.id,
            ip_address=get_remote_address(request),
            user_agent=request.headers.get("user-agent"),
            referrer=request.headers.get("referer"),
            extra_data={
                "copied_route_id": new_route.id,
                "original_route_name": sanitize_input(original_route.name),
                "new_route_name": sanitized_name,
                "endpoint": str(request.url),
                "method": request.method,
            },
        )
    except Exception as e:
        print(f"Analytics tracking failed for copy: {e}")

    copy_data = {
        "original_route_id": route_id,
        "new_route_id": new_route.id,
        "new_route_name": sanitized_name,
    }
    copy_data["message"] = "Route copied successfully"
    return copy_data
