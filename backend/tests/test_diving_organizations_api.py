from fastapi.testclient import TestClient

from app.database import get_db
from app.main import app
from app.models import CertificationLevel, CertificationPrerequisite, DivingOrganization


def test_get_organization_by_slug(client: TestClient, db_session):
    org = DivingOrganization(
        name="Global Underwater Explorers API Test",
        acronym="GUE_API",
        website="https://gue.example.com",
    )
    db_session.add(org)
    db_session.commit()

    # Query by acronym / slug
    response = client.get("/api/v1/diving-organizations/gue_api")
    assert response.status_code == 200
    data = response.json()
    assert data["acronym"] == "GUE_API"
    assert data["name"] == "Global Underwater Explorers API Test"


def test_get_certification_detail_by_slug(client: TestClient, db_session):
    org = DivingOrganization(
        name="PADI API Test",
        acronym="PADI_API",
    )
    db_session.add(org)
    db_session.commit()

    owd = CertificationLevel(
        diving_organization_id=org.id,
        name="Open Water Diver",
        slug="open-water-diver",
        category="Recreational Track",
        max_depth="18m",
        max_depth_meters=18,
    )
    aowd = CertificationLevel(
        diving_organization_id=org.id,
        name="Advanced Open Water Diver",
        slug="advanced-open-water-diver",
        category="Recreational Track",
        max_depth="30m",
        max_depth_meters=30,
    )
    db_session.add_all([owd, aowd])
    db_session.commit()

    prereq = CertificationPrerequisite(
        certification_id=aowd.id,
        prerequisite_id=owd.id,
        is_mandatory=True,
    )
    db_session.add(prereq)
    db_session.commit()

    response = client.get(
        "/api/v1/diving-organizations/padi_api/certifications/advanced-open-water-diver"
    )
    assert response.status_code == 200
    data = response.json()
    assert data["slug"] == "advanced-open-water-diver"
    assert data["max_depth_meters"] == 30
    assert len(data["prerequisite_courses"]) == 1
    assert data["prerequisite_courses"][0]["slug"] == "open-water-diver"


def test_get_progression_tree(client: TestClient, db_session):
    org = DivingOrganization(
        name="TDI API Test",
        acronym="TDI_API",
    )
    db_session.add(org)
    db_session.commit()

    c1 = CertificationLevel(
        diving_organization_id=org.id,
        name="Intro to Tech",
        slug="intro-to-tech",
        category="Technical Track",
        max_depth_meters=40,
    )
    c2 = CertificationLevel(
        diving_organization_id=org.id,
        name="Advanced Nitrox",
        slug="advanced-nitrox",
        category="Technical Track",
        max_depth_meters=40,
    )
    db_session.add_all([c1, c2])
    db_session.commit()

    db_session.add(
        CertificationPrerequisite(certification_id=c2.id, prerequisite_id=c1.id)
    )
    db_session.commit()

    response = client.get("/api/v1/diving-organizations/tdi_api/progression-tree")
    assert response.status_code == 200
    data = response.json()
    assert "tracks" in data
    assert "nodes" in data
    assert "edges" in data
    assert len(data["nodes"]) >= 2
    assert len(data["edges"]) >= 1


def test_get_nearby_certifications(client: TestClient, db_session):
    org = DivingOrganization(
        name="SSI API Test",
        acronym="SSI_API",
    )
    db_session.add(org)
    db_session.commit()

    owd = CertificationLevel(
        diving_organization_id=org.id,
        name="Open Water Diver",
        slug="open-water-diver",
        category="Recreational Track",
    )
    aowd = CertificationLevel(
        diving_organization_id=org.id,
        name="Advanced Adventurer",
        slug="advanced-adventurer",
        category="Recreational Track",
    )
    rescue = CertificationLevel(
        diving_organization_id=org.id,
        name="Diver Stress and Rescue",
        slug="diver-stress-and-rescue",
        category="Recreational Track",
    )
    db_session.add_all([owd, aowd, rescue])
    db_session.commit()

    db_session.add(
        CertificationPrerequisite(certification_id=aowd.id, prerequisite_id=owd.id)
    )
    db_session.add(
        CertificationPrerequisite(certification_id=rescue.id, prerequisite_id=aowd.id)
    )
    db_session.commit()

    response = client.get(
        "/api/v1/diving-organizations/ssi_api/certifications/advanced-adventurer/nearby"
    )
    assert response.status_code == 200
    data = response.json()
    assert "current" in data
    assert data["current"]["slug"] == "advanced-adventurer"
    assert len(data["precursors"]) == 1
    assert data["precursors"][0]["slug"] == "open-water-diver"
    assert len(data["unlocked"]) == 1
    assert data["unlocked"][0]["slug"] == "diver-stress-and-rescue"


def test_get_organization_and_certification_404_handling(
    client: TestClient, db_session
):
    # Non-existent organization
    res_org = client.get("/api/v1/diving-organizations/non-existent-org-slug")
    assert res_org.status_code == 404
    assert res_org.json()["detail"] == "Diving organization not found"

    # Non-existent certification in valid organization
    org = DivingOrganization(name="404 Test Org", acronym="TEST_404")
    db_session.add(org)
    db_session.commit()

    res_cert = client.get(
        "/api/v1/diving-organizations/test_404/certifications/non-existent-cert-slug"
    )
    assert res_cert.status_code == 404
    assert res_cert.json()["detail"] == "Certification level not found"

    # Non-existent certification in nearby endpoint
    res_nearby = client.get(
        "/api/v1/diving-organizations/test_404/certifications/non-existent-cert-slug/nearby"
    )
    assert res_nearby.status_code == 404
    assert res_nearby.json()["detail"] == "Certification level not found"
