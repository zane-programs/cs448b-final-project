// SessionFormat.swift
//
// The on-disk session format of agents/capture-tooling.md §1: `session.json` (§1.2), one line of
// `frames.jsonl` (§1.3), one line of `events.jsonl`, the CSV rows, and the file names (§1.1).
//
// This file is the contract with the processing pipeline. Every JSON key is spelled out in a
// `CodingKeys` enum next to the Swift property it belongs to, so the mapping can be checked
// against the spec by reading, not by knowing how an automatic naming strategy behaves.

import Foundation

// MARK: - Small enums

public enum CaptureMode: String, Codable, Sendable, CaseIterable {
    case arkit
    case dualLens = "dual_lens"
}

public enum StopReason: String, Codable, Sendable {
    case user
    case thermalCritical = "thermal_critical"
    case storageLow = "storage_low"
    case interrupted
}

/// The two physical back cameras the app uses. ARKit mode only ever uses `.wide`.
public enum Lens: String, Codable, Sendable, CaseIterable {
    case wide
    case ultrawide
}

/// Mirrors `ProcessInfo.ThermalState`, as a string for `session.json` and ordered so a maximum can be kept.
public enum ThermalLevel: String, Codable, Sendable, CaseIterable, Comparable {
    case nominal, fair, serious, critical

    public static func < (a: ThermalLevel, b: ThermalLevel) -> Bool {
        allCases.firstIndex(of: a)! < allCases.firstIndex(of: b)!
    }
}

// MARK: - session.json (§1.2)

public struct SessionInfo: Codable, Equatable, Sendable {
    public var schemaVersion: Int = 1
    public var sessionID: String
    public var mode: CaptureMode
    public var zone: String
    public var note: String
    public var appVersion: String
    public var device: DeviceInfo
    public var startedAtUTC: String
    /// nil (JSON `null`) while the session is still being recorded, or if the app died mid-session.
    public var endedAtUTC: String?
    /// nil (JSON `null`) while the session is still being recorded, or if the app died mid-session.
    public var stopReason: StopReason?
    public var cameraLock: CameraLocks
    public var arkit: ARKitInfo?        // nil in dual-lens mode
    public var dualLens: DualLensInfo?  // nil in ARKit mode
    public var counts: Counts
    public var warnings: WarningTotals

    public init(sessionID: String, mode: CaptureMode, zone: String, note: String, appVersion: String,
                device: DeviceInfo, startedAtUTC: String, cameraLock: CameraLocks,
                arkit: ARKitInfo?, dualLens: DualLensInfo?) {
        self.sessionID = sessionID
        self.mode = mode
        self.zone = zone
        self.note = note
        self.appVersion = appVersion
        self.device = device
        self.startedAtUTC = startedAtUTC
        self.cameraLock = cameraLock
        self.arkit = arkit
        self.dualLens = dualLens
        self.counts = Counts()
        self.warnings = WarningTotals()
    }

    enum CodingKeys: String, CodingKey {
        case schemaVersion = "schema_version"
        case sessionID = "session_id"
        case mode, zone, note
        case appVersion = "app_version"
        case device
        case startedAtUTC = "started_at_utc"
        case endedAtUTC = "ended_at_utc"
        case stopReason = "stop_reason"
        case cameraLock = "camera_lock"
        case arkit
        case dualLens = "dual_lens"
        case counts, warnings
    }

    // Written by hand for one reason: Swift's synthesized `encode` leaves a nil optional's key out,
    // and §1.2 says the unused mode block is `null`. Here every key is always present.
    // (Decoding is synthesized; it accepts both `null` and a missing key.)
    public func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: CodingKeys.self)
        try c.encode(schemaVersion, forKey: .schemaVersion)
        try c.encode(sessionID, forKey: .sessionID)
        try c.encode(mode, forKey: .mode)
        try c.encode(zone, forKey: .zone)
        try c.encode(note, forKey: .note)
        try c.encode(appVersion, forKey: .appVersion)
        try c.encode(device, forKey: .device)
        try c.encode(startedAtUTC, forKey: .startedAtUTC)
        try c.encode(endedAtUTC, forKey: .endedAtUTC)
        try c.encode(stopReason, forKey: .stopReason)
        try c.encode(cameraLock, forKey: .cameraLock)
        try c.encode(arkit, forKey: .arkit)
        try c.encode(dualLens, forKey: .dualLens)
        try c.encode(counts, forKey: .counts)
        try c.encode(warnings, forKey: .warnings)
    }
}

