"""A small synthetic course + player, built with geo.offset so distances are exact.

Stands in for the licensed course-map DB (PRD §8) until a Golfbert/USGA feed is wired.
"""

from __future__ import annotations

from .geo import LatLon, offset
from .models import (
    ClubProfile, Course, Green, Hazard, HazardKind, Hole,
)

# Arbitrary clubhouse origin (somewhere in NC). Holes are laid out relative to it.
_ORIGIN = LatLon(35.9000, -79.0000)


def _green(center_north: float, center_east: float, depth: float = 16.0) -> Green:
    center = offset(_ORIGIN, center_north, center_east)
    return Green(
        front=offset(_ORIGIN, center_north - depth / 2, center_east),
        center=center,
        back=offset(_ORIGIN, center_north + depth / 2, center_east),
    )


def sample_course() -> Course:
    holes = [
        # Hole 4: par 3, ~162 yds, bunker right (PRD §7.2 example).
        Hole(
            number=4, par=3,
            tee=offset(_ORIGIN, 0, 0),
            green=_green(center_north=162, center_east=0),
            hazards=[
                Hazard(HazardKind.BUNKER, "greenside bunker",
                       carry_point=offset(_ORIGIN, 155, 8), side="right"),
            ],
            elevation_delta_ft=0.0,
        ),
        # Hole 7: par 4, ~412 yds, fairway bunker left at 230 (PRD §6.2 F-11 example).
        Hole(
            number=7, par=4,
            tee=offset(_ORIGIN, 0, 300),
            green=_green(center_north=412, center_east=300),
            hazards=[
                Hazard(HazardKind.BUNKER, "fairway bunker",
                       carry_point=offset(_ORIGIN, 230, 292), side="left"),
                Hazard(HazardKind.WATER, "pond",
                       carry_point=offset(_ORIGIN, 360, 308), side="short right"),
            ],
            elevation_delta_ft=-12.0,  # downhill approach
        ),
    ]
    return Course("Pinehollow GC (sample)", holes)


def sample_player() -> ClubProfile:
    return ClubProfile.default_mid_handicap()
