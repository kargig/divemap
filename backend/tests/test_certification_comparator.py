from fastapi.testclient import TestClient

from app.models import (
    CertificationComparisonCache,
    CertificationLevel,
    DivingOrganization,
)


def test_compare_spec_matrix_and_analysis(client: TestClient, db_session):
    # Setup test organizations and courses
    padi = DivingOrganization(name="PADI Compare Test", acronym="PADI_COMP")
    ssi = DivingOrganization(name="SSI Compare Test", acronym="SSI_COMP")
    gue = DivingOrganization(name="GUE Compare Test", acronym="GUE_COMP")
    db_session.add_all([padi, ssi, gue])
    db_session.commit()

    c1 = CertificationLevel(
        diving_organization_id=padi.id,
        name="Tec 50",
        slug="tec-50",
        category="Technical Track",
        max_depth="50m (165ft)",
        max_depth_meters=50,
        deco_regime="unlimited_decompression",
        bottom_gas_type="air",
        max_deco_stages=2,
        min_age=18,
        min_logged_dives=100,
    )
    c2 = CertificationLevel(
        diving_organization_id=ssi.id,
        name="Extended Range",
        slug="extended-range",
        category="Technical Track",
        max_depth="45m",
        max_depth_meters=45,
        deco_regime="limited_decompression",
        max_deco_time_minutes=25,
        bottom_gas_type="air",
        max_deco_stages=1,
        min_age=18,
        min_logged_dives=50,
    )
    c3 = CertificationLevel(
        diving_organization_id=gue.id,
        name="Technical Diver 1",
        slug="technical-diver-1",
        category="Technical Track",
        max_depth="51m",
        max_depth_meters=51,
        deco_regime="limited_decompression",
        max_deco_time_minutes=30,
        bottom_gas_type="normoxic_trimix",
        max_deco_stages=1,
        mandatory_rig="DIR-compliant Twinset",
        min_age=18,
        min_logged_dives=100,
    )
    db_session.add_all([c1, c2, c3])
    db_session.commit()

    # 1. Test Phase 1: Instant Spec Matrix by IDs
    res = client.get(f"/api/v1/certifications/compare?ids={c1.id},{c2.id},{c3.id}")
    assert res.status_code == 200
    data = res.json()
    assert len(data["headers"]) == 3
    assert data["headers"][0]["name"] == "Tec 50"
    assert data["headers"][1]["name"] == "Extended Range"
    assert data["headers"][2]["name"] == "Technical Diver 1"

    row_keys = {r["key"] for r in data["rows"]}
    assert "max_depth" in row_keys
    assert "deco_regime" in row_keys
    assert "bottom_gas" in row_keys
    assert "max_deco_stages" in row_keys
    assert "allowed_rigs" in row_keys

    # 2. Test Spec Matrix by Slugs
    res_slugs = client.get("/api/v1/certifications/compare?certs=tec-50,extended-range")
    assert res_slugs.status_code == 200
    data_slugs = res_slugs.json()
    assert len(data_slugs["headers"]) == 2

    # 3. Test Phase 2: Asynchronous AI Analysis
    res_analysis = client.get(
        f"/api/v1/certifications/compare/analysis?ids={c1.id},{c2.id},{c3.id}"
    )
    assert res_analysis.status_code == 200
    analysis_data = res_analysis.json()
    assert "cache_key" in analysis_data
    assert "Comparative Analysis" in analysis_data["analysis"]

    # Verify cached entry exists in DB
    cached = (
        db_session.query(CertificationComparisonCache)
        .filter_by(cache_key=analysis_data["cache_key"])
        .first()
    )
    assert cached is not None
    assert cached.agent_analysis == analysis_data["analysis"]

    # Call analysis again to ensure it returns from cache
    res_cached = client.get(
        f"/api/v1/certifications/compare/analysis?ids={c1.id},{c2.id},{c3.id}"
    )
    assert res_cached.status_code == 200
    assert res_cached.json()["analysis"] == analysis_data["analysis"]


def test_comparison_error_handling(client: TestClient, db_session):
    # Missing query params
    res = client.get("/api/v1/certifications/compare")
    assert res.status_code == 400

    # Less than 2 certifications
    res_one = client.get("/api/v1/certifications/compare?ids=1")
    assert res_one.status_code == 400
    assert "At least 2 certifications required" in res_one.json()["detail"]

    # More than 4 certifications
    res_five = client.get("/api/v1/certifications/compare?ids=1,2,3,4,5")
    assert res_five.status_code == 400
    assert "Maximum 4 certifications" in res_five.json()["detail"]

    # Invalid ID format
    res_bad_id = client.get("/api/v1/certifications/compare?ids=1,bad-id")
    assert res_bad_id.status_code == 400

    # Non-existent ID
    res_missing = client.get("/api/v1/certifications/compare?ids=99991,99992")
    assert res_missing.status_code == 404
