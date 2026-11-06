from pydantic import BaseModel, Field

# Tool Schemas for OpenAI Function Calling


class SearchDiveSitesTool(BaseModel):
    """Search for dive sites based on location, keywords, difficulty, and geography."""

    location: str | None = Field(
        None, description="City, island, or specific area name (e.g. 'Athens', 'Naxos')"
    )
    parent_region: str | None = Field(
        None, description="The larger administrative region (e.g. 'Attica', 'Cyclades')"
    )
    keywords: list[str] | None = Field(
        None,
        description="Specific features or types (e.g. ['wreck', 'cave', 'deep', 'highest_rated'])",
    )
    latitude: float | None = Field(
        None, description="Approximate latitude for spatial search"
    )
    longitude: float | None = Field(
        None, description="Approximate longitude for spatial search"
    )
    radius: float | None = Field(20.0, description="Search radius in kilometers")
    direction: str | None = Field(
        None,
        description="Cardinal direction relative to location (e.g. 'north', 'southeast')",
    )
    difficulty_level: int | None = Field(
        None, description="1 (Beginner) to 4 (Technical)"
    )


class SearchDiveRoutesTool(BaseModel):
    """Search for specific user-created dive routes and paths based on points of interest (POIs), marine life sightings in comments, or route types. Combined with 'location', this is the best way to find specific features like 'corals' in a specific area."""

    location: str | None = Field(
        None,
        description="General area, city, island, or dive site name to look for routes",
    )
    poi_types: list[str] | None = Field(
        None,
        description="Specific features marked on the route map. PREFER using this over 'poi_search' for common items like ['wreck', 'cave', 'coral', 'life', 'artifacts', 'hazard', 'rock', 'wall', 'canyon'].",
    )
    route_type: str | None = Field(None, description="'scuba', 'swim' or 'walk'")
    poi_search: str | None = Field(
        None,
        description="Specific text to search for inside marker comments. Use singular, root keywords (e.g., 'brain coral', not 'brain corals') for better matches.",
    )
    latitude: float | None = Field(
        None, description="Approximate latitude for spatial search"
    )
    longitude: float | None = Field(
        None, description="Approximate longitude for spatial search"
    )
    radius: float | None = Field(20.0, description="Search radius in kilometers")


class SearchDivingCentersTool(BaseModel):
    """Search for diving centers based on location and keywords. Use this to find courses and dive shop services."""

    location: str | None = Field(None, description="City, island, or region name")
    keywords: list[str] | None = Field(
        None, description="Specific services or names (e.g. ['PADI', 'nitrox'])"
    )
    latitude: float | None = Field(None, description="Approximate latitude")
    longitude: float | None = Field(None, description="Approximate longitude")
    radius: float | None = Field(30.0, description="Search radius in kilometers")


class SearchGearRentalTool(BaseModel):
    """Search for gear rental prices and diving centers that rent equipment (e.g., tanks, regulators, wetsuits)."""

    location: str | None = Field(None, description="City, island, or region name")
    keywords: list[str] | None = Field(
        None, description="Specific gear items (e.g. ['tank', 'regulator', 'wetsuit'])"
    )
    latitude: float | None = Field(None, description="Approximate latitude")
    longitude: float | None = Field(None, description="Approximate longitude")
    radius: float | None = Field(30.0, description="Search radius in kilometers")


class SearchMarineLifeTool(BaseModel):
    """Find dive sites where specific marine life can be seen. For more detailed user-reported sightings, also check dive routes."""

    marine_species: list[str] = Field(
        ...,
        description="Species to look for (e.g. ['turtles', 'monk seals', 'nudibranchs'])",
    )
    location: str | None = Field(None, description="Preferred area for the search")
    latitude: float | None = Field(None, description="Approximate latitude")
    longitude: float | None = Field(None, description="Approximate longitude")