public struct DeviceInfo: Codable, Equatable, Sendable {
    public var model: String          // hardware identifier, e.g. "iPhone16,2" (15 Pro Max)
    public var systemVersion: String  // e.g. "26.1"

    public init(model: String, systemVersion: String) {
        self.model = model
        self.systemVersion = systemVersion
    }

    enum CodingKeys: String, CodingKey {
        case model
        case systemVersion = "system_version"
    }
}

/// `camera_lock`: one entry per physical camera that was locked when recording started.
/// A lens that was not locked (or not used) has no key at all, so an unlocked ARKit session writes `{}`.
public struct CameraLocks: Codable, Equatable, Sendable {
    public var wide: CameraLockValues?
    public var ultrawide: CameraLockValues?

    public init(wide: CameraLockValues? = nil, ultrawide: CameraLockValues? = nil) {
        self.wide = wide
        self.ultrawide = ultrawide
    }

    public subscript(lens: Lens) -> CameraLockValues? {
        get { lens == .wide ? wide : ultrawide }
        set { if lens == .wide { wide = newValue } else { ultrawide = newValue } }
    }
}

/// The manual camera settings applied by the Lock button (§2.4).
public struct CameraLockValues: Codable, Equatable, Sendable {
    public var exposureDurationS: Double  // shutter time in seconds, e.g. 1/120 = 0.008333
    public var iso: Double
    public var wbGains: [Double]          // device white-balance gains [red, green, blue], each in 1...maxWhiteBalanceGain
    public var wbTemperatureK: Double     // the same white balance as a correlated colour temperature, kelvin
    public var wbTint: Double             // and its green/magenta tint, as AVFoundation reports it
    public var lensPosition: Double       // 0 (nearest focus) ... 1 (farthest); not a distance
    public var geometricDistortionCorrection: Bool

    public init(exposureDurationS: Double, iso: Double, wbGains: [Double], wbTemperatureK: Double,
                wbTint: Double, lensPosition: Double, geometricDistortionCorrection: Bool) {
        self.exposureDurationS = exposureDurationS
        self.iso = iso
        self.wbGains = wbGains
        self.wbTemperatureK = wbTemperatureK
        self.wbTint = wbTint
        self.lensPosition = lensPosition
        self.geometricDistortionCorrection = geometricDistortionCorrection
    }

    enum CodingKeys: String, CodingKey {
        case exposureDurationS = "exposure_duration_s"
        case iso
        case wbGains = "wb_gains"
        case wbTemperatureK = "wb_temperature_k"
        case wbTint = "wb_tint"
        case lensPosition = "lens_position"
        case geometricDistortionCorrection = "geometric_distortion_correction"
    }
}

public struct VideoFormatInfo: Codable, Equatable, Sendable {
    public var width: Int
    public var height: Int
    public var fps: Int

    public init(width: Int, height: Int, fps: Int) {
        self.width = width
        self.height = height
        self.fps = fps
    }
}

public struct ImageFormatInfo: Codable, Equatable, Sendable {
    public var format: String   // "jpeg"
    public var quality: Double  // ImageIO lossy quality, 0...1

    public init(format: String = "jpeg", quality: Double = 0.9) {
        self.format = format
        self.quality = quality
    }
}

public struct ARKitInfo: Codable, Equatable, Sendable {
    /// A UUID that changes whenever ARKit's world origin may have changed (session start, reset,
    /// return from background). Clips with the same `world_id` share one ARKit coordinate frame.
    public var worldID: String
    public var worldAlignment: String   // always "gravity": +Y is up, see PoseMath.swift
    public var videoFormat: VideoFormatInfo
    public var depthSemantic: String    // "sceneDepth" | "none"
    public var videoHDR: Bool
    public var gating: GatingParameters
    public var image: ImageFormatInfo

    public init(worldID: String, videoFormat: VideoFormatInfo, depthSemantic: String,
                gating: GatingParameters = GatingParameters(), image: ImageFormatInfo = ImageFormatInfo()) {
        self.worldID = worldID
        self.worldAlignment = "gravity"
        self.videoFormat = videoFormat
        self.depthSemantic = depthSemantic
        self.videoHDR = false
        self.gating = gating
        self.image = image
    }

