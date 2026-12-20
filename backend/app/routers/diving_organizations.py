import re
import unicodedata

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    Request,
    status,
)
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload, selectinload

from app.auth import (
    get_current_active_user,
    get_current_user,
    get_current_user_optional,
    is_admin_or_moderator,
)
from app.database import get_db
from app.limiter import skip_rate_limit_for_admin
from app.models import (
    CertificationEditRequest,
    CertificationLevel,
    CertificationPrerequisite,
    DivingOrganization,
    User,
)
from app.schemas import (
    CERTIFICATION_CROWDSOURCED_EDIT_FIELDS,
    CertificationEditRequestCreate,
    CertificationEditRequestResponse,
    CertificationLevelCreate,
    CertificationLevelDetailResponse,
    CertificationLevelResponse,
    CertificationLevelSummary,
    CertificationLevelUpdate,
    DivingOrganizationCreate,
    DivingOrganizationResponse,
    DivingOrganizationUpdate,
    NearbyCertificationsResponse,
    ProgressionTreeEdge,
    ProgressionTreeNode,
    ProgressionTreeResponse,
    ProgressionTreeTrack,
)
from app.services.entity_audit_service import log_entity_mutation, snapshot_orm_fields
from app.services.notification_service import NotificationService

router = APIRouter()
certifications_router = APIRouter()
admin_certifications_router = APIRouter()
notification_service = NotificationService()


def slugify(text: str) -> str:
    if not text:
        return ""
    text = (
        unicodedata.normalize("NFKD", str(text))
        .encode("ascii", "ignore")
        .decode("utf-8")
    )
    text = text.lower().strip()
    text = re.sub(r"[\s\W-]+", "-", text)
    return text.strip("-")


def normalize_name(text: str) -> str:
    if not text:
        return ""
    if len(text) > 200:
        text = text[:200]
    # Strip uppercase acronyms like "(OWD)" or "(*)" but preserve endorsements like "(Rec Pass)" or "(Tec Pass)"
    return re.sub(r"\s?\([A-Z0-9\*\/\-]{1,6}\)", "", text).strip().lower()


PROGRESSION_TRACKS = [
    ProgressionTreeTrack(
        id="recreational", name="Recreational Core", line_color="#0284c7"
    ),
    ProgressionTreeTrack(
        id="technical", name="Technical Open Circuit", line_color="#dc2626"
    ),
    ProgressionTreeTrack(
        id="ccr", name="Rebreathers (CCR & SCR)", line_color="#8b5cf6"
    ),
    ProgressionTreeTrack(
        id="overhead", name="Overhead Environments", line_color="#d97706"
    ),
    ProgressionTreeTrack(id="sidemount", name="Sidemount Diving", line_color="#b45309"),
    ProgressionTreeTrack(
        id="foundations", name="Foundations & Primers", line_color="#06b6d4"
    ),
    ProgressionTreeTrack(
        id="first_aid", name="Emergency First Response (EFR)", line_color="#e11d48"
    ),
    ProgressionTreeTrack(
        id="gas_blending", name="Gas Blending & Service", line_color="#eab308"
    ),
    ProgressionTreeTrack(
        id="specialty", name="Specialties & Skills", line_color="#64748b"
    ),
    ProgressionTreeTrack(
        id="professional", name="Professional Leadership", line_color="#059669"
    ),
]


