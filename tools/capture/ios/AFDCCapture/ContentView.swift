// ContentView.swift
//
// The one screen (agents/capture-tooling.md §2.5), top to bottom: mode, zone, lock row, warnings,
// trail map (ARKit mode), camera preview, counters, record button.
//
// The view holds no logic. It shows what CaptureModel publishes and forwards taps to it.

import CaptureCore
import SwiftUI

struct ContentView: View {
    @State private var model = CaptureModel()
    @State private var showsSessions = false
    @Environment(\.scenePhase) private var scenePhase

    var body: some View {
        VStack(spacing: 8) {
            modePicker
            zoneRow
            lockRow
            warningsStrip
            if model.mode == .arkit {
                TrailMapView(trail: model.trail)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            }
            preview
            counters
            recordButton
        }
        .padding(.horizontal, 12)
        .padding(.bottom, 8)
        .preferredColorScheme(.dark)
        .task {
            // Starts the camera, then drives the model's polling four times a second for as long
            // as the screen exists.
            model.activate()
            while !Task.isCancelled {
                model.tick()
                try? await Task.sleep(for: .milliseconds(250))
            }
        }
        .onChange(of: scenePhase) { _, phase in
            model.scenePhaseChanged(isActive: phase == .active, isInBackground: phase == .background)
        }
        .sheet(isPresented: $showsSessions) {
            SessionListView(model: model)
        }
    }

    // MARK: - Rows

    private var modePicker: some View {
        Picker("Mode", selection: Binding(get: { model.mode }, set: { model.switchMode(to: $0) })) {
            Text("ARKit").tag(CaptureMode.arkit)
            Text("Dual-lens").tag(CaptureMode.dualLens)
        }
        .pickerStyle(.segmented)
        .disabled(model.isRecording || model.isStopping || model.isSwitchingMode)
    }

    private var zoneRow: some View {
        HStack(spacing: 8) {
            TextField("Zone", text: $model.zone)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
                .frame(maxWidth: 150)
            Menu {
                ForEach(model.recentZones, id: \.self) { zone in
                    Button(zone) { model.zone = zone }
                }
            } label: {
                Image(systemName: "clock.arrow.circlepath")
            }
            .disabled(model.recentZones.isEmpty)
            TextField("Note", text: $model.note)
        }
        .textFieldStyle(.roundedBorder)
        .submitLabel(.done)
        .disabled(model.isRecording)
    }

    private var lockRow: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(spacing: 8) {
                if model.isLocked {
                    Button("Unlock") { model.unlockCameras() }
                } else {
                    Button("Lock") { model.lockCameras() }
                }
                Button("Reuse last lock") { model.reuseLastLock() }
                    .disabled(!model.hasStoredLock)
                if model.offersSixtieth {
                    // Too dark for 1/120 s. 1/60 s is still a whole number of 120 Hz flicker periods.
                    Button("Use 1/60") { model.lockCameras(shutterS: ExposureMath.fallbackShutterS) }
                        .tint(.orange)
                }
                Spacer()
            }
            .buttonStyle(.bordered)
            .disabled(!model.cameraReady || model.isRecording)

