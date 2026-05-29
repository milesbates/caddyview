"""Tests for shot tracking (F-09). Deterministic, offline, synthetic geometry."""

from __future__ import annotations

import unittest

from caddyview.geo import LatLon, offset
from caddyview.models import Club, ClubProfile, Course, Green, Hole
from caddyview.shots import RoundRecorder, Shot, ShotLog, signed_lateral_yards

_O = LatLon(35.90, -79.00)


def _straight_hole_course() -> Course:
    """A single par-4 running due north, green centred 400 yds out."""
    center = offset(_O, 400, 0)
    green = Green(front=offset(_O, 392, 0), center=center, back=offset(_O, 408, 0))
    return Course("Test Links", [Hole(1, 4, tee=_O, green=green, hazards=[], elevation_delta_ft=0.0)])


class LateralTests(unittest.TestCase):
    def test_right_is_positive_left_is_negative(self):
        target = offset(_O, 200, 0)        # straight north
        right = offset(_O, 100, 20)         # 20 yds east of the line
        left = offset(_O, 100, -20)
        self.assertAlmostEqual(signed_lateral_yards(_O, target, right), 20, delta=1.0)
        self.assertAlmostEqual(signed_lateral_yards(_O, target, left), -20, delta=1.0)


class ShotLogStatsTests(unittest.TestCase):
    def setUp(self):
        self.log = ShotLog()
        for d, lat in [(228, -6), (232, 2), (230, 4)]:
            self.log.add(Shot(1, Club.DR, _O, offset(_O, d, lat), float(d), float(lat)))
        self.log.add(Shot(1, Club.I7, _O, offset(_O, 150, 0), 150.0, 0.0))

    def test_per_club_counts_and_average(self):
        stats = self.log.stats_by_club()
        self.assertEqual(stats[Club.DR].count, 3)
        self.assertAlmostEqual(stats[Club.DR].avg_distance, 230.0, delta=0.1)
        self.assertAlmostEqual(stats[Club.DR].avg_lateral, 0.0, delta=0.1)
        self.assertGreater(stats[Club.DR].std_distance, 0)

    def test_updated_profile_respects_min_samples(self):
        base = ClubProfile({Club.DR: 240.0, Club.I7: 155.0})
        updated = self.log.updated_profile(base, min_samples=3)
        self.assertAlmostEqual(updated.carry_yards[Club.DR], 230.0, delta=0.1)  # 3 samples -> learned
        self.assertEqual(updated.carry_yards[Club.I7], 155.0)                   # 1 sample -> unchanged


class RoundRecorderTests(unittest.TestCase):
    def setUp(self):
        self.course = _straight_hole_course()

    def _settle(self, rec, p):
        for _ in range(3):
            rec.update(LatLon(p.lat + 1e-6, p.lon + 1e-6))

    def _move(self, rec, a, b):
        for i in (1, 2, 3):
            rec.update(LatLon(a.lat + (b.lat - a.lat) * i / 4, a.lon + (b.lon - a.lon) * i / 4))

    def test_detects_two_shots_with_clubs(self):
        rec = RoundRecorder(self.course)
        tee = self.course.hole(1).tee
        landing = offset(_O, 230, 8)
        approach = offset(_O, 380, -3)

        self._settle(rec, tee)
        rec.address(Club.DR)
        self._move(rec, tee, landing)
        self._settle(rec, landing)
        rec.address(Club.I7)
        self._move(rec, landing, approach)
        self._settle(rec, approach)

        shots = rec.log.shots
        self.assertEqual([s.club for s in shots], [Club.DR, Club.I7])
        self.assertAlmostEqual(shots[0].distance_yards, 230, delta=6)
        self.assertEqual(shots[0].hole_number, 1)
        self.assertAlmostEqual(shots[0].lateral_yards, 8, delta=2)

    def test_walk_without_address_logs_no_shot(self):
        rec = RoundRecorder(self.course)
        tee = self.course.hole(1).tee
        self._settle(rec, tee)                 # stand on the tee...
        self._move(rec, tee, offset(_O, 300, 0))
        self._settle(rec, offset(_O, 300, 0))  # ...wander 300 yds without addressing a ball
        self.assertEqual(rec.log.shots, [])
