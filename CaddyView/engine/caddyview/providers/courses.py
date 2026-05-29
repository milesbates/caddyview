"""Course-map providers (PRD §8). Free path: OpenStreetMap via the Overpass API.

OSM tags used (golf=*):
  hole              line of play (tee -> green); carries `ref` (number) and `par`
  green / tee       playing-surface polygons
  bunker            sand hazard polygon
  water_hazard,
  lateral_water_hazard   water polygons

We fetch geometry, then assemble Course/Hole/Green/Hazard by associating each
green and hazard with the hole whose green-end / line it sits nearest to.
"""

from __future__ import annotations

from typing import Protocol

from ..geo import LatLon, haversine_yards
from ..models import Course, Green, Hazard, HazardKind, Hole
from . import geometry as g
from .net import post_form_json

OVERPASS_ENDPOINT = "https://overpass-api.de/api/interpreter"

_HAZARD_NEAR_HOLE_YARDS = 60.0  # only attach hazards this close to the line of play


class CourseProvider(Protocol):
    def load_course(self, name: str) -> Course: ...


# --- Overpass (free) ----------------------------------------------------------
class OverpassProvider:
    def __init__(self, endpoint: str = OVERPASS_ENDPOINT) -> None:
        self.endpoint = endpoint

    def _query(self, name: str) -> str:
        # Restrict to the named course's area so overlapping courses don't bleed in.
        return f"""
[out:json][timeout:60];
area[name="{name}"][leisure=golf_course]->.a;
(
  way(area.a)[golf=hole];
  way(area.a)[golf=green];
  way(area.a)[golf=bunker];
  way(area.a)[golf=water_hazard];
  way(area.a)[golf=lateral_water_hazard];
);
out tags geom;
""".strip()

    def load_course(self, name: str) -> Course:
        data = post_form_json(self.endpoint, {"data": self._query(name)})
        return build_course_from_overpass(name, data)

    def load_courses(self, name: str) -> list[Course]:
        """Like load_course, but returns every routing when an area holds more than
        one (e.g. Tenison Park's Highlands + Glen)."""
        data = post_form_json(self.endpoint, {"data": self._query(name)})
        return build_courses_from_overpass(name, data)


# --- Pure parser (testable on a recorded fixture, no network) -----------------
def _geom(el: dict) -> list[LatLon]:
    return [LatLon(p["lat"], p["lon"]) for p in el.get("geometry", [])]


def _hazard_kind(golf_tag: str) -> HazardKind:
    if golf_tag == "bunker":
        return HazardKind.BUNKER
    return HazardKind.WATER  # water_hazard / lateral_water_hazard


def _group_by_golf(overpass_json: dict) -> dict[str, list[dict]]:
    by_golf: dict[str, list[dict]] = {}
    for el in overpass_json.get("elements", []):
        tag = (el.get("tags") or {}).get("golf")
        if tag:
            by_golf.setdefault(tag, []).append(el)
    return by_golf


def _extract_raw_holes(by_golf: dict[str, list[dict]]) -> list[dict]:
    """Holes as dicts with a unique `uid` (tee = first vertex, green-end = last)."""
    raw_holes = []
    for uid, el in enumerate(by_golf.get("hole", [])):
        coords = _geom(el)
        tags = el["tags"]
        if len(coords) < 2 or "ref" not in tags:
            continue
        try:
            number = int(tags["ref"])
            par = int(tags.get("par", 0)) or _par_guess(coords)
        except ValueError:
            continue
        raw_holes.append({
            "uid": uid, "number": number, "par": par,
            "tee": coords[0], "green_end": coords[-1],
        })
    raw_holes.sort(key=lambda h: h["number"])
    return raw_holes


def _split_into_routings(raw_holes: list[dict]) -> list[list[dict]]:
    """Split one OSM area into separate routings when hole numbers repeat.

    Some clubs (e.g. Tenison Park = Highlands + Glen) tag two 18-hole courses under
    one named area. We detect the repeat, seed on the duplicated hole, and assign
    every hole to its nearest seed by tee location.
    """
    from collections import Counter

    counts = Counter(h["number"] for h in raw_holes)
    multiplicity = max(counts.values()) if counts else 1
    if multiplicity == 1:
        return [raw_holes]

    by_num: dict[int, list[dict]] = {}
    for h in raw_holes:
        by_num.setdefault(h["number"], []).append(h)
    numbers = sorted(by_num)

    # Seed one routing per copy of the first fully-duplicated hole number, then walk
    # the routing in play order: hole N's green-end should sit next to hole N+1's tee.
    seed_num = next(n for n in numbers if len(by_num[n]) == multiplicity)
    routings: list[list[dict]] = [[h] for h in by_num[seed_num]]

    for n in numbers:
        if n == seed_num:
            continue
        cands = list(by_num[n])
        if len(cands) == len(routings):
            # Bijective greedy: globally smallest green-end -> tee hops first.
            pairs = sorted(
                (haversine_yards(routings[ri][-1]["green_end"], c["tee"]), ri, ci)
                for ci, c in enumerate(cands)
                for ri in range(len(routings))
            )
            taken_r: set[int] = set()
            taken_c: set[int] = set()
            for _d, ri, ci in pairs:
                if ri in taken_r or ci in taken_c:
                    continue
                routings[ri].append(cands[ci])
                taken_r.add(ri)
                taken_c.add(ci)
        else:  # uneven counts (incomplete data): fall back to nearest routing
            for c in cands:
                ri = min(range(len(routings)),
                         key=lambda ri: haversine_yards(routings[ri][-1]["green_end"], c["tee"]))
                routings[ri].append(c)

    for r in routings:
        r.sort(key=lambda h: h["number"])
    # North-to-south for stable, deterministic ordering/labels.
    routings.sort(key=lambda r: -g.centroid([h["tee"] for h in r]).lat)
    return routings


