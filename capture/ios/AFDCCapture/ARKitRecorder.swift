// ARKitRecorder.swift
//
// ARKit mode (agents/capture-tooling.md §2.2): runs the ARSession, picks the video format, and for
// every frame decides whether to keep it and hands kept frames to the SessionWriter.
//
// Threads. ARKit calls the delegate methods on `queue` (a serial queue we give it). All of this
// class's mutable state lives on that queue: the public methods are called from the main thread
// and immediately hop onto `queue`. Results travel back as `ARKitMessage` values posted to the
// main thread. Image encoding and file writes happen on a third queue, inside SessionWriter.
//
//     main thread  --start/beginClip/lock-->  queue (ARKit delegate)  --enqueueFrame-->  writer queue
//     main thread  <-------ARKitMessage-----  queue
//
// The path of one frame is `session(_:didUpdate:)` -> `handle(_:in:)` -> `keep(...)`.

import ARKit
import CaptureCore

/// A snapshot of the recorder, posted about ten times a second while the session runs.
struct ARKitStatus: Sendable {
    var isReady = false                  // the video format is confirmed and frames are flowing
    var worldID = ""                     // changes whenever ARKit's world origin may have changed
    var videoFormat: VideoFormatInfo?    // the size of the images actually delivered
    var depthSemantic = "none"           // "sceneDepth" | "none"
    var t = 0.0                          // ARFrame.timestamp of the latest frame (host clock, seconds)
    var position = SIMD3<Double>(0, 0, 0)   // camera centre in the ARKit world, metres
    var yawDeg = 0.0
    var tracking = "not_available"       // "normal" | "limited:<reason>" | "not_available"
    var speedMS = 0.0
    var angularDegS = 0.0
    var camera: CameraReadout?           // nil if ARKit does not expose its capture device
    var exifExposureS: Double?
    var exifISO: Double?
    var isRecording = false
    var counts = Counts()
    var newKeptPositions: [SIMD3<Double>] = []   // frames kept since the previous status, for the trail map
}

enum ARKitMessage: Sendable {
    case status(ARKitStatus)
    case log(EventRecord)       // something for events.jsonl
    case interrupted            // ARKit lost the camera (app in background, phone call): stop recording
    case failed(String)         // the session cannot run; show this to the user
}

// `@unchecked Sendable`: see "Threads" above. Every `var` below is read and written only on
// `queue`; `session` and `queue` are constants; `post` is a constant closure that is itself
// Sendable. `dispatchPrecondition` in the frame path checks the rule at run time.
final class ARKitRecorder: NSObject, ARSessionDelegate, @unchecked Sendable {

    /// The preview view attaches to this session (see CameraPreviews.swift).
    let session = ARSession()

    private let queue = DispatchQueue(label: "afdc.arkit-delegate", qos: .userInteractive, autoreleaseFrequency: .workItem)
    private let post: @MainActor @Sendable (ARKitMessage) -> Void

    // MARK: State (delegate queue only)

    /// Video formats to try, best first. `formatIndex` is the one in use.
    private var formats: [ARConfiguration.VideoFormat] = []
    private var formatIndex = 0
    private var wantsDepth = false
    private var framesSinceRun = 0
    private var captureDevice: AVCaptureDevice?   // ARKit's camera, for locking and per-frame readout
    private var status = ARKitStatus()
    private var motion = MotionEstimator()
    private var lastTrailT = -Double.infinity
    private var lockToKeep: CameraLockValues?     // re-applied whenever the session restarts
    private var clip: Clip?

    /// The recording in progress.
    private struct Clip {
        let writer: SessionWriter
        let gating = GatingParameters()
        var acceptsFrames = true   // false from the moment the session is interrupted or fails
        var lastKept: (t: Double, pose: Pose)?
        var counts = Counts()
        /// True from a frame the writer queue turned away until the next frame is accepted.
        var isStalled = false
    }

