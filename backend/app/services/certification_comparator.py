import logging

from sqlalchemy.orm import Session

from app.models import CertificationComparisonCache, CertificationLevel
from app.utils import slugify

logger = logging.getLogger(__name__)

DEPTH_FEET_MAP = {
    5: 16,
    6: 20,
    10: 33,
    12: 40,
    18: 60,
    20: 65,
    21: 70,
    30: 100,
    39: 130,
    40: 130,
    42: 140,
    45: 145,
    48: 160,
    50: 165,
    51: 170,
    60: 200,
    75: 245,
    100: 330,
}

TRACK_NAMES = {
    "recreational": "Recreational Core",
    "technical": "Technical Open Circuit",
    "ccr": "Rebreathers (CCR & SCR)",
    "overhead": "Overhead Environments",
    "sidemount": "Sidemount Diving",
    "foundations": "Foundations & Primers",
    "first_aid": "Emergency First Response (EFR)",
    "gas_blending": "Gas Blending & Service",
    "specialty": "Specialties & Skills",
    "professional": "Professional Leadership",
}


def format_certification_depth(
    max_depth: str | None, max_depth_meters: int | None
) -> str:
    """Format certification depth to always show both meters and feet consistently."""
    if not max_depth and not max_depth_meters:
        return "Standard"

    # If already formatted with feet e.g. "18m (60ft)"
    if max_depth and "ft" in max_depth.lower():
        return max_depth

    # If special non-depth indicator
    if max_depth and any(k in max_depth.lower() for k in ["surface", "varies", "n/a"]):
        return max_depth

    meters = max_depth_meters
    if meters is None and max_depth:
        import re

        m = re.search(r"(\d+)", max_depth)
        if m:
            meters = int(m.group(1))

    if meters is not None:
        feet = DEPTH_FEET_MAP.get(meters, round(meters * 3.28084))
        if max_depth and "pool" in max_depth.lower():
            return f"{meters}m ({feet}ft / Pool)"
        return f"{meters}m ({feet}ft)"

    return max_depth or "Standard"


def build_cache_key(cert_ids: list[int]) -> str:
    """Generate a canonical, order-independent cache key for a set of certification IDs."""
    sorted_ids = sorted(list(set(cert_ids)))
    return "-".join(str(i) for i in sorted_ids)