def _escape_like(value: str) -> str:
    """Escape SQL LIKE wildcards in user-supplied comparison tokens."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def determine_track(cert: CertificationLevel) -> str:
    # Return authoritative explicit database column if populated
    if getattr(cert, "track", None):
        return cert.track

    cat = (cert.category or "").lower()
    name = (cert.name or "").lower()

    # Sidemount, First Aid / EFR, and Gas Blending tracks (missing from older heuristic)
    if "sidemount" in name or "sidemount" in cat:
        return "sidemount"
    if any(
        k in name
        for k in [
            "efr",
            "emergency first",
            "first aid",
            "first response",
            "emergency oxygen",
            "oxygen provider",
            "oxygen administration",
        ]
    ) or any(k in cat for k in ["first aid", "efr", "oxygen provider"]):
        return "first_aid"
    if (
        any(
            k in name
            for k in ["gas blend", "gas blender", "nitrox blender", "trimix blender"]
        )
        or "gas blend" in cat
    ):
        return "gas_blending"

    # 1. Rebreather / CCR / SCR Track
    if (
        cert.apparatus_type in ("closed_circuit_rebreather", "semi_closed")
        or any(k in cat for k in ["ccr", "rebreather", "scr"])
        or any(k in name for k in ["ccr", "rebreather", "scr", "rb80"])
    ):
        return "ccr"

    # 2. Overhead / Cave / Cavern / Mine / Technical Wreck Track
    if (
        cert.overhead_environment
        in ("cavern", "cave", "advanced_cave", "mine", "wreck_penetration")
        or any(k in cat for k in ["cave", "cavern", "overhead", "mine"])
        or any(k in name for k in ["cavern", "cave", "mine"])
        or (
            "wreck" in name
            and any(k in name for k in ["xr", "technical", "penetration"])
        )
    ):
        return "overhead"

    # 3. Professional Leadership Track
    if (
        any(
            k in cat
            for k in [
                "professional",
                "instructor",
                "guide",
                "divemaster",
                "leadership",
            ]
        )
        or any(
            k in name
            for k in [
                "divemaster",
                "dive guide",
                "dive leader",
                "assistant instructor",
                "instructor trainer",
                "course director",
            ]
        )
        or ("instructor" in name and "specialty" not in cat)
    ):
        return "professional"

    # 4. Foundations & Primers Gateway Track (e.g. GUE Fundamentals, Performance Diver, Primers, Intro to Tech)
    if "gas blender" not in name and (
        any(k in cat for k in ["foundation", "primer"])
        or any(
            k in name
            for k in ["fundamentals", "performance diver", "primer", "intro to tech"]
        )
    ):
        return "foundations"

    # 5. Technical Open Circuit Track
    # Any course allowing staged/planned decompression, using trimix/helitrox, or named deco/tec/xr
    regime = (cert.deco_regime or "").lower()
    is_deco = (
        (regime != "" and regime != "no_decompression")
        or (getattr(cert, "max_deco_stages", 0) or 0) > 0
        or (getattr(cert, "max_deco_time_minutes", 0) or 0) > 0
    )

    if (
        is_deco
        or any(k in cat for k in ["technical", "tec", "extended range", "trimix"])
        or any(
            k in name
            for k in [
                "tec ",
                "tec4",
                "tec5",
                "trimix",
                "decompression",
                "deco ",
                "deco4",
                "deco5",
                "xr ",
                "tech 60",
                "helitrox",
                "extended range",
            ]
        )
    ):
        return "technical"

    # 6. Recreational Core (Strictly no-decompression autonomous entry/core courses)
    if any(
        k in name
        for k in [
            "open water",
            "ocean diver",
            "scuba diver",
            "discover",
            "supervised",
            "adventure diver",
            "advanced adventurer",
            "stress & rescue",
            "stress and rescue",
            "rescue diver",
            "master scuba diver",
            "master diver",
        ]
    ) or ("recreational" in name and not is_deco):
        return "recreational"

    # 7. Specialties & Skills
    if any(k in cat for k in ["specialt"]) or "specialty" in name:
        return "specialty"

    # 8. Recreational Fallback
    return "recreational"


def is_transfer_hub(cert: CertificationLevel) -> bool:
    norm = normalize_name(cert.name)
    if any(
        h in norm
        for h in [
            "advanced open water",
            "advanced adventurer",
            "rescue",
            "stress & rescue",
            "enriched air",
            "nitrox",
            "fundamentals",
            "performance diver",
            "recreational 1",
            "recreational 2",
            "recreational diver 1",
            "recreational diver 2",
        ]
    ):
        return True
    return False


def get_depth_value(depth_str: str | None) -> int:
    """Extract maximum depth value from string for sorting. Returns 999 if no depth found."""
    if not depth_str:
        return 999

    # Extract all numbers
    matches = re.findall(r"(\d+)", depth_str)
    if matches:
        # Return the largest number found (e.g. "18-40m" -> 40)
        return max(int(m) for m in matches)

    return 999


def get_gas_value(gas_str: str | None) -> int:
    """Calculate gas difficulty score."""
    if not gas_str:
        return 0  # Air/Default

    gas_str = gas_str.lower()
    if "hypoxic" in gas_str:
        return 4
    if "trimix" in gas_str or "helitrox" in gas_str or "triox" in gas_str:
        return 3
    if (
        "nitrox" in gas_str
        or "oxygen" in gas_str
        or "o2" in gas_str
        or "safeair" in gas_str
    ):
        return 2
    return 1  # Explicit Air or other simple gas


def get_category_score(category: str | None) -> int:
    """
    Calculate category sort score based on keywords.
    Order: Recreational/General -> Specialties/Nitrox -> Technical -> Cave -> Professional
    """
    if not category:
        return 1  # Default to lowest/general

    cat = category.lower()

    # Professional (Highest)
    if any(
        k in cat
        for k in ["professional", "instructor", "dive guide", "divemaster", "assistant"]
    ):
        return 5

    # Cave (Higher than Tech usually, or specific track)
    if "cave" in cat:
        return 4

    # Technical
    if any(
        k in cat for k in ["technical", "tec", "extended range", "rebreather", "ccr"]
    ):
        return 3

    # Specialties / Nitrox
    if any(k in cat for k in ["specialt", "nitrox", "safeair"]):
        return 2

    # Recreational / General (Default)
    return 1


def get_org_by_id_or_name(db: Session, identifier: str) -> DivingOrganization | None:
    """Helper to find an organization by ID, name, acronym, or slug."""
    if identifier.isdigit():
        return (
            db.query(DivingOrganization)
            .filter(DivingOrganization.id == int(identifier))
            .first()
        )

    norm = identifier.strip().lower()
    norm_no_dash = norm.replace("-", " ")
    norm_compact = norm.replace("-", "")

    # Direct case-insensitive match
    org = (
        db.query(DivingOrganization)
        .filter(
            or_(
                DivingOrganization.name.ilike(identifier),
                DivingOrganization.acronym.ilike(identifier),
                DivingOrganization.name.ilike(norm_no_dash),
                DivingOrganization.acronym.ilike(norm_compact),
            )
        )
        .first()
    )
    if org:
        return org

    # Fallback checking slugified acronym or name
    for candidate in db.query(DivingOrganization).all():
        if (
            (candidate.acronym and candidate.acronym.lower() in (norm, norm_compact))
            or (candidate.name and candidate.name.lower() in (norm, norm_no_dash))
            or (candidate.acronym and slugify(candidate.acronym) == norm)
            or (candidate.name and slugify(candidate.name) == norm)
        ):
            return candidate

    return None


def get_cert_by_slug_or_id(
    db: Session, org_id: int, identifier: str, eager_load: bool = False
) -> CertificationLevel | None:
    """Helper to find a certification by ID, slug, or name within an organization."""
    if len(identifier) > 200:
        return None

    query = db.query(CertificationLevel).filter(
        CertificationLevel.diving_organization_id == org_id
    )
    if eager_load:
        query = query.options(
            selectinload(CertificationLevel.prerequisite_courses),
            selectinload(CertificationLevel.unlocked_courses),
            joinedload(CertificationLevel.superseded_by),
        )

    if identifier.isdigit():
        return query.filter(CertificationLevel.id == int(identifier)).first()

    norm = identifier.strip().lower()
    norm_no_dash = norm.replace("-", " ")
    clean_norm = normalize_name(identifier)

    cert = query.filter(
        or_(
            CertificationLevel.slug == norm,
            CertificationLevel.name.ilike(identifier),
            CertificationLevel.name.ilike(norm_no_dash),
        )
    ).first()
    if cert:
        return cert

    # Fallback matching on normalized name or slugified name
    for candidate in query.all():
        if (
            (candidate.slug and candidate.slug.lower() in (norm, clean_norm))
            or (candidate.name and candidate.name.lower() in (norm, norm_no_dash))
            or (candidate.name and normalize_name(candidate.name) == clean_norm)
            or (candidate.name and slugify(candidate.name) == norm)
        ):
            return candidate

    return None


@router.get("/", response_model=list[DivingOrganizationResponse])
async def get_diving_organizations(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    """Get all diving organizations."""
    organizations = db.query(DivingOrganization).offset(skip).limit(limit).all()
    return organizations


@router.get("/{identifier}", response_model=DivingOrganizationResponse)
async def get_diving_organization(
    identifier: str, background_tasks: BackgroundTasks, db: Session = Depends(get_db)
):
    """Get a specific diving organization by ID, name, or acronym."""
    organization = get_org_by_id_or_name(db, identifier)
    if not organization:
        raise HTTPException(status_code=404, detail="Diving organization not found")

    # Increment view count in the background without blocking the response
    from app.utils import increment_view_count

    background_tasks.add_task(
        increment_view_count, db, DivingOrganization, organization.id
    )

    return organization


@router.get("/{identifier}/levels", response_model=list[CertificationLevelResponse])
async def get_organization_certification_levels(
    identifier: str,
    main_only: bool = Query(
        False,
        description="Filter out specialties and special programs, returning only main/core certification tracks",
    ),
    db: Session = Depends(get_db),
):
    """Get certification levels for a specific diving organization (by ID or name)."""
    organization = get_org_by_id_or_name(db, identifier)
    if not organization:
        raise HTTPException(status_code=404, detail="Diving organization not found")

    query = db.query(CertificationLevel).filter(
        CertificationLevel.diving_organization_id == organization.id
    )

    if main_only:
        # Exclude specialties, primers, and skill development courses
        query = query.filter(~CertificationLevel.category.ilike("%specialt%"))
        query = query.filter(~CertificationLevel.category.ilike("%primer%"))
        query = query.filter(~CertificationLevel.category.ilike("%skill dev%"))
        query = query.filter(~CertificationLevel.category.ilike("%sdc%"))

        # Also exclude intro experience programs (DSD, Try Scuba, Bubblemaker, Seal Team, Snorkel)
        query = query.filter(~CertificationLevel.name.ilike("%discover scuba%"))
        query = query.filter(~CertificationLevel.name.ilike("%try scuba%"))
        query = query.filter(~CertificationLevel.name.ilike("%bubblemaker%"))
        query = query.filter(~CertificationLevel.name.ilike("%seal team%"))
        query = query.filter(~CertificationLevel.name.ilike("%snorkel%"))
        query = query.filter(~CertificationLevel.name.ilike("%skin diver%"))

    levels = query.all()

    # Sort levels by Category -> Depth -> Gas
    levels.sort(
        key=lambda lvl: (
            get_category_score(lvl.category),
            get_depth_value(lvl.max_depth),
            get_gas_value(lvl.gases),
        )
    )

    return levels


@router.get(
    "/{identifier}/certifications/{cert_identifier}",
    response_model=CertificationLevelDetailResponse,
)
async def get_certification_detail(
    identifier: str,
    cert_identifier: str,
    db: Session = Depends(get_db),
):
    """Get detailed certification specification including prerequisites and unlocked courses."""
    organization = get_org_by_id_or_name(db, identifier)
    if not organization:
        raise HTTPException(status_code=404, detail="Diving organization not found")

    cert = get_cert_by_slug_or_id(db, organization.id, cert_identifier, eager_load=True)
    if not cert:
        raise HTTPException(status_code=404, detail="Certification level not found")

    return cert


@router.get(
    "/{identifier}/progression-tree",
    response_model=ProgressionTreeResponse,
)
async def get_organization_progression_tree(
    identifier: str,
    include_legacy: bool = Query(
        False, description="Include superseded and legacy certifications"
    ),
    db: Session = Depends(get_db),
):
    """Get DAG progression nodes and edges for the Metro Transit Map."""
    organization = get_org_by_id_or_name(db, identifier)
    if not organization:
        raise HTTPException(status_code=404, detail="Diving organization not found")

    query = db.query(CertificationLevel).filter(
        CertificationLevel.diving_organization_id == organization.id
    )
    if not include_legacy:
        query = query.filter(CertificationLevel.status == "active")

    certs = query.order_by(
        CertificationLevel.progression_order.asc(),
        CertificationLevel.max_depth_meters.asc(),
    ).all()
    cert_ids = {c.id for c in certs}

    nodes = []
    for c in certs:
        nodes.append(
            ProgressionTreeNode(
                id=c.id,
                name=c.name,
                slug=c.slug,
                category=c.category,
                track=determine_track(c),
                max_depth=c.max_depth,
                max_depth_meters=c.max_depth_meters,
                gases=c.gases,
                status=c.status or "active",
                version_year=c.version_year,
                progression_order=c.progression_order or 100,
                apparatus_type=c.apparatus_type or "open_circuit",
                is_transfer_hub=is_transfer_hub(c),
            )
        )

    edges = []
    if cert_ids:
        prereq_rows = (
            db.query(CertificationPrerequisite)
            .filter(
                CertificationPrerequisite.certification_id.in_(cert_ids),
                CertificationPrerequisite.prerequisite_id.in_(cert_ids),
            )
            .all()
        )
        for r in prereq_rows:
            edges.append(
                ProgressionTreeEdge(
                    source=r.prerequisite_id,
                    target=r.certification_id,
                    relationship_type=r.relationship_type,
                    is_mandatory=r.is_mandatory,
                )
            )

    return ProgressionTreeResponse(
        organization={
            "id": organization.id,
            "name": organization.name,
            "acronym": organization.acronym,
            "slug": slugify(organization.acronym or organization.name),
            "logo_url": organization.logo_url,
            "website": organization.website,
        },
        tracks=PROGRESSION_TRACKS,
        nodes=nodes,
        edges=edges,
    )


@router.get(
    "/{identifier}/certifications/{cert_identifier}/nearby",
    response_model=NearbyCertificationsResponse,
)
async def get_nearby_certifications(
    identifier: str,
    cert_identifier: str,
    db: Session = Depends(get_db),
):
    """Get the 3-stage local subway slice: immediate precursors -> current cert -> immediate unlocked."""
    organization = get_org_by_id_or_name(db, identifier)
    if not organization:
        raise HTTPException(status_code=404, detail="Diving organization not found")

    cert = get_cert_by_slug_or_id(db, organization.id, cert_identifier, eager_load=True)
    if not cert:
        raise HTTPException(status_code=404, detail="Certification level not found")

    # Filter precursors to only immediate predecessors
    raw_precursors = cert.prerequisite_courses
    if len(raw_precursors) > 1:
        prec_map = {p.id: p for p in raw_precursors}
        redundant_precursors = set()
        for p1_id in prec_map:
            for p2_id, p2 in prec_map.items():
                if p1_id != p2_id:
                    stack = [anc.id for anc in p2.prerequisite_courses]
                    seen = set(stack)
                    while stack:
                        curr = stack.pop()
                        if curr == p1_id:
                            redundant_precursors.add(p1_id)
                            break
                        c_obj = db.get(CertificationLevel, curr)
                        if c_obj:
                            for parent in c_obj.prerequisite_courses:
                                if parent.id not in seen:
                                    seen.add(parent.id)
                                    stack.append(parent.id)
                    if p1_id in redundant_precursors:
                        break
        immediate_precursors = [
            p for p in raw_precursors if p.id not in redundant_precursors
        ]
    else:
        immediate_precursors = raw_precursors

    # Filter unlocked to only immediate successors
    raw_unlocked = cert.unlocked_courses
    if len(raw_unlocked) > 1:
        unlocked_map = {u.id: u for u in raw_unlocked}
        redundant_unlocked = set()
        for u1_id in unlocked_map:
            for u2_id, u2 in unlocked_map.items():
                if u1_id != u2_id:
                    stack = [desc.id for desc in u2.unlocked_courses]
                    seen = set(stack)
                    while stack:
                        curr = stack.pop()
                        if curr == u1_id:
                            redundant_unlocked.add(u1_id)
                            break
                        c_obj = db.get(CertificationLevel, curr)
                        if c_obj:
                            for child in c_obj.unlocked_courses:
                                if child.id not in seen:
                                    seen.add(child.id)
                                    stack.append(child.id)
                    if u1_id in redundant_unlocked:
                        break
        immediate_unlocked = [u for u in raw_unlocked if u.id not in redundant_unlocked]
    else:
        immediate_unlocked = raw_unlocked

    precursors = [
        CertificationLevelSummary.model_validate(p) for p in immediate_precursors
    ]

    unlocked = [CertificationLevelSummary.model_validate(u) for u in immediate_unlocked]

    return NearbyCertificationsResponse(
        precursors=precursors,
        current=cert,
        unlocked=unlocked,
    )


@router.post("/{identifier}/levels", response_model=CertificationLevelResponse)
async def create_certification_level(
    identifier: str,
    level_data: CertificationLevelCreate,
    db: Session = Depends(get_db),
    current_admin: dict = Depends(is_admin_or_moderator),
):
    """Create a new certification level for an organization."""
    organization = get_org_by_id_or_name(db, identifier)
    if not organization:
        raise HTTPException(status_code=404, detail="Diving organization not found")

    # Ensure the organization ID in the body matches the URL (or override it)
    if level_data.diving_organization_id != organization.id:
        level_data.diving_organization_id = organization.id

    new_level = CertificationLevel(**level_data.model_dump())
    db.add(new_level)
    db.commit()
    db.refresh(new_level)
    return new_level


@router.put(
    "/{identifier}/levels/{level_id}", response_model=CertificationLevelResponse
)
async def update_certification_level(
    request: Request,
    identifier: str,
    level_id: int,
    level_data: CertificationLevelUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(is_admin_or_moderator),
):
    """Update a certification level."""
    organization = get_org_by_id_or_name(db, identifier)
    if not organization:
        raise HTTPException(status_code=404, detail="Diving organization not found")

    level = (
        db.query(CertificationLevel)
        .filter(
            CertificationLevel.id == level_id,
            CertificationLevel.diving_organization_id == organization.id,
        )
        .first()
    )

    if not level:
        raise HTTPException(
            status_code=404,
            detail="Certification level not found for this organization",
        )

    update_data = level_data.model_dump(exclude_unset=True)
    before_state = snapshot_orm_fields(level, update_data.keys())
    for field, value in update_data.items():
        setattr(level, field, value)
    if "has_custom_edits" not in update_data:
        level.has_custom_edits = True

    after_fields = set(update_data.keys()) | {"has_custom_edits"}
    after_state = snapshot_orm_fields(level, after_fields)
    log_entity_mutation(
        db,
        "certification_level",
        level.id,
        "update",
        current_admin,
        request=request,
        before_state=before_state,
        after_state=after_state,
        metadata={"organization_id": organization.id},
    )

    db.commit()
    db.refresh(level)
    return level


@router.post("/{identifier}/levels/{level_id}/reset-custom")
async def reset_certification_level_custom(
    request: Request,
    identifier: str,
    level_id: int,
    revert_to_seed: bool = Query(
        True,
        description="Whether to immediately revert attributes back to official seed JSON",
    ),
    db: Session = Depends(get_db),
    current_admin: User = Depends(is_admin_or_moderator),
):
    """
    Reset a customized certification to seed-managed (has_custom_edits=False),
    allowing future backend init scripts/migrations to overwrite it with official updates.
    """
    import json
    from pathlib import Path

    organization = get_org_by_id_or_name(db, identifier)
    if not organization:
        raise HTTPException(status_code=404, detail="Diving organization not found")

    level = (
        db.query(CertificationLevel)
        .filter(
            CertificationLevel.id == level_id,
            CertificationLevel.diving_organization_id == organization.id,
        )
        .first()
    )
    if not level:
        raise HTTPException(status_code=404, detail="Certification level not found")

    before_state = snapshot_orm_fields(
        level,
        [
            "name",
            "category",
            "track",
            "status",
            "max_depth",
            "max_depth_meters",
            "course_summary",
            "official_reference_url",
            "has_custom_edits",
            "seed_slug",
        ],
    )

    reverted_from_seed = False
    if revert_to_seed:
        backend_dir = Path(__file__).resolve().parent.parent.parent
        curriculum_dir = backend_dir / "assets" / "curriculum"
        org_code = (organization.acronym or organization.slug or "").lower()
        json_file = curriculum_dir / f"{org_code}.json"

        if json_file.exists():
            with open(json_file, encoding="utf-8") as jf:
                data = json.load(jf)
            for c_data in data.get("certifications", []):
                seed_slug = c_data.get("slug")
                if (
                    seed_slug == getattr(level, "seed_slug", None)
                    or seed_slug == level.slug
                    or c_data.get("name") == level.name
                ):
                    level.name = c_data.get("name", level.name)
                    level.slug = seed_slug or level.slug
                    level.seed_slug = seed_slug or level.seed_slug
                    level.category = c_data.get("category", level.category)
                    level.track = c_data.get("track", level.track)
                    level.status = c_data.get("status", "active")
                    level.version_year = c_data.get("version_year", level.version_year)
                    level.apparatus_type = c_data.get("apparatus_type", "open_circuit")
                    level.is_unit_specific = c_data.get("is_unit_specific", False)
                    level.overhead_environment = c_data.get(
                        "overhead_environment", "open_water"
                    )
                    level.max_depth = c_data.get("max_depth", level.max_depth)
                    level.max_depth_meters = c_data.get(
                        "max_depth_meters", level.max_depth_meters
                    )
                    level.deco_regime = c_data.get("deco_regime", "no_decompression")
                    level.deco_time_limit = c_data.get(
                        "deco_time_limit", level.deco_time_limit
                    )
                    level.bottom_gas_type = c_data.get("bottom_gas_type", "air")
                    level.gases = c_data.get("gases", level.gases)
                    level.tanks = c_data.get("tanks", level.tanks)
                    level.min_age = c_data.get("min_age", 15)
                    level.min_logged_dives = c_data.get("min_logged_dives", 0)
                    level.prerequisites = c_data.get(
                        "prerequisites", level.prerequisites
                    )
                    level.course_duration = c_data.get(
                        "course_duration", level.course_duration
                    )
                    level.min_training_dives = c_data.get("min_training_dives", 0)
                    level.classroom_hours = c_data.get(
                        "classroom_hours", level.classroom_hours
                    )
                    level.course_summary = c_data.get(
                        "course_summary", level.course_summary
                    )
                    level.dive_center_notes = c_data.get(
                        "dive_center_notes", level.dive_center_notes
                    )
                    level.iso_standard = c_data.get("iso_standard", level.iso_standard)
                    level.official_reference_url = c_data.get(
                        "official_reference_url", level.official_reference_url
                    )
                    reverted_from_seed = True
                    break

    level.has_custom_edits = False
    after_state = snapshot_orm_fields(
        level,
        [
            "name",
            "category",
            "track",
            "status",
            "max_depth",
            "max_depth_meters",
            "course_summary",
            "official_reference_url",
            "has_custom_edits",
            "seed_slug",
        ],
    )
    log_entity_mutation(
        db,
        "certification_level",
        level.id,
        "reset_custom",
        current_admin,
        request=request,
        before_state=before_state,
        after_state=after_state,
        metadata={
            "organization_id": organization.id,
            "reverted_from_seed": reverted_from_seed,
        },
    )
    db.commit()
    db.refresh(level)

    return {
        "message": "Certification is now seed-managed and future overwritable by backend startup scripts",
        "has_custom_edits": False,
        "reverted_from_seed": reverted_from_seed,
    }


@router.get("/{identifier}/export")
async def export_organization_curriculum(
    identifier: str,
    db: Session = Depends(get_db),
    current_admin: dict = Depends(is_admin_or_moderator),
):
    """Export an organization's curriculum as a formatted JSON file ready for git commit."""
    import json

    from fastapi.responses import Response

    organization = get_org_by_id_or_name(db, identifier)
    if not organization:
        raise HTTPException(status_code=404, detail="Diving organization not found")

    certs = (
        db.query(CertificationLevel)
        .filter(CertificationLevel.diving_organization_id == organization.id)
        .order_by(
            CertificationLevel.progression_order.asc(),
            CertificationLevel.id.asc(),
        )
        .all()
    )

    cert_list = []
    for c in certs:
        cert_dict = {
            "name": c.name,
            "slug": c.slug,
            "category": c.category,
            "track": c.track,
            "status": c.status or "active",
            "version_year": c.version_year,
            "progression_order": c.progression_order,
            "superseded_by_name": c.superseded_by.name if c.superseded_by else None,
            "apparatus_type": c.apparatus_type or "open_circuit",
            "is_unit_specific": bool(c.is_unit_specific),
            "diluent_type": c.diluent_type,
            "overhead_environment": c.overhead_environment or "open_water",
            "max_depth": c.max_depth,
            "max_depth_meters": c.max_depth_meters,
            "depth_conditions": c.depth_conditions,
            "deco_regime": c.deco_regime or "no_decompression",
            "max_deco_time_minutes": c.max_deco_time_minutes,
            "deco_time_limit": c.deco_time_limit,
            "bottom_gas_type": c.bottom_gas_type or "air",
            "gases": c.gases,
            "max_oxygen_percent": c.max_oxygen_percent,
            "min_oxygen_percent": c.min_oxygen_percent,
            "max_deco_stages": c.max_deco_stages,
            "bailout_cylinders": c.bailout_cylinders,
            "tanks": c.tanks,
            "allowed_configurations": c.allowed_configurations,
            "mandatory_rig": c.mandatory_rig,
            "min_age": c.min_age,
            "min_logged_dives": c.min_logged_dives,
            "min_ccr_hours": c.min_ccr_hours,
            "special_entry_requirements": c.special_entry_requirements,
            "unsupervised_buddy_diving": bool(c.unsupervised_buddy_diving),
            "prerequisites": c.prerequisites,
            "course_duration": c.course_duration,
            "min_training_dives": c.min_training_dives,
            "classroom_hours": c.classroom_hours,
            "course_summary": c.course_summary,
            "dive_center_notes": c.dive_center_notes,
            "qualifications_summary": c.qualifications_summary or [],
            "iso_standard": c.iso_standard,
            "official_reference_url": c.official_reference_url,
            "equivalency_tier": c.equivalency_tier,
            "equivalency_summary": c.equivalency_summary,
            "upstream_prerequisite_names": [p.name for p in c.prerequisite_courses],
            "downstream_unlocked_names": [u.name for u in c.unlocked_courses],
        }
        cert_list.append(cert_dict)

    export_payload = {
        "name": organization.name,
        "acronym": organization.acronym,
        "website": organization.website,
        "country": organization.country,
        "founded_year": organization.founded_year,
        "certifications": cert_list,
    }

    file_content = json.dumps(export_payload, indent=2, ensure_ascii=False)
    file_name = f"{(organization.acronym or organization.slug or 'org').lower()}.json"

    return Response(
        content=file_content,
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="{file_name}"',
            "X-Exported-Certs-Count": str(len(cert_list)),
        },
    )


