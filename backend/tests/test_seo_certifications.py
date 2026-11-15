from fastapi.testclient import TestClient

from app.models import CertificationLevel, DivingOrganization


def test_seo_prerender_organization_page(client: TestClient, db_session):
    org = DivingOrganization(
        name="PADI SEO Test",
        acronym="PADI_SEO",
        description="PADI is a global scuba diving agency.",
        website="https://padi.example.com",
    )
    db_session.add(org)
    db_session.commit()

    c1 = CertificationLevel(
        diving_organization_id=org.id,
        name="Open Water Diver",
        slug="open-water-diver",
        category="Recreational Track",
        max_depth="18m",
        max_depth_meters=18,
    )
    db_session.add(c1)
    db_session.commit()

    response = client.get("/api/v1/seo/html/resources/diving-organizations/padi_seo")
    assert response.status_code == 200
    html = response.text
    assert "PADI SEO Test" in html
    assert "Open Water Diver" in html
    assert "schema.org" in html
    assert "Organization" in html


def test_seo_prerender_certification_page(client: TestClient, db_session):
    org = DivingOrganization(
        name="GUE SEO Test",
        acronym="GUE_SEO",
    )
    db_session.add(org)
    db_session.commit()

    cert = CertificationLevel(
        diving_organization_id=org.id,
        name="Technical Diver 1",
        slug="technical-diver-1",
        category="Technical Track",
        max_depth="51m (170ft)",
        max_depth_meters=51,
        deco_regime="limited_decompression",
        bottom_gas_type="normoxic_trimix",
        gases="Trimix 21/35, Nitrox 50",
        prerequisites="GUE Fundamentals (Technical Pass)",
    )
    db_session.add(cert)
    db_session.commit()

    response = client.get(
        "/api/v1/seo/html/resources/diving-organizations/gue_seo/certifications/technical-diver-1"
    )
    assert response.status_code == 200
    html = response.text
    assert "Technical Diver 1" in html
    assert "51m (170ft)" in html
    assert "Trimix 21/35" in html
    assert "Course" in html
    assert "EducationalOccupationalCredential" in html


def test_seo_prerender_comparison_landing_page(client: TestClient):
    response = client.get("/api/v1/seo/html/resources/certifications/compare")
    assert response.status_code == 200
    html = response.text
    assert "Compare Scuba Diving Certifications" in html


def test_sitemap_includes_organizations_and_certifications(db_session):
    from generate_static_content import generate_content

    org = DivingOrganization(
        name="Sitemap Test Agency",
        acronym="STA_MAP",
    )
    db_session.add(org)
    db_session.commit()

    cert = CertificationLevel(
        diving_organization_id=org.id,
        name="Sitemap Test Diver",
        slug="sitemap-test-diver",
        status="active",
    )
    db_session.add(cert)
    db_session.commit()

    generated = generate_content(db_session)
    assert "sitemap.xml" in generated
    assert "sitemap-organizations.xml" in generated
    sitemap_index = generated["sitemap.xml"]
    assert "/sitemap-organizations.xml" in sitemap_index

    org_sitemap = generated["sitemap-organizations.xml"]
    assert "/resources/diving-organizations/sta_map" in org_sitemap
    assert (
        "/resources/diving-organizations/sta_map/certifications/sitemap-test-diver"
        in org_sitemap
    )
    assert "/resources/certifications/compare" in org_sitemap
    assert "/resources/certifications/compare?certs=" not in org_sitemap
