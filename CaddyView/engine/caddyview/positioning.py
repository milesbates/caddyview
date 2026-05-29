"""Live GPS hole/position matching — PRD F-01 (auto-hole detection) and §5.3 fusion.

Feed phone GPS fixes into a `RoundTracker`; it auto-detects the current hole, the
player's section of the hole (tee / fairway / green), and emits transition events as
the round progresses. `LiveRound` layers the caddy engine on top so each fix yields a
real-time spoken recommendation.

GPS comes from the **phone** (CoreLocation), not the glasses — the Meta toolkit does
not expose GNSS (see project README). This module is pure/offline-testable.
"""

from __future__ import annotations

import enum
import math
from dataclasses import dataclass

from .engine import CaddyEngine
from .geo import LatLon, bearing_deg, haversine_yards
from .models import Course, Hole, Lie, Wind

_EARTH_R_M = 6_371_000.0
_M_PER_YARD = 0.9144

# Section thresholds (yards).
TEE_RADIUS = 28.0
GREEN_RADIUS = 18.0
# Hysteresis: a new hole must beat the current one by this margin to take over,
# which stops the tracker flapping between adjacent/parallel holes.
SWITCH_MARGIN = 25.0
# Above this distance from the current hole's corridor, we're "between holes"
# and free to re-detect without needing the margin.
CORRIDOR_MAX = 70.0


def point_to_segment_yards(p: LatLon, a: LatLon, b: LatLon) -> float:
    """Distance from `p` to segment a->b, via a local equirectangular projection
    (accurate at course scale)."""
    def xy(o: LatLon, q: LatLon) -> tuple[float, float]:
        east = math.radians(q.lon - o.lon) * math.cos(math.radians(o.lat)) * _EARTH_R_M
        north = math.radians(q.lat - o.lat) * _EARTH_R_M
        return east, north

    px, py = xy(a, p)
    bx, by = xy(a, b)
    seg2 = bx * bx + by * by
    t = 0.0 if seg2 == 0 else max(0.0, min(1.0, (px * bx + py * by) / seg2))
    cx, cy = t * bx, t * by
    return math.hypot(px - cx, py - cy) / _M_PER_YARD


class Section(str, enum.Enum):
    TEE = "tee"
    FAIRWAY = "fairway"
    GREEN = "green"
    OFF = "off"  # not clearly on any hole


@dataclass(frozen=True)
class HolePosition:
    hole: Hole
    section: Section
    distance_to_tee: float
    distance_to_center: float
    corridor_distance: float   # perpendicular distance to the tee->green line


@dataclass(frozen=True)
class RoundUpdate:
    position: HolePosition | None
    event: str | None = None   # e.g. "started hole 7", "reached green on 1"


def _classify(course: Course, pos: LatLon, hole: Hole) -> HolePosition:
    d_tee = haversine_yards(pos, hole.tee)
    d_center = haversine_yards(pos, hole.green.center)
    corridor = point_to_segment_yards(pos, hole.tee, hole.green.center)
    if d_center <= GREEN_RADIUS:
        section = Section.GREEN
    elif d_tee <= TEE_RADIUS:
        section = Section.TEE
    elif corridor <= CORRIDOR_MAX:
        section = Section.FAIRWAY
    else:
        section = Section.OFF
    return HolePosition(hole, section, d_tee, d_center, corridor)


def nearest_hole(course: Course, pos: LatLon) -> Hole:
    """Hole whose tee->green corridor is nearest the player."""
    return min(course.holes,
               key=lambda h: point_to_segment_yards(pos, h.tee, h.green.center))


class RoundTracker:
    """Stateful hole/section matcher with hysteresis and transition events."""

    def __init__(self, course: Course) -> None:
        self.course = course
        self.current: Hole | None = None
        self._reached_green = False

    def update(self, pos: LatLon) -> RoundUpdate:
        candidate = nearest_hole(self.course, pos)
        event: str | None = None

        if self.current is None:
            self.current = candidate
            event = f"started hole {candidate.number}"
        elif candidate.number != self.current.number:
            cur_d = point_to_segment_yards(pos, self.current.tee, self.current.green.center)
            cand_d = point_to_segment_yards(pos, candidate.tee, candidate.green.center)
            # Switch if the candidate is clearly better, or we've left the current corridor.
            if cand_d + SWITCH_MARGIN < cur_d or cur_d > CORRIDOR_MAX:
                self.current = candidate
                self._reached_green = False
                event = f"started hole {candidate.number}"

        position = _classify(self.course, pos, self.current)
        if position.section == Section.GREEN and not self._reached_green:
            self._reached_green = True
            event = f"reached green on {self.current.number}"
        return RoundUpdate(position=position, event=event)


class LiveRound:
    """Composes positioning + the caddy engine into a real-time round feed."""

    def __init__(self, course: Course, engine: CaddyEngine, wind: Wind = Wind.calm()) -> None:
        self.tracker = RoundTracker(course)
        self.engine = engine
        self.wind = wind

    def update(self, pos: LatLon, lie: Lie = Lie.FAIRWAY) -> tuple[RoundUpdate, str | None]:
        """Return (positioning update, spoken caddy line) for this GPS fix."""
        upd = self.tracker.update(pos)
        if upd.position is None:
            return upd, None

        p = upd.position
        hole = p.hole
        if p.section == Section.GREEN:
            return upd, f"On the green at {hole.number}. {round(p.distance_to_center)} to center."
        if p.section == Section.OFF:
            return upd, None

        # Tee or fairway: recommend to the green center from the live position.
        advice = self.engine.recommend(pos, hole, wind=self.wind,
                                       lie=Lie.TEE if p.section == Section.TEE else lie)
        from .audio import speak_advice
        prefix = f"Hole {hole.number}, par {hole.par}. " if p.section == Section.TEE else ""
        return upd, prefix + speak_advice(advice)

    def heading(self, prev: LatLon, cur: LatLon) -> float:
        """Direction of play (deg) between two fixes — supports §5.3 direction sensing."""
        return bearing_deg(prev, cur)
