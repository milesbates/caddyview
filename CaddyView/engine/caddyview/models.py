"""Domain models for a course, the player, conditions, and the ball's lie."""

from __future__ import annotations

import enum
from dataclasses import dataclass, field

from .geo import LatLon


class Club(str, enum.Enum):
    DR = "Driver"
    W3 = "3-wood"
    H4 = "4-hybrid"
    I5 = "5-iron"
    I6 = "6-iron"
    I7 = "7-iron"
    I8 = "8-iron"
    I9 = "9-iron"
    PW = "Pitching wedge"
    GW = "Gap wedge"
    SW = "Sand wedge"
    LW = "Lob wedge"


@dataclass(frozen=True)
class ClubProfile:
    """A player's personal averages. `carry_yards` is still-air carry per club.

    Maps to PRD F-04 / §5.2 Personalization Engine: learned per club per user.
    """

    carry_yards: dict[Club, float]

    @staticmethod
    def default_mid_handicap() -> "ClubProfile":
        # Representative ~12-HCP "Weekend Warrior" (PRD persona 1).
        return ClubProfile({
            Club.DR: 230, Club.W3: 210, Club.H4: 195, Club.I5: 180, Club.I6: 168,
            Club.I7: 156, Club.I8: 143, Club.I9: 130, Club.PW: 118, Club.GW: 105,
            Club.SW: 88, Club.LW: 70,
        })


class HazardKind(str, enum.Enum):
    WATER = "water"
    BUNKER = "bunker"
    OB = "out of bounds"


@dataclass(frozen=True)
class Hazard:
    kind: HazardKind
    name: str
    carry_point: LatLon   # the point you must carry to clear it
    side: str = ""        # e.g. "right", "short left" (for aim guidance)


@dataclass(frozen=True)
class Green:
    front: LatLon
    center: LatLon
    back: LatLon


@dataclass(frozen=True)
class Hole:
    number: int
    par: int
    tee: LatLon
    green: Green
    hazards: list[Hazard] = field(default_factory=list)
    # Elevation of green relative to a typical approach, in feet (+ = uphill).
    elevation_delta_ft: float = 0.0


@dataclass(frozen=True)
class Course:
    name: str
    holes: list[Hole]

    def hole(self, number: int) -> Hole:
        for h in self.holes:
            if h.number == number:
                return h
        raise KeyError(f"Hole {number} not in {self.name}")


@dataclass(frozen=True)
class Wind:
    """speed in mph; `from_deg` is the compass direction the wind blows FROM."""

    speed_mph: float
    from_deg: float

    @staticmethod
    def calm() -> "Wind":
        return Wind(0.0, 0.0)


class Lie(str, enum.Enum):
    TEE = "tee"
    FAIRWAY = "fairway"
    LIGHT_ROUGH = "light rough"
    THICK_ROUGH = "thick rough"
    SAND = "sand"
    HARDPAN = "hardpan"
    DIVOT = "divot"


# Carry retained vs a clean fairway lie (PRD §5.4 step 4: lie modifier).
LIE_FACTORS: dict[Lie, float] = {
    Lie.TEE: 1.00,
    Lie.FAIRWAY: 1.00,
    Lie.LIGHT_ROUGH: 0.95,
    Lie.THICK_ROUGH: 0.85,
    Lie.SAND: 0.80,
    Lie.HARDPAN: 0.93,
    Lie.DIVOT: 0.92,
}