            ForEach(model.lockReadout, id: \.self) { line in
                Text(line)
                    .font(.system(.footnote, design: .monospaced))
                    .foregroundStyle(model.warnings.contains(.settingsDrift) ? Color.red : Color.primary)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private var warningsStrip: some View {
        VStack(spacing: 4) {
            if let error = model.errorMessage {
                HStack {
                    Text(error).font(.footnote)
                    Spacer()
                    Button("Restart camera") { model.restartCamera() }
                    Button("OK") { model.dismissError() }
                }
                .buttonStyle(.bordered)
                .banner(.red)
            }
            ForEach(model.warnings, id: \.self) { warning in
                Text(text(for: warning))
                    .font(.footnote.weight(.semibold))
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .banner(warning == .notLocked || warning == .settingsDrift ? .red : .orange)
            }
        }
    }

    private func text(for warning: Warning) -> String {
        switch warning {
        case .notLocked: return "Not locked: exposure, white balance and focus are automatic"
        case .tooFast: return "Too fast: slow down"
        case .lowLight: return "Low light: ISO is at its maximum"
        case .trackingLimited: return "Tracking limited: \(model.trackingLabel)"
        case .storageLow: return "Storage low: \(gigabytes(model.freeBytes)) GB free (recording stops below 5 GB)"
        case .thermal: return "Phone is hot (recording stops at critical)"
        case .settingsDrift: return "Settings drift: the camera is not at the locked values"
        }
    }

    @ViewBuilder
    private var preview: some View {
        switch model.mode {
        case .arkit:
            ARPreview(session: model.arkit.session)
                .frame(height: 190)
                .clipShape(RoundedRectangle(cornerRadius: 8))
        case .dualLens:
            HStack(spacing: 8) {
                ForEach(Lens.allCases, id: \.self) { lens in
                    if let layer = model.dualLens.previewLayers[lens] {
                        LensPreview(layer: layer)
                            .aspectRatio(3.0 / 4.0, contentMode: .fit)
                            .overlay(alignment: .topLeading) {
                                Text(lens == .wide ? "1×" : "0.5×").font(.caption.bold()).padding(4)
                            }
                    }
                }
            }
            .frame(maxHeight: .infinity)
        }
    }

    private var counters: some View {
        HStack {
            Text(elapsedText)
            Text("·")
            Text("\(model.framesKept) frames")
            Text("·")
            Text("\(gigabytes(model.freeBytes)) GB free")
            Spacer()
            Text(model.cameraSummary).foregroundStyle(.secondary)
        }
        .font(.system(.footnote, design: .monospaced))
        .lineLimit(1)
        .minimumScaleFactor(0.6)
    }

    private var recordButton: some View {
        HStack {
            Button {
                showsSessions = true
            } label: {
                Label("Sessions", systemImage: "folder")
            }
            .disabled(model.isRecording)
            Spacer()
            Button {
                if model.isRecording { model.stopRecording(reason: .user) } else { model.startRecording() }
            } label: {
                Label(model.isRecording ? "Stop" : "Record", systemImage: model.isRecording ? "stop.fill" : "record.circle")
                    .font(.title3.bold())
                    .frame(width: 150, height: 44)
            }
            .buttonStyle(.borderedProminent)
            .tint(.red)
            .disabled(!model.cameraReady || model.isStopping || model.isSwitchingMode)
            Spacer()
            Button {
                model.restartCamera()
            } label: {
                Label("Restart", systemImage: "arrow.clockwise")
            }
            .disabled(model.isRecording || model.isStopping)
        }
        .labelStyle(.titleAndIcon)
        .font(.footnote)
    }

    // MARK: - Formatting

    private var elapsedText: String {
        let seconds = Int(model.elapsedS)
        return String(format: "%02d:%02d", seconds / 60, seconds % 60)
    }

    private func gigabytes(_ bytes: Int64?) -> String {
        guard let bytes else { return "?" }
        return String(format: "%.1f", Double(bytes) / 1e9)
    }
}

private extension View {
    /// The look of one line in the warnings strip.
    func banner(_ colour: Color) -> some View {
        self.padding(.horizontal, 8)
            .padding(.vertical, 5)
            .background(colour.opacity(0.85), in: RoundedRectangle(cornerRadius: 6))
            .foregroundStyle(.white)
    }
}

/// The sessions on the phone (§2.7): a list, and swipe to delete with a confirmation.
/// Copying sessions off the phone is done from the Mac (pull_from_phone.sh) or Finder, not here.
struct SessionListView: View {
    let model: CaptureModel
    @State private var pendingDelete: String?
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            List {
                ForEach(model.sessionNames, id: \.self) { name in
                    Text(name)
                        .font(.system(.footnote, design: .monospaced))
                        .swipeActions {
                            Button("Delete", role: .destructive) { pendingDelete = name }
                        }
                }
            }
            .overlay {
                if model.sessionNames.isEmpty {
                    ContentUnavailableView("No sessions", systemImage: "folder")
                }
            }
            .navigationTitle("Sessions")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Done") { dismiss() }
                }
            }
            .confirmationDialog("Delete this session from the phone?",
                                isPresented: Binding(get: { pendingDelete != nil }, set: { if !$0 { pendingDelete = nil } }),
                                titleVisibility: .visible) {
                Button("Delete \(pendingDelete ?? "")", role: .destructive) {
                    if let name = pendingDelete { model.deleteSession(named: name) }
                    pendingDelete = nil
                }
            } message: {
                Text("This cannot be undone. Make sure it has been copied to the Mac.")
            }
            .onAppear { model.refreshSessions() }
        }
    }
}
