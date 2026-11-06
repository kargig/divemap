from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.models import (
    CertificationLevel,
    CertificationPrerequisite,
    DiveSite,
    DivingOrganization,
    User,
    UserCertification,
)
from app.schemas.chat import ChatRequest
from app.services.chat.chat_service import ChatService
from app.services.chat.executors.certifications import (
    execute_certification_progression,
    execute_compare_certifications,
    execute_find_certifications_for_dive,
)
from app.services.chat.tools import (
    CHAT_TOOLS,
    CompareCertificationsTool,
    FindCertificationsForDiveTool,
    GetCertificationProgressionTool,
)


def test_certification_tool_schemas_exported():
    tool_names = [t["function"]["name"] for t in CHAT_TOOLS]
    assert "get_certification_progression" in tool_names
    assert "find_certifications_for_dive" in tool_names
    assert "compare_certifications" in tool_names
    # Old flat tool should be replaced
    assert "get_certification_path" not in tool_names


def test_find_certifications_for_dive_tool_validation():
    tool = FindCertificationsForDiveTool(
        target_depth_meters=45,
        requires_decompression=True,
        planned_deco_minutes=15,
        gas_type="nitrox",
    )
    assert tool.target_depth_meters == 45.0
    assert tool.requires_decompression is True
    assert tool.planned_deco_minutes == 15
    assert tool.apparatus_type == "open_circuit"


def test_get_certification_progression_tool_validation():
    tool = GetCertificationProgressionTool(
        current_course_name="Open Water Diver",
        target_course_name="Tec 45",
        organization="PADI",
        include_cross_agency=True,
    )
    assert tool.current_course_name == "Open Water Diver"
    assert tool.target_course_name == "Tec 45"
    assert tool.organization == "PADI"
    assert tool.include_cross_agency is True


def test_compare_certifications_tool_validation():
    tool = CompareCertificationsTool(
        courses_to_compare=["PADI Tec 40", "SSI Extended Range Nitrox"]
    )
    assert len(tool.courses_to_compare) == 2


@pytest.fixture
def cert_setup(db_session):
    padi = db_session.query(DivingOrganization).filter_by(acronym="PADI_TEST").first()
    if not padi:
        padi = DivingOrganization(
            name="PADI Test Org",
            acronym="PADI_TEST",
        )
        db_session.add(padi)

    ssi = db_session.query(DivingOrganization).filter_by(acronym="SSI_TEST").first()
    if not ssi:
        ssi = DivingOrganization(
            name="SSI Test Org",
            acronym="SSI_TEST",
        )
        db_session.add(ssi)
    db_session.commit()

    owd = CertificationLevel(
        diving_organization_id=padi.id,
        name="Open Water Diver",
        slug="open-water-diver",
        category="Recreational",
        status="active",
        progression_order=1,
        max_depth_meters=18,
        equivalency_tier="autonomous_diver",
    )
    aowd = CertificationLevel(
        diving_organization_id=padi.id,
        name="Advanced Open Water Diver",
        slug="advanced-open-water-diver",
        category="Recreational",
        status="active",
        progression_order=2,
        max_depth_meters=30,
        equivalency_tier="advanced_adventurer",
    )
    nitrox = CertificationLevel(
        diving_organization_id=padi.id,
        name="Enriched Air Nitrox",
        slug="enriched-air-nitrox",
        category="Specialty",
        status="active",
        progression_order=2,
        max_depth_meters=30,
        equivalency_tier="nitrox",
    )
    deep = CertificationLevel(
        diving_organization_id=padi.id,
        name="Deep Diver",
        slug="deep-diver",
        category="Specialty",
        status="active",
        progression_order=3,
        max_depth_meters=40,
        equivalency_tier="deep_diver",
    )
    tec40 = CertificationLevel(
        diving_organization_id=padi.id,
        name="Tec 40",
        slug="tec-40",
        category="Technical",
        status="active",
        progression_order=4,
        max_depth_meters=40,
        deco_regime="limited_decompression",
        max_deco_time_minutes=10,
    )
    tec45 = CertificationLevel(
        diving_organization_id=padi.id,
        name="Tec 45",
        slug="tec-45",
        category="Technical",
        status="active",
        progression_order=5,
        max_depth_meters=45,
        deco_regime="unlimited_decompression",
    )
    # SSI equivalent
    ssi_adv = CertificationLevel(
        diving_organization_id=ssi.id,
        name="Advanced Adventurer",
        slug="advanced-adventurer",
        category="Recreational",
        status="active",
        progression_order=2,
        max_depth_meters=30,
        equivalency_tier="advanced_adventurer",
    )

    db_session.add_all([owd, aowd, nitrox, deep, tec40, tec45, ssi_adv])
    db_session.commit()

    # Prerequisites
    # AOWD requires OWD
    # Nitrox requires OWD
    # Deep requires AOWD
    # Tec 40 requires AOWD, Nitrox, Deep
    # Tec 45 requires Tec 40
    prereqs = [
        CertificationPrerequisite(certification_id=aowd.id, prerequisite_id=owd.id),
        CertificationPrerequisite(certification_id=nitrox.id, prerequisite_id=owd.id),
        CertificationPrerequisite(certification_id=deep.id, prerequisite_id=aowd.id),
        CertificationPrerequisite(certification_id=tec40.id, prerequisite_id=aowd.id),
        CertificationPrerequisite(certification_id=tec40.id, prerequisite_id=nitrox.id),
        CertificationPrerequisite(certification_id=tec40.id, prerequisite_id=deep.id),
        CertificationPrerequisite(certification_id=tec45.id, prerequisite_id=tec40.id),
    ]
    db_session.add_all(prereqs)
    db_session.commit()

    return {
        "padi": padi,
        "ssi": ssi,
        "owd": owd,
        "aowd": aowd,
        "nitrox": nitrox,
        "deep": deep,
        "tec40": tec40,
        "tec45": tec45,
        "ssi_adv": ssi_adv,
    }


