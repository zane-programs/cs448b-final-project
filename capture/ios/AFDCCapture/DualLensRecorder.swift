// DualLensRecorder.swift
//
// Dual-lens mode (agents/capture-tooling.md §2.3): the wide (1x) and ultra-wide (0.5x) back cameras
// recorded at the same time as two HEVC movies, plus CoreMotion at 100 Hz. No poses.
//
// Threads. Two serial queues, each owning part of this class's state:
//   `sessionQueue`  builds, starts and stops the capture session, picks formats, locks the cameras.
//   `outputQueue`   receives the video frames of BOTH cameras and owns the recording in progress.
// Two queues because `startRunning()` / `stopRunning()` block until the cameras have started or
// stopped, and must not be called on the queue that frames are delivered to.
// Public methods are called from the main thread and hop onto the right queue; results come back
// as `DualLensMessage` values posted to the main thread. File I/O for the CSVs happens on the
// SessionWriter's queue; the movies are written by AVAssetWriter on its own threads.
//
// The session graph is wired by hand (`addInputWithNoConnections`, explicit AVCaptureConnections),
// as in Apple's AVMultiCamPiP sample, because the automatic wiring of `addInput` / `addOutput`
// cannot tell which camera should feed which output.

import AVFoundation
import CaptureCore
import CoreMotion

/// A snapshot of the recorder, posted when it becomes ready and on every `requestStatus()`.
struct DualLensStatus: Sendable {
    var isReady = false
    var streams: [VideoStreamInfo] = []   // the two formats chosen, wide first
    var multicamFormats = MultiCamFormats(wide: [], ultrawide: [])
    var hardwareCost = 0.0
    var systemPressureCost = 0.0
    var cameras: [Lens: CameraReadout] = [:]
    var isRecording = false
    var counts = Counts()
}

enum DualLensMessage: Sendable {
    case status(DualLensStatus)
    case log(EventRecord)       // something for events.jsonl
    case interrupted            // the cameras were taken away (app in background, phone call): stop recording
    case failed(String)         // the session cannot run; show this to the user
}

struct DualLensError: Error, CustomStringConvertible {
    var description: String
}

/// How one movie ended, as reported by `endRecording`.
enum MovieOutcome: Sendable, Equatable {
    case complete
    case failed(String)   // the writer failed: the movie holds only its completed 10-second fragments
    case empty            // no frame was appended: there is no movie (the file is deleted)
}

// `@unchecked Sendable`: see "Threads" above. Each `var` is marked with the one queue that may
// touch it. The `let` properties are created in `init` and never replaced; the AVFoundation
// objects among them are used the way Apple's multi-camera sample uses them (configured on the
// session queue, displayed on the main thread).
final class DualLensRecorder: NSObject, AVCaptureVideoDataOutputSampleBufferDelegate, @unchecked Sendable {

    let session = AVCaptureMultiCamSession()
    /// One preview layer per camera; CameraPreviews.swift puts them on screen.
    let previewLayers: [Lens: AVCaptureVideoPreviewLayer]

    private let outputs: [Lens: AVCaptureVideoDataOutput]
    private let sessionQueue = DispatchQueue(label: "afdc.dual-lens.session")
    private let outputQueue = DispatchQueue(label: "afdc.dual-lens.frames", qos: .userInitiated, autoreleaseFrequency: .workItem)
    private let post: @MainActor @Sendable (DualLensMessage) -> Void
    private let motionManager = CMMotionManager()   // started and stopped on outputQueue
    private let motionQueue = OperationQueue()

    // Session queue only.
    private var isGraphBuilt = false
    private var devices: [Lens: AVCaptureDevice] = [:]
    private var inputs: [Lens: AVCaptureDeviceInput] = [:]
    private var status = DualLensStatus()
    private var lockToKeep: CameraLocks?   // re-applied after an interruption
    private var observers: [NSObjectProtocol] = []

    // Output queue only.
    private var recording: Recording?
    private var finishingWriters: [Lens: AVAssetWriter] = [:]   // between `finishWriting` and its result

