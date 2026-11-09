from datetime import date

import pytest

from app.models import (
    DifficultyLevel,
    Dive,
    DiveRoute,
    DiveSite,
    DivingCenter,
    DivingOrganization,
    MediaType,
    SiteMedia,
    User,
)


@pytest.fixture
def sample_data(db_session):
    # Retrieve difficulty level created by conftest.py
    diff = db_session.query(DifficultyLevel).filter_by(code="OPEN_WATER").first()
    if not diff:
        diff = DifficultyLevel(
            id=1, code="OPEN_WATER", label="Open Water", order_index=1
        )
        db_session.add(diff)
        db_session.commit()

    # Create test user for ownership/constraint checks
    user = User(
        id=999, username="seotester", email="seo@test.com", password_hash="dummy_hash"
    )
    db_session.add(user)
    db_session.commit()

    # Create a test Dive Site
    site = DiveSite(
        id=123,
        name="SEO Test Site",
        country="Greece",
        region="Cyclades",
        description="A wonderful pre-rendered test dive site.",
        max_depth=25,
        latitude=37.0,
        longitude=25.0,
        status="approved",
        difficulty_id=diff.id,
        created_by=user.id,
    )
    db_session.add(site)

    # Create a nearby test Dive Site
    nearby_site = DiveSite(
        id=124,
        name="Nearby Test Reef",
        country="Greece",
        region="Cyclades",
        latitude=37.02,
        longitude=25.02,
        status="approved",
        difficulty_id=diff.id,
    )
    db_session.add(nearby_site)

    # Create a test Diving Center
    center = DivingCenter(
        id=456,
        name="SEO Test Center",
        country="Greece",
        region="Cyclades",
        city="Naxos",
        description="A professional dive center on Naxos island.",
        latitude=37.06,
        longitude=25.37,
    )
    db_session.add(center)

    db_session.commit()

    # Create a test Dive Route (depends on site and user)
    route = DiveRoute(
        id=789,
        name="SEO Test Route",
        description="Dynamic route pre-rendering description.",
        dive_site_id=site.id,
        created_by=user.id,
        route_type="scuba",
        route_data={"type": "FeatureCollection", "features": []},
    )
    db_session.add(route)

    # Create a test public Dive
    dive = Dive(
        id=111,
        user_id=user.id,
        dive_site_id=site.id,
        name="SEO Test Dive Log",
        is_private=False,
        max_depth=30.0,
        duration=45,
        dive_information="Superb dive with clear visibility.",
        dive_date=date(2026, 8, 14),
    )
    db_session.add(dive)

    # Retrieve or create test Diving Organization
    org = db_session.query(DivingOrganization).filter_by(acronym="PADI").first()
    if not org:
        org = DivingOrganization(id=11, name="PADI Organization", acronym="PADI")
        db_session.add(org)
        db_session.commit()
    else:
        # Update name to match test expectations if it was pre-seeded differently
        org.name = "PADI Organization"
        db_session.commit()

    return site, center, route, user, dive, org


def test_seo_homepage(client, sample_data):
    response = client.get("/api/v1/seo/html/")
    assert response.status_code == 200
    assert response.headers.get("X-Prerendered") == "1"
    assert "Cache-Control" in response.headers

    html = response.text
    assert (
        "<title>Divemap - Discover and Rate Scuba Dive Sites Worldwide</title>" in html
    )
    assert (
        "SEO Test Site" in html
    )  # Home page should include the popular dive site links
    assert 'href="/dive-sites/123/' in html


def test_seo_dive_sites_listing(client, sample_data):
    response = client.get("/api/v1/seo/html/dive-sites")
    assert response.status_code == 200
    assert "<h1>Dive Sites</h1>" in response.text
    assert "SEO Test Site" in response.text


