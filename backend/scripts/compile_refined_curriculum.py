#!/usr/bin/env python3
"""
Script to compile refined empirical curriculum data for diving certifications.
Enriches raw certifications with structured operational envelopes, exact prerequisites,
decompression regimes, gas limits, equipment rigs, overhead environments, CCR details,
versioning/lifecycle status, verified progression_order, and dive center practical advice.
"""

import json
import re
import unicodedata
from pathlib import Path


def slugify(text: str) -> str:
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode("utf-8")
    text = text.lower().strip()
    text = re.sub(r"[\s\W-]+", "-", text)
    return text.strip("-")


def extract_depth_meters(depth_str: str | None) -> int | None:
    if not depth_str:
        return None
    matches = re.findall(r"(\d+)\s*m", depth_str.lower())
    if matches:
        return int(matches[0])
    num_matches = re.findall(r"(\d+)", depth_str)
    if num_matches:
        if "ft" in depth_str.lower() and "m" not in depth_str.lower():
            return round(int(num_matches[0]) * 0.3048)
        return int(num_matches[0])
    return None


def determine_training_metrics(norm_name: str, category: str, acronym: str, depth_m: int | None, deco_regime: str):
    duration = "2 to 3 Days"
    dives = 2
    classroom = 6
    summary = None

    if "discover" in norm_name or "try " in norm_name:
        duration = "1 Day (or Half Day)"
        dives = 1
        classroom = 2
        summary = "An introductory pool or shallow open water experience giving non-certified divers their first taste of breathing underwater under direct instructor supervision."
    elif "supervised" in norm_name or norm_name == "scuba diver":
        duration = "2 Days"
        dives = 2
        classroom = 6
        summary = "A sub-entry certification allowing diving to 12m under continuous professional supervision. Credits directly toward full Open Water Diver certification."
    elif any(k in norm_name for k in ["advanced open water", "advanced adventurer", "sports diver", "recreational 2", "recreational diver 2"]):
        if "ssi" in acronym.lower() and norm_name == "advanced open water diver":
            duration = "Recognition Rating"
            dives = 24
            classroom = 10
            summary = "SSI's recognition rating awarded to divers who complete 4 full SSI Specialty courses and log a minimum of 24 open water dives."
        else:
            duration = "2 to 3 Days"
            dives = 5
            classroom = 6
            summary = "Expands operational depth to 30m with core Navigation and Deep adventure dives, plus electives like Night, Wreck, Peak Performance Buoyancy, and Boat diving."
    elif "adventure diver" in norm_name:
        duration = "1 to 2 Days"
        dives = 3
        classroom = 4
        summary = "A flexible intermediate milestone consisting of any 3 Adventure Dives. Builds confidence and practical experience with direct credit toward Advanced Open Water Diver."
    elif any(k in norm_name for k in ["open water diver", "ocean diver", "recreational 1", "recreational diver 1"]):
        duration = "3 to 4 Days"
        dives = 4
        classroom = 12
        summary = "The global benchmark autonomous diver license. Combines theory, confined pool skills, and 4 open water qualifying dives to certify divers for independent buddy diving to 18-21m."
    elif "rescue" in norm_name or "stress & rescue" in norm_name:
        if "gue" in acronym.lower():
            duration = "Normally 2 Days"
            dives = 3
            classroom = 16
            summary = "A focused safety program designed to help divers recognize and manage in-water emergencies. Builds confidence for managing stressed, missing, or injured teammates, unconscious-diver recoveries, and surface resuscitation."
        else:
            duration = "2 to 3 Days"
            dives = 4
            classroom = 10
            summary = "A demanding and rewarding safety course focusing on accident prevention, emergency management, missing-diver search patterns, in-water resuscitation, and emergency oxygen administration."
    elif "master" in norm_name or "recreational 3" in norm_name or "recreational diver 3" in norm_name:
        duration = "Cumulative Experience Milestone"
        dives = 50
        classroom = 20
        summary = "The pinnacle non-professional recreational certification. Recognizes broad diving mastery, requiring Rescue Diver certification, 4-5 recognized specialties, and 50+ logged dives."
    elif "performance diver" in norm_name:
        duration = "3 Days"
        dives = 4
        classroom = 12
        summary = "A foundational buoyancy and propulsion workshop for divers seeking to refine horizontal trim, back-kicking, and team diving in standard recreational gear without technical equipment demands."
    elif "fundamentals" in norm_name:
        duration = "4 Days (or 2-day modular)"
        dives = 6
        classroom = 16
        if "tec" in norm_name:
            summary = "GUE's premier technical gate. Evaluates flawless manifold isolation valve drills, backward kicking, primary canister light manipulation, and SMB deployment with a standardized manifolded twinset."
        else:
            summary = "GUE's foundational skills workshop. Focuses on sub-30cm buoyancy control, horizontal trim, propulsion techniques (frog, flutter, back-kick, helicopter turn), gas-sharing drills, and team diving protocols."
    elif "primer" in norm_name:
        duration = "1 to 2 Days"
        dives = 2
        classroom = 6
        summary = "A targeted, skill-specific workshop designed to introduce standardized GUE equipment configurations, protocols, and diving techniques without full course commitment."
    elif "tec 40 ccr" in norm_name:
        duration = "4 to 5 Days"
        dives = 4
        classroom = 14
        summary = "Entry into technical closed circuit rebreather diving on Type T units. Covers assembly, pre-dive checklists, gas planning, diluent flushes, cell validation, manual setpoint control, unit diagnostics, off-board bailout management, and planning up to 10 minutes of decompression."
    elif any(k in norm_name for k in ["tec 40", "xr nitrox", "deco 40", "decompression diving"]) and "ccr" not in norm_name:
        duration = "3 to 4 Days"
        dives = 4
        classroom = 12
        summary = "Entry into technical open circuit diving. Covers technical gear configuration, gas management, and planning up to 10-15 minutes of staged decompression using a single stage bottle up to 50% O2."
    elif "tec 45" in norm_name or "decompression procedures" in norm_name:
        duration = "3 to 4 Days"
        dives = 4
        classroom = 14
        summary = "The cornerstone technical decompression course. Equips divers to plan and execute unlimited staged decompression dives to 45m using 100% pure oxygen for accelerated safety decompression."
    elif any(k in norm_name for k in ["tec 50", "technical diver 1", "extended range (xr)", "extended range"]):
        duration = "4 to 6 Days"
        dives = 6
        classroom = 16
        summary = "Full accelerated technical deep diver qualification. Manages manifolded twinsets and multiple stage cylinders (e.g. EAN50 + 100% O2) to depths of 50-51m with team bailout protocols."
    elif any(k in norm_name for k in ["tech 60", "tec trimix 65", "tec 65", "technical extended range"]):
        duration = "4 to 5 Days"
        dives = 5
        classroom = 16
        summary = "Normoxic trimix technical deep diving to 60-65m. Uses helium mixtures (minimum 18% O2) to completely eliminate nitrogen narcosis while executing multi-stage decompression."
    elif any(k in norm_name for k in ["tec trimix diver", "technical diver 2", "hypoxic trimix"]) and "ccr" not in norm_name:
        duration = "5 to 7 Days"
        dives = 6
        classroom = 20
        summary = "Apex open circuit deep exploration. Trains divers to manage hypoxic mixtures (<18% O2) that cannot be breathed at the surface, dedicated travel gases, and 3+ deco stages to 75-100m+."
    elif "advanced rebreather" in norm_name:
        duration = "4 to 5 Days"
        dives = 5
        classroom = 14
        summary = "Advanced recreational rebreather qualification to 30-40m using Type R eCCR units. Covers off-board bailout cylinders, manual diluent injection, and extended depth envelope within recreational limits."
    elif any(k in norm_name for k in ["ccr fundamentals", "ccr diving", "rebreather diver", "scr diving"]):
        duration = "5 Days"
        dives = 6
        classroom = 16
        summary = "Unit-specific rebreather qualification. Covers loop sanitization, scrubber packing, pre-dive checklists, diluent flushes, manual setpoint control, and open-circuit bailout procedures."
    elif any(k in norm_name for k in ["ccr technical level 1", "ccr extended range", "tec 60 ccr", "rb80"]):
        duration = "5 to 6 Days"
        dives = 6
        classroom = 16
        summary = "Mixed-gas technical rebreather decompression diving to 45-60m using Normoxic Trimix diluent and multi-cylinder open-circuit bailout management."
    elif any(k in norm_name for k in ["ccr technical level 2", "ccr hypoxic trimix", "tec 100 ccr"]):
        duration = "6 to 8 Days"
        dives = 6
        classroom = 20
        summary = "Apex technical rebreather exploration diving to 100m+. Deep hypoxic trimix diluents, multi-gas bailout stages, off-board gas switches, and team decompression schedules."
    elif "cavern" in norm_name:
        duration = "2 Days"
        dives = 4
        classroom = 8
        summary = "Daylight zone overhead environment diving within 60m of surface entrance. Covers guideline reel deployment, frog kicks to prevent silt-outs, gas management (Rule of Sixths), and emergency light-failure drills."
    elif "cave diver 1" in norm_name or "intro to cave" in norm_name or norm_name == "cave diving":
        duration = "4 to 5 Days"
        dives = 6
        classroom = 16
        summary = "Penetration beyond the natural daylight zone along a single permanent guideline. Teaches the Rule of Thirds gas management, lost line searches, zero-visibility touch-contact drills, and twinset/sidemount cave trim."
    elif "cave diver 2" in norm_name or "full cave" in norm_name:
        duration = "4 to 6 Days"
        dives = 8
        classroom = 18
        summary = "Complex cave navigation: executing jumps, gaps, traverses, circuits, stage cylinder drop-offs, and planned decompression inside overhead environments under rigorous team protocols."
    elif "nitrox" in norm_name or "enriched air" in norm_name:
        duration = "1 Day (or Half Day)"
        dives = 2
        classroom = 4
        summary = "The world's most popular scuba specialty. Teaches analyzing cylinder oxygen percentages, setting dive computer MODs, managing oxygen exposure, and extending no-decompression bottom limits."
    elif "deep" in norm_name:
        duration = "2 Days"
        dives = 4
        classroom = 6
        summary = "Extends recreational limits to 40m. Covers narcosis recognition, managing rapid gas consumption at depth, redundant air sources, and executing simulated emergency decompression stops."
    elif "wreck" in norm_name:
        duration = "2 Days"
        dives = 4
        classroom = 6
        summary = "Explores shipwrecks, aircraft, and artificial reefs. Focuses on hazard mapping, survey techniques, reel deployment, and safe limited penetration within the daylight zone."
    elif "dpv" in norm_name:
        duration = "2 Days"
        dives = 3
        classroom = 6
        summary = "Teaches maneuvering high-performance underwater scooters. Covers throttle management, runaway scooter recovery, towing buddies, compass navigation at speed, and battery management."

    # 19. Professional Leadership
    elif "dive guide" in norm_name:
        duration = "Normally 3 to 5 Days"
        dives = 10
        classroom = 14
        summary = "The first professional leadership level. Focuses on dive briefing, risk assessment, group management, underwater navigation, and emergency response for certified recreational divers."
    elif "divemaster" in norm_name or "dive leader" in norm_name:
        duration = "Normally 1 to 2 Weeks (or Internship)"
        dives = 20
        classroom = 20
        summary = "The global benchmark professional dive leader certification. Covers supervisory techniques, assisting instructors in pool and open water training, physics, physiology, decompression theory, and independent refresher delivery."
    elif "assistant instructor" in norm_name and "trainer" not in norm_name:
        duration = "4 to 5 Days"
        dives = 4
        classroom = 24
        summary = "The transitional step between Divemaster and Open Water Instructor (constitutes Part 1 of the Instructor Training Course). Qualifies professionals to teach academic modules, evaluate confined pool skills, and independently teach Try Scuba, Skills Updates, and Perfect Buoyancy."
    elif "owsi" in norm_name or "open water instructor" in norm_name or "scuba instructor" in norm_name:
        duration = "7 to 10 Days (ITC + IE)"
        dives = 6
        classroom = 75
        summary = "The pinnacle professional teaching qualification for autonomous recreational scuba. Prepares candidates through comprehensive academic teaching, pool skill evaluations, and open water scenarios to independently teach and certify Open Water, Advanced, Rescue, and Enriched Air Nitrox divers."
    elif "msdt" in norm_name or "specialty instructor" in norm_name or "advanced open water instructor" in norm_name:
        duration = "Experience & Modular Seminars"
        dives = 25
        classroom = 20
        summary = "Senior instructor recognition demonstrating specialized instructional expertise across at least 5 specialty areas (Deep, Wreck, Nitrox, Navigation, Night) and a proven record of diver certifications."
    elif "trainer" in norm_name or "course director" in norm_name or "idc staff" in norm_name:
        duration = "5 to 7 Days"
        dives = 6
        classroom = 30
        summary = "Elite leadership qualification for training, mentoring, and evaluating new scuba instructors and candidates preparing for the Instructor Evaluation."

    return duration, dives, classroom, summary


