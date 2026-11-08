#!/usr/bin/env python3
"""
Populate and synchronize diving organizations and refined certification levels.
Reads modular curriculum JSON files from backend/assets/curriculum/ and idempotently
upserts organizations, certifications, operational envelopes, and prerequisite edges.
"""

import json
import logging
import os
import re
import sys
import unicodedata
from pathlib import Path

from sqlalchemy.orm import Session

# Allow running as standalone script or module
if __name__ == "__main__":
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
    from app.database import SessionLocal
    from app.models import (
        CertificationLevel,
        CertificationPrerequisite,
        DivingOrganization,
    )
else:
    from app.models import (
        CertificationLevel,
        CertificationPrerequisite,
        DivingOrganization,
    )

logger = logging.getLogger(__name__)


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
    cleaned = re.sub(r"\s*\([A-Z0-9\*\/\-]{1,6}\)", "", text).strip().lower()
    return cleaned


def compute_transitive_reduction(edges: set[tuple[int, int]]) -> set[tuple[int, int]]:
    """
    Computes the transitive reduction of a DAG represented by a set of (source, target) edges,
    where source is prerequisite and target is unlocked course.
    An edge (u, v) is removed if there is another path from u to v of length >= 2.
    """
    adj = {}
    for u, v in edges:
        adj.setdefault(u, set()).add(v)

    descendants_cache = {}

    def get_descendants(node):
        if node in descendants_cache:
            return descendants_cache[node]
        desc = set()
        for child in adj.get(node, ()):
            desc.add(child)
            desc.update(get_descendants(child))
        descendants_cache[node] = desc
        return desc

    reduced_edges = set()
    for u, v in edges:
        other_children = adj.get(u, set()) - {v}
        is_redundant = any(v in get_descendants(child) for child in other_children)
        if not is_redundant:
            reduced_edges.add((u, v))

    return reduced_edges