def test_progression_with_named_course(db_session, cert_setup):
    res = execute_certification_progression(
        db=db_session,
        current_course_name="Open Water Diver",
        organization="PADI_TEST",
        include_cross_agency=True,
    )
    assert len(res) == 1
    item = res[0]
    assert item["entity_type"] == "certification_progression"
    assert item["current_certification"]["name"] == "Open Water Diver"

    unlocked_names = [c["name"] for c in item["immediate_next_steps"]]
    assert "Advanced Open Water Diver" in unlocked_names
    assert "Enriched Air Nitrox" in unlocked_names

    # Check canonical links
    aowd_step = next(
        c
        for c in item["immediate_next_steps"]
        if c["name"] == "Advanced Open Water Diver"
    )
    assert aowd_step["route_path"].startswith("/resources/diving-organizations/")
    assert "cross_agency_alternatives" in aowd_step
    assert any(
        a["name"] == "Advanced Adventurer"
        for a in aowd_step["cross_agency_alternatives"]
    )


def test_progression_with_logged_in_user(db_session, cert_setup):
    user = User(
        username="diver_progression_test",
        email="diver_progression@test.com",
        password_hash="test_hashed_secret",
    )
    db_session.add(user)
    db_session.commit()

    user_cert = UserCertification(
        user_id=user.id,
        diving_organization_id=cert_setup["padi"].id,
        certification_level_id=cert_setup["owd"].id,
        certification_level="Open Water Diver",
        is_active=True,
    )
    db_session.add(user_cert)
    db_session.commit()

    res = execute_certification_progression(
        db=db_session,
        current_user=user,
        include_cross_agency=False,
    )
    assert len(res) == 1
    item = res[0]
    held_names = [c["name"] for c in item["held_certifications"]]
    assert "Open Water Diver" in held_names

    unlocked_names = [c["name"] for c in item["immediate_next_steps"]]
    assert "Advanced Open Water Diver" in unlocked_names


def test_roadmap_dependency_closure(db_session, cert_setup):
    res = execute_certification_progression(
        db=db_session,
        current_course_name="Open Water Diver",
        target_course_name="Tec 45",
        organization="PADI_TEST",
    )
    assert len(res) == 1
    item = res[0]
    roadmap = item["roadmap"]
    assert roadmap is not None
    assert roadmap["target_course"]["name"] == "Tec 45"

    roadmap_names = [s["name"] for s in roadmap["steps"]]
    # Must contain parallel mandatory prerequisites
    assert "Advanced Open Water Diver" in roadmap_names
    assert "Enriched Air Nitrox" in roadmap_names
    assert "Deep Diver" in roadmap_names
    assert "Tec 40" in roadmap_names
    assert "Tec 45" in roadmap_names

    # Immediate priority must be the immediate unfulfilled prerequisite(s)
    immediate_priority = [s["name"] for s in roadmap["immediate_priority_steps"]]
    assert "Advanced Open Water Diver" in immediate_priority
    assert "Enriched Air Nitrox" in immediate_priority


