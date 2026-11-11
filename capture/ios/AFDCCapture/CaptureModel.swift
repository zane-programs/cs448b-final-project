// CaptureModel.swift
//
// The app's state, and the only place where the UI, the two recorders and the session writer
// meet. Everything here runs on the main thread (`@MainActor`); the recorders do their work on
// their own queues and report back with messages (see ARKitRecorder.swift, DualLensRecorder.swift).
//
// What this file decides:
// - which mode is running, and that only one of them owns the cameras at a time;
// - when a session folder is created, what goes into session.json, and when it is finished;
// - which warnings are showing (the rules themselves are in CaptureCore/Warnings.swift);
// - what "Lock", "Reuse last lock" and "Unlock" do in the current mode.

import CaptureCore
import Observation
import UIKit
import simd

@MainActor
@Observable
final class CaptureModel {

    // MARK: - What the screen shows

    private(set) var mode = CaptureMode.arkit
    private(set) var isSwitchingMode = false
    var zone = UserDefaults.standard.string(forKey: Keys.zone) ?? "Z1"
    var note = ""
    private(set) var recentZones = UserDefaults.standard.stringArray(forKey: Keys.recentZones) ?? []

    private(set) var cameraReady = false
    private(set) var cameraSummary = "Starting camera…"   // e.g. "3840x2160@30 · depth"
    private(set) var errorMessage: String?

    private(set) var locks = CameraLocks()     // the values applied by Lock; empty while in auto
    private(set) var isLocked = false          // what the cameras themselves report
    private(set) var lockReadout: [String] = ["–"]
    private(set) var offersSixtieth = false    // 1/120 s needed more ISO than the camera has
    private(set) var hasStoredLock = false

    private(set) var warnings: [Warning] = []
    private(set) var trackingLabel = ""        // ARKit's tracking state, shown with the tracking warning
    private(set) var trail = TrailData()

    private(set) var isRecording = false
    private(set) var isStopping = false
    private(set) var elapsedS = 0.0
    private(set) var framesKept = 0
    private(set) var freeBytes: Int64?
    private(set) var sessionNames: [String] = []

    // MARK: - Not shown directly

    @ObservationIgnored private(set) lazy var arkit = ARKitRecorder { [weak self] message in self?.handle(message) }
    @ObservationIgnored private(set) lazy var dualLens = DualLensRecorder { [weak self] message in self?.handle(message) }

    @ObservationIgnored private var arkitStatus = ARKitStatus()
    @ObservationIgnored private var dualLensStatus = DualLensStatus()
    @ObservationIgnored private var tracker = WarningTracker()
    @ObservationIgnored private var thermal = ThermalLevel.nominal
    @ObservationIgnored private var open: OpenSession?
    /// Events that happened while nothing was being recorded (a lock, a camera restart). They are
    /// written at the top of the next session's events.jsonl, so each session tells its own story.
    @ObservationIgnored private var pendingEvents: [EventRecord] = []
    /// Auto-exposure readings from the last Lock, for the 1/60 s fallback.
    @ObservationIgnored private var lastAuto: [Lens: AutoExposureReading] = [:]
    @ObservationIgnored private var clipNumber = 0
    @ObservationIgnored private var tickCount = 0
    @ObservationIgnored private var hasActivated = false

    /// The session being recorded.
    private struct OpenSession {
        let writer: SessionWriter
        var info: SessionInfo
        let startedAtUptime: Double
        var lastSavedAtUptime: Double
        /// Held from Record until the files are closed. iOS fails a movie writer that is still
        /// writing when the app reaches the background unless a background task is already running
        /// (AVAssetWriter.h, `startWriting`); begun only at Stop, it would come too late.
        let backgroundTask: UIBackgroundTaskIdentifier
    }

    private enum Keys {
        static let zone = "zone"
        static let recentZones = "recentZones"
        static func lastLock(_ mode: CaptureMode) -> String { "lastLock.\(mode.rawValue)" }
    }

    /// Seconds on the host clock: the clock of ARFrame.timestamp and of every `t` we write.
    private var now: Double { ProcessInfo.processInfo.systemUptime }

    // MARK: - App lifecycle

