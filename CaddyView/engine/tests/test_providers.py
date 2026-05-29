"""Provider tests.

Parser/cache tests run offline against a recorded Overpass fixture (deterministic).
Live API tests run only when CADDYVIEW_LIVE=1 so the suite stays hermetic by default.
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from caddyview.geo import LatLon, haversine_yards
from caddyview.models import HazardKind, Wind
from caddyview.providers import (
    OpenMeteoProvider, OverpassProvider,
    build_course_from_overpass, build_courses_from_overpass,
)
from caddyview.providers.cache import load_course, save_course
from caddyview.providers.known_courses import KNOWN_COURSES, get_ref, load_known
from caddyview.providers.net import NetworkError

_FIXTURES = Path(__file__).parent / "fixtures"
_FIXTURE = _FIXTURES / "pebble_overpass.json"
_LIVE = os.getenv("CADDYVIEW_LIVE") == "1"


def _build(fixture: str, name: str):
    data = json.loads((_FIXTURES / fixture).read_text(encoding="utf-8"))
    return build_courses_from_overpass(name, data)


def _pebble() -> "Course":  # noqa: F821
    data = json.loads(_FIXTURE.read_text(encoding="utf-8"))
    return build_course_from_overpass("Pebble Beach Golf Course", data)


class OverpassParserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.course = _pebble()

    def test_eighteen_holes_par_72(self):
        self.assertEqual(len(self.course.holes), 18)
        self.assertEqual(sum(h.par for h in self.course.holes), 72)

    def test_holes_numbered_1_to_18(self):
        nums = sorted(h.number for h in self.course.holes)
        self.assertEqual(nums, list(range(1, 19)))

    def test_green_front_center_back_ordered(self):
        # Front is nearest the tee, back is farthest, for every hole.
        for h in self.course.holes:
            f = haversine_yards(h.tee, h.green.front)
            c = haversine_yards(h.tee, h.green.center)
            b = haversine_yards(h.tee, h.green.back)
            self.assertLessEqual(f, c + 0.01, f"hole {h.number}")
            self.assertLessEqual(c, b + 0.01, f"hole {h.number}")

    def test_famous_par3_seventh_is_short(self):
        # Pebble's 7th is a ~106-yard par 3 — a strong sanity check on the geometry.
        h7 = self.course.hole(7)
        self.assertEqual(h7.par, 3)
        d = haversine_yards(h7.tee, h7.green.center)
        self.assertTrue(95 <= d <= 125, f"7th plays {d:.0f}y, expected ~106")

    def test_hazards_have_kind_and_side(self):
        all_hz = [hz for h in self.course.holes for hz in h.hazards]
        self.assertTrue(all_hz, "expected some hazards")
        self.assertTrue(all(isinstance(hz.kind, HazardKind) for hz in all_hz))
        self.assertTrue(any(hz.side in ("left", "right") for hz in all_hz))

    def test_missing_course_raises(self):
        with self.assertRaises(ValueError):
            build_course_from_overpass("Nowhere", {"elements": []})


class UTGolfClubTests(unittest.TestCase):
    def test_single_18_hole_par_70(self):
        courses = _build("ut_overpass.json", "University of Texas Golf Club")
        self.assertEqual(len(courses), 1)
        c = courses[0]
        self.assertEqual(len(c.holes), 18)
        self.assertEqual(sum(h.par for h in c.holes), 70)
        self.assertEqual(sorted(h.number for h in c.holes), list(range(1, 19)))


class TenisonMultiRoutingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.courses = _build("tenison_overpass.json", "Tenison Park Golf Course")

    def test_splits_into_two_routings(self):
        self.assertEqual(len(self.courses), 2)

    def test_each_routing_is_a_clean_18(self):
        for c in self.courses:
            nums = sorted(h.number for h in c.holes)
            self.assertEqual(nums, list(range(1, 19)), f"{c.name} not a clean 1-18")

    def test_routings_labeled_and_par_72_73(self):
        names = [c.name for c in self.courses]
        self.assertIn("Tenison Park Golf Course (North)", names)
        self.assertIn("Tenison Park Golf Course (South)", names)
        self.assertEqual(sorted(sum(h.par for h in c.holes) for c in self.courses), [72, 73])


class RegistryTests(unittest.TestCase):
    def test_new_courses_registered(self):
        keys = {c.key for c in KNOWN_COURSES}
        self.assertIn("ut-golf-club", keys)
        self.assertIn("tenison-park", keys)

    def test_get_ref_resolves_osm_name(self):
        self.assertEqual(get_ref("ut-golf-club").osm_name, "University of Texas Golf Club")

    def test_unknown_key_raises(self):
        with self.assertRaises(KeyError):
            get_ref("augusta-national")


class WeatherParserTests(unittest.TestCase):
    def test_open_meteo_parse_maps_direction_to_from_deg(self):
        sample = {"wind_speed_10m": 12.0, "wind_direction_10m": 270.0}
        w = OpenMeteoProvider.parse_current(sample)
        self.assertEqual(w, Wind(speed_mph=12.0, from_deg=270.0))


class CacheRoundTripTests(unittest.TestCase):
    def test_course_survives_save_load(self):
        course = _pebble()
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.json"
            save_course(course, p)
            back = load_course(p)
        self.assertEqual(len(back.holes), len(course.holes))
        a, b = course.hole(7), back.hole(7)
        self.assertEqual(a.par, b.par)
        self.assertAlmostEqual(a.green.center.lat, b.green.center.lat, places=7)
        self.assertEqual(len(a.hazards), len(b.hazards))


@unittest.skipUnless(_LIVE, "set CADDYVIEW_LIVE=1 to hit real APIs")
class LiveSmokeTests(unittest.TestCase):
    def test_open_meteo_live(self):
        w = OpenMeteoProvider().current_wind(LatLon(36.5674, -121.9490))
        self.assertGreaterEqual(w.speed_mph, 0)
        self.assertTrue(0 <= w.from_deg <= 360)

    def test_overpass_live(self):
        course = OverpassProvider().load_course("Pebble Beach Golf Course")
        self.assertGreaterEqual(len(course.holes), 17)

    def test_load_known_ut_live(self):
        courses = load_known("ut-golf-club")
        self.assertEqual(len(courses), 1)
        self.assertEqual(len(courses[0].holes), 18)

    def test_load_known_tenison_live_splits(self):
        courses = load_known("tenison-park")
        self.assertEqual(len(courses), 2)
        for c in courses:
            self.assertEqual(sorted(h.number for h in c.holes), list(range(1, 19)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