    enum CodingKeys: String, CodingKey {
        case worldID = "world_id"
        case worldAlignment = "world_alignment"
        case videoFormat = "video_format"
        case depthSemantic = "depth_semantic"
        case videoHDR = "video_hdr"
        case gating, image
    }
}

public struct VideoStreamInfo: Codable, Equatable, Sendable {
    public var lens: Lens
    public var file: String      // relative to the session folder
    public var width: Int
    public var height: Int
    public var fps: Int
    public var codec: String     // "hevc"
    public var bitrateBps: Int   // requested average bitrate, bits per second
    /// false when the movie writer failed (for example, the app was killed in the background):
    /// the movie then holds only its completed 10-second fragments, and its frame CSV can list
    /// frames that are not in it. A stream that recorded no frame at all is left out of `streams`.
    public var complete: Bool

    public init(lens: Lens, file: String, width: Int, height: Int, fps: Int, codec: String, bitrateBps: Int,
                complete: Bool = true) {
        self.lens = lens
        self.file = file
        self.width = width
        self.height = height
        self.fps = fps
        self.codec = codec
        self.bitrateBps = bitrateBps
        self.complete = complete
    }

    enum CodingKeys: String, CodingKey {
        case lens, file, width, height, fps, codec, complete
        case bitrateBps = "bitrate_bps"
    }
}

/// Every capture format the device reports as usable in a multi-camera session, as
/// "WIDTHxHEIGHT@MAXFPS" strings. Recorded so the owner can see what the phone offers (§2.3).
public struct MultiCamFormats: Codable, Equatable, Sendable {
    public var wide: [String]
    public var ultrawide: [String]

    public init(wide: [String], ultrawide: [String]) {
        self.wide = wide
        self.ultrawide = ultrawide
    }
}

public struct DualLensInfo: Codable, Equatable, Sendable {
    public var streams: [VideoStreamInfo]
    public var multicamFormats: MultiCamFormats
    public var hardwareCost: Double        // AVCaptureMultiCamSession.hardwareCost; above 1.0 the session cannot run
    public var systemPressureCost: Double  // AVCaptureMultiCamSession.systemPressureCost; above 1.0 it runs only briefly
    public var stabilization: String       // always "off"

    public init(streams: [VideoStreamInfo], multicamFormats: MultiCamFormats,
                hardwareCost: Double, systemPressureCost: Double) {
        self.streams = streams
        self.multicamFormats = multicamFormats
        self.hardwareCost = hardwareCost
        self.systemPressureCost = systemPressureCost
        self.stabilization = "off"
    }

    enum CodingKeys: String, CodingKey {
        case streams
        case multicamFormats = "multicam_formats"
        case hardwareCost = "hardware_cost"
        case systemPressureCost = "system_pressure_cost"
        case stabilization
    }
}

/// Frame bookkeeping. What each number means depends on the mode:
///
/// ARKit mode
/// - `framesSeen`: every ARFrame delivered while recording.
/// - `framesKept`: frames written to disk; always equals the number of lines in `frames.jsonl`.
/// - `skippedMotion`: frames that had moved far enough to be kept but were moving too fast (FrameGate `.tooFast`).
/// - `skippedTracking`: frames delivered while ARKit tracking was not `.normal`.
/// - `droppedQueue`: stalls of the writer queue (§2.6): times the gate wanted a frame and the queue
///   was full. A stall counts once however many frames it turns away, because the gate asks again
///   on every following frame until one is accepted.
/// Frames skipped only because they are too close to the previous kept frame are not counted
/// separately: they are `framesSeen` minus all the others.
///
/// Dual-lens mode
/// - `framesSeen`: video frames delivered by both cameras together.
/// - `framesKept`: frames appended to the two movie files together (= rows in the two frame CSVs).
/// - `droppedQueue`: frames dropped by the capture output or because an encoder was not ready.
public struct Counts: Codable, Equatable, Sendable {
    public var framesSeen = 0
    public var framesKept = 0
    public var skippedMotion = 0
    public var skippedTracking = 0
    public var droppedQueue = 0