    /// Called when the screen appears. Only the first call does anything.
    func activate() {
        guard !hasActivated else { return }
        hasActivated = true
        UIApplication.shared.isIdleTimerDisabled = true   // the screen must not sleep during a scan
        try? FileManager.default.createDirectory(at: Self.sessionsRoot, withIntermediateDirectories: true)
        refreshSessions()
        hasStoredLock = storedLock(for: mode) != nil
        startCurrentMode()
    }

    /// Called four times a second by the screen (see ContentView). Everything that is polled
    /// rather than pushed happens here.
    func tick() {
        tickCount += 1
        if tickCount % 4 == 1 {   // once a second
            freeBytes = Self.freeBytesOnDisk()
            let level = Self.thermalLevel()
            if level != thermal {
                thermal = level
                record("thermal", level.rawValue)
            }
        }
        if mode == .dualLens { dualLens.requestStatus() }
        evaluateWarnings()

        guard isRecording, !isStopping, var session = open else { return }
        elapsedS = now - session.startedAtUptime
        // §2.6: rewrite session.json every 30 s, so a crash loses at most that much bookkeeping.
        if now - session.lastSavedAtUptime >= 30 {
            session.lastSavedAtUptime = now
            open = session
            session.writer.writeSessionInfo(infoWithLatestNumbers(session.info))
        }
        // §2.5: a critical thermal state or less than 5 GB free stops the recording cleanly.
        if let reason = WarningRules.stopReason(freeBytes: freeBytes, thermal: thermal) {
            stopRecording(reason: reason)
        }
    }

    /// Called when the scene phase changes. In the background the cameras are taken away, so a
    /// recording in progress ends there (`stop_reason: interrupted`). The GPU is given up already
    /// when the app stops being active, the step before the background (see ImageEncoding).
    func scenePhaseChanged(isActive: Bool, isInBackground: Bool) {
        ImageEncoding.setGPUAllowed(isActive)
        if isInBackground { stopRecording(reason: .interrupted) }
    }

    // MARK: - Modes

    func switchMode(to newMode: CaptureMode) {
        guard newMode != mode, !isRecording, !isStopping, !isSwitchingMode else { return }
        let oldMode = mode
        mode = newMode
        isSwitchingMode = true
        resetCameraState()
        hasStoredLock = storedLock(for: newMode) != nil
        // The old mode must have let go of the cameras before the new one asks for them.
        let startNewMode: @MainActor @Sendable () -> Void = { [weak self] in
            self?.isSwitchingMode = false
            self?.startCurrentMode()
        }
        switch oldMode {
        case .arkit: arkit.pause(then: startNewMode)
        case .dualLens: dualLens.stop(then: startNewMode)
        }
    }

    /// The "Restart camera" button. In ARKit mode with a working session this resets tracking and
    /// starts a new world (for when tracking is lost for good); otherwise it starts from scratch.
    func restartCamera() {
        guard !isRecording, !isStopping, !isSwitchingMode else { return }
        errorMessage = nil
        switch mode {
        case .arkit where cameraReady:
            arkit.resetWorld()   // keeps the format and the lock
        case .arkit:
            resetCameraState()
            arkit.start()
        case .dualLens:
            resetCameraState()
            dualLens.stop { [weak self] in self?.dualLens.start() }
        }
    }

    private func startCurrentMode() {
        switch mode {
        case .arkit: arkit.start()
        case .dualLens: dualLens.start()
        }
    }

    /// Both recorders start in auto mode, so forget everything about the previous lock.
    private func resetCameraState() {
        cameraReady = false
        cameraSummary = "Starting camera…"
        errorMessage = nil
        locks = CameraLocks()
        isLocked = false
        lastAuto = [:]
        offersSixtieth = false
        arkitStatus = ARKitStatus()
        dualLensStatus = DualLensStatus()
        refreshLockReadout()
    }

    // MARK: - Messages from the recorders

    private func handle(_ message: ARKitMessage) {
        switch message {
        case .status(let status):
            guard mode == .arkit else { return }   // a late message from the mode we just left
            arkitStatus = status
            cameraReady = status.isReady
            if let format = status.videoFormat {
                cameraSummary = "\(format.width)x\(format.height)@\(format.fps) · " + (status.depthSemantic == "none" ? "NO depth" : "depth")
            }
            trackingLabel = status.tracking
            isLocked = status.camera?.isLocked ?? false
            if isRecording { framesKept = status.counts.framesKept }
            updateTrail(with: status)
            refreshLockReadout()
            evaluateWarnings()
        case .log(let event):
            record(event)
        case .interrupted:
            stopRecording(reason: .interrupted)
        case .failed(let text):
            errorMessage = text
            cameraReady = false
            stopRecording(reason: .interrupted)
        }
    }