def test_progression_cross_agency_filtering(db_session, cert_setup):
    res_with_cross = execute_certification_progression(
        db=db_session,
        current_course_name="Open Water Diver",
        organization="PADI_TEST",
        include_cross_agency=True,
    )
    aowd = next(
        c
        for c in res_with_cross[0]["immediate_next_steps"]
        if c["name"] == "Advanced Open Water Diver"
    )
    assert len(aowd["cross_agency_alternatives"]) > 0

    res_no_cross = execute_certification_progression(
        db=db_session,
        current_course_name="Open Water Diver",
        organization="PADI_TEST",
        include_cross_agency=False,
    )
    aowd_no_cross = next(
        c
        for c in res_no_cross[0]["immediate_next_steps"]
        if c["name"] == "Advanced Open Water Diver"
    )
    assert len(aowd_no_cross.get("cross_agency_alternatives", [])) == 0


def test_progression_anonymous_no_input(db_session):
    res = execute_certification_progression(
        db=db_session,
        current_user=None,
        current_course_name=None,
    )
    assert len(res) == 1
    assert res[0]["entity_type"] == "clarification_prompt"
    assert "certification" in res[0]["message"].lower()


def test_find_certifications_recreational_depth(db_session, cert_setup):
    res = execute_find_certifications_for_dive(
        db=db_session,
        target_depth_meters=18,
        organization="PADI_TEST",
    )
    assert len(res) == 1
    item = res[0]
    assert item["entity_type"] == "dive_certification_match"
    matched_names = [c["name"] for c in item["qualifying_certifications"]]
    assert "Open Water Diver" in matched_names
    assert "Advanced Open Water Diver" in matched_names
    # Nearest match should be first (OWD max 18m)
    assert matched_names[0] == "Open Water Diver"


def test_find_certifications_deco_and_trimix(db_session, cert_setup):
    # Add a trimix course
    trimix_cert = CertificationLevel(
        diving_organization_id=cert_setup["padi"].id,
        name="Tec 50 Trimix",
        slug="tec-50-trimix",
        category="Technical",
        status="active",
        progression_order=6,
        max_depth_meters=50,
        deco_regime="unlimited_decompression",
        bottom_gas_type="normoxic_trimix",
        gases="Trimix",
    )
    db_session.add(trimix_cert)
    db_session.commit()

    res = execute_find_certifications_for_dive(
        db=db_session,
        target_depth_meters=45,
        requires_decompression=True,
        planned_deco_minutes=20,
        gas_type="trimix",
        organization="PADI_TEST",
    )
    assert len(res) == 1
    item = res[0]
    matched_names = [c["name"] for c in item["qualifying_certifications"]]
    assert "Tec 50 Trimix" in matched_names
    # Tec 45 has unlimited deco but is air/nitrox only, so it shouldn't match gas_type="trimix"
    assert "Tec 45" not in matched_names
    # Recreational courses must be excluded
    assert "Open Water Diver" not in matched_names
    assert "Advanced Open Water Diver" not in matched_names


def test_unlimited_decompression_matching(db_session, cert_setup):
    # Tec 45 has deco_regime == 'unlimited_decompression' and max_deco_time_minutes is None
    res = execute_find_certifications_for_dive(
        db=db_session,
        target_depth_meters=45,
        requires_decompression=True,
        planned_deco_minutes=45,
        organization="PADI_TEST",
    )
    assert len(res) == 1
    matched_names = [c["name"] for c in res[0]["qualifying_certifications"]]
    assert "Tec 45" in matched_names
    # Tec 40 only allows 10 min deco, so it must not match 45 min deco
    assert "Tec 40" not in matched_names


