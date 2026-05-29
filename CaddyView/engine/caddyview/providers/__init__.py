"""Live data providers: turn external sources into CaddyView's domain models.

  weather.py  Open-Meteo (free, no key)        -> models.Wind     (PRD §5.2 weather, F-06)
  courses.py  OpenStreetMap Overpass (free)     -> models.Course   (PRD §8 course-map DB)
  cache.py    JSON disk cache                    -> offline mode    (PRD F-08)

The licensed paths named in the PRD (Tomorrow.io, Golfbert) are kept as provider
interfaces with stubs, so swapping to a paid feed is a drop-in.
"""

from .weather import WeatherProvider, OpenMeteoProvider, StaticWeatherProvider
from .courses import (
    CourseProvider, OverpassProvider, GolfbertProvider,
    build_course_from_overpass, build_courses_from_overpass,
)

__all__ = [
    "WeatherProvider", "OpenMeteoProvider", "StaticWeatherProvider",
    "CourseProvider", "OverpassProvider", "GolfbertProvider",
    "build_course_from_overpass", "build_courses_from_overpass",
]