    private func handle(_ message: DualLensMessage) {
        switch message {
        case .status(let status):
            guard mode == .dualLens else { return }
            dualLensStatus = status
            cameraReady = status.isReady
            cameraSummary = status.streams.map { "\($0.lens == .wide ? "1×" : "0.5×") \($0.width)x\($0.height)" }.joined(separator: " · ")
            isLocked = status.cameras.count == Lens.allCases.count && status.cameras.values.allSatisfy(\.isLocked)
            if isRecording { framesKept = status.counts.framesKept }
            refreshLockReadout()
        case .log(let event):
            record(event)
        case .interrupted:
            stopRecording(reason: .interrupted)
        case .failed(let text):
            errorMessage = text
            cameraReady = false
            stopRecording(reason: .interrupted)
        }
    }

    private func updateTrail(with status: ARKitStatus) {
        guard status.isReady else { return }
        if status.worldID != trail.worldID {
            // A new world has a new origin; positions from the old one would be drawn in the wrong place.
            trail = TrailData()
            trail.worldID = status.worldID
        }
        // Top-down: keep x and z, drop the height y.
        let here = SIMD2(status.position.x, status.position.z)
        if trail.path.last.map({ simd_distance($0, here) >= 0.1 }) ?? true {
            trail.path.append(here)   // one point per 10 cm keeps the drawing light on a long walk
        }
        trail.current = here
        trail.yawDeg = status.yawDeg
        for kept in status.newKeptPositions {
            trail.kept.append(TrailData.Dot(point: SIMD2(kept.x, kept.z), clip: clipNumber))
        }
    }

    // MARK: - Warnings

    private func evaluateWarnings() {
        var input = WarningInputs(t: now)
        input.freeBytes = freeBytes
        input.thermal = thermal
        input.isLocked = isLocked || !cameraReady   // no "not locked" banner while the camera is still starting

        if cameraReady {
            switch mode {
            case .arkit:
                input.speedMS = arkitStatus.speedMS
                input.angularDegS = arkitStatus.angularDegS
                input.trackingIsLimited = arkitStatus.tracking != "normal"
                if let camera = arkitStatus.camera {
                    input.isoReadings = [(iso: camera.iso, maxISO: camera.maxISO)]
                    if let lock = locks.wide {
                        // Prefer the frame's own EXIF values; fall back to what the device reports.
                        input.exposureChecks = [ExposureCheck(
                            lockedExposureS: lock.exposureDurationS, lockedISO: lock.iso,
                            observedExposureS: arkitStatus.exifExposureS ?? camera.exposureS,
                            observedISO: arkitStatus.exifISO ?? camera.iso)]
                    }
                }
            case .dualLens:
                for lens in Lens.allCases {
                    guard let camera = dualLensStatus.cameras[lens] else { continue }
                    input.isoReadings.append((iso: camera.iso, maxISO: camera.maxISO))
                    if let lock = locks[lens] {
                        input.exposureChecks.append(ExposureCheck(
                            lockedExposureS: lock.exposureDurationS, lockedISO: lock.iso,
                            observedExposureS: camera.exposureS, observedISO: camera.iso))
                    }
                }
            }
        }

        let changes = tracker.update(input)
        warnings = tracker.activeSorted
        guard isRecording else { return }
        for change in changes {
            record(change.isActive ? "warning_on" : "warning_off", change.warning.rawValue)
        }
    }

    // MARK: - Camera lock (§2.4)

    /// The Lock button, and with `shutterS` = 1/60 the low-light fallback.
    func lockCameras(shutterS: Double = ExposureMath.targetShutterS) {
        guard cameraReady, !isRecording else { return }
        let isFallback = shutterS != ExposureMath.targetShutterS
        switch mode {
        case .arkit:
            arkit.lock(targetShutterS: shutterS, reusing: isFallback ? lastAuto[.wide] : nil) { [weak self] result in
                self?.lockFinished(result.map { [Lens.wide: $0] }, shutterS: shutterS)
            }
        case .dualLens:
            dualLens.lock(targetShutterS: shutterS, reusing: isFallback && !lastAuto.isEmpty ? lastAuto : nil) { [weak self] result in
                self?.lockFinished(result, shutterS: shutterS)
            }
        }
    }