    /// LiDAR depth does not arrive with the very first frames. Wait this many frames (3 s) before
    /// concluding that the current video format does not deliver depth.
    private static let depthGraceFrames = 90
    private static let jpegQuality = 0.9

    init(post: @escaping @MainActor @Sendable (ARKitMessage) -> Void) {
        self.post = post
        super.init()
        session.delegate = self
        session.delegateQueue = queue
    }

    // MARK: - Called from the main thread

    /// Starts (or restarts) world tracking with a new world. Any lock is forgotten: the mode
    /// starts in auto, as §2.4 step 1 describes.
    func start() {
        queue.async {
            guard ARWorldTrackingConfiguration.isSupported else {
                self.send(.failed("This device does not support ARKit world tracking."))
                return
            }
            self.formats = Self.candidateFormats()
            guard !self.formats.isEmpty else {
                self.send(.failed("ARKit reports no video formats for the back camera."))
                return
            }
            self.formatIndex = 0
            self.wantsDepth = ARWorldTrackingConfiguration.supportsFrameSemantics(.sceneDepth)
            self.lockToKeep = nil
            self.run(reason: "start")
        }
    }

    /// Resets tracking and starts a new world, keeping the format and the lock.
    /// For "tracking is lost and will not come back".
    func resetWorld() {
        queue.async {
            guard !self.formats.isEmpty, self.clip == nil else { return }
            self.run(reason: "reset by user")
        }
    }

    /// Pauses the session, then calls `completion` on the main thread. The dual-lens cameras must
    /// not be started before this has finished: only one of the two can own the cameras.
    func pause(then completion: @escaping @MainActor @Sendable () -> Void) {
        queue.async {
            self.session.pause()
            self.clip = nil
            self.captureDevice = nil
            self.lockToKeep = nil
            self.status = ARKitStatus()
            DispatchQueue.main.async { completion() }
        }
    }

    /// From now on, kept frames and trail samples go to `writer`.
    func beginClip(writer: SessionWriter) {
        queue.async {
            self.clip = Clip(writer: writer)
            self.status.isRecording = true
            self.status.counts = Counts()
        }
    }

    /// Stops feeding the writer and reports the final counts on the main thread. Because this runs
    /// on the delegate queue, no frame can be enqueued after `completion` has been scheduled.
    func endClip(completion: @escaping @MainActor @Sendable (Counts) -> Void) {
        queue.async {
            let counts = self.clip?.counts ?? Counts()
            self.clip = nil
            self.status.isRecording = false
            DispatchQueue.main.async { completion(counts) }
        }
    }

    /// The Lock button (§2.4). `reusing` is nil for a normal lock, which reads the current
    /// auto-exposure; the 1/60 s fallback passes the reading from the first attempt, because by
    /// then the camera is no longer in auto mode.
    func lock(targetShutterS: Double, reusing earlier: AutoExposureReading?,
              completion: @escaping @MainActor @Sendable (Result<LockOutcome, CameraLockError>) -> Void) {
        queue.async {
            let result: Result<LockOutcome, CameraLockError>
            do {
                let device = try self.requireDevice()
                let auto = earlier ?? CameraLock.autoExposure(of: device)
                let locked = try CameraLock.lock(device, matching: auto, targetShutterS: targetShutterS,
                                                 frameDurationS: self.frameDurationS)
                self.lockToKeep = locked.values
                result = .success(LockOutcome(values: locked.values, auto: auto, isoClampedAtMax: locked.isoClampedAtMax))
            } catch {
                result = .failure(Self.lockError(error))
            }
            DispatchQueue.main.async { completion(result) }
        }
    }

