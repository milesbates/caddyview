"""CaddyView core decision engine.

Pure, platform-independent caddy logic: GPS distances, wind/elevation/lie-adjusted
club recommendations, spoken-caddy output, and voice intent parsing. This is the
reference implementation that ports into the iOS glasses app (see project README).
"""

from .geo import LatLon, haversine_yards, bearing_deg, offset
from .models import (
    Club, ClubProfile, Hazard, HazardKind, Green, Hole, Course, Wind, Lie, LIE_FACTORS,
)
from .engine import CaddyEngine, HoleDistances, ShotAdvice
from .audio import speak_advice, speak_distances
from .voice import parse_intent, Intent

__all__ = [
    "LatLon", "haversine_yards", "bearing_deg", "offset",
    "Club", "ClubProfile", "Hazard", "HazardKind", "Green", "Hole", "Course",
    "Wind", "Lie", "LIE_FACTORS",
    "CaddyEngine", "HoleDistances", "ShotAdvice",
    "speak_advice", "speak_distances",
    "parse_intent", "Intent",
]
