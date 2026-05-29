"""Weather providers (PRD F-06, §5.2). Free path: Open-Meteo (no API key)."""

from __future__ import annotations

from typing import Protocol

from ..geo import LatLon
from ..models import Wind
from .net import get_json


class WeatherProvider(Protocol):
    def current_wind(self, at: LatLon) -> Wind: ...


class OpenMeteoProvider:
    """Live wind from Open-Meteo. Free, no key, good global coverage.

    Open-Meteo's `wind_direction_10m` is the meteorological "direction the wind
    comes FROM" in degrees — which is exactly `Wind.from_deg`. We request mph so
    no unit conversion is needed.
    """

    BASE = "https://api.open-meteo.com/v1/forecast"

    def current_wind(self, at: LatLon) -> Wind:
        url = (
            f"{self.BASE}?latitude={at.lat:.5f}&longitude={at.lon:.5f}"
            "&current=wind_speed_10m,wind_direction_10m&wind_speed_unit=mph"
        )
        data = get_json(url)
        cur = data.get("current") or {}
        return self.parse_current(cur)

    @staticmethod
    def parse_current(cur: dict) -> Wind:
        return Wind(
            speed_mph=float(cur["wind_speed_10m"]),
            from_deg=float(cur["wind_direction_10m"]),
        )


class StaticWeatherProvider:
    """Fixed wind — for offline mode, tests, and the Mock Device Kit."""

    def __init__(self, wind: Wind) -> None:
        self._wind = wind

    def current_wind(self, at: LatLon) -> Wind:
        return self._wind


# --- Licensed path placeholder (PRD §8: Tomorrow.io) --------------------------
class TomorrowIoProvider:
    """Drop-in for the licensed Tomorrow.io feed once an API key is available."""

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    def current_wind(self, at: LatLon) -> Wind:  # pragma: no cover - needs paid key
        raise NotImplementedError(
            "Tomorrow.io provider needs an API key; use OpenMeteoProvider for the free path."
        )
