"""The caddy decision engine.

Given the player's GPS position, the hole, conditions, and the ball's lie, produce:
  - front / center / back distances and hazard carries (PRD F-02, F-03)
  - a wind- and elevation-adjusted "plays-like" distance (PRD F-04, F-06)
  - a club recommendation derated for the lie (PRD F-04, F-05, §5.4)

All tunable heuristics are module constants so they can be calibrated against the
PRD success metrics (§3.2) during Phase 1.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .geo import LatLon, bearing_deg, haversine_yards
from .models import Club, ClubProfile, Hazard, Hole, Lie, LIE_FACTORS, Wind

# --- Tunable heuristics (calibrate in Phase 1) --------------------------------
# Headwind costs more distance than a tailwind gives back (ball balloons into wind).
YARDS_PER_MPH_HEADWIND = 1.5
YARDS_PER_MPH_TAILWIND = 1.0
# Rule of thumb: ~3 ft of elevation change ≈ 1 yard of playing distance.
FT_PER_YARD_ELEVATION = 3.0
# Only call out hazards within this range of the player (PRD §5.3).
HAZARD_RANGE_YARDS = 50.0
# A crosswind stronger than this is worth an explicit aim note.
CROSSWIND_AIM_THRESHOLD_MPH = 8.0


@dataclass(frozen=True)
class HoleDistances:
    front: float
    center: float
    back: float


@dataclass(frozen=True)
class HazardCarry:
    hazard: Hazard
    distance: float       # straight-line distance to the hazard's carry point
    side: str


@dataclass(frozen=True)
class ShotAdvice:
    raw_yards: float          # GPS distance to target (green center by default)
    plays_like_yards: float   # after wind + elevation + lie
    wind_adjust: float        # +headwind / -tailwind, yards
    elevation_adjust: float   # +uphill / -downhill, yards
    lie: Lie
    club: Club
    club_carry: float         # the chosen club's lie-adjusted expected carry
    crosswind_mph: float      # signed: + = left-to-right, - = right-to-left
    aim_note: str


class CaddyEngine:
    def __init__(self, profile: ClubProfile) -> None:
        self.profile = profile

    # --- Distances (F-02) ---------------------------------------------------
    def distances(self, player: LatLon, hole: Hole) -> HoleDistances:
        g = hole.green
        return HoleDistances(
            front=haversine_yards(player, g.front),
            center=haversine_yards(player, g.center),
            back=haversine_yards(player, g.back),
        )

    # --- Hazards (F-03) -----------------------------------------------------
    def hazards_in_range(self, player: LatLon, hole: Hole) -> list[HazardCarry]:
        out: list[HazardCarry] = []
        for hz in hole.hazards:
            d = haversine_yards(player, hz.carry_point)
            if d <= HAZARD_RANGE_YARDS or hz.kind.value == "water":
                out.append(HazardCarry(hz, d, hz.side or hz.name))
        out.sort(key=lambda hc: hc.distance)
        return out

    # --- Wind decomposition (F-06) ------------------------------------------
    def _wind_components(self, player: LatLon, target: LatLon, wind: Wind) -> tuple[float, float]:
        """Return (along_track, cross_track) wind in mph.

        along_track > 0 => tailwind (helps); < 0 => headwind (hurts).
        cross_track > 0 => pushes left-to-right; < 0 => right-to-left.
        """
        if wind.speed_mph == 0:
            return 0.0, 0.0
        travel = bearing_deg(player, target)
        wind_to = (wind.from_deg + 180.0) % 360.0  # direction wind blows toward
        delta = math.radians(wind_to - travel)
        along = wind.speed_mph * math.cos(delta)
        cross = wind.speed_mph * math.sin(delta)
        return along, cross

    # --- Club recommendation (F-04, F-05) -----------------------------------
    def recommend(
        self,
        player: LatLon,
        hole: Hole,
        wind: Wind = Wind.calm(),
        lie: Lie = Lie.FAIRWAY,
        target: LatLon | None = None,
    ) -> ShotAdvice:
        tgt = target or hole.green.center
        raw = haversine_yards(player, tgt)

        along, cross = self._wind_components(player, tgt, wind)
        if along >= 0:  # tailwind shortens the shot
            wind_adjust = -along * YARDS_PER_MPH_TAILWIND
        else:           # headwind lengthens it
            wind_adjust = -along * YARDS_PER_MPH_HEADWIND  # -(neg) = positive
        elevation_adjust = hole.elevation_delta_ft / FT_PER_YARD_ELEVATION

        plays_like = raw + wind_adjust + elevation_adjust
        club, carry = self._pick_club(plays_like, lie)

        aim = self._aim_note(cross)
        return ShotAdvice(
            raw_yards=raw,
            plays_like_yards=plays_like,
            wind_adjust=wind_adjust,
            elevation_adjust=elevation_adjust,
            lie=lie,
            club=club,
            club_carry=carry,
            crosswind_mph=cross,
            aim_note=aim,
        )

    def _pick_club(self, target_yards: float, lie: Lie) -> tuple[Club, float]:
        """Pick the club whose lie-adjusted carry best covers `target_yards`.

        Prefer the shortest club that still reaches the target ("take enough club");
        if nothing reaches, take the longest available.
        """
        factor = LIE_FACTORS[lie]
        derated = {c: y * factor for c, y in self.profile.carry_yards.items()}
        reaching = {c: y for c, y in derated.items() if y >= target_yards}
        if reaching:
            club = min(reaching, key=lambda c: reaching[c])  # smallest carry that still reaches
            return club, derated[club]
        club = max(derated, key=lambda c: derated[c])        # longest club we have
        return club, derated[club]

    @staticmethod
    def _aim_note(cross_mph: float) -> str:
        if abs(cross_mph) < CROSSWIND_AIM_THRESHOLD_MPH:
            return ""
        side = "right" if cross_mph > 0 else "left"
        return f"aim {side} edge to hold the crosswind"