def test_seo_dive_site_detail(client, db_session, sample_data):
    site, _, _, _, _, _ = sample_data

    # 1. Test basic pre-rendering, depth formatting, and logo fallbacks
    response = client.get(
        f"/api/v1/seo/html/dive-sites/{site.id}/greece-cyclades-seo-test-site"
    )
    assert response.status_code == 200
    html = response.text
    assert "<h1>SEO Test Site</h1>" in html
    assert "A wonderful pre-rendered test" in html
    assert "Max depth: 25m." in html  # Redundant decimal trailing zeros stripped
    assert (
        'meta property="og:image"'
        ' content="https://localhost/divemap_navbar_logo.png"' in html
    )
    assert 'meta name="twitter:card" content="summary"' in html

    # Assert semantic HTML structure and specs
    assert '<main class="seo-prerender">' in html
    assert '<header class="site-header">' in html
    assert "Added by:" in html
    assert 'href="/users/seotester"' in html
    assert '<section id="specs"' in html
    assert "<dt>Max depth:</dt><dd>25m</dd>" in html
    assert "<dt>Difficulty:</dt><dd>Open Water</dd>" in html
    assert "Directions on Google Maps" in html

    # Assert nearby dive sites are rendered
    assert '<section id="nearby"' in html
    assert "Nearby Test Reef" in html
    assert "km away" in html

    # Assert recent public dives are rendered
    assert '<section id="recent-dives"' in html
    assert "SEO Test Dive Log" in html
    assert 'href="/users/seotester"' in html

    # 2. Add an attached photo and assert dynamic og:image selection and in-body gallery
    media = SiteMedia(
        dive_site_id=site.id,
        media_type=MediaType.photo,
        url="uploads/test_photo.jpg",
    )
    db_session.add(media)
    db_session.commit()

    response = client.get(
        f"/api/v1/seo/html/dive-sites/{site.id}/greece-cyclades-seo-test-site"
    )
    assert response.status_code == 200
    html = response.text
    assert (
        'meta property="og:image"'
        ' content="https://localhost/uploads/test_photo.jpg"' in html
    )
    assert (
        'meta property="og:image"'
        ' content="https://localhost/divemap_navbar_logo.png"' not in html
    )
    assert 'meta name="twitter:card" content="summary_large_image"' in html

    # Assert in-body gallery
    assert '<section id="gallery"' in html
    assert 'src="https://localhost/uploads/test_photo.jpg"' in html


def test_seo_diving_centers_listing(client, sample_data):
    response = client.get("/api/v1/seo/html/diving-centers")
    assert response.status_code == 200
    assert "<h1>Diving Centers</h1>" in response.text
    assert "SEO Test Center" in response.text


def test_seo_diving_center_detail(client, db_session, sample_data):
    _, center, _, _, _, _ = sample_data

    # 1. Test standard pre-rendering
    response = client.get(
        f"/api/v1/seo/html/diving-centers/{center.id}/greece-naxos-seo-test-center"
    )
    assert response.status_code == 200
    html = response.text
    assert "<h1>SEO Test Center</h1>" in html
    assert "A professional dive center on Naxos island." in html
    assert (
        'meta property="og:image" content="https://localhost/divemap_navbar_logo.png"'
        in html
    )

    # 2. Update center with a custom logo and verify it is used
    center.logo_url = "uploads/center_logo.png"
    db_session.commit()

    response = client.get(
        f"/api/v1/seo/html/diving-centers/{center.id}/greece-naxos-seo-test-center"
    )
    assert response.status_code == 200
    html = response.text
    assert (
        'meta property="og:image" content="https://localhost/uploads/center_logo.png"'
        in html
    )


def test_seo_dive_routes_listing(client, sample_data):
    response = client.get("/api/v1/seo/html/dive-routes")
    assert response.status_code == 200
    assert "<h1>Dive Routes</h1>" in response.text
    assert "SEO Test Route" in response.text


def test_seo_dive_route_detail(client, sample_data):
    _, _, route, _, _, _ = sample_data
    response = client.get(f"/api/v1/seo/html/dive-routes/{route.id}/seo-test-route")
    assert response.status_code == 200
    assert "<h1>SEO Test Route</h1>" in response.text
    assert "Dynamic route pre-rendering description." in response.text


def test_seo_dives_listing(client, sample_data):
    response = client.get("/api/v1/seo/html/dives")
    assert response.status_code == 200
    assert "<h1>Dive Log</h1>" in response.text
    assert "seotester&#x27;s dive" in response.text