    /// The recording in progress.
    private struct Recording {
        let writer: SessionWriter
        var assetWriters: [Lens: AVAssetWriter] = [:]
        var inputs: [Lens: AVAssetWriterInput] = [:]
        var expectedSize: [Lens: CMVideoDimensions] = [:]
        var frameIndex: [Lens: Int] = [.wide: 0, .ultrawide: 0]
        var sessionStart: CMTime?    // presentation time of the first frame seen on either camera
        var acceptsFrames = true     // false from the moment the session is interrupted or fails
        var hasReportedFailure = false
        var counts = Counts()
    }

    private static let frameRate: Int32 = 30
    private static let frameDurationS = 1.0 / Double(frameRate)

    init(post: @escaping @MainActor @Sendable (DualLensMessage) -> Void) {
        self.post = post
        var layers: [Lens: AVCaptureVideoPreviewLayer] = [:]
        var outputs: [Lens: AVCaptureVideoDataOutput] = [:]
        for lens in Lens.allCases {
            layers[lens] = AVCaptureVideoPreviewLayer(sessionWithNoConnection: session)
            outputs[lens] = AVCaptureVideoDataOutput()
        }
        self.previewLayers = layers
        self.outputs = outputs
        motionQueue.maxConcurrentOperationCount = 1
        super.init()
    }

    // MARK: - Called from the main thread

    /// Starts both cameras in auto mode. Reports `.status` with `isReady` when frames are flowing,
    /// or `.failed` with a reason.
    func start() {
        sessionQueue.async {
            switch AVCaptureDevice.authorizationStatus(for: .video) {
            case .authorized:
                self.startAuthorized()
            case .notDetermined:
                AVCaptureDevice.requestAccess(for: .video) { granted in
                    self.sessionQueue.async {
                        if granted { self.startAuthorized() } else { self.send(.failed("Camera access was not granted.")) }
                    }
                }
            default:
                self.send(.failed("Camera access is off for this app. Turn it on in Settings > Privacy & Security > Camera."))
            }
        }
    }

    /// Stops the cameras, then calls `completion` on the main thread. ARKit must not be started
    /// before this has finished: only one of the two can own the cameras.
    func stop(then completion: @escaping @MainActor @Sendable () -> Void) {
        sessionQueue.async {
            if self.session.isRunning { self.session.stopRunning() }
            // ARKit mode configures the same wide camera; a lock left on here would follow it there.
            for device in self.devices.values {
                try? CameraLock.release(device)
            }
            self.lockToKeep = nil
            self.status.isReady = false
            DispatchQueue.main.async { completion() }
        }
    }

    /// Asks for a fresh `.status` message (camera readouts, costs, counts). The UI polls this.
    func requestStatus() {
        sessionQueue.async {
            guard self.status.isReady else { return }
            for (lens, device) in self.devices {
                self.status.cameras[lens] = CameraLock.readout(of: device)
            }
            self.status.hardwareCost = Double(self.session.hardwareCost)
            self.status.systemPressureCost = Double(self.session.systemPressureCost)
            // Safe to wait here: the output queue never waits for the session queue.
            let (isRecording, counts) = self.outputQueue.sync { (self.recording != nil, self.recording?.counts ?? Counts()) }
            self.status.isRecording = isRecording
            self.status.counts = counts
            self.send(.status(self.status))
        }
    }

    /// The Lock button (§2.4) for both cameras: the same shutter time, the same white balance
    /// (temperature and tint read from the wide camera), and each camera's own ISO, because the
    /// two lenses have different apertures. `reusing` is nil for a normal lock; the 1/60 s fallback
    /// passes the auto-exposure readings of the first attempt.
    func lock(targetShutterS: Double, reusing earlier: [Lens: AutoExposureReading]?,
              completion: @escaping @MainActor @Sendable (Result<[Lens: LockOutcome], CameraLockError>) -> Void) {
        sessionQueue.async {
            let result: Result<[Lens: LockOutcome], CameraLockError>
            do {
                guard let wide = self.devices[.wide], let ultrawide = self.devices[.ultrawide] else {
                    throw CameraLockError(description: "the cameras are not running")
                }
                let whiteBalance = CameraLock.whiteBalance(of: wide)
                var outcomes: [Lens: LockOutcome] = [:]
                for (lens, device) in [(Lens.wide, wide), (Lens.ultrawide, ultrawide)] {
                    let auto = earlier?[lens] ?? CameraLock.autoExposure(of: device)
                    let locked = try CameraLock.lock(device, matching: auto, targetShutterS: targetShutterS,
                                                     frameDurationS: Self.frameDurationS, whiteBalance: whiteBalance)
                    outcomes[lens] = LockOutcome(values: locked.values, auto: auto, isoClampedAtMax: locked.isoClampedAtMax)
                }
                self.lockToKeep = CameraLocks(wide: outcomes[.wide]?.values, ultrawide: outcomes[.ultrawide]?.values)
                result = .success(outcomes)
            } catch {
                result = .failure(Self.lockError(error))
            }
            DispatchQueue.main.async { completion(result) }
        }
    }

