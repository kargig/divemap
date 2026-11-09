import asyncio
import logging
import os
import random
import re
import time

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session, joinedload, selectinload

from app.database import get_db
from app.models import (
    CenterDiveSite,
    Dive,
    DiveRoute,
    DiveSite,
    DiveSiteTag,
    DivingCenter,
    DivingOrganization,
    MediaType,
    SiteRating,
    User,
    UserCertification,
)


def make_absolute_url(url: str, base_url: str) -> str:
    if not url:
        return ""
    if url.startswith(("http://", "https://")):
        return url
    return f"{base_url.rstrip('/')}/{url.lstrip('/')}"


from urllib.parse import quote, urlencode


def is_flickr_url(url: str) -> bool:
    if not url:
        return False
    return "flic.kr/p/" in url or "flickr.com/photos/" in url


def resolve_flickr_direct_url(url: str) -> str | None:
    """Converts a Flickr page URL into its direct static image URL via oEmbed API."""
    try:
        oembed_url = (
            f"https://www.flickr.com/services/oembed/?url={quote(url)}&format=json"
        )
        response = httpx.get(
            oembed_url,
            timeout=5,
            headers={"User-Agent": "Divemap/1.0 (https://github.com/kargig/divemap)"},
        )
        if response.status_code == 200:
            data = response.json()
            if data.get("html"):
                img_match = re.search(
                    r'<img[^>]+src="([^"]+)"', data["html"], re.IGNORECASE
                )
                if img_match and img_match.group(1):
                    return img_match.group(1)
    except Exception as e:
        logger.warning(
            f"Failed to resolve Flickr direct URL for {url} inside SEO pre-render: {e}"
        )
    return None


def resolve_seo_image_url(media_url: str, base_url: str) -> str | None:
    if not media_url:
        return None

    # 1. Handle Flickr URLs (convert page URL into direct static image CDN URL)
    if is_flickr_url(media_url):
        direct_flickr = resolve_flickr_direct_url(media_url)
        if direct_flickr:
            return direct_flickr
        return media_url

    # 2. Handle absolute URLs (starts with http/https) directly
    if media_url.startswith(("http://", "https://")):
        return media_url

    # 3. Handle local/R2 paths through get_r2_storage() and make_absolute_url
    try:
        from app.services.r2_storage_service import get_r2_storage

        r2_storage = get_r2_storage()
        r2_url = r2_storage.get_photo_url(media_url)
        return make_absolute_url(r2_url, base_url)
    except Exception as e:
        logger.error(f"Failed to resolve SEO image {media_url}: {e}")
        return make_absolute_url(media_url, base_url)


def get_image_mime_type(url: str) -> str:
    if not url:
        return "image/jpeg"
    clean_url = url.split("?")[0].lower()
    if clean_url.endswith(".webp") or "_medium.webp" in clean_url:
        return "image/webp"
    if clean_url.endswith(".png"):
        return "image/png"
    return "image/jpeg"


from app.seo_geo import (
    distinct_approved_countries,
    distinct_approved_regions,
    geo_hub_path,
    geo_slug,
    resolve_label_from_slug,
)

DIVE_SITES_FACET_KEYS = {
    "search",
    "difficulty_code",
    "min_depth",
    "max_depth",
    "tag_ids",
    "marine_life_ids",
    "min_rating",
    "exclude_unspecified_difficulty",
    "created_by_username",
}
DIVES_FACET_KEYS = {
    "search",
    "dive_site_id",
    "username",
    "buddy_username",
    "difficulty_code",
    "exclude_unspecified_difficulty",
    "min_depth",
    "min_rating",
    "start_date",
    "end_date",
    "tag_ids",
    "my_dives",
}
DIVING_CENTERS_FACET_KEYS = {
    "search",
    "name",
    "country",
    "region",
    "city",
    "services",
    "min_rating",
}
from generate_static_content import get_dive_site_slug, get_diving_center_slug, slugify
from static_html import (
    _site_rating_stats,
    dive_route_meta_description,
    dive_route_schema,
    dive_site_meta_description,
    dive_site_schema,
    diving_center_meta_description,
    diving_center_schema,
    escape_text,
    format_depth,
    geo_hub_schema,
    render_dive_route_main,
    render_dive_site_main,
    render_diving_center_main,
    render_geo_hub_main,
    render_homepage_main,
    render_listing_main,
    render_map_main,
    render_seo_page,
    resolve_html_template,
)

logger = logging.getLogger("divemap.seo")

router = APIRouter()

# Global in-memory cache and concurrency lock for SPA index.html template
_spa_template_cache: str | None = None
_spa_template_fetched_at: float = 0.0
_spa_template_lock: asyncio.Lock | None = None
SPA_TEMPLATE_CACHE_TTL: float = float(
    os.getenv("SPA_TEMPLATE_CACHE_TTL", "300")
)  # 5 minutes default


async def get_spa_template() -> str | None:
    """
    Fetch the SPA built index.html shell to inject pre-rendered content.
    Caches the template in-memory with a TTL. Fetches from nginx or frontend dev servers,
    or falls back to disk files. Returns stale cached template on fetch failure if available.
    """
    global _spa_template_cache, _spa_template_fetched_at, _spa_template_lock
    now = time.time()
    if (
        _spa_template_cache is not None
        and (now - _spa_template_fetched_at) < SPA_TEMPLATE_CACHE_TTL
    ):
        return _spa_template_cache

    if _spa_template_lock is None:
        _spa_template_lock = asyncio.Lock()

    async with _spa_template_lock:
        now = time.time()
        # Double check after acquiring the lock to prevent thundering herd
        if (
            _spa_template_cache is not None
            and (now - _spa_template_fetched_at) < SPA_TEMPLATE_CACHE_TTL
        ):
            return _spa_template_cache

        urls = [
            "http://nginx/index.html",
            "http://frontend:3000/",
        ]
        # Dynamically prepend the production URL from an environment variable if defined
        env_template_url = os.getenv("SPA_TEMPLATE_URL")
        if env_template_url:
            urls.insert(0, env_template_url)

        async with httpx.AsyncClient() as client:
            for url in urls:
                try:
                    # Set Host: localhost header to bypass Vite's internal Host Validation
                    response = await client.get(
                        url, timeout=1.5, headers={"Host": "localhost"}
                    )
                    if response.status_code == 200 and response.text:
                        logger.info(f"Successfully fetched SPA template from {url}")
                        _spa_template_cache = response.text
                        _spa_template_fetched_at = time.time()
                        return _spa_template_cache
                except Exception as e:
                    logger.debug(f"Failed to fetch SPA template from {url}: {e}")

        # Local disk fallbacks
        template_path = resolve_html_template()
        if template_path and os.path.isfile(template_path):
            try:
                with open(template_path, encoding="utf-8") as f:
                    _spa_template_cache = f.read()
                    _spa_template_fetched_at = time.time()
                logger.info(
                    f"Successfully read SPA template from disk: {template_path}"
                )
                return _spa_template_cache
            except Exception as e:
                logger.error(f"Failed to read SPA template from {template_path}: {e}")

        # If refresh failed but we have a previously cached template, serve it as stale-while-revalidate
        if _spa_template_cache is not None:
            logger.warning(
                "Failed to refresh SPA template from all sources; serving stale cached template."
            )
            return _spa_template_cache

        logger.warning(
            "No SPA template could be loaded. Falling back to clean semantic-only HTML response."
        )
        return None


