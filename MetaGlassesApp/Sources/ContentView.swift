import SwiftUI

struct ContentView: View {
    @EnvironmentObject private var wearables: WearablesManager

    var body: some View {
        NavigationStack {
            VStack(spacing: 16) {
                statusCard

                preview

                controls

                if let error = wearables.errorMessage {
                    Text(error)
                        .font(.footnote)
                        .foregroundStyle(.red)
                        .multilineTextAlignment(.center)
                }

                Spacer()
            }
            .padding()
            .navigationTitle("Meta Glasses")
        }
    }

    private var statusCard: some View {
        VStack(alignment: .leading, spacing: 4) {
            Label("Registration: \(wearables.registrationState)", systemImage: "link")
            Label("Devices: \(wearables.deviceCount)", systemImage: "eyeglasses")
            Label(wearables.isStreaming ? "Streaming" : "Idle",
                  systemImage: wearables.isStreaming ? "dot.radiowaves.left.and.right" : "pause.circle")
        }
        .font(.subheadline)
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding()
        .background(.thinMaterial, in: RoundedRectangle(cornerRadius: 12))
    }

    @ViewBuilder
    private var preview: some View {
        ZStack {
            RoundedRectangle(cornerRadius: 12)
                .fill(Color.black.opacity(0.85))
            if let frame = wearables.capturedPhoto ?? wearables.latestFrame {
                Image(uiImage: frame)
                    .resizable()
                    .scaledToFit()
                    .clipShape(RoundedRectangle(cornerRadius: 12))
            } else {
                Text("No camera feed")
                    .foregroundStyle(.white.opacity(0.6))
            }
        }
        .frame(height: 280)
    }

    private var controls: some View {
        VStack(spacing: 12) {
            Button {
                wearables.startRegistration()
            } label: {
                Label("Connect glasses", systemImage: "link.badge.plus")
                    .frame(maxWidth: .infinity)
            }
            .buttonStyle(.borderedProminent)

            Button {
                Task {
                    await wearables.requestCameraPermission()
                    await wearables.startCamera()
                }
            } label: {
                Label("Start camera", systemImage: "video")
                    .frame(maxWidth: .infinity)
            }
            .buttonStyle(.bordered)

            HStack {
                Button {
                    wearables.capturePhoto()
                } label: {
                    Label("Capture", systemImage: "camera")
                        .frame(maxWidth: .infinity)
                }
                .buttonStyle(.bordered)
                .disabled(!wearables.isStreaming)

                Button(role: .destructive) {
                    wearables.stopCamera()
                } label: {
                    Label("Stop", systemImage: "stop.circle")
                        .frame(maxWidth: .infinity)
                }
                .buttonStyle(.bordered)
                .disabled(!wearables.isStreaming)
            }
        }
    }
}

#Preview {
    ContentView().environmentObject(WearablesManager())
}
