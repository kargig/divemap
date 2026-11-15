import xml.etree.ElementTree as ET
from datetime import date, time

from app.models import Dive, DiveRoute, DiveSite, DivingCenter, RouteType, User
from generate_static_content import generate_content


def test_tiered_sitemap_index_and_child_sitemaps(db_session):
    # 1. Create a minimal dataset with user, site, center, route, dive
    user = User(
        username="sitemapuser",
        email="sitemapuser@test.com",
        password_hash="hashed_pw_test",
        enabled=True,
        buddy_visibility="public",
    )
    db_session.add(user)
    db_session.commit()

    site = DiveSite(
        name="Test Tiered Site",
        country="Greece",
        region="Attica",
        status="approved",
    )
    db_session.add(site)
    db_session.commit()

    center_obj = DivingCenter(
        name="Test Dive Center",
        country="Greece",
        city="Athens",
    )
    db_session.add(center_obj)

    route = DiveRoute(
        name="Test Reef Route",
        dive_site_id=site.id,
        created_by=user.id,
        route_type=RouteType.scuba,
        route_data={"type": "FeatureCollection", "features": []},
    )
    db_session.add(route)

    # Substantial dive log (has description, notes, duration, max_depth)
    dive = Dive(
        user_id=user.id,
        dive_site_id=site.id,
        name="Rich Afternoon Dive",
        dive_date=date(2026, 8, 1),
        dive_time=time(14, 30),
        duration=45,
        max_depth=22.5,
        dive_information="Observed octopus and sea bream near the drop-off. " * 3,
        is_private=False,
    )
    db_session.add(dive)
    db_session.commit()

    # 2. Run generation
    files = generate_content(db_session)

    # 3. Verify all expected sitemap files are generated
    expected_sitemaps = [
        "sitemap.xml",
        "sitemap-core.xml",
        "sitemap-dive-sites.xml",
        "sitemap-diving-centers.xml",
        "sitemap-routes.xml",
        "sitemap-organizations.xml",
        "sitemap-dives.xml",
    ]
    for sitemap_name in expected_sitemaps:
        assert sitemap_name in files, f"Expected {sitemap_name} in generated files"

    # 4. Verify sitemap.xml is a valid <sitemapindex>
    sitemap_index_xml = files["sitemap.xml"]
    assert "<sitemapindex" in sitemap_index_xml
    root = ET.fromstring(sitemap_index_xml)
    assert root.tag.endswith("sitemapindex")

    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    child_sitemaps = [loc.text for loc in root.findall(".//s:loc", ns)]

    # sitemap.xml MUST link to core, dive-sites, diving-centers, routes, organizations
    assert any("sitemap-core.xml" in loc for loc in child_sitemaps)
    assert any("sitemap-dive-sites.xml" in loc for loc in child_sitemaps)
    assert any("sitemap-diving-centers.xml" in loc for loc in child_sitemaps)
    assert any("sitemap-routes.xml" in loc for loc in child_sitemaps)
    assert any("sitemap-organizations.xml" in loc for loc in child_sitemaps)

    # CRITICAL: sitemap-dives.xml MUST NOT be in sitemap.xml (Option A: crawl budget prioritization)
    assert not any("sitemap-dives.xml" in loc for loc in child_sitemaps), (
        "sitemap-dives.xml must be unlisted in the root sitemap.xml to protect crawl budget"
    )

    # 5. Verify sitemap-dives.xml is a valid <urlset> and contains our substantial dive log
    dives_xml = files["sitemap-dives.xml"]
    assert "<urlset" in dives_xml
    dives_root = ET.fromstring(dives_xml)
    dive_urls = [loc.text for loc in dives_root.findall(".//s:loc", ns)]
    assert any(f"/dives/{dive.id}" in u for u in dive_urls)

    # 6. Verify sitemap-dive-sites.xml contains our approved site
    sites_xml = files["sitemap-dive-sites.xml"]
    assert "<urlset" in sites_xml
    sites_root = ET.fromstring(sites_xml)
    site_urls = [loc.text for loc in sites_root.findall(".//s:loc", ns)]
    assert any(f"/dive-sites/{site.id}" in u for u in site_urls)

    # 7. Verify sitemap-diving-centers.xml contains our center
    centers_xml = files["sitemap-diving-centers.xml"]
    assert "<urlset" in centers_xml
    centers_root = ET.fromstring(centers_xml)
    center_urls = [loc.text for loc in centers_root.findall(".//s:loc", ns)]
    assert any(f"/diving-centers/{center_obj.id}" in u for u in center_urls)

    # 8. Verify sitemap-core.xml contains home and core paths
    core_xml = files["sitemap-core.xml"]
    assert "<urlset" in core_xml
    core_root = ET.fromstring(core_xml)
    core_urls = [loc.text for loc in core_root.findall(".//s:loc", ns)]
    assert any(u.endswith("/dive-sites") for u in core_urls)
    assert any(u.endswith("/about") for u in core_urls)
