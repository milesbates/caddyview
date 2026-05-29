"""Geometry helpers for turning raw OSM polygons/lines into golf features."""

from __future__ import annotations

from ..geo import LatLon, bearing_deg, haversine_yards

Coord = LatLon


def centroid(points: list[LatLon]) -> LatLon:
    """Average of vertices. Good enough for small features (greens, bunkers)."""
    n = len(points)
    return LatLon(sum(p.lat for p in points) / n, sum(p.lon for p in points) / n)


def farthest_from(origin: LatLon, points: list[LatLon]) -> LatLon:
    return max(points, key=lambda p: haversine_yards(origin, p))


def nearest_from(origin: LatLon, points: list[LatLon]) -> LatLon:
    return min(points, key=lambda p: haversine_yards(origin, p))


def green_fcb(tee: LatLon, green_poly: list[LatLon]) -> tuple[LatLon, LatLon, LatLon]:
    """Front / center / back of a green relative to the line of play from `tee`.

    Front = polygon vertex nearest the tee; back = farthest; center = centroid.
    """
    front = nearest_from(tee, green_poly)
    back = farthest_from(tee, green_poly)
    return front, centroid(green_poly), back


def side_of_line(tee: LatLon, green: LatLon, point: LatLon) -> str:
    """Is `point` left or right of the tee->green line of play?"""
    travel = bearing_deg(tee, green)
    to_pt = bearing_deg(tee, point)
    delta = (to_pt - travel + 540.0) % 360.0 - 180.0  # normalize to (-180, 180]
    if abs(delta) < 1.0:
        return ""
    return "right" if delta > 0 else "left"