base_dir = Path(__file__).resolve().parent.parent
input_file = base_dir / "diving_certifications_data.json"
output_file = base_dir / "assets" / "refined_certifications_curriculum.json"

with open(input_file, encoding="utf-8") as f:
    raw_orgs = json.load(f)

# Ensure extra certifications known in database are included
for org in raw_orgs:
    acronym = org.get("acronym")
    existing_names = {c["name"] for c in org.get("certifications", [])}
    if acronym == "SSI":
        if "Advanced Open Water Diver" not in existing_names:
            org["certifications"].append({
                "name": "Advanced Open Water Diver",
                "category": "Recreational Track",
                "max_depth": "30m (100ft)",
                "gases": "Air",
                "tanks": "Single cylinder",
                "prerequisites": "Open Water Diver + 4 specialties + 24 logged dives",
            })
        if "Advanced Wreck Diving" not in existing_names:
            org["certifications"].append({
                "name": "Advanced Wreck Diving",
                "category": "Specialties",
                "max_depth": "30m (100ft)",
                "gases": "Air / Nitrox",
                "tanks": "Single or Twinset",
                "prerequisites": "Wreck Diving + 24 logged dives",
            })

print(f"Loaded {len(raw_orgs)} organizations from {input_file} (with extra DB certs merged)")

refined_data = []