def test_modular_path_warning(db_session, cert_setup):
    # Add a wreck specialty course
    wreck_cert = CertificationLevel(
        diving_organization_id=cert_setup["padi"].id,
        name="Wreck Diver",
        slug="wreck-diver",
        category="Specialty",
        status="active",
        max_depth_meters=30,
        overhead_environment="wreck_penetration",
    )
    db_session.add(wreck_cert)
    db_session.commit()

    res = execute_find_certifications_for_dive(
        db=db_session,
        target_depth_meters=35,
        gas_type="nitrox",
        overhead_environment="wreck_penetration",
        organization="PADI_TEST",
    )
    assert len(res) == 1
    item = res[0]
    assert "modular_alternatives_note" in item
    assert item["modular_alternatives_note"] is not None
    assert "modular" in item["modular_alternatives_note"].lower()


def test_compare_certifications_valid_courses(db_session, cert_setup):
    res = execute_compare_certifications(
        db=db_session,
        courses_to_compare=["Tec 40", "Advanced Adventurer"],
    )
    assert len(res) == 1
    item = res[0]
    assert item["entity_type"] == "certification_comparison"
    assert "comparison_matrix" in item
    matrix = item["comparison_matrix"]
    assert "headers" in matrix
    assert "rows" in matrix
    assert len(matrix["headers"]) == 2
    assert "route_path" in item
    assert "/resources/certifications/compare?certs=" in item["route_path"]


def test_compare_certifications_not_found(db_session, cert_setup):
    res = execute_compare_certifications(
        db=db_session,
        courses_to_compare=["NonExistent 123", "FakeCourse 456"],
    )
    assert len(res) == 1
    item = res[0]
    assert item["entity_type"] == "clarification_prompt"
    assert "could not find" in item["message"].lower()


@pytest.mark.asyncio
@patch(
    "app.services.chat.chat_service.openai_service.get_chat_completion",
    new_callable=AsyncMock,
)
async def test_chat_service_dispatches_progression(
    mock_openai, db_session, cert_setup, test_user
):
    service = ChatService(db_session)
    tool_call = SimpleNamespace(
        id="call_progression",
        function=SimpleNamespace(
            name="get_certification_progression",
            arguments='{"current_course_name": "Open Water Diver", "organization": "PADI_TEST"}',
        ),
    )
    mock_openai.side_effect = [
        ([tool_call], {"prompt_tokens": 10, "completion_tokens": 5}),
        (
            "Next step is Advanced Open Water Diver",
            {"prompt_tokens": 20, "completion_tokens": 10},
        ),
    ]
    request = ChatRequest(message="What should I take after Open Water?", history=[])
    response = await service.process_message(request, current_user=test_user)
    assert response.response == "Next step is Advanced Open Water Diver"
    assert len(response.intermediate_steps) == 1
    assert response.intermediate_steps[0].tool_name == "get_certification_progression"
    assert len(response.sources) > 0
    assert response.sources[0]["entity_type"] == "certification_progression"


@pytest.mark.asyncio
@patch(
    "app.services.chat.chat_service.openai_service.get_chat_completion",
    new_callable=AsyncMock,
)
async def test_chat_service_dispatches_find_for_dive(
    mock_openai, db_session, cert_setup, test_user
):
    service = ChatService(db_session)
    tool_call = SimpleNamespace(
        id="call_dive_match",
        function=SimpleNamespace(
            name="find_certifications_for_dive",
            arguments='{"target_depth_meters": 18, "organization": "PADI_TEST"}',
        ),
    )
    mock_openai.side_effect = [
        ([tool_call], {"prompt_tokens": 10, "completion_tokens": 5}),
        (
            "Open Water Diver qualifies you for 18m.",
            {"prompt_tokens": 20, "completion_tokens": 10},
        ),
    ]
    request = ChatRequest(message="What cert do I need for 18 meters?", history=[])
    response = await service.process_message(request, current_user=test_user)
    assert response.response == "Open Water Diver qualifies you for 18m."
    assert response.intermediate_steps[0].tool_name == "find_certifications_for_dive"
    assert len(response.sources) > 0
    assert response.sources[0]["entity_type"] == "dive_certification_match"


