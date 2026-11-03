import pytest

from app.models import (
    CertificationComparisonCache,
    CertificationLevel,
    CertificationPrerequisite,
    DivingOrganization,
)


def test_certification_level_operational_fields(db_session):
    org = db_session.query(DivingOrganization).filter_by(acronym="GUE").first()
    if not org:
        org = DivingOrganization(
            name="Global Underwater Explorers Test Org",
            acronym="GUE_TEST",
        )
        db_session.add(org)
        db_session.commit()

    tech1 = CertificationLevel(
        diving_organization_id=org.id,
        name="Technical Diver 1",
        slug="technical-diver-1",
        category="Technical Track",
        status="active",
        version_year=2024,
        apparatus_type="open_circuit",
        is_unit_specific=False,
        overhead_environment="open_water",
        max_depth="51m (170ft)",
        max_depth_meters=51,
        depth_conditions="51m on Trimix 18/45 or 21/35; Deep Air strictly prohibited",
        deco_regime="limited_decompression",
        max_deco_time_minutes=30,
        deco_time_limit="Max 30 minutes decompression obligation",
        bottom_gas_type="normoxic_trimix",
        diluent_type=None,
        gases="Trimix 21/35, Trimix 18/45, 100% Oxygen for decompression",
        max_oxygen_percent=100,
        min_oxygen_percent=18,
        max_deco_stages=1,
        bailout_cylinders=0,
        tanks="DIR-compliant double cylinders + 1 decompression stage cylinder",
        allowed_configurations=["twinset"],
        mandatory_rig="DIR-compliant Twinset with manifold and isolation valve",
        min_age=18,
        min_logged_dives=100,
        min_ccr_hours=0,
        dive_experience_conditions="Minimum 100 logged dives beyond Open Water, at least 20 in double tanks",
        special_entry_requirements="GUE Fundamentals rating with Technical pass",
        prerequisites="GUE Fundamentals (Tech Pass), min 18 years old, 100 logged dives",
        unsupervised_buddy_diving=True,
        qualifications_summary=[
            "Conduct decompression dives to a maximum depth of 51 meters",
            "Use normoxic trimix to eliminate nitrogen narcosis",
            "Perform planned stage decompression using 100% oxygen up to 30 minutes",
        ],
        iso_standard=None,
        equivalency_tier="normoxic_trimix",
        equivalency_summary="Equivalent to PADI Tec 50, SSI Technical XR, TDI Extended Range / Entry Trimix",
    )
    db_session.add(tech1)
    db_session.commit()

    saved_cert = (
        db_session.query(CertificationLevel).filter_by(slug="technical-diver-1").first()
    )
    assert saved_cert is not None
    assert saved_cert.max_depth_meters == 51
    assert saved_cert.deco_regime == "limited_decompression"
    assert saved_cert.bottom_gas_type == "normoxic_trimix"
    assert saved_cert.allowed_configurations == ["twinset"]
    assert len(saved_cert.qualifications_summary) == 3
    assert saved_cert.status == "active"
    assert saved_cert.version_year == 2024


def test_certification_prerequisites_many_to_many(db_session):
    org = db_session.query(DivingOrganization).filter_by(acronym="TDI").first()
    if not org:
        org = DivingOrganization(
            name="Technical Diving International Test Org",
            acronym="TDI_TEST",
        )
        db_session.add(org)
        db_session.commit()

    nitrox = CertificationLevel(
        diving_organization_id=org.id,
        name="Advanced Nitrox Diver",
        slug="advanced-nitrox-diver",
        category="Technical Track",
        max_depth_meters=40,
    )
    deco_proc = CertificationLevel(
        diving_organization_id=org.id,
        name="Decompression Procedures",
        slug="decompression-procedures",
        category="Technical Track",
        max_depth_meters=45,
    )
    trimix = CertificationLevel(
        diving_organization_id=org.id,
        name="Trimix Diver",
        slug="trimix-diver",
        category="Technical Track",
        max_depth_meters=60,
    )
    db_session.add_all([nitrox, deco_proc, trimix])
    db_session.commit()

    # Link prerequisites: Trimix requires Advanced Nitrox and Decompression Procedures
    trimix.prerequisite_courses.append(nitrox)
    trimix.prerequisite_courses.append(deco_proc)
    db_session.commit()

    reloaded_trimix = (
        db_session.query(CertificationLevel).filter_by(slug="trimix-diver").first()
    )
    assert len(reloaded_trimix.prerequisite_courses) == 2
    prereq_slugs = {c.slug for c in reloaded_trimix.prerequisite_courses}
    assert "advanced-nitrox-diver" in prereq_slugs
    assert "decompression-procedures" in prereq_slugs

    # Verify backref unlocked_courses
    reloaded_nitrox = (
        db_session.query(CertificationLevel)
        .filter_by(slug="advanced-nitrox-diver")
        .first()
    )
    assert len(reloaded_nitrox.unlocked_courses) == 1
    assert reloaded_nitrox.unlocked_courses[0].slug == "trimix-diver"

    # Verify CertificationPrerequisite join table record
    prereq_link = (
        db_session.query(CertificationPrerequisite)
        .filter_by(certification_id=trimix.id, prerequisite_id=nitrox.id)
        .first()
    )
    assert prereq_link is not None
    assert prereq_link.is_mandatory is True
    assert prereq_link.relationship_type == "direct_precursor"


def test_certification_superseded_relationship(db_session):
    org = DivingOrganization(
        name="Dive RAID",
        acronym="RAID_TEST",
    )
    db_session.add(org)
    db_session.commit()

    new_course = CertificationLevel(
        diving_organization_id=org.id,
        name="Decompression Diver",
        slug="decompression-diver",
        category="Technical Track",
        status="active",
        version_year=2024,
    )
    db_session.add(new_course)
    db_session.commit()

    old_course = CertificationLevel(
        diving_organization_id=org.id,
        name="Deco 40",
        slug="deco-40",
        category="Technical Track",
        status="superseded",
        version_year=2018,
        superseded_by_id=new_course.id,
    )
    db_session.add(old_course)
    db_session.commit()

    reloaded_old = (
        db_session.query(CertificationLevel).filter_by(slug="deco-40").first()
    )
    assert reloaded_old.superseded_by is not None
    assert reloaded_old.superseded_by.name == "Decompression Diver"

    reloaded_new = (
        db_session.query(CertificationLevel)
        .filter_by(slug="decompression-diver")
        .first()
    )
    assert len(reloaded_new.supersedes) == 1
    assert reloaded_new.supersedes[0].name == "Deco 40"


def test_certification_comparison_cache(db_session):
    cache_entry = CertificationComparisonCache(
        cache_key="1-2-3",
        comparison_matrix={
            "headers": ["Metric", "PADI Tec 50", "SSI Technical XR"],
            "rows": [
                {"metric": "Max Depth", "cert_1": "50m", "cert_2": "50m"},
                {"metric": "Deco Regime", "cert_1": "Unlimited", "cert_2": "Unlimited"},
            ],
        },
        agent_analysis="Both courses qualify divers to conduct accelerated decompression dives to 50 meters.",
    )
    db_session.add(cache_entry)
    db_session.commit()

    cached = (
        db_session.query(CertificationComparisonCache)
        .filter_by(cache_key="1-2-3")
        .first()
    )
    assert cached is not None
    assert cached.comparison_matrix["rows"][0]["metric"] == "Max Depth"
    assert "accelerated decompression" in cached.agent_analysis
    assert cached.created_at is not None