    /// The "Reuse last lock" button: applies stored values as they are.
    func applyLock(_ values: CameraLockValues,
                   completion: @escaping @MainActor @Sendable (Result<CameraLockValues, CameraLockError>) -> Void) {
        queue.async {
            let result: Result<CameraLockValues, CameraLockError>
            do {
                let applied = try CameraLock.apply(values, to: self.requireDevice(), frameDurationS: self.frameDurationS)
                self.lockToKeep = applied
                result = .success(applied)
            } catch {
                result = .failure(Self.lockError(error))
            }
            DispatchQueue.main.async { completion(result) }
        }
    }

    /// Back to auto exposure, white balance and focus.
    func unlock() {
        queue.async {
            self.lockToKeep = nil
            do {
                try CameraLock.release(self.requireDevice())
            } catch {
                self.log("error", "could not release the camera lock: \(Self.lockError(error))")
            }
        }
    }

    // MARK: - Starting the session (delegate queue)

    /// The formats worth trying, best first: ARKit's 4K recommendation, then every other back
    /// wide-camera format from largest to smallest (at equal size, the one closest to 30 fps).
    private static func candidateFormats() -> [ARConfiguration.VideoFormat] {
        func pixels(_ f: ARConfiguration.VideoFormat) -> Double { f.imageResolution.width * f.imageResolution.height }
        var all = ARWorldTrackingConfiguration.supportedVideoFormats
        let backWide = all.filter { $0.captureDeviceType == .builtInWideAngleCamera && $0.captureDevicePosition == .back }
        if !backWide.isEmpty { all = backWide }
        all.sort { a, b in
            pixels(a) != pixels(b) ? pixels(a) > pixels(b) : abs(a.framesPerSecond - 30) < abs(b.framesPerSecond - 30)
        }
        var result: [ARConfiguration.VideoFormat] = []
        if let fourK = ARWorldTrackingConfiguration.recommendedVideoFormatFor4KResolution {
            result.append(fourK)
        }
        for format in all where !result.contains(format) {
            result.append(format)
        }
        return result
    }

    /// (Re)starts the session with `formats[formatIndex]`. Tracking is always reset, so the world
    /// origin moves and a new `world_id` is issued (§2.2 "Clips and frames").
    private func run(reason: String) {
        let format = formats[formatIndex]
        let configuration = ARWorldTrackingConfiguration()
        configuration.worldAlignment = .gravity        // +Y up; see PoseMath.swift
        configuration.videoFormat = format
        configuration.frameSemantics = wantsDepth ? [.sceneDepth] : []   // per-frame depth, not the smoothed kind
        configuration.videoHDRAllowed = false
        configuration.isAutoFocusEnabled = true        // focus is then locked through the capture device
        // Everything we do not use is off: it would only cost CPU, GPU and heat.
        configuration.planeDetection = []
        configuration.environmentTexturing = .none
        configuration.isLightEstimationEnabled = false

        framesSinceRun = 0
        captureDevice = nil
        motion.reset()
        lastTrailT = -Double.infinity
        clip?.acceptsFrames = false   // a recording never continues across a world change
        let wasRecording = status.isRecording
        status = ARKitStatus()
        status.isRecording = wasRecording
        status.worldID = UUID().uuidString

        session.run(configuration, options: [.resetTracking, .removeExistingAnchors])
        let size = format.imageResolution
        log("world_reset", "\(reason): world \(status.worldID), requesting \(Int(size.width))x\(Int(size.height))@\(format.framesPerSecond)"
            + (wantsDepth ? " with sceneDepth" : " without depth"))
        send(.status(status))
    }

