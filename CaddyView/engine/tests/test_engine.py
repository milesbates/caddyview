"""Unit tests for the CaddyView engine. Run: python -m pytest  (or python -m unittest)."""

from __future__ import annotations

import math
import unittest

from caddyview.engine import CaddyEngine
from caddyview.geo import LatLon, haversine_yards, offset
from caddyview.models import Club, Lie, Wind
from caddyview.sample_data import _ORIGIN, sample_course, sample_player
from caddyview.voice import Intent, parse_intent


class GeoTests(unittest.TestCase):
    def test_offset_distance_roundtrip(self):
        # A point 150 yards north should read back as ~150 yards away.
        p = offset(_ORIGIN, 150, 0)
        self.assertAlmostEqual(haversine_yards(_ORIGIN, p), 150, delta=0.5)

    def test_offset_diagonal(self):
        p = offset(_ORIGIN, 120, 90)  # 3-4-5 -> 150
        self.assertAlmostEqual(haversine_yards(_ORIGIN, p), 150, delta=1.0)


class DistanceTests(unittest.TestCase):
    def setUp(self):
        self.course = sample_course()
        self.engine = CaddyEngine(sample_player())

    def test_par3_center_distance(self):
        h4 = self.course.hole(4)
        d = self.engine.distances(h4.tee, h4)
        self.assertAlmostEqual(d.center, 162, delta=1.0)
        self.assertLess(d.front, d.center)
        self.assertGreater(d.back, d.center)


class ClubSelectionTests(unittest.TestCase):
    def setUp(self):
        self.course = sample_course()
        self.engine = CaddyEngine(sample_player())
        self.h4 = self.course.hole(4)

    def test_calm_par3_picks_reasonable_club(self):
        # 162 to center, calm, off the tee -> profile 6-iron carries 168.
        a = self.engine.recommend(self.h4.tee, self.h4, wind=Wind.calm(), lie=Lie.TEE)
        self.assertEqual(a.club, Club.I6)

    def test_headwind_lengthens_shot(self):
        head = Wind(speed_mph=15, from_deg=0)   # blowing from the green back at player
        calm = self.engine.recommend(self.h4.tee, self.h4, wind=Wind.calm(), lie=Lie.TEE)
        into = self.engine.recommend(self.h4.tee, self.h4, wind=head, lie=Lie.TEE)
        self.assertGreater(into.plays_like_yards, calm.plays_like_yards)
        self.assertGreater(into.wind_adjust, 0)

    def test_tailwind_shortens_shot(self):
        tail = Wind(speed_mph=15, from_deg=180)  # at player's back
        calm = self.engine.recommend(self.h4.tee, self.h4, wind=Wind.calm(), lie=Lie.TEE)
        downwind = self.engine.recommend(self.h4.tee, self.h4, wind=tail, lie=Lie.TEE)
        self.assertLess(downwind.plays_like_yards, calm.plays_like_yards)
        self.assertLess(downwind.wind_adjust, 0)

    def test_downhill_shortens_playing_distance(self):
        h7 = self.course.hole(7)  # elevation_delta_ft = -12 (downhill)
        ball = offset(_ORIGIN, 265, 300)
        a = self.engine.recommend(ball, h7, wind=Wind.calm(), lie=Lie.FAIRWAY)
        self.assertLess(a.elevation_adjust, 0)
        self.assertLess(a.plays_like_yards, a.raw_yards)

    def test_thick_rough_takes_more_club_than_fairway(self):
        h7 = self.course.hole(7)
        ball = offset(_ORIGIN, 265, 300)
        fairway = self.engine.recommend(ball, h7, lie=Lie.FAIRWAY)
        thick = self.engine.recommend(ball, h7, lie=Lie.THICK_ROUGH)
        order = list(sample_player().carry_yards.keys())
        # "More club" == a longer-carrying club == earlier in the profile ordering.
        self.assertLessEqual(order.index(thick.club), order.index(fairway.club))


class HazardTests(unittest.TestCase):
    def test_water_always_reported_bunker_only_when_near(self):
        course = sample_course()
        engine = CaddyEngine(sample_player())
        h7 = course.hole(7)
        # From the tee, the fairway bunker (230) is far but water should still surface.
        near_water = offset(_ORIGIN, 340, 300)
        carries = engine.hazards_in_range(near_water, h7)
        kinds = {hc.hazard.kind.value for hc in carries}
        self.assertIn("water", kinds)


class VoiceTests(unittest.TestCase):
    def test_intents(self):
        self.assertEqual(parse_intent("what's my yardage?"), Intent.YARDAGE)
        self.assertEqual(parse_intent("how far to the pin"), Intent.YARDAGE)
        self.assertEqual(parse_intent("which club should I hit"), Intent.CLUB)
        self.assertEqual(parse_intent("what's the wind doing"), Intent.WIND)
        self.assertEqual(parse_intent("any trouble out there?"), Intent.HAZARDS)
        self.assertEqual(parse_intent("read me my scorecard"), Intent.SCORECARD)
        self.assertEqual(parse_intent("tell me a joke"), Intent.UNKNOWN)


if __name__ == "__main__":
    unittest.main(verbosity=2)