def _assemble_course(
    name: str, subset: list[dict], all_holes: list[dict], by_golf: dict[str, list[dict]],
) -> Course:
    """Build one Course from `subset`. Features are matched to the globally nearest
    hole, then kept only if that hole belongs to this routing — so a Glen green never
    lands on a Highlands hole."""
    subset_uids = {h["uid"] for h in subset}

    # Greens -> owning hole (closest green-end), best green per hole kept.
    green_for_uid: dict[int, list[LatLon]] = {}
    for el in by_golf.get("green", []):
        poly = _geom(el)
        if len(poly) < 3:
            continue
        c = g.centroid(poly)
        owner = min(all_holes, key=lambda h: haversine_yards(c, h["green_end"]))
        if owner["uid"] not in subset_uids:
            continue
        prev = green_for_uid.get(owner["uid"])
        if prev is None or haversine_yards(c, owner["green_end"]) < haversine_yards(
            g.centroid(prev), owner["green_end"]
        ):
            green_for_uid[owner["uid"]] = poly

    # Hazards -> owning hole, within range of its line of play.
    hazards_for_uid: dict[int, list[Hazard]] = {h["uid"]: [] for h in subset}
    for tag in ("bunker", "water_hazard", "lateral_water_hazard"):
        for el in by_golf.get(tag, []):
            poly = _geom(el)
            if not poly:
                continue
            c = g.centroid(poly)
            owner = min(all_holes, key=lambda h: haversine_yards(c, h["green_end"]))
            if owner["uid"] not in subset_uids:
                continue
            tee, gend = owner["tee"], owner["green_end"]
            d_line = min(haversine_yards(c, tee), haversine_yards(c, gend))
            if d_line > _HAZARD_NEAR_HOLE_YARDS and tag == "bunker":
                continue  # far bunkers (other holes / practice) are noise
            hazards_for_uid[owner["uid"]].append(Hazard(
                kind=_hazard_kind(tag),
                name=(el["tags"].get("name") or f"{_hazard_kind(tag).value}"),
                carry_point=g.farthest_from(tee, poly),  # carry the far edge to clear
                side=g.side_of_line(tee, gend, c),
            ))

    holes: list[Hole] = []
    for h in subset:
        poly = green_for_uid.get(h["uid"])
        if not poly:
            continue
        front, center, back = g.green_fcb(h["tee"], poly)
        holes.append(Hole(
            number=h["number"], par=h["par"], tee=h["tee"],
            green=Green(front=front, center=center, back=back),
            hazards=hazards_for_uid[h["uid"]],
            elevation_delta_ft=0.0,  # OSM lacks elevation; fill from a DEM later (PRD §8)
        ))
    if not holes:
        raise ValueError(f"Course {name!r}: holes found but no greens could be matched")
    return Course(name=name, holes=holes)


def build_courses_from_overpass(name: str, overpass_json: dict) -> list[Course]:
    """Build one or more Courses from an Overpass response (handles multi-routing areas)."""
    by_golf = _group_by_golf(overpass_json)
    raw_holes = _extract_raw_holes(by_golf)
    if not raw_holes:
        raise ValueError(f"No golf=hole ways with refs found for course {name!r}")

    routings = _split_into_routings(raw_holes)
    if len(routings) == 1:
        return [_assemble_course(name, routings[0], raw_holes, by_golf)]

    labels = _routing_labels(len(routings))
    return [
        _assemble_course(f"{name} ({label})", subset, raw_holes, by_golf)
        for label, subset in zip(labels, routings)
    ]


def build_course_from_overpass(name: str, overpass_json: dict) -> Course:
    """Single-course convenience wrapper (returns the first routing)."""
    return build_courses_from_overpass(name, overpass_json)[0]


def _routing_labels(n: int) -> list[str]:
    if n == 2:
        return ["North", "South"]
    return [f"Routing {i + 1}" for i in range(n)]


def _par_guess(coords: list[LatLon]) -> int:
    """Fallback par from hole length when the OSM `par` tag is missing."""
    yards = haversine_yards(coords[0], coords[-1])
    if yards < 260:
        return 3
    if yards < 470:
        return 4
    return 5


# --- Licensed path placeholder (PRD §8: Golfbert / USGA GIS) ------------------
class GolfbertProvider:
    """Drop-in for the licensed Golfbert feed once credentials are available."""

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    def load_course(self, name: str) -> Course:  # pragma: no cover - needs paid key
        raise NotImplementedError(
            "Golfbert provider needs API credentials; use OverpassProvider for the free path."
        )
