# CaddyView

On-course AI golf caddy for Meta Ray-Ban glasses.

This repo has two parts:

- **[CaddyView/](CaddyView/)** — the caddy engine + live data layer (Python, 42 tests passing).
  Distances, wind/elevation/lie-adjusted club recommendation, live GPS hole matching,
  shot tracking, and free live data (OpenStreetMap courses + Open-Meteo wind).
  Start with [CaddyView/README.md](CaddyView/README.md).
- **[MetaGlassesApp/](MetaGlassesApp/)** — the iOS app shell that talks to the glasses via the
  Meta Wearables Device Access Toolkit (camera / audio). Builds on a Mac with Xcode.

**To build the actual app on a Mac, follow [CaddyView/BUILD.md](CaddyView/BUILD.md).**

Quick start (engine, any machine with Python 3.11+):
```sh
cd CaddyView/engine
python -m caddyview.live_round_demo        # real Pebble Beach geometry + live wind
python -m unittest discover -s tests       # 42 tests
```