    /// Runs on the first frames after `run`. Returns true once the format is confirmed.
    ///
    /// §2.2 leaves open whether 4K video and LiDAR depth work together. So: if depth was asked for
    /// and has not appeared after the grace period, move to the next smaller format and start
    /// again; if no format delivers depth, go back to the largest one without depth.
    private func confirmFormat(_ frame: ARFrame) -> Bool {
        if wantsDepth && frame.sceneDepth == nil {
            guard framesSinceRun >= Self.depthGraceFrames else { return false }
            if formatIndex + 1 < formats.count {
                formatIndex += 1
                run(reason: "no depth from the previous format")
            } else {
                formatIndex = 0
                wantsDepth = false
                run(reason: "no format delivers depth")
            }
            return false
        }

        let image = frame.capturedImage
        let width = CVPixelBufferGetWidth(image), height = CVPixelBufferGetHeight(image)
        status.videoFormat = VideoFormatInfo(width: width, height: height, fps: formats[formatIndex].framesPerSecond)
        status.depthSemantic = wantsDepth ? "sceneDepth" : "none"
        status.isReady = true
        captureDevice = ARWorldTrackingConfiguration.configurableCaptureDeviceForPrimaryCamera

        var description = "\(width)x\(height)@\(formats[formatIndex].framesPerSecond), pixel format \(Self.fourCC(CVPixelBufferGetPixelFormatType(image)))"
        if let depth = frame.sceneDepth?.depthMap {
            // "fdep" (Float32 metres) is the format ImageEncoding.depth understands; anything else is saved without depth.
            description += ", depth \(CVPixelBufferGetWidth(depth))x\(CVPixelBufferGetHeight(depth)) \(Self.fourCC(CVPixelBufferGetPixelFormatType(depth)))"
        } else {
            description += ", no depth"
        }
        if captureDevice == nil { description += ", capture device NOT configurable (lock unavailable)" }
        log("video_format", description)

        // The session was restarted, which may have put the camera back into auto mode (the spec
        // marks this as unverified). Put the lock back and say so.
        if let lock = lockToKeep {
            do {
                lockToKeep = try CameraLock.apply(lock, to: requireDevice(), frameDurationS: frameDurationS)
                log("lock_reapplied", "after session restart")
            } catch {
                lockToKeep = nil
                log("error", "could not re-apply the camera lock: \(Self.lockError(error))")
            }
        } else if let device = captureDevice, CameraLock.readout(of: device).isLocked {
            // No lock is wanted, but the camera is still locked (by dual-lens mode, which shares
            // this camera). Release it, so the readout and session.json agree with the camera.
            do {
                try CameraLock.release(device)
                log("lock_released", "a lock left from the other mode")
            } catch {
                log("error", "could not release a lock left from the other mode: \(Self.lockError(error))")
            }
        }
        return true
    }

    // MARK: - ARSessionDelegate (delegate queue)

    func session(_ session: ARSession, didUpdate frame: ARFrame) {
        dispatchPrecondition(condition: .onQueue(queue))
        framesSinceRun += 1
        guard status.isReady || confirmFormat(frame) else { return }
        handle(frame)
    }

    func sessionWasInterrupted(_ session: ARSession) {
        clip?.acceptsFrames = false
        log("interruption_began", "ARKit session interrupted")
        send(.interrupted)
    }

    func sessionInterruptionEnded(_ session: ARSession) {
        log("interruption_ended", "ARKit session resumed")
        // The phone may have moved while ARKit could not see, so the old world is not trusted.
        // `run` resets tracking, issues a new world_id, and re-applies the lock on the first frame.
        guard !formats.isEmpty else { return }
        run(reason: "interruption ended")
    }

    func session(_ session: ARSession, didFailWithError error: Error) {
        clip?.acceptsFrames = false
        log("error", "ARKit session failed: \(error.localizedDescription)")
        let code = (error as? ARError)?.code
        if code == .cameraUnauthorized {
            status.isReady = false
            send(.failed("Camera access is off for this app. Turn it on in Settings > Privacy & Security > Camera."))
        } else if !status.isReady, code == .unsupportedConfiguration, formatIndex + 1 < formats.count {
            // The format was refused before a single frame arrived (for example 4K together with
            // depth, which §2.2 could not verify). Treat it like "no depth": try the next one.
            formatIndex += 1
            run(reason: "the previous format was rejected")
        } else {
            status.isReady = false
            send(.failed("ARKit stopped: \(error.localizedDescription)"))
        }
    }

