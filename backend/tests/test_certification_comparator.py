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

    # 2. Test Spec Matrix by Slugs (org-qualified to avoid cross-agency collisions)
    res_slugs = client.get(
        "/api/v1/certifications/compare?certs=padi_comp:tec-50,ssi_comp:extended-range"
    )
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


def test_comparison_slug_fallback_resolution(client: TestClient, db_session):
    padi = DivingOrganization(name="PADI Fallback Test", acronym="PADI_FB")
    db_session.add(padi)
    db_session.commit()

    c1 = CertificationLevel(
        diving_organization_id=padi.id,
        name="Mock Deep Spec (MDS)",
        slug="mock-deep-spec-mds",
        category="Technical Track",
        max_depth="42m",
        max_depth_meters=42,
    )
    c2 = CertificationLevel(
        diving_organization_id=padi.id,
        name="Mock Recreational Diver 1 (Open)",
        slug="mock-recreational-diver-1-open",
        category="Recreational Track",
        max_depth="21m",
        max_depth_meters=21,
    )
    db_session.add_all([c1, c2])
    db_session.commit()

    # Fallback 1: prefix slug (mock-deep-spec -> mock-deep-spec-mds)
    # Fallback 2: tokenized slug (mock-recreational-1 -> mock-recreational-diver-1-open)
    res = client.get(
        "/api/v1/certifications/compare?certs=mock-deep-spec,mock-recreational-1"
    )
    assert res.status_code == 200
    data = res.json()
    assert len(data["headers"]) == 2
    assert data["headers"][0]["slug"] == "mock-deep-spec-mds"
    assert data["headers"][1]["slug"] == "mock-recreational-diver-1-open"


def test_comparison_org_prefixed_slugs(client: TestClient, db_session):
    padi = DivingOrganization(name="PADI Org Prefix Test", acronym="PADI_PREFIX")
    ssi = DivingOrganization(name="SSI Org Prefix Test", acronym="SSI_PREFIX")
    db_session.add_all([padi, ssi])
    db_session.commit()

    c_padi = CertificationLevel(
        diving_organization_id=padi.id,
        name="Open Water Diver",
        slug="shared-owd-slug",
        category="Recreational Track",
        max_depth="18m",
        max_depth_meters=18,
    )
    c_ssi = CertificationLevel(
        diving_organization_id=ssi.id,
        name="Open Water Diver",
        slug="shared-owd-slug",
        category="Recreational Track",
        max_depth="18m",
        max_depth_meters=18,
    )
    db_session.add_all([c_padi, c_ssi])
    db_session.commit()

    # Query with org-prefixed slugs: padi_prefix:shared-owd-slug and ssi_prefix:shared-owd-slug
    res = client.get(
        "/api/v1/certifications/compare?certs=padi_prefix:shared-owd-slug,ssi_prefix:shared-owd-slug"
    )
    assert res.status_code == 200
    data = res.json()
    assert len(data["headers"]) == 2
    assert data["headers"][0]["organization_acronym"] == "PADI_PREFIX"
    assert data["headers"][1]["organization_acronym"] == "SSI_PREFIX"
    assert data["headers"][0]["id"] == c_padi.id
    assert data["headers"][1]["id"] == c_ssi.id


def test_get_certification_options(client: TestClient, db_session):
    gue = DivingOrganization(name="GUE Options Test", acronym="GUE_OPT")
    db_session.add(gue)
    db_session.commit()

    c = CertificationLevel(
        diving_organization_id=gue.id,
        name="Technical Diver 1",
        slug="technical-diver-1-opt",
        category="Technical Track",
        max_depth="51m",
        max_depth_meters=51,
        status="active",
        progression_order=400,
    )
    db_session.add(c)
    db_session.commit()

    res = client.get("/api/v1/certifications/options")
    assert res.status_code == 200
    items = res.json()
    assert isinstance(items, list)
    assert len(items) >= 1
    found = [i for i in items if i["slug"] == "technical-diver-1-opt"]
    assert len(found) == 1
    assert found[0]["organization_acronym"] == "GUE_OPT"
    assert found[0]["name"] == "Technical Diver 1"

    # Search filter
    res_search = client.get("/api/v1/certifications/options?q=Technical Diver 1")
    assert res_search.status_code == 200
    search_items = res_search.json()
    assert any(i["slug"] == "technical-diver-1-opt" for i in search_items)