    /// The "Reuse last lock" button: applies stored values to each camera as they are.
    func applyLock(_ locks: CameraLocks,
                   completion: @escaping @MainActor @Sendable (Result<CameraLocks, CameraLockError>) -> Void) {
        sessionQueue.async {
            let result: Result<CameraLocks, CameraLockError>
            do {
                var applied = CameraLocks()
                for lens in Lens.allCases {
                    guard let device = self.devices[lens], let values = locks[lens] else {
                        throw CameraLockError(description: "no stored lock for the \(lens.rawValue) camera")
                    }
                    applied[lens] = try CameraLock.apply(values, to: device, frameDurationS: Self.frameDurationS)
                }
                self.lockToKeep = applied
                result = .success(applied)
            } catch {
                result = .failure(Self.lockError(error))
            }
            DispatchQueue.main.async { completion(result) }
        }
    }

    /// Back to auto exposure, white balance and focus on both cameras.
    func unlock() {
        sessionQueue.async {
            self.lockToKeep = nil
            for device in self.devices.values {
                do {
                    try CameraLock.release(device)
                } catch {
                    self.log("error", "could not release the lock on \(device.localizedName): \(error.localizedDescription)")
                }
            }
        }
    }

    /// Creates the two movie files inside the session folder and starts CoreMotion.
    /// `completion` receives nil on success or a message on failure.
    func beginRecording(writer: SessionWriter, completion: @escaping @MainActor @Sendable (String?) -> Void) {
        sessionQueue.async {
            let streams = self.status.streams
            self.outputQueue.async {
                var failure: String?
                do {
                    self.recording = try Self.makeRecording(writer: writer, streams: streams)
                    self.startMotion(into: writer)
                } catch {
                    failure = (error as? DualLensError)?.description ?? error.localizedDescription
                }
                DispatchQueue.main.async { completion(failure) }
            }
        }
    }

    /// Finishes both movies and reports the final counts, and how each movie ended, on the main
    /// thread once the files are closed.
    func endRecording(completion: @escaping @MainActor @Sendable (Counts, [Lens: MovieOutcome]) -> Void) {
        // Through the session queue first, exactly like `beginRecording`, so that a stop tapped
        // right after a start cannot overtake it.
        sessionQueue.async {
            self.outputQueue.async { self.finishRecording(completion: completion) }
        }
    }