@pytest.mark.asyncio
@patch(
    "app.services.chat.chat_service.openai_service.get_chat_completion",
    new_callable=AsyncMock,
)
async def test_chat_service_dispatches_compare(
    mock_openai, db_session, cert_setup, test_user
):
    service = ChatService(db_session)
    tool_call = SimpleNamespace(
        id="call_compare",
        function=SimpleNamespace(
            name="compare_certifications",
            arguments='{"courses_to_compare": ["Tec 40", "Advanced Adventurer"]}',
        ),
    )
    mock_openai.side_effect = [
        ([tool_call], {"prompt_tokens": 10, "completion_tokens": 5}),
        (
            "Comparison of Tec 40 and Advanced Adventurer",
            {"prompt_tokens": 20, "completion_tokens": 10},
        ),
    ]
    request = ChatRequest(message="Compare Tec 40 vs Advanced Adventurer", history=[])
    response = await service.process_message(request, current_user=test_user)
    assert response.response == "Comparison of Tec 40 and Advanced Adventurer"
    assert response.intermediate_steps[0].tool_name == "compare_certifications"
    assert len(response.sources) > 0
    assert response.sources[0]["entity_type"] == "certification_comparison"


def test_unlocked_steps_verifies_all_mandatory_prerequisites(db_session, cert_setup):
    # User holds ONLY Nitrox. Tec 40 requires AOWD, Nitrox, and Deep.
    # Therefore, Tec 40 must NOT be in immediate_next_steps!
    res = execute_certification_progression(
        db=db_session,
        current_course_name="Enriched Air Nitrox",
        organization="PADI_TEST",
    )
    assert len(res) == 1
    unlocked_names = [c["name"] for c in res[0]["immediate_next_steps"]]
    assert "Tec 40" not in unlocked_names


def test_progression_with_multiple_held_certifications(db_session, cert_setup):
    user = User(
        username="multi_cert_user",
        email="multi_cert@test.com",
        password_hash="test_secret",
    )
    db_session.add(user)
    db_session.commit()

    # User holds AOWD, Nitrox, and Deep
    for cert_key in ["aowd", "nitrox", "deep"]:
        db_session.add(
            UserCertification(
                user_id=user.id,
                diving_organization_id=cert_setup["padi"].id,
                certification_level_id=cert_setup[cert_key].id,
                certification_level=cert_setup[cert_key].name,
                is_active=True,
            )
        )
    db_session.commit()

    res = execute_certification_progression(
        db=db_session,
        current_user=user,
        organization="PADI_TEST",
    )
    assert len(res) == 1
    held = [c["name"] for c in res[0]["held_certifications"]]
    assert "Advanced Open Water Diver" in held
    assert "Enriched Air Nitrox" in held
    assert "Deep Diver" in held

    unlocked = [c["name"] for c in res[0]["immediate_next_steps"]]
    # Tec 40 requires all 3, which the user holds, so Tec 40 should be unlocked!
    assert "Tec 40" in unlocked
    # Held courses should not be suggested as next steps
    assert "Advanced Open Water Diver" not in unlocked
    assert "Enriched Air Nitrox" not in unlocked
    assert "Deep Diver" not in unlocked


def test_resolve_certification_acronym_and_active_only(db_session, cert_setup):
    from app.services.chat.executors.certifications import resolve_certification

    # Test common shorthand
    owd = resolve_certification(db_session, "OWD", org_filter="PADI_TEST")
    assert owd is not None
    assert owd.name == "Open Water Diver"

    aow = resolve_certification(db_session, "AOW", org_filter="PADI_TEST")
    assert aow is not None
    assert aow.name == "Advanced Open Water Diver"

    # Add draft/inactive cert with same name
    inactive_cert = CertificationLevel(
        diving_organization_id=cert_setup["padi"].id,
        name="Draft Specialty",
        slug="draft-specialty",
        status="draft",
        max_depth_meters=20,
    )
    db_session.add(inactive_cert)
    db_session.commit()

    resolved = resolve_certification(
        db_session, "Draft Specialty", org_filter="PADI_TEST"
    )
    assert resolved is None  # Must ignore inactive/draft certs


def test_find_certifications_for_specific_dive_site(db_session, cert_setup):
    site = DiveSite(
        name="Zenobia Wreck Site",
        max_depth=42.0,
        status="approved",
        location="POINT(33.6 34.9)",
    )
    db_session.add(site)
    db_session.commit()

    res = execute_find_certifications_for_dive(
        db=db_session,
        dive_site_name="Zenobia Wreck",
        organization="PADI_TEST",
    )
    assert len(res) == 1
    item = res[0]
    assert item["entity_type"] == "dive_certification_match"
    assert item["dive_site"]["name"] == "Zenobia Wreck Site"
    assert item["target_depth_meters"] == 42.0
    assert "minimum_qualifying_certification" in item
    assert item["minimum_qualifying_certification"] is not None
    assert item["minimum_qualifying_certification"]["name"] == "Tec 45"