def test_seo_dive_detail(client, sample_data):
    _, _, _, _, dive, _ = sample_data
    response = client.get(f"/api/v1/seo/html/dives/{dive.id}/seo-test-dive-log")
    assert response.status_code == 200
    assert "<h1>seotester's dive at SEO Test Site</h1>" in response.text
    assert "Superb dive with clear visibility." in response.text


def test_seo_user_profile(client, sample_data):
    _, _, _, user, _, _ = sample_data
    response = client.get(f"/api/v1/seo/html/users/{user.username}")
    assert response.status_code == 200
    assert "<h1>Diver Profile: seotester</h1>" in response.text
    assert "Recent Public Dive Logs" in response.text
    assert "SEO Test Dive Log" in response.text
    assert (
        '<meta name="robots" content="index, follow, max-image-preview:large"'
        in response.text
    )


def test_seo_empty_user_profile_noindex(client, db_session):
    from app.models import User

    empty_user = User(
        username="empty_diver",
        email="empty_diver@example.com",
        password_hash="fakehash",
        enabled=True,
        number_of_dives=0,
    )
    db_session.add(empty_user)
    db_session.commit()

    response = client.get(f"/api/v1/seo/html/users/{empty_user.username}")
    assert response.status_code == 200
    assert "<h1>Diver Profile: empty_diver</h1>" in response.text
    assert '<meta name="robots" content="noindex, follow"' in response.text


def test_seo_user_analytics(client, sample_data):
    _, _, _, user, _, _ = sample_data
    response = client.get(f"/api/v1/seo/html/users/{user.username}/analytics")
    assert response.status_code == 200
    assert "<h1>Diving Analytics: seotester</h1>" in response.text
    assert '<meta name="robots" content="noindex, follow"' in response.text


def test_seo_user_lists(client, sample_data):
    _, _, _, user, _, _ = sample_data
    response = client.get(f"/api/v1/seo/html/users/{user.username}/lists/11")
    assert response.status_code == 200
    assert "<h1>Custom Dive Site Collection</h1>" in response.text


def test_seo_resources_home(client):
    response = client.get("/api/v1/seo/html/resources")
    assert response.status_code == 200
    assert "<h1>Diving Resources</h1>" in response.text


def test_seo_resources_tags(client):
    response = client.get("/api/v1/seo/html/resources/tags")
    assert response.status_code == 200
    assert "<h1>Diving Tags</h1>" in response.text


def test_seo_resources_organizations(client, sample_data):
    response = client.get("/api/v1/seo/html/resources/diving-organizations")
    assert response.status_code == 200
    assert "<h1>Diving Organizations</h1>" in response.text
    assert "PADI Organization" in response.text


def test_seo_resources_tools(client):
    response = client.get("/api/v1/seo/html/resources/tools/mod")
    assert response.status_code == 200
    assert "<h1>Scuba Calculator: MOD</h1>" in response.text


def test_seo_static_pages(client):
    for page in ["about", "help", "privacy"]:
        response = client.get(f"/api/v1/seo/html/{page}")
        assert response.status_code == 200
        assert f"<h1>{page.capitalize()}" in response.text


def test_seo_404_not_found(client):
    response = client.get("/api/v1/seo/html/dive-sites/999999/non-existent-site")
    assert response.status_code == 404
    assert response.headers.get("X-Prerendered") == "404"
    assert "404 - Page Not Found" in response.text


def test_seo_junk_path_404(client):
    response = client.get("/api/v1/seo/html/invalid/path/format/junk")
    assert response.status_code == 404
    assert response.headers.get("X-Prerendered") == "404"
    assert "404 - Page Not Found" in response.text


def test_seo_mismatched_slug_redirect(client, sample_data):
    site, _, _, _, _, _ = sample_data
    # Access with a mismatched slug should do a 301 Redirect
    response = client.get(
        f"/api/v1/seo/html/dive-sites/{site.id}/completely-wrong-slug",
        follow_redirects=False,
    )
    assert response.status_code == 301
    assert (
        f"/dive-sites/{site.id}/greece-cyclades-seo-test-site"
        in response.headers["location"]
    )