@router.post(
    "/{identifier}/certifications/{cert_slug}/suggest-edit",
    response_model=CertificationEditRequestResponse,
)
@skip_rate_limit_for_admin("5/minute")
async def suggest_certification_edit(
    request: Request,
    identifier: str,
    cert_slug: str,
    suggestion: CertificationEditRequestCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Allow authenticated users to suggest corrections to a certification."""
    organization = get_org_by_id_or_name(db, identifier)
    if not organization:
        raise HTTPException(status_code=404, detail="Diving organization not found")

    cert = (
        db.query(CertificationLevel)
        .filter(
            CertificationLevel.diving_organization_id == organization.id,
            CertificationLevel.slug == cert_slug,
        )
        .first()
    )
    if not cert:
        raise HTTPException(status_code=404, detail="Certification not found")

    existing_pending = (
        db.query(CertificationEditRequest)
        .filter(
            CertificationEditRequest.certification_id == cert.id,
            CertificationEditRequest.user_id == current_user.id,
            CertificationEditRequest.status == "pending",
        )
        .first()
    )
    if existing_pending:
        raise HTTPException(
            status_code=409,
            detail="You already have a pending edit request for this certification",
        )

    edit_request = CertificationEditRequest(
        certification_id=cert.id,
        user_id=current_user.id,
        proposed_changes=suggestion.proposed_changes,
        reference_url=suggestion.reference_url,
        notes=suggestion.notes,
        status="pending",
    )
    db.add(edit_request)
    db.commit()
    db.refresh(edit_request)

    background_tasks.add_task(
        notification_service.notify_admins_pending_certification_edit,
        edit_request.id,
    )

    return edit_request


@router.delete("/{identifier}/levels/{level_id}")
async def delete_certification_level(
    identifier: str,
    level_id: int,
    db: Session = Depends(get_db),
    current_admin: dict = Depends(is_admin_or_moderator),
):
    """Delete a certification level."""
    organization = get_org_by_id_or_name(db, identifier)
    if not organization:
        raise HTTPException(status_code=404, detail="Diving organization not found")

    level = (
        db.query(CertificationLevel)
        .filter(
            CertificationLevel.id == level_id,
            CertificationLevel.diving_organization_id == organization.id,
        )
        .first()
    )

    if not level:
        raise HTTPException(
            status_code=404,
            detail="Certification level not found for this organization",
        )

    db.delete(level)
    db.commit()
    return {"message": "Certification level deleted successfully"}


@router.post("/", response_model=DivingOrganizationResponse)
async def create_diving_organization(
    organization: DivingOrganizationCreate,
    db: Session = Depends(get_db),
    current_admin: dict = Depends(is_admin_or_moderator),
):
    """Create a new diving organization (admin/moderator only)."""
    # Check if organization with same acronym already exists
    existing_org = (
        db.query(DivingOrganization)
        .filter(DivingOrganization.acronym == organization.acronym)
        .first()
    )
    if existing_org:
        raise HTTPException(
            status_code=400, detail="Organization with this acronym already exists"
        )

    # Check if organization with same name already exists
    existing_org = (
        db.query(DivingOrganization)
        .filter(DivingOrganization.name == organization.name)
        .first()
    )
    if existing_org:
        raise HTTPException(
            status_code=400, detail="Organization with this name already exists"
        )

    db_organization = DivingOrganization(**organization.model_dump())
    db.add(db_organization)
    db.commit()
    db.refresh(db_organization)
    return db_organization


@router.put("/{organization_id}", response_model=DivingOrganizationResponse)
async def update_diving_organization(
    organization_id: int,
    organization: DivingOrganizationUpdate,
    db: Session = Depends(get_db),
    current_admin: dict = Depends(is_admin_or_moderator),
):
    """Update a diving organization (admin/moderator only)."""
    db_organization = (
        db.query(DivingOrganization)
        .filter(DivingOrganization.id == organization_id)
        .first()
    )
    if not db_organization:
        raise HTTPException(status_code=404, detail="Diving organization not found")

    # Check for conflicts if acronym or name is being updated
    if organization.acronym and organization.acronym != db_organization.acronym:
        existing_org = (
            db.query(DivingOrganization)
            .filter(DivingOrganization.acronym == organization.acronym)
            .first()
        )
        if existing_org:
            raise HTTPException(
                status_code=400, detail="Organization with this acronym already exists"
            )

    if organization.name and organization.name != db_organization.name:
        existing_org = (
            db.query(DivingOrganization)
            .filter(DivingOrganization.name == organization.name)
            .first()
        )
        if existing_org:
            raise HTTPException(
                status_code=400, detail="Organization with this name already exists"
            )

    # Update fields
    update_data = organization.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(db_organization, field, value)

    db.commit()
    db.refresh(db_organization)
    return db_organization


@router.delete("/{organization_id}")
async def delete_diving_organization(
    organization_id: int,
    db: Session = Depends(get_db),
    current_admin: dict = Depends(is_admin_or_moderator),
):
    """Delete a diving organization (admin/moderator only)."""
    db_organization = (
        db.query(DivingOrganization)
        .filter(DivingOrganization.id == organization_id)
        .first()
    )
    if not db_organization:
        raise HTTPException(status_code=404, detail="Diving organization not found")

    db.delete(db_organization)
    db.commit()
    return {"message": "Diving organization deleted successfully"}


def resolve_comparison_certs(
    db: Session, ids: str | None = None, certs: str | None = None
) -> list[CertificationLevel]:
    """Helper to resolve 2 to 4 certifications by IDs or slugs."""
    cert_items = []
    if ids:
        raw_ids = [i.strip() for i in ids.split(",") if i.strip()]
        if len(raw_ids) < 2:
            raise HTTPException(
                status_code=400,
                detail="At least 2 certifications required for comparison",
            )
        if len(raw_ids) > 4:
            raise HTTPException(
                status_code=400,
                detail="Maximum 4 certifications can be compared simultaneously",
            )
        for r_id in raw_ids:
            if not r_id.isdigit():
                raise HTTPException(
                    status_code=400, detail=f"Invalid certification ID: '{r_id}'"
                )
            cert = (
                db.query(CertificationLevel)
                .options(joinedload(CertificationLevel.diving_organization))
                .filter(CertificationLevel.id == int(r_id))
                .first()
            )
            if not cert:
                raise HTTPException(
                    status_code=404, detail=f"Certification with ID {r_id} not found"
                )
            if cert not in cert_items:
                cert_items.append(cert)
    elif certs:
        raw_slugs = [s.strip().lower() for s in certs.split(",") if s.strip()]
        if len(raw_slugs) < 2:
            raise HTTPException(
                status_code=400,
                detail="At least 2 certifications required for comparison",
            )
        if len(raw_slugs) > 4:
            raise HTTPException(
                status_code=400,
                detail="Maximum 4 certifications can be compared simultaneously",
            )
        for r_slug in raw_slugs:
            org_prefix = None
            clean_slug = r_slug
            if ":" in r_slug:
                org_prefix, clean_slug = r_slug.split(":", 1)
            elif "/" in r_slug:
                org_prefix, clean_slug = r_slug.split("/", 1)

            escaped_slug = _escape_like(clean_slug)
            escaped_name = _escape_like(clean_slug.replace("-", " "))
            escaped_org = _escape_like(org_prefix) if org_prefix else None

            query = db.query(CertificationLevel).options(
                joinedload(CertificationLevel.diving_organization)
            )
            if org_prefix:
                query = query.join(CertificationLevel.diving_organization).filter(
                    or_(
                        DivingOrganization.acronym.ilike(escaped_org, escape="\\"),
                        DivingOrganization.name.ilike(f"{escaped_org}%", escape="\\"),
                    )
                )

            matches = (
                query.filter(
                    or_(
                        CertificationLevel.slug == clean_slug,
                        CertificationLevel.name.ilike(escaped_name, escape="\\"),
                    )
                )
                .order_by(CertificationLevel.id.asc())
                .all()
            )

            if not org_prefix and len(matches) > 1:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"Certification slug '{clean_slug}' is ambiguous across agencies. "
                        "Qualify with org acronym (e.g. padi:open-water-diver-owd)."
                    ),
                )

            cert = matches[0] if matches else None

            if not cert:
                # Fallback 1: Prefix/suffix matching (e.g. extended-range -> extended-range-xr)
                fallback_query = db.query(CertificationLevel).options(
                    joinedload(CertificationLevel.diving_organization)
                )
                if org_prefix:
                    fallback_query = fallback_query.join(
                        CertificationLevel.diving_organization
                    ).filter(
                        or_(
                            DivingOrganization.acronym.ilike(escaped_org, escape="\\"),
                            DivingOrganization.name.ilike(
                                f"{escaped_org}%", escape="\\"
                            ),
                        )
                    )
                fallback_matches = (
                    fallback_query.filter(
                        or_(
                            CertificationLevel.slug.like(
                                f"{escaped_slug}-%", escape="\\"
                            ),
                            CertificationLevel.slug.like(
                                f"%-{escaped_slug}", escape="\\"
                            ),
                            CertificationLevel.name.ilike(
                                f"{escaped_name}%", escape="\\"
                            ),
                        )
                    )
                    .order_by(CertificationLevel.id.asc())
                    .all()
                )
                if not org_prefix and len(fallback_matches) > 1:
                    raise HTTPException(
                        status_code=409,
                        detail=(
                            f"Certification '{r_slug}' matches multiple courses. "
                            "Qualify with org acronym (e.g. padi:tec-50)."
                        ),
                    )
                cert = fallback_matches[0] if fallback_matches else None

            if not cert:
                # Fallback 2: Tokenized match across all hyphen-separated parts
                parts = [p for p in clean_slug.split("-") if p]
                if len(parts) >= 2:
                    cq = db.query(CertificationLevel).options(
                        joinedload(CertificationLevel.diving_organization)
                    )
                    if org_prefix:
                        cq = cq.join(CertificationLevel.diving_organization).filter(
                            or_(
                                DivingOrganization.acronym.ilike(
                                    escaped_org, escape="\\"
                                ),
                                DivingOrganization.name.ilike(
                                    f"{escaped_org}%", escape="\\"
                                ),
                            )
                        )
                    for p in parts:
                        escaped_part = _escape_like(p)
                        cq = cq.filter(
                            or_(
                                CertificationLevel.slug.like(
                                    f"%{escaped_part}%", escape="\\"
                                ),
                                CertificationLevel.name.ilike(
                                    f"%{escaped_part}%", escape="\\"
                                ),
                            )
                        )
                    token_matches = cq.order_by(CertificationLevel.id.asc()).all()
                    if not org_prefix and len(token_matches) > 1:
                        raise HTTPException(
                            status_code=409,
                            detail=(
                                f"Certification '{r_slug}' matches multiple courses. "
                                "Qualify with org acronym."
                            ),
                        )
                    cert = token_matches[0] if token_matches else None

            if not cert:
                raise HTTPException(
                    status_code=404, detail=f"Certification '{r_slug}' not found"
                )
            if cert not in cert_items:
                cert_items.append(cert)
    else:
        raise HTTPException(
            status_code=400,
            detail="Missing required query parameter 'ids' or 'certs'",
        )

    if len(cert_items) < 2:
        raise HTTPException(
            status_code=400,
            detail="At least 2 certifications required for comparison",
        )
    if len(cert_items) > 4:
        raise HTTPException(
            status_code=400,
            detail="Maximum 4 certifications can be compared simultaneously",
        )

    return cert_items


@certifications_router.get("", response_model=list[CertificationLevelSummary])
@certifications_router.get("/options", response_model=list[CertificationLevelSummary])
async def get_all_certification_options(
    organization_id: int | None = Query(
        None, description="Filter by diving organization ID"
    ),
    track: str | None = Query(
        None, description="Filter by track (recreational, technical, freediving, etc.)"
    ),
    q: str | None = Query(None, description="Search query by name, slug, or acronym"),
    db: Session = Depends(get_db),
):
    """Return all active certifications with organization details for comparison selectors and dropdowns."""
    query = (
        db.query(CertificationLevel)
        .options(joinedload(CertificationLevel.diving_organization))
        .filter(CertificationLevel.status == "active")
    )
    if organization_id:
        query = query.filter(
            CertificationLevel.diving_organization_id == organization_id
        )
    if q:
        search_term = q.strip()
        query = query.filter(
            or_(
                CertificationLevel.name.ilike(f"%{search_term}%"),
                CertificationLevel.slug.ilike(f"%{search_term}%"),
            )
        )

    certs = query.order_by(
        CertificationLevel.diving_organization_id.asc(),
        CertificationLevel.progression_order.asc(),
        CertificationLevel.max_depth_meters.asc(),
        CertificationLevel.name.asc(),
    ).all()

    if track:
        certs = [c for c in certs if c.track == track]

    return [CertificationLevelSummary.model_validate(c) for c in certs]


@certifications_router.get("/compare")
@router.get("/compare/spec-matrix")
async def compare_certifications_spec_matrix(
    ids: str | None = Query(
        None, description="Comma-separated certification IDs (e.g. 1,2,3)"
    ),
    certs: str | None = Query(
        None,
        description="Comma-separated certification slugs (e.g. tec-50,extended-range)",
    ),
    db: Session = Depends(get_db),
):
    """Phase 1 (<50ms): Return structured side-by-side spec matrix comparing 2 to 4 certifications."""
    from app.services.certification_comparator import build_spec_matrix

    cert_items = resolve_comparison_certs(db, ids=ids, certs=certs)
    return build_spec_matrix(cert_items)


@certifications_router.get("/compare/analysis")
@router.get("/compare/analysis")
async def compare_certifications_analysis(
    ids: str | None = Query(None, description="Comma-separated certification IDs"),
    certs: str | None = Query(None, description="Comma-separated certification slugs"),
    force: bool = Query(
        False, description="Force re-generation of AI comparative analysis (admin only)"
    ),
    current_user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Phase 2: Return asynchronous AI comparative analysis (reading cache or generating)."""
    from app.services.certification_comparator import (
        build_cache_key,
        get_or_generate_analysis,
    )

    if force:
        if not current_user or not (
            current_user.is_admin or getattr(current_user, "role", "") == "admin"
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admin privileges required to force analysis regeneration",
            )

    cert_items = resolve_comparison_certs(db, ids=ids, certs=certs)
    analysis = await get_or_generate_analysis(db, cert_items, force=force)
    return {
        "cache_key": build_cache_key([c.id for c in cert_items]),
        "analysis": analysis,
    }


@admin_certifications_router.get("/edit-requests")
async def get_pending_certification_edit_requests(
    status_filter: str | None = Query(
        "pending",
        alias="status",
        description="Filter by pending, approved, or rejected",
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """List crowdsourced certification edit requests for admin review with current vs proposed values."""
    if not (current_user.is_admin or current_user.is_moderator):
        raise HTTPException(status_code=403, detail="Forbidden")

    query = db.query(CertificationEditRequest).options(
        joinedload(CertificationEditRequest.user),
        joinedload(CertificationEditRequest.certification).joinedload(
            CertificationLevel.diving_organization
        ),
    )
    if status_filter:
        query = query.filter(CertificationEditRequest.status == status_filter)

    requests = query.order_by(CertificationEditRequest.created_at.desc()).all()

    result = []
    for req in requests:
        cert = req.certification
        org = cert.diving_organization if cert else None

        current_values = {}
        if cert and req.proposed_changes:
            for field in req.proposed_changes.keys():
                if field not in CERTIFICATION_CROWDSOURCED_EDIT_FIELDS:
                    continue
                current_values[field] = getattr(cert, field, None)

        org_slug = slugify(org.acronym or org.name) if org else ""

        result.append(
            {
                "id": req.id,
                "certification_id": req.certification_id,
                "certification_name": cert.name if cert else "Unknown",
                "certification_slug": cert.slug if cert else "",
                "organization_name": org.name if org else "Unknown",
                "organization_acronym": org.acronym if org else "",
                "organization_slug": org_slug,
                "requested_by": {
                    "id": req.user.id,
                    "username": req.user.username,
                }
                if req.user
                else None,
                "status": req.status,
                "proposed_changes": req.proposed_changes,
                "current_values": current_values,
                "reference_url": req.reference_url,
                "notes": req.notes,
                "created_at": req.created_at,
            }
        )
    return result


@admin_certifications_router.post("/edit-requests/{request_id}/approve")
async def approve_certification_edit_request(
    request: Request,
    request_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Approve a certification edit request and apply changes directly to the database."""
    if not (current_user.is_admin or current_user.is_moderator):
        raise HTTPException(status_code=403, detail="Forbidden")

    edit_req = (
        db.query(CertificationEditRequest)
        .filter(CertificationEditRequest.id == request_id)
        .first()
    )
    if not edit_req or edit_req.status != "pending":
        raise HTTPException(
            status_code=404,
            detail="Edit request not found or already processed",
        )

    cert = edit_req.certification
    if not cert:
        raise HTTPException(
            status_code=404, detail="Associated certification not found"
        )

    proposed = edit_req.proposed_changes or {}
    allowed_changes = {
        field: val
        for field, val in proposed.items()
        if field in CERTIFICATION_CROWDSOURCED_EDIT_FIELDS
    }
    if not allowed_changes:
        raise HTTPException(
            status_code=400,
            detail="Edit request contains no allowed certification fields",
        )

    before_state = snapshot_orm_fields(cert, allowed_changes.keys())
    for field, val in allowed_changes.items():
        setattr(cert, field, val)
    cert.has_custom_edits = True
    edit_req.status = "approved"
    edit_req.reviewed_by_id = current_user.id

    after_state = snapshot_orm_fields(
        cert, set(allowed_changes.keys()) | {"has_custom_edits"}
    )
    log_entity_mutation(
        db,
        "certification_edit_request",
        edit_req.id,
        "approve",
        current_user,
        request=request,
        after_state={"proposed_changes": allowed_changes},
        metadata={"certification_id": cert.id},
    )
    log_entity_mutation(
        db,
        "certification_level",
        cert.id,
        "update",
        current_user,
        request=request,
        before_state=before_state,
        after_state=after_state,
        metadata={"via_edit_request_id": edit_req.id},
    )

    db.commit()
    return {"message": "Approved and applied to certification"}


@admin_certifications_router.post("/edit-requests/{request_id}/reject")
async def reject_certification_edit_request(
    request: Request,
    request_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Reject a certification edit request."""
    if not (current_user.is_admin or current_user.is_moderator):
        raise HTTPException(status_code=403, detail="Forbidden")

    edit_req = (
        db.query(CertificationEditRequest)
        .filter(CertificationEditRequest.id == request_id)
        .first()
    )
    if not edit_req or edit_req.status != "pending":
        raise HTTPException(
            status_code=404,
            detail="Edit request not found or already processed",
        )

    edit_req.status = "rejected"
    edit_req.reviewed_by_id = current_user.id
    log_entity_mutation(
        db,
        "certification_edit_request",
        edit_req.id,
        "reject",
        current_user,
        request=request,
        after_state={"status": "rejected"},
        metadata={"certification_id": edit_req.certification_id},
    )
    db.commit()
    return {"message": "Rejected"}