class CalculateDivingPhysicsTool(BaseModel):
    """Perform diving calculations like MOD, SAC, EAD, or Minimum Gas."""

    calculation_type: str = Field(
        ...,
        description="Type of calculation: 'mod', 'sac', 'best_mix', 'ead_end', or 'min_gas'",
    )
    depth: float | None = Field(None, description="Depth in meters")
    o2_percent: float | None = Field(
        None, description="Oxygen percentage (e.g. 21.0, 32.0)"
    )
    he_percent: float | None = Field(
        None, description="Helium percentage (e.g. 0.0, 30.0)"
    )
    duration: float | None = Field(
        None, description="Bottom time or segment duration in minutes"
    )
    tank_volume: float | None = Field(12.0, description="Tank size in liters")
    start_pressure: float | None = Field(
        None, description="Starting tank pressure in bar"
    )
    end_pressure: float | None = Field(None, description="Ending tank pressure in bar")
    sac_rate: float | None = Field(
        None, description="Surface Air Consumption rate in L/min"
    )
    pp_o2_max: float | None = Field(
        1.4,
        description="Maximum partial pressure of oxygen. Assume 1.4 if not explicitly provided by the user.",
    )


class CompareCertificationsTool(BaseModel):
    """Compare technical specifications, depth limits, decompression regimes, gases, and prerequisites of 2 to 4 diving certifications."""

    courses_to_compare: list[str] = Field(
        ...,
        description="List of 2 to 4 course names or identifiers to compare (e.g., ['PADI Tec 40', 'SSI Extended Range Nitrox']).",
    )


class GetCertificationProgressionTool(BaseModel):
    """Explore scuba diving certification progression, prerequisites, unlocked next steps, and roadmaps.
    Can resolve from the logged-in user's profile certifications or a named current certification."""

    current_course_name: str | None = Field(
        None,
        description="Current certification held (e.g., 'Open Water Diver', 'Rescue Diver'). If omitted, uses the logged-in user's active certifications.",
    )
    target_course_name: str | None = Field(
        None,
        description="Target aspirational course (e.g., 'Tec 45', 'Full Cave', 'Divemaster') to find the full prerequisite path for.",
    )
    organization: str | None = Field(
        None,
        description="Filter to a specific agency (e.g., 'PADI', 'SSI', 'TDI', 'GUE').",
    )
    include_cross_agency: bool = Field(
        True,
        description="Whether to suggest equivalent courses in other agencies. Set to False if user asks only for their current/specified agency.",
    )


class FindCertificationsForDiveTool(BaseModel):
    """Find the diving certifications required or qualified to perform a dive with specific operational constraints (depth, decompression, gas, apparatus, environment), or for a specific named dive site in Divemap.
    Surfaces the minimum qualifying certification, checks user eligibility if logged in, and notes modular alternatives when applicable."""

    dive_site_name: str | None = Field(
        None,
        description="Name or partial name of a specific dive site in Divemap (e.g. 'Zenobia Wreck', 'HMHS Britannic', 'Elephant Cave'). When provided, automatically resolves depth, difficulty, and environmental constraints.",
    )
    target_depth_meters: float | None = Field(
        None,
        description="Target maximum depth of the dive in meters (e.g., 18, 30, 42, 60). Optional if dive_site_name is provided.",
    )
    requires_decompression: bool = Field(
        False,
        description="Whether the dive requires planned stage decompression stops (beyond standard safety stops).",
    )
    planned_deco_minutes: int | None = Field(
        None,
        description="Planned total decompression stop runtime in minutes (e.g., 10, 15, 25).",
    )
    gas_type: str | None = Field(
        None,
        description="Breathing gas planned: 'air', 'nitrox', 'trimix', 'helitrox', or 'oxygen'.",
    )
    apparatus_type: str | None = Field(
        "open_circuit",
        description="Diving apparatus: 'open_circuit', 'closed_circuit_rebreather', or 'semi_closed'.",
    )
    overhead_environment: str | None = Field(
        None,
        description="Overhead environment type if applicable: 'open_water', 'cavern', 'cave', or 'wreck_penetration'.",
    )
    organization: str | None = Field(
        None,
        description="Optional agency filter (e.g., 'PADI', 'SSI', 'TDI', 'GUE').",
    )


class GetDiveSiteDetailsTool(BaseModel):
    """Get detailed historical information, full descriptions, and access instructions for a specific named dive site."""

    site_name: str = Field(
        ...,
        description="The exact name of the dive site (e.g., 'Kyra Leni', 'Zenobia')",
    )


