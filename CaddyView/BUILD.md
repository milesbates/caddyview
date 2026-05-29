# Building the actual CaddyView app

You have a **verified brain** (the Python engine: distances, club rec, positioning,
shot tracking — 42 tests passing) and an **uncompiled iOS shell** (`../MetaGlassesApp`).
This is the path from here to an app running on your phone + Ray-Ban Meta glasses.

Nothing in this guide can be done on the current Windows machine — **all of it happens
on a Mac.** Work top to bottom; each phase ends in something you can actually run.

---

## Phase 0 — Things only you can get (do these first)

| # | What | Where / cost | Needed for |
|---|------|--------------|-----------|
| 1 | **Mac + Xcode 15+** | mac.app store, free | compiling iOS at all |
| 2 | **Apple Developer Program** | developer.apple.com, $99/yr | running on a device, TestFlight |
| 3 | **Meta dev account + Wearables Device Access Toolkit access** | developers.meta.com (developer preview) | the glasses SDK |
| 4 | **Meta App ID + Client Token** | your Meta app dashboard | `Secrets.xcconfig` |
| 5 | **Ray-Ban Meta glasses + Meta AI app v254+**, developer mode on | you have these | real device testing |

Keep using **free Open-Meteo + OpenStreetMap** for weather/courses. Tomorrow.io/Golfbert
are later upgrades, not prerequisites.

---

## Phase 1 — Get the shell running with the glasses (prove the SDK works)

Goal: the scaffold builds and you see the glasses **camera stream on your phone**.

1. Open `MetaGlassesApp/` on the Mac. Create the Xcode project (or `xcodegen generate`)
   per `MetaGlassesApp/README.md`.
2. Add the Swift package `https://github.com/facebook/meta-wearables-dat-ios`
   (products `MWDATCore`, `MWDATCamera`).
3. `cp Config/Secrets.example.xcconfig Config/Secrets.xcconfig` and paste your **App ID**
   + **Client Token**.
4. Set your signing team. Run on a **real iPhone** (the SDK won't work in the Simulator).
5. Tap **Connect glasses** → approve in the Meta AI app → **Start camera**. If you see the
   feed, the hard part (SDK + pairing) is done.

**Milestone:** glasses camera visible in your app.

---

## Phase 2 — Port the engine to Swift (`CaddyCore`)

The engine is pure logic with no Python-only tricks, so the port is mechanical. Do it in
this order — each module is independently testable.

1. New Swift package **`CaddyCore`** in the workspace. Recreate, 1:1:
   `geo` → `models` → `engine` → `audio` → `voice` → `positioning` → `shots`.
   (`ios/CaddyViewBridge.swift` shows the type shapes.)
2. **Port the tests to XCTest.** Copy `engine/tests/fixtures/*.json` into the test bundle
   and assert the same invariants (Pebble = 18 holes/par 72; 7th ≈ 106 yds; Tenison splits
   into two 18s; club selection; wind/elevation/lie effects; shot dispersion). When these
   pass, you can trust the port — don't skip this.
3. Implement the providers with `URLSession`:
   - `OpenMeteoProvider`: GET the same forecast URL, decode `current` → `Wind`.
   - `OverpassProvider`: POST the same Overpass query, decode → `Course`
     (keep the multi-routing split for Tenison).
   - Cache via `Codable` to the app's Documents dir (offline mode, F-08).

**Milestone:** `CaddyCore` XCTest green on the Mac — the verified logic now lives in Swift.

---

## Phase 3 — Wire device signals to the engine (the glue)

In the app, connect real inputs to `CaddyCore` (see `CaddyViewBridge.swift` for the seam):

| Signal | iOS source | Into engine |
|--------|-----------|-------------|
| Position | phone **CoreLocation** | `RoundTracker.update(fix)` → live hole/section (F-01) |
| Lie photo | **MWDATCamera** capture (on tap/voice) | lie classifier → `Lie` (default `.fairway` until the CNN exists) |
| Voice in | glasses mic → **Apple Speech** (on-device ASR) | `parseIntent(text)` (F-07) |
| Voice out | engine string → **AVSpeechSynthesizer** (or Meta TTS) → glasses speakers | `speakAdvice(...)` |
| Shots | CoreLocation + `address(club)` when a club is confirmed | `RoundRecorder` → per-club stats (F-09) |

Pre-round: `OverpassProvider.loadCourse(name)` + cache it; poll `OpenMeteoProvider` every
5 min during the round.

**Milestone:** stand on a tee, hear "Hole 1, par 4. 366 to the flag. Take the driver."

---

## Phase 4 — Field test, then beta

- Walk a real round; compare distances to a laser rangefinder. Tune the engine constants
  (`YARDS_PER_MPH_*`, `FT_PER_YARD_ELEVATION`, `LIE_FACTORS`) against PRD §3.2 targets.
- Add **tournament mode** (disable recommendations) for rules compliance (PRD risk §9).
- Ship to the 50-user beta via **TestFlight** (PRD Phase 2).

---

## Separate workstream — the lie CNN (F-05) and "AI coach"

- **Lie CNN:** collect the Phase-1 image set, train (Create ML or PyTorch → `coremltools`),
  ship a **Core ML** model that turns an `MWDATCamera` frame into a `Lie`. Until then the
  app asks/defaults the lie — everything else works.
- **Conversational AI coach (optional, not in PRD):** feed the live round state (hole, lie,
  distances, wind, the player's own shot dispersion from `ShotLog`) to Claude via the
  Anthropic SDK so the golfer can ask "how should I play this?" and get grounded strategy.

---

## Two architecture choices (pick per goal)

- **Native Swift port (recommended, this guide):** on-device, offline-capable (F-08),
  no server. Best for the real product.
- **Backend shortcut (fast prototype):** wrap the existing Python engine in a small FastAPI
  service and have a thin iOS client call it. Fastest to a demo, but needs connectivity and
  breaks offline mode — fine for an internal proof, not for GA.

## Fastest route to "something real in my hands"
Phase 1 (camera on phone) → port just `models`+`geo`+`engine` and get one XCTest green →
wire CoreLocation + AVSpeechSynthesizer for spoken yardage on one cached course. That's a
usable distance-caddy on the glasses before you touch the camera/lie/voice-in pieces.