    private func lockFinished(_ result: Result<[Lens: LockOutcome], CameraLockError>, shutterS: Double) {
        switch result {
        case .failure(let error):
            errorMessage = "Lock failed: \(error)"
        case .success(let outcomes):
            locks = CameraLocks(wide: outcomes[.wide]?.values, ultrawide: outcomes[.ultrawide]?.values)
            lastAuto = outcomes.mapValues(\.auto)
            // §2.4 step 2: if the ISO hit its maximum at 1/120 s, offer 1/60 s.
            offersSixtieth = shutterS == ExposureMath.targetShutterS && outcomes.values.contains(where: \.isoClampedAtMax)
            isLocked = true   // confirmed by the next camera readout
            refreshLockReadout()
            record("lock_applied", lockReadout.joined(separator: "; "))
        }
    }

    /// Back to auto exposure, white balance and focus.
    func unlockCameras() {
        guard !isRecording else { return }
        switch mode {
        case .arkit: arkit.unlock()
        case .dualLens: dualLens.unlock()
        }
        locks = CameraLocks()
        isLocked = false
        lastAuto = [:]
        offersSixtieth = false
        refreshLockReadout()
        record("lock_released", "back to auto")
    }

    /// The "Reuse last lock" button: the values stored when the previous session in this mode
    /// started, applied as they are, so zones shot on different nights match.
    func reuseLastLock() {
        guard cameraReady, !isRecording, let stored = storedLock(for: mode) else { return }
        let finished: @MainActor @Sendable (Result<CameraLocks, CameraLockError>) -> Void = { [weak self] result in
            guard let self else { return }
            switch result {
            case .failure(let error):
                errorMessage = "Reuse last lock failed: \(error)"
            case .success(let applied):
                locks = applied
                lastAuto = [:]
                offersSixtieth = false
                isLocked = true
                refreshLockReadout()
                record("lock_applied", "reused: " + lockReadout.joined(separator: "; "))
            }
        }
        switch mode {
        case .arkit:
            guard let wide = stored.wide else { return }
            arkit.applyLock(wide) { result in finished(result.map { CameraLocks(wide: $0) }) }
        case .dualLens:
            dualLens.applyLock(stored, completion: finished)
        }
    }

    private func storedLock(for mode: CaptureMode) -> CameraLocks? {
        guard let data = UserDefaults.standard.data(forKey: Keys.lastLock(mode)),
              let stored = try? JSONDecoder().decode(CameraLocks.self, from: data), stored.wide != nil else { return nil }
        return stored
    }

    /// One line per camera: `1/120 · ISO 640 · 3600 K · focus 0.82` when locked,
    /// the live auto values otherwise.
    private func refreshLockReadout() {
        func line(prefix: String, lock: CameraLockValues?, camera: CameraReadout?) -> String {
            if let lock {
                return prefix + "\(ExposureMath.shutterLabel(lock.exposureDurationS)) · ISO \(Int(lock.iso.rounded())) · "
                    + "\(Int(lock.wbTemperatureK.rounded())) K · focus " + String(format: "%.2f", lock.lensPosition)
            }
            if let camera {
                return prefix + "auto · \(ExposureMath.shutterLabel(camera.exposureS)) · ISO \(Int(camera.iso.rounded())) · focus "
                    + String(format: "%.2f", camera.lensPosition)
            }
            return prefix + "–"
        }
        switch mode {
        case .arkit:
            lockReadout = [line(prefix: "", lock: locks.wide, camera: arkitStatus.camera)]
        case .dualLens:
            lockReadout = [line(prefix: "1×  ", lock: locks.wide, camera: dualLensStatus.cameras[.wide]),
                           line(prefix: "0.5×  ", lock: locks.ultrawide, camera: dualLensStatus.cameras[.ultrawide])]
        }
    }

    // MARK: - Recording