def build_spec_matrix(certs: list[CertificationLevel]) -> dict:
    """Build a structured side-by-side specification matrix comparing 2 to 4 certifications."""
    headers = [
        {
            "id": c.id,
            "name": c.name,
            "slug": c.slug or slugify(c.name),
            "organization_name": c.diving_organization.name
            if c.diving_organization
            else "",
            "organization_acronym": c.diving_organization.acronym
            if c.diving_organization
            else "",
            "logo_url": c.diving_organization.logo_url
            if c.diving_organization
            else None,
            "category": c.category,
            "track": c.track,
            "status": c.status or "active",
            "version_year": c.version_year,
            "apparatus_type": c.apparatus_type or "open_circuit",
        }
        for c in certs
    ]

    rows = [
        {
            "key": "max_depth",
            "label": "Maximum Operating Depth",
            "values": [
                format_certification_depth(c.max_depth, c.max_depth_meters)
                for c in certs
            ],
            "highlight_diff": len(set(c.max_depth_meters for c in certs)) > 1,
        },
        {
            "key": "progression_track",
            "label": "Progression Track / Line",
            "values": [TRACK_NAMES.get(c.track, "Recreational Core") for c in certs],
            "highlight_diff": len(set(c.track for c in certs)) > 1,
        },
        {
            "key": "depth_conditions",
            "label": "Depth Conditions / Nuance",
            "values": [c.depth_conditions or "Standard fixed depth" for c in certs],
            "highlight_diff": any(c.depth_conditions for c in certs),
        },
        {
            "key": "deco_regime",
            "label": "Decompression Regime",
            "values": [
                c.deco_time_limit
                or (c.deco_regime or "no_decompression").replace("_", " ").title()
                for c in certs
            ],
            "highlight_diff": len(set(c.deco_regime for c in certs)) > 1,
        },
        {
            "key": "bottom_gas",
            "label": "Bottom Gas & Gas Limits",
            "values": [
                c.gases or (c.bottom_gas_type or "air").replace("_", " ").title()
                for c in certs
            ],
            "highlight_diff": len(set(c.bottom_gas_type for c in certs)) > 1,
        },
        {
            "key": "max_deco_stages",
            "label": "Deco Stage Cylinders",
            "values": [
                f"{c.max_deco_stages} stage cylinder(s)"
                if c.max_deco_stages
                else "0 (Backgas / No Stage)"
                for c in certs
            ],
            "highlight_diff": len(set(c.max_deco_stages for c in certs)) > 1,
        },
        {
            "key": "allowed_rigs",
            "label": "Required / Allowed Rig",
            "values": [
                c.mandatory_rig
                or (
                    ", ".join(c.allowed_configurations)
                    if c.allowed_configurations
                    else (c.tanks or "Flexible")
                )
                for c in certs
            ],
            "highlight_diff": len(set(str(c.allowed_configurations) for c in certs))
            > 1,
        },
        {
            "key": "min_age",
            "label": "Minimum Age",
            "values": [f"{c.min_age} years" for c in certs],
            "highlight_diff": len(set(c.min_age for c in certs)) > 1,
        },
        {
            "key": "min_dives",
            "label": "Logged Dives Required",
            "values": [
                f"{c.min_logged_dives} dives"
                if c.min_logged_dives
                else "None (Entry level)"
                for c in certs
            ],
            "highlight_diff": len(set(c.min_logged_dives for c in certs)) > 1,
        },
        {
            "key": "course_duration",
            "label": "Typical Course Duration",
            "values": [c.course_duration or "2 to 3 Days" for c in certs],
            "highlight_diff": len(set(c.course_duration for c in certs)) > 1,
        },
        {
            "key": "training_dives",
            "label": "Required Training Dives",
            "values": [
                f"{c.min_training_dives} in-water dives"
                if c.min_training_dives
                else "Per instructor syllabus"
                for c in certs
            ],
            "highlight_diff": len(set(c.min_training_dives for c in certs)) > 1,
        },
        {
            "key": "classroom_hours",
            "label": "Classroom & Practical Hours",
            "values": [
                f"{c.classroom_hours} hours instruction"
                if c.classroom_hours
                else "Included in syllabus"
                for c in certs
            ],
            "highlight_diff": len(set(c.classroom_hours for c in certs)) > 1,
        },
        {
            "key": "iso_standard",
            "label": "Governing / ISO Standard",
            "values": [
                c.iso_standard
                or (
                    f"{c.diving_organization.acronym} Standard"
                    if c.diving_organization
                    else "Agency Standard"
                )
                for c in certs
            ],
            "highlight_diff": len(
                set(
                    c.iso_standard
                    or (
                        f"{c.diving_organization.acronym} Standard"
                        if c.diving_organization
                        else "Agency Standard"
                    )
                    for c in certs
                )
            )
            > 1,
        },
        {
            "key": "prerequisites",
            "label": "Entry Prerequisites",
            "values": [c.prerequisites or "None" for c in certs],
            "highlight_diff": False,
        },
        {
            "key": "course_summary",
            "label": "Course Overview & Objectives",
            "values": [
                c.course_summary
                or c.dive_center_notes
                or "Comprehensive diver development."
                for c in certs
            ],
            "highlight_diff": False,
        },
        {
            "key": "dive_center_notes",
            "label": "Dive Center Notes & Practical Delivery",
            "values": [
                c.dive_center_notes or "Standard curriculum delivery." for c in certs
            ],
            "highlight_diff": False,
        },
    ]

    return {"headers": headers, "rows": rows}


