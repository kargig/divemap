import os
import sys
import time
from datetime import UTC, datetime

import boto3
from botocore.exceptions import ClientError

# Ensure backend directory is in path
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.append(current_dir)

from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload, selectinload

from app.database import SessionLocal
from app.models import (
    CenterDiveSite,
    Dive,
    DiveRoute,
    DiveSite,
    DiveSiteTag,
    DivingCenter,
    DivingOrganization,
    ParsedDiveTrip,
    User,
)
from app.seo_geo import (
    distinct_approved_countries,
    distinct_approved_regions_by_country,
    geo_hub_path,
    query_public_dives,
    query_substantial_public_lists,
)

# R2 Configuration
R2_ACCOUNT_ID = os.getenv("R2_ACCOUNT_ID")
R2_ACCESS_KEY_ID = os.getenv("R2_ACCESS_KEY_ID")
R2_SECRET_ACCESS_KEY = os.getenv("R2_SECRET_ACCESS_KEY")
R2_BUCKET_NAME = os.getenv("R2_BUCKET_NAME")

OUTPUT_DIR = os.path.join(current_dir, "llm_content")
REQUIRED_FILES = [
    "dive-sites.md",
    "dive-routes.md",
    "diving-centers.md",
    "dives.md",
    "llms.txt",
    "sitemap.xml",
    "sitemap-core.xml",
    "sitemap-dive-sites.xml",
    "sitemap-diving-centers.xml",
    "sitemap-routes.xml",
    "sitemap-organizations.xml",
    "robots.txt",
]
CANONICAL_BASE_URL = os.getenv("CANONICAL_BASE_URL", "https://divemap.blue")

from app.utils import (
    generate_clean_slug,
    get_dive_site_slug,
    get_dive_slug,
    get_diving_center_slug,
    slugify,
)

__all__ = [
    "generate_clean_slug",
    "get_dive_site_slug",
    "get_dive_slug",
    "get_diving_center_slug",
    "slugify",
]



def get_r2_client():
    if R2_ACCOUNT_ID and R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY and R2_BUCKET_NAME:
        try:
            return boto3.client(
                "s3",
                endpoint_url=f"https://{R2_ACCOUNT_ID}.r2.cloudflarestorage.com",
                aws_access_key_id=R2_ACCESS_KEY_ID,
                aws_secret_access_key=R2_SECRET_ACCESS_KEY,
                region_name="auto",
            )
        except Exception as e:
            print(f"⚠️ Failed to create R2 client: {e}")
    return None


def check_r2_freshness(client):
    """Check if llms.txt exists on R2 and is less than 24 hours old."""
    try:
        response = client.head_object(Bucket=R2_BUCKET_NAME, Key="llm_content/llms.txt")
        last_modified = response["LastModified"].timestamp()
        age_seconds = time.time() - last_modified

        if age_seconds < 86400:
            print(
                f"✅ R2 content is fresh ({age_seconds / 3600:.1f} hours old). Skipping generation."
            )
            return True
        else:
            print(
                f"R2 content is stale ({age_seconds / 3600:.1f} hours old). Regenerating..."
            )
            return False
    except ClientError:
        print("Content not found in R2. Generating...")
        return False


def upload_to_r2(client, filename, content):
    """Upload content string to R2."""
    try:
        content_type = "text/plain"
        if filename.endswith(".md"):
            content_type = "text/markdown"
        elif filename.endswith(".xml"):
            content_type = "application/xml"

        client.put_object(
            Bucket=R2_BUCKET_NAME,
            Key=f"llm_content/{filename}",
            Body=content.encode("utf-8"),
            ContentType=content_type,
        )
        print(f"⬆️ Uploaded {filename} to R2")
    except Exception as e:
        print(f"⚠️ Failed to upload {filename} to R2: {e}")