    func startRecording() {
        guard cameraReady, !isRecording, !isStopping, !isSwitchingMode else { return }
        let startDate = Date()
        zone = SessionNaming.sanitizedZone(zone)

        var arkitInfo: ARKitInfo?
        var dualLensInfo: DualLensInfo?
        switch mode {
        case .arkit:
            guard let format = arkitStatus.videoFormat else { return }
            arkitInfo = ARKitInfo(worldID: arkitStatus.worldID, videoFormat: format, depthSemantic: arkitStatus.depthSemantic)
        case .dualLens:
            dualLensInfo = DualLensInfo(streams: dualLensStatus.streams, multicamFormats: dualLensStatus.multicamFormats,
                                        hardwareCost: dualLensStatus.hardwareCost,
                                        systemPressureCost: dualLensStatus.systemPressureCost)
        }
        let info = SessionInfo(
            sessionID: SessionNaming.sessionID(start: startDate, zone: zone, mode: mode),
            mode: mode, zone: zone, note: note, appVersion: Self.appVersion, device: Self.deviceInfo,
            startedAtUTC: SessionNaming.utcTimestamp(startDate),
            cameraLock: isLocked ? locks : CameraLocks(),   // an unlocked session says so with an empty object
            arkit: arkitInfo, dualLens: dualLensInfo)

        let writer: SessionWriter
        do {
            writer = try SessionWriter(sessionsRoot: Self.sessionsRoot, info: info) { [weak self] message in
                DispatchQueue.main.async { self?.writerFailed(message) }   // called on the writer queue
            }
        } catch {
            errorMessage = "Cannot create the session folder: \((error as? SessionWriterError)?.description ?? error.localizedDescription)"
            return
        }

        for event in pendingEvents {
            writer.appendEvent(event)
        }
        pendingEvents.removeAll()
        open = OpenSession(writer: writer, info: info, startedAtUptime: now, lastSavedAtUptime: now,
                           backgroundTask: UIApplication.shared.beginBackgroundTask(withName: "capture session"))
        isRecording = true
        elapsedS = 0
        framesKept = 0
        tracker.resetTotals()
        record("session_start", info.sessionID)
        for warning in tracker.activeSorted {
            record("warning_on", warning.rawValue)   // already showing when the recording began
        }
        rememberZone()
        if isLocked, let data = try? JSONEncoder().encode(locks) {
            UserDefaults.standard.set(data, forKey: Keys.lastLock(mode))
            hasStoredLock = true
        }

        switch mode {
        case .arkit:
            clipNumber += 1
            arkit.beginClip(writer: writer)
        case .dualLens:
            dualLens.beginRecording(writer: writer) { [weak self] failure in
                guard let self, let failure else { return }
                errorMessage = "Recording could not start: \(failure)"
                stopRecording(reason: .interrupted)
            }
        }
    }

    /// Safe to call at any time and more than once; only the first call for a session does anything.
    func stopRecording(reason: StopReason) {
        guard isRecording, !isStopping else { return }
        isStopping = true
        // If this stop was caused by the app going to the background, the session's background task
        // (see OpenSession) gives the few seconds needed to encode the queued frames and close the files.
        let finish: @MainActor @Sendable (Counts, [Lens: MovieOutcome]) -> Void = { [weak self] counts, movies in
            self?.finishSession(counts: counts, movies: movies, reason: reason)
        }
        switch mode {
        case .arkit: arkit.endClip { counts in finish(counts, [:]) }
        case .dualLens: dualLens.endRecording(completion: finish)
        }
    }

    /// The recorder has stopped feeding the writer; write the final session.json and close.
    /// `movies` is empty in ARKit mode.
    private func finishSession(counts: Counts, movies: [Lens: MovieOutcome], reason: StopReason) {
        guard let session = open else { return }
        var info = session.info
        info.counts = counts
        info.warnings = tracker.totals
        info.endedAtUTC = SessionNaming.utcTimestamp(Date())
        info.stopReason = reason
        if var dualLens = info.dualLens {
            // session.json lists only movies that exist, and marks one whose writer failed, so the
            // pipeline does not trust that movie's frame CSV. (The details are in events.jsonl.)
            var problems: [String] = []
            dualLens.streams = dualLens.streams.compactMap { stream in
                var stream = stream
                switch movies[stream.lens] {
                case .empty?:
                    problems.append("\(stream.file): no frames recorded")
                    return nil
                case .failed(let why)?:
                    stream.complete = false
                    problems.append("\(stream.file) is cut short (\(why))")
                case .complete?, nil:
                    break
                }
                return stream
            }
            info.dualLens = dualLens
            if !problems.isEmpty { errorMessage = "Video not fully recorded: " + problems.joined(separator: "; ") }
        }
        record("session_stop", reason.rawValue)
        let backgroundTask = session.backgroundTask
        session.writer.finish(info) { [weak self] in
            // On the writer queue, after the last file is closed.
            DispatchQueue.main.async {
                UIApplication.shared.endBackgroundTask(backgroundTask)
                self?.refreshSessions()
            }
        }
        open = nil
        isRecording = false
        isStopping = false
        framesKept = counts.framesKept
    }