def generate_synthesized_analysis(certs: list[CertificationLevel]) -> str:
    """Generate high-fidelity qualitative analysis of differences between certifications."""
    names_orgs = [
        f"{c.diving_organization.acronym if c.diving_organization else ''} {c.name}".strip()
        for c in certs
    ]
    title = " vs. ".join(names_orgs)

    analysis_paragraphs = [
        f"### Comparative Analysis: {title}\n",
        "A technical evaluation of the differences in operational envelope, gas physiology, and training philosophy across these certifications reveals several decisive distinctions:\n",
    ]

    # Depth & Helium / Narcosis comparison
    depths = [f"{c.name} ({c.max_depth or f'{c.max_depth_meters}m'})" for c in certs]
    depth_point = f"1. **Operational Depth & Gas Strategy**: The certifications operate at: {', '.join(depths)}. "
    has_trimix = any(
        "trimix" in (c.bottom_gas_type or "") or "triox" in (c.bottom_gas_type or "")
        for c in certs
    )
    has_air = any(
        c.bottom_gas_type == "air" and (c.max_depth_meters or 0) >= 40 for c in certs
    )
    if has_trimix and has_air:
        depth_point += (
            "A critical difference lies in narcosis management: some courses strictly mandate helium (Trimix/TriOx) "
            "to limit Equivalent Narcotic Depth (END) to safe thresholds, whereas deep air/nitrox certifications "
            "permit diving to 40–50m with significant nitrogen narcosis risk."
        )
    else:
        depth_point += "All compared certifications share compatible bottom gas strategies within their operating envelope."
    analysis_paragraphs.append(depth_point)

    # Decompression & Stages
    stages = [
        f"{c.name} ({c.max_deco_stages} stage(s), {c.deco_time_limit or c.deco_regime})"
        for c in certs
    ]
    analysis_paragraphs.append(
        f"\n2. **Decompression Envelope & Acceleration**: {', '.join(stages)}. "
        "Courses with unlimited decompression require full mission-critical decompression failure contingency planning, "
        "whereas limited-decompression courses restrict accumulated ceiling times (typically 10–25 minutes) to ensure divers can ascend on backgas if a stage fails."
    )

    # Equipment & Rig Philosophy
    rigs = [
        f"{c.name} ({c.mandatory_rig or (', '.join(c.allowed_configurations) if c.allowed_configurations else 'flexible')})"
        for c in certs
    ]
    analysis_paragraphs.append(
        f"\n3. **Equipment Configuration**: {', '.join(rigs)}. "
        "Agencies following Doing It Right (DIR) standardization mandate uniform backplate/wing, manifolded doubles, and long-hose routing to ensure seamless team bailout, "
        "whereas modular agencies support both backmount twinset and sidemount configurations."
    )

    # Entry stringency
    entry = [
        f"{c.name} (min age {c.min_age}, {c.min_logged_dives} logged dives)"
        for c in certs
    ]
    analysis_paragraphs.append(
        f"\n4. **Prerequisites & Experience Baseline**: {', '.join(entry)}. "
        "Courses requiring 50 to 100 logged dives expect prior mastery of buoyancy and team protocols before commencing technical descent."
    )

    return "\n".join(analysis_paragraphs)