for org in raw_orgs:
    acronym = org.get("acronym")
    org_name = org.get("name")
    org_slug = slugify(acronym)
    certs = org.get("certifications", [])
    
    enriched_certs = []
    for c in certs:
        name = c.get("name", "")
        slug = slugify(name)
        category = c.get("category", "General")
        max_depth = c.get("max_depth")
        gases = c.get("gases")
        tanks = c.get("tanks")
        prereqs_raw = c.get("prerequisites")
        
        depth_m = extract_depth_meters(max_depth)
        norm_name = name.lower()

        # Defaults
        status = c.get("status", "active")
        version_year = c.get("version_year", 2024)
        superseded_by = c.get("superseded_by_name")
        if "xr cavern / cave / wreck" in norm_name or "xr cavern" in norm_name:
            status = "superseded"
            superseded_by = "Cavern Diving"
        apparatus = "open_circuit"
        is_unit_specific = False
        diluent = None
        overhead = "open_water"
        min_age = 15
        min_dives = 0
        min_ccr_hours = 0
        progression_order = 1
        deco_regime = "no_decompression"
        max_deco_min = None
        bottom_gas = "air"
        max_o2 = 21
        min_o2 = 21
        max_stages = 0
        bailout_cyls = 0
        rigs = ["single_cylinder"]
        mandatory_rig = None
        iso = None
        equiv_tier = "specialty"
        unsupervised = True
        dive_conditions = None
        special_reqs = None
        dive_center_notes = None
        quals = []
        upstream = []
        downstream = []

        # ==========================================
        # 1. CLOSED CIRCUIT REBREATHER (CCR) & SCR TRACK
        # ==========================================
        if "ccr" in norm_name or "rebreather" in norm_name or "scr" in norm_name:
            apparatus = "semi_closed" if "scr" in norm_name else "closed_circuit_rebreather"
            is_unit_specific = True
            rigs = ["scr_rebreather"] if "scr" in norm_name else ["ccr_rebreather"]
            category = "CCR Rebreather Track"

            if "try scr" in norm_name or "try ccr" in norm_name:
                equiv_tier = "introductory_experience"
                progression_order = 50
                depth_m = 5
                max_depth = "5m (Pool/Confined)"
                unsupervised = False
                upstream = ["Open Water Diver"]
                downstream = ["SCR Diving", "CCR Diving"]

            elif "rebreather diver" in norm_name and "advanced" not in norm_name and "ccr" not in norm_name:
                equiv_tier = "ccr_air_diluent"
                progression_order = 100
                depth_m = 18
                max_depth = "18m (60ft)"
                diluent = "air"
                min_age = 18
                min_dives = 25
                bailout_cyls = 1
                quals = ["No-decompression diving to 18m using Type R recreational eCCR."]
                upstream = ["Open Water Diver", "Enriched Air Diver (Nitrox)"]
                downstream = ["Advanced Rebreather Diver"]

            elif "advanced rebreather" in norm_name:
                equiv_tier = "ccr_helitrox_deco"
                progression_order = 200
                depth_m = 40
                max_depth = "40m (130ft)"
                diluent = "air"
                min_age = 18
                min_dives = 30
                bailout_cyls = 1
                quals = ["Deep recreational eCCR diving to 40m with off-board bailout."]
                upstream = ["Rebreather Diver"]
                downstream = ["Tec 40 CCR"]

            elif "scr diving" in norm_name and "extended" not in norm_name:
                equiv_tier = "ccr_air_diluent"
                progression_order = 100
                depth_m = 30
                max_depth = "30m"
                diluent = "nitrox"
                min_age = 18
                min_dives = 24
                bailout_cyls = 1
                quals = ["No-decompression semi-closed rebreather diving to 30m."]
                upstream = ["Open Water Diver", "Enriched Air Nitrox"]
                downstream = ["SCR Extended Range"]

            elif "scr extended range" in norm_name:
                equiv_tier = "ccr_helitrox_deco"
                progression_order = 200
                depth_m = 40
                max_depth = "40m"
                diluent = "nitrox"
                min_age = 18
                min_dives = 50
                deco_regime = "limited_decompression"
                max_deco_min = 25
                bailout_cyls = 1
                quals = ["Decompression semi-closed rebreather diving to 40m."]
                upstream = ["SCR Diving"]

            elif "tec 40 ccr" in norm_name:
                equiv_tier = "ccr_air_diluent"
                progression_order = 250
                depth_m = 40
                max_depth = "40m (130ft)"
                diluent = "air"
                min_age = 18
                min_dives = 30
                bailout_cyls = 1
                deco_regime = "limited_decompression"
                max_deco_min = 10
                deco_time_limit = "Max 10 min decompression"
                quals = [
                    "Limited decompression technical CCR diving to 40m on certified unit.",
                    "Manage off-board open-circuit bailout system.",
                    "Perform manual setpoint control, loop flushes, and cell diagnostics."
                ]
                upstream = ["Advanced Open Water Diver", "Enriched Air Diver (Nitrox)", "Deep Diver", "Rescue Diver"]
                downstream = ["Tec 60 CCR"]

            elif "ccr diving" in norm_name and "extended" not in norm_name and "technical" not in norm_name:
                equiv_tier = "ccr_air_diluent"
                progression_order = 100
                depth_m = 30
                max_depth = "30m"
                diluent = "air"
                min_age = 18
                min_dives = 24
                bailout_cyls = 1
                quals = ["No-decompression CCR diving to 30m on certified unit."]
                upstream = ["Open Water Diver", "Enriched Air Nitrox"]
                downstream = ["CCR Extended Range"]

            elif "ccr fundamentals" in norm_name:
                equiv_tier = "ccr_air_diluent"
                progression_order = 100
                depth_m = 30
                max_depth = "30m"
                diluent = "air"
                min_age = 18
                min_dives = 100
                bailout_cyls = 1
                dive_center_notes = "GUE entry rebreather qualification on Halcyon Symbios / JJ-CCR. Focuses on diluent flushes, ADV execution, and open-circuit bailout."
                quals = ["No-decompression CCR diving to 30m in GUE base configuration.", "Diluent flushes and team bailout ascents."]
                upstream = ["Fundamentals (Tec Pass)"]
                downstream = ["CCR Technical Level 1"]

            elif "rb80" in norm_name:
                apparatus = "semi_closed"
                is_unit_specific = True
                category = "CCR Rebreather Track"
                equiv_tier = "ccr_mixed_gas"
                progression_order = 250
                depth_m = 51
                max_depth = "51m (or OC qualified)"
                diluent = "trimix"
                min_age = 18
                min_dives = 100
                bailout_cyls = 1
                dive_center_notes = "Halcyon RB80 passive-addition semi-closed rebreather. Extends gas duration by 8-10x using standard GUE trimix diluent and open-circuit bailout."
                quals = ["Operate Halcyon RB80 pSCR rebreather.", "Switch loop to open circuit bailout, manage gas volume fractions."]
                upstream = ["Fundamentals (Tec Pass)", "Technical Diver 1"]
                downstream = ["Cave Diver 2", "Technical Diver 2"]

            elif "ccr technical level 1" in norm_name:
                equiv_tier = "ccr_mixed_gas"
                progression_order = 300
                depth_m = 51
                max_depth = "51m (170ft)"
                diluent = "normoxic_trimix"
                min_o2 = 18
                min_age = 18
                min_dives = 100
                bailout_cyls = 2
                deco_regime = "unlimited_decompression"
                special_reqs = "CCR Fundamentals + 50 non-training dives in GUE CCR configuration."
                quals = ["Staged decompression CCR diving to 51m with Trimix diluent."]
                upstream = ["CCR Fundamentals"]
                downstream = ["CCR Technical Level 2"]

            elif "ccr technical level 2" in norm_name:
                equiv_tier = "ccr_hypoxic"
                progression_order = 400
                depth_m = 75
                max_depth = "75m+ (245ft+)"
                diluent = "hypoxic_trimix"
                min_o2 = 10
                min_age = 21
                min_dives = 150
                bailout_cyls = 3
                deco_regime = "unlimited_decompression"
                special_reqs = "CCR Technical Level 1 + 100 logged CCR hours (25 deep deco on unit)."
                quals = ["Hypoxic trimix deep CCR decompression exploration diving."]
                upstream = ["CCR Technical Level 1"]
                downstream = []

            elif "tec 60 ccr" in norm_name or "ccr technical extended range" in norm_name or ("ccr" in norm_name and "technical xr" in norm_name):
                equiv_tier = "ccr_mixed_gas"
                progression_order = 300
                depth_m = 60
                max_depth = "60m (200ft)"
                diluent = "normoxic_trimix"
                min_o2 = 16
                min_age = 18
                min_dives = 100
                min_ccr_hours = 50
                bailout_cyls = 2
                deco_regime = "unlimited_decompression"
                quals = ["Trimix CCR decompression diving to 60m with multi-gas bailout."]
                if "ssi" in acronym.lower():
                    upstream = ["CCR Extended Range"]
                    downstream = ["CCR Hypoxic Trimix"]
                else:
                    upstream = ["Tec 40 CCR"]
                    downstream = ["Tec 100 CCR"]

            elif "tec 100 ccr" in norm_name or "ccr hypoxic trimix" in norm_name or ("ccr" in norm_name and "hypoxic" in norm_name):
                equiv_tier = "ccr_hypoxic"
                progression_order = 400
                depth_m = 100
                max_depth = "100m (330ft)"
                diluent = "hypoxic_trimix"
                min_o2 = 10
                min_age = 18
                min_dives = 150
                min_ccr_hours = 100
                bailout_cyls = 3
                deco_regime = "unlimited_decompression"
                quals = ["Deep hypoxic mixed gas CCR exploration diving to 100m+."]
                if "ssi" in acronym.lower():
                    upstream = ["CCR Technical Extended Range"]
                else:
                    upstream = ["Tec 60 CCR"]
                downstream = []

            elif "ccr extended range" in norm_name or "helitrox" in norm_name or "deco" in norm_name:
                equiv_tier = "ccr_helitrox_deco"
                progression_order = 200
                depth_m = 45
                max_depth = "45m (150ft)"
                diluent = "trimix" if "trimix" in norm_name else "helitrox"
                deco_regime = "limited_decompression"
                max_deco_min = 25
                min_age = 18
                min_dives = 50
                min_ccr_hours = 30
                bailout_cyls = 1
                quals = ["Staged decompression CCR diving to 45m with Helitrox/Trimix diluent."]
                if "ssi" in acronym.lower():
                    upstream = ["CCR Diving", "Deep Diving"]
                    downstream = ["CCR Technical Extended Range"]
                else:
                    upstream = ["CCR Diving", "CCR Air Diluent"]
                    downstream = ["CCR Technical Extended Range", "Mixed Gas CCR Diver"]

            else:
                equiv_tier = "ccr_air_diluent"
                progression_order = 100
                depth_m = 30
                max_depth = "30m (100ft)"
                diluent = "air"
                min_age = 18
                min_dives = 20
                bailout_cyls = 1
                quals = ["Closed-circuit rebreather diving to 30m on certified unit."]

        # ==========================================
        # 2. OVERHEAD CAVE, CAVERN, MINE & WRECK TRACK
        # ==========================================
        elif "cave" in norm_name or "cavern" in norm_name or "mine" in norm_name or ("wreck" in norm_name and any(k in norm_name for k in ["xr", "technical", "overhead"])):
            if "cavern" in norm_name:
                overhead = "cavern"
                equiv_tier = "cavern"
                progression_order = 100
                depth_m = 30 if "padi" in acronym.lower() else 40
                max_depth = f"{depth_m}m"
                min_age = 18
                min_dives = 25
                dive_center_notes = "Conducted strictly within daylight zone (within 60m of surface entrance). Focus on frog kicks, guideline reel handling, and Rule of Sixths."
                quals = ["Daylight zone cavern diving under continuous guideline."]
                if "padi" in acronym.lower():
                    upstream = ["Advanced Open Water Diver (AOWD)"]
                elif "ssi" in acronym.lower():
                    upstream = ["Open Water Diver (OWD)"]
                else:
                    upstream = ["Advanced Open Water Diver"]
                downstream = ["Intro to Cave Diver", "Cave Diving"]

            elif "limited mine" in norm_name or "xr wreck" in norm_name or "extended range wreck" in norm_name:
                overhead = "mine" if "mine" in norm_name else "wreck_penetration"
                equiv_tier = "cavern"
                progression_order = 150
                depth_m = 40
                max_depth = "40m"
                min_age = 18
                min_dives = 24
                upstream = ["Advanced Open Water Diver", "Advanced Adventurer"]
                downstream = ["Mine Diving" if "mine" in norm_name else "Technical Wreck"]

            elif norm_name == "mine diving":
                overhead = "mine"
                equiv_tier = "intro_cave"
                progression_order = 220
                depth_m = 40
                max_depth = "40m"
                min_age = 18
                min_dives = 50
                rigs = ["twinset", "sidemount"]
                dive_center_notes = "Beyond daylight zone along a single continuous guideline in flooded mines without jumps, tees, or complex navigation. Rule of Thirds."
                quals = ["Single line mine penetration without complex navigation."]
                upstream = ["Limited Mine Diving", "Cavern Diving"]
                downstream = ["Full Mine Diving"]

            elif "full mine" in norm_name or "technical wreck" in norm_name:
                overhead = "mine" if "mine" in norm_name else "wreck_penetration"
                equiv_tier = "full_cave"
                progression_order = 350
                depth_m = 50
                max_depth = "50m+"
                min_age = 18
                min_dives = 75
                deco_regime = "unlimited_decompression"
                if "mine" in norm_name:
                    upstream = ["Mine Diving", "Cave Diving"]
                elif "ssi" in acronym.lower():
                    upstream = ["XR Wreck Diving", "Extended Range (XR)"]
                else:
                    upstream = ["XR Wreck Diving"]

            elif "cave sidemount" in norm_name:
                overhead = "cave"
                equiv_tier = "intro_cave"
                progression_order = 250
                depth_m = 30
                max_depth = "30m"
                rigs = ["sidemount"]
                quals = ["Sidemount cave penetration and bottle manipulation."]
                upstream = ["Cave Diver 1"]
                downstream = ["Cave Diver 2"]

            elif "cave survey" in norm_name or "cave dpv" in norm_name:
                overhead = "cave"
                equiv_tier = "full_cave"
                progression_order = 350
                depth_m = 30
                max_depth = "30m"
                quals = ["Advanced cave exploration techniques: line surveying or DPV penetration."]
                upstream = ["Cave Diver 1"]
                downstream = []

            elif "intro" in norm_name or "cave diver 1" in norm_name or "cave 1" in norm_name or norm_name == "cave diving":
                overhead = "cave"
                equiv_tier = "intro_cave"
                progression_order = 200
                depth_m = 30 if "padi" in acronym.lower() else 40
                max_depth = f"{depth_m}m"
                min_age = 18
                min_dives = 50
                rigs = ["twinset", "sidemount"]
                dive_center_notes = "Beyond daylight zone along a single continuous guideline without jumps, gaps, or traverses. Rule of Thirds gas management. No decompression."
                quals = ["Single line cave penetration without jumps or decompression."]
                if "gue" in acronym.lower():
                    upstream = ["Fundamentals (Tec Pass)"]
                    downstream = ["Cave Diver 2"]
                elif "ssi" in acronym.lower():
                    upstream = ["Cavern Diving", "XR Foundations"]
                    downstream = ["Full Cave Diving"]
                elif "raid" in acronym.lower():
                    upstream = ["Explorer 30"]
                    downstream = []
                elif "cmas" in acronym.lower():
                    upstream = ["Two Star Diver (**)"]
                    downstream = []
                else:
                    upstream = ["Cavern Diver"]
                    downstream = ["Full Cave Diver"]

            else:
                overhead = "cave"
                equiv_tier = "full_cave"
                progression_order = 300
                depth_m = 40
                max_depth = "40m (130ft)"
                min_age = 18
                min_dives = 100
                rigs = ["twinset", "sidemount"]
                deco_regime = "unlimited_decompression"
                dive_center_notes = "Full complex cave navigation: jumps, gaps, traverses, circuits, and planned decompression. Strict team protocol."
                quals = ["Unrestricted full cave navigation, stage cylinder penetration, and decompression."]
                if "gue" in acronym.lower():
                    if "cave diver 3" in norm_name:
                        upstream = ["Cave Diver 2"]
                        downstream = []
                    else:
                        upstream = ["Cave Diver 1"]
                        downstream = ["Cave Diver 3"]
                elif "ssi" in acronym.lower():
                    upstream = ["Cave Diving"]
                    downstream = []
                else:
                    upstream = ["Cave Diving", "Intro to Cave Diver"]

        # ==========================================
        # 3. PROFESSIONAL LEADERSHIP TRACK
        # ==========================================
        elif any(k in norm_name for k in ["divemaster", "dive leader", "dive guide", "instructor", "owsi", "msdt", "idc staff", "course director"]):
            category = "Professional Track"
            depth_m = 40
            max_depth = "40m (130ft)"

            if "dive guide" in norm_name:
                equiv_tier = "dive_guide"
                progression_order = 450
                min_age = 18
                min_dives = 40
                quals = ["Guide certified divers on recreational dives."]
                if "ssi" in acronym.lower():
                    upstream = ["Diver Stress & Rescue"]
                else:
                    upstream = ["Rescue Diver", "Diver Stress & Rescue"]
                downstream = ["Divemaster"]

            elif "divemaster instructor" in norm_name:
                equiv_tier = "instructor_trainer_specialist"
                progression_order = 780
                min_age = 18
                min_dives = 150
                quals = ["Train and evaluate dive professionals up to Divemaster."]
                upstream = ["Advanced Open Water Instructor", "Specialty Instructor"]
                downstream = ["Assistant Instructor Trainer"]

            elif "assistant instructor trainer" in norm_name:
                equiv_tier = "idc_staff_instructor"
                progression_order = 800
                min_age = 18
                min_dives = 150
                quals = ["Assist in training new scuba instructors."]
                upstream = ["Divemaster Instructor", "Master Scuba Diver Trainer (MSDT)"]
                downstream = ["Instructor Trainer"]

            elif "four star diver" in norm_name:
                equiv_tier = "master_instructor"
                progression_order = 600
                min_age = 21
                min_dives = 100
                quals = ["Senior CMAS diver leadership and expedition organizer."]
                upstream = ["Three Star Diver (***)"]
                downstream = []

            elif "advanced diver" in norm_name and "bsac" in acronym.lower():
                equiv_tier = "dive_leader"
                progression_order = 600
                min_age = 18
                min_dives = 100
                quals = ["Plan and lead club expeditions and advanced dives in diverse conditions."]
                upstream = ["Dive Leader"]
                downstream = ["First Class Diver"]

            elif "first class diver" in norm_name and "bsac" in acronym.lower():
                equiv_tier = "instructor_trainer_specialist"
                progression_order = 700
                min_age = 21
                min_dives = 200
                quals = ["Highest BSAC diver distinction: exceptional leadership, project management, and seamanship."]
                upstream = ["Advanced Diver"]
                downstream = []

            elif "divemaster" in norm_name or "dive leader" in norm_name or "three star diver" in norm_name:
                equiv_tier = "dive_leader"
                iso = "ISO 24801-3"
                progression_order = 500
                min_age = 18
                min_dives = 60
                special_reqs = "Rescue Diver + current EFR/CPR + medical physician clearance within 12 months."
                quals = [
                    "Lead and guide certified divers on open water excursions.",
                    "Assist instructors during training courses.",
                    "Conduct refresher programs independently."
                ]
                if "padi" in acronym.lower():
                    upstream = ["Rescue Diver"]
                elif "ssi" in acronym.lower():
                    upstream = ["Dive Guide"]
                elif "cmas" in acronym.lower():
                    upstream = ["Two Star Diver (**)"]
                elif "bsac" in acronym.lower():
                    upstream = ["Sports Diver"]
                elif "naui" in acronym.lower():
                    upstream = ["Rescue Scuba Diver"]
                else:
                    upstream = ["Rescue Diver", "Diver Stress & Rescue"]
                downstream = ["Assistant Instructor"]

            elif "assistant instructor" in norm_name:
                equiv_tier = "assistant_instructor"
                iso = "ISO 24802-1"
                progression_order = 600
                min_age = 18
                min_dives = 75
                quals = ["Teach academic sessions and confined water skills under indirect instructor supervision."]
                upstream = ["Divemaster"]
                downstream = ["Open Water Scuba Instructor (OWSI)", "Open Water Instructor"]

            elif "specialty instructor" in norm_name:
                equiv_tier = "instructor_trainer_specialist"
                progression_order = 720
                min_age = 18
                min_dives = 100
                quals = ["Teach specialty courses in certified disciplines."]
                upstream = ["Open Water Instructor", "Open Water Scuba Instructor (OWSI)"]
                downstream = ["Advanced Open Water Instructor", "Master Scuba Diver Trainer (MSDT)"]

            elif "advanced open water instructor" in norm_name:
                equiv_tier = "instructor_trainer_specialist"
                progression_order = 750
                min_age = 18
                min_dives = 100
                quals = ["Senior specialty instructor with proven certification record."]
                upstream = ["Specialty Instructor"]
                downstream = ["Divemaster Instructor"]

            elif "owsi" in norm_name or norm_name == "open water scuba instructor" or norm_name == "open water instructor":
                equiv_tier = "instructor"
                iso = "ISO 24802-2"
                progression_order = 700
                min_age = 18
                min_dives = 100
                special_reqs = "Assistant Instructor (or combined ITC for Divemasters with 60+ dives) + Enriched Air Nitrox + 100 logged dives to certify."
                quals = ["Teach and certify autonomous Open Water, Advanced, and Rescue divers independently."]
                upstream = ["Assistant Instructor"]
                downstream = ["Master Scuba Diver Trainer (MSDT)", "Specialty Instructor"]

            elif "msdt" in norm_name or "master scuba diver trainer" in norm_name:
                equiv_tier = "instructor_trainer_specialist"
                progression_order = 750
                min_age = 18
                min_dives = 100
                special_reqs = "OWSI + 5 specialty instructor ratings + certified at least 25 divers."
                quals = ["Teach specialty courses and mentor new instructors."]
                upstream = ["Open Water Scuba Instructor (OWSI)"]
                downstream = ["IDC Staff Instructor"]

            elif "idc staff" in norm_name:
                equiv_tier = "idc_staff_instructor"
                progression_order = 800
                min_age = 18
                min_dives = 150
                special_reqs = "MSDT + assist on full IDC program."
                quals = ["Teach Assistant Instructors and assist Course Directors in candidate development."]
                upstream = ["Master Scuba Diver Trainer (MSDT)"]
                downstream = ["Master Instructor"]

            elif "master instructor" in norm_name or "four star diver (****)" in norm_name:
                equiv_tier = "master_instructor"
                progression_order = 850
                min_age = 18
                min_dives = 150
                special_reqs = "IDC Staff Instructor + certified at least 150 divers."
                quals = ["Senior instructional leadership and examiner training."]
                upstream = ["IDC Staff Instructor"]
                downstream = ["Course Director"]

            elif "course director" in norm_name or "instructor trainer" in norm_name:
                equiv_tier = "course_director"
                progression_order = 900
                min_age = 21
                min_dives = 250
                special_reqs = "Master Instructor + 250 logged dives + completed international Course Director Training Course (CDTC)."
                quals = ["Pinnacle instructional qualification: train, evaluate, and certify new Open Water Scuba Instructors."]
                upstream = ["Master Instructor", "Assistant Instructor Trainer"]

        # ==========================================
        # 4. RECREATIONAL CORE TRACK
        # ==========================================
        elif "discover" in norm_name or "try scuba" in norm_name or "basic diver" in norm_name:
            category = "Recreational Track"
            equiv_tier = "introductory_experience"
            progression_order = 10
            iso = "ISO 11121"
            min_age = 10
            min_dives = 0
            depth_m = 12 if "basic" not in norm_name else 12
            max_depth = "12m (40ft)" if "try scuba" not in norm_name else "5m (Pool/Confined)"
            unsupervised = False
            quals = ["Supervised pool or shallow open water experience under direct instructor supervision."]
            downstream = ["Scuba Diver", "Supervised Diver", "Open Water Diver"]

        elif norm_name == "scuba diver" or "supervised" in norm_name:
            category = "Recreational Track"
            equiv_tier = "supervised_diver"
            progression_order = 20
            iso = "ISO 24801-1"
            min_age = 12
            min_dives = 0
            depth_m = 12
            max_depth = "12m (40ft)"
            unsupervised = False
            special_reqs = "Direct supervision by a dive professional required on all dives."
            quals = ["Dive to a maximum depth of 12m under direct supervision of a dive professional."]
            upstream = ["Discover Scuba Diving (DSD)", "Try Scuba", "Discover Diving"]
            downstream = ["Open Water Diver", "Recreational 1"]

        elif "adventure diver" in norm_name and "advanced" not in norm_name:
            category = "Recreational Track"
            equiv_tier = "adventure_diver"
            progression_order = 150
            min_age = 10
            min_dives = 0
            depth_m = 30
            max_depth = "30m (100ft)"
            dive_center_notes = "Intermediate milestone: complete any 3 Adventure Dives. Credited directly toward Advanced Open Water Diver."
            quals = ["Dive up to 30m on adventure activities under buddy or instructor supervision."]
            upstream = ["Open Water Diver"]
            downstream = ["Advanced Open Water Diver", "Deep Diver", "Wreck Diver", "Search and Recovery Diver"]

        elif any(k in norm_name for k in ["advanced open water", "advanced adventurer", "sports diver", "two star diver (**)", "explorer 30", "recreational 2", "recreational diver 2", "advanced scuba diver", "advanced adventure diver"]):
            category = "Recreational Track"
            equiv_tier = "advanced_recreational"
            progression_order = 200
            min_age = 15
            min_dives = 5
            depth_m = depth_m or 30
            max_depth = max_depth or f"{depth_m}m"
            dive_center_notes = "Extends depth to 30m with core navigation and deep adventure dives. Gateway to liveaboards and technical tracks."
            quals = [
                f"Conduct no-decompression dives with a buddy to depths up to {depth_m}m.",
                "Navigate underwater using compass and natural landmarks.",
                "Participate in night, drift, and boat diving activities."
            ]
            if "padi" in acronym.lower():
                upstream = ["Open Water Diver (OWD)"]
            elif "ssi" in acronym.lower():
                upstream = ["Open Water Diver (OWD)"]
            elif "naui" in acronym.lower():
                upstream = ["Scuba Diver"]
            elif "sdi" in acronym.lower():
                upstream = ["Open Water Scuba Diver"]
            elif "bsac" in acronym.lower():
                upstream = ["Ocean Diver"]
            elif "cmas" in acronym.lower():
                upstream = ["One Star Diver (*)"]
            elif "raid" in acronym.lower():
                upstream = ["Open Water 20"]
            elif "iantd" in acronym.lower():
                upstream = ["Open Water"]
            elif "gue" in acronym.lower():
                upstream = ["Recreational 1"]
            else:
                upstream = ["Open Water Diver"]
            downstream = ["Rescue Diver", "Deep Diver", "Diver Stress & Rescue", "Tec 40", "XR Nitrox"]

        elif any(k in norm_name for k in ["open water diver", "ocean diver", "one star diver (*)", "open water 20", "recreational 1", "recreational diver 1", "open water sport diver (l1)", "open water scuba diver"]) or norm_name == "open water":
            category = "Recreational Track"
            equiv_tier = "entry_recreational"
            progression_order = 100
            iso = "ISO 24801-2"
            min_age = 15
            min_dives = 0
            depth_m = depth_m or 18
            max_depth = max_depth or f"{depth_m}m"
            dive_center_notes = "The global benchmark autonomous diver license. 4 open water dives, confined skills, swim test, and theory."
            quals = [
                f"Autonomous diving with a certified buddy to a maximum depth of {depth_m}m.",
                "No-decompression open water diving during daylight hours.",
                "Obtain air fills, scuba equipment, and book guided diving worldwide."
            ]
            upstream = ["Scuba Diver"]
            downstream = ["Adventure Diver", "Advanced Open Water Diver", "Advanced Adventurer", "Sports Diver", "Explorer 30", "Enriched Air Diver (Nitrox)"]

        elif "rescue" in norm_name or "stress & rescue" in norm_name:
            category = "Recreational Track"
            equiv_tier = "rescue_safety"
            progression_order = 300
            min_age = 15
            min_dives = 20
            depth_m = depth_m or 30
            special_reqs = "Proof of current CPR/First Aid training within 24 months."
            dive_center_notes = "Universally praised as the most demanding and rewarding recreational course. Focus on accident prevention and in-water resuscitation."
            quals = [
                "Manage and prevent dive emergencies in open water.",
                "Perform in-water diver rescues, search patterns, and surface resuscitation.",
                "Administer emergency oxygen to an injured diver."
            ]
            if "padi" in acronym.lower():
                upstream = ["Advanced Open Water Diver (AOWD)"]
            elif "ssi" in acronym.lower():
                upstream = ["Open Water Diver (OWD)", "Advanced Adventurer"]
            elif "naui" in acronym.lower():
                upstream = ["Advanced Scuba Diver"]
            elif "sdi" in acronym.lower():
                upstream = ["Advanced Adventure Diver"]
            elif "cmas" in acronym.lower():
                upstream = ["Two Star Diver (**)"]
            elif "gue" in acronym.lower():
                upstream = ["Recreational 1"]
            else:
                upstream = ["Advanced Open Water Diver"]
            downstream = ["Master Scuba Diver", "Divemaster", "Dive Guide"]

        elif "recreational 3" in norm_name or "recreational diver 3" in norm_name:
            category = "Recreational Track"
            equiv_tier = "master_recreational"
            progression_order = 350
            min_age = 18
            min_dives = 50
            depth_m = 39
            max_depth = "39m (130ft)"
            deco_regime = "limited_decompression"
            max_deco_min = 15
            bottom_gas = "triox_or_trimix"
            tanks = "Double"
            rigs = ["twinset"]
            dive_center_notes = "GUE's pinnacle recreational rating. Uses standard Triox 21/35, double tanks, valve management, and limited decompression up to 15 minutes."
            quals = [
                "Conduct deep recreational diving to 39m using GUE standard Triox 21/35.",
                "Execute limited staged decompression up to 15 minutes.",
                "Operate manifolded double cylinders with valve isolations."
            ]
            upstream = ["Recreational 2"]
            downstream = ["Technical Diver 1", "Cave Diver 1"]

        elif "master scuba diver" in norm_name or norm_name == "master diver":
            category = "Recreational Track"
            equiv_tier = "master_recreational"
            progression_order = 400
            min_age = 15
            min_dives = 50
            depth_m = 40
            max_depth = "40m (Recreational Maximum)"
            special_reqs = "Rescue Diver certification + 5 recognized specialty certifications."
            quals = ["Highest non-professional recreational rating demonstrating broad diving experience and mastery."]
            upstream = ["Rescue Diver", "Diver Stress & Rescue"]
            downstream = []

        # ==========================================
        # 5. TECHNICAL OPEN CIRCUIT TRACK
        # ==========================================
        elif "discover technical" in norm_name:
            category = "Technical Track (Tecrec)"
            equiv_tier = "introductory_experience"
            progression_order = 50
            depth_m = 10
            max_depth = "10m (Confined)"
            upstream = ["Open Water Diver"]
            downstream = ["Tec 40"]

        elif "performance diver" in norm_name:
            category = "General"
            equiv_tier = "technical_foundation"
            progression_order = 80
            min_age = 16
            min_dives = 10
            depth_m = 18
            bottom_gas = "nitrox"
            max_o2 = 32
            dive_center_notes = "GUE's foundational skills course for divers wishing to master buoyancy, trim, and propulsion without technical equipment demands."
            quals = ["Sub-30cm buoyancy control, horizontal trim, back-kicking, and valve access."]
            upstream = ["Open Water Diver (OWD)", "Recreational 1"]
            downstream = ["Fundamentals (Rec Pass)"]

        elif "fundamentals" in norm_name:
            category = c.get("category") or "Technical Track"
            equiv_tier = "technical_foundation"
            bottom_gas = "nitrox"
            max_o2 = 32
            depth_m = 18

            if "tec" in norm_name:
                progression_order = 150
                tanks = "Double + Canister Light"
                rigs = ["twinset"]
                mandatory_rig = "DIR Manifolded Twinset + Primary Canister Light"
                special_reqs = "Manifold isolation drills and backward kicking with twinset."
                dive_center_notes = "GUE's foundational technical gate. Requires flawless valve drills and buoyancy control under 30cm. Prerequisite for GUE Tech 1 and Cave 1."
                quals = [
                    "DIR manifolded twinset management, valve isolation drills, and gas-sharing ascents.",
                    "Technical Pass unlocks GUE Technical Diver 1 and GUE Cave Diver 1."
                ]
                upstream = ["Fundamentals (Rec Pass)"]
                downstream = ["Technical Diver 1", "Cave Diver 1", "DPV 2"]
            else:
                progression_order = 100
                tanks = "Single or Double"
                dive_center_notes = "GUE's core skills workshop. Recreational Pass recognizes sub-30cm buoyancy, horizontal trim, and propulsion mastery for non-decompression diving."
                quals = [
                    "Mastery of DIR diving philosophy, standardized equipment, and team diving.",
                    "Sub-30cm buoyancy control, horizontal trim, back-kicking.",
                    "Recreational Pass unlocks GUE Recreational 2 and DPV 1."
                ]
                upstream = ["Open Water Diver (OWD)", "Recreational 1"]
                downstream = ["Recreational 2", "Fundamentals (Tec Pass)", "DPV 1"]

        elif "intro to tech" in norm_name or "xr foundation" in norm_name:
            category = c.get("category") or "Technical Track"
            equiv_tier = "technical_foundation"
            progression_order = 100
            min_age = 18
            min_dives = 24
            depth_m = 40
            max_depth = "40m"
            upstream = ["Advanced Open Water Diver"]
            downstream = ["Tec 40", "Advanced Nitrox Diver", "XR Nitrox", "Decompression Diving"]

        elif "decompression diving" in norm_name and "extended" not in norm_name and "procedures" not in norm_name:
            category = c.get("category") or "Technical Track (Tecrec)"
            equiv_tier = "entry_technical_nitrox"
            progression_order = 150
            min_age = 18
            min_dives = 24
            depth_m = 40
            max_depth = "40m"
            deco_regime = "limited_decompression"
            max_deco_min = 15
            bottom_gas = "air_or_nitrox"
            max_o2 = 40
            max_stages = 1
            dive_center_notes = "Recreational decompression bridge course. Allows up to 15 minutes staged deco using recreational equipment or single stage up to 40% O2."
            upstream = ["Deep Diving", "Enriched Air Nitrox"]
            downstream = ["XR Nitrox", "Extended Range (XR)"]

        elif "tec sidemount" in norm_name or "xr sidemount" in norm_name:
            category = c.get("category") or "Technical Track (Tecrec)"
            equiv_tier = "technical_foundation"
            progression_order = 250
            min_age = 18
            min_dives = 30
            depth_m = 40
            max_depth = "Varies by qualification"
            rigs = ["sidemount"]
            upstream = ["Advanced Open Water Diver"]
            downstream = ["Tec 40", "XR Nitrox"]

        elif "gas blender" in norm_name:
            category = "Specialties"
            equiv_tier = "specialty"
            progression_order = 150
            min_age = 18
            depth_m = 0
            max_depth = "N/A (Surface)"
            upstream = ["Enriched Air Diver (Nitrox)"]

        elif "extended range diver" in norm_name or "erd" in norm_name:
            category = "Technical Track"
            equiv_tier = "extended_range_deco"
            progression_order = 400
            min_age = 18
            min_dives = 100
            depth_m = 55
            max_depth = "55m (180ft)"
            deco_regime = "unlimited_decompression"
            bottom_gas = "air_or_trimix"
            max_o2 = 100
            max_stages = 2
            rigs = ["twinset", "sidemount"]
            quals = [
                "Conduct staged decompression dives to 55m using air or trimix.",
                "Deploy multiple decompression stages with up to 100% Oxygen."
            ]
            if "tdi" in acronym.lower():
                upstream = ["Decompression Procedures Diver", "Advanced Nitrox Diver"]
            elif "andi" in acronym.lower():
                upstream = ["Technical Tri-Mix Diver (TTM) (L3)"]
            else:
                upstream = ["Tec 45", "Decompression Procedures Diver"]
            downstream = ["Trimix Diver", "Advanced Trimix Diver"]

        elif "technical diver" in norm_name and "gue" not in acronym.lower() and "3" not in norm_name and "2" not in norm_name and "1" not in norm_name:
            category = "Technical Track"
            equiv_tier = "technical_decompression"
            progression_order = 400
            min_age = 18
            min_dives = 50
            depth_m = 54
            max_depth = "54m (180ft)"
            deco_regime = "unlimited_decompression"
            bottom_gas = "air_or_trimix"
            max_stages = 2
            rigs = ["twinset", "sidemount"]
            quals = ["Conduct deep technical staged decompression dives to 54m."]
            if "iantd" in acronym.lower():
                upstream = ["Deep DECO Diver", "Advanced Nitrox"]
                downstream = ["Normoxic Trimix", "Trimix Diver"]
            else:
                upstream = ["Decompression Procedures Diver"]
                downstream = ["Trimix Diver"]

        elif "deep deco" in norm_name or "safeair diver" in norm_name:
            category = "Technical Track"
            equiv_tier = "entry_technical_nitrox"
            progression_order = 300
            min_age = 18
            min_dives = 30
            depth_m = 40
            max_depth = "40m (130ft)"
            deco_regime = "limited_decompression"
            max_deco_min = 15
            max_stages = 1
            rigs = ["twinset", "sidemount"]
            quals = ["Limited staged decompression to 40m with technical nitrox stage."]
            if "iantd" in acronym.lower():
                upstream = ["Deep Diver", "Advanced Nitrox"]
                downstream = ["Technical Diver"]
            elif "andi" in acronym.lower():
                upstream = ["Complete SafeAir User (CSU) (L2)"]
                downstream = ["Technical Tri-Mix Diver (TTM) (L3)"]
            else:
                upstream = ["Deep Diver", "Advanced Nitrox Diver"]
                downstream = ["Extended Range Diver"]

        elif "technical tri-mix" in norm_name or "ttm" in norm_name:
            category = "Technical Track"
            equiv_tier = "normoxic_trimix"
            progression_order = 400
            min_age = 18
            min_dives = 50
            depth_m = 50
            max_depth = "50m"
            deco_regime = "unlimited_decompression"
            bottom_gas = "normoxic_trimix"
            upstream = ["Technical SafeAir Diver (TSD) (L3)"]
            downstream = ["Extended Range Diver (ERD) (L4)"]

        elif "technical sidemount" in norm_name and "tdi" in acronym.lower():
            category = "Technical Track"
            equiv_tier = "technical_foundation"
            progression_order = 250
            min_age = 18
            min_dives = 30
            depth_m = 40
            max_depth = "40m"
            rigs = ["sidemount"]
            upstream = ["Intro to Tech", "Advanced Nitrox Diver"]
            downstream = ["Decompression Procedures Diver"]

        elif "advanced wreck" in norm_name:
            category = "Technical Track"
            equiv_tier = "full_cave"
            progression_order = 350
            min_age = 18
            min_dives = 50
            depth_m = 40
            max_depth = "40m"
            overhead = "wreck_penetration"
            deco_regime = "unlimited_decompression"
            if "tdi" in acronym.lower():
                upstream = ["Advanced Nitrox Diver", "Decompression Procedures Diver"]
            elif "ssi" in acronym.lower():
                upstream = ["Advanced Adventurer"]
            else:
                upstream = ["Advanced Open Water Diver"]

        elif "tec 40" in norm_name or "xr nitrox" in norm_name or "deco 40" in norm_name:
            category = c.get("category") or "Technical Track (Tecrec)"
            equiv_tier = "entry_technical_nitrox"
            progression_order = 200
            min_age = 18
            min_dives = 30
            depth_m = 40
            max_depth = "40m (130ft)"
            deco_regime = "limited_decompression"
            max_deco_min = 15
            bottom_gas = "air_or_nitrox"
            max_o2 = 50
            max_stages = 1
            rigs = ["single_with_pony", "twinset", "sidemount"]
            quals = [
                "Conduct decompression dives to 40m with up to 10–15 minutes accumulated decompression.",
                "Use a single decompression gas up to 50% Enriched Air Nitrox for accelerated safety decompression.",
                "Operate technical dive equipment (manifolded doubles or sidemount with SPG redundancy)."
            ]
            if "padi" in acronym.lower():
                upstream = ["Advanced Open Water Diver (AOWD)", "Enriched Air Diver (Nitrox)", "Deep Diver", "Rescue Diver"]
                downstream = ["Tec 45"]
            elif "ssi" in acronym.lower():
                upstream = ["Deep Diving", "Enriched Air Nitrox"]
                downstream = ["Extended Range (XR)"]
            elif "raid" in acronym.lower():
                upstream = ["Explorer 30", "Deep 40"]
                downstream = ["Deco 50"]
            else:
                upstream = ["Advanced Open Water Diver", "Enriched Air Diver (Nitrox)", "Deep Diver"]
                downstream = ["Tec 45", "Extended Range (XR)", "Decompression Procedures Diver"]

        elif "tec 45" in norm_name or "decompression procedures" in norm_name:
            category = c.get("category") or "Technical Track (Tecrec)"
            equiv_tier = "technical_decompression"
            progression_order = 300
            min_age = 18
            min_dives = 50
            depth_m = 45
            max_depth = "45m (150ft)"
            deco_regime = "unlimited_decompression"
            bottom_gas = "air_or_nitrox"
            max_o2 = 100
            max_stages = 1
            rigs = ["twinset", "sidemount"]
            dive_center_notes = "The cornerstone technical course. Almost universally bundled with Advanced Nitrox by dive centers (AN/DP). Unlocks unlimited staged deco using 100% O2."
            quals = [
                "Conduct staged decompression dives to 45m without ceiling time limits.",
                "Deploy a single decompression stage cylinder filled with up to 100% Oxygen.",
                "Execute gas switching procedures and manage emergency stage failures."
            ]
            if "padi" in acronym.lower():
                upstream = ["Tec 40", "Rescue Diver"]
                downstream = ["Tec 50"]
            elif "tdi" in acronym.lower():
                upstream = ["Advanced Nitrox Diver"]
                downstream = ["Extended Range Diver", "Trimix Diver"]
            else:
                upstream = ["Tec 40", "Advanced Nitrox Diver"]
                downstream = ["Tec 50", "Extended Range (XR)"]

        elif "tec 50" in norm_name or norm_name == "extended range (xr)" or norm_name == "extended range" or "technical diver 1" in norm_name or "deco 50" in norm_name:
            category = c.get("category") or "Technical Track (Tecrec)"
            equiv_tier = "extended_range_deco"
            progression_order = 400
            min_age = 18
            min_dives = 100 if "gue" in acronym.lower() or "tec 50" in norm_name else 50
            depth_m = 51 if "gue" in acronym.lower() else (45 if "xr" in norm_name else 50)
            max_depth = f"{depth_m}m"
            deco_regime = "unlimited_decompression"
            bottom_gas = "triox_or_trimix" if "gue" in acronym.lower() else "air_or_trimix"
            max_o2 = 100
            max_stages = 2 if "tec 50" in norm_name else 1
            rigs = ["twinset", "sidemount"] if "gue" not in acronym.lower() else ["twinset"]
            mandatory_rig = "DIR Manifolded Twinset" if "gue" in acronym.lower() else None
            special_reqs = "GUE Fundamentals (Technical Pass) + 100 dives" if "gue" in acronym.lower() else "Tec 45 + 100 logged dives (20 deep, 20 EANx)"
            dive_center_notes = "Full accelerated technical decompression diver. Manages twinset and 1-2 stage cylinders (e.g., EAN50 + 100% O2). GUE strictly mandates Trimix/Triox."
            quals = [
                f"Execute technical decompression dives to {depth_m}m.",
                "Accelerate decompression using one or two stage cylinders up to 100% Oxygen.",
                "Use helium mixtures (Trimix/Triox) or air/nitrox to manage equivalent narcotic depth.",
                "Execute full team bailouts, manifold isolations, and lost deco gas protocols."
            ]
            if "gue" in acronym.lower():
                upstream = ["Fundamentals (Tec Pass)", "Rescue Primer"]
                downstream = ["Tech 60", "Technical Diver 2"]
            elif "padi" in acronym.lower():
                upstream = ["Tec 45", "Rescue Diver"]
                downstream = ["Tec Trimix 65"]
            elif "ssi" in acronym.lower():
                upstream = ["XR Nitrox", "Deep Diving"]
                downstream = ["Technical Extended Range"]
            elif "raid" in acronym.lower():
                upstream = ["Deco 40"]
                downstream = []
            else:
                upstream = ["Tec 45", "Decompression Procedures Diver"]
                downstream = ["Tec Trimix 65", "Technical Extended Range", "Trimix Diver"]

        elif "tech 60" in norm_name or "technical extended range" in norm_name or "tec trimix 65" in norm_name or "tec 65" in norm_name or "normoxic trimix" in norm_name or norm_name == "trimix diver":
            category = c.get("category") or "Technical Track (Tecrec)"
            equiv_tier = "normoxic_trimix"
            progression_order = 500
            min_age = 18
            min_dives = 100
            depth_m = depth_m or (60 if "tech 60" in norm_name or "technical extended range" in norm_name else 65)
            max_depth = f"{depth_m}m"
            deco_regime = "unlimited_decompression"
            bottom_gas = "normoxic_trimix"
            min_o2 = 18
            max_o2 = 100
            max_stages = 2
            rigs = ["twinset", "sidemount"] if "gue" not in acronym.lower() else ["twinset"]
            mandatory_rig = "DIR Manifolded Twinset + 2 Deco Stages" if "gue" in acronym.lower() else None
            special_reqs = "GUE Technical Diver 1 + 25 logged Tech 1 dives" if "gue" in acronym.lower() else None
            quals = [
                f"Conduct technical deep trimix dives to {depth_m}m.",
                "Breathe normoxic trimix (minimum 18% Oxygen) to eliminate nitrogen narcosis at depth.",
                "Manage multiple stage cylinders (bottom stage, travel gas, oxygen deco stage)."
            ]
            if "gue" in acronym.lower():
                upstream = ["Technical Diver 1"]
                downstream = ["Technical Diver 2"]
            elif "padi" in acronym.lower():
                upstream = ["Tec 50", "Rescue Diver"]
                downstream = ["Tec Trimix Diver"]
            elif "ssi" in acronym.lower():
                upstream = ["Extended Range (XR)"]
                downstream = ["Hypoxic Trimix"]
            elif "tdi" in acronym.lower():
                upstream = ["Decompression Procedures Diver", "Advanced Nitrox Diver"]
                downstream = ["Advanced Trimix Diver"]
            elif "iantd" in acronym.lower():
                upstream = ["Technical Diver"]
                downstream = ["Trimix Diver"]
            else:
                upstream = ["Technical Diver 1" if "gue" in acronym.lower() else "Tec 50", "Extended Range (XR)"]
                downstream = ["Technical Diver 2" if "gue" in acronym.lower() else "Tec Trimix Diver", "Hypoxic Trimix"]

        elif any(k in norm_name for k in ["hypoxic", "tec trimix diver", "technical diver 2", "advanced trimix", "tri-mix exploration"]):
            category = c.get("category") or "Technical Track (Tecrec)"
            equiv_tier = "hypoxic_trimix"
            progression_order = 600
            min_age = 18
            min_dives = 150
            depth_m = depth_m or 100
            max_depth = f"{depth_m}m (Unrestricted exploration)"
            deco_regime = "unlimited_decompression"
            bottom_gas = "hypoxic_trimix"
            min_o2 = 10
            max_o2 = 100
            max_stages = 3
            rigs = ["twinset", "sidemount"]
            special_reqs = "Normoxic Trimix + 150-200 logged dives (min 30 trimix/stage dives)."
            dive_center_notes = "Apex open circuit exploration. Hypoxic gases unbreathable at surface require designated travel gas and 3+ deco stages."
            quals = [
                "Conduct unrestricted deep technical exploration dives to 100m+.",
                "Deploy and manage hypoxic gas mixtures (<18% Oxygen) requiring travel gases.",
                "Coordinate surface support teams, habitat decompressions, and deep multi-gas schedules."
            ]
            if "gue" in acronym.lower():
                upstream = ["Technical Diver 1"]
                downstream = ["Technical Diver 3"]
            elif "padi" in acronym.lower():
                upstream = ["Tec Trimix 65", "Rescue Diver"]
                downstream = []
            elif "ssi" in acronym.lower():
                upstream = ["Technical Extended Range"]
                downstream = []
            elif "tdi" in acronym.lower():
                upstream = ["Trimix Diver"]
                downstream = []
            elif "iantd" in acronym.lower():
                upstream = ["Normoxic Trimix"]
                downstream = []
            else:
                upstream = ["Tec Trimix 65", "Technical Extended Range", "Normoxic Trimix"]

        elif "technical diver 3" in norm_name:
            category = c.get("category") or "Technical Track"
            equiv_tier = "extreme_exploration"
            progression_order = 700
            depth_m = 120
            max_depth = "120m+"
            upstream = ["Technical Diver 2"]

        # ==========================================
        # 6. SPECIALTIES
        # ==========================================
        elif "enriched air" in norm_name or "nitrox" in norm_name or "safeair" in norm_name:
            category = "Specialties"
            equiv_tier = "nitrox_specialty"
            progression_order = 110
            iso = "ISO 11107"
            min_age = 12
            min_dives = 0
            depth_m = depth_m or 30
            bottom_gas = "nitrox"
            max_o2 = 40
            dive_center_notes = "The single most popular and practical specialty worldwide. Essential for liveaboard diving to maximize bottom time."
            quals = [
                "Plan and dive with Enriched Air Nitrox mixtures from 22% to 40% Oxygen.",
                "Analyze cylinder oxygen percentage and set dive computer Maximum Operating Depth (MOD).",
                "Extend allowable no-decompression bottom time safely."
            ]
            if "padi" in acronym.lower():
                upstream = ["Open Water Diver (OWD)"]
            elif "ssi" in acronym.lower():
                upstream = ["Open Water Diver (OWD)"]
            elif "raid" in acronym.lower():
                upstream = ["Open Water 20"]
            else:
                upstream = ["Open Water Diver"]

        elif "deep" in norm_name:
            category = "Specialties"
            equiv_tier = "deep_specialty"
            progression_order = 220
            min_age = 15
            min_dives = 10
            depth_m = 40
            max_depth = "40m (130ft)"
            quals = [
                "Plan and conduct recreational no-decompression dives to the absolute limit of 40m.",
                "Manage nitrogen narcosis, rapid gas consumption, and emergency pony bottles."
            ]
            if "padi" in acronym.lower():
                upstream = ["Advanced Open Water Diver (AOWD)"]
            elif "ssi" in acronym.lower():
                upstream = ["Advanced Adventurer"]
            elif "naui" in acronym.lower():
                upstream = ["Advanced Scuba Diver"]
            elif "sdi" in acronym.lower():
                upstream = ["Advanced Adventure Diver"]
            elif "raid" in acronym.lower():
                upstream = ["Explorer 30"]
            elif "iantd" in acronym.lower():
                upstream = ["Advanced Open Water"]
            else:
                upstream = ["Advanced Open Water Diver"]

        elif "solo" in norm_name or "self-reliant" in norm_name:
            category = "Specialties"
            equiv_tier = "solo_diver"
            progression_order = 3
            min_age = 21 if "sdi" in acronym.lower() else 18
            min_dives = 100
            depth_m = 30
            max_depth = "30m"
            rigs = ["single_with_pony", "twinset", "sidemount"]
            special_reqs = "100 logged dives + 200m gear swim test + redundant gas source."
            dive_center_notes = "Demands highest baseline experience (100 logged dives). Requires redundant gas supply (pony or doubles), redundant computer/timer, and DSMB with 30m line."
            quals = ["Independent diving without a buddy using redundant life support."]
            upstream = ["Advanced Open Water Diver"]

        elif norm_name == "dpv 1" or norm_name == "diver propulsion vehicle 1":
            category = "Specialties"
            equiv_tier = "specialty"
            progression_order = 100
            depth_m = 30
            max_depth = "30m (100ft)"
            dive_center_notes = "Basic underwater scooter handling, towing, gas management, and runaway DPV drills."
            quals = ["Operate diver propulsion vehicles, execute towing and buddy ascents."]
            upstream = ["Fundamentals (Rec Pass)"]
            downstream = ["DPV 2"]

        elif norm_name == "dpv 2" or norm_name == "diver propulsion vehicle 2":
            category = "Specialties"
            equiv_tier = "specialty"
            progression_order = 200
            depth_m = 30
            max_depth = "30m+"
            dive_center_notes = "Advanced scooter exploration: multi-scooter towing, stage bottle manipulation, and extended navigation."
            quals = ["Advanced DPV operations with stage cylinders and multi-scooter towing."]
            upstream = ["DPV 1", "Technical Diver 1"]
            downstream = []

        elif "primer" in norm_name:
            category = "Foundations & Primers"
            equiv_tier = "technical_foundation"
            if "doubles" in norm_name:
                progression_order = 210
            elif "drysuit" in norm_name:
                progression_order = 220
            elif "navigation" in norm_name:
                progression_order = 230
            elif "rescue" in norm_name:
                progression_order = 240
            elif "triox" in norm_name:
                progression_order = 250
            else:
                progression_order = 200
            depth_m = 30
            upstream = ["Recreational Diver 1 (Open Water)", "Fundamentals (Rec Pass)"]

        elif "dpv" in norm_name or "propulsion vehicle" in norm_name:
            category = "Specialties"
            equiv_tier = "specialty"
            progression_order = 100
            depth_m = 30
            max_depth = "30m"
            upstream = ["Open Water Diver"]

        else:
            category = "Specialties"
            equiv_tier = "specialty"
            progression_order = 2
            min_age = 15
            min_dives = 5
            depth_m = depth_m or 30

        dur, tr_dives, class_hrs, summ = determine_training_metrics(norm_name, category, acronym, depth_m, deco_regime)
        course_duration = c.get("course_duration") or dur
        min_training_dives = c.get("min_training_dives") or tr_dives
        classroom_hours = c.get("classroom_hours") or class_hrs
        course_summary = c.get("course_summary") or summ or dive_center_notes

        enriched_certs.append({
            "name": name,
            "slug": slug,
            "category": category,
            "status": status,
            "version_year": version_year,
            "progression_order": progression_order,
            "superseded_by_name": superseded_by,
            "apparatus_type": apparatus,
            "is_unit_specific": is_unit_specific,
            "diluent_type": diluent,
            "overhead_environment": overhead,
            "max_depth": max_depth or (f"{depth_m}m" if depth_m else "Standard"),
            "max_depth_meters": depth_m,
            "depth_conditions": dive_conditions,
            "deco_regime": deco_regime,
            "max_deco_time_minutes": max_deco_min,
            "deco_time_limit": c.get("deco_time_limit") or ("No decompression" if deco_regime == "no_decompression" else f"Max {max_deco_min} min" if max_deco_min else "Unlimited accelerated deco"),
            "bottom_gas_type": bottom_gas,
            "gases": gases or ("Air" if bottom_gas == "air" else "Air / Nitrox up to 40% O2" if bottom_gas == "nitrox" else "Normoxic Trimix" if bottom_gas == "normoxic_trimix" else "Full Hypoxic Trimix" if bottom_gas == "hypoxic_trimix" else "Air"),
            "max_oxygen_percent": max_o2,
            "min_oxygen_percent": min_o2,
            "max_deco_stages": max_stages,
            "bailout_cylinders": bailout_cyls,
            "tanks": tanks or ("Single cylinder" if max_stages == 0 else "Doubles or Sidemount + 1 Stage" if max_stages == 1 else "Doubles or Sidemount + 2 Stages"),
            "allowed_configurations": rigs,
            "mandatory_rig": mandatory_rig,
            "min_age": min_age,
            "min_logged_dives": min_dives,
            "min_ccr_hours": min_ccr_hours,
            "special_entry_requirements": special_reqs,
            "unsupervised_buddy_diving": unsupervised,
            "prerequisites": prereqs_raw or (f"Min age {min_age}, {min_dives} logged dives" if min_dives > 0 else f"Min age {min_age}"),
            "dive_center_notes": dive_center_notes,
            "course_duration": course_duration,
            "min_training_dives": min_training_dives,
            "classroom_hours": classroom_hours,
            "course_summary": course_summary,
            "qualifications_summary": quals,
            "iso_standard": iso,
            "equivalency_tier": equiv_tier,
            "upstream_prerequisite_names": upstream,
            "downstream_unlocked_names": downstream,
        })

    refined_data.append({
        "acronym": acronym,
        "name": org_name,
        "slug": org_slug,
        "website": org.get("website"),
        "logo_url": org.get("logo_url"),
        "description": org.get("description"),
        "country": org.get("country"),
        "founded_year": org.get("founded_year"),
        "certifications": enriched_certs,
    })

output_file.parent.mkdir(parents=True, exist_ok=True)
with open(output_file, "w", encoding="utf-8") as f:
    json.dump(refined_data, f, indent=2, ensure_ascii=False)

print(f"Successfully compiled refined curriculum to {output_file} ({len(refined_data)} orgs, {sum(len(o['certifications']) for o in refined_data)} certs)")
