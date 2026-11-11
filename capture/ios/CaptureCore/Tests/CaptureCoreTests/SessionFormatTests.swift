import CaptureCore
import Foundation
import Testing

/// A filled-in ARKit-mode `session.json` value used by several tests.
func exampleARKitSession() -> SessionInfo {
    let lock = CameraLockValues(exposureDurationS: 0.008333, iso: 640, wbGains: [2.01, 1.0, 1.73],
                                wbTemperatureK: 3600, wbTint: 0, lensPosition: 0.82,
                                geometricDistortionCorrection: true)
    var info = SessionInfo(
        sessionID: "20261112T061403Z_Z1-serving-A_arkit", mode: .arkit, zone: "Z1-serving-A", note: "",
        appVersion: "1.0 (1)", device: DeviceInfo(model: "iPhone16,2", systemVersion: "26.1"),
        startedAtUTC: "2026-11-12T06:14:03Z", cameraLock: CameraLocks(wide: lock),
        arkit: ARKitInfo(worldID: "6F1C0E0A-0000-4000-8000-000000000001",
                         videoFormat: VideoFormatInfo(width: 3840, height: 2160, fps: 30),
                         depthSemantic: "sceneDepth"),
        dualLens: nil)
    info.endedAtUTC = "2026-11-12T06:15:03Z"
    info.stopReason = .user
    info.counts.framesSeen = 1800
    info.counts.framesKept = 151
    info.counts.skippedMotion = 12
    info.counts.skippedTracking = 3
    info.counts.droppedQueue = 1
    info.warnings.tooFastS = 2.5
    info.warnings.lowLightS = 0.75
    info.warnings.settingsDriftEvents = 1
    info.warnings.thermalMax = .fair
    return info
}

func exampleDualLensSession() -> SessionInfo {
    func lock(iso: Double) -> CameraLockValues {
        CameraLockValues(exposureDurationS: 0.008333, iso: iso, wbGains: [2.0, 1.0, 1.7], wbTemperatureK: 3600,
                         wbTint: 0, lensPosition: 0.8, geometricDistortionCorrection: true)
    }
    let streams = Lens.allCases.map { lens in
        VideoStreamInfo(lens: lens, file: SessionLayout.videoFile(lens), width: 1920, height: 1440, fps: 30,
                        codec: "hevc", bitrateBps: 25_000_000)
    }
    return SessionInfo(
        sessionID: "20261112T062000Z_Z1-serving-A_dual_lens", mode: .dualLens, zone: "Z1-serving-A",
        note: "second pass", appVersion: "1.0 (1)", device: DeviceInfo(model: "iPhone16,2", systemVersion: "26.1"),
        startedAtUTC: "2026-11-12T06:20:00Z",
        cameraLock: CameraLocks(wide: lock(iso: 640), ultrawide: lock(iso: 1000)),
        arkit: nil,
        dualLens: DualLensInfo(streams: streams,
                               multicamFormats: MultiCamFormats(wide: ["1920x1440@60", "1920x1080@60"], ultrawide: ["1920x1440@60"]),
                               hardwareCost: 0.71, systemPressureCost: 0.55))
}

/// Parses JSON into plain dictionaries so tests can look at the keys actually written.
private func jsonObject(_ data: Data) throws -> [String: Any] {
    try #require(try JSONSerialization.jsonObject(with: data) as? [String: Any])
}

private func keys(_ object: Any?) -> Set<String> {
    Set((object as? [String: Any] ?? [:]).keys)
}

@Suite struct SessionFormatTests {

    // MARK: session.json

    @Test func sessionRoundTripsThroughJSONInBothModes() throws {
        for original in [exampleARKitSession(), exampleDualLensSession()] {
            let data = try SessionJSON.data(for: original)
            let decoded = try JSONDecoder().decode(SessionInfo.self, from: data)
            #expect(decoded == original)
        }
    }