def populate_certifications(
    db: Session,
    curriculum_path: Path | str | None = None,
    force: bool = False,
) -> dict:
    assets_dir = Path(__file__).resolve().parent.parent / "assets"
    curriculum_dir = assets_dir / "curriculum"
    single_file = assets_dir / "refined_certifications_curriculum.json"

    if curriculum_path is not None:
        target_path = Path(curriculum_path)
        if target_path.is_dir():
            curriculum_data = []
            for f in sorted(target_path.glob("*.json")):
                with open(f, encoding="utf-8") as json_f:
                    curriculum_data.append(json.load(json_f))
        elif target_path.is_file():
            with open(target_path, encoding="utf-8") as json_f:
                curriculum_data = json.load(json_f)
        else:
            raise FileNotFoundError(f"Curriculum path not found: {target_path}")
    elif curriculum_dir.is_dir() and list(curriculum_dir.glob("*.json")):
        curriculum_data = []
        for f in sorted(curriculum_dir.glob("*.json")):
            with open(f, encoding="utf-8") as json_f:
                curriculum_data.append(json.load(json_f))
    elif single_file.is_file():
        with open(single_file, encoding="utf-8") as json_f:
            curriculum_data = json.load(json_f)
    else:
        raise FileNotFoundError(
            f"No curriculum data found in {curriculum_dir} or {single_file}"
        )

    stats = {
        "organizations_upserted": 0,
        "certifications_upserted": 0,
        "prerequisites_linked": 0,
    }

    # Pass 1: Upsert organizations and certifications
    created_or_updated_certs = {}  # (org_id, cert_name.lower()) -> cert
    cert_data_map = {}  # cert_id -> cert_json

    for org_entry in curriculum_data:
        acronym = org_entry.get("acronym")
        org_name = org_entry.get("name")

        # Match organization by acronym or name
        org = (
            db.query(DivingOrganization)
            .filter(
                (DivingOrganization.acronym == acronym)
                | (DivingOrganization.name == org_name)
            )
            .first()
        )
        if not org:
            org = DivingOrganization(
                name=org_name,
                acronym=acronym,
                website=org_entry.get("website"),
                logo_url=org_entry.get("logo_url"),
                description=org_entry.get("description"),
                country=org_entry.get("country"),
                founded_year=org_entry.get("founded_year"),
            )
            db.add(org)
            db.flush()
        else:
            # Update fields
            if org_entry.get("website"):
                org.website = org_entry.get("website")
            if org_entry.get("description"):
                org.description = org_entry.get("description")
            if org_entry.get("logo_url"):
                org.logo_url = org_entry.get("logo_url")
            if org_entry.get("country"):
                org.country = org_entry.get("country")
            if org_entry.get("founded_year"):
                org.founded_year = org_entry.get("founded_year")

        stats["organizations_upserted"] += 1

        for c_data in org_entry.get("certifications", []):
            name = c_data.get("name")
            slug = c_data.get("slug") or slugify(name)
            clean_name = normalize_name(name)
            clean_slug = slugify(clean_name)

            # Match certification by organization + slug or name (accounting for parentheticals)
            existing_org_certs = (
                db.query(CertificationLevel)
                .filter(CertificationLevel.diving_organization_id == org.id)
                .all()
            )
            cert = None
            for ec in existing_org_certs:
                if (
                    getattr(ec, "seed_slug", None) == slug
                    or ec.slug in (slug, clean_slug)
                    or ec.name.lower() in (name.lower(), clean_name)
                    or normalize_name(ec.name) == clean_name
                ):
                    cert = ec
                    break

            if not cert:
                cert = CertificationLevel(
                    diving_organization_id=org.id,
                    name=name,
                    slug=slug,
                    seed_slug=slug,
                )
                db.add(cert)
                db.flush()
            elif not force and getattr(cert, "has_custom_edits", False):
                # Preserve customized columns and prerequisite edges. Still index the
                # row for cross-cert matching, but do not feed seed into pass 2.
                if not getattr(cert, "seed_slug", None):
                    cert.seed_slug = slug
                created_or_updated_certs[(org.id, name.lower())] = cert
                created_or_updated_certs[(org.id, slug)] = cert
                created_or_updated_certs[(org.id, clean_name)] = cert
                created_or_updated_certs[(org.id, clean_slug)] = cert
                stats["certifications_preserved"] = (
                    stats.get("certifications_preserved", 0) + 1
                )
                continue

            # Update all operational attributes
            cert.name = name
            cert.slug = slug
            cert.seed_slug = slug
            if force:
                cert.has_custom_edits = False
            cert.category = c_data.get("category", cert.category)
            cert.track = c_data.get("track", cert.track)
            cert.status = c_data.get("status", "active")
            cert.version_year = c_data.get("version_year", cert.version_year)
            cert.progression_order = c_data.get("progression_order", 100)
            cert.apparatus_type = c_data.get("apparatus_type", "open_circuit")
            cert.is_unit_specific = c_data.get("is_unit_specific", False)
            cert.overhead_environment = c_data.get(
                "overhead_environment", cert.overhead_environment
            )
            cert.max_depth = c_data.get("max_depth", cert.max_depth)
            cert.max_depth_meters = c_data.get(
                "max_depth_meters", cert.max_depth_meters
            )
            cert.depth_conditions = c_data.get(
                "depth_conditions", cert.depth_conditions
            )
            cert.deco_regime = c_data.get("deco_regime", "no_decompression")
            cert.max_deco_time_minutes = c_data.get(
                "max_deco_time_minutes", cert.max_deco_time_minutes
            )
            cert.deco_time_limit = c_data.get("deco_time_limit", cert.deco_time_limit)
            cert.bottom_gas_type = c_data.get("bottom_gas_type", "air")
            cert.diluent_type = c_data.get("diluent_type", cert.diluent_type)
            cert.gases = c_data.get("gases", cert.gases)
            cert.max_oxygen_percent = c_data.get(
                "max_oxygen_percent", cert.max_oxygen_percent
            )
            cert.min_oxygen_percent = c_data.get(
                "min_oxygen_percent", cert.min_oxygen_percent
            )
            cert.max_deco_stages = c_data.get("max_deco_stages", cert.max_deco_stages)
            cert.bailout_cylinders = c_data.get(
                "bailout_cylinders", cert.bailout_cylinders
            )
            cert.tanks = c_data.get("tanks", cert.tanks)
            cert.allowed_configurations = c_data.get(
                "allowed_configurations", cert.allowed_configurations
            )
            cert.mandatory_rig = c_data.get("mandatory_rig", cert.mandatory_rig)
            cert.min_age = c_data.get("min_age", cert.min_age)
            cert.min_logged_dives = c_data.get(
                "min_logged_dives", cert.min_logged_dives
            )
            cert.min_ccr_hours = c_data.get("min_ccr_hours", cert.min_ccr_hours)
            cert.dive_experience_conditions = c_data.get(
                "dive_experience_conditions", cert.dive_experience_conditions
            )
            cert.special_entry_requirements = c_data.get(
                "special_entry_requirements", cert.special_entry_requirements
            )
            cert.prerequisites = c_data.get("prerequisites", cert.prerequisites)
            cert.unsupervised_buddy_diving = c_data.get(
                "unsupervised_buddy_diving", cert.unsupervised_buddy_diving
            )
            cert.qualifications_summary = c_data.get(
                "qualifications_summary", cert.qualifications_summary
            )
            cert.dive_center_notes = c_data.get(
                "dive_center_notes", cert.dive_center_notes
            )
            cert.course_duration = c_data.get("course_duration", cert.course_duration)
            cert.min_training_dives = c_data.get("min_training_dives", 0)
            cert.classroom_hours = c_data.get("classroom_hours", cert.classroom_hours)
            cert.course_summary = c_data.get("course_summary", cert.course_summary)
            cert.iso_standard = c_data.get("iso_standard", cert.iso_standard)
            cert.official_reference_url = c_data.get(
                "official_reference_url", cert.official_reference_url
            )
            cert.equivalency_tier = c_data.get(
                "equivalency_tier", cert.equivalency_tier
            )
            cert.equivalency_summary = c_data.get(
                "equivalency_summary", cert.equivalency_summary
            )

            stripped_name = re.sub(r"\s+", " ", re.sub(r"\([^\)]*\)", "", name)).strip()
            stripped_slug = slugify(stripped_name)

            created_or_updated_certs[(org.id, name.lower())] = cert
            created_or_updated_certs[(org.id, slug)] = cert
            created_or_updated_certs[(org.id, clean_name)] = cert
            created_or_updated_certs[(org.id, clean_slug)] = cert
            created_or_updated_certs[(org.id, stripped_name.lower())] = cert
            created_or_updated_certs[(org.id, stripped_slug)] = cert
            cert_data_map[cert.id] = (org.id, c_data)
            stats["certifications_upserted"] += 1

    db.flush()

    # Pass 2: Establish prerequisite links and superseded references accurately with pruning
    certs_by_clean_name = {}
    for (_o_id, key_name), c_obj in created_or_updated_certs.items():
        if isinstance(key_name, str):
            certs_by_clean_name.setdefault(key_name.lower(), []).append(c_obj)

    desired_prereq_pairs = set()

    for cert_id, (org_id, c_data) in cert_data_map.items():
        cert = db.get(CertificationLevel, cert_id)
        if not cert:
            continue

        cert_order = cert.progression_order or 100

        # Upstream prerequisites: cert requires prereq
        for prereq_name in c_data.get("upstream_prerequisite_names", []):
            clean_prereq = normalize_name(prereq_name).lower()
            clean_prereq_slug = slugify(clean_prereq)
            stripped_prereq = (
                re.sub(r"\s+", " ", re.sub(r"\([^\)]*\)", "", prereq_name))
                .strip()
                .lower()
            )
            stripped_prereq_slug = slugify(stripped_prereq)

            # 1. Exact match within same organization
            same_org_prereq = (
                created_or_updated_certs.get((org_id, prereq_name.lower()))
                or created_or_updated_certs.get((org_id, slugify(prereq_name)))
                or created_or_updated_certs.get((org_id, clean_prereq))
                or created_or_updated_certs.get((org_id, clean_prereq_slug))
                or created_or_updated_certs.get((org_id, stripped_prereq))
                or created_or_updated_certs.get((org_id, stripped_prereq_slug))
            )

            if same_org_prereq and same_org_prereq.id != cert.id:
                desired_prereq_pairs.add((cert.id, same_org_prereq.id))

            # 2. Cross-agency equivalents
            candidates = (
                certs_by_clean_name.get(clean_prereq, [])
                + certs_by_clean_name.get(clean_prereq_slug, [])
                + certs_by_clean_name.get(stripped_prereq, [])
                + certs_by_clean_name.get(stripped_prereq_slug, [])
            )
            for cand in candidates:
                if cand.diving_organization_id != org_id and cand.id != cert.id:
                    cand_order = cand.progression_order or 100
                    # Sanity check: precursor cannot have much higher order
                    if cand_order <= cert_order + 50:
                        desired_prereq_pairs.add((cert.id, cand.id))

        # Superseded references
        superseded_by_name = c_data.get("superseded_by_name")
        if superseded_by_name:
            clean_superseded = normalize_name(superseded_by_name).lower()
            repl_cert = (
                created_or_updated_certs.get((org_id, superseded_by_name.lower()))
                or created_or_updated_certs.get((org_id, slugify(superseded_by_name)))
                or created_or_updated_certs.get((org_id, clean_superseded))
                or created_or_updated_certs.get((org_id, slugify(clean_superseded)))
            )
            if repl_cert:
                cert.superseded_by_id = repl_cert.id

    # Pass 2.5: Apply transitive reduction on same-agency prerequisite edges
    cert_org_map = {cid: oid for cid, (oid, _) in cert_data_map.items()}
    same_org_edges_by_org = {}
    cross_org_pairs = set()

    for cert_id, prereq_id in desired_prereq_pairs:
        cert_org = cert_org_map.get(cert_id)
        prereq_org = cert_org_map.get(prereq_id)
        if cert_org and prereq_org and cert_org == prereq_org:
            # Directed edge is prereq_id -> cert_id
            same_org_edges_by_org.setdefault(cert_org, set()).add((prereq_id, cert_id))
        else:
            cross_org_pairs.add((cert_id, prereq_id))

    reduced_prereq_pairs = set(cross_org_pairs)
    for _org_id, org_edges in same_org_edges_by_org.items():
        reduced_edges = compute_transitive_reduction(org_edges)
        for prereq_id, cert_id in reduced_edges:
            reduced_prereq_pairs.add((cert_id, prereq_id))

    desired_prereq_pairs = reduced_prereq_pairs

    # Synchronize with database: delete stale links and insert new links
    existing_links = {
        (p.certification_id, p.prerequisite_id): p
        for p in db.query(CertificationPrerequisite).all()
    }

    customized_cert_ids = {
        c.id
        for c in db.query(CertificationLevel)
        .filter(CertificationLevel.has_custom_edits.is_(True))
        .all()
    }

    pruned_count = 0
    for pair, link_obj in existing_links.items():
        if pair not in desired_prereq_pairs:
            cert_id, _prereq_id = pair
            # Keep prerequisite edges owned by customized certifications
            if cert_id in customized_cert_ids:
                continue
            db.delete(link_obj)
            pruned_count += 1

    added_count = 0
    for cert_id, prereq_id in desired_prereq_pairs:
        if (cert_id, prereq_id) not in existing_links:
            db.add(
                CertificationPrerequisite(
                    certification_id=cert_id,
                    prerequisite_id=prereq_id,
                    is_mandatory=True,
                    relationship_type="direct_precursor",
                )
            )
            added_count += 1

    stats["prerequisites_linked"] = added_count
    stats["prerequisites_pruned"] = pruned_count
    db.commit()

    db.commit()
    return stats


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="Populate refined diving certifications curriculum into database"
    )
    parser.add_argument(
        "--force",
        "--force-overwrite",
        action="store_true",
        help="Force overwrite all certifications regardless of has_custom_edits status",
    )
    args = parser.parse_args()

    db = SessionLocal()
    try:
        stats = populate_certifications(db, force=args.force)
        print(f"Population complete: {stats}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