    /// Output queue.
    private func finishRecording(completion: @escaping @MainActor @Sendable (Counts, [Lens: MovieOutcome]) -> Void) {
        guard let recording else {
            // `beginRecording` failed, so no movie was started.
            let none = Dictionary(uniqueKeysWithValues: Lens.allCases.map { ($0, MovieOutcome.empty) })
            DispatchQueue.main.async { completion(Counts(), none) }
            return
        }
        self.recording = nil   // from here on the frame callbacks do nothing

        // Stop CoreMotion and let any callback already under way finish, so that nothing is
        // appended to motion.csv after the session's files are closed.
        motionManager.stopDeviceMotionUpdates()
        motionQueue.waitUntilAllOperationsAreFinished()

        var outcomes: [Lens: MovieOutcome] = [:]
        let allFinished = DispatchGroup()
        for lens in Lens.allCases {
            guard let assetWriter = recording.assetWriters[lens] else { continue }
            let file = SessionLayout.videoFile(lens)
            if recording.frameIndex[lens, default: 0] == 0 {
                // No frame was appended, so there is no movie. cancelWriting deletes the file, but
                // does nothing to a writer that has already failed, hence the explicit removal.
                assetWriter.cancelWriting()
                try? FileManager.default.removeItem(at: assetWriter.outputURL)
                log("error", "\(file): no frames were recorded")
                outcomes[lens] = .empty
            } else if assetWriter.status == .failed {
                let reason = assetWriter.error?.localizedDescription ?? "writer failed"
                log("error", "\(file): \(reason); the movie holds only its completed fragments")
                outcomes[lens] = .failed(reason)
            } else {
                recording.inputs[lens]?.markAsFinished()
                finishingWriters[lens] = assetWriter
                allFinished.enter()
                assetWriter.finishWriting { allFinished.leave() }
            }
        }
        let counts = recording.counts
        let decided = outcomes
        allFinished.notify(queue: outputQueue) {
            // Finishing can fail too (for example, when the app is suspended mid-way).
            var outcomes = decided
            for (lens, assetWriter) in self.finishingWriters {
                if assetWriter.status == .completed {
                    outcomes[lens] = .complete
                } else {
                    let reason = assetWriter.error?.localizedDescription ?? "finishing failed"
                    self.log("error", "\(SessionLayout.videoFile(lens)): \(reason); the movie holds only its completed fragments")
                    outcomes[lens] = .failed(reason)
                }
            }
            self.finishingWriters = [:]
            DispatchQueue.main.async { completion(counts, outcomes) }
        }
    }

    // MARK: - Building the session (session queue)

    private func startAuthorized() {
        do {
            if !isGraphBuilt {
                try buildGraph()
                observeSession()
                isGraphBuilt = true
            }
            // Every start begins in auto (§2.4 step 1), whatever an earlier visit to this mode left behind.
            lockToKeep = nil
            for device in devices.values {
                try? CameraLock.release(device)
            }
            try chooseFormats()
            session.startRunning()   // blocks until the cameras are running, or have failed to start
            guard session.isRunning else { throw DualLensError(description: "the capture session did not start") }
            status.isReady = true
            send(.status(status))
        } catch {
            status.isReady = false
            send(.failed("Dual-lens mode cannot start: \((error as? DualLensError)?.description ?? error.localizedDescription)"))
        }
    }

    /// Inputs, outputs and connections for both cameras. Done once; the session object is reused.
    private func buildGraph() throws {
        guard AVCaptureMultiCamSession.isMultiCamSupported else {
            throw DualLensError(description: "this device cannot run two cameras at once")
        }
        let deviceTypes: [Lens: AVCaptureDevice.DeviceType] = [.wide: .builtInWideAngleCamera, .ultrawide: .builtInUltraWideCamera]

        session.beginConfiguration()
        defer { session.commitConfiguration() }
        // We set the colour space ourselves (sRGB); stop the session from switching to wide colour.
        session.automaticallyConfiguresCaptureDeviceForWideColor = false

        for lens in Lens.allCases {
            guard let type = deviceTypes[lens], let output = outputs[lens], let previewLayer = previewLayers[lens],
                  let device = AVCaptureDevice.default(type, for: .video, position: .back) else {
                throw DualLensError(description: "no back \(lens.rawValue) camera")
            }
            let input = try AVCaptureDeviceInput(device: device)
            guard session.canAddInput(input) else { throw DualLensError(description: "cannot add the \(lens.rawValue) camera") }
            session.addInputWithNoConnections(input)
            guard let port = input.ports(for: .video, sourceDeviceType: device.deviceType, sourceDevicePosition: device.position).first else {
                throw DualLensError(description: "the \(lens.rawValue) camera has no video port")
            }

            guard session.canAddOutput(output) else { throw DualLensError(description: "cannot add the \(lens.rawValue) video output") }
            session.addOutputWithNoConnections(output)
            output.setSampleBufferDelegate(self, queue: outputQueue)

            let connection = AVCaptureConnection(inputPorts: [port], output: output)
            guard session.canAddConnection(connection) else { throw DualLensError(description: "cannot connect the \(lens.rawValue) camera") }
            session.addConnection(connection)
            // Stabilisation crops and warps each frame differently, which breaks the fixed-camera
            // model that structure-from-motion assumes. Off is the default; say so anyway.
            if connection.isVideoStabilizationSupported { connection.preferredVideoStabilizationMode = .off }
            // 0° = the sensor's native landscape orientation, the same as ARKit's capturedImage.
            if connection.isVideoRotationAngleSupported(0) { connection.videoRotationAngle = 0 }

            // The on-screen preview. The UI is portrait, so the preview is turned 90°.
            let previewConnection = AVCaptureConnection(inputPort: port, videoPreviewLayer: previewLayer)
            if session.canAddConnection(previewConnection) {
                session.addConnection(previewConnection)
                if previewConnection.isVideoRotationAngleSupported(90) { previewConnection.videoRotationAngle = 90 }
            }
            devices[lens] = device
            inputs[lens] = input
        }
    }