    // MARK: - One frame

    private func handle(_ frame: ARFrame) {
        let t = frame.timestamp
        // camera -> world, exactly as ARKit gives it (PoseMath.swift explains the axes).
        let pose = PoseMath.pose(frame.camera.transform)
        let tracking = Self.trackingLabel(frame.camera.trackingState)
        let speed = motion.add(t: t, pose: pose)
        let camera = captureDevice.map(CameraLock.readout)
        let exif = Self.exposureFromEXIF(frame)
        let centre = PoseMath.centre(pose)

        // Trail and UI at 10 Hz: every third frame at 30 fps (0.099 rather than 0.1 so that timestamp
        // jitter does not turn "every third" into "every fourth").
        let isTrailTick = t - lastTrailT >= 0.099
        if isTrailTick { lastTrailT = t }

        if var clip, clip.acceptsFrames {
            clip.counts.framesSeen += 1
            if isTrailTick {
                clip.writer.appendTrail(TrailSample(t: t, x: centre.x, y: centre.y, z: centre.z,
                                                    yawDeg: PoseMath.yawDegrees(pose), tracking: tracking))
            }
            let input = GateInput(trackingIsNormal: tracking == "normal", t: t, pose: pose,
                                  speedMS: speed.linear, angularDegS: speed.angular, lastKept: clip.lastKept)
            switch FrameGate.decide(input, clip.gating) {
            case .keep:
                if keep(frame, t: t, pose: pose, tracking: tracking, speed: speed, camera: camera, exif: exif, into: clip.writer) {
                    clip.lastKept = (t, pose)
                    clip.counts.framesKept += 1
                    clip.isStalled = false
                    status.newKeptPositions.append(centre)
                } else if !clip.isStalled {
                    // `dropped_queue` counts stalls, not frames: `lastKept` is unchanged, so the gate
                    // asks again on every following frame until the queue has room.
                    clip.counts.droppedQueue += 1
                    clip.isStalled = true
                }
            case .skip(.tracking):
                clip.counts.skippedTracking += 1
            case .skip(.tooFast):
                clip.counts.skippedMotion += 1
            case .skip(.tooSoon), .skip(.notMovedEnough):
                break   // an ordinary redundant frame
            }
            status.counts = clip.counts
            self.clip = clip
        }

        guard isTrailTick else { return }
        status.t = t
        status.position = centre
        status.yawDeg = PoseMath.yawDegrees(pose)
        status.tracking = tracking
        status.speedMS = speed.linear
        status.angularDegS = speed.angular
        status.camera = camera
        status.exifExposureS = exif.exposureS
        status.exifISO = exif.iso
        send(.status(status))
        status.newKeptPositions.removeAll()
    }

