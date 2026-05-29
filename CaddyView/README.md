# CaddyView

On-course AI golf caddy for Meta Ray-Ban glasses — implementation of `CaddyView_PRD_v1.0`.

This repo is the **first buildable increment** of that PRD: the caddy *decision engine*
(distances, wind/elevation/lie-adjusted club recommendation, spoken output, voice intents),
built and **verified running** today, plus the iOS/glasses integration plan.

```
CaddyView/
├── engine/                 # Python reference engine — RUNS & TESTED on this machine
│   ├── caddyview/          #   geo, models, engine, audio, voice, positioning, demos
│   │   └── providers/      #   LIVE data: Open-Meteo wind + OSM/Overpass courses + cache
│   └── tests/              #   37 unit tests (+4 live), all passing
├── ios/
│   └── CaddyViewBridge.swift   # how the engine drives the glasses app (sketch)
└── README.md
```
The iOS *shell* (Meta Wearables toolkit, camera/audio/registration) is the
`MetaGlassesApp/` scaffold one level up — CaddyView's front end builds on it.

---

## ⚠️ Read first: one PRD assumption is wrong, and it matters

The PRD assumes the app reads the **glasses'** GPS and IMU (F-01, §5.1, §5.4 trigger).
The actual **Meta Wearables Device Access Toolkit exposes only the camera, microphone,
and speakers** — *not* GNSS, *not* the IMU, and no third-party compute on the glasses.
(This is literally your **OQ-2**, now answered: coarse/no location, not raw GNSS.)

**Consequence — the architecture shifts slightly, not fundamentally:**

| PRD says | Reality on the platform | Fix |
|----------|------------------------|-----|
| Glasses GPS → position | Not exposed | Use the **phone's** GPS (CoreLocation). Your §5.2 already runs the brain on the phone. |
| Glasses IMU → address detection (auto camera trigger) | Not exposed | Trigger lie capture from a **tap gesture / voice command**, or phone IMU. |
| On-glasses processing | Not available | All inference runs on the **phone** (as §5.2 already states). |
| Camera, mic, speakers | ✅ Supported | Unchanged. |

So: glasses = **eyes, ears, voice**; phone = **brain + GPS**. Everything below is built to that.

---

## What's built and verified ✅

Run it yourself:

```sh
cd engine
python -m caddyview.demo          # synthetic course — PRD §7.2 / §7.3 flows
python -m caddyview.live_demo     # REAL course (OSM) + LIVE wind (Open-Meteo)
python -m caddyview.live_round_demo   # F-01: real-time round over a GPS track
python -m caddyview.shot_tracking_demo   # F-09: auto shot detection + per-club dispersion
python -m unittest discover -s tests -v          # 42 tests (network-free), all pass
CADDYVIEW_LIVE=1 python -m unittest tests.test_providers.LiveSmokeTests   # +4 live
```

Real-time round output (auto hole-detection over a simulated GPS walk):
```
>> EVENT: started hole 1
[H1/tee    ] 366y to center "Hole 1, par 4. 366 to the flag. Plays like 359. Take the driver."
[H1/fairway] 123y to center
>> EVENT: reached green on 1
[H1/green  ]   2y to center "On the green at 1. 2 to center."
>> EVENT: started hole 2
```

### Courses in the registry (`providers/known_courses.py`)

| Key | Course | Loads as | Verified |
|-----|--------|----------|----------|
| `pebble-beach` | Pebble Beach Golf Course | 18 holes, par 72 | ✅ |
| `ut-golf-club` | University of Texas Golf Club (Steiner Ranch, Austin) | 18 holes, par 70 | ✅ |
| `tenison-park` | Tenison Park Golf Course (Dallas) | **2 routings** — North (par 72) + South (par 73) | ✅ |

```python
from caddyview.providers.known_courses import load_known
courses = load_known("tenison-park")   # -> [Course(North), Course(South)]
```

**Multi-routing handling:** Tenison Park tags its two 18-hole courses (Highlands + Glen)
under one OSM area, so a naïve load returns 36 holes with duplicate numbers. The loader
now detects the repeat and **walks each routing in play order** (hole N's green → hole N+1's
tee) to split them into two clean 1–18 courses. OSM doesn't label which is Highlands vs Glen,
so they're tagged **North/South** by latitude — deterministic, just not the marketing names.

Live demo output (real Pebble Beach geometry + current wind):
```
[course] loaded Pebble Beach Golf Course live from OpenStreetMap
[weather] live wind 7 mph from 234 deg
[cache] round-tripped course to ...caddyview_pebble.json (18 holes)
=== Pebble Beach Golf Course — live ===
[Hole 7, par 3]
  Distances: 96 front, 108 center, 119 back.    # the real 7th plays ~106y
  Caddy:     108 to the flag. Plays like 113. Take the pitching wedge.
```