    private func infoWithLatestNumbers(_ info: SessionInfo) -> SessionInfo {
        var info = info
        info.counts = mode == .arkit ? arkitStatus.counts : dualLensStatus.counts
        info.warnings = tracker.totals
        return info
    }

    private func writerFailed(_ message: String) {
        errorMessage = message
        stopRecording(reason: .interrupted)
    }

    /// Writes an event to the open session, or holds it for the next one.
    private func record(_ event: EventRecord) {
        if let open {
            open.writer.appendEvent(event)
        } else {
            pendingEvents.append(event)
            if pendingEvents.count > 200 { pendingEvents.removeFirst() }
        }
    }

    private func record(_ event: String, _ detail: String) {
        record(EventRecord(t: now, event: event, detail: detail))
    }

    private func rememberZone() {
        recentZones.removeAll { $0 == zone }
        recentZones.insert(zone, at: 0)
        recentZones = Array(recentZones.prefix(12))
        UserDefaults.standard.set(zone, forKey: Keys.zone)
        UserDefaults.standard.set(recentZones, forKey: Keys.recentZones)
    }

    func dismissError() {
        errorMessage = nil
    }

    // MARK: - Sessions on disk (§2.7)

    /// `Documents/sessions/`. Documents is what Finder and `devicectl` see (UIFileSharingEnabled).
    static let sessionsRoot = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        .appendingPathComponent(SessionLayout.sessionsFolder, isDirectory: true)

    func refreshSessions() {
        let names = (try? FileManager.default.contentsOfDirectory(atPath: Self.sessionsRoot.path)) ?? []
        sessionNames = names.filter { !$0.hasPrefix(".") }.sorted(by: >)   // names start with the UTC time: newest first
    }

    func deleteSession(named name: String) {
        guard name != open?.info.sessionID else { return }   // never the one being recorded
        do {
            try FileManager.default.removeItem(at: Self.sessionsRoot.appendingPathComponent(name))
        } catch {
            errorMessage = "Could not delete \(name): \(error.localizedDescription)"
        }
        refreshSessions()
    }

    // MARK: - Facts about the phone

    /// Free space as iOS counts it for "important" data: this includes space the system would
    /// free on demand (caches), so it is the number that decides whether a write succeeds.
    private static func freeBytesOnDisk() -> Int64? {
        let home = URL(fileURLWithPath: NSHomeDirectory())
        return try? home.resourceValues(forKeys: [.volumeAvailableCapacityForImportantUsageKey]).volumeAvailableCapacityForImportantUsage
    }

    private static func thermalLevel() -> ThermalLevel {
        switch ProcessInfo.processInfo.thermalState {
        case .nominal: return .nominal
        case .fair: return .fair
        case .serious: return .serious
        case .critical: return .critical
        @unknown default: return .serious
        }
    }

    /// "1.0 (1)": marketing version and build number from the app's Info.plist.
    private static var appVersion: String {
        let info = Bundle.main.infoDictionary ?? [:]
        return "\(info["CFBundleShortVersionString"] as? String ?? "?") (\(info["CFBundleVersion"] as? String ?? "?"))"
    }

    /// The hardware identifier, e.g. "iPhone16,2" for the 15 Pro Max. `UIDevice.model` only says "iPhone".
    private static var deviceInfo: DeviceInfo {
        var system = utsname()
        uname(&system)
        let machine = withUnsafeBytes(of: &system.machine) { bytes in
            String(decoding: bytes.prefix { $0 != 0 }, as: UTF8.self)
        }
        return DeviceInfo(model: machine, systemVersion: UIDevice.current.systemVersion)
    }
}
