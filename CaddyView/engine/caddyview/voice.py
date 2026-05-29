"""Minimal voice-command intent parser (PRD F-07).

On device the audio is transcribed by on-device ASR; this maps the resulting text
to an intent the app can act on. Deliberately simple keyword matching — good enough
for the fixed command vocabulary in the PRD (yardage, club, wind, hazards, scorecard).
"""

from __future__ import annotations

import enum
import re


class Intent(str, enum.Enum):
    YARDAGE = "yardage"
    CLUB = "club"
    WIND = "wind"
    HAZARDS = "hazards"
    SCORECARD = "scorecard"
    UNKNOWN = "unknown"


_PATTERNS: list[tuple[Intent, re.Pattern[str]]] = [
    (Intent.YARDAGE, re.compile(r"\b(yard|yardage|distance|how far|how long|to the (pin|flag|green))\b")),
    (Intent.CLUB, re.compile(r"\b(club|what should i hit|which club|recommend)\b")),
    (Intent.WIND, re.compile(r"\bwind\b")),
    (Intent.HAZARDS, re.compile(r"\b(hazard|trouble|water|bunker|sand|carry|out of bounds|ob)\b")),
    (Intent.SCORECARD, re.compile(r"\b(score|scorecard|what am i|my score)\b")),
]


def parse_intent(text: str) -> Intent:
    t = text.lower().strip()
    for intent, pat in _PATTERNS:
        if pat.search(t):
            return intent
    return Intent.UNKNOWN