@router.get("/html/{path:path}", response_class=HTMLResponse)
async def get_prerendered_page(
    request: Request, path: str, db: Session = Depends(get_db)
):
    """
    Dynamic server-side pre-rendering endpoint. Intercepts public crawler/human GET paths,
    populates meta/JSON-LD/content elements, and returns them in the SPA index.html wrapper.
    """
    # Build dynamic canonical base URL from request Host with validation (prevent Host Injection)
    host = request.headers.get("host", "divemap.blue")
    proto = request.headers.get("x-forwarded-proto", "https")

    allowed_dev_hosts = {"localhost", "127.0.0.1", "nginx", "frontend", "testserver"}
    host_name = host.split(":")[0].lower()  # Strip port if present

    if host_name in allowed_dev_hosts:
        base_url = f"{proto}://{host}"
    elif "divemap.gr" in host_name:
        base_url = "https://divemap.gr"
    else:
        base_url = "https://divemap.blue"

    base_url = base_url.rstrip("/")

    # Parse path elements
    clean_path = path.strip("/")
    parts = [p for p in clean_path.split("/") if p]

    page_title = "Divemap - Discover and Rate Scuba Dive Sites Worldwide"
    description = (
        "The ultimate scuba diving platform. Discover and rate dive sites, log your dives, "
        "plan trips, share underwater routes, and connect with the global diving community."
    )
    canonical = f"{base_url}/"
    main_content = ""
    json_ld: dict | None = None
    image_url: str | None = None
    image_type: str | None = None
    image_width: int | None = None
    image_height: int | None = None
    noindex: bool = False

    # Routing
    try:
        if not parts:
            # Home page: Fetch top 20 approved dive sites for popular listings
            sites = (
                db.query(DiveSite)
                .filter(DiveSite.status == "approved", DiveSite.deleted_at.is_(None))
                .limit(20)
                .all()
            )
            site_links = []
            for s in sites:
                slug = get_dive_site_slug(s)
                link_path = (
                    f"/dive-sites/{s.id}/{slug}" if slug else f"/dive-sites/{s.id}"
                )
                site_links.append((s.name, link_path))

            page_title = "Divemap - Discover and Rate Scuba Dive Sites Worldwide"
            canonical = f"{base_url}/"
            main_content = render_homepage_main(site_links)

        elif parts[0] == "dive-sites":
            if len(parts) == 1:
                # Check for legacy query params: ?country=...[&region=...]
                if request and request.query_params.get("country"):
                    q_country = request.query_params.get("country", "").strip()
                    q_region = request.query_params.get("region", "").strip()
                    approved_countries = distinct_approved_countries(db)
                    matched_country = resolve_label_from_slug(
                        approved_countries, geo_slug(q_country)
                    )
                    if matched_country:
                        matched_region = None
                        if q_region:
                            approved_regions = distinct_approved_regions(
                                db, matched_country
                            )
                            matched_region = resolve_label_from_slug(
                                approved_regions, geo_slug(q_region)
                            )
                        target_hub = geo_hub_path(matched_country, matched_region)
                        if target_hub:
                            remaining_params = [
                                (k, v)
                                for k, v in request.query_params.multi_items()
                                if k not in ("country", "region")
                            ]
                            qs = (
                                f"?{urlencode(remaining_params, doseq=True)}"
                                if remaining_params
                                else ""
                            )
                            return RedirectResponse(
                                url=f"{base_url}{target_hub}{qs}", status_code=301
                            )

                # Faceted search on listing: mark noindex only for known facet keys
                if request and any(
                    k in DIVE_SITES_FACET_KEYS for k in request.query_params
                ):
                    noindex = True

                # Dive Sites Directory Listing
                sites = (
                    db.query(DiveSite)
                    .filter(
                        DiveSite.status == "approved", DiveSite.deleted_at.is_(None)
                    )
                    .limit(100)
                    .all()
                )
                site_links = []
                for s in sites:
                    slug = get_dive_site_slug(s)
                    link_path = (
                        f"/dive-sites/{s.id}/{slug}" if slug else f"/dive-sites/{s.id}"
                    )
                    site_links.append((s.name, link_path))

                page_title = "Divemap - Dive Sites"
                description = "Browse scuba dive sites worldwide with depth profiles, difficulty ratings, and community reviews."
                canonical = f"{base_url}/dive-sites"
                main_content = render_listing_main(
                    "Dive Sites",
                    "Comprehensive registry of dive sites including coordinates, depth profiles, difficulty, and marine life.",
                    site_links,
                )
            elif parts[1].isdigit():
                # Check for legacy nested route: /dive-sites/{site_id}/route/{route_id}[/{slug}]
                if len(parts) >= 4 and parts[2] == "route":
                    try:
                        route_id = int(parts[3])
                        route = (
                            db.query(DiveRoute).filter(DiveRoute.id == route_id).first()
                        )
                        if route:
                            r_slug = slugify(route.name)
                            target = (
                                f"/dive-routes/{route.id}/{r_slug}"
                                if r_slug
                                else f"/dive-routes/{route.id}"
                            )
                            qs = (
                                f"?{request.url.query}"
                                if request and request.url.query
                                else ""
                            )
                            return RedirectResponse(
                                url=f"{base_url}{target}{qs}", status_code=301
                            )
                    except ValueError:
                        pass
                    raise HTTPException(status_code=404, detail="Route not found")

                # Dive Site Detail (numeric id)
                try:
                    site_id = int(parts[1])
                except ValueError:
                    raise HTTPException(status_code=404, detail="Invalid Dive Site ID")

                site = (
                    db.query(DiveSite)
                    .filter(
                        DiveSite.id == site_id,
                        DiveSite.status == "approved",
                        DiveSite.deleted_at.is_(None),
                    )
                    .options(
                        joinedload(DiveSite.creator),
                        joinedload(DiveSite.difficulty),
                        joinedload(DiveSite.ratings),
                        joinedload(DiveSite.media),
                        selectinload(DiveSite.aliases),
                        selectinload(DiveSite.tags).joinedload(DiveSiteTag.tag),
                        selectinload(DiveSite.routes),
                        selectinload(DiveSite.center_relationships).joinedload(
                            CenterDiveSite.diving_center
                        ),
                    )
                    .first()
                )
                if not site:
                    raise HTTPException(status_code=404, detail="Dive Site not found")

                # Extract photo media (combining both direct site photos and public dive log photos at this site)
                from app.models import DiveMedia, SiteMedia

                site_photos = (
                    db.query(SiteMedia)
                    .filter(
                        SiteMedia.dive_site_id == site.id,
                        SiteMedia.media_type == MediaType.photo,
                    )
                    .all()
                )

                dive_photos = (
                    db.query(DiveMedia)
                    .join(Dive)
                    .filter(
                        Dive.dive_site_id == site.id,
                        Dive.is_private == False,
                        DiveMedia.media_type == MediaType.photo,
                    )
                    .all()
                )

                all_photos = site_photos + dive_photos
                gallery_photos = []
                schema_image_urls = []
                for p in all_photos[:8]:
                    p_path = p.medium_url or p.thumbnail_url or p.url
                    p_url = resolve_seo_image_url(p_path, base_url)
                    if p_url:
                        gallery_photos.append(
                            {
                                "url": p_url,
                                "alt": p.description or f"{site.name} photo",
                                "caption": p.description or "",
                            }
                        )
                        if p_url not in schema_image_urls:
                            schema_image_urls.append(p_url)

                if all_photos:
                    photo_media = random.choice(all_photos)
                    # Order of preference: thumbnail, if it doesn't exist then medium, if it doesn't exist then original
                    if photo_media.thumbnail_url:
                        preview_path = photo_media.thumbnail_url
                        image_width = 400
                        image_height = 400
                    elif photo_media.medium_url:
                        preview_path = photo_media.medium_url
                        image_width = 1200
                        image_height = 1200
                    else:
                        preview_path = photo_media.url
                        image_width = None
                        image_height = None

                    image_url = resolve_seo_image_url(preview_path, base_url)
                    image_type = get_image_mime_type(image_url)

                # Query nearby dive sites for internal link graph
                nearby_sites_data = []
                if site.latitude is not None and site.longitude is not None:
                    from sqlalchemy import text

                    bind = db.get_bind()
                    dialect = bind.dialect.name if bind is not None else None
                    if dialect == "mysql":
                        nearby_query = text("""
                            SELECT ds.id, ds.name, ds.country, ds.region,
                                   ST_Distance_Sphere(ds.location, ST_SRID(POINT(:lng, :lat), 4326)) / 1000.0 AS distance_km
                            FROM dive_sites ds
                            WHERE ds.id != :site_id
                            AND ds.location IS NOT NULL
                            AND ds.deleted_at IS NULL
                            AND ds.status = 'approved'
                            AND ST_Distance_Sphere(ds.location, ST_SRID(POINT(:lng, :lat), 4326)) <= 100000
                            ORDER BY distance_km ASC
                            LIMIT 6
                        """)
                    else:
                        nearby_query = text("""
                            SELECT ds.id, ds.name, ds.country, ds.region,
                                (6371 * acos(
                                    cos(radians(:lat)) * cos(radians(ds.latitude)) *
                                    cos(radians(ds.longitude) - radians(:lng)) +
                                    sin(radians(:lat)) * sin(radians(ds.latitude))
                                )) AS distance_km
                            FROM dive_sites ds
                            WHERE ds.id != :site_id
                            AND ds.latitude IS NOT NULL
                            AND ds.longitude IS NOT NULL
                            AND ds.deleted_at IS NULL
                            AND ds.status = 'approved'
                            HAVING distance_km <= 100
                            ORDER BY distance_km ASC
                            LIMIT 6
                        """)
                    try:
                        rows = db.execute(
                            nearby_query,
                            {
                                "lat": float(site.latitude),
                                "lng": float(site.longitude),
                                "site_id": site.id,
                            },
                        ).fetchall()
                        for r in rows:
                            clean_slug = get_dive_site_slug(r)
                            r_href = (
                                f"/dive-sites/{r.id}/{clean_slug}"
                                if clean_slug
                                else f"/dive-sites/{r.id}"
                            )
                            nearby_sites_data.append(
                                {
                                    "id": r.id,
                                    "name": r.name,
                                    "href": r_href,
                                    "distance_km": float(r.distance_km),
                                }
                            )
                    except Exception as e:
                        logger.warning(
                            f"Failed to fetch nearby dive sites for SEO: {e}"
                        )

                # Query recent public dives for freshness & activity signals
                recent_dives_data = []
                try:
                    recent_dives = (
                        db.query(Dive)
                        .join(User, Dive.user_id == User.id)
                        .filter(
                            Dive.dive_site_id == site.id,
                            Dive.is_private == False,
                            User.enabled == True,
                            User.deleted_at.is_(None),
                        )
                        .options(joinedload(Dive.user))
                        .order_by(
                            Dive.dive_date.desc(),
                            Dive.dive_time.desc(),
                            Dive.id.desc(),
                        )
                        .limit(5)
                        .all()
                    )
                    for d in recent_dives:
                        diver = d.user.username if d.user else "Diver"
                        d_slug = slugify(d.name or f"dive-by-{diver}")
                        d_href = (
                            f"/dives/{d.id}/{d_slug}" if d_slug else f"/dives/{d.id}"
                        )
                        date_str = (
                            d.dive_date.strftime("%b %d, %Y") if d.dive_date else None
                        )
                        recent_dives_data.append(
                            {
                                "id": d.id,
                                "name": d.name or f"Dive at {site.name}",
                                "href": d_href,
                                "diver": diver,
                                "date": date_str,
                                "max_depth": format_depth(d.max_depth)
                                if d.max_depth is not None
                                else None,
                                "duration": d.duration if d.duration else None,
                            }
                        )
                except Exception as e:
                    logger.warning(f"Failed to fetch recent dives for SEO: {e}")

                slug = get_dive_site_slug(site)
                # Check for mismatched/missing slug and return 301 Redirect for canonicalization
                requested_slug = parts[2] if len(parts) >= 3 else ""
                if requested_slug != slug:
                    redirect_path = (
                        f"/dive-sites/{site.id}/{slug}"
                        if slug
                        else f"/dive-sites/{site.id}"
                    )
                    qs = (
                        f"?{request.url.query}" if request and request.url.query else ""
                    )
                    return RedirectResponse(
                        url=f"{base_url}{redirect_path}{qs}", status_code=301
                    )

                detail_path = (
                    f"/dive-sites/{site.id}/{slug}"
                    if slug
                    else f"/dive-sites/{site.id}"
                )
                avg, total = _site_rating_stats(site)
                location_parts = [site.region, site.country]
                location_suffix = ", ".join(filter(None, location_parts))
                page_title = f"Divemap - {site.name}"
                if location_suffix:
                    page_title += f" - {location_suffix}"

                main_content = render_dive_site_main(
                    site,
                    avg,
                    total,
                    photos=gallery_photos,
                    nearby_sites=nearby_sites_data,
                    recent_dives=recent_dives_data,
                )
                description = dive_site_meta_description(site, avg, total)
                json_ld = dive_site_schema(
                    base_url,
                    detail_path,
                    site,
                    avg,
                    total,
                    image_urls=schema_image_urls,
                )
                canonical = f"{base_url}{detail_path}"
            else:
                # Geo hub: /dive-sites/{country-slug}[/region-slug]
                countries = distinct_approved_countries(db)
                country = resolve_label_from_slug(countries, parts[1])
                if not country:
                    raise HTTPException(status_code=404, detail="Country not found")

                region = None
                if len(parts) >= 3 and parts[2]:
                    regions = distinct_approved_regions(db, country)
                    region = resolve_label_from_slug(regions, parts[2])
                    if not region:
                        raise HTTPException(status_code=404, detail="Region not found")
                    # Canonicalize slug spelling
                    expected = geo_hub_path(country, region)
                    actual = f"/dive-sites/{parts[1]}/{parts[2]}"
                    if expected and actual != expected:
                        qs = (
                            f"?{request.url.query}"
                            if request and request.url.query
                            else ""
                        )
                        return RedirectResponse(
                            url=f"{base_url}{expected}{qs}", status_code=301
                        )
                else:
                    expected = geo_hub_path(country)
                    actual = f"/dive-sites/{parts[1]}"
                    if expected and actual != expected:
                        qs = (
                            f"?{request.url.query}"
                            if request and request.url.query
                            else ""
                        )
                        return RedirectResponse(
                            url=f"{base_url}{expected}{qs}", status_code=301
                        )

                q = db.query(DiveSite).filter(
                    DiveSite.status == "approved",
                    DiveSite.deleted_at.is_(None),
                    DiveSite.country == country,
                )
                if region:
                    q = q.filter(DiveSite.region == region)
                sites = q.limit(100).all()
                site_links = []
                for s in sites:
                    slug = get_dive_site_slug(s)
                    link_path = (
                        f"/dive-sites/{s.id}/{slug}" if slug else f"/dive-sites/{s.id}"
                    )
                    site_links.append((s.name, link_path))

                region_links = None
                if not region:
                    region_links = [
                        (r, geo_hub_path(country, r))
                        for r in distinct_approved_regions(db, country)
                        if geo_hub_path(country, r)
                    ]

                hub_path = geo_hub_path(country, region)
                heading = (
                    f"Dive Sites in {region}, {country}"
                    if region
                    else f"Dive Sites in {country}"
                )
                description = (
                    f"Browse scuba dive sites in {heading.replace('Dive Sites in ', '')}. "
                    "Depths, difficulty ratings, and community reviews on Divemap."
                )
                page_title = f"{heading} | Divemap"
                canonical = f"{base_url}{hub_path}"
                main_content = render_geo_hub_main(
                    country, region, site_links, region_links
                )
                json_ld = geo_hub_schema(
                    base_url, hub_path, heading, description, site_links
                )

        elif parts[0] == "map":
            countries = distinct_approved_countries(db)
            country_links = [
                (c, geo_hub_path(c)) for c in countries[:40] if geo_hub_path(c)
            ]
            page_title = "Global Interactive Dive Map | Divemap"
            description = (
                "Explore scuba dive sites and diving centers on an interactive world map. "
                "Browse by country or open the full map experience."
            )
            canonical = f"{base_url}/map"
            main_content = render_map_main(country_links)
            json_ld = {
                "@context": "https://schema.org",
                "@type": "WebPage",
                "name": page_title,
                "description": description,
                "url": canonical,
            }

        elif parts[0] == "diving-centers":
            if len(parts) == 1:
                # Faceted search on diving centers: mark noindex only for known facet keys
                if request and any(
                    k in DIVING_CENTERS_FACET_KEYS for k in request.query_params
                ):
                    noindex = True

                # Diving Centers Listing
                centers = db.query(DivingCenter).limit(100).all()
                center_links = []
                for c in centers:
                    slug = get_diving_center_slug(c)
                    link_path = (
                        f"/diving-centers/{c.id}/{slug}"
                        if slug
                        else f"/diving-centers/{c.id}"
                    )
                    center_links.append((c.name, link_path))

                page_title = "Divemap - Diving Centers"
                description = "Find professional diving centers, schools, and shops around the world."
                canonical = f"{base_url}/diving-centers"
                main_content = render_listing_main(
                    "Diving Centers",
                    "Directory of professional diving centers, schools, and shops.",
                    center_links,
                )
            else:
                # Diving Center Detail
                try:
                    center_id_str = re.sub(r"\D", "", parts[1])
                    center_id = int(center_id_str)
                except ValueError:
                    raise HTTPException(
                        status_code=404, detail="Invalid Diving Center ID"
                    )

                center = (
                    db.query(DivingCenter).filter(DivingCenter.id == center_id).first()
                )
                if not center:
                    raise HTTPException(
                        status_code=404, detail="Diving Center not found"
                    )

                # Use diving center logo if it exists
                if center.logo_url:
                    image_url = resolve_seo_image_url(center.logo_url, base_url)
                    image_type = get_image_mime_type(image_url)
                    image_width = 512
                    image_height = 512

                slug = get_diving_center_slug(center)
                # Check for mismatched/missing slug and return 301 Redirect for canonicalization
                requested_slug = parts[2] if len(parts) >= 3 else ""
                if requested_slug != slug:
                    redirect_path = (
                        f"/diving-centers/{center.id}/{slug}"
                        if slug
                        else f"/diving-centers/{center.id}"
                    )
                    qs = (
                        f"?{request.url.query}" if request and request.url.query else ""
                    )
                    return RedirectResponse(
                        url=f"{base_url}{redirect_path}{qs}", status_code=301
                    )

                detail_path = (
                    f"/diving-centers/{center.id}/{slug}"
                    if slug
                    else f"/diving-centers/{center.id}"
                )
                location_parts = [center.city or center.region, center.country]
                location_suffix = ", ".join(filter(None, location_parts))
                page_title = f"Divemap - {center.name}"
                if location_suffix:
                    page_title += f" - {location_suffix}"

                main_content = render_diving_center_main(center)
                description = diving_center_meta_description(center)
                json_ld = diving_center_schema(base_url, detail_path, center)
                canonical = f"{base_url}{detail_path}"

        elif parts[0] == "dive-routes":
            if len(parts) == 1:
                # Dive Routes Listing
                routes = (
                    db.query(DiveRoute)
                    .filter(DiveRoute.deleted_at.is_(None))
                    .options(joinedload(DiveRoute.dive_site))
                    .limit(100)
                    .all()
                )
                route_links = []
                for r in routes:
                    slug = slugify(r.name)
                    link_path = (
                        f"/dive-routes/{r.id}/{slug}"
                        if slug
                        else f"/dive-routes/{r.id}"
                    )
                    route_links.append((r.name, link_path))

                page_title = "Divemap - Dive Routes"
                description = "Explore underwater navigation routes and paths shared by the Divemap community."
                canonical = f"{base_url}/dive-routes"
                main_content = render_listing_main(
                    "Dive Routes",
                    "Underwater navigation paths and routes for dive sites.",
                    route_links,
                )
            else:
                # Dive Route Detail
                try:
                    route_id_str = re.sub(r"\D", "", parts[1])
                    route_id = int(route_id_str)
                except ValueError:
                    raise HTTPException(status_code=404, detail="Invalid Dive Route ID")

                route = (
                    db.query(DiveRoute)
                    .filter(DiveRoute.id == route_id, DiveRoute.deleted_at.is_(None))
                    .options(joinedload(DiveRoute.dive_site))
                    .first()
                )
                if not route:
                    raise HTTPException(status_code=404, detail="Dive Route not found")

                slug = slugify(route.name)
                # Check for mismatched/missing slug and return 301 Redirect for canonicalization
                requested_slug = parts[2] if len(parts) >= 3 else ""
                if requested_slug != slug:
                    redirect_path = (
                        f"/dive-routes/{route.id}/{slug}"
                        if slug
                        else f"/dive-routes/{route.id}"
                    )
                    qs = (
                        f"?{request.url.query}" if request and request.url.query else ""
                    )
                    return RedirectResponse(
                        url=f"{base_url}{redirect_path}{qs}", status_code=301
                    )

                detail_path = (
                    f"/dive-routes/{route.id}/{slug}"
                    if slug
                    else f"/dive-routes/{route.id}"
                )
                page_title = f"Divemap - {route.name}"

                main_content = render_dive_route_main(
                    route, get_dive_site_slug=get_dive_site_slug
                )
                description = dive_route_meta_description(route)
                json_ld = dive_route_schema(base_url, detail_path, route)
                canonical = f"{base_url}{detail_path}"

        elif parts[0] == "dives":
            if len(parts) == 1:
                # Faceted search on dive logs: mark noindex only for known facet keys
                if request and any(k in DIVES_FACET_KEYS for k in request.query_params):
                    noindex = True

                # Dive Log directory listing
                dives = (
                    db.query(Dive)
                    .join(User, Dive.user_id == User.id)
                    .filter(
                        Dive.is_private == False,
                        User.enabled == True,
                        User.deleted_at.is_(None),
                    )
                    .options(joinedload(Dive.user), joinedload(Dive.dive_site))
                    .order_by(Dive.id.desc())
                    .limit(100)
                    .all()
                )
                dive_links = []
                for d in dives:
                    diver = d.user.username if d.user else "Diver"
                    site_name = d.dive_site.name if d.dive_site else "Unknown Site"
                    label = f"{diver}'s dive at {site_name}"
                    slug = slugify(d.name or f"dive-by-{diver}")
                    link_path = f"/dives/{d.id}/{slug}" if slug else f"/dives/{d.id}"
                    dive_links.append((label, link_path))

                page_title = "Divemap - Dive Log"
                description = "Browse public scuba diving logs, profiles, and dive activities shared by the Divemap community."
                canonical = f"{base_url}/dives"
                main_content = render_listing_main(
                    "Dive Log",
                    "Explore recent diving activities and public logbooks shared by the community.",
                    dive_links,
                )
            else:
                # Public Dive Detail
                try:
                    dive_id_str = re.sub(r"\D", "", parts[1])
                    dive_id = int(dive_id_str)
                except ValueError:
                    raise HTTPException(status_code=404, detail="Invalid Dive ID")

                # Query dive only if associated with active, non-deleted users
                dive = (
                    db.query(Dive)
                    .join(User, Dive.user_id == User.id)
                    .filter(
                        Dive.id == dive_id,
                        Dive.is_private == False,
                        User.enabled == True,
                        User.deleted_at.is_(None),
                    )
                    .options(
                        joinedload(Dive.user),
                        joinedload(Dive.dive_site),
                        joinedload(Dive.media),
                    )
                    .first()
                )
                if not dive:
                    raise HTTPException(status_code=404, detail="Dive not found")

                # Extract a random photo media URL if available
                photos = (
                    [m for m in dive.media if m.media_type == MediaType.photo]
                    if dive.media
                    else []
                )
                if photos:
                    photo_media = random.choice(photos)
                    # Order of preference: thumbnail, if it doesn't exist then medium, if it doesn't exist then original
                    if photo_media.thumbnail_url:
                        preview_path = photo_media.thumbnail_url
                        image_width = 400
                        image_height = 400
                    elif photo_media.medium_url:
                        preview_path = photo_media.medium_url
                        image_width = 1200
                        image_height = 1200
                    else:
                        preview_path = photo_media.url
                        image_width = None
                        image_height = None

                    image_url = resolve_seo_image_url(preview_path, base_url)
                    image_type = get_image_mime_type(image_url)

                diver = dive.user.username if dive.user else "Diver"
                site_name = dive.dive_site.name if dive.dive_site else "Unknown Site"
                page_title = f"Divemap - {diver}'s dive at {site_name}"
                description = f"Read the log details of {diver}'s dive at {site_name}. Max depth: {format_depth(dive.max_depth) if dive.max_depth is not None else 'unknown'}m, bottom time: {dive.duration or 'unknown'} mins."

                slug = slugify(
                    dive.name
                    or (
                        dive.dive_site.name
                        if dive.dive_site
                        else (f"dive-by-{diver}" if diver else "dive")
                    )
                )
                # Check for mismatched/missing slug and return 301 Redirect for canonicalization
                requested_slug = parts[2] if len(parts) >= 3 else ""
                if requested_slug != slug:
                    redirect_path = (
                        f"/dives/{dive.id}/{slug}" if slug else f"/dives/{dive.id}"
                    )
                    qs = (
                        f"?{request.url.query}" if request and request.url.query else ""
                    )
                    return RedirectResponse(
                        url=f"{base_url}{redirect_path}{qs}", status_code=301
                    )

                detail_path = (
                    f"/dives/{dive.id}/{slug}" if slug else f"/dives/{dive.id}"
                )

                main_content = f"""<main class="seo-prerender">
                    <nav class="breadcrumbs">
                        <a href="/">Home</a> &rsaquo; 
                        <a href="/dives">Dive Log</a> &rsaquo; 
                        <span>{escape_text(dive.name or f"{diver}'s dive at {site_name}")}</span>
                    </nav>
                    <h1>{escape_text(diver)}'s dive at {escape_text(site_name)}</h1>
                    <p><strong>Title:</strong> {escape_text(dive.name or "Unnamed Dive")}</p>
                    <p><strong>Diver:</strong> <a href="/users/{escape_text(diver)}">{escape_text(diver)}</a></p>
                    <p><strong>Dive Site:</strong> {escape_text(site_name)}</p>
                    <p><strong>Max Depth:</strong> {escape_text(format_depth(dive.max_depth)) if dive.max_depth is not None else "Unknown"} m</p>
                    <p><strong>Duration:</strong> {escape_text(str(dive.duration)) if dive.duration is not None else "Unknown"} mins</p>
                    <p><strong>Notes:</strong> {escape_text(dive.dive_information or "No notes provided.")}</p>
                </main>"""
                canonical = f"{base_url}{detail_path}"

        elif parts[0] == "users":
            if len(parts) >= 2:
                username = parts[1]
                # Validate username structure (alphanumeric, underscores, hyphens only) to prevent malicious URL parsing
                if not re.match(r"^[a-zA-Z0-9_\-]+$", username):
                    raise HTTPException(
                        status_code=404, detail="Invalid username format"
                    )

                # Fetch only active, non-deleted users
                user = (
                    db.query(User)
                    .filter(
                        User.username == username,
                        User.enabled == True,
                        User.deleted_at.is_(None),
                    )
                    .first()
                )
                if not user:
                    raise HTTPException(status_code=404, detail="User not found")

                # Securely escape usernames and other user-controlled variables for display, but use raw for URLs
                raw_user = user.username
                escaped_user = escape_text(raw_user)

                if len(parts) == 2:
                    # User profile page
                    public_dives = (
                        db.query(Dive)
                        .options(joinedload(Dive.dive_site))
                        .filter(
                            Dive.user_id == user.id,
                            Dive.is_private == False,
                        )
                        .order_by(Dive.dive_date.desc())
                        .limit(6)
                        .all()
                    )
                    public_dive_count = (
                        db.query(Dive)
                        .filter(
                            Dive.user_id == user.id,
                            Dive.is_private == False,
                        )
                        .count()
                    )
                    ratings_count = (
                        db.query(SiteRating)
                        .filter(SiteRating.user_id == user.id)
                        .count()
                    )
                    certs = (
                        db.query(UserCertification)
                        .filter(UserCertification.user_id == user.id)
                        .limit(5)
                        .all()
                    )

                    total_dives = max(user.number_of_dives or 0, public_dive_count)
                    member_since = (
                        user.created_at.strftime("%B %Y")
                        if user.created_at
                        else "Unknown"
                    )

                    # Mark thin profiles with no user content as noindex to prevent canonical duplication
                    if (
                        public_dive_count == 0
                        and ratings_count == 0
                        and not certs
                        and (user.number_of_dives or 0) == 0
                    ):
                        noindex = True

                    page_title = f"Divemap - Diver {escaped_user}"
                    description = f"View {escaped_user}'s scuba diving profile, logged dives ({total_dives}), and community contributions on Divemap."

                    dives_html = ""
                    if public_dives:
                        dive_items = []
                        for d in public_dives:
                            d_slug = slugify(
                                d.name or (d.dive_site.name if d.dive_site else "dive")
                            )
                            site_name = (
                                d.dive_site.name if d.dive_site else "Unknown Site"
                            )
                            dive_title = d.name or f"Dive at {site_name}"
                            link_path = (
                                f"/dives/{d.id}/{d_slug}"
                                if d_slug
                                else f"/dives/{d.id}"
                            )
                            dive_date = f" ({d.dive_date})" if d.dive_date else ""
                            dive_items.append(
                                f'<li><a href="{link_path}">{escape_text(dive_title)}</a> · {escape_text(site_name)}{dive_date}</li>'
                            )
                        dives_html = f"""<section class="mt-4">
                            <h2>Recent Public Dive Logs</h2>
                            <ul>{"".join(dive_items)}</ul>
                        </section>"""

                    certs_html = ""
                    if certs:
                        cert_items = [
                            f"<li>{escape_text(c.certification_level or c.agency or 'Certification')}</li>"
                            for c in certs
                        ]
                        certs_html = f"""<section class="mt-4">
                            <h2>Certifications</h2>
                            <ul>{"".join(cert_items)}</ul>
                        </section>"""

                    main_content = f"""<main class="seo-prerender">
                        <h1>Diver Profile: {escaped_user}</h1>
                        <p>Diver profile on Divemap with <strong>{total_dives} logged dives</strong> and <strong>{ratings_count} dive site reviews</strong>. Member since {member_since}.</p>
                        {dives_html}
                        {certs_html}
                        <nav class="mt-6">
                            <a href="/users/{raw_user}/analytics">Analytics Dashboard</a> · 
                            <a href="/dive-sites">Browse Dive Sites</a> · 
                            <a href="/dives">Explore Community Dives</a>
                        </nav>
                    </main>"""
                    canonical = f"{base_url}/users/{raw_user}"

                elif len(parts) == 3 and parts[2] == "analytics":
                    # User analytics - user dashboard utility, marked noindex to consolidate canonical to profile
                    noindex = True
                    page_title = f"Divemap - {escaped_user}'s Diving Analytics"
                    description = f"Explore public diving metrics, depth distributions, and gas analytics for {escaped_user}."
                    main_content = f"""<main class="seo-prerender">
                        <h1>Diving Analytics: {escaped_user}</h1>
                        <p>Advanced statistical depth and gas calculations for diver {escaped_user}.</p>
                        <nav>
                            <a href="/users/{raw_user}">Back to Profile</a>
                        </nav>
                    </main>"""
                    canonical = f"{base_url}/users/{raw_user}/analytics"

                elif len(parts) >= 4 and parts[2] == "lists":
                    list_id_str = parts[3]
                    try:
                        list_id = int(list_id_str)
                    except ValueError:
                        raise HTTPException(status_code=404, detail="Invalid List ID")

                    page_title = f"Divemap - {escaped_user}'s Dive Site List"
                    description = f"Browse the custom dive site collection curated by {escaped_user} on Divemap."
                    main_content = f"""<main class="seo-prerender">
                        <h1>Custom Dive Site Collection</h1>
                        <p>A curated collection of scuba diving locations compiled by user {escaped_user}.</p>
                        <nav>
                            <a href="/users/{raw_user}">Back to Profile</a> · 
                            <a href="/dive-sites">Browse All Sites</a>
                        </nav>
                    </main>"""
                    canonical = f"{base_url}/users/{raw_user}/lists/{list_id}"
                else:
                    raise HTTPException(status_code=404, detail="Page not found")
            else:
                raise HTTPException(status_code=404, detail="Page not found")

        elif parts[0] == "resources":
            if len(parts) == 1:
                page_title = "Divemap - Resources"
                description = "Access helpful diving resources, organizations, and planning tools."
                main_content = """<main class="seo-prerender">
                    <h1>Diving Resources</h1>
                    <p>Explore our compiled databases of global diving organizations, system tags, and digital planning calculators.</p>
                    <ul>
                        <li><a href="/resources/tags">Diving Tags</a></li>
                        <li><a href="/resources/diving-organizations">Diving Organizations</a></li>
                        <li><a href="/resources/tools/mod">Max Depth (MOD) Planning Calculator</a></li>
                        <li><a href="/resources/tools/bestmix">Nitrox Best Mix Planning Calculator</a></li>
                    </ul>
                </main>"""
                canonical = f"{base_url}/resources"

            elif len(parts) >= 2 and parts[1] == "tags":
                page_title = "Divemap - Diving Tags"
                description = "Browse official community tags used to categorize dive sites and marine life."
                main_content = """<main class="seo-prerender">
                    <h1>Diving Tags</h1>
                    <p>System-wide taxonomy for categorizing dive sites based on attributes, access difficulty, and marine life characteristics.</p>
                    <nav>
                        <a href="/resources">Back to Resources</a>
                    </nav>
                </main>"""
                canonical = f"{base_url}/resources/tags"

            elif len(parts) >= 2 and parts[1] == "diving-organizations":
                if len(parts) == 2:
                    orgs = db.query(DivingOrganization).all()
                    org_links = []
                    for o in orgs:
                        org_slug = o.acronym.lower() if o.acronym else slugify(o.name)
                        org_links.append(
                            (o.name, f"/resources/diving-organizations/{org_slug}")
                        )

                    page_title = "Divemap - Diving Organizations"
                    description = "Directory of international scuba diving training organizations and certification bodies."
                    main_content = render_listing_main(
                        "Diving Organizations",
                        "Directory of international scuba diving training and certification agencies.",
                        org_links,
                    )
                    canonical = f"{base_url}/resources/diving-organizations"

                elif len(parts) == 3:
                    # /resources/diving-organizations/:orgSlug
                    from app.routers.diving_organizations import get_org_by_id_or_name

                    org = get_org_by_id_or_name(db, parts[2])
                    if not org:
                        raise HTTPException(
                            status_code=404, detail="Diving organization not found"
                        )
                    org_slug = org.acronym.lower() if org.acronym else slugify(org.name)
                    page_title = f"{org.acronym or org.name} Scuba Certifications & Progression Roadmap | Divemap"
                    description = (
                        org.description
                        or f"Explore scuba certifications, operational limits, and course progression pathways for {org.name}."
                    )
                    canonical = f"{base_url}/resources/diving-organizations/{org_slug}"

                    cert_items = []
                    for c in org.certification_levels:
                        if (c.status or "active") == "active" and c.slug:
                            c_depth = c.max_depth or (
                                f"{c.max_depth_meters}m"
                                if c.max_depth_meters
                                else "Standard depth"
                            )
                            c_gases = c.gases or c.bottom_gas_type or "Air"
                            cert_items.append(
                                f'<li><a href="/resources/diving-organizations/{org_slug}/certifications/{c.slug}"><strong>{escape_text(c.name)}</strong></a> — {escape_text(c_depth)}, {escape_text(c_gases)}</li>'
                            )

                    escaped_org_name = escape_text(org.name)
                    escaped_acronym = escape_text(org.acronym or "")
                    escaped_desc = escape_text(
                        org.description
                        or "Scuba diving training agency curriculum and certification levels."
                    )

                    main_content = f"""<main class="seo-prerender">
                        <h1>{escaped_org_name} ({escaped_acronym})</h1>
                        <p>{escaped_desc}</p>
                        <section>
                            <h2>Offered Certifications & Progression</h2>
                            <ul>
                                {"".join(cert_items)}
                            </ul>
                        </section>
                        <nav><a href="/resources/diving-organizations">Back to Diving Organizations</a></nav>
                    </main>"""

                    json_ld = {
                        "@context": "https://schema.org",
                        "@type": "Organization",
                        "name": org.name,
                        "alternateName": org.acronym,
                        "url": canonical,
                        "description": org.description,
                    }
                    if org.logo_url:
                        json_ld["logo"] = org.logo_url
                    if org.website:
                        json_ld["sameAs"] = [org.website]

                elif len(parts) >= 5 and parts[3] == "certifications":
                    # /resources/diving-organizations/:orgSlug/certifications/:certSlug
                    from app.routers.diving_organizations import (
                        get_cert_by_slug_or_id,
                        get_org_by_id_or_name,
                    )

                    org = get_org_by_id_or_name(db, parts[2])
                    if not org:
                        raise HTTPException(
                            status_code=404, detail="Diving organization not found"
                        )
                    cert = get_cert_by_slug_or_id(db, org.id, parts[4], eager_load=True)
                    if not cert:
                        raise HTTPException(
                            status_code=404, detail="Certification level not found"
                        )

                    org_slug = org.acronym.lower() if org.acronym else slugify(org.name)
                    canonical = f"{base_url}/resources/diving-organizations/{org_slug}/certifications/{cert.slug}"
                    page_title = f"{org.acronym or org.name} {cert.name} Specification & Requirements | Divemap"
                    depth_display = cert.max_depth or (
                        f"{cert.max_depth_meters}m"
                        if cert.max_depth_meters
                        else "Standard depth"
                    )
                    description = (
                        f"Technical specifications, depth limits ({depth_display}), "
                        f"gases ({cert.gases or cert.bottom_gas_type or 'Air'}), and prerequisites for {org.acronym or org.name} {cert.name}."
                    )

                    escaped_name = escape_text(cert.name)
                    escaped_org = escape_text(org.acronym or org.name)
                    escaped_depth = escape_text(depth_display)
                    escaped_deco = escape_text(
                        cert.deco_time_limit or cert.deco_regime or "No decompression"
                    )
                    escaped_gases = escape_text(
                        cert.gases or cert.bottom_gas_type or "Air"
                    )
                    escaped_rig = escape_text(
                        cert.mandatory_rig or cert.tanks or "Standard rig"
                    )
                    escaped_prereqs = escape_text(
                        cert.prerequisites
                        or f"Min age {cert.min_age}, {cert.min_logged_dives} logged dives."
                    )
                    escaped_summary = escape_text(
                        cert.course_summary
                        or cert.dive_center_notes
                        or "Comprehensive scuba diver training and skill development."
                    )
                    escaped_duration = escape_text(
                        cert.course_duration or "2 to 3 Days"
                    )
                    training_dives_item = (
                        f"<li><strong>Required Training Dives:</strong> {cert.min_training_dives} in-water dives</li>"
                        if cert.min_training_dives > 0
                        else ""
                    )
                    classroom_item = (
                        f"<li><strong>Classroom & Theory:</strong> {cert.classroom_hours} hours instruction</li>"
                        if cert.classroom_hours
                        else ""
                    )

                    main_content = f"""<main class="seo-prerender">
                        <nav><a href="/resources/diving-organizations/{org_slug}">{escape_text(org.name)}</a> &gt; {escaped_name}</nav>
                        <h1>{escaped_org} {escaped_name}</h1>
                        <section>
                            <h2>Course Overview & Training Objectives</h2>
                            <p>{escaped_summary}</p>
                        </section>
                        <section>
                            <h2>Operational Envelope</h2>
                            <ul>
                                <li><strong>Max Depth:</strong> {escaped_depth}</li>
                                <li><strong>Decompression:</strong> {escaped_deco}</li>
                                <li><strong>Breathing Gases:</strong> {escaped_gases}</li>
                                <li><strong>Equipment Rig:</strong> {escaped_rig}</li>
                            </ul>
                        </section>
                        <section>
                            <h2>Course Structure & Training Requirements</h2>
                            <ul>
                                <li><strong>Course Duration:</strong> {escaped_duration}</li>
                                {training_dives_item}
                                {classroom_item}
                            </ul>
                        </section>
                        <section>
                            <h2>Entry Gates & Prerequisites</h2>
                            <p>{escaped_prereqs}</p>
                        </section>
                    </main>"""

                    json_ld = {
                        "@context": "https://schema.org",
                        "@type": ["Course", "EducationalOccupationalCredential"],
                        "name": f"{org.acronym or org.name} {cert.name}",
                        "description": cert.course_summary
                        or cert.prerequisites
                        or f"{cert.name} certification by {org.name}",
                        "provider": {
                            "@type": "Organization",
                            "name": org.name,
                            "url": f"{base_url}/resources/diving-organizations/{org_slug}",
                        },
                        "url": canonical,
                        "credentialCategory": cert.category,
                        "timeRequired": cert.course_duration or "P3D",
                    }
                else:
                    raise HTTPException(status_code=404, detail="Page not found")

            elif (
                len(parts) >= 3
                and parts[1] == "certifications"
                and parts[2] == "compare"
            ):
                page_title = "Compare Scuba Diving Certifications | Divemap"
                description = "Side-by-side technical comparison of operational depth limits, decompression regimes, breathing gases, and equipment configurations across international diving agencies."
                canonical = f"{base_url}/resources/certifications/compare"
                main_content = """<main class="seo-prerender">
                    <nav><a href="/resources/diving-organizations">Diving Organizations</a> &gt; Cross-Agency Comparison</nav>
                    <h1>Compare Scuba Diving Certifications</h1>
                    <p>Side-by-side technical comparison of operational depth limits, decompression regimes, breathing gases, and equipment configurations across international diving agencies.</p>
                </main>"""
                json_ld = {
                    "@context": "https://schema.org",
                    "@type": "WebPage",
                    "name": page_title,
                    "description": description,
                    "url": canonical,
                }

            elif len(parts) >= 3 and parts[1] == "tools":
                tool_id = parts[2]
                page_title = f"Divemap - Scuba Calculator: {tool_id.upper()}"
                description = f"Interactive dive planning calculator for {tool_id.upper()} calculations."
                main_content = f"""<main class="seo-prerender">
                    <h1>Scuba Calculator: {tool_id.upper()}</h1>
                    <p>Digital planning tool for estimating diving limits, depths, and gas mixtures.</p>
                    <nav>
                        <a href="/resources">Back to Resources</a>
                    </nav>
                </main>"""
                canonical = f"{base_url}/resources/tools/{tool_id}"
            else:
                raise HTTPException(status_code=404, detail="Page not found")

        elif parts[0] in ("about", "help", "privacy"):
            # Static Pages
            page_name = parts[0].capitalize()
            page_title = f"Divemap - {page_name}"
            canonical = f"{base_url}/{parts[0]}"

            if parts[0] == "about":
                description = "About Divemap — the ultimate scuba diving platform to discover, rate, and share dive sites."
                main_content = """<main class="seo-prerender">
                    <h1>About Divemap</h1>
                    <p>Divemap is a comprehensive, community-driven platform for scuba divers worldwide.</p>
                    <p>Our mission is to map every dive site, diving center, and underwater path across the globe, allowing divers of all levels to safely explore, rate, and log their underwater adventures.</p>
                </main>"""
            elif parts[0] == "help":
                description = "Help and Support for Divemap — FAQs, tutorials, and community guides."
                main_content = """<main class="seo-prerender">
                    <h1>Help & Support</h1>
                    <p>Need assistance with your Divemap account or logging a dive?</p>
                    <p>Browse our frequently asked questions, user guides, and tutorials, or contact our support team directly.</p>
                </main>"""
            elif parts[0] == "privacy":
                description = "Privacy Policy for Divemap — how we protect and handle your personal data."
                main_content = """<main class="seo-prerender">
                    <h1>Privacy Policy</h1>
                    <p>Your privacy is of utmost importance to us.</p>
                    <p>We only collect data necessary to provide a safe, interactive community experience. We protect your logs and personal details in accordance with general data protection regulations.</p>
                </main>"""
        else:
            # Fallback 404 for unhandled paths
            raise HTTPException(status_code=404, detail="Page not found")

    except HTTPException as he:
        # Custom crawler-friendly 404 response
        page_title = "404 - Page Not Found"
        description = "The page you are looking for does not exist on Divemap."
        main_content = """<main class="seo-prerender">
            <h1>404 - Page Not Found</h1>
            <p>Sorry, the page you are looking for does not exist or has been moved.</p>
            <nav>
                <a href="/">Go to Homepage</a> · 
                <a href="/dive-sites">Browse Dive Sites</a> · 
                <a href="/diving-centers">Browse Diving Centers</a>
            </nav>
        </main>"""
        canonical = f"{base_url}/{clean_path}"

        template_html = await get_spa_template()
        html = render_seo_page(
            template_html,
            title=page_title,
            description=description,
            canonical=canonical,
            main_content=main_content,
            base_url=base_url,
            noindex=True,
        )
        return HTMLResponse(
            content=html, status_code=he.status_code, headers={"X-Prerendered": "404"}
        )

    template_html = await get_spa_template()
    html = render_seo_page(
        template_html,
        title=page_title,
        description=description,
        canonical=canonical,
        main_content=main_content,
        base_url=base_url,
        og_type="website",
        json_ld=json_ld,
        image_url=image_url,
        image_type=image_type,
        image_width=image_width,
        image_height=image_height,
        noindex=noindex,
    )

    return HTMLResponse(
        content=html,
        status_code=200,
        headers={
            "X-Prerendered": "1",
            "Cache-Control": "public, max-age=600, stale-while-revalidate=1200",
        },
    )
