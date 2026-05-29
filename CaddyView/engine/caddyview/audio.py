"""Turn engine output into short spoken-caddy lines (PRD §5.4 step 5, §7.3).

Lines are kept terse on purpose: PRD risk mitigation requires all audio < 5 seconds.
On device this string is handed to Meta's neural TTS; here we just return the text.
"""

from __future__ import annotations

from .engine import HoleDistances, ShotAdvice
from .models import Lie


def _slope_phrase(elevation_adjust: float) -> str:
    if elevation_adjust >= 4:
        return "uphill"
    if elevation_adjust <= -4:
        return "downhill"
    return ""


def _lie_phrase(lie: Lie) -> str:
    return {
        Lie.TEE: "",
        Lie.FAIRWAY: "clean lie",
        Lie.LIGHT_ROUGH: "light rough",
        Lie.THICK_ROUGH: "thick rough",
        Lie.SAND: "in the sand",
        Lie.HARDPAN: "off hardpan",
        Lie.DIVOT: "out of a divot",
    }[lie]


def speak_distances(d: HoleDistances) -> str:
    return (
        f"{round(d.front)} front, {round(d.center)} center, {round(d.back)} back."
    )


def speak_advice(a: ShotAdvice) -> str:
    """e.g. '147 to the flag, slight downhill, light rough. Take the 8-iron.'"""
    parts = [f"{round(a.raw_yards)} to the flag"]

    slope = _slope_phrase(a.elevation_adjust)
    if slope:
        parts.append(slope)

    lie = _lie_phrase(a.lie)
    if lie and a.lie not in (Lie.FAIRWAY, Lie.TEE):
        parts.append(lie)

    sentence = ", ".join(parts) + "."

    plays = round(a.plays_like_yards)
    if abs(a.plays_like_yards - a.raw_yards) >= 3:
        sentence += f" Plays like {plays}."

    sentence += f" Take the {a.club.value.lower()}."
    if a.aim_note:
        sentence += f" {a.aim_note.capitalize()}."
    return sentence
