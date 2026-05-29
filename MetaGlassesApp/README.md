# MetaGlassesApp

A starter iOS app that integrates the **Meta Wearables Device Access Toolkit** to connect to
Ray-Ban Meta / Meta Ray-Ban Display glasses, stream the glasses camera, and capture photos.

> **Heads up:** iOS apps can only be **built and run on a Mac with Xcode**. This scaffold was
> created on a Windows machine, so the steps below assume you'll move this folder to a Mac.

---

## What this is (and isn't)

The Meta Wearables Device Access Toolkit is a **native mobile SDK** — it is *not* a standalone
"app that runs on the glasses." You build a normal iOS app and the toolkit lets that app:

- register/pair with the user's glasses (via the Meta AI app),
- access the glasses **camera** and **audio**,
- (on Display glasses) draw UI onto the in-lens display.

Publishing to the public is going GA later in 2026; today it's a **developer preview**.

---

## Prerequisites

### On the Mac
- **Xcode 14.0+** (15+ recommended)
- iOS **15.2+** device (the glasses connect through the Meta AI app on your phone)
- An Apple Developer team (needed for the `TeamID` / `DEVELOPMENT_TEAM` value)

### Meta account / app registration (do this in a browser — it can't be scripted)
1. Sign in at <https://developers.meta.com/> and complete developer registration.
2. Create an app and request access to the **Wearables Device Access Toolkit**
   (developer preview): <https://wearables.developer.meta.com/>
3. From your app's dashboard, note:
   - **App ID** → goes in `META_APP_ID`
   - **Client Token** → goes in `CLIENT_TOKEN`

### On the glasses + phone (from Meta's setup guide)
- Meta AI app **v254+**
- Ray-Ban Meta glasses software **v20+**, or Meta Ray-Ban Display **v21+**
- Enable **Developer Mode**: Meta AI app → Settings → App Info → tap the version number 5×
  → toggle Developer Mode on.

---

## Setup

1. Copy the secrets template and fill in your real values:
   ```sh
   cp Config/Secrets.example.xcconfig Config/Secrets.xcconfig
   # then edit Config/Secrets.xcconfig
   ```
   `Secrets.xcconfig` is gitignored — never commit your real tokens.

2. Open the project in Xcode. (See "Generating the Xcode project" below.)

3. Add the SDK via **Swift Package Manager**:
   - File → Add Package Dependencies…
   - Enter: `https://github.com/facebook/meta-wearables-dat-ios`
   - Add the products `MWDATCore` and `MWDATCamera` to the app target.

4. Set your **Signing Team** on the target (Signing & Capabilities), and make sure the
   `Info.plist` URL scheme (`myglassesapp`) matches `AppLinkURLScheme`. Change both if you
   pick a different scheme.

5. Build & run on a real iPhone (the SDK needs Bluetooth/External Accessory — it won't work
   in the Simulator).

---

## Generating the Xcode project

These source files aren't yet wrapped in an `.xcodeproj`. Two options on the Mac:

**Option A — create the project in Xcode (simplest):**
1. Xcode → New → Project → iOS App → SwiftUI, name it `MetaGlassesApp`.
2. Delete the default `ContentView.swift` / `App.swift`.
3. Drag the files from `Sources/` into the project, and replace the generated `Info.plist`
   with the one in `Resources/Info.plist` (or merge the `MWDAT` keys into yours).
4. Add the `Config/Secrets.xcconfig` as the config file for Debug/Release
   (Project → Info → Configurations).

**Option B — XcodeGen (reproducible):**
```sh
brew install xcodegen
xcodegen generate   # uses project.yml
open MetaGlassesApp.xcodeproj
```

---

## File overview

| File | Purpose |
|------|---------|
| `Sources/MetaGlassesApp.swift` | App entry point. Calls `Wearables.configure()` and routes the OAuth-style callback URL. |
| `Sources/WearablesManager.swift` | `@MainActor` observable wrapper around the SDK: registration, device session, camera stream, photo capture. |
| `Sources/ContentView.swift` | SwiftUI UI: connect button, live frame preview, capture-photo button. |
| `Resources/Info.plist` | Bluetooth/External Accessory background modes, usage strings, and the `MWDAT` config block. |
| `Config/Secrets.example.xcconfig` | Template for `META_APP_ID` / `CLIENT_TOKEN`. |
| `project.yml` | Optional XcodeGen spec. |

---

## References
- Setup guide: <https://wearables.developer.meta.com/docs/getting-started-toolkit/>
- iOS integration: <https://wearables.developer.meta.com/docs/build-integration-ios/>
- iOS SDK repo: <https://github.com/facebook/meta-wearables-dat-ios>