async def generate_agentic_comparison(certs: list[CertificationLevel]) -> str:
    """Generate high-fidelity qualitative analysis of differences between certifications using the LLM agent."""
    from app.services.openai_service import openai_service

    names = [
        f"{c.diving_organization.acronym if c.diving_organization else ''} {c.name}".strip()
        for c in certs
    ]
    title = " vs. ".join(names)

    briefing_items = []
    for c in certs:
        agency = c.diving_organization.acronym if c.diving_organization else "Agency"
        briefing_items.append(
            f"### {agency} - {c.name}\n"
            f"- Category: {c.category or 'Technical Track'}\n"
            f"- Max Operating Depth: {c.max_depth or f'{c.max_depth_meters}m'}\n"
            f"- Decompression Regime: {c.deco_time_limit or c.deco_regime or 'Standard'}\n"
            f"- Max Decompression Stages: {c.max_deco_stages} stage(s)\n"
            f"- Bottom Gas & Limits: {c.bottom_gas_type or c.gases or 'Standard'}\n"
            f"- Required / Allowed Rig: {c.mandatory_rig or (', '.join(c.allowed_configurations) if c.allowed_configurations else 'Twinset/Sidemount')}\n"
            f"- Prerequisites: {c.prerequisites or 'None'}\n"
            f"- Minimum Experience: {c.min_logged_dives} logged dives (Min Age: {c.min_age})\n"
            f"- Course Duration & In-Water Dives: {c.course_duration or 'Syllabus based'}, {c.min_training_dives} in-water dives, {c.classroom_hours} hours instruction\n"
            f"- Governing Standard: {c.iso_standard or f'{agency} Standard'}\n"
            f"- Course Overview & Objectives: {c.course_summary}\n"
            f"- Dive Center Delivery Notes: {c.dive_center_notes}\n"
        )
    briefing_text = "\n".join(briefing_items)

    system_prompt = (
        "You are an elite technical diving educator and curriculum comparative analyst for global scuba agencies "
        "(PADI, SSI, GUE, TDI, RAID, CMAS, BSAC, etc.).\n"
        "Your task is to provide an objective, deeply technical, structured comparative analysis comparing the given certifications.\n"
        "Focus on:\n"
        "1. Operational Depth & Gas Strategy (including narcosis management: deep air vs. mandatory helium/trimix, END limits).\n"
        "2. Decompression Envelope & Acceleration (unlimited decompression vs. capped ceiling times, stages used, multi-gas switches).\n"
        "3. Equipment & Team Philosophy (standardized DIR backplate/wing vs. modular twinset/sidemount flexibility, team gas-sharing protocols).\n"
        "4. Prerequisites, Experience Baseline & Training Rigor (entry bar, in-water hours, skill evaluation thresholds).\n\n"
        "Formatting guidelines:\n"
        f"- Begin with a short executive summary heading: `### Comparative Analysis: {title}`\n"
        "- Present clear, numbered markdown sections.\n"
        "- Be factual, specific, and cite exact numbers and differences.\n"
        "- Avoid generic marketing fluff; analyze like a senior technical training director.\n"
        "- Ensure all sections, comparisons, and verdicts are fully articulated and concluded. Never terminate mid-sentence."
    )

    user_prompt = (
        f"Compare the following certifications based on their verified operational envelopes and syllabi:\n\n"
        f"{briefing_text}\n\n"
        f"Generate the comprehensive comparative analysis:"
    )

    try:
        content, _ = await openai_service.get_chat_completion(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=4000,
            temperature=0.4,
        )
        if isinstance(content, str) and content.strip():
            return content.strip()
    except Exception as e:
        logger.warning(
            f"LLM comparative analysis generation failed, using synthesized fallback: {e}"
        )

    # Fallback to local deterministic synthesized analysis if LLM is unavailable
    return generate_synthesized_analysis(certs)


async def get_or_generate_analysis(
    db: Session, certs: list[CertificationLevel], force: bool = False
) -> str:
    """Retrieve cached qualitative comparison analysis or generate and cache a new one."""
    cert_ids = [c.id for c in certs]
    cache_key = build_cache_key(cert_ids)

    cached_entry = (
        db.query(CertificationComparisonCache).filter_by(cache_key=cache_key).first()
    )
    if cached_entry and cached_entry.agent_analysis and not force:
        return cached_entry.agent_analysis

    # Generate analysis using LLM agent with deterministic fallback
    analysis = await generate_agentic_comparison(certs)
    matrix = build_spec_matrix(certs)

    if not cached_entry:
        cached_entry = CertificationComparisonCache(
            cache_key=cache_key,
            comparison_matrix=matrix,
            agent_analysis=analysis,
        )
        db.add(cached_entry)
    else:
        cached_entry.comparison_matrix = matrix
        cached_entry.agent_analysis = analysis

    try:
        db.commit()
    except Exception:
        db.rollback()
        existing = (
            db.query(CertificationComparisonCache)
            .filter_by(cache_key=cache_key)
            .first()
        )
        if existing and existing.agent_analysis:
            return existing.agent_analysis

    return analysis