    /// Formats usable for this mode on one camera, largest first, one per image size:
    /// multi-cam capable (§2.3), able to run at 30 fps, and ordinary 8-bit 4:2:0 (no 10-bit HDR).
    private static func formatLadder(for device: AVCaptureDevice) -> [AVCaptureDevice.Format] {
        let eightBit: Set<OSType> = [kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange, kCVPixelFormatType_420YpCbCr8BiPlanarFullRange]
        let usable = device.formats.enumerated().filter { _, format in
            format.isMultiCamSupported
                && eightBit.contains(CMFormatDescriptionGetMediaSubType(format.formatDescription))
                && format.videoSupportedFrameRateRanges.contains { $0.minFrameRate <= Double(frameRate) && $0.maxFrameRate >= Double(frameRate) }
        }
        func pixels(_ f: AVCaptureDevice.Format) -> Int { Int(dimensions(f).width) * Int(dimensions(f).height) }
        func distanceFromFourByThree(_ f: AVCaptureDevice.Format) -> Double {
            abs(Double(dimensions(f).width) / Double(dimensions(f).height) - 4.0 / 3.0)
        }
        // Largest first; at equal pixel count prefer 4:3; then the device's own order, so the choice is repeatable.
        let sorted = usable.sorted { a, b in
            if pixels(a.element) != pixels(b.element) { return pixels(a.element) > pixels(b.element) }
            if distanceFromFourByThree(a.element) != distanceFromFourByThree(b.element) {
                return distanceFromFourByThree(a.element) < distanceFromFourByThree(b.element)
            }
            return a.offset < b.offset
        }
        var ladder: [AVCaptureDevice.Format] = []
        for (_, format) in sorted where !ladder.contains(where: { sizeLabel($0) == sizeLabel(format) }) {
            ladder.append(format)
        }
        return ladder
    }

    /// Sets the largest formats the hardware can run together (§2.3): start at the top of both
    /// ladders, and while either cost is above 1.0 step both cameras down one size.
    private func chooseFormats() throws {
        guard let wide = devices[.wide], let ultrawide = devices[.ultrawide] else {
            throw DualLensError(description: "the cameras are not set up")
        }
        let ladders: [Lens: [AVCaptureDevice.Format]] = [.wide: Self.formatLadder(for: wide), .ultrawide: Self.formatLadder(for: ultrawide)]
        guard let wideLadder = ladders[.wide], let ultrawideLadder = ladders[.ultrawide], !wideLadder.isEmpty, !ultrawideLadder.isEmpty else {
            throw DualLensError(description: "a camera has no multi-cam format at 30 fps")
        }
        status.multicamFormats = MultiCamFormats(wide: Self.allMultiCamFormats(of: wide), ultrawide: Self.allMultiCamFormats(of: ultrawide))

        for step in 0..<max(wideLadder.count, ultrawideLadder.count) {
            let chosen: [(Lens, AVCaptureDevice, AVCaptureDevice.Format)] = [
                (.wide, wide, wideLadder[min(step, wideLadder.count - 1)]),
                (.ultrawide, ultrawide, ultrawideLadder[min(step, ultrawideLadder.count - 1)]),
            ]
            session.beginConfiguration()
            do {
                for (lens, device, format) in chosen {
                    try Self.apply(format, to: device)
                    // The hardware cost is charged for the format's MAXIMUM frame rate (often 60 fps)
                    // unless the input promises never to exceed a lower one. We only ever run at 30,
                    // and saying so lets larger formats fit in the budget.
                    inputs[lens]?.videoMinFrameDurationOverride = CMTime(value: 1, timescale: Self.frameRate)
                }
            } catch {
                session.commitConfiguration()
                throw error
            }
            session.commitConfiguration()   // the costs are only up to date after a commit

            status.hardwareCost = Double(session.hardwareCost)
            status.systemPressureCost = Double(session.systemPressureCost)
            let summary = chosen.map { "\($0.0.rawValue) \(Self.sizeLabel($0.2))" }.joined(separator: ", ")
            let costs = String(format: "hardware cost %.2f, system pressure cost %.2f", status.hardwareCost, status.systemPressureCost)
            guard status.hardwareCost <= 1.0 && status.systemPressureCost <= 1.0 else {
                log("multicam_format", "rejected \(summary): \(costs)")
                continue
            }
            log("multicam_format", "chose \(summary): \(costs)")
            status.streams = chosen.map { lens, _, format in
                let size = Self.dimensions(format)
                return VideoStreamInfo(lens: lens, file: SessionLayout.videoFile(lens), width: Int(size.width), height: Int(size.height),
                                       fps: Int(Self.frameRate), codec: "hevc",
                                       // §2.3: 50 Mb/s for 4K-wide frames, 25 Mb/s below that.
                                       bitrateBps: size.width >= 3840 ? 50_000_000 : 25_000_000)
            }
            return
        }
        throw DualLensError(description: "no pair of formats fits the hardware budget")
    }

