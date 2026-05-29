"""Real-time round demo (PRD F-01): walk a GPS track across real holes and watch
CaddyView auto-detect the hole, the section, and speak as you go.

    python -m caddyview.live_round_demo

Uses the cached Pebble Beach fixture so it's deterministic and offline. Swap in
`OverpassProvider().load_course(...)` + `OpenMeteoProvider().current_wind(...)` for live.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

from .engine import CaddyEngine
from .geo import LatLon
from .models import Wind
from .positioning import LiveRound, Section
from .providers.courses import build_course_from_overpass
from .sample_data import sample_player

_FIXTURE = Path(__file__).parent.parent / "tests" / "fixtures" / "pebble_overpass.json"
_M_PER_YARD = 0.9144


def _lerp(a: LatLon, b: LatLon, t: float) -> LatLon:
    return LatLon(a.lat + (b.lat - a.lat) * t, a.lon + (b.lon - a.lon) * t)


def _jitter(p: LatLon, yards: float, rng: random.Random) -> LatLon:
    # ~`yards` of GPS noise in a random direction.
    dlat = (rng.uniform(-1, 1) * yards * _M_PER_YARD) / 111_320.0
    dlon = (rng.uniform(-1, 1) * yards * _M_PER_YARD) / 92_000.0
    return LatLon(p.lat + dlat, p.lon + dlon)


def _walk(course, hole_numbers, rng) -> list[LatLon]:
    """Tee -> green for each hole, with light GPS jitter."""
    track: list[LatLon] = []
    for n in hole_numbers:
        h = course.hole(n)
        for i in range(7):  # 7 fixes from tee to green
            track.append(_jitter(_lerp(h.tee, h.green.center, i / 6), 3.0, rng))
    return track


def main() -> None:
    course = build_course_from_overpass(
        "Pebble Beach Golf Course", json.loads(_FIXTURE.read_text(encoding="utf-8")))
    rnd = LiveRound(course, CaddyEngine(sample_player()), wind=Wind(speed_mph=10, from_deg=290))
    rng = random.Random(7)

    print("=== Real-time round — Pebble Beach (simulated GPS walk, holes 1-3) ===\n")
    for pos in _walk(course, [1, 2, 3], rng):
        upd, line = rnd.update(pos)
        p = upd.position
        if upd.event:
            print(f"  >> EVENT: {upd.event}")
        tag = f"H{p.hole.number}/{p.section.value:<7}" if p else "??"
        dist = f"{round(p.distance_to_center):>3}y to center" if p else ""
        say = f' "{line}"' if line and p and p.section in (Section.TEE, Section.GREEN) else ""
        print(f"  [{tag}] {dist}{say}")
    print()


if __name__ == "__main__":
    main()
