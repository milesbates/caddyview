"""Runnable demo: plays through the PRD user flows and prints the spoken caddy output.

    python -m caddyview.demo
"""

from __future__ import annotations

from .audio import speak_advice, speak_distances
from .engine import CaddyEngine
from .geo import offset
from .models import Lie, Wind
from .sample_data import _ORIGIN, sample_course, sample_player
from .voice import parse_intent


def _line(label: str, text: str) -> None:
    print(f"  {label:<14} {text}")


def main() -> None:
    course = sample_course()
    engine = CaddyEngine(sample_player())

    print(f"\n=== CaddyView demo — {course.name} ===")

    # --- §7.2 Tee box flow: Hole 4, par 3 ---------------------------------
    h4 = course.hole(4)
    tee_wind = Wind(speed_mph=12, from_deg=270)  # 12 mph from the west (L->R here)
    print("\n[Tee box — Hole 4, par 3]")
    advice = engine.recommend(h4.tee, h4, wind=tee_wind, lie=Lie.TEE)
    _line("Caddy:", f"Hole {h4.number}, par {h4.par}. " + speak_advice(advice))
    for hc in engine.hazards_in_range(h4.tee, h4):
        _line("Hazard:", f"{hc.hazard.name} {hc.side} at {round(hc.distance)} carry")

    # --- §7.3 Approach shot flow: Hole 7, par 4 ---------------------------
    h7 = course.hole(7)
    # Player has hit a drive ~265 down the fairway; ball sits in light rough.
    ball = offset(_ORIGIN, 265, 300)
    wind = Wind(speed_mph=10, from_deg=20)  # quartering into/off the right
    print("\n[Approach — Hole 7, par 4]")
    d = engine.distances(ball, h7)
    _line("Voice in:", '"What\'s my yardage?"  -> intent=' + parse_intent("what's my yardage").value)
    _line("Caddy:", speak_distances(d))
    advice = engine.recommend(ball, h7, wind=wind, lie=Lie.LIGHT_ROUGH)
    _line("Voice in:", '"Club?"  -> intent=' + parse_intent("which club should I hit").value)
    _line("Caddy:", speak_advice(advice))

    # Same shot, worse lie — show the lie modifier changing the club (F-05).
    advice_rough = engine.recommend(ball, h7, wind=wind, lie=Lie.THICK_ROUGH)
    _line("If thick:", speak_advice(advice_rough))

    print()


if __name__ == "__main__":
    main()
