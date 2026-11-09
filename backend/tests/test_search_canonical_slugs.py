from fastapi import status


def test_global_search_returns_canonical_slugs(
    client, db_session, test_dive_site, test_dive, test_diving_center, test_route
):
    """Verify that global search results return canonical slugged paths to prevent 301 redirects."""
    # Ensure items have approved/valid statuses and names matching the query
    test_dive_site.name = "Hermes Canyon Site"
    test_dive_site.status = "approved"
    test_diving_center.name = "Hermes Dive Center"
    test_dive.name = "Hermes Deep Dive"
    test_dive.is_private = False
    test_route.name = "Hermes Route Path"
    db_session.commit()

    response = client.get("/api/v1/search/?q=Hermes")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()

    results_by_type = {}
    for group in data.get("results", []):
        results_by_type[group["entity_type"]] = group.get("results", [])

    # Check dive site
    sites = results_by_type.get("dive_site", [])
    assert len(sites) > 0
    site_result = next(s for s in sites if s["id"] == test_dive_site.id)
    assert site_result["route_path"].startswith(f"/dive-sites/{test_dive_site.id}/")
    assert len(site_result["route_path"].split("/")) >= 4

    # Check diving center
    centers = results_by_type.get("diving_center", [])
    assert len(centers) > 0
    center_result = next(c for c in centers if c["id"] == test_diving_center.id)
    assert center_result["route_path"].startswith(
        f"/diving-centers/{test_diving_center.id}/"
    )
    assert len(center_result["route_path"].split("/")) >= 4

    # Check dive
    dives = results_by_type.get("dive", [])
    assert len(dives) > 0
    dive_result = next(d for d in dives if d["id"] == test_dive.id)
    assert dive_result["route_path"].startswith(f"/dives/{test_dive.id}/")
    assert len(dive_result["route_path"].split("/")) >= 4