    public init() {}

    enum CodingKeys: String, CodingKey {
        case framesSeen = "frames_seen"
        case framesKept = "frames_kept"
        case skippedMotion = "skipped_motion"
        case skippedTracking = "skipped_tracking"
        case droppedQueue = "dropped_queue"
    }
}

/// How long each warning was showing during the session (see Warnings.swift).
public struct WarningTotals: Codable, Equatable, Sendable {
    public var tooFastS = 0.0
    public var lowLightS = 0.0
    public var settingsDriftEvents = 0
    public var thermalMax = ThermalLevel.nominal

    public init() {}

    enum CodingKeys: String, CodingKey {
        case tooFastS = "too_fast_s"
        case lowLightS = "low_light_s"
        case settingsDriftEvents = "settings_drift_events"
        case thermalMax = "thermal_max"
    }
}

// MARK: - frames.jsonl (§1.3)

/// One kept ARKit frame. See PoseMath.swift for what `K` and `T_world_cam` mean geometrically.
public struct FrameRecord: Codable, Equatable, Sendable {
    public var i: Int                 // index among kept frames, from 0; also the file name stem
    public var t: Double              // ARFrame.timestamp: seconds on the host clock (time since boot)
    public var image: String          // "images/000123.jpg", relative to the session folder
    public var depth: String?         // "depth/000123.png", nil if the frame had no LiDAR depth
    public var confidence: String?    // "confidence/000123.png"
    public var w: Int                 // image size in pixels, sensor-native landscape (never rotated)
    public var h: Int
    public var K: [Double]            // [fx, fy, cx, cy] in pixels, for this image
    public var T_world_cam: [Double]  // 16 numbers, row-major: camera -> ARKit world
    public var tracking: String       // "normal" | "limited:<reason>" | "not_available"
    public var exposureS: Double      // the next four are read from the capture device at this frame
    public var iso: Double
    public var lensPosition: Double
    public var wbGains: [Double]      // [red, green, blue]
    public var exifExposureS: Double? // the next two come from ARFrame.exifData, the image's own metadata
    public var exifISO: Double?
    public var speedMS: Double        // gating inputs, logged for debugging
    public var angularDegS: Double
    public var sharpness: Double      // variance of the Laplacian of the 1/8-scale luma (0...255 scale)

    /// The file paths are derived from the index here so that naming lives in exactly one place.
    public init(index: Int, hasDepth: Bool, hasConfidence: Bool, t: Double, w: Int, h: Int,
                K: [Double], T_world_cam: [Double], tracking: String,
                exposureS: Double, iso: Double, lensPosition: Double, wbGains: [Double],
                exifExposureS: Double?, exifISO: Double?,
                speedMS: Double, angularDegS: Double, sharpness: Double) {
        self.i = index
        self.t = t
        self.image = SessionLayout.imagePath(index)
        self.depth = hasDepth ? SessionLayout.depthPath(index) : nil
        self.confidence = hasConfidence ? SessionLayout.confidencePath(index) : nil
        self.w = w
        self.h = h
        self.K = K
        self.T_world_cam = T_world_cam
        self.tracking = tracking
        self.exposureS = exposureS
        self.iso = iso
        self.lensPosition = lensPosition
        self.wbGains = wbGains
        self.exifExposureS = exifExposureS
        self.exifISO = exifISO
        self.speedMS = speedMS
        self.angularDegS = angularDegS
        self.sharpness = sharpness
    }

    enum CodingKeys: String, CodingKey {
        case i, t, image, depth, confidence, w, h, K, T_world_cam, tracking
        case exposureS = "exposure_s"
        case iso
        case lensPosition = "lens_position"
        case wbGains = "wb_gains"
        case exifExposureS = "exif_exposure_s"
        case exifISO = "exif_iso"
        case speedMS = "speed_m_s"
        case angularDegS = "angular_deg_s"
        case sharpness
    }

