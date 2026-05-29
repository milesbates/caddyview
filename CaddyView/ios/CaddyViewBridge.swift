//  CaddyViewBridge.swift
//
//  Sketch of how the (Python) caddy engine ports to Swift and drives the Meta glasses
//  app from the MetaGlassesApp scaffold (../../MetaGlassesApp). The types below mirror
//  caddyview/engine.py 1:1 so the port is mechanical. NOT yet compiled — needs the
//  CaddyCore Swift package + a Mac (see project README, "iOS integration").

import Foundation

// MARK: - Engine types (port of caddyview/models.py + engine.py)

struct LatLon { let lat: Double; let lon: Double }

enum Lie { case tee, fairway, lightRough, thickRough, sand, hardpan, divot }

struct Wind { let speedMph: Double; let fromDeg: Double; static let calm = Wind(speedMph: 0, fromDeg: 0) }

struct ShotAdvice {
    let rawYards: Double
    let playsLikeYards: Double
    let club: String
    let aimNote: String
    // ... mirrors engine.ShotAdvice
}

protocol CaddyEngine {
    func distances(player: LatLon, hole: Hole) -> (front: Double, center: Double, back: Double)
    func recommend(player: LatLon, hole: Hole, wind: Wind, lie: Lie) -> ShotAdvice
}

struct Hole { let number: Int; let par: Int /* + tee/green/hazards */ }

// MARK: - Glue: glasses I/O (Meta toolkit) -> engine -> speech

/// Wires the real device signals to the engine. Lives alongside `WearablesManager`
/// from the MetaGlassesApp scaffold.
///
///   phone GPS (CoreLocation)         -> player: LatLon        // NOT glasses GPS — see README
///   glasses camera (MWDATCamera)     -> Lie (on-device CNN)   // PRD §5.4
///   glasses mic (MWDAT audio)        -> voice Intent (ASR)    // PRD F-07
///   engine.recommend(...)            -> ShotAdvice
///   speak(advice) -> glasses speaker (TTS)                    // PRD §5.4 step 5
final class CaddyController {
    private let engine: CaddyEngine
    init(engine: CaddyEngine) { self.engine = engine }

    /// Called when the IMU/camera detect the address position (PRD §7.3).
    /// `lieImage` comes from `WearablesManager.capturePhoto()`.
    func onApproach(player: LatLon, hole: Hole, wind: Wind, lie: Lie) -> String {
        let advice = engine.recommend(player: player, hole: hole, wind: wind, lie: lie)
        return speak(advice)                       // hand this string to Meta neural TTS
    }

    private func speak(_ a: ShotAdvice) -> String {
        // Mirror of caddyview/audio.py: speak_advice()
        var s = "\(Int(a.rawYards.rounded())) to the flag."
        if abs(a.playsLikeYards - a.rawYards) >= 3 {
            s += " Plays like \(Int(a.playsLikeYards.rounded()))."
        }
        s += " Take the \(a.club.lowercased())."
        if !a.aimNote.isEmpty { s += " \(a.aimNote)." }
        return s
    }
}