def should_generate_local():
    """Fallback local check."""
    # Check if all files exist
    for filename in REQUIRED_FILES:
        if not os.path.exists(os.path.join(OUTPUT_DIR, filename)):
            return True

    # Check age of llms.txt
    llms_txt_path = os.path.join(OUTPUT_DIR, "llms.txt")
    mtime = os.path.getmtime(llms_txt_path)
    age_seconds = time.time() - mtime

    if age_seconds < 86400:
        print(
            f"Skipping generation: Local content is recent ({age_seconds / 3600:.1f} hours old)."
        )
        return False
    return True


def download_from_r2(client):
    """Download all required files from R2 to local directory."""
    print("⬇️ Downloading LLM content from R2...")
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    success = True
    for filename in REQUIRED_FILES:
        try:
            client.download_file(
                Bucket=R2_BUCKET_NAME,
                Key=f"llm_content/{filename}",
                Filename=os.path.join(OUTPUT_DIR, filename),
            )
        except Exception as e:
            print(f"⚠️ Failed to download {filename}: {e}")
            success = False

    if success:
        print(f"✅ All content downloaded to {OUTPUT_DIR}.")
    return success


def generate_content(db: Session, r2_client=None):
    BASE_URL = CANONICAL_BASE_URL.rstrip("/")

    # License notice embedded in all AI-facing generated content
    license_note = (
        f"Data license: ODbL 1.0 (structured data) and CC BY-SA 4.0 (descriptions, comments, and "
        f"photos). Attribution: © Divemap and its contributors, {BASE_URL}. Terms: {BASE_URL}/terms"
    )

    # Data gathering
    sites = (
        db.query(DiveSite)
        .filter(DiveSite.status == "approved", DiveSite.deleted_at.is_(None))
        .options(
            joinedload(DiveSite.difficulty),
            joinedload(DiveSite.ratings),
            selectinload(DiveSite.aliases),
            selectinload(DiveSite.tags).joinedload(DiveSiteTag.tag),
            selectinload(DiveSite.routes),
            selectinload(DiveSite.center_relationships).joinedload(
                CenterDiveSite.diving_center
            ),
        )
        .all()
    )
    routes = db.query(DiveRoute).filter(DiveRoute.deleted_at.is_(None)).all()
    centers = db.query(DivingCenter).all()
    # LLM markdown: all public logs (sitemap-dives.xml removed to protect crawl budget)
    dives = query_public_dives(db)

    # 1. Dive Sites
    content_sites = [
        f"# Dive Sites\n\n> Comprehensive registry of dive sites including GPS coordinates, depth profiles, difficulty, and marine life.\n\n> {license_note}\n\n"
    ]
    for site in sites:
        # Contextual Header: Name (Region, Country)
        location_suffix = []
        if site.region:
            location_suffix.append(site.region)
        if site.country:
            location_suffix.append(site.country)
        location_str = f" ({', '.join(location_suffix)})" if location_suffix else ""

        content_sites.append(f"## {site.name}{location_str}\n\n")

        # Canonical URL
        slug = get_dive_site_slug(site)
        url = (
            f"{BASE_URL}/dive-sites/{site.id}/{slug}"
            if slug
            else f"{BASE_URL}/dive-sites/{site.id}"
        )
        content_sites.append(f"**Link**: {url}\n")

        # Standardized Metadata Block (Bulleted for LLM readability)
        if site.latitude is not None and site.longitude is not None:
            content_sites.append(
                f"- **Coordinates**: {float(site.latitude):.6f}, {float(site.longitude):.6f}\n"
            )
        if site.max_depth:
            content_sites.append(f"- **Max Depth**: {site.max_depth}m\n")
        if site.difficulty:
            content_sites.append(f"- **Difficulty**: {site.difficulty.label}\n")
        if site.ratings:
            avg_score = sum(r.score for r in site.ratings) / len(site.ratings)
            content_sites.append(
                f"- **Rating**: {avg_score:.1f}/5 ({len(site.ratings)} reviews)\n"
            )
        if site.aliases:
            alias_list = [a.alias for a in site.aliases if getattr(a, "alias", None)]
            if alias_list:
                content_sites.append(f"- **Also Known As**: {', '.join(alias_list)}\n")
        if site.tags:
            tag_list = [
                t.tag.name
                for t in site.tags
                if getattr(t, "tag", None) and getattr(t.tag, "name", None)
            ]
            if tag_list:
                content_sites.append(f"- **Tags**: {', '.join(tag_list)}\n")

        # Description & Details
        if site.description:
            content_sites.append(f"\n{site.description}\n")

        if site.marine_life:
            content_sites.append(f"\n**Marine Life**:\n{site.marine_life}\n")

        if site.safety_information:
            content_sites.append(
                f"\n**Safety Information**:\n{site.safety_information}\n"
            )

        if site.access_instructions:
            content_sites.append(f"\n**Access**:\n{site.access_instructions}\n")

        if site.center_relationships:
            centers_list = [
                rel.diving_center
                for rel in site.center_relationships
                if getattr(rel, "diving_center", None)
            ]
            if centers_list:
                content_sites.append("\n**Associated Diving Centers**:\n")
                for center in centers_list:
                    c_slug = get_diving_center_slug(center)
                    c_url = (
                        f"{BASE_URL}/diving-centers/{center.id}/{c_slug}"
                        if c_slug
                        else f"{BASE_URL}/diving-centers/{center.id}"
                    )
                    c_loc = ", ".join(
                        filter(
                            None,
                            [
                                getattr(center, "city", None),
                                getattr(center, "country", None),
                            ],
                        )
                    )
                    extra = f" ({c_loc})" if c_loc else ""
                    content_sites.append(f"- [{center.name}]({c_url}){extra}\n")

        if site.routes:
            active_routes = [
                r for r in site.routes if not getattr(r, "deleted_at", None)
            ]
            if active_routes:
                content_sites.append("\n**Dive Routes**:\n")
                for route in active_routes:
                    r_slug = slugify(route.name) if getattr(route, "name", None) else ""
                    r_url = (
                        f"{BASE_URL}/dive-routes/{route.id}/{r_slug}"
                        if r_slug
                        else f"{BASE_URL}/dive-routes/{route.id}"
                    )
                    r_type = (
                        f" ({route.route_type.name})"
                        if getattr(route, "route_type", None)
                        and getattr(route.route_type, "name", None)
                        else ""
                    )
                    content_sites.append(
                        f"- [{route.name or f'Route #{route.id}'}]({r_url}){r_type}\n"
                    )

        content_sites.append("\n---\n\n")

    # 2. Dive Routes
    content_routes = [
        f"# Dive Routes\n\n> Specific underwater navigation paths and routes for dive sites.\n\n> {license_note}\n\n"
    ]
    for route in routes:
        content_routes.append(f"## {route.name}\n\n")

        slug = slugify(route.name)
        url = (
            f"{BASE_URL}/dive-routes/{route.id}/{slug}"
            if slug
            else f"{BASE_URL}/dive-routes/{route.id}"
        )
        content_routes.append(f"**Link**: {url}\n")

        if route.dive_site:
            content_routes.append(f"- **Dive Site**: {route.dive_site.name}\n")
        content_routes.append(
            f"- **Type**: {route.route_type.name if route.route_type else 'Unknown'}\n\n"
        )

        if route.description:
            content_routes.append(f"{route.description}\n\n")
        content_routes.append("---\n\n")

    # 3. Diving Centers
    content_centers = [
        f"# Diving Centers\n\n> Directory of professional diving centers, schools, and shops.\n\n> {license_note}\n\n"
    ]
    for center in centers:
        # Contextual Header: Name (City/Region, Country)
        location_suffix = []
        if center.city:
            location_suffix.append(center.city)
        elif center.region:
            location_suffix.append(center.region)
        if center.country:
            location_suffix.append(center.country)
        location_str = f" ({', '.join(location_suffix)})" if location_suffix else ""

        content_centers.append(f"## {center.name}{location_str}\n\n")

        # Canonical URL
        slug = get_diving_center_slug(center)
        url = (
            f"{BASE_URL}/diving-centers/{center.id}/{slug}"
            if slug
            else f"{BASE_URL}/diving-centers/{center.id}"
        )
        content_centers.append(f"**Link**: {url}\n")

        if center.address:
            content_centers.append(f"- **Address**: {center.address}\n")
        if center.website:
            content_centers.append(f"- **Website**: {center.website}\n")

        if center.description:
            content_centers.append(f"\n{center.description}\n")

        content_centers.append("\n---\n\n")

    # 4. Public Dives
    content_dives = [
        f"# Public Dive Logs\n\n> Collection of recent public dive logs sharing conditions, visibility, and user ratings.\n\n> {license_note}\n\n"
    ]
    for dive in dives:
        title = dive.name if dive.name else "Dive Log"
        date_str = (
            dive.dive_date.strftime("%Y-%m-%d") if dive.dive_date else "Unknown Date"
        )

        content_dives.append(f"## {title} - {date_str}\n\n")

        if dive.dive_site:
            content_dives.append(f"**Site**: {dive.dive_site.name}\n")
        if dive.user_rating:
            content_dives.append(f"**Rating**: {dive.user_rating}/5\n")
        if dive.dive_information:
            content_dives.append(f"\n{dive.dive_information}\n")
        content_dives.append("---\n\n")

    # 5. llms.txt
    content_llms = [
        "# Divemap Knowledge Base\n\n",
        "> Divemap is a platform for discovering, logging, and reviewing scuba dive sites and centers.\n\n",
        "## Data License\n",
        "Divemap's structured data (dive sites, diving centers, routes, public dive observations, "
        "shared lists, and trips) is open under the [Open Database License (ODbL) 1.0]"
        "(https://opendatacommons.org/licenses/odbl/1-0/). Descriptions, comments, and photos are "
        "under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Commercial use is "
        "welcome with attribution: © Divemap and its contributors, "
        f"{BASE_URL}. Full terms: {BASE_URL}/terms\n\n",
        "## Capabilities\n",
        "- **Core Platform**: User Management (OAuth), Dive Sites CRUD, Dive Logging, and Interactive Maps using OpenLayers.\n",
        "- **Weather & Environment**: Real-time wind data overlay with intelligent dive site suitability recommendations based on weather conditions.\n",
        "- **Advanced Search**: Multi-criteria search (name, difficulty, location, tags) and wind-based suitability filtering.\n",
        "- **Newsletter System**: AI-powered parsing of newsletters to extract dive trips, match diving centers, and link dive sites automatically.\n",
        "- **Professional Network**: Management of global diving organizations (PADI, SSI, GUE, etc.) and comprehensive tracking of user certifications.\n",
        "- **Diving Calculators**: Suite of tools including Best Mix, Gas Planning, MOD, SAC Rate, ICD, and Weight estimation. Powered by a high-precision physics engine.\n",
        "- **Mobile Experience**: Progressive Web App (PWA) support with offline capabilities and touch-optimized tools for field use.\n",
        "- **Calculators & Tools**: Geographic distance calculations using the Haversine formula and user location integration with manual fallback.\n",
        "- **Admin Dashboard**: Real-time platform statistics, health monitoring, RBAC, and bulk management operations.\n",
        "- **Tech Stack**: React Frontend, FastAPI Backend (Python), MySQL Database, and Cloudflare R2 Storage.\n\n",
        "## Core Databases\n",
        "- [Dive Sites](/dive-sites.md): Comprehensive registry of dive sites including GPS coordinates, max depth, difficulty levels, and marine life observations.\n",
        "- [Diving Centers](/diving-centers.md): Directory of dive shops and schools, including location services and contact information.\n\n",
        "## Dive Data\n",
        "- [Dive Routes](/dive-routes.md): Specific underwater paths and navigation routes for selected sites.\n",
        "- [Public Dive Logs](/dives.md): Collection of public dive logs sharing visibility conditions, water temperature, and user ratings.\n\n",
        "## Documentation & Resources\n",
        "- [API Documentation](/docs): OpenAPI specification and interactive API documentation.\n",
        "- [About Divemap](/about): Project mission, team, and contact information.\n",
        "- [Help Center](/help): Guides and FAQs for using the Divemap platform.\n",
        "- [Privacy Policy](/privacy): Data handling and user privacy guidelines.\n",
        "- [Changelog](/changelog): Recent updates and feature releases.\n",
        "- [GitHub Repository](https://github.com/kargig/divemap): Source code, issue tracker, and contribution guidelines.\n\n",
        "## Platform Features\n",
        "- [Leaderboard](/leaderboard): Ranking of active divers based on logged dives.\n",
        "- [Interactive Map](/map): Global map view of all registered dive sites and centers.\n",
        "- [Diving Organizations](/resources/diving-organizations): Directory of recognized scuba certification agencies.\n\n",
        "## Diving Tools & Calculators\n",
        "- [MOD Calculator](/resources/tools/mod): Maximum Operating Depth calculator for nitrox/trimix.\n",
        "- [Best Mix Calculator](/resources/tools/best-mix): Determine the optimal gas mix for a target depth.\n",
        "- [SAC Rate Calculator](/resources/tools/sac): Surface Air Consumption rate calculator.\n",
        "- [Gas Planning](/resources/tools/gas-planning): Advanced gas consumption and turn pressure planning.\n",
        "- [Min Gas (Rock Bottom)](/resources/tools/min-gas): Calculate emergency reserve gas requirements.\n",
        "- [ICD Check](/resources/tools/icd): Isobaric Counter Diffusion safety check for trimix.\n",
        "- [Gas Fill Price](/resources/tools/gas-fill): Cost estimation for nitrox and trimix fills.\n",
        "- [Tank Buoyancy](/resources/tools/buoyancy): Calculate tank weight characteristics in water.\n",
        "- [Weight Calculator](/resources/tools/weight): Estimate required lead based on exposure protection.\n",
    ]

    # 6. Tiered Sitemaps (Sitemap Index & Child Sitemaps)
    # Only emit <lastmod> when a real updated_at timestamp exists; stamping `now`
    # on every regeneration causes Google to distrust lastmod across the site.
    def _to_utc_naive(dt: datetime) -> datetime:
        if dt.tzinfo is not None:
            return dt.astimezone(UTC).replace(tzinfo=None)
        return dt

    def _fmt_lastmod(dt: datetime | None) -> str | None:
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ") if dt else None

    def _max_dt(values) -> datetime | None:
        best: datetime | None = None
        for val in values:
            if val is None:
                continue
            normalized = _to_utc_naive(val)
            if best is None or normalized > best:
                best = normalized
        return best

    def _url_entry(
        loc: str, lastmod: str | None, changefreq: str, priority: str
    ) -> str:
        lastmod_line = f"    <lastmod>{lastmod}</lastmod>\n" if lastmod else ""
        return (
            f"  <url>\n    <loc>{loc}</loc>\n{lastmod_line}"
            f"    <changefreq>{changefreq}</changefreq>\n    <priority>{priority}</priority>\n  </url>"
        )

    def _urlset_xml(entries: list[str]) -> str:
        return "\n".join([
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
            *entries,
            "</urlset>",
        ])

    def _sitemap_index_xml(sitemaps: list[tuple[str, str | None]]) -> str:
        entries = []
        for loc, lastmod in sitemaps:
            lastmod_line = f"    <lastmod>{lastmod}</lastmod>\n" if lastmod else ""
            entries.append(f"  <sitemap>\n    <loc>{loc}</loc>\n{lastmod_line}  </sitemap>")
        return "\n".join([
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
            *entries,
            "</sitemapindex>",
        ])

    # Pre-fetch remaining sitemap collections so listing/index lastmod can use real updated_at
    trips = db.query(ParsedDiveTrip).all()
    orgs = db.query(DivingOrganization).all()

    sites_max = _max_dt(getattr(s, "updated_at", None) for s in sites)
    centers_max = _max_dt(getattr(c, "updated_at", None) for c in centers)
    routes_max = _max_dt(getattr(r, "updated_at", None) for r in routes)
    trips_max = _max_dt(getattr(t, "updated_at", None) for t in trips)
    orgs_max = _max_dt(getattr(o, "updated_at", None) for o in orgs)
    dives_max = _max_dt(getattr(d, "updated_at", None) for d in dives)
    home_max = _max_dt([sites_max, centers_max, routes_max, trips_max, orgs_max])

    # Compute real per-hub lastmod from the already-loaded approved dive sites
    hub_lastmod: dict[str, datetime] = {}
    for site in sites:
        site_dt = getattr(site, "updated_at", None)
        if not site_dt:
            continue
        norm_dt = _to_utc_naive(site_dt)
        for hub_path in (
            geo_hub_path(site.country),
            geo_hub_path(site.country, site.region) if site.region else None,
        ):
            if hub_path and (hub_path not in hub_lastmod or norm_dt > hub_lastmod[hub_path]):
                hub_lastmod[hub_path] = norm_dt

    core_entries: list[str] = []
    site_entries: list[str] = []
    center_entries: list[str] = []
    route_entries: list[str] = []
    org_entries: list[str] = []

    # High-value static hubs (no login/register — thin auth pages)
    high_priority_paths: list[tuple[str, datetime | None]] = [
        ("/", home_max),
        ("/about", None),
        ("/dive-sites", sites_max),
        ("/diving-centers", centers_max),
        ("/dives", dives_max),
        ("/dive-trips", trips_max),
        ("/dive-routes", routes_max),
        ("/help", None),
        ("/privacy", None),
        ("/terms", None),
    ]
    for path, path_dt in high_priority_paths:
        core_entries.append(
            _url_entry(f"{BASE_URL}{path}", _fmt_lastmod(path_dt), "daily", "0.9")
        )

    mid_priority_paths: list[tuple[str, datetime | None]] = [
        ("/map", sites_max),
        ("/leaderboard", None),
        ("/changelog", None),
        ("/resources/tags", None),
        ("/resources/diving-organizations", orgs_max),
        ("/resources/tools/mod", None),
        ("/resources/tools/best-mix", None),
        ("/resources/tools/sac", None),
        ("/resources/tools/gas-planning", None),
        ("/resources/tools/min-gas", None),
        ("/resources/tools/icd", None),
        ("/resources/tools/gas-fill", None),
        ("/resources/tools/buoyancy", None),
        ("/resources/tools/weight", None),
        ("/api-docs", None),
    ]
    for path, path_dt in mid_priority_paths:
        core_entries.append(
            _url_entry(f"{BASE_URL}{path}", _fmt_lastmod(path_dt), "weekly", "0.7")
        )

    # Help Center guides (dedicated subpaths for crawling and indexation)
    help_subpaths = [
        "/help/getting-started",
        "/help/global-map",
        "/help/directories",
        "/help/log-and-import",
        "/help/sites-and-media",
        "/help/tools-and-planning",
        "/help/community",
        "/help/business-portal",
    ]
    for path in help_subpaths:
        core_entries.append(_url_entry(f"{BASE_URL}{path}", None, "weekly", "0.8"))

    # Path-based geo hubs (never query-string country/region URLs)
    regions_by_country = distinct_approved_regions_by_country(db)
    for country in distinct_approved_countries(db):
        path = geo_hub_path(country)
        if path:
            core_entries.append(
                _url_entry(
                    f"{BASE_URL}{path}",
                    _fmt_lastmod(hub_lastmod.get(path)),
                    "weekly",
                    "0.85",
                )
            )
        for region in regions_by_country.get(country, []):
            rpath = geo_hub_path(country, region)
            if rpath:
                core_entries.append(
                    _url_entry(
                        f"{BASE_URL}{rpath}",
                        _fmt_lastmod(hub_lastmod.get(rpath)),
                        "weekly",
                        "0.85",
                    )
                )

    # Users - Only include public, active users with public content (avoid thin/duplicate profiles)
    users = (
        db.query(User)
        .filter(
            User.enabled == True,
            User.buddy_visibility == "public",
            User.deleted_at.is_(None),
            or_(
                User.dives.any(Dive.is_private == False),
                User.site_ratings.any(),
                User.certifications.any(),
                User.number_of_dives > 0,
            ),
        )
        .all()
    )
    users_max = _max_dt(getattr(u, "updated_at", None) for u in users)
    for user in users:
        url = f"{BASE_URL}/users/{user.username}"
        core_entries.append(
            _url_entry(url, _fmt_lastmod(getattr(user, "updated_at", None)), "weekly", "0.5")
        )

    # High-quality public curated lists only (non-empty; see seo_geo)
    curated_lists = query_substantial_public_lists(db)
    lists_max = _max_dt(getattr(lst, "updated_at", None) for lst in curated_lists)
    for lst in curated_lists:
        if not lst.items or len(lst.items) == 0:
            continue
        lastmod = _fmt_lastmod(getattr(lst, "updated_at", None))
        username = lst.user.username if lst.user else "unknown"
        url_slug = f"/{lst.slug}" if lst.slug else ""
        url = f"{BASE_URL}/users/{username}/lists/{lst.id}{url_slug}"
        core_entries.append(_url_entry(url, lastmod, "weekly", "0.6"))

    # Dive Sites
    for site in sites:
        lastmod = _fmt_lastmod(getattr(site, "updated_at", None))
        slug = get_dive_site_slug(site)
        url = (
            f"{BASE_URL}/dive-sites/{site.id}/{slug}"
            if slug
            else f"{BASE_URL}/dive-sites/{site.id}"
        )
        site_entries.append(_url_entry(url, lastmod, "weekly", "0.9"))

    # Diving Centers
    for center in centers:
        lastmod = _fmt_lastmod(getattr(center, "updated_at", None))
        slug = get_diving_center_slug(center)
        url = (
            f"{BASE_URL}/diving-centers/{center.id}/{slug}"
            if slug
            else f"{BASE_URL}/diving-centers/{center.id}"
        )
        center_entries.append(_url_entry(url, lastmod, "weekly", "0.9"))

    # Dive Routes
    for route in routes:
        lastmod = _fmt_lastmod(getattr(route, "updated_at", None))
        slug = slugify(route.name)
        url = (
            f"{BASE_URL}/dive-routes/{route.id}/{slug}"
            if slug
            else f"{BASE_URL}/dive-routes/{route.id}"
        )
        route_entries.append(_url_entry(url, lastmod, "monthly", "0.6"))

    # Dive Trips are omitted from sitemap-routes.xml because trip detail pages
    # require authentication (403 unauthenticated). Only the public /dive-trips
    # listing stays in sitemap-core.xml.

    # Diving Organizations & Certifications
    for org in orgs:
        lastmod = _fmt_lastmod(getattr(org, "updated_at", None))
        org_slug = org.acronym.lower() if org.acronym else slugify(org.name)
        url = f"{BASE_URL}/resources/diving-organizations/{org_slug}"
        org_entries.append(_url_entry(url, lastmod, "weekly", "0.8"))

        for cert in org.certification_levels:
            if (cert.status or "active") == "active" and cert.slug:
                cert_url = f"{BASE_URL}/resources/diving-organizations/{org_slug}/certifications/{cert.slug}"
                org_entries.append(_url_entry(cert_url, lastmod, "monthly", "0.7"))

    # Certification comparison main landing page (without parameterized comparison combinations)
    org_entries.append(
        _url_entry(
            f"{BASE_URL}/resources/certifications/compare",
            _fmt_lastmod(orgs_max),
            "monthly",
            "0.7",
        )
    )

    core_max = _max_dt([home_max, users_max, lists_max, dives_max])

    # Active child sitemaps included in the root index
    sub_sitemaps = [
        (f"{BASE_URL}/sitemap-core.xml", _fmt_lastmod(core_max)),
        (f"{BASE_URL}/sitemap-dive-sites.xml", _fmt_lastmod(sites_max)),
        (f"{BASE_URL}/sitemap-diving-centers.xml", _fmt_lastmod(centers_max)),
        (f"{BASE_URL}/sitemap-routes.xml", _fmt_lastmod(routes_max)),
        (f"{BASE_URL}/sitemap-organizations.xml", _fmt_lastmod(orgs_max)),
    ]

    sitemap_index_xml = _sitemap_index_xml(sub_sitemaps)

    robots_txt = [
        "# Divemap data is openly licensed: ODbL 1.0 for structured data, CC BY-SA 4.0 for text and photos.",
        f"# Terms: {BASE_URL}/terms. AI agents: markdown knowledge base at {BASE_URL}/llms.txt",
        f"Sitemap: {BASE_URL}/sitemap.xml",
        "",
        "User-agent: *",
        "Disallow: /admin/",
        "Disallow: /notifications",
        "Disallow: /book/",
        "Disallow: /bookings/",
        "Disallow: /manage/",
        "Disallow: /*?tab=media*",
        "Disallow: /*?dive_site_id=*",
        "Disallow: /*?username=*",
        "Disallow: /*?created_by_username=*",
        "Disallow: /*?search=*",
        "Allow: /",
        "",
        "User-agent: dotbot",
        "Crawl-delay: 10",
        "",
        "User-agent: AhrefsBot",
        "Crawl-delay: 10",
    ]

    files = {
        "dive-sites.md": "".join(content_sites),
        "dive-routes.md": "".join(content_routes),
        "diving-centers.md": "".join(content_centers),
        "dives.md": "".join(content_dives),
        "llms.txt": "".join(content_llms),
        "sitemap.xml": sitemap_index_xml,
        "sitemap-core.xml": _urlset_xml(core_entries),
        "sitemap-dive-sites.xml": _urlset_xml(site_entries),
        "sitemap-diving-centers.xml": _urlset_xml(center_entries),
        "sitemap-routes.xml": _urlset_xml(route_entries),
        "sitemap-organizations.xml": _urlset_xml(org_entries),
        "robots.txt": "\n".join(robots_txt),
    }

    # Always write to local directory (for serving via Nginx -> Backend proxy)
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    for fname, content in files.items():
        with open(os.path.join(OUTPUT_DIR, fname), "w", encoding="utf-8") as f:
            f.write(content)
    print(f"✅ All content written to {OUTPUT_DIR}.")

    # Optionally upload to R2
    if r2_client:
        for fname, content in files.items():
            upload_to_r2(r2_client, fname, content)
        print("✅ All content uploaded to R2.")

    return files


import argparse

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate LLM content for Divemap.")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force regeneration of content regardless of freshness.",
    )
    parser.add_argument(
        "--download-only",
        action="store_true",
        help="Download existing content from R2 without querying the database or uploading (for read-only standbys).",
    )
    args = parser.parse_args()

    r2 = get_r2_client()

    if args.download_only:
        if not r2:
            print("⚠️ R2 credentials not configured; cannot download content.")
            sys.exit(1)
        download_from_r2(r2)
        sys.exit(0)

    if not args.force:
        if r2:
            if check_r2_freshness(r2):
                download_from_r2(r2)
                sys.exit(0)
        else:
            # Local check
            if not should_generate_local():
                sys.exit(0)

    db = SessionLocal()
    try:
        generate_content(db, r2)
    except Exception as e:
        print(f"Error generating content: {e}")
        sys.exit(1)
    finally:
        db.close()