    private static func apply(_ format: AVCaptureDevice.Format, to device: AVCaptureDevice) throws {
        try device.lockForConfiguration()
        defer { device.unlockForConfiguration() }
        device.activeFormat = format
        // Min = max = 1/30 s pins the frame rate at exactly 30 fps.
        let frameDuration = CMTime(value: 1, timescale: frameRate)
        device.activeVideoMinFrameDuration = frameDuration
        device.activeVideoMaxFrameDuration = frameDuration
        if format.supportedColorSpaces.contains(.sRGB) { device.activeColorSpace = .sRGB }
        if format.isVideoHDRSupported {
            device.automaticallyAdjustsVideoHDREnabled = false
            device.isVideoHDREnabled = false
        }
        // Geometric distortion correction is left at its default and recorded with the lock.
    }

    private static func dimensions(_ format: AVCaptureDevice.Format) -> CMVideoDimensions {
        CMVideoFormatDescriptionGetDimensions(format.formatDescription)
    }

    private static func sizeLabel(_ format: AVCaptureDevice.Format) -> String {
        "\(dimensions(format).width)x\(dimensions(format).height)"
    }

    /// Everything the camera offers for multi-cam use, as "WIDTHxHEIGHT@MAXFPS", largest first.
    /// Written to session.json so the open question "what is the largest multi-cam format?" can
    /// be answered from any dual-lens recording.
    private static func allMultiCamFormats(of device: AVCaptureDevice) -> [String] {
        var labels: [String] = []
        let formats = device.formats.filter(\.isMultiCamSupported).sorted {
            Int(dimensions($0).width) * Int(dimensions($0).height) > Int(dimensions($1).width) * Int(dimensions($1).height)
        }
        for format in formats {
            let maxFPS = format.videoSupportedFrameRateRanges.map(\.maxFrameRate).max() ?? 0
            let label = "\(sizeLabel(format))@\(Int(maxFPS.rounded()))"
            if !labels.contains(label) { labels.append(label) }
        }
        return labels
    }

    // MARK: - Interruptions and errors

    private func observeSession() {
        let center = NotificationCenter.default
        observers.append(center.addObserver(forName: AVCaptureSession.wasInterruptedNotification, object: session, queue: nil) { [weak self] note in
            let reason = (note.userInfo?[AVCaptureSessionInterruptionReasonKey] as? NSNumber)?.intValue
            self?.closeRecording()
            self?.markNotReady()
            self?.log("interruption_began", "capture session interrupted (AVCaptureSession.InterruptionReason \(reason.map(String.init) ?? "unknown"))")
            self?.send(.interrupted)
        })
        observers.append(center.addObserver(forName: AVCaptureSession.interruptionEndedNotification, object: session, queue: nil) { [weak self] _ in
            guard let self else { return }
            sessionQueue.async { self.interruptionEnded() }
        })
        observers.append(center.addObserver(forName: AVCaptureSession.runtimeErrorNotification, object: session, queue: nil) { [weak self] note in
            let message = (note.userInfo?[AVCaptureSessionErrorKey] as? NSError)?.localizedDescription ?? "unknown error"
            self?.closeRecording()
            self?.markNotReady()   // ready again only after Restart (startAuthorized)
            self?.log("error", "capture session runtime error: \(message)")
            self?.send(.failed("The cameras stopped: \(message). Switch mode and back to restart them."))
        })
    }

