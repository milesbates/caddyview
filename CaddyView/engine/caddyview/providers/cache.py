"""JSON disk cache for courses — backs PRD F-08 (offline mode).

The course map is downloaded once before the round and replayed with no signal.
"""

from __future__ import annotations

import json
from pathlib import Path

from ..geo import LatLon
from ..models import Course, Green, Hazard, HazardKind, Hole


def _ll(p: LatLon) -> dict:
    return {"lat": p.lat, "lon": p.lon}


def _to_ll(d: dict) -> LatLon:
    return LatLon(d["lat"], d["lon"])


def course_to_dict(course: Course) -> dict:
    return {
        "name": course.name,
        "holes": [
            {
                "number": h.number,
                "par": h.par,
                "tee": _ll(h.tee),
                "green": {"front": _ll(h.green.front), "center": _ll(h.green.center),
                          "back": _ll(h.green.back)},
                "elevation_delta_ft": h.elevation_delta_ft,
                "hazards": [
                    {"kind": hz.kind.value, "name": hz.name,
                     "carry_point": _ll(hz.carry_point), "side": hz.side}
                    for hz in h.hazards
                ],
            }
            for h in course.holes
        ],
    }


def course_from_dict(d: dict) -> Course:
    holes = []
    for h in d["holes"]:
        gr = h["green"]
        holes.append(Hole(
            number=h["number"], par=h["par"], tee=_to_ll(h["tee"]),
            green=Green(_to_ll(gr["front"]), _to_ll(gr["center"]), _to_ll(gr["back"])),
            elevation_delta_ft=h.get("elevation_delta_ft", 0.0),
            hazards=[
                Hazard(kind=HazardKind(hz["kind"]), name=hz["name"],
                       carry_point=_to_ll(hz["carry_point"]), side=hz.get("side", ""))
                for hz in h.get("hazards", [])
            ],
        ))
    return Course(name=d["name"], holes=holes)


def save_course(course: Course, path: str | Path) -> None:
    Path(path).write_text(json.dumps(course_to_dict(course), indent=2), encoding="utf-8")


def load_course(path: str | Path) -> Course:
    return course_from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