    // By hand for the same reason as SessionInfo: absent values are written as `null`, never left out.
    public func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: CodingKeys.self)
        try c.encode(i, forKey: .i)
        try c.encode(t, forKey: .t)
        try c.encode(image, forKey: .image)
        try c.encode(depth, forKey: .depth)
        try c.encode(confidence, forKey: .confidence)
        try c.encode(w, forKey: .w)
        try c.encode(h, forKey: .h)
        try c.encode(K, forKey: .K)
        try c.encode(T_world_cam, forKey: .T_world_cam)
        try c.encode(tracking, forKey: .tracking)
        try c.encode(exposureS, forKey: .exposureS)
        try c.encode(iso, forKey: .iso)
        try c.encode(lensPosition, forKey: .lensPosition)
        try c.encode(wbGains, forKey: .wbGains)
        try c.encode(exifExposureS, forKey: .exifExposureS)
        try c.encode(exifISO, forKey: .exifISO)
        try c.encode(speedMS, forKey: .speedMS)
        try c.encode(angularDegS, forKey: .angularDegS)
        try c.encode(sharpness, forKey: .sharpness)
    }
}

// MARK: - events.jsonl

/// One line of `events.jsonl`. The spec names the file but not its fields; these are ours.
/// `event` is a short machine-readable name, `detail` is free text for a human.
///
/// Events used by the app: `session_start`, `session_stop`, `video_format`, `world_reset`,
/// `lock_applied`, `lock_reapplied`, `lock_released`, `warning_on`, `warning_off`,
/// `interruption_began`, `interruption_ended`, `thermal`, `error`.
///
/// Things that happen between recordings (a lock, a camera restart) are held and written at the
/// top of the next session's file, so their `t` can be earlier than the session's first frame.
public struct EventRecord: Codable, Equatable, Sendable {
    public var t: Double      // seconds on the host clock, the same clock as FrameRecord.t
    public var event: String
    public var detail: String

    public init(t: Double, event: String, detail: String) {
        self.t = t
        self.event = event
        self.detail = detail
    }
}

// MARK: - CSV rows (§1.1)

/// One row of `trail.csv`: where the camera was, sampled at up to 10 Hz for every frame ARKit
/// delivered while recording (kept or not).
public struct TrailSample: Equatable, Sendable {
    public var t: Double        // host clock seconds
    public var x: Double        // camera centre in the ARKit world, metres
    public var y: Double
    public var z: Double
    public var yawDeg: Double   // heading about +Y, see PoseMath.yawDegrees
    public var tracking: String

    public init(t: Double, x: Double, y: Double, z: Double, yawDeg: Double, tracking: String) {
        self.t = t
        self.x = x
        self.y = y
        self.z = z
        self.yawDeg = yawDeg
        self.tracking = tracking
    }
}

/// One row of `motion.csv` (dual-lens mode): CoreMotion device motion at 100 Hz.
public struct MotionSample: Equatable, Sendable {
    public var t: Double                  // CMLogItem.timestamp: seconds since the device booted
    public var attitude: [Double]         // quaternion [x, y, z, w], reference frame xArbitraryZVertical
    public var rotationRate: [Double]     // gyroscope [x, y, z], rad/s, bias-corrected by CoreMotion
    public var acceleration: [Double]     // [x, y, z] in g: gravity + user acceleration, i.e. what the accelerometer feels

    public init(t: Double, attitude: [Double], rotationRate: [Double], acceleration: [Double]) {
        self.t = t
        self.attitude = attitude
        self.rotationRate = rotationRate
        self.acceleration = acceleration
    }
}

/// Every CSV file starts with one header row naming the columns exactly as in §1.1.
public enum CSVFormat {
    public static let trailHeader = "t,x,y,z,yaw_deg,tracking"
    public static let videoFramesHeader = "frame_index,pts_s"
    public static let motionHeader = "t,qx,qy,qz,qw,gx,gy,gz,ax,ay,az"

    public static func row(_ s: TrailSample) -> String {
        String(format: "%.6f,%.4f,%.4f,%.4f,%.2f,", s.t, s.x, s.y, s.z, s.yawDeg) + s.tracking
    }

    /// `ptsSeconds` is the frame's presentation time on the capture session's synchronization clock.
    public static func videoFrameRow(frameIndex: Int, ptsSeconds: Double) -> String {
        String(format: "%d,%.6f", frameIndex, ptsSeconds)
    }

    public static func row(_ m: MotionSample) -> String {
        let numbers = m.attitude + m.rotationRate + m.acceleration
        return String(format: "%.6f", m.t) + numbers.map { String(format: ",%.6f", $0) }.joined()
    }
}