def test_dive_site_user_gap_analysis(db_session, cert_setup):
    site = DiveSite(
        name="Britannic Deep Wreck",
        max_depth=45.0,
        status="approved",
        location="POINT(24.3 37.6)",
    )
    db_session.add(site)

    user = User(
        username="diver_gap_test",
        email="diver_gap@test.com",
        password_hash="test_secret",
    )
    db_session.add(user)
    db_session.commit()

    # User holds only Open Water Diver (max 18m)
    db_session.add(
        UserCertification(
            user_id=user.id,
            diving_organization_id=cert_setup["padi"].id,
            certification_level_id=cert_setup["owd"].id,
            certification_level="Open Water Diver",
            is_active=True,
        )
    )
    db_session.commit()

    # Query with user profile
    res = execute_find_certifications_for_dive(
        db=db_session,
        dive_site_name="Britannic Deep Wreck",
        current_user=user,
        organization="PADI_TEST",
    )
    assert len(res) == 1
    item = res[0]
    user_status = item["user_qualification_status"]
    assert user_status["is_qualified"] is False
    assert user_status["immediate_next_step"] is not None
    assert user_status["immediate_next_step"]["name"] == "Advanced Open Water Diver"
    assert user_status["roadmap_to_qualify"] is not None

    # Now upgrade user to Tec 45
    db_session.add(
        UserCertification(
            user_id=user.id,
            diving_organization_id=cert_setup["padi"].id,
            certification_level_id=cert_setup["tec45"].id,
            certification_level="Tec 45",
            is_active=True,
        )
    )
    db_session.commit()

    res_qualified = execute_find_certifications_for_dive(
        db=db_session,
        dive_site_name="Britannic Deep Wreck",
        current_user=user,
        organization="PADI_TEST",
    )
    assert res_qualified[0]["user_qualification_status"]["is_qualified"] is True


def test_non_wreck_site_prioritizes_core_aowd_over_specialties(db_session, cert_setup):
    # Add a Wreck Diver specialty course (max 30m)
    wreck_course = CertificationLevel(
        diving_organization_id=cert_setup["padi"].id,
        name="Wreck Diver",
        slug="wreck-diver-specialty",
        category="Specialties",
        status="active",
        progression_order=2,
        max_depth_meters=30,
        overhead_environment="open_water",
    )
    db_session.add(wreck_course)

    # Non-wreck reef site
    reef_site = DiveSite(
        name="Arkadiko Reef Wall",
        max_depth=30.0,
        status="approved",
        location="POINT(22.8 37.3)",
    )
    db_session.add(reef_site)
    db_session.commit()

    res = execute_find_certifications_for_dive(
        db=db_session,
        dive_site_name="Arkadiko Reef Wall",
        organization="PADI_TEST",
    )
    assert len(res) == 1
    item = res[0]
    min_cert = item["minimum_qualifying_certification"]
    assert min_cert is not None
    # Must be core Advanced Open Water Diver, NOT Wreck Diver!
    assert min_cert["name"] == "Advanced Open Water Diver"

    qualifying_names = [c["name"] for c in item["qualifying_certifications"]]
    assert "Wreck Diver" not in qualifying_names


def test_transitive_prerequisites_satisfied_for_advanced_diver(db_session, cert_setup):
    user = User(
        username="advanced_tec_user",
        email="advanced_tec@test.com",
        password_hash="test_secret",
    )
    db_session.add(user)
    db_session.commit()

    # User explicitly logged only Tec 40 in their profile
    db_session.add(
        UserCertification(
            user_id=user.id,
            diving_organization_id=cert_setup["padi"].id,
            certification_level_id=cert_setup["tec40"].id,
            certification_level="Tec 40",
            is_active=True,
        )
    )
    db_session.commit()

    res = execute_certification_progression(
        db=db_session,
        current_user=user,
        target_course_name="Tec 45",
        organization="PADI_TEST",
    )
    assert len(res) == 1
    roadmap = res[0]["roadmap"]
    assert roadmap is not None
    # Immediate priority must be Tec 45 (since Tec 40 satisfies all previous prerequisites!)
    # It must NOT suggest Open Water Diver or AOWD!
    prio_names = [s["name"] for s in roadmap["immediate_priority_steps"]]
    assert "Tec 45" in prio_names
    assert "Open Water Diver" not in prio_names
    assert "Advanced Open Water Diver" not in prio_names