    private func closeRecording() {
        outputQueue.async { self.recording?.acceptsFrames = false }
    }

    /// The cameras are not delivering frames: say so, so the Record button turns off. Without this,
    /// `requestStatus` would keep reporting the session as ready.
    private func markNotReady() {
        sessionQueue.async {
            self.status.isReady = false
            self.send(.status(self.status))
        }
    }

    /// The session resumes by itself. Whether the manual settings survive an interruption is not
    /// documented, so the lock is put back and the fact is logged.
    private func interruptionEnded() {
        log("interruption_ended", "capture session resumed")
        status.isReady = session.isRunning   // ready again only if the cameras really are running
        send(.status(status))
        guard let locks = lockToKeep else { return }
        do {
            for lens in Lens.allCases {
                if let device = devices[lens], let values = locks[lens] {
                    try CameraLock.apply(values, to: device, frameDurationS: Self.frameDurationS)
                }
            }
            log("lock_reapplied", "after interruption")
        } catch {
            lockToKeep = nil
            log("error", "could not re-apply the camera lock: \(Self.lockError(error))")
        }
    }

    // MARK: - Recording (output queue)

    private static func makeRecording(writer: SessionWriter, streams: [VideoStreamInfo]) throws -> Recording {
        guard streams.count == Lens.allCases.count else { throw DualLensError(description: "the cameras are not ready") }
        var recording = Recording(writer: writer)
        for stream in streams {
            let assetWriter = try AVAssetWriter(outputURL: writer.folder.appendingPathComponent(stream.file), fileType: .mov)
            // Write the movie in 10-second fragments, so a crash leaves a playable file instead of
            // one whose index was never written.
            assetWriter.movieFragmentInterval = CMTime(seconds: 10, preferredTimescale: 600)
            let settings: [String: Any] = [
                AVVideoCodecKey: AVVideoCodecType.hevc,
                AVVideoWidthKey: stream.width,
                AVVideoHeightKey: stream.height,
                AVVideoCompressionPropertiesKey: [
                    AVVideoAverageBitRateKey: stream.bitrateBps,
                    AVVideoExpectedSourceFrameRateKey: stream.fps,
                    AVVideoMaxKeyFrameIntervalKey: stream.fps,   // a keyframe every second
                ],
            ]
            guard assetWriter.canApply(outputSettings: settings, forMediaType: .video) else {
                throw DualLensError(description: "HEVC \(stream.width)x\(stream.height) is not supported by the encoder")
            }
            let input = AVAssetWriterInput(mediaType: .video, outputSettings: settings)
            input.expectsMediaDataInRealTime = true
            // No transform: frames are stored in the sensor's native landscape orientation, with no
            // rotation flag for a player (or ffmpeg) to apply.
            guard assetWriter.canAdd(input) else { throw DualLensError(description: "cannot add the video input for \(stream.file)") }
            assetWriter.add(input)
            guard assetWriter.startWriting() else {
                throw DualLensError(description: "\(stream.file): \(assetWriter.error?.localizedDescription ?? "could not start writing")")
            }
            recording.assetWriters[stream.lens] = assetWriter
            recording.inputs[stream.lens] = input
            recording.expectedSize[stream.lens] = CMVideoDimensions(width: Int32(stream.width), height: Int32(stream.height))
        }
        return recording
    }

