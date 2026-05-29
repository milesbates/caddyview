"""Tests for live GPS hole/position matching (F-01). Deterministic, offline."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from caddyview.geo import LatLon, offset
from caddyview.positioning import (
    RoundTracker, Section, point_to_segment_yards,
)
from caddyview.providers.courses import build_course_from_overpass

_FIXTURE = Path(__file__).parent / "fixtures" / "pebble_overpass.json"


def _pebble():
    return build_course_from_overpass(
        "Pebble Beach Golf Course", json.loads(_FIXTURE.read_text(encoding="utf-8")))


class GeometryTests(unittest.TestCase):
    def setUp(self):
        self.origin = LatLon(36.0, -121.0)
        self.a = self.origin
        self.b = offset(self.origin, 200, 0)  # 200 yds north

    def test_point_on_segment_is_zero(self):
        mid = offset(self.origin, 100, 0)
        self.assertAlmostEqual(point_to_segment_yards(mid, self.a, self.b), 0, delta=0.5)

    def test_perpendicular_offset(self):
        p = offset(self.origin, 100, 30)  # 30 yds east of the midpoint
        self.assertAlmostEqual(point_to_segment_yards(p, self.a, self.b), 30, delta=1.0)

    def test_beyond_endpoint_clamps(self):
        p = offset(self.origin, 260, 0)  # 60 yds past b along the line
        self.assertAlmostEqual(point_to_segment_yards(p, self.a, self.b), 60, delta=1.0)


class HoleDetectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.course = _pebble()

    def test_detects_hole_at_its_tee(self):
        t = RoundTracker(self.course)
        h7 = self.course.hole(7)
        upd = t.update(h7.tee)
        self.assertEqual(upd.position.hole.number, 7)
        self.assertEqual(upd.position.section, Section.TEE)
        self.assertEqual(upd.event, "started hole 7")

    def test_detects_green_section(self):
        t = RoundTracker(self.course)
        h7 = self.course.hole(7)
        upd = t.update(h7.green.center)
        self.assertEqual(upd.position.hole.number, 7)
        self.assertEqual(upd.position.section, Section.GREEN)

    def test_reached_green_event_fires_once(self):
        t = RoundTracker(self.course)
        h5 = self.course.hole(5)
        t.update(h5.tee)
        u1 = t.update(h5.green.center)
        u2 = t.update(h5.green.center)
        self.assertEqual(u1.event, "reached green on 5")
        self.assertIsNone(u2.event)  # doesn't re-fire while still on the green


class TransitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.course = _pebble()

    def test_advances_to_next_hole(self):
        t = RoundTracker(self.course)
        h1, h2 = self.course.hole(1), self.course.hole(2)
        t.update(h1.tee)
        # Walk down hole 2 toward its green; tracker should switch to hole 2.
        switched = False
        for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
            pos = LatLon(
                h2.tee.lat + (h2.green.center.lat - h2.tee.lat) * frac,
                h2.tee.lon + (h2.green.center.lon - h2.tee.lon) * frac,
            )
            if t.update(pos).position.hole.number == 2:
                switched = True
                break
        self.assertTrue(switched, "tracker never advanced to hole 2")

    def test_hysteresis_no_flap_at_tee(self):
        # Jittering on hole 1's tee must not bounce to a neighbouring hole.
        import random
        rng = random.Random(1)
        t = RoundTracker(self.course)
        h1 = self.course.hole(1)
        nums = set()
        for _ in range(15):
            jp = LatLon(h1.tee.lat + rng.uniform(-2e-5, 2e-5),
                        h1.tee.lon + rng.uniform(-2e-5, 2e-5))
            nums.add(t.update(jp).position.hole.number)
        self.assertEqual(nums, {1}, f"flapped across holes {nums}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