def test_seo_mismatched_slug_redirect_preserves_query(client, sample_data):
    site, _, _, _, _, _ = sample_data
    response = client.get(
        f"/api/v1/seo/html/dive-sites/{site.id}?tab=media&mediaId=100&source=site_media",
        follow_redirects=False,
    )
    assert response.status_code == 301
    assert (
        f"/dive-sites/{site.id}/greece-cyclades-seo-test-site?tab=media&mediaId=100&source=site_media"
        in response.headers["location"]
    )


def test_seo_legacy_route_redirect(client, sample_data):
    site, _, route, _, _, _ = sample_data
    # Legacy URL: /dive-sites/:site_id/route/:route_id/:slug
    response = client.get(
        f"/api/v1/seo/html/dive-sites/{site.id}/route/{route.id}/old-route-slug",
        follow_redirects=False,
    )
    assert response.status_code == 301
    assert f"/dive-routes/{route.id}/seo-test-route" in response.headers["location"]


def test_seo_dive_detail_slug_redirect_preserves_query(client, sample_data):
    _, _, _, _, dive, _ = sample_data
    response = client.get(
        f"/api/v1/seo/html/dives/{dive.id}/wrong-slug?source=email",
        follow_redirects=False,
    )
    assert response.status_code == 301
    assert (
        f"/dives/{dive.id}/seo-test-dive-log?source=email"
        in response.headers["location"]
    )


def test_seo_invalid_username_404(client):
    # Username with invalid URL-encoded characters should be rejected with 404
    response = client.get("/api/v1/seo/html/users/some%2Fusername")
    assert response.status_code == 404


def test_seo_invalid_list_id_404(client, sample_data):
    _, _, _, user, _, _ = sample_data
    # Non-numeric list ID should be rejected with 404
    response = client.get(f"/api/v1/seo/html/users/{user.username}/lists/abc")
    assert response.status_code == 404
    assert response.headers.get("X-Prerendered") == "404"


def test_seo_banned_user_profile_404(client, db_session, sample_data):
    _, _, _, user, _, _ = sample_data
    user.enabled = False
    db_session.commit()

    response = client.get(f"/api/v1/seo/html/users/{user.username}")
    assert response.status_code == 404


def test_seo_banned_user_dive_404(client, db_session, sample_data):
    _, _, _, user, dive, _ = sample_data
    user.enabled = False
    db_session.commit()

    response = client.get(f"/api/v1/seo/html/dives/{dive.id}/seo-test-dive-log")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_get_spa_template_ttl_and_stale_fallback(monkeypatch):
    import time
    from unittest.mock import AsyncMock, patch

    from app.routers import seo

    # Reset cache state
    seo._spa_template_cache = "<html><head><title>Old Template</title></head><body><div id='root'></div></body></html>"
    seo._spa_template_fetched_at = time.time()
    seo.SPA_TEMPLATE_CACHE_TTL = 10.0

    # 1. Within TTL: should return cached template immediately without fetching
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        template = await seo.get_spa_template()
        assert template == seo._spa_template_cache
        mock_get.assert_not_called()

    # 2. Expired TTL: should attempt re-fetch and update cache if successful
    seo._spa_template_fetched_at = time.time() - 20.0
    new_html = "<html><head><title>New Template</title></head><body><div id='root'></div></body></html>"

    mock_resp = AsyncMock()
    mock_resp.status_code = 200
    mock_resp.text = new_html

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock, return_value=mock_resp):
        template = await seo.get_spa_template()
        assert template == new_html
        assert seo._spa_template_cache == new_html
        assert seo._spa_template_fetched_at > time.time() - 5.0

    # 3. Expired TTL with failed re-fetch: should fall back to stale cached template
    seo._spa_template_fetched_at = time.time() - 20.0
    with patch(
        "httpx.AsyncClient.get",
        new_callable=AsyncMock,
        side_effect=Exception("Network error"),
    ):
        with patch("app.routers.seo.resolve_html_template", return_value=None):
            template = await seo.get_spa_template()
            assert template == new_html  # returns stale cache instead of None


