import logging
from typing import Any

from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.models import (
    CertificationLevel,
    CertificationPrerequisite,
    DiveSite,
    DiveSiteAlias,
    DivingOrganization,
    User,
    UserCertification,
)
from app.routers.diving_organizations import slugify
from app.services.certification_comparator import build_spec_matrix

logger = logging.getLogger(__name__)


COMMON_ACRONYM_MAP = {
    "owd": "Open Water Diver",
    "ow": "Open Water Diver",
    "aow": "Advanced Open Water Diver",
    "aowd": "Advanced Open Water Diver",
    "nitrox": "Enriched Air Nitrox",
    "eanx": "Enriched Air Nitrox",
    "rescue": "Rescue Diver",
}


def build_cert_route_path(cert: CertificationLevel) -> str:
    """Build canonical web URL for a certification or organization."""
    if cert.organization_slug and cert.slug:
        return f"/resources/diving-organizations/{cert.organization_slug}/certifications/{cert.slug}"
    if cert.organization_slug:
        return f"/resources/diving-organizations/{cert.organization_slug}"
    return "/resources/diving-organizations"


def fetch_cross_agency_peers_map(
    db: Session, tiers: set[str]
) -> dict[str, list[dict[str, Any]]]:
    """Batch-fetch peer certifications for a set of equivalency tiers to eliminate N+1 queries."""
    clean_tiers = {t for t in tiers if t}
    if not clean_tiers:
        return {}

    peers = (
        db.query(CertificationLevel)
        .options(joinedload(CertificationLevel.diving_organization))
        .filter(
            CertificationLevel.equivalency_tier.in_(clean_tiers),
            CertificationLevel.status == "active",
        )
        .all()
    )

    result: dict[str, list[dict[str, Any]]] = {}
    for p in peers:
        tier = p.equivalency_tier
        if tier not in result:
            result[tier] = []
        result[tier].append(
            {
                "id": p.id,
                "name": p.name,
                "organization_name": p.organization_name,
                "organization_acronym": p.organization_acronym,
                "max_depth_meters": p.max_depth_meters,
                "diving_organization_id": p.diving_organization_id,
                "route_path": build_cert_route_path(p),
            }
        )
    return result


def build_cert_summary_dict(
    cert: CertificationLevel,
    include_cross: bool = False,
    peers_map: dict[str, list[dict[str, Any]]] | None = None,
    db: Session | None = None,
) -> dict[str, Any]:
    """Serializes a CertificationLevel into a clean dictionary."""
    data: dict[str, Any] = {
        "id": cert.id,
        "name": cert.name,
        "slug": cert.slug,
        "organization_name": cert.organization_name,
        "organization_acronym": cert.organization_acronym,
        "category": cert.category,
        "track": cert.track,
        "max_depth": cert.max_depth,
        "max_depth_meters": cert.max_depth_meters,
        "deco_regime": cert.deco_regime,
        "max_deco_time_minutes": cert.max_deco_time_minutes,
        "bottom_gas_type": cert.bottom_gas_type,
        "gases": cert.gases,
        "apparatus_type": cert.apparatus_type or "open_circuit",
        "overhead_environment": cert.overhead_environment,
        "equivalency_tier": cert.equivalency_tier,
        "iso_standard": cert.iso_standard,
        "min_logged_dives": cert.min_logged_dives,
        "min_age": cert.min_age,
        "route_path": build_cert_route_path(cert),
    }

    if include_cross and cert.equivalency_tier:
        if peers_map is not None:
            tier_peers = peers_map.get(cert.equivalency_tier, [])
            data["cross_agency_alternatives"] = [
                {
                    "id": p["id"],
                    "name": p["name"],
                    "organization_name": p["organization_name"],
                    "organization_acronym": p["organization_acronym"],
                    "max_depth_meters": p["max_depth_meters"],
                    "route_path": p["route_path"],
                }
                for p in tier_peers
                if p["diving_organization_id"] != cert.diving_organization_id
            ]
        elif db is not None:
            peers = (
                db.query(CertificationLevel)
                .options(joinedload(CertificationLevel.diving_organization))
                .filter(
                    CertificationLevel.equivalency_tier == cert.equivalency_tier,
                    CertificationLevel.diving_organization_id
                    != cert.diving_organization_id,
                    CertificationLevel.status == "active",
                )
                .all()
            )
            data["cross_agency_alternatives"] = [
                {
                    "id": p.id,
                    "name": p.name,
                    "organization_name": p.organization_name,
                    "organization_acronym": p.organization_acronym,
                    "max_depth_meters": p.max_depth_meters,
                    "route_path": build_cert_route_path(p),
                }
                for p in peers
            ]
        else:
            data["cross_agency_alternatives"] = []
    elif include_cross:
        data["cross_agency_alternatives"] = []

    return data