    /// Called on `outputQueue` for every frame of either camera.
    func captureOutput(_ output: AVCaptureOutput, didOutput sampleBuffer: CMSampleBuffer, from connection: AVCaptureConnection) {
        guard var recording, recording.acceptsFrames, let lens = lens(of: output),
              let assetWriter = recording.assetWriters[lens], let input = recording.inputs[lens] else { return }
        defer { self.recording = recording }
        recording.counts.framesSeen += 1

        // Presentation time on the capture session's synchronization clock: the two cameras share
        // it, so the two frame CSVs can be compared directly.
        let pts = CMSampleBufferGetPresentationTimeStamp(sampleBuffer)
        let index = recording.frameIndex[lens] ?? 0

        if recording.sessionStart == nil {
            // Both movies start their timeline at the first frame seen on EITHER camera, so the two
            // files share t = 0 (§2.3).
            recording.sessionStart = pts
            for other in recording.assetWriters.values {
                other.startSession(atSourceTime: pts)
            }
        }
        if index == 0, let expected = recording.expectedSize[lens], let format = CMSampleBufferGetFormatDescription(sampleBuffer) {
            let actual = CMVideoFormatDescriptionGetDimensions(format)
            if actual.width != expected.width || actual.height != expected.height {
                log("error", "\(lens.rawValue) camera delivers \(actual.width)x\(actual.height), not the \(expected.width)x\(expected.height) the movie was set up for; frames will be scaled")
            }
        }
        // The other camera's frame can be a few milliseconds older than the timeline's start. A movie cannot hold it.
        if let start = recording.sessionStart, pts < start { return }

        if input.isReadyForMoreMediaData && input.append(sampleBuffer) {
            recording.writer.appendVideoFrameTime(lens: lens, frameIndex: index, ptsSeconds: pts.seconds)
            recording.frameIndex[lens] = index + 1
            recording.counts.framesKept += 1
        } else {
            // The encoder is behind (not ready) or has failed. Either way this frame is lost.
            recording.counts.droppedQueue += 1
            if assetWriter.status == .failed && !recording.hasReportedFailure {
                recording.hasReportedFailure = true
                recording.acceptsFrames = false
                send(.failed("Writing \(SessionLayout.videoFile(lens)) failed: \(assetWriter.error?.localizedDescription ?? "unknown error")"))
            }
        }
    }

    /// Called on `outputQueue` when the capture output itself discards a frame (we took too long).
    func captureOutput(_ output: AVCaptureOutput, didDrop sampleBuffer: CMSampleBuffer, from connection: AVCaptureConnection) {
        guard recording?.acceptsFrames == true else { return }
        recording?.counts.framesSeen += 1
        recording?.counts.droppedQueue += 1
    }

    private func lens(of output: AVCaptureOutput) -> Lens? {
        Lens.allCases.first { outputs[$0] === output }
    }

    /// CoreMotion device motion at 100 Hz into motion.csv. Recorded for later use; the pipeline
    /// does not read it yet.
    private func startMotion(into writer: SessionWriter) {
        guard motionManager.isDeviceMotionAvailable else {
            log("error", "device motion is not available; motion.csv will be empty")
            return
        }
        motionManager.deviceMotionUpdateInterval = 1.0 / 100
        // xArbitraryZVertical: Z is up (against gravity); the horizontal axes point wherever they
        // did when updates started. No compass is involved.
        motionManager.startDeviceMotionUpdates(using: .xArbitraryZVertical, to: motionQueue) { motion, _ in
            guard let motion else { return }
            let q = motion.attitude.quaternion, w = motion.rotationRate
            let g = motion.gravity, a = motion.userAcceleration
            writer.appendMotion(MotionSample(
                t: motion.timestamp,
                attitude: [q.x, q.y, q.z, q.w],
                rotationRate: [w.x, w.y, w.z],
                // CoreMotion splits what the accelerometer feels into gravity and the rest; add them back.
                acceleration: [g.x + a.x, g.y + a.y, g.z + a.z]))
        }
    }

    // MARK: - Small helpers

    private static func lockError(_ error: Error) -> CameraLockError {
        (error as? CameraLockError) ?? CameraLockError(description: error.localizedDescription)
    }

    private func send(_ message: DualLensMessage) {
        DispatchQueue.main.async { [post] in post(message) }
    }

    /// Events are stamped with the host clock (`systemUptime`: seconds since boot, not counting sleep).
    private func log(_ event: String, _ detail: String) {
        send(.log(EventRecord(t: ProcessInfo.processInfo.systemUptime, event: event, detail: detail)))
    }
}