def test_force_analysis_regeneration_admin_only(
    client: TestClient, db_session, auth_headers, admin_headers
):
    org_a = DivingOrganization(name="Force Org A", acronym="FORCE_A")
    org_b = DivingOrganization(name="Force Org B", acronym="FORCE_B")
    db_session.add_all([org_a, org_b])
    db_session.commit()
    db_session.add_all(
        [
            CertificationLevel(
                diving_organization_id=org_a.id,
                name="Force Course A",
                slug="force-course-a",
                status="active",
            ),
            CertificationLevel(
                diving_organization_id=org_b.id,
                name="Force Course B",
                slug="force-course-b",
                status="active",
            ),
        ]
    )
    db_session.commit()
    certs_q = "force-course-a,force-course-b"

    # Unauthenticated force should fail with 403
    res_unauth = client.get(
        f"/api/v1/certifications/compare/analysis?certs={certs_q}&force=true"
    )
    assert res_unauth.status_code == 403

    # Regular user force should fail with 403
    res_user = client.get(
        f"/api/v1/certifications/compare/analysis?certs={certs_q}&force=true",
        headers=auth_headers,
    )
    assert res_user.status_code == 403

    # Admin force should succeed with 200
    res_admin = client.get(
        f"/api/v1/certifications/compare/analysis?certs={certs_q}&force=true",
        headers=admin_headers,
    )
    assert res_admin.status_code == 200
    data = res_admin.json()
    assert "analysis" in data
    assert "Comparative Analysis" in data["analysis"]


def test_admin_export_curriculum_json(
    client: TestClient, db_session, admin_headers, auth_headers
):
    org = DivingOrganization(name="Export Test Agency", acronym="EXP_ORG")
    db_session.add(org)
    db_session.commit()

    cert = CertificationLevel(
        diving_organization_id=org.id,
        name="Export Test Diver",
        slug="export-test-diver",
        track="recreational",
        status="active",
        max_depth="18m (60ft)",
        max_depth_meters=18,
    )
    db_session.add(cert)
    db_session.commit()

    # Unauthenticated should fail
    res_unauth = client.get(f"/api/v1/diving-organizations/{org.acronym}/export")
    assert res_unauth.status_code in (401, 403)

    # Regular user should fail
    res_user = client.get(
        f"/api/v1/diving-organizations/{org.acronym}/export",
        headers=auth_headers,
    )
    assert res_user.status_code == 403

    # Admin should succeed and download JSON
    res_admin = client.get(
        f"/api/v1/diving-organizations/{org.acronym}/export",
        headers=admin_headers,
    )
    assert res_admin.status_code == 200
    data = res_admin.json()
    assert data["acronym"] == "EXP_ORG"
    assert len(data["certifications"]) == 1
    assert data["certifications"][0]["slug"] == "export-test-diver"
    assert data["certifications"][0]["track"] == "recreational"
    assert "attachment; filename=" in res_admin.headers.get("Content-Disposition", "")


def test_user_suggest_certification_edit(client: TestClient, db_session, auth_headers):
    org = DivingOrganization(name="Suggest Test Agency", acronym="SUGG_ORG")
    db_session.add(org)
    db_session.commit()

    cert = CertificationLevel(
        diving_organization_id=org.id,
        name="Suggest Test Diver",
        slug="suggest-test-diver",
        track="recreational",
        max_depth="18m",
    )
    db_session.add(cert)
    db_session.commit()

    # Suggest edit as authenticated user
    payload = {
        "proposed_changes": {"max_depth": "20m (65ft)", "max_depth_meters": 20},
        "reference_url": "https://example.com/standards.pdf",
        "notes": "Agency updated standards to 20m in 2024.",
    }
    res = client.post(
        f"/api/v1/diving-organizations/{org.acronym}/certifications/{cert.slug}/suggest-edit",
        json=payload,
        headers=auth_headers,
    )
    assert res.status_code == 200
    req_data = res.json()
    assert req_data["status"] == "pending"
    assert req_data["proposed_changes"]["max_depth"] == "20m (65ft)"

    # Duplicate pending suggestion from same user should be rejected
    res_dup = client.post(
        f"/api/v1/diving-organizations/{org.acronym}/certifications/{cert.slug}/suggest-edit",
        json=payload,
        headers=auth_headers,
    )
    assert res_dup.status_code == 409


