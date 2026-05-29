import Foundation
import SwiftUI
import MWDATCore
import MWDATCamera

/// Observable wrapper around the Meta Wearables Device Access Toolkit.
///
/// Lifecycle: `configure` (done in the App) → `startRegistration` (user links their
/// glasses via the Meta AI app) → request a permission → a device appears → create a
/// `session` → add a camera `stream` → render frames / capture photos.
@MainActor
final class WearablesManager: ObservableObject {

    // MARK: - Published UI state

    @Published var registrationState: String = "unregistered"
    @Published var deviceCount: Int = 0
    @Published var isStreaming: Bool = false
    @Published var latestFrame: UIImage?
    @Published var capturedPhoto: UIImage?
    @Published var errorMessage: String?

    // MARK: - SDK handles

    private var session: DeviceSession?
    private var stream: CameraStream?

    init() {
        observeRegistration()
        observeDevices()
    }

    // MARK: - Registration

    /// Kicks off device linking. This hands off to the Meta AI app and returns via the
    /// app's custom URL scheme (handled by `handleCallback`).
    func startRegistration() {
        do {
            try Wearables.shared.startRegistration()
        } catch {
            errorMessage = "startRegistration failed: \(error)"
        }
    }

    /// Called from `.onOpenURL` when Meta redirects back into the app.
    func handleCallback(url: URL) async {
        do {
            _ = try await Wearables.shared.handleUrl(url)
        } catch {
            errorMessage = "handleUrl failed: \(error)"
        }
    }

    private func observeRegistration() {
        Task {
            for await state in Wearables.shared.registrationStateStream() {
                self.registrationState = String(describing: state)
            }
        }
    }

    private func observeDevices() {
        Task {
            // NOTE: a device will not appear here until the user has granted at least
            // one permission to this app inside the Meta AI app.
            for await devices in Wearables.shared.devicesStream() {
                self.deviceCount = devices.count
            }
        }
    }

    // MARK: - Permissions

    func requestCameraPermission() async {
        do {
            _ = try await Wearables.shared.requestPermission(.camera)
        } catch {
            errorMessage = "requestPermission(.camera) failed: \(error)"
        }
    }

    // MARK: - Session + camera stream

    func startCamera() async {
        do {
            let wearables = Wearables.shared
            let selector = AutoDeviceSelector(wearables: wearables)
            let session = try wearables.createSession(deviceSelector: selector)
            self.session = session

            try session.start()

            let config = StreamConfiguration(
                videoCodec: .raw,
                resolution: .low,
                frameRate: 24
            )

            guard let stream = try? session.addStream(config: config) else {
                errorMessage = "Failed to create camera stream"
                return
            }
            self.stream = stream

            stream.statePublisher.listen { [weak self] state in
                Task { @MainActor in
                    self?.isStreaming = (String(describing: state) == "streaming")
                }
            }

            stream.videoFramePublisher.listen { [weak self] frame in
                guard let image = frame.makeUIImage() else { return }
                Task { @MainActor in self?.latestFrame = image }
            }

            stream.photoDataPublisher.listen { [weak self] photoData in
                let image = UIImage(data: photoData.data)
                Task { @MainActor in self?.capturedPhoto = image }
            }

            await stream.start()
        } catch {
            errorMessage = "startCamera failed: \(error)"
        }
    }

    func capturePhoto() {
        stream?.capturePhoto(format: .jpeg)
    }

    func stopCamera() {
        stream = nil
        session = nil
        isStreaming = false
        latestFrame = nil
    }
}