def resolve_certification(
    db: Session, name_or_slug: str, org_filter: str | None = None
) -> CertificationLevel | None:
    """Resolve a course name, alias, or slug to an active CertificationLevel."""
    if not name_or_slug or not name_or_slug.strip():
        return None

    cleaned = name_or_slug.strip()
    # Check acronym expansion
    expanded_name = COMMON_ACRONYM_MAP.get(cleaned.lower(), cleaned)
    slug_val = slugify(expanded_name)

    query = (
        db.query(CertificationLevel)
        .options(joinedload(CertificationLevel.diving_organization))
        .join(DivingOrganization)
        .filter(CertificationLevel.status == "active")
    )

    if org_filter:
        org_clean = org_filter.strip().upper()
        query = query.filter(
            or_(
                DivingOrganization.acronym == org_clean,
                DivingOrganization.name.ilike(f"%{org_clean}%"),
            )
        )

    # 1. Exact match on slug or expanded name
    exact = query.filter(
        or_(
            CertificationLevel.slug == slug_val,
            CertificationLevel.name.ilike(expanded_name),
            CertificationLevel.name.ilike(cleaned),
        )
    ).first()
    if exact:
        return exact

    # 2. Substring match
    matches = query.filter(
        or_(
            CertificationLevel.name.ilike(f"%{expanded_name}%"),
            CertificationLevel.name.ilike(f"%{cleaned}%"),
        )
    ).all()
    if matches:
        # Prefer shortest matching name
        matches.sort(key=lambda c: len(c.name))
        return matches[0]

    return None


