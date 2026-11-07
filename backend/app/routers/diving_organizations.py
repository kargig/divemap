import re
import unicodedata

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    status,
)
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload, selectinload

from app.auth import get_current_user_optional, is_admin_or_moderator
from app.database import get_db
from app.models import (
    CertificationLevel,
    CertificationPrerequisite,
    DivingOrganization,
    User,
)
from app.schemas import (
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

router = APIRouter()
certifications_router = APIRouter()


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
    # Strip uppercase acronyms like "(OWD)" or "(*)" but preserve endorsements like "(Rec Pass)" or "(Tec Pass)"
    return re.sub(r"\s*\([A-Z0-9\*\/\-]{1,6}\)", "", text).strip().lower()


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


def determine_track(cert: CertificationLevel) -> str:
    # Return authoritative explicit database column if populated
    if getattr(cert, "track", None):
        return cert.track

    cat = (cert.category or "").lower()
    name = (cert.name or "").lower()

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
    identifier: str,
    level_id: int,
    level_data: CertificationLevelUpdate,
    db: Session = Depends(get_db),
    current_admin: dict = Depends(is_admin_or_moderator),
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
    for field, value in update_data.items():
        setattr(level, field, value)

    db.commit()
    db.refresh(level)
    return level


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

            query = db.query(CertificationLevel).options(
                joinedload(CertificationLevel.diving_organization)
            )
            if org_prefix:
                query = query.join(CertificationLevel.diving_organization).filter(
                    or_(
                        DivingOrganization.acronym.ilike(org_prefix),
                        DivingOrganization.name.ilike(f"{org_prefix}%"),
                    )
                )

            cert = query.filter(
                or_(
                    CertificationLevel.slug == clean_slug,
                    CertificationLevel.name.ilike(clean_slug.replace("-", " ")),
                )
            ).first()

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
                            DivingOrganization.acronym.ilike(org_prefix),
                            DivingOrganization.name.ilike(f"{org_prefix}%"),
                        )
                    )
                cert = fallback_query.filter(
                    or_(
                        CertificationLevel.slug.like(f"{clean_slug}-%"),
                        CertificationLevel.slug.like(f"%-{clean_slug}"),
                        CertificationLevel.name.ilike(
                            f"{clean_slug.replace('-', ' ')}%"
                        ),
                    )
                ).first()

            if not cert:
                # Fallback 2: Tokenized match across all hyphen-separated parts (e.g. recreational-1 -> recreational-diver-1-open-water)
                parts = [p for p in clean_slug.split("-") if p]
                if len(parts) >= 2:
                    cq = db.query(CertificationLevel).options(
                        joinedload(CertificationLevel.diving_organization)
                    )
                    if org_prefix:
                        cq = cq.join(CertificationLevel.diving_organization).filter(
                            or_(
                                DivingOrganization.acronym.ilike(org_prefix),
                                DivingOrganization.name.ilike(f"{org_prefix}%"),
                            )
                        )
                    for p in parts:
                        cq = cq.filter(
                            or_(
                                CertificationLevel.slug.like(f"%{p}%"),
                                CertificationLevel.name.ilike(f"%{p}%"),
                            )
                        )
                    cert = cq.first()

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