def test_technical_diver_satisfies_technical_foundations_and_suggests_cavern(
    db_session, cert_setup
):
    # Setup XR Foundations (technical_foundation tier)
    xr_foundations = CertificationLevel(
        diving_organization_id=cert_setup["ssi"].id,
        name="XR Foundations",
        slug="xr-foundations",
        category="Technical",
        status="active",
        progression_order=10,
        max_depth_meters=12,
        equivalency_tier="technical_foundation",
    )
    # Setup Cavern Diving (prereq: OWD)
    ssi_cavern = CertificationLevel(
        diving_organization_id=cert_setup["ssi"].id,
        name="Cavern Diving",
        slug="ssi-cavern-diving",
        category="Overhead / Cave",
        status="active",
        progression_order=20,
        max_depth_meters=40,
        overhead_environment="cavern",
        equivalency_tier="cavern",
    )
    # Setup Cave Diving (prereq: Cavern Diving + XR Foundations)
    ssi_cave = CertificationLevel(
        diving_organization_id=cert_setup["ssi"].id,
        name="Cave Diving",
        slug="ssi-cave-diving",
        category="Overhead / Cave",
        status="active",
        progression_order=30,
        max_depth_meters=40,
        overhead_environment="cave",
        equivalency_tier="intro_cave",
    )
    # Setup Full Cave Diving (prereq: Cave Diving)
    ssi_full_cave = CertificationLevel(
        diving_organization_id=cert_setup["ssi"].id,
        name="Full Cave Diving",
        slug="ssi-full-cave-diving",
        category="Overhead / Cave",
        status="active",
        progression_order=40,
        max_depth_meters=40,
        overhead_environment="cave",
        deco_regime="unlimited_decompression",
        equivalency_tier="full_cave",
    )
    # Setup Extended Range (XR) for SSI (held by user)
    ssi_xr = CertificationLevel(
        diving_organization_id=cert_setup["ssi"].id,
        name="Extended Range (XR)",
        slug="ssi-extended-range-xr",
        category="Technical",
        status="active",
        progression_order=50,
        max_depth_meters=45,
        deco_regime="unlimited_decompression",
        equivalency_tier="extended_range_deco",
    )

    db_session.add_all([xr_foundations, ssi_cavern, ssi_cave, ssi_full_cave, ssi_xr])
    db_session.commit()

    # Link prerequisites:
    # Cavern requires OWD
    # Cave requires Cavern + XR Foundations
    # Full Cave requires Cave
    db_session.add_all(
        [
            CertificationPrerequisite(
                certification_id=ssi_cavern.id, prerequisite_id=cert_setup["owd"].id
            ),
            CertificationPrerequisite(
                certification_id=ssi_cave.id, prerequisite_id=ssi_cavern.id
            ),
            CertificationPrerequisite(
                certification_id=ssi_cave.id, prerequisite_id=xr_foundations.id
            ),
            CertificationPrerequisite(
                certification_id=ssi_full_cave.id, prerequisite_id=ssi_cave.id
            ),
        ]
    )
    db_session.commit()

    user = User(
        username="xr_cave_diver",
        email="xr_cave@test.com",
        password_hash="test_secret",
    )
    db_session.add(user)
    db_session.commit()

    # User holds Extended Range (XR)
    db_session.add(
        UserCertification(
            user_id=user.id,
            diving_organization_id=cert_setup["ssi"].id,
            certification_level_id=ssi_xr.id,
            certification_level="Extended Range (XR)",
            is_active=True,
        )
    )
    db_session.commit()

    res = execute_certification_progression(
        db=db_session,
        current_user=user,
        target_course_name="Full Cave Diving",
        organization="SSI_TEST",
    )
    assert len(res) == 1
    roadmap = res[0]["roadmap"]
    assert roadmap is not None

    immediate_prio = [s["name"] for s in roadmap["immediate_priority_steps"]]
    # XR Foundations is an entry workshop already surpassed by an Extended Range diver!
    # Therefore, Cavern Diving must be the immediate priority step!
    assert "Cavern Diving" in immediate_prio
    assert "XR Foundations" not in immediate_prio