def execute_certification_progression(
    db: Session,
    current_user: User | None = None,
    current_course_name: str | None = None,
    target_course_name: str | None = None,
    organization: str | None = None,
    include_cross_agency: bool = True,
) -> list[dict[str, Any]]:
    """Explore scuba diving certification progression, prerequisites, unlocked next steps, and roadmaps."""
    held_certs: list[CertificationLevel] = []

    # 1. Resolve user credentials
    if current_course_name:
        resolved = resolve_certification(db, current_course_name, organization)
        if resolved:
            held_certs.append(resolved)
    elif current_user:
        user_certs = (
            db.query(UserCertification)
            .filter(
                UserCertification.user_id == current_user.id,
                UserCertification.is_active == True,  # noqa: E712
            )
            .all()
        )
        for uc in user_certs:
            if uc.certification_level_id:
                cl = db.get(CertificationLevel, uc.certification_level_id)
                if cl:
                    held_certs.append(cl)
            elif uc.certification_level:
                matched = resolve_certification(
                    db, uc.certification_level, org_filter=None
                )
                if matched:
                    held_certs.append(matched)

    if not held_certs and not target_course_name:
        return [
            {
                "entity_type": "clarification_prompt",
                "message": "Could you please specify your current diving certification (e.g., PADI Open Water Diver, SSI Advanced Adventurer) so I can show your next progression steps?",
            }
        ]

    held_ids = {c.id for c in held_certs}
    held_summaries = [
        build_cert_summary_dict(c, include_cross=False) for c in held_certs
    ]

    # Expand held certifications with transitive ancestors (e.g. holding Rescue Diver implies AOWD & OWD)
    satisfied_ids = set(held_ids)
    satisfied_tiers = {c.equivalency_tier for c in held_certs if c.equivalency_tier}
    to_expand = list(held_ids)
    while to_expand:
        cid = to_expand.pop(0)
        parent_prereqs = (
            db.query(CertificationPrerequisite)
            .filter(
                CertificationPrerequisite.certification_id == cid,
                CertificationPrerequisite.is_mandatory == True,  # noqa: E712
            )
            .all()
        )
        for p in parent_prereqs:
            if p.prerequisite_id not in satisfied_ids:
                satisfied_ids.add(p.prerequisite_id)
                p_cert = db.get(CertificationLevel, p.prerequisite_id)
                if p_cert and p_cert.equivalency_tier:
                    satisfied_tiers.add(p_cert.equivalency_tier)
                to_expand.append(p.prerequisite_id)

    # Cross-agency tier matching & technical hierarchy satisfaction
    CORE_TIER_RANKS = {
        "introductory_experience": 1,
        "supervised_diver": 2,
        "autonomous_diver": 3,
        "advanced_adventurer": 4,
        "nitrox": 4,
        "deep_diver": 5,
        "rescue_safety": 6,
        "technical_foundation": 7,
        "decompression_diver": 8,
        "extended_range_deco": 9,
        "technical_deco": 10,
        "hypoxic_trimix": 11,
    }

    max_rank = 0
    for c in held_certs:
        tier = c.equivalency_tier
        if tier and tier in CORE_TIER_RANKS:
            max_rank = max(max_rank, CORE_TIER_RANKS[tier])
        if (c.track == "technical" and (c.max_depth_meters or 0) >= 40) or (
            c.deco_regime in ("limited_decompression", "unlimited_decompression")
        ):
            max_rank = max(max_rank, CORE_TIER_RANKS["extended_range_deco"])

    if held_certs and max_rank >= CORE_TIER_RANKS["autonomous_diver"]:
        for t, r in CORE_TIER_RANKS.items():
            if r <= max_rank:
                satisfied_tiers.add(t)

    if satisfied_tiers:
        peer_certs = (
            db.query(CertificationLevel)
            .filter(
                CertificationLevel.equivalency_tier.in_(satisfied_tiers),
                CertificationLevel.status == "active",
            )
            .all()
        )
        for pc in peer_certs:
            satisfied_ids.add(pc.id)

    # Primary org from explicit filter or held cert
    primary_org_id = None
    primary_org_name = organization
    if organization:
        org_row = (
            db.query(DivingOrganization)
            .filter(
                or_(
                    DivingOrganization.acronym == organization.strip().upper(),
                    DivingOrganization.name.ilike(f"%{organization.strip()}%"),
                )
            )
            .first()
        )
        if org_row:
            primary_org_id = org_row.id
            primary_org_name = org_row.name

    if primary_org_id is None and held_certs:
        primary_org_id = held_certs[0].diving_organization_id
        primary_org_name = held_certs[0].organization_name

    # 2. Aspirational Roadmap if target course specified
    roadmap_data: dict[str, Any] | None = None
    if target_course_name:
        target_cert = resolve_certification(
            db,
            target_course_name,
            organization,
        )
        if target_cert:
            # Backward traversal to compute dependency closure
            ancestor_ids: set[int] = set()
            to_visit = [target_cert.id]
            visited = set()

            while to_visit:
                curr_id = to_visit.pop(0)
                if curr_id in visited:
                    continue
                visited.add(curr_id)

                prereq_rows = (
                    db.query(CertificationPrerequisite)
                    .filter(
                        CertificationPrerequisite.certification_id == curr_id,
                        CertificationPrerequisite.is_mandatory == True,  # noqa: E712
                    )
                    .all()
                )

                # Prioritize same-agency prerequisites to prevent leaking into foreign agency trees
                curr_cert = db.get(CertificationLevel, curr_id)
                curr_org_id = curr_cert.diving_organization_id if curr_cert else None

                same_org_prereqs = []
                other_org_prereqs = []
                for pr in prereq_rows:
                    p_cert = db.get(CertificationLevel, pr.prerequisite_id)
                    if p_cert and p_cert.diving_organization_id == curr_org_id:
                        same_org_prereqs.append(pr)
                    else:
                        other_org_prereqs.append(pr)

                chosen_prereqs = (
                    same_org_prereqs if same_org_prereqs else other_org_prereqs
                )
                for pr in chosen_prereqs:
                    ancestor_ids.add(pr.prerequisite_id)
                    if pr.prerequisite_id not in visited:
                        to_visit.append(pr.prerequisite_id)

            all_roadmap_ids = ancestor_ids | {target_cert.id}
            all_roadmap_certs = (
                db.query(CertificationLevel)
                .options(joinedload(CertificationLevel.diving_organization))
                .filter(CertificationLevel.id.in_(all_roadmap_ids))
                .order_by(
                    CertificationLevel.progression_order.asc(),
                    CertificationLevel.max_depth_meters.asc(),
                )
                .all()
            )

            # Determine immediate unfulfilled priority
            unfulfilled_ancestors = [
                c
                for c in all_roadmap_certs
                if c.id not in satisfied_ids and c.id != target_cert.id
            ]

            # Immediate priority steps are unfulfilled courses whose prerequisites are satisfied by satisfied_ids
            immediate_priority: list[CertificationLevel] = []
            for candidate in unfulfilled_ancestors:
                candidate_prereqs = (
                    db.query(CertificationPrerequisite)
                    .filter(
                        CertificationPrerequisite.certification_id == candidate.id,
                        CertificationPrerequisite.is_mandatory == True,  # noqa: E712
                    )
                    .all()
                )
                # If all prerequisites are in satisfied_ids (or has no prereqs)
                if all(p.prerequisite_id in satisfied_ids for p in candidate_prereqs):
                    immediate_priority.append(candidate)

            # If target itself has all its prerequisites satisfied by satisfied_ids, target is the priority!
            target_prereqs = (
                db.query(CertificationPrerequisite)
                .filter(
                    CertificationPrerequisite.certification_id == target_cert.id,
                    CertificationPrerequisite.is_mandatory == True,  # noqa: E712
                )
                .all()
            )
            if all(p.prerequisite_id in satisfied_ids for p in target_prereqs):
                immediate_priority = [target_cert]
            elif not immediate_priority and unfulfilled_ancestors:
                immediate_priority = [unfulfilled_ancestors[0]]

            roadmap_tiers = {
                c.equivalency_tier for c in all_roadmap_certs if c.equivalency_tier
            }
            roadmap_peers_map = (
                fetch_cross_agency_peers_map(db, roadmap_tiers)
                if include_cross_agency
                else {}
            )

            roadmap_data = {
                "target_course": build_cert_summary_dict(
                    target_cert, include_cross=False
                ),
                "steps": [
                    build_cert_summary_dict(
                        c,
                        include_cross=include_cross_agency,
                        peers_map=roadmap_peers_map,
                    )
                    for c in all_roadmap_certs
                ],
                "immediate_priority_steps": [
                    build_cert_summary_dict(
                        c,
                        include_cross=include_cross_agency,
                        peers_map=roadmap_peers_map,
                    )
                    for c in immediate_priority
                ],
            }

    # 3. Immediate Next Steps from held certs
    immediate_next_steps: list[dict[str, Any]] = []
    if held_ids:
        # Direct unlocked courses from any held cert
        prereq_edges = (
            db.query(CertificationPrerequisite)
            .filter(CertificationPrerequisite.prerequisite_id.in_(held_ids))
            .all()
        )
        unlocked_ids = {
            e.certification_id
            for e in prereq_edges
            if e.certification_id not in held_ids
        }

        if unlocked_ids:
            # Finding 1 fix: verify candidate unlocked courses have ALL mandatory prerequisites met
            valid_unlocked_ids = set()
            for cand_id in unlocked_ids:
                cand_prereqs = (
                    db.query(CertificationPrerequisite)
                    .filter(
                        CertificationPrerequisite.certification_id == cand_id,
                        CertificationPrerequisite.is_mandatory == True,  # noqa: E712
                    )
                    .all()
                )
                if all(p.prerequisite_id in held_ids for p in cand_prereqs):
                    valid_unlocked_ids.add(cand_id)

            if valid_unlocked_ids:
                unlocked_certs = (
                    db.query(CertificationLevel)
                    .options(joinedload(CertificationLevel.diving_organization))
                    .filter(
                        CertificationLevel.id.in_(valid_unlocked_ids),
                        CertificationLevel.status == "active",
                    )
                )
                if primary_org_id:
                    # Prioritize same agency
                    unlocked_certs = unlocked_certs.filter(
                        CertificationLevel.diving_organization_id == primary_org_id
                    )

                unlocked_list = unlocked_certs.order_by(
                    CertificationLevel.progression_order.asc(),
                    CertificationLevel.max_depth_meters.asc(),
                ).all()

                unlocked_tiers = {
                    c.equivalency_tier for c in unlocked_list if c.equivalency_tier
                }
                unlocked_peers_map = (
                    fetch_cross_agency_peers_map(db, unlocked_tiers)
                    if include_cross_agency
                    else {}
                )

                immediate_next_steps = [
                    build_cert_summary_dict(
                        c,
                        include_cross=include_cross_agency,
                        peers_map=unlocked_peers_map,
                    )
                    for c in unlocked_list
                ]

    result = {
        "entity_type": "certification_progression",
        "organization": primary_org_name,
        "current_certification": held_summaries[0] if held_summaries else None,
        "held_certifications": held_summaries,
        "immediate_next_steps": immediate_next_steps,
        "roadmap": roadmap_data,
    }

    return [result]


