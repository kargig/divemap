import json
from pathlib import Path

from app.models import (
    CertificationLevel,
    CertificationPrerequisite,
    DivingOrganization,
)
from scripts.populate_refined_certifications import populate_certifications


def test_populate_certifications_from_sample_data(db_session, tmp_path):
    sample_data = [
        {
            "acronym": "PADI_TEST",
            "name": "PADI Test Organization",
            "slug": "padi-test",
            "website": "https://padi.example.com",
            "logo_url": "https://padi.example.com/logo.png",
            "description": "PADI test description",
            "country": "USA",
            "founded_year": 1966,
            "certifications": [
                {
                    "name": "Open Water Diver",
                    "slug": "open-water-diver",
                    "category": "Recreational Track",
                    "status": "active",
                    "version_year": 2024,
                    "apparatus_type": "open_circuit",
                    "is_unit_specific": False,
                    "overhead_environment": "open_water",
                    "max_depth": "18m (60ft)",
                    "max_depth_meters": 18,
                    "deco_regime": "no_decompression",
                    "bottom_gas_type": "air",
                    "min_age": 15,
                    "min_logged_dives": 0,
                    "upstream_prerequisite_names": [],
                    "downstream_unlocked_names": ["Advanced Open Water Diver"],
                },
                {
                    "name": "Advanced Open Water Diver",
                    "slug": "advanced-open-water-diver",
                    "category": "Recreational Track",
                    "status": "active",
                    "version_year": 2024,
                    "apparatus_type": "open_circuit",
                    "is_unit_specific": False,
                    "overhead_environment": "open_water",
                    "max_depth": "30m (100ft)",
                    "max_depth_meters": 30,
                    "deco_regime": "no_decompression",
                    "bottom_gas_type": "air",
                    "min_age": 15,
                    "min_logged_dives": 5,
                    "upstream_prerequisite_names": ["Open Water Diver"],
                    "downstream_unlocked_names": ["Rescue Diver"],
                },
                {
                    "name": "Rescue Diver",
                    "slug": "rescue-diver",
                    "category": "Recreational Track",
                    "status": "active",
                    "version_year": 2024,
                    "apparatus_type": "open_circuit",
                    "is_unit_specific": False,
                    "overhead_environment": "open_water",
                    "max_depth": "30m (100ft)",
                    "max_depth_meters": 30,
                    "deco_regime": "no_decompression",
                    "bottom_gas_type": "air",
                    "min_age": 15,
                    "min_logged_dives": 20,
                    "upstream_prerequisite_names": ["Advanced Open Water Diver"],
                    "downstream_unlocked_names": [],
                },
            ],
        }
    ]

    temp_json = tmp_path / "test_curriculum.json"
    with open(temp_json, "w", encoding="utf-8") as f:
        json.dump(sample_data, f)

    # First run: should insert org and 3 certs with prerequisites
    stats = populate_certifications(db=db_session, curriculum_path=temp_json)
    assert stats["organizations_upserted"] == 1
    assert stats["certifications_upserted"] == 3
    assert stats["prerequisites_linked"] >= 2

    # Verify database state
    org = db_session.query(DivingOrganization).filter_by(acronym="PADI_TEST").first()
    assert org is not None

    aowd = (
        db_session.query(CertificationLevel)
        .filter_by(diving_organization_id=org.id, slug="advanced-open-water-diver")
        .first()
    )
    assert aowd is not None
    assert aowd.max_depth_meters == 30
    assert len(aowd.prerequisite_courses) == 1
    assert aowd.prerequisite_courses[0].slug == "open-water-diver"
    assert len(aowd.unlocked_courses) == 1
    assert aowd.unlocked_courses[0].slug == "rescue-diver"

    # Second run: test idempotency
    stats2 = populate_certifications(db=db_session, curriculum_path=temp_json)
    assert stats2["organizations_upserted"] == 1
    assert stats2["certifications_upserted"] == 3

    total_certs = (
        db_session.query(CertificationLevel)
        .filter_by(diving_organization_id=org.id)
        .count()
    )
    assert total_certs == 3

    total_prereqs = (
        db_session.query(CertificationPrerequisite)
        .join(
            CertificationLevel,
            CertificationPrerequisite.certification_id == CertificationLevel.id,
        )
        .filter(CertificationLevel.diving_organization_id == org.id)
        .count()
    )
    assert total_prereqs == 2


def test_populate_in_place_update_with_parentheticals(db_session, tmp_path):
    # Pre-seed an existing organization and certification record with legacy name
    org = DivingOrganization(
        name="SSI Test Org",
        acronym="SSI_TEST",
    )
    db_session.add(org)
    db_session.commit()

    legacy_cert = CertificationLevel(
        diving_organization_id=org.id,
        name="Open Water Diver",  # Legacy name without parenthetical (OWD)
        slug="open-water-diver",
        max_depth="18m",
        max_depth_meters=18,
    )
    db_session.add(legacy_cert)
    db_session.commit()
    original_id = legacy_cert.id

    # Curriculum JSON data has parenthetical acronyms and refers to clean names in prerequisites
    sample_data = [
        {
            "acronym": "SSI_TEST",
            "name": "SSI Test Org",
            "certifications": [
                {
                    "name": "Open Water Diver (OWD)",  # Updated title with acronym
                    "slug": "open-water-diver-owd",
                    "category": "Recreational Track",
                    "max_depth_meters": 18,
                    "upstream_prerequisite_names": [],
                    "downstream_unlocked_names": ["Advanced Adventurer"],
                },
                {
                    "name": "Advanced Adventurer",
                    "slug": "advanced-adventurer",
                    "category": "Recreational Track",
                    "max_depth_meters": 30,
                    "upstream_prerequisite_names": [
                        "Open Water Diver"
                    ],  # References clean name!
                    "downstream_unlocked_names": [],
                },
            ],
        }
    ]

    temp_json = tmp_path / "test_parentheticals.json"
    with open(temp_json, "w", encoding="utf-8") as f:
        json.dump(sample_data, f)

    stats = populate_certifications(db=db_session, curriculum_path=temp_json)
    assert stats["certifications_upserted"] == 2
    assert stats["prerequisites_linked"] == 1

    # Verify that the legacy cert was updated in-place (ID preserved, no duplicate created)
    reloaded_owd = db_session.query(CertificationLevel).get(original_id)
    assert reloaded_owd is not None
    assert reloaded_owd.name == "Open Water Diver (OWD)"
    assert reloaded_owd.category == "Recreational Track"

    # Verify total cert count for org is exactly 2 (no duplicate row was created)
    total = (
        db_session.query(CertificationLevel)
        .filter_by(diving_organization_id=org.id)
        .count()
    )
    assert total == 2

    # Verify prerequisite linked correctly between Advanced Adventurer and Open Water Diver (OWD)
    adv = (
        db_session.query(CertificationLevel)
        .filter_by(diving_organization_id=org.id, slug="advanced-adventurer")
        .first()
    )
    assert len(adv.prerequisite_courses) == 1
    assert adv.prerequisite_courses[0].id == original_id