### Live data layer (this increment)

| Source | Provider | Cost | Maps to | Verified |
|--------|----------|------|---------|----------|
| **Open-Meteo** | `OpenMeteoProvider` | free, no key | `models.Wind` | ✅ live call |
| **OSM / Overpass** | `OverpassProvider` | free, no key | `models.Course` (holes, F/C/B greens, hazards) | ✅ live, 3 courses incl. multi-routing |
| disk JSON | `cache.save/load_course` | — | offline mode (F-08) | ✅ round-trip test |
| Tomorrow.io | `TomorrowIoProvider` | paid key | `models.Wind` | stub (PRD §8 path) |
| Golfbert / USGA | `GolfbertProvider` | paid key | `models.Course` | stub (PRD §8 path) |

The PRD's licensed feeds stay as drop-in interfaces; the free OSM/Open-Meteo
implementations make the whole pipeline runnable today.

### PRD feature status

| ID | Feature | Status | Where |
|----|---------|--------|-------|
| F-02 | Distance-to-pin (F/C/B) | ✅ Engine done | `engine.distances` |
| F-03 | Hazard alerts (carry) | ✅ Engine done | `engine.hazards_in_range` |
| F-04 | Club recommendation (wind/elev/history) | ✅ Engine done | `engine.recommend` |
| F-05 | Lie analysis → club adjust | ✅ Modifier logic done; ⚠️ CNN not trained | `LIE_FACTORS`, `_pick_club` |
| F-06 | Wind report | ✅ Engine + **live** Open-Meteo feed | `_wind_components`, `OpenMeteoProvider` |
| F-07 | Voice command interface | ✅ Intent parser done; ⚠️ ASR is device-side | `voice.parse_intent` |
| F-01 | Auto-hole detection | ✅ Hole/section matching + transitions (verified on simulated GPS); real phone GPS plugs into `RoundTracker` on iOS | `positioning.py` |
| F-08 | Offline mode | ✅ Course cached to disk + replayed | `providers/cache.py` |
| F-09 | Shot tracking | ✅ Auto-detect via GPS deltas; per-club distance + lateral dispersion; feeds personalization | `shots.py` |

`✅ built  ◑ partial  ⚠️ needs external resource`

The heuristics (wind yds/mph, elevation ft/yd, lie factors) are **module constants** in
`engine.py`, ready to calibrate against your §3.2 accuracy targets in Phase 1.

---

## What I could NOT build here (and why)

These need a Mac, accounts, paid data, hardware, or training — none available in this
environment. Each is a concrete next step, not a mystery:

1. **Compile the iOS app** — needs Xcode on a **Mac**. The Swift shell exists in
   `../MetaGlassesApp`; `ios/CaddyViewBridge.swift` shows the wiring.
2. **Meta toolkit access** — developer-preview, gated behind your Meta login; download +
   App ID/Client Token are manual (see `../MetaGlassesApp/README.md`).
3. **Lie CNN (F-05)** — needs the 10k-image training set from Phase 1. Engine already
   applies the modifier once a `Lie` label is produced.

> Course maps and weather are **no longer blockers**: the free OSM/Open-Meteo providers
> work today. A licensed Golfbert/Tomorrow.io feed (PRD §8) is now an *optional upgrade*
> for coverage/accuracy, not a prerequisite — drop it into the existing provider interface.

### Known limitations of the free data layer
- OSM lacks **elevation** → `elevation_delta_ft` is 0 until a DEM (USGS 3DEP/Mapbox) is added.
- Green **F/C/B** is derived from polygon vertices vs the line of play — good, but a licensed
  feed gives surveyed pin-relative depths.
- Hazard→hole association is **spatial/heuristic** (60-yd proximity); fine for the famous
  courses tested, worth validating per course at scale.

---

## iOS integration (on a Mac)

1. Port `engine/caddyview/*` to a Swift package `CaddyCore` — types map 1:1
   (`ios/CaddyViewBridge.swift` is the template). Bring the unit tests across as XCTest.
2. In the `MetaGlassesApp` scaffold, feed device signals into the engine:
   - phone `CoreLocation` fixes → `RoundTracker.update(...)` for live hole/section (F-01)
   - `MWDATCamera` photo → lie CNN → `Lie`
   - glasses mic → ASR → `parse_intent`
   - `engine.recommend(...)` → `speak_advice` string → Meta neural TTS over the speakers.
3. Pre-round, call `OverpassProvider.load_course(name)` + `cache.save_course` on the phone
   (offline mode), and poll `OpenMeteoProvider.current_wind` every 5 min during the round.

---

## Roadmap fit (PRD §10)

This delivers the core of **Phase 0–1**: the decision engine and audio UX, de-risked and
tested before any hardware/SDK/data spend. Remaining Phase 0 items (live GPS+map fusion,
SDK setup) are the integration steps above.