def execute_find_certifications_for_dive(
    db: Session,
    target_depth_meters: float | None = None,
    requires_decompression: bool = False,
    planned_deco_minutes: int | None = None,
    gas_type: str | None = None,
    apparatus_type: str | None = "open_circuit",
    overhead_environment: str | None = None,
    organization: str | None = None,
    dive_site_name: str | None = None,
    current_user: User | None = None,
    current_course_name: str | None = None,
) -> list[dict[str, Any]]:
    """Find the diving certifications required or qualified to perform a dive with specific operational constraints, or for a named dive site in Divemap."""
    site_dict: dict[str, Any] | None = None
    site_match: DiveSite | None = None
    site_tags: list[str] = []

    # 1. Resolve dive site if provided
    if dive_site_name and dive_site_name.strip():
        clean_site_name = dive_site_name.strip()
        site_match = (
            db.query(DiveSite)
            .options(joinedload(DiveSite.difficulty), joinedload(DiveSite.tags))
            .filter(
                DiveSite.name.ilike(f"%{clean_site_name}%"),
                DiveSite.deleted_at.is_(None),
            )
            .order_by(
                (DiveSite.status == "approved").desc(),
                DiveSite.view_count.desc(),
            )
            .first()
        )

        # Fallback check aliases if not found directly
        if not site_match:
            alias = (
                db.query(DiveSiteAlias)
                .join(DiveSite)
                .filter(
                    DiveSiteAlias.alias.ilike(f"%{clean_site_name}%"),
                    DiveSite.deleted_at.is_(None),
                )
                .first()
            )
            if alias:
                site_match = alias.dive_site

        if site_match:
            site_depth = (
                float(site_match.max_depth)
                if site_match.max_depth is not None
                else None
            )
            if target_depth_meters is None and site_depth is not None:
                target_depth_meters = site_depth

            # Infer constraints from site metadata
            site_tags = []
            if site_match.tags:
                site_tags = [
                    t.tag.name.lower() for t in site_match.tags if t.tag and t.tag.name
                ]

            if not overhead_environment:
                if any("cave" in t for t in site_tags):
                    overhead_environment = "cave"
                elif any("cavern" in t for t in site_tags):
                    overhead_environment = "cavern"
                elif (
                    any("wreck" in t for t in site_tags)
                    and (target_depth_meters or 0) > 30
                ):
                    overhead_environment = "wreck_penetration"

            # Check if technical decompression is implied
            is_technical_difficulty = (
                site_match.difficulty and site_match.difficulty.order_index >= 4
            )
            if (
                target_depth_meters and target_depth_meters > 40
            ) or is_technical_difficulty:
                requires_decompression = True

            site_dict = {
                "id": site_match.id,
                "name": site_match.name,
                "max_depth": site_depth,
                "difficulty": (
                    site_match.difficulty.label if site_match.difficulty else None
                ),
                "route_path": f"/dive-sites/{site_match.id}",
            }

    # Baseline default depth if none provided
    if target_depth_meters is None:
        target_depth_meters = 18.0

    query = (
        db.query(CertificationLevel)
        .options(joinedload(CertificationLevel.diving_organization))
        .join(DivingOrganization)
        .filter(CertificationLevel.status == "active")
    )

    if organization:
        org_clean = organization.strip().upper()
        query = query.filter(
            or_(
                DivingOrganization.acronym == org_clean,
                DivingOrganization.name.ilike(f"%{org_clean}%"),
            )
        )

    # Depth filter (overhead cave/cavern tracks start at Cavern Diving even if site depth exceeds 40m)
    if overhead_environment in ("cave", "cavern"):
        query = query.filter(
            or_(
                CertificationLevel.max_depth_meters >= target_depth_meters,
                CertificationLevel.overhead_environment.in_(
                    ["cavern", "cave", "advanced_cave"]
                ),
            )
        )
    else:
        query = query.filter(CertificationLevel.max_depth_meters >= target_depth_meters)

    # Decompression filter
    if requires_decompression or (planned_deco_minutes and planned_deco_minutes > 0):
        query = query.filter(
            CertificationLevel.deco_regime.in_(
                ["limited_decompression", "unlimited_decompression"]
            )
        )
        if planned_deco_minutes and planned_deco_minutes > 0:
            query = query.filter(
                or_(
                    CertificationLevel.max_deco_time_minutes.is_(None),
                    CertificationLevel.max_deco_time_minutes >= planned_deco_minutes,
                )
            )

    # Gas filter
    if gas_type:
        gt = gas_type.strip().lower()
        if gt == "trimix":
            query = query.filter(
                or_(
                    CertificationLevel.bottom_gas_type.in_(
                        ["normoxic_trimix", "hypoxic_trimix"]
                    ),
                    CertificationLevel.gases.ilike("%trimix%"),
                )
            )
        elif gt == "nitrox":
            query = query.filter(
                or_(
                    CertificationLevel.bottom_gas_type.in_(
                        ["nitrox", "normoxic_trimix", "hypoxic_trimix"]
                    ),
                    CertificationLevel.gases.ilike("%nitrox%"),
                    CertificationLevel.max_oxygen_percent > 21,
                )
            )
        elif gt == "helitrox":
            query = query.filter(
                or_(
                    CertificationLevel.diluent_type == "helitrox",
                    CertificationLevel.gases.ilike("%helitrox%"),
                    CertificationLevel.gases.ilike("%trimix%"),
                )
            )
        elif gt == "oxygen":
            query = query.filter(
                or_(
                    CertificationLevel.max_oxygen_percent == 100,
                    CertificationLevel.gases.ilike("%100%%"),
                )
            )

    # Apparatus filter
    if apparatus_type:
        query = query.filter(
            CertificationLevel.apparatus_type == apparatus_type.strip().lower()
        )

    # Overhead filter
    if overhead_environment:
        oe = overhead_environment.strip().lower()
        if oe in ("cave", "advanced_cave"):
            query = query.filter(
                CertificationLevel.overhead_environment.in_(
                    ["cave", "advanced_cave", "cavern"]
                )
            )
        elif oe == "cavern":
            query = query.filter(
                CertificationLevel.overhead_environment.in_(
                    ["cavern", "cave", "advanced_cave"]
                )
            )
        elif oe == "wreck_penetration":
            query = query.filter(
                CertificationLevel.overhead_environment == "wreck_penetration"
            )
        elif oe == "mine":
            query = query.filter(CertificationLevel.overhead_environment == "mine")
        else:
            query = query.filter(CertificationLevel.overhead_environment == oe)

    is_wreck = (overhead_environment == "wreck_penetration") or (
        site_match
        and (
            any("wreck" in t for t in site_tags)
            or "wreck" in (site_match.name or "").lower()
        )
    )
    is_cave = (overhead_environment in ("cave", "advanced_cave")) or (
        site_match
        and (
            any("cave" in t for t in site_tags)
            or "cave" in (site_match.name or "").lower()
        )
    )
    is_cavern = (overhead_environment == "cavern") or (
        site_match
        and (
            any("cavern" in t for t in site_tags)
            or "cavern" in (site_match.name or "").lower()
        )
    )
    is_ice = bool(site_match and any("ice" in t for t in site_tags))

    raw_certs = query.all()

    # Filter out environment-specific specialty certifications if the dive does not involve that environment
    filtered_certs: list[CertificationLevel] = []
    for c in raw_certs:
        c_name = c.name.lower()
        c_overhead = (c.overhead_environment or "open_water").lower()

        # Exclude wreck certs if not a wreck dive
        if not is_wreck and ("wreck" in c_name or c_overhead == "wreck_penetration"):
            continue

        # Exclude cave certs if not a cave dive
        if not is_cave and (
            "cave" in c_name or c_overhead in ("cave", "advanced_cave")
        ):
            continue

        # Exclude cavern certs if neither cavern nor cave
        if (
            not is_cavern
            and not is_cave
            and ("cavern" in c_name or c_overhead == "cavern")
        ):
            continue

        # Exclude ice certs if not ice
        if not is_ice and "ice" in c_name:
            continue

        filtered_certs.append(c)

    def get_cert_rank_priority(c: CertificationLevel) -> int:
        c_name = c.name.lower()
        c_track = (c.track or "").lower()
        c_overhead = (c.overhead_environment or "open_water").lower()

        # If cave/cavern dive, prioritize cavern (entry) -> cave -> full cave
        if overhead_environment in ("cave", "cavern"):
            if "cavern" in c_name or c_overhead == "cavern":
                return 0
            if "full cave" in c_name:
                return 2
            if "cave" in c_name or c_overhead in ("cave", "advanced_cave"):
                return 1
            return 3

        # If wreck dive, prioritize wreck penetration courses
        if overhead_environment == "wreck_penetration":
            if "technical wreck" in c_name:
                return 1
            if "wreck" in c_name or c_overhead == "wreck_penetration":
                return 0
            return 3

        # Core recreational depth progression certifications (highest priority)
        is_core_rec = (
            any(
                k in c_name
                for k in [
                    "open water",
                    "ocean diver",
                    "sports diver",
                    "club diver",
                    "autonomous diver",
                    "1 star",
                    "2 star",
                    "3 star",
                    "deep diver",
                    "advanced adventurer",
                ]
            )
            and "specialty" not in c_name
        )

        if is_core_rec:
            return 0

        # Core technical progression
        is_core_tec = (
            c_track == "technical"
            and any(
                k in c_name
                for k in [
                    "tec ",
                    "technical",
                    "decompression procedures",
                    "extended range",
                    "trimix",
                    "normoxic",
                ]
            )
            and "specialty" not in c_name
        )
        if is_core_tec:
            return 1

        if c_track in ("recreational", "foundations"):
            return 2

        if c_track == "technical":
            return 3

        # Equipment & niche specialties (e.g. Dry Suit, Sidemount, Waves/Currents)
        return 4

    # Resolve user held certifications before sorting to prioritize user's primary agency
    held_certs: list[CertificationLevel] = []
    if current_course_name:
        resolved_c = resolve_certification(db, current_course_name, organization)
        if resolved_c:
            held_certs.append(resolved_c)
    elif current_user:
        user_records = (
            db.query(UserCertification)
            .filter(
                UserCertification.user_id == current_user.id,
                UserCertification.is_active == True,  # noqa: E712
            )
            .all()
        )
        for ur in user_records:
            if ur.certification_level_id:
                cl = db.get(CertificationLevel, ur.certification_level_id)
                if cl:
                    held_certs.append(cl)
            elif ur.certification_level:
                matched_cl = resolve_certification(db, ur.certification_level)
                if matched_cl:
                    held_certs.append(matched_cl)

    # Determine user primary organization from their highest qualification held
    user_primary_org_id = None
    if held_certs:
        best_cert = max(
            held_certs,
            key=lambda c: (
                1 if c.track == "technical" else 0,
                c.max_depth_meters or 0,
            ),
        )
        user_primary_org_id = best_cert.diving_organization_id

    preferred_org_id = None
    if organization:
        matching_org = (
            db.query(DivingOrganization)
            .filter(
                or_(
                    DivingOrganization.acronym == organization.strip().upper(),
                    DivingOrganization.name.ilike(f"%{organization.strip()}%"),
                )
            )
            .first()
        )
        if matching_org:
            preferred_org_id = matching_org.id
    elif user_primary_org_id:
        preferred_org_id = user_primary_org_id

    # Sort: user's primary agency first, then core progression priority, then closest depth, then progression order
    filtered_certs.sort(
        key=lambda c: (
            0
            if (preferred_org_id and c.diving_organization_id == preferred_org_id)
            else 1,
            get_cert_rank_priority(c),
            abs((c.max_depth_meters or 999) - target_depth_meters),
            c.progression_order or 100,
        )
    )

    certs = filtered_certs
    summaries = [build_cert_summary_dict(c, include_cross=False) for c in certs]
    min_qual_summary = summaries[0] if summaries else None

    # Modular alternatives guidance
    modular_note: str | None = None
    is_multi_discipline = (
        (target_depth_meters > 20)
        + bool(gas_type and gas_type.lower() != "air")
        + bool(overhead_environment and overhead_environment.lower() != "open_water")
    ) >= 2

    if is_multi_discipline:
        modular_note = (
            "Modular alternative note: In addition to all-in-one technical ratings, divers can also consider modular specialty certifications "
            "(such as Deep Diver, Enriched Air Nitrox, and Wreck Diver) if conducting dives within recreational non-decompression limits."
        )

    # User qualification check & gap analysis
    user_status: dict[str, Any] | None = None

    if held_certs:
        # Check if any held certification qualifies for the dive
        qualifying_held = [
            c
            for c in held_certs
            if (c.max_depth_meters or 0) >= target_depth_meters
            and (
                not requires_decompression
                or c.deco_regime in ("limited_decompression", "unlimited_decompression")
            )
            and (
                not overhead_environment
                or (
                    overhead_environment in ("cave", "advanced_cave")
                    and (c.overhead_environment or "").lower()
                    in ("cave", "advanced_cave")
                )
                or (
                    overhead_environment == "cavern"
                    and (c.overhead_environment or "").lower()
                    in ("cavern", "cave", "advanced_cave")
                )
                or (
                    overhead_environment == "wreck_penetration"
                    and (c.overhead_environment or "").lower() == "wreck_penetration"
                )
            )
        ]

        if qualifying_held:
            user_status = {
                "is_qualified": True,
                "message": "You already hold a qualifying certification for this dive.",
                "qualifying_held_certifications": [
                    build_cert_summary_dict(c, include_cross=False)
                    for c in qualifying_held
                ],
            }
        else:
            # User is not qualified. Calculate progression roadmap to the minimum qualification!
            target_goal_name = min_qual_summary["name"] if min_qual_summary else None
            roadmap_info = None
            immediate_next = None

            if target_goal_name:
                target_org = organization or (
                    min_qual_summary.get("organization_acronym")
                    if min_qual_summary
                    else None
                )
                progression_res = execute_certification_progression(
                    db=db,
                    current_user=current_user,
                    current_course_name=current_course_name,
                    target_course_name=target_goal_name,
                    organization=target_org,
                )
                if progression_res and progression_res[0].get("roadmap"):
                    roadmap_info = progression_res[0]["roadmap"]
                    prio_steps = roadmap_info.get("immediate_priority_steps", [])
                    immediate_next = prio_steps[0] if prio_steps else None

            user_status = {
                "is_qualified": False,
                "message": f"Your current certification(s) do not qualify for this dive ({target_depth_meters}m).",
                "target_certification": min_qual_summary,
                "immediate_next_step": immediate_next,
                "roadmap_to_qualify": roadmap_info,
            }

    return [
        {
            "entity_type": "dive_certification_match",
            "dive_site": site_dict,
            "target_depth_meters": target_depth_meters,
            "requires_decompression": requires_decompression,
            "planned_deco_minutes": planned_deco_minutes,
            "gas_type": gas_type,
            "apparatus_type": apparatus_type,
            "overhead_environment": overhead_environment,
            "minimum_qualifying_certification": min_qual_summary,
            "qualifying_certifications": summaries,
            "user_qualification_status": user_status,
            "modular_alternatives_note": modular_note,
        }
    ]