    /// Copies what the frame holds and queues the encoding. Returns false if the frame was dropped
    /// (writer queue full, or the image could not be copied).
    ///
    /// Nothing in the queued closure refers to the ARFrame: ARKit recycles frames, and holding on
    /// to them makes it drop new ones.
    private func keep(_ frame: ARFrame, t: Double, pose: Pose, tracking: String,
                      speed: (linear: Double, angular: Double), camera: CameraReadout?,
                      exif: (exposureS: Double?, iso: Double?), into writer: SessionWriter) -> Bool {
        guard writer.hasRoomForFrame, let image = ImageEncoding.copy(frame.capturedImage) else { return false }
        let depth = frame.sceneDepth.flatMap { ImageEncoding.depth(from: $0.depthMap) }
        let confidence = frame.sceneDepth?.confidenceMap.flatMap { ImageEncoding.confidence(from: $0) }
        // The intrinsics belong to `capturedImage` as delivered (unrotated), so they belong to the JPEG.
        let K = Intrinsics(arkitMatrix: frame.camera.intrinsics)
        let width = CVPixelBufferGetWidth(frame.capturedImage), height = CVPixelBufferGetHeight(frame.capturedImage)

        // From here on: the writer queue.
        return writer.enqueueFrame { index in
            guard let jpeg = ImageEncoding.jpeg(from: image.buffer, quality: Self.jpegQuality) else { return nil }
            let depthPNG = depth.flatMap(ImageEncoding.depthPNG)
            let confidencePNG = confidence.flatMap(ImageEncoding.confidencePNG)
            let record = FrameRecord(
                index: index, hasDepth: depthPNG != nil, hasConfidence: confidencePNG != nil,
                t: t, w: width, h: height, K: K.array, T_world_cam: PoseMath.rowMajor(pose), tracking: tracking,
                exposureS: camera?.exposureS ?? 0, iso: camera?.iso ?? 0,
                lensPosition: camera?.lensPosition ?? 0, wbGains: camera?.wbGains ?? [],
                exifExposureS: exif.exposureS, exifISO: exif.iso,
                speedMS: speed.linear, angularDegS: speed.angular,
                sharpness: ImageEncoding.sharpness(of: image.buffer) ?? 0)
            return EncodedFrame(record: record, jpeg: jpeg, depthPNG: depthPNG, confidencePNG: confidencePNG)
        }
    }

    // MARK: - Small helpers

    private var frameDurationS: Double {
        formats.isEmpty ? 1.0 / 30 : 1.0 / Double(max(formats[formatIndex].framesPerSecond, 1))
    }

    private func requireDevice() throws -> AVCaptureDevice {
        guard let captureDevice else {
            throw CameraLockError(description: "ARKit is not running yet, or does not expose its camera for configuration")
        }
        return captureDevice
    }

    private static func lockError(_ error: Error) -> CameraLockError {
        (error as? CameraLockError) ?? CameraLockError(description: error.localizedDescription)
    }

    private func send(_ message: ARKitMessage) {
        DispatchQueue.main.async { [post] in post(message) }
    }

    /// Events are stamped with the host clock, the same clock as `ARFrame.timestamp`
    /// (`systemUptime` is seconds since boot, not counting sleep).
    private func log(_ event: String, _ detail: String) {
        send(.log(EventRecord(t: ProcessInfo.processInfo.systemUptime, event: event, detail: detail)))
    }

    private static func trackingLabel(_ state: ARCamera.TrackingState) -> String {
        switch state {
        case .normal: return "normal"
        case .notAvailable: return "not_available"
        case .limited(let reason):
            switch reason {
            case .initializing: return "limited:initializing"
            case .excessiveMotion: return "limited:excessive_motion"
            case .insufficientFeatures: return "limited:insufficient_features"
            case .relocalizing: return "limited:relocalizing"
            @unknown default: return "limited:unknown"
            }
        }
    }

    /// Shutter time and ISO from the frame's own EXIF metadata: what the sensor did for this
    /// image, as opposed to what the capture device says it is set to. The two are compared to
    /// detect drift. The keys are looked up at the top level and, in case ARKit nests them the
    /// way image files do, inside an "{Exif}" dictionary.
    private static func exposureFromEXIF(_ frame: ARFrame) -> (exposureS: Double?, iso: Double?) {
        let top = frame.exifData
        let exif = (top[kCGImagePropertyExifDictionary as String] as? [String: Any]) ?? top
        let exposure = (exif[kCGImagePropertyExifExposureTime as String] as? NSNumber)?.doubleValue
        let isoValue = exif[kCGImagePropertyExifISOSpeedRatings as String]
        let iso = ((isoValue as? [NSNumber])?.first ?? (isoValue as? NSNumber))?.doubleValue
        return (exposure, iso)
    }

    /// A pixel format code such as 875704422 as its four characters, "420f".
    private static func fourCC(_ code: OSType) -> String {
        let bytes = [24, 16, 8, 0].map { UInt8((code >> $0) & 0xFF) }
        return String(decoding: bytes, as: UTF8.self)
    }
}
