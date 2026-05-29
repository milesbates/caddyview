"""Curated registry of courses CaddyView ships with.

Each entry pins the exact OpenStreetMap course name plus an approximate lat/lon
(for "nearest course" auto-suggest at round start, PRD §7.1). `load_known` pulls
the live geometry; clubs with multiple routings (e.g. Tenison) return >1 Course.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..geo import LatLon
from ..models import Course
from .courses import OverpassProvider


@dataclass(frozen=True)
class CourseRef:
    key: str
    osm_name: str
    location: LatLon
    note: str = ""


KNOWN_COURSES: list[CourseRef] = [
    CourseRef("pebble-beach", "Pebble Beach Golf Course",
              LatLon(36.5674, -121.9490), "Pebble Beach, CA"),
    CourseRef("ut-golf-club", "University of Texas Golf Club",
              LatLon(30.3574, -97.8914), "Steiner Ranch, Austin, TX — 18 holes, par 70"),
    CourseRef("tenison-park", "Tenison Park Golf Course",
              LatLon(32.7965, -96.7343),
              "Dallas, TX — two routings (Highlands & Glen); loads as North/South"),
]

_BY_KEY = {c.key: c for c in KNOWN_COURSES}


def get_ref(key: str) -> CourseRef:
    try:
        return _BY_KEY[key]
    except KeyError:
        raise KeyError(f"Unknown course {key!r}; known: {sorted(_BY_KEY)}") from None


def load_known(key: str, provider: OverpassProvider | None = None) -> list[Course]:
    """Load a registered course's routings (live). Returns a list (usually length 1)."""
    ref = get_ref(key)
    provider = provider or OverpassProvider()
    return provider.load_courses(ref.osm_name)