def execute_compare_certifications(
    db: Session,
    courses_to_compare: list[str],
) -> list[dict[str, Any]]:
    """Compare technical specifications, depth limits, decompression regimes, gases, and prerequisites of 2 to 4 certifications."""
    if not courses_to_compare:
        return [
            {
                "entity_type": "clarification_prompt",
                "message": "Please provide 2 to 4 certification names to compare (e.g. 'PADI Tec 40 vs SSI Extended Range Nitrox').",
            }
        ]

    resolved_certs: list[CertificationLevel] = []
    unresolved_names: list[str] = []
    seen_ids: set[int] = set()

    for name in courses_to_compare:
        cert = resolve_certification(db, name)
        if cert and cert.id not in seen_ids:
            resolved_certs.append(cert)
            seen_ids.add(cert.id)
        elif not cert:
            unresolved_names.append(name)

    if len(resolved_certs) < 2:
        msg = (
            "Could not find enough recognized certifications to perform a comparison. "
        )
        if unresolved_names:
            msg += f"Could not find: {', '.join(unresolved_names)}. "
        msg += "Please provide at least 2 valid certification names (e.g., 'PADI Tec 40', 'SSI Extended Range Nitrox', 'TDI Decompression Procedures')."
        return [
            {
                "entity_type": "clarification_prompt",
                "message": msg,
            }
        ]

    compare_certs = resolved_certs[:4]
    matrix = build_spec_matrix(compare_certs)
    cert_ids_str = ",".join(str(c.id) for c in compare_certs)
    comparison_url = f"/resources/certifications/compare?certs={cert_ids_str}"

    return [
        {
            "entity_type": "certification_comparison",
            "route_path": comparison_url,
            "comparison_matrix": matrix,
            "compared_courses": [
                {
                    "id": c.id,
                    "name": c.name,
                    "organization_name": c.organization_name,
                    "organization_acronym": c.organization_acronym,
                    "route_path": build_cert_route_path(c),
                }
                for c in compare_certs
            ],
        }
    ]
