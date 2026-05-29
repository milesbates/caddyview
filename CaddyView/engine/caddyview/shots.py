"""Shot tracking — PRD F-09 (auto-log shots via GPS deltas; per-club dispersion)
and the §5.2 personalization loop (logged shots refine each club's profile).

Two layers:
  ShotLog        pure aggregation: feed Shots, get per-club distance + dispersion stats,
                 and derive an updated ClubProfile (closes the F-04 personalization loop).
  RoundRecorder  auto-detects shots from a GPS fix stream by spotting "settled" lies
                 (a run of fixes in a small radius) and measuring the delta between them.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field

from .geo import LatLon, haversine_yards
from .models import Club, ClubProfile, Course
from .positioning import nearest_hole

_EARTH_R_M = 6_371_000.0
_M_PER_YARD = 0.9144

# Shot auto-detection params.
SETTLE_FIXES = 3       # consecutive fixes needed to call the player "settled"
SETTLE_RADIUS = 6.0    # yards; spread allowed within a settled cluster
MIN_SHOT = 25.0        # yards; ignore sub-shot wandering / GPS noise (and putts)


def signed_lateral_yards(start: LatLon, target: LatLon, end: LatLon) -> float:
    """Perpendicular offset of `end` from the start->target line, in yards.
    Positive = right of the intended line, negative = left."""
    def xy(o: LatLon, q: LatLon) -> tuple[float, float]:
        east = math.radians(q.lon - o.lon) * math.cos(math.radians(o.lat)) * _EARTH_R_M
        north = math.radians(q.lat - o.lat) * _EARTH_R_M
        return east, north

    tx, ty = xy(start, target)
    ex, ey = xy(start, end)
    tlen = math.hypot(tx, ty)
    if tlen == 0:
        return 0.0
    cross = tx * ey - ty * ex          # >0 => end is left of the line
    return (-cross / tlen) / _M_PER_YARD


@dataclass(frozen=True)
class Shot:
    hole_number: int
    club: Club | None
    start: LatLon
    end: LatLon
    distance_yards: float
    lateral_yards: float               # + right / - left of the intended line


@dataclass(frozen=True)
class ClubStat:
    club: Club
    count: int
    avg_distance: float
    std_distance: float                # distance dispersion
    avg_lateral: float                 # directional bias (+ right / - left)
    std_lateral: float                 # left-right dispersion


@dataclass
class ShotLog:
    shots: list[Shot] = field(default_factory=list)

    def add(self, shot: Shot) -> None:
        self.shots.append(shot)

    def for_club(self, club: Club) -> list[Shot]:
        return [s for s in self.shots if s.club == club]

    def stats_by_club(self) -> dict[Club, ClubStat]:
        out: dict[Club, ClubStat] = {}
        clubs = {s.club for s in self.shots if s.club is not None}
        for club in clubs:
            ds = [s.distance_yards for s in self.for_club(club)]
            ls = [s.lateral_yards for s in self.for_club(club)]
            out[club] = ClubStat(
                club=club,
                count=len(ds),
                avg_distance=statistics.fmean(ds),
                std_distance=statistics.pstdev(ds) if len(ds) > 1 else 0.0,
                avg_lateral=statistics.fmean(ls),
                std_lateral=statistics.pstdev(ls) if len(ls) > 1 else 0.0,
            )
        return out

    def updated_profile(self, base: ClubProfile, min_samples: int = 3) -> ClubProfile:
        """Blend logged averages into the player's profile (§5.2 personalization).
        Clubs with fewer than `min_samples` shots keep their base value."""
        carry = dict(base.carry_yards)
        for club, stat in self.stats_by_club().items():
            if stat.count >= min_samples:
                carry[club] = round(stat.avg_distance, 1)
        return ClubProfile(carry)


class RoundRecorder:
    """Segments a GPS fix stream into shots. Call `address(club)` when the player
    sets up over the ball, then keep feeding `update(pos)`; a shot is logged when a
    new settled lie appears more than MIN_SHOT from the previous one."""

    def __init__(self, course: Course) -> None:
        self.course = course
        self.log = ShotLog()
        self._buffer: list[LatLon] = []
        self._current_lie: LatLon | None = None
        self._current_hole: int = 0
        self._current_target: LatLon | None = None
        self._pending_club: Club | None = None

    def address(self, club: Club) -> None:
        """Record the club about to be hit from the current lie."""
        self._pending_club = club

    def _settled_centroid(self) -> LatLon | None:
        if len(self._buffer) < SETTLE_FIXES:
            return None
        window = self._buffer[-SETTLE_FIXES:]
        clat = sum(p.lat for p in window) / len(window)
        clon = sum(p.lon for p in window) / len(window)
        c = LatLon(clat, clon)
        if all(haversine_yards(c, p) <= SETTLE_RADIUS for p in window):
            return c
        return None

    def _set_lie(self, lie: LatLon) -> None:
        # Attribute the lie to its nearest-corridor hole (stateless): more accurate
        # for shot logging than the hysteretic tracker, which clings to the prior hole
        # near adjacent tees/greens.
        self._current_lie = lie
        hole = nearest_hole(self.course, lie)
        self._current_hole = hole.number
        self._current_target = hole.green.center

    def update(self, pos: LatLon) -> Shot | None:
        self._buffer.append(pos)
        if len(self._buffer) > SETTLE_FIXES:
            self._buffer.pop(0)

        settled = self._settled_centroid()
        if settled is None:
            return None

        if self._current_lie is None:           # first lie of the round (e.g. the tee)
            self._set_lie(settled)
            return None

        gap = haversine_yards(self._current_lie, settled)
        if gap < MIN_SHOT:                        # same lie, just refine
            return None
        if self._pending_club is None:            # walked to a new lie without hitting
            self._set_lie(settled)                # (e.g. green -> next tee): relocate, no shot
            return None

        shot = Shot(
            hole_number=self._current_hole,
            club=self._pending_club,
            start=self._current_lie,
            end=settled,
            distance_yards=gap,
            lateral_yards=signed_lateral_yards(
                self._current_lie, self._current_target or settled, settled),
        )
        self.log.add(shot)
        self._set_lie(settled)
        self._pending_club = None                 # require a fresh club at the next lie
        return shot