// MARK: - File and folder names (§1.1)

public enum SessionLayout {
    public static let sessionsFolder = "sessions"   // inside the app's Documents directory
    public static let sessionJSON = "session.json"
    public static let eventsJSONL = "events.jsonl"
    public static let framesJSONL = "frames.jsonl"
    public static let trailCSV = "trail.csv"
    public static let motionCSV = "motion.csv"
    public static let imageFolders = ["images", "depth", "confidence"]

    public static func imagePath(_ index: Int) -> String { String(format: "images/%06d.jpg", index) }
    public static func depthPath(_ index: Int) -> String { String(format: "depth/%06d.png", index) }
    public static func confidencePath(_ index: Int) -> String { String(format: "confidence/%06d.png", index) }

    public static func videoFile(_ lens: Lens) -> String { "video_\(lens.rawValue).mov" }
    public static func videoFramesCSV(_ lens: Lens) -> String { "video_\(lens.rawValue)_frames.csv" }
}

// MARK: - Session names and timestamps

public enum SessionNaming {
    /// Zone labels may only contain `[A-Za-z0-9-]` (§1.1). Anything else becomes "-", runs of "-"
    /// collapse, and an empty result becomes "zone", so a session folder name is always valid.
    public static func sanitizedZone(_ raw: String) -> String {
        let allowed = Set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789")
        var out = ""
        for ch in raw {
            if allowed.contains(ch) {
                out.append(ch)
            } else if !out.isEmpty && out.last != "-" {
                out.append("-")
            }
        }
        while out.last == "-" { out.removeLast() }
        return out.isEmpty ? "zone" : out
    }

    /// `<UTC yyyyMMdd'T'HHmmss'Z'>_<zone>_<mode>`, e.g. `20261112T061403Z_Z1-serving-A_arkit`.
    public static func sessionID(start: Date, zone: String, mode: CaptureMode) -> String {
        let compact = Date.ISO8601FormatStyle(dateSeparator: .omitted, dateTimeSeparator: .standard,
                                              timeSeparator: .omitted, timeZone: .gmt)
        return "\(start.formatted(compact))_\(sanitizedZone(zone))_\(mode.rawValue)"
    }

    /// `2026-11-12T06:14:03Z`, for `started_at_utc` and `ended_at_utc`.
    public static func utcTimestamp(_ date: Date) -> String {
        date.formatted(Date.ISO8601FormatStyle(timeZone: .gmt))
    }
}

// MARK: - JSON encoding and file writes

public enum SessionJSON {
    /// `sortedKeys` makes the output byte-for-byte reproducible (Swift dictionaries have no stable
    /// order); `withoutEscapingSlashes` keeps "images/000001.jpg" from becoming "images\/000001.jpg".
    private static func encoder(pretty: Bool) -> JSONEncoder {
        let e = JSONEncoder()
        e.outputFormatting = pretty ? [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]
                                    : [.sortedKeys, .withoutEscapingSlashes]
        return e
    }

    /// `session.json` as pretty-printed JSON with a trailing newline.
    public static func data(for info: SessionInfo) throws -> Data {
        try encoder(pretty: true).encode(info) + Data("\n".utf8)
    }

    /// One JSONL line: compact JSON plus "\n".
    public static func line<T: Encodable>(for value: T) throws -> Data {
        try encoder(pretty: false).encode(value) + Data("\n".utf8)
    }

    /// Writes `session.json` so that a reader never sees half a file: `.atomic` writes a temporary
    /// file next to the target and renames it over the old one.
    public static func writeAtomically(_ info: SessionInfo, to url: URL) throws {
        try data(for: info).write(to: url, options: .atomic)
    }

    public static func readSessionInfo(from url: URL) throws -> SessionInfo {
        try JSONDecoder().decode(SessionInfo.self, from: Data(contentsOf: url))
    }

    /// Decodes a whole `.jsonl` file, one value per non-empty line.
    public static func readLines<T: Decodable>(_ type: T.Type, from url: URL) throws -> [T] {
        let text = try String(contentsOf: url, encoding: .utf8)
        return try text.split(separator: "\n").map { try JSONDecoder().decode(T.self, from: Data($0.utf8)) }
    }
}