def test_suggest_edit_rejects_mass_assignment_and_bad_urls(
    client: TestClient, db_session, auth_headers
):
    org = DivingOrganization(name="Secure Suggest Org", acronym="SEC_ORG")
    db_session.add(org)
    db_session.commit()
    cert = CertificationLevel(
        diving_organization_id=org.id,
        name="Secure Suggest Diver",
        slug="secure-suggest-diver",
        track="recreational",
    )
    db_session.add(cert)
    db_session.commit()

    bad_fields = client.post(
        f"/api/v1/diving-organizations/{org.acronym}/certifications/{cert.slug}/suggest-edit",
        json={
            "proposed_changes": {"diving_organization_id": 999, "slug": "hijacked"},
            "reference_url": "https://example.com/ok",
        },
        headers=auth_headers,
    )
    assert bad_fields.status_code == 422

    bad_url = client.post(
        f"/api/v1/diving-organizations/{org.acronym}/certifications/{cert.slug}/suggest-edit",
        json={
            "proposed_changes": {"max_depth": "21m"},
            "reference_url": "javascript:alert(1)",
        },
        headers=auth_headers,
    )
    assert bad_url.status_code == 422


def test_compare_rejects_ambiguous_bare_slug(client: TestClient, db_session):
    org_a = DivingOrganization(name="Ambiguous A", acronym="AMB_A")
    org_b = DivingOrganization(name="Ambiguous B", acronym="AMB_B")
    db_session.add_all([org_a, org_b])
    db_session.commit()

    shared = "shared-ambiguous-slug"
    db_session.add_all(
        [
            CertificationLevel(
                diving_organization_id=org_a.id,
                name="Shared Course A",
                slug=shared,
                status="active",
            ),
            CertificationLevel(
                diving_organization_id=org_b.id,
                name="Shared Course B",
                slug=shared,
                status="active",
            ),
            CertificationLevel(
                diving_organization_id=org_a.id,
                name="Unique Anchor",
                slug="unique-anchor-course",
                status="active",
            ),
        ]
    )
    db_session.commit()

    res = client.get(
        f"/api/v1/certifications/compare?certs={shared},unique-anchor-course"
    )
    assert res.status_code == 409

    res_ok = client.get(
        f"/api/v1/certifications/compare?certs=amb_a:{shared},unique-anchor-course"
    )
    assert res_ok.status_code == 200


def test_approve_edit_request_ignores_disallowed_fields(
    client: TestClient, db_session, test_user, admin_headers
):
    from app.models import CertificationEditRequest

    org = DivingOrganization(name="Approve Guard Org", acronym="APR_ORG")
    other = DivingOrganization(name="Other Org", acronym="OTH_ORG")
    db_session.add_all([org, other])
    db_session.commit()

    cert = CertificationLevel(
        diving_organization_id=org.id,
        name="Approve Guard Diver",
        slug="approve-guard-diver",
        max_depth="18m",
        seed_slug="approve-guard-diver",
    )
    db_session.add(cert)
    db_session.commit()

    # Bypass schema by inserting a poisoned pending request directly
    poisoned = CertificationEditRequest(
        certification_id=cert.id,
        user_id=test_user.id,
        proposed_changes={
            "max_depth": "22m",
            "diving_organization_id": other.id,
            "slug": "hijacked-slug",
        },
        status="pending",
    )
    db_session.add(poisoned)
    db_session.commit()

    res = client.post(
        f"/api/v1/admin/certifications/edit-requests/{poisoned.id}/approve",
        headers=admin_headers,
    )
    assert res.status_code == 200
    db_session.refresh(cert)
    assert cert.max_depth == "22m"
    assert cert.diving_organization_id == org.id
    assert cert.slug == "approve-guard-diver"
    assert cert.has_custom_edits is True