    @Test func sessionKeysAreExactlyThoseOfTheSpec() throws {
        // The key lists below are copied from agents/capture-tooling.md §1.2, not from the Swift code.
        let arkit = try jsonObject(SessionJSON.data(for: exampleARKitSession()))
        #expect(keys(arkit) == ["schema_version", "session_id", "mode", "zone", "note", "app_version", "device",
                                "started_at_utc", "ended_at_utc", "stop_reason", "camera_lock", "arkit", "dual_lens",
                                "counts", "warnings"])
        #expect(keys(arkit["device"]) == ["model", "system_version"])
        #expect(keys(arkit["camera_lock"]) == ["wide"])
        #expect(keys((arkit["camera_lock"] as? [String: Any])?["wide"]) ==
                ["exposure_duration_s", "iso", "wb_gains", "wb_temperature_k", "wb_tint", "lens_position",
                 "geometric_distortion_correction"])
        #expect(keys(arkit["arkit"]) == ["world_id", "world_alignment", "video_format", "depth_semantic", "video_hdr",
                                         "gating", "image"])
        let arkitBlock = try #require(arkit["arkit"] as? [String: Any])
        #expect(keys(arkitBlock["video_format"]) == ["width", "height", "fps"])
        #expect(keys(arkitBlock["gating"]) == ["min_translation_m", "min_rotation_deg", "min_interval_s",
                                               "max_speed_m_s", "max_angular_deg_s"])
        #expect(keys(arkitBlock["image"]) == ["format", "quality"])
        #expect(keys(arkit["counts"]) == ["frames_seen", "frames_kept", "skipped_motion", "skipped_tracking", "dropped_queue"])
        #expect(keys(arkit["warnings"]) == ["too_fast_s", "low_light_s", "settings_drift_events", "thermal_max"])

        let dual = try jsonObject(SessionJSON.data(for: exampleDualLensSession()))
        #expect(keys(dual["camera_lock"]) == ["wide", "ultrawide"])
        #expect(keys(dual["dual_lens"]) == ["streams", "multicam_formats", "hardware_cost", "system_pressure_cost", "stabilization"])
        let dualBlock = try #require(dual["dual_lens"] as? [String: Any])
        // "complete" is the one key beyond §1.2: whether the movie writer finished (README, session format details).
        #expect(keys((dualBlock["streams"] as? [Any])?.first) == ["lens", "file", "width", "height", "fps", "codec", "bitrate_bps",
                                                                 "complete"])
        #expect((dualBlock["streams"] as? [[String: Any]])?.allSatisfy { $0["complete"] as? Bool == true } == true)
        #expect(keys(dualBlock["multicam_formats"]) == ["wide", "ultrawide"])
    }

    @Test func sessionValuesUseTheSpecsSpellings() throws {
        let arkit = try jsonObject(SessionJSON.data(for: exampleARKitSession()))
        #expect(arkit["schema_version"] as? Int == 1)
        #expect(arkit["mode"] as? String == "arkit")
        #expect(arkit["stop_reason"] as? String == "user")
        let block = try #require(arkit["arkit"] as? [String: Any])
        #expect(block["world_alignment"] as? String == "gravity")
        #expect(block["video_hdr"] as? Bool == false)
        // The gating defaults are the thresholds of §2.2.
        let gating = try #require(block["gating"] as? [String: Double])
        #expect(gating == ["min_translation_m": 0.15, "min_rotation_deg": 7, "min_interval_s": 0.2,
                           "max_speed_m_s": 0.8, "max_angular_deg_s": 45])
        #expect((block["image"] as? [String: Any])?["format"] as? String == "jpeg")
        #expect((block["image"] as? [String: Any])?["quality"] as? Double == 0.9)
        #expect((arkit["warnings"] as? [String: Any])?["thermal_max"] as? String == "fair")

        let dual = try jsonObject(SessionJSON.data(for: exampleDualLensSession()))
        #expect(dual["mode"] as? String == "dual_lens")
        let dualBlock = try #require(dual["dual_lens"] as? [String: Any])
        #expect(dualBlock["stabilization"] as? String == "off")
        let files = (dualBlock["streams"] as? [[String: Any]])?.compactMap { $0["file"] as? String }
        #expect(files == ["video_wide.mov", "video_ultrawide.mov"])

        for (reason, text) in [(StopReason.thermalCritical, "thermal_critical"), (.storageLow, "storage_low"), (.interrupted, "interrupted")] {
            var info = exampleARKitSession()
            info.stopReason = reason
            #expect(try jsonObject(SessionJSON.data(for: info))["stop_reason"] as? String == text)
        }
    }

    @Test func unusedBlocksAndUnfinishedFieldsAreWrittenAsNull() throws {
        // §1.2: `"arkit": null` in dual-lens mode and `"dual_lens": null` in ARKit mode; the keys are
        // present, not missing. The same goes for the end time before a session has been stopped.
        var running = exampleARKitSession()
        running.endedAtUTC = nil
        running.stopReason = nil
        let arkit = try jsonObject(SessionJSON.data(for: running))
        #expect(arkit["dual_lens"] is NSNull)
        #expect(arkit["ended_at_utc"] is NSNull)
        #expect(arkit["stop_reason"] is NSNull)

        let dual = try jsonObject(SessionJSON.data(for: exampleDualLensSession()))
        #expect(dual["arkit"] is NSNull)

        // An unlocked session has an empty `camera_lock` object.
        running.cameraLock = CameraLocks()
        #expect(keys(try jsonObject(SessionJSON.data(for: running))["camera_lock"]).isEmpty)
    }

    @Test func decodesTheSpecsExample() throws {
        // §1.2's example with its comments removed and its "…" placeholders filled in.
        let text = """
        {
          "schema_version": 1,
          "session_id": "20261112T061403Z_Z1-serving-A_arkit",
          "mode": "arkit",
          "zone": "Z1-serving-A",
          "note": "",
          "app_version": "1.0 (1)",
          "device": { "model": "iPhone16,2", "system_version": "26.1" },
          "started_at_utc": "2026-11-12T06:14:03Z", "ended_at_utc": "2026-11-12T06:15:03Z",
          "stop_reason": "user",
          "camera_lock": {
            "wide": { "exposure_duration_s": 0.008333, "iso": 640, "wb_gains": [2.01, 1.0, 1.73],
                      "wb_temperature_k": 3600, "wb_tint": 0, "lens_position": 0.82,
                      "geometric_distortion_correction": true }
          },
          "arkit": {
            "world_id": "6F1C0E0A-0000-4000-8000-000000000001",
            "world_alignment": "gravity",
            "video_format": { "width": 3840, "height": 2160, "fps": 30 },
            "depth_semantic": "sceneDepth",
            "video_hdr": false,
            "gating": { "min_translation_m": 0.15, "min_rotation_deg": 7, "min_interval_s": 0.2,
                        "max_speed_m_s": 0.8, "max_angular_deg_s": 45 },
            "image": { "format": "jpeg", "quality": 0.9 }
          },
          "dual_lens": null,
          "counts": { "frames_seen": 1800, "frames_kept": 151, "skipped_motion": 12, "skipped_tracking": 3, "dropped_queue": 1 },
          "warnings": { "too_fast_s": 2.5, "low_light_s": 0.75, "settings_drift_events": 1, "thermal_max": "fair" }
        }
        """
        let decoded = try JSONDecoder().decode(SessionInfo.self, from: Data(text.utf8))
        #expect(decoded == exampleARKitSession())
    }

    // MARK: frames.jsonl

    private func exampleFrame() -> FrameRecord {
        FrameRecord(index: 123, hasDepth: true, hasConfidence: true, t: 81234.567, w: 3840, h: 2160,
                    K: [2850.5, 2850.5, 1919.2, 1079.6],
                    T_world_cam: [1, 0, 0, 0.5, 0, 1, 0, 1.5, 0, 0, 1, -2, 0, 0, 0, 1],
                    tracking: "normal", exposureS: 0.008333, iso: 640, lensPosition: 0.82, wbGains: [2.01, 1.0, 1.73],
                    exifExposureS: 0.008333, exifISO: 640, speedMS: 0.41, angularDegS: 12.0, sharpness: 183.2)
    }

    @Test func frameLineHasTheSpecsKeysAndPaths() throws {
        let line = try SessionJSON.line(for: exampleFrame())
        let text = String(decoding: line, as: UTF8.self)
        #expect(text.hasSuffix("\n") && !text.dropLast().contains("\n"), "exactly one line")
        #expect(!text.contains("\\/"), "paths are written with plain slashes")

        let object = try jsonObject(line)
        // Copied from agents/capture-tooling.md §1.3.
        #expect(keys(object) == ["i", "t", "image", "depth", "confidence", "w", "h", "K", "T_world_cam", "tracking",
                                 "exposure_s", "iso", "lens_position", "wb_gains", "exif_exposure_s", "exif_iso",
                                 "speed_m_s", "angular_deg_s", "sharpness"])
        #expect(object["i"] as? Int == 123)
        #expect(object["image"] as? String == "images/000123.jpg")
        #expect(object["depth"] as? String == "depth/000123.png")
        #expect(object["confidence"] as? String == "confidence/000123.png")
        #expect((object["T_world_cam"] as? [Double])?.count == 16)
        #expect(object["K"] as? [Double] == [2850.5, 2850.5, 1919.2, 1079.6])

        #expect(try JSONDecoder().decode(FrameRecord.self, from: line) == exampleFrame())
    }

    @Test func frameWithoutDepthOrEXIFWritesNulls() throws {
        let frame = FrameRecord(index: 0, hasDepth: false, hasConfidence: false, t: 1, w: 1920, h: 1440,
                                K: [1400, 1400, 960, 720], T_world_cam: [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1],
                                tracking: "limited:relocalizing", exposureS: 0.01, iso: 100, lensPosition: 0.5,
                                wbGains: [1, 1, 1], exifExposureS: nil, exifISO: nil,
                                speedMS: 0, angularDegS: 0, sharpness: 0)
        let object = try jsonObject(SessionJSON.line(for: frame))
        for key in ["depth", "confidence", "exif_exposure_s", "exif_iso"] {
            #expect(object[key] is NSNull, "\(key)")
        }
    }

    // MARK: Names

    @Test func sessionIDMatchesTheSpecsExample() throws {
        let start = try Date("2026-11-12T06:14:03Z", strategy: .iso8601)
        #expect(SessionNaming.sessionID(start: start, zone: "Z1-serving-A", mode: .arkit) == "20261112T061403Z_Z1-serving-A_arkit")
        #expect(SessionNaming.sessionID(start: start, zone: "Z1-serving-A", mode: .dualLens) == "20261112T061403Z_Z1-serving-A_dual_lens")
        #expect(SessionNaming.utcTimestamp(start) == "2026-11-12T06:14:03Z")
        // Always UTC, whatever the phone's time zone: one second before midnight UTC stays on its own day.
        let lateEvening = try Date("2026-01-01T23:59:59Z", strategy: .iso8601)
        #expect(SessionNaming.sessionID(start: lateEvening, zone: "a", mode: .arkit) == "20260101T235959Z_a_arkit")
    }

    @Test func zoneLabelsAreRestrictedToLettersDigitsAndHyphens() {
        let rows: [(typed: String, expected: String)] = [
            ("Z1-serving-A", "Z1-serving-A"),
            ("Z2 salad bar", "Z2-salad-bar"),
            ("grill_station/3", "grill-station-3"),
            ("  café  ", "caf"),
            ("a--b", "a-b"),
            ("-edge-", "edge"),
            ("", "zone"),
            ("///", "zone"),
        ]
        for row in rows {
            #expect(SessionNaming.sanitizedZone(row.typed) == row.expected, "\"\(row.typed)\"")
        }
    }

    @Test func fileNamesMatchTheLayout() {
        #expect(SessionLayout.imagePath(0) == "images/000000.jpg")
        #expect(SessionLayout.depthPath(42) == "depth/000042.png")
        #expect(SessionLayout.confidencePath(123456) == "confidence/123456.png")
        #expect(SessionLayout.videoFile(.wide) == "video_wide.mov")
        #expect(SessionLayout.videoFile(.ultrawide) == "video_ultrawide.mov")
        #expect(SessionLayout.videoFramesCSV(.wide) == "video_wide_frames.csv")
        #expect(SessionLayout.videoFramesCSV(.ultrawide) == "video_ultrawide_frames.csv")
    }

    // MARK: CSV rows

    @Test func csvRows() {
        #expect(CSVFormat.trailHeader == "t,x,y,z,yaw_deg,tracking")
        let trail = TrailSample(t: 81234.5, x: 1.23456, y: -0.5, z: 10, yawDeg: -90.126, tracking: "limited:excessive_motion")
        #expect(CSVFormat.row(trail) == "81234.500000,1.2346,-0.5000,10.0000,-90.13,limited:excessive_motion")

        #expect(CSVFormat.videoFramesHeader == "frame_index,pts_s")
        #expect(CSVFormat.videoFrameRow(frameIndex: 7, ptsSeconds: 0.2333333) == "7,0.233333")

        #expect(CSVFormat.motionHeader == "t,qx,qy,qz,qw,gx,gy,gz,ax,ay,az")
        let motion = MotionSample(t: 100.25, attitude: [0, 0, 0, 1], rotationRate: [0.1, -0.2, 0.3], acceleration: [0, 0, -1])
        let row = CSVFormat.row(motion)
        #expect(row == "100.250000,0.000000,0.000000,0.000000,1.000000,0.100000,-0.200000,0.300000,0.000000,0.000000,-1.000000")
        #expect(row.split(separator: ",").count == CSVFormat.motionHeader.split(separator: ",").count)
    }

    @Test func thermalLevelsAreOrdered() {
        #expect(ThermalLevel.nominal < .fair && ThermalLevel.fair < .serious && ThermalLevel.serious < .critical)
        #expect([ThermalLevel.fair, .critical, .nominal].max() == .critical)
    }
}
