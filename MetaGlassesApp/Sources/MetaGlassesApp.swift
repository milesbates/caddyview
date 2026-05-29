import SwiftUI
import MWDATCore

@main
struct MetaGlassesApp: App {
    @StateObject private var wearables = WearablesManager()

    init() {
        // Configure the Wearables SDK once, as early as possible.
        do {
            try Wearables.configure()
        } catch {
            assertionFailure("Failed to configure Wearables SDK: \(error)")
        }
    }

    var body: some Scene {
        WindowGroup {
            ContentView()
                .environmentObject(wearables)
                // The toolkit completes registration via a redirect back into the app
                // using the custom URL scheme declared in Info.plist (AppLinkURLScheme).
                .onOpenURL { url in
                    Task { await wearables.handleCallback(url: url) }
                }
        }
    }
}