def test_seo_geo_hub_country(client, sample_data):
    import app.routers.seo as seo

    seo._spa_template_cache = None
    seo._spa_template_fetched_at = 0.0

    response = client.get("/api/v1/seo/html/dive-sites/greece")
    assert response.status_code == 200
    assert response.headers.get("X-Prerendered") == "1"
    assert "Dive Sites in Greece" in response.text
    assert "SEO Test Site" in response.text
    assert 'rel="canonical" href="https://localhost/dive-sites/greece"' in response.text
    assert "CollectionPage" in response.text


def test_seo_geo_hub_region(client, sample_data):
    response = client.get("/api/v1/seo/html/dive-sites/greece/cyclades")
    assert response.status_code == 200
    assert "Dive Sites in Cyclades, Greece" in response.text
    assert (
        'rel="canonical" href="https://localhost/dive-sites/greece/cyclades"'
        in response.text
    )


def test_seo_geo_hub_unknown_country(client, sample_data):
    response = client.get("/api/v1/seo/html/dive-sites/atlantis")
    assert response.status_code == 404


def test_seo_map_landing(client, sample_data):
    import app.routers.seo as seo

    seo._spa_template_cache = None
    seo._spa_template_fetched_at = 0.0

    response = client.get("/api/v1/seo/html/map")
    assert response.status_code == 200
    assert response.headers.get("X-Prerendered") == "1"
    assert "<h1>Global Interactive Dive Map</h1>" in response.text
    assert 'rel="canonical" href="https://localhost/map"' in response.text
    assert 'href="/dive-sites"' in response.text
    assert "/dive-sites/greece" in response.text


def test_seo_dive_sites_query_country_redirects_to_geo_hub(client, sample_data):
    response = client.get(
        "/api/v1/seo/html/dive-sites?country=Greece", follow_redirects=False
    )
    assert response.status_code == 301
    assert response.headers["location"].endswith("/dive-sites/greece")


def test_seo_dive_sites_query_country_and_region_redirects(client, sample_data):
    response = client.get(
        "/api/v1/seo/html/dive-sites?country=Greece&region=Cyclades",
        follow_redirects=False,
    )
    assert response.status_code == 301
    assert response.headers["location"].endswith("/dive-sites/greece/cyclades")


def test_seo_dives_faceted_filters_include_noindex(client, sample_data):
    response = client.get("/api/v1/seo/html/dives?dive_site_id=123")
    assert response.status_code == 200
    assert 'name="robots" content="noindex, follow"' in response.text
    assert 'rel="canonical" href="https://localhost/dives"' in response.text


def test_seo_dive_sites_unknown_country_does_not_redirect_to_404(client, sample_data):
    # Atlantis does not exist in approved dive sites
    response = client.get(
        "/api/v1/seo/html/dive-sites?country=Atlantis", follow_redirects=False
    )
    assert response.status_code == 200
    assert 'rel="canonical" href="https://localhost/dive-sites"' in response.text


def test_seo_dive_sites_unknown_region_falls_back_to_country_hub(client, sample_data):
    # Greece exists, but NotARegion does not
    response = client.get(
        "/api/v1/seo/html/dive-sites?country=Greece&region=NotARegion",
        follow_redirects=False,
    )
    assert response.status_code == 301
    assert response.headers["location"].endswith("/dive-sites/greece")


def test_seo_dive_sites_repeated_query_params_preserved(client, sample_data):
    response = client.get(
        "/api/v1/seo/html/dive-sites?country=Greece&tag_ids=1&tag_ids=2",
        follow_redirects=False,
    )
    assert response.status_code == 301
    loc = response.headers["location"]
    assert (
        loc.endswith("/dive-sites/greece?tag_ids=1&tag_ids=2")
        or "tag_ids=1" in loc
        and "tag_ids=2" in loc
    )


def test_seo_tracking_params_do_not_trigger_noindex(client, sample_data):
    response = client.get(
        "/api/v1/seo/html/dives?utm_source=newsletter&utm_medium=email"
    )
    assert response.status_code == 200
    assert 'name="robots" content="noindex' not in response.text
    assert 'rel="canonical" href="https://localhost/dives"' in response.text
