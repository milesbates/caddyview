"""Auto shot-tracking demo (PRD F-09): feed a GPS track, get per-club dispersion.

    python -m caddyview.shot_tracking_demo

Simulates a player hitting known clubs across several real Pebble holes, lets the
RoundRecorder detect each shot from GPS deltas, then prints per-club stats and the
personalization-updated profile.
"""

from __future__ import annotations

import json
import math
import random
from pathlib import Path

from .geo import LatLon, bearing_deg, offset
from .models import Club
from .providers.courses import build_course_from_overpass
from .sample_data import sample_player
from .shots import RoundRecorder

_FIXTURE = Path(__file__).parent.parent / "tests" / "fixtures" / "pebble_overpass.json"
_M = 0.9144


def _advance(p: LatLon, yards: float, brg: float, lateral: float = 0.0) -> LatLon:
    """Move `yards` along bearing `brg` from p, with `lateral` yds of right(+) offset."""
    north = yards * math.cos(math.radians(brg)) - lateral * math.sin(math.radians(brg))
    east = yards * math.sin(math.radians(brg)) + lateral * math.cos(math.radians(brg))
    return offset(p, north, east)


def _settle(rec: RoundRecorder, p: LatLon, rng) -> None:
    for _ in range(3):
        jp = LatLon(p.lat + rng.uniform(-1e-5, 1e-5), p.lon + rng.uniform(-1e-5, 1e-5))
        rec.update(jp)


def _move(rec: RoundRecorder, a: LatLon, b: LatLon, rng) -> None:
    # Intermediate fixes spaced far enough apart that they don't look "settled".
    for i in (1, 2, 3):
        t = i / 4
        rec.update(LatLon(a.lat + (b.lat - a.lat) * t, a.lon + (b.lon - a.lon) * t))


def main() -> None:
    course = build_course_from_overpass(
        "Pebble Beach Golf Course", json.loads(_FIXTURE.read_text(encoding="utf-8")))
    rec = RoundRecorder(course)
    rng = random.Random(11)

    # Play the tee shot + approach on four holes; vary the driver outcome to build stats.
    for n, drive_var in ((1, +6), (2, -8), (3, +2), (6, -4)):
        h = course.hole(n)
        brg = bearing_deg(h.tee, h.green.center)
        lie = h.tee
        _settle(rec, lie, rng)

        # Tee shot with the driver (~230 +/- variation, small lateral miss).
        rec.address(Club.DR)
        landing = _advance(lie, 230 + drive_var, brg, lateral=rng.uniform(-12, 12))
        _move(rec, lie, landing, rng)
        _settle(rec, landing, rng)

        # Approach toward the green with a mid-iron.
        rec.address(Club.I7)
        approach = _advance(landing, 150, bearing_deg(landing, h.green.center),
                            lateral=rng.uniform(-8, 8))
        _move(rec, landing, approach, rng)
        _settle(rec, approach, rng)

    print(f"=== Shot tracking — {len(rec.log.shots)} shots detected ===\n")
    print(f"  {'club':<8}{'n':>3}{'avg':>7}{'  std':>7}{'  bias':>8}{'  L/R disp':>11}")
    for club, s in sorted(rec.log.stats_by_club().items(), key=lambda kv: -kv[1].avg_distance):
        bias = f"{s.avg_lateral:+.0f}R" if s.avg_lateral >= 0 else f"{-s.avg_lateral:.0f}L"
        print(f"  {club.value:<8}{s.count:>3}{s.avg_distance:>7.0f}{s.std_distance:>7.1f}"
              f"{bias:>8}{s.std_lateral:>10.1f}y")

    print("\n  Personalization — driver carry in profile:")
    base = sample_player()
    updated = rec.log.updated_profile(base, min_samples=3)
    print(f"    base {base.carry_yards[Club.DR]:.0f}  ->  learned {updated.carry_yards[Club.DR]:.0f}")
    print()


if __name__ == "__main__":
    main()
