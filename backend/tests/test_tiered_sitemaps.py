import xml.etree.ElementTree as ET
from datetime import date, datetime, time

from app.models import (
    Dive,
    DiveRoute,
    DiveSite,
    DivingCenter,
    ParsedDiveTrip,
    RouteType,
    User,
)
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
    db_session.flush()

    trip = ParsedDiveTrip(
        diving_center_id=center_obj.id,
        trip_date=date(2026, 9, 1),
    )
    db_session.add(trip)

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
    ]
    for sitemap_name in expected_sitemaps:
        assert sitemap_name in files, f"Expected {sitemap_name} in generated files"
    assert "sitemap-dives.xml" not in files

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

    # CRITICAL: sitemap-dives.xml MUST NOT be in sitemap.xml (crawl budget prioritization)
    assert not any("sitemap-dives.xml" in loc for loc in child_sitemaps), (
        "sitemap-dives.xml must not be listed in the root sitemap.xml"
    )

    # 5. Verify sitemap-dive-sites.xml contains our approved site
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

    # 8. Verify sitemap-routes.xml contains dive routes but excludes auth-gated dive trips
    routes_xml = files["sitemap-routes.xml"]
    assert "<urlset" in routes_xml
    routes_root = ET.fromstring(routes_xml)
    route_urls = [loc.text for loc in routes_root.findall(".//s:loc", ns)]
    assert any(f"/dive-routes/{route.id}" in u for u in route_urls)
    assert not any("/dive-trips/" in u for u in route_urls)

    # 9. Verify sitemap-core.xml contains home and core paths
    core_xml = files["sitemap-core.xml"]
    assert "<urlset" in core_xml
    core_root = ET.fromstring(core_xml)
    core_urls = [loc.text for loc in core_root.findall(".//s:loc", ns)]
    assert any(u.endswith("/dive-sites") for u in core_urls)
    assert any(u.endswith("/about") for u in core_urls)


def test_sitemap_lastmod_uses_real_updated_at(db_session):
    old_ts = datetime(2025, 3, 10, 12, 0, 0)
    new_ts = datetime(2026, 1, 15, 9, 30, 0)
    other_ts = datetime(2025, 6, 1, 8, 0, 0)

    site_old = DiveSite(
        name="Older Attica Site",
        country="Greece",
        region="Attica",
        status="approved",
        updated_at=old_ts,
    )
    site_new = DiveSite(
        name="Newer Attica Site",
        country="Greece",
        region="Attica",
        status="approved",
        updated_at=new_ts,
    )
    site_other = DiveSite(
        name="Crete Site",
        country="Greece",
        region="Crete",
        status="approved",
        updated_at=other_ts,
    )
    db_session.add_all([site_old, site_new, site_other])
    db_session.commit()

    files = generate_content(db_session)
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}

    def _lastmod_map(xml_text: str, tag: str) -> dict[str, str | None]:
        root = ET.fromstring(xml_text)
        result: dict[str, str | None] = {}
        for entry in root.findall(f".//s:{tag}", ns):
            loc = entry.find("s:loc", ns)
            lm = entry.find("s:lastmod", ns)
            if loc is not None and loc.text:
                result[loc.text] = lm.text if lm is not None else None
        return result

    core_lastmods = _lastmod_map(files["sitemap-core.xml"], "url")
    index_lastmods = _lastmod_map(files["sitemap.xml"], "sitemap")

    def _find(mapping: dict[str, str | None], suffix: str) -> str | None:
        matches = [v for k, v in mapping.items() if k.endswith(suffix)]
        assert len(matches) == 1, f"Expected 1 match for {suffix}, got {matches}"
        return matches[0]

    # Geo hubs use max updated_at of their dive sites
    assert _find(core_lastmods, "/dive-sites/greece") == "2026-01-15T09:30:00Z"
    assert _find(core_lastmods, "/dive-sites/greece/attica") == "2026-01-15T09:30:00Z"
    assert _find(core_lastmods, "/dive-sites/greece/crete") == "2025-06-01T08:00:00Z"

    # Listing page and child sitemap index reflect max site updated_at
    assert _find(core_lastmods, "/dive-sites") == "2026-01-15T09:30:00Z"
    assert _find(index_lastmods, "/sitemap-dive-sites.xml") == "2026-01-15T09:30:00Z"

    # Static pages without a DB timestamp omit lastmod instead of stamping now
    assert _find(core_lastmods, "/about") is None
    assert _find(core_lastmods, "/privacy") is None
    assert _find(core_lastmods, "/terms") is None
    assert _find(core_lastmods, "/help/getting-started") is None