class SearchDivingTripsTool(BaseModel):
    """Find scheduled boat trips or diving excursions happening on specific dates."""

    location: str | None = Field(None, description="Where the trip is taking place")
    start_date: str | None = Field(None, description="YYYY-MM-DD")
    end_date: str | None = Field(None, description="YYYY-MM-DD")


class GetWeatherSuitabilityTool(BaseModel):
    """Get weather forecast and diving suitability for a specific location and time."""

    location: str | None = Field(None, description="Location name")
    latitude: float = Field(..., description="Latitude of the site")
    longitude: float = Field(..., description="Longitude of the site")
    date: str = Field(..., description="Target date in YYYY-MM-DD format")
    time: str | None = Field("10:00", description="Target time in HH:MM format")


class RecommendDiveSitesTool(BaseModel):
    """Get personalized dive site recommendations for the user based on their skills and location."""

    location: str | None = Field(None, description="Preferred area for recommendations")
    latitude: float | None = Field(None, description="Approximate latitude")
    longitude: float | None = Field(None, description="Approximate longitude")


class GetUserDiveLogsTool(BaseModel):
    """Retrieve the user's personal dive logs (history, dates, depths, sites)."""

    limit: int | None = Field(5, description="Number of recent dives to retrieve")
    dive_site_name: str | None = Field(
        None, description="Filter logs by a specific dive site"
    )


class GetReviewsAndCommentsTool(BaseModel):
    """Fetch user reviews, ratings, and comments for a specific dive site or diving center."""

    entity_type: str = Field(..., description="Must be 'dive_site' or 'diving_center'")
    entity_name: str = Field(..., description="Name of the dive site or diving center")


class AskUserForClarificationTool(BaseModel):
    """Ask the user for more information when the query is too ambiguous or missing vital data."""

    question: str = Field(..., description="The clarification question to ask the user")


# Helper to export as OpenAI tools format
CHAT_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_dive_sites",
            "description": SearchDiveSitesTool.__doc__,
            "parameters": SearchDiveSitesTool.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_dive_routes",
            "description": SearchDiveRoutesTool.__doc__,
            "parameters": SearchDiveRoutesTool.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_diving_centers",
            "description": SearchDivingCentersTool.__doc__,
            "parameters": SearchDivingCentersTool.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_marine_life",
            "description": SearchMarineLifeTool.__doc__,
            "parameters": SearchMarineLifeTool.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate_diving_physics",
            "description": CalculateDivingPhysicsTool.__doc__,
            "parameters": CalculateDivingPhysicsTool.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_gear_rental",
            "description": SearchGearRentalTool.__doc__,
            "parameters": SearchGearRentalTool.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compare_certifications",
            "description": CompareCertificationsTool.__doc__,
            "parameters": CompareCertificationsTool.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_certification_progression",
            "description": GetCertificationProgressionTool.__doc__,
            "parameters": GetCertificationProgressionTool.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "find_certifications_for_dive",
            "description": FindCertificationsForDiveTool.__doc__,
            "parameters": FindCertificationsForDiveTool.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_dive_site_details",
            "description": GetDiveSiteDetailsTool.__doc__,
            "parameters": GetDiveSiteDetailsTool.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_diving_trips",
            "description": SearchDivingTripsTool.__doc__,
            "parameters": SearchDivingTripsTool.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_weather_suitability",
            "description": GetWeatherSuitabilityTool.__doc__,
            "parameters": GetWeatherSuitabilityTool.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "recommend_dive_sites",
            "description": RecommendDiveSitesTool.__doc__,
            "parameters": RecommendDiveSitesTool.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_user_dive_logs",
            "description": GetUserDiveLogsTool.__doc__,
            "parameters": GetUserDiveLogsTool.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_reviews_and_comments",
            "description": GetReviewsAndCommentsTool.__doc__,
            "parameters": GetReviewsAndCommentsTool.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ask_user_for_clarification",
            "description": AskUserForClarificationTool.__doc__,
            "parameters": AskUserForClarificationTool.model_json_schema(),
        },
    },
]
