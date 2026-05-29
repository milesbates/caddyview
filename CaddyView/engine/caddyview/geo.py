"""Geographic primitives. Distances are returned in yards (golf's native unit)."""

from __future__ import annotations

import math
from dataclasses import dataclass

_EARTH_RADIUS_M = 6_371_000.0
_M_PER_YARD = 0.9144
_M_PER_DEG_LAT = 111_320.0  # good enough for course-scale offsets


@dataclass(frozen=True)
class LatLon:
    lat: float
    lon: float


def haversine_yards(a: LatLon, b: LatLon) -> float:
    """Great-circle distance between two points, in yards."""
    phi1, phi2 = math.radians(a.lat), math.radians(b.lat)
    dphi = math.radians(b.lat - a.lat)
    dlmb = math.radians(b.lon - a.lon)
    h = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlmb / 2) ** 2
    meters = 2 * _EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(h)))
    return meters / _M_PER_YARD


def bearing_deg(frm: LatLon, to: LatLon) -> float:
    """Initial compass bearing from `frm` to `to`, degrees in [0, 360)."""
    phi1, phi2 = math.radians(frm.lat), math.radians(to.lat)
    dl = math.radians(to.lon - frm.lon)
    x = math.sin(dl) * math.cos(phi2)
    y = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dl)
    return (math.degrees(math.atan2(x, y)) + 360.0) % 360.0


def offset(origin: LatLon, north_yards: float, east_yards: float) -> LatLon:
    """Return a point offset from `origin` by N/E yards. Used to build test courses."""
    north_m = north_yards * _M_PER_YARD
    east_m = east_yards * _M_PER_YARD
    dlat = north_m / _M_PER_DEG_LAT
    dlon = east_m / (_M_PER_DEG_LAT * math.cos(math.radians(origin.lat)))
    return LatLon(origin.lat + dlat, origin.lon + dlon)
