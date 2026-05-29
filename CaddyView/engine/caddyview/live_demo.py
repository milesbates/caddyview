"""End-to-end live demo: real course geometry + live wind through the engine.

    python -m caddyview.live_demo

Loads Pebble Beach from OpenStreetMap (Overpass), fetches current wind from
Open-Meteo, runs the caddy engine, and speaks the advice. Falls back to the
cached fixture / calm wind if the network is unavailable (PRD F-08 offline mode).
"""

from __future__ import annotations

import os
from pathlib import Path

from .audio import speak_advice, speak_distances
from .engine import CaddyEngine
from .geo import LatLon, haversine_yards
from .models import Lie, Wind
from .providers import OpenMeteoProvider, OverpassProvider
from .providers.cache import load_course, save_course
from .providers.net import NetworkError
from .sample_data import sample_player

COURSE_NAME = "Pebble Beach Golf Course"
PEBBLE = LatLon(36.5674, -121.9490)
_FIXTURE = Path(__file__).parent.parent / "tests" / "fixtures" / "pebble_overpass.json"


def _load_course():
    try:
        course = OverpassProvider().load_course(COURSE_NAME)
        print(f"[course] loaded {course.name} live from OpenStreetMap")
        return course
    except NetworkError as e:
        print(f"[course] network unavailable ({e}); using cached fixture")
        from .providers.courses import build_course_from_overpass
        import json
        data = json.loads(_FIXTURE.read_text(encoding="utf-8"))
        return build_course_from_overpass(COURSE_NAME, data)


def _load_wind() -> Wind:
    try:
        w = OpenMeteoProvider().current_wind(PEBBLE)
        print(f"[weather] live wind {w.speed_mph:.0f} mph from {w.from_deg:.0f} deg")
        return w
    except NetworkError as e:
        print(f"[weather] network unavailable ({e}); assuming calm")
        return Wind.calm()


def main() -> None:
    course = _load_course()
    wind = _load_wind()
    engine = CaddyEngine(sample_player())

    # Prove offline mode: cache the course and reload it.
    cache_path = Path(os.getenv("TEMP", "/tmp")) / "caddyview_pebble.json"
    save_course(course, cache_path)
    course = load_course(cache_path)
    print(f"[cache] round-tripped course to {cache_path} ({len(course.holes)} holes)\n")

    print(f"=== {course.name} — live ===")
    for num in (7, 18):
        hole = course.hole(num)
        # Stand on the tee for par 3s; 150 short of center for the long closer.
        if hole.par == 3:
            player = hole.tee
        else:
            frac = max(0.0, 1 - 150 / haversine_yards(hole.tee, hole.green.center))
            player = LatLon(
                hole.tee.lat + (hole.green.center.lat - hole.tee.lat) * frac,
                hole.tee.lon + (hole.green.center.lon - hole.tee.lon) * frac,
            )
        d = engine.distances(player, hole)
        advice = engine.recommend(player, hole, wind=wind, lie=Lie.FAIRWAY)
        print(f"\n[Hole {hole.number}, par {hole.par}]")
        print("  Distances:", speak_distances(d))
        print("  Caddy:    ", speak_advice(advice))
        haz = engine.hazards_in_range(player, hole)
        if haz:
            hz = haz[0]
            print(f"  Hazard:    {hz.hazard.name} {hz.side} — carry {round(hz.distance)}")
    print()


if __name__ == "__main__":
    main()
