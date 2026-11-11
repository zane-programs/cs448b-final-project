// The cross-lane contract test (agents/capture-tooling.md §2.8, item 3).
//
// A simulated 1.5 s walk through a synthetic room is pushed through the same code the app uses
// (MotionEstimator -> FrameGate -> ImageFiles -> SessionWriter). The resulting session folder is
// checked in at tools/capture/pipeline/tests/fixtures/fake_arkit_session/, where the pipeline's tests
// read it.
//
// `swift test` checks that the checked-in fixture is still what the code writes.
// `AFDC_WRITE_FIXTURE=1 swift test` rewrites the fixture (do this after changing the format).

import CaptureCore
import CoreGraphics
import Foundation
import ImageIO
import Testing
import simd

// MARK: - The synthetic room

/// Two infinite planes in the ARKit world (+Y up, metres): a wall facing the camera and a floor.
/// Both carry a 0.25 m checkerboard, and the wall has one red disc as a landmark.
enum FakeScene {
    static let wallZ = -3.0      // the wall is the plane z = -3
    static let floorY = -1.4     // the floor is the plane y = -1.4 (the camera starts at the origin, 1.4 m up)
    static let landmark = SIMD3<Double>(0.5, -0.4, -3.0)
    static let landmarkRadius = 0.3

    static let imageWidth = 480, imageHeight = 270   // 16:9 like ARKit's 4K format, at an eighth of its size
    static let K = Intrinsics(fx: 360, fy: 360, cx: 237, cy: 138)   // principal point deliberately off-centre
    static let depthWidth = 256, depthHeight = 144

    /// Intrinsics of the depth image: it covers the same field of view as the colour image, so K is
    /// scaled by the ratio of the two sizes.
    static var depthK: Intrinsics {
        let sx = Double(depthWidth) / Double(imageWidth), sy = Double(depthHeight) / Double(imageHeight)
        return Intrinsics(fx: K.fx * sx, fy: K.fy * sy, cx: K.cx * sx, cy: K.cy * sy)
    }

    enum Surface { case wall, floor }
    struct Hit {
        var surface: Surface
        var x: Double, y: Double, z: Double   // world coordinates of the point that was hit
        var depth: Double                     // distance along the camera's view axis, metres (what LiDAR depth maps store)
    }

    /// One camera pose prepared for ray casting. Plain numbers rather than simd vectors: this runs
    /// for every pixel, and simd arithmetic is slow in an unoptimised test build.
    struct Camera {
        let K: Intrinsics
        let r: [Double]                          // R_wc, the pose's rotation, as 9 numbers in row-major order
        let cx: Double, cy: Double, cz: Double   // the camera centre in the world

        init(pose: Pose, K: Intrinsics) {
            let a = PoseMath.rowMajor(pose)
            self.K = K
            r = [a[0], a[1], a[2], a[4], a[5], a[6], a[8], a[9], a[10]]
            (cx, cy, cz) = (a[3], a[7], a[11])
        }

        /// What pixel (u, v) sees: the nearer of the two planes.
        func cast(u: Double, v: Double) -> Hit? {
            // The ray through the pixel in ARKit camera space, scaled to reach 1 m along the view
            // axis: +u is camera +X, +v is camera -Y, and the camera looks along -Z.
            let dx = (u - K.cx) / K.fx, dy = -(v - K.cy) / K.fy, dz = -1.0
            // The same ray in the world: R_wc times the camera-space ray.
            let wx = r[0] * dx + r[1] * dy + r[2] * dz
            let wy = r[3] * dx + r[4] * dy + r[5] * dz
            let wz = r[6] * dx + r[7] * dy + r[8] * dz
            // Because the camera-space ray has z = -1, the ray parameter s IS the depth along the view axis.
            let toWall = wz < 0 ? (wallZ - cz) / wz : -1
            let toFloor = wy < 0 ? (floorY - cy) / wy : -1
            let s: Double, surface: Surface
            if toFloor > 0 && (toWall <= 0 || toFloor < toWall) {
                (s, surface) = (toFloor, .floor)
            } else if toWall > 0 {
                (s, surface) = (toWall, .wall)
            } else {
                return nil
            }
            return Hit(surface: surface, x: cx + s * wx, y: cy + s * wy, z: cz + s * wz, depth: s)
        }
    }

    static func colour(of hit: Hit) -> (r: UInt8, g: UInt8, b: UInt8) {
        func isEvenSquare(_ a: Double, _ b: Double) -> Bool {
            (Int((a / 0.25).rounded(.down)) + Int((b / 0.25).rounded(.down))) & 1 == 0
        }
        switch hit.surface {
        case .wall:
            let dx = hit.x - landmark.x, dy = hit.y - landmark.y
            if dx * dx + dy * dy < landmarkRadius * landmarkRadius { return (220, 40, 40) }
            return isEvenSquare(hit.x, hit.y) ? (205, 205, 210) : (70, 90, 140)
        case .floor:
            return isEvenSquare(hit.x, hit.z) ? (190, 170, 140) : (110, 85, 60)
        }
    }

    static func renderImage(pose: Pose) -> CGImage {
        var rgba = [UInt8](repeating: 255, count: imageWidth * imageHeight * 4)
        let camera = Camera(pose: pose, K: K)
        for v in 0..<imageHeight {
            for u in 0..<imageWidth {
                let c = camera.cast(u: Double(u), v: Double(v)).map { colour(of: $0) } ?? (r: 0, g: 0, b: 0)
                let at = (v * imageWidth + u) * 4
                rgba[at] = c.r
                rgba[at + 1] = c.g
                rgba[at + 2] = c.b
            }
        }
        return CGImage(width: imageWidth, height: imageHeight, bitsPerComponent: 8, bitsPerPixel: 32,
                       bytesPerRow: imageWidth * 4, space: CGColorSpace(name: CGColorSpace.sRGB)!,
                       bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.noneSkipLast.rawValue),
                       provider: CGDataProvider(data: Data(rgba) as CFData)!, decode: nil,
                       shouldInterpolate: false, intent: .defaultIntent)!
    }

    /// A LiDAR-like depth map (Float32 metres) and its confidence map.
    /// - The top-left 8x8 block has no return (NaN), as LiDAR has on shiny or very dark surfaces.
    /// - Confidence is 0 in a 4-pixel border and in that block, 2 on the wall, 1 on the floor.
    static func renderDepth(pose: Pose) -> (metres: [Float], confidence: [UInt8]) {
        var metres: [Float] = [], confidence: [UInt8] = []
        let camera = Camera(pose: pose, K: depthK)
        for j in 0..<depthHeight {
            for i in 0..<depthWidth {
                let hit = (i < 8 && j < 8) ? nil : camera.cast(u: Double(i), v: Double(j))
                let onBorder = i < 4 || j < 4 || i >= depthWidth - 4 || j >= depthHeight - 4
                metres.append(hit.map { Float($0.depth) } ?? .nan)
                confidence.append(hit == nil || onBorder ? 0 : (hit?.surface == .wall ? 2 : 1))
            }
        }
        return (metres, confidence)
    }

    // MARK: The walk

    static let frameRate = 30.0
    static let frameCount = 46         // 1.5 s
    static let startTime = 1000.0      // host-clock seconds, like ARFrame.timestamp

    /// Numbers are rounded before use so the fixture's text files do not depend on the last bit of
    /// a particular machine's sin() and cos().
    /// (Adding 0 turns a rounded "-0" into a plain 0.)
    static func rounded(_ x: Double, places: Double = 1e9) -> Double { (x * places).rounded() / places + 0 }

    static func time(ofFrame k: Int) -> Double {
        rounded(startTime + Double(k) / frameRate, places: 1e6)
    }

    /// The camera starts tilted 15° down (so it sees the floor) and moves along an arc of radius
    /// 0.15 m to its right and backwards, rising slowly, while turning right at 12°/s and tilting
    /// further down at 4°/s. The curve matters: three camera centres on a straight line would not
    /// pin down a similarity transform in align.py.
    static func pose(ofFrame k: Int) -> Pose {
        let seconds = Double(k) / frameRate
        let angle = 1.4 * seconds
        let centre = SIMD3(0.15 * sin(angle), 0.03 * angle, 0.15 * (1 - cos(angle)))
        let exact = makePose(centre: centre, yawDeg: -12 * seconds, pitchDeg: -15 - 4 * seconds)
        return PoseMath.pose(rowMajor: PoseMath.rowMajor(exact).map { rounded($0) })!
    }
}

// MARK: - Writing the session

private let fixtureFolder = URL(fileURLWithPath: #filePath)   // tools/capture/ios/CaptureCore/Tests/CaptureCoreTests/<this file>
    .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()   // tools/capture/ios/CaptureCore
    .deletingLastPathComponent().deletingLastPathComponent()                               // tools/capture
    .appendingPathComponent("pipeline/tests/fixtures/fake_arkit_session", isDirectory: true)

/// Runs the simulated walk through the gate and the writer. Returns the finished session folder.
private func writeFakeSession(into root: URL) throws -> URL {
    let start = try Date("2026-11-12T06:14:03Z", strategy: .iso8601)
    let lock = CameraLockValues(exposureDurationS: 0.008333, iso: 640, wbGains: [2.01, 1.0, 1.73],
                                wbTemperatureK: 3600, wbTint: 0, lensPosition: 0.82,
                                geometricDistortionCorrection: true)
    var info = SessionInfo(
        sessionID: SessionNaming.sessionID(start: start, zone: "fixture", mode: .arkit),
        mode: .arkit, zone: "fixture",
        note: "SYNTHETIC fixture written by CaptureCore's FakeARKitSessionTests, not a real capture. "
            + "Scene in the ARKit world: wall = plane z=-3, floor = plane y=-1.4, red disc of radius 0.3 on the wall "
            + "centred at (0.5, -0.4, -3). Depth is distance along the view axis; depth pixel (i, j) looks along the "
            + "ray of K scaled by (depth_w / w, depth_h / h).",
        appVersion: "1.0 (1)", device: DeviceInfo(model: "iPhone16,2", systemVersion: "26.0"),
        startedAtUTC: SessionNaming.utcTimestamp(start), cameraLock: CameraLocks(wide: lock),
        arkit: ARKitInfo(worldID: "6F1C0E0A-0000-4000-8000-000000000001",
                         videoFormat: VideoFormatInfo(width: FakeScene.imageWidth, height: FakeScene.imageHeight, fps: 30),
                         depthSemantic: "sceneDepth"),
        dualLens: nil)

    let writer = try SessionWriter(sessionsRoot: root, info: info) { message in
        Issue.record("writer error: \(message)")
    }
    writer.appendEvent(EventRecord(t: 990.0, event: "lock_applied", detail: "wide 1/120 ISO 640"))
    writer.appendEvent(EventRecord(t: FakeScene.startTime, event: "session_start", detail: info.sessionID))

    // The same per-frame steps as ARKitRecorder: speed, trail sample at 10 Hz, gate, hand-off.
    var estimator = MotionEstimator()
    var lastKept: (t: Double, pose: Pose)?
    let sharpness = [183.2, 175.6, 190.1]   // stand-in values; the app measures this from the image
    for k in 0..<FakeScene.frameCount {
        let t = FakeScene.time(ofFrame: k)
        let pose = FakeScene.pose(ofFrame: k)
        let speed = estimator.add(t: t, pose: pose)
        info.counts.framesSeen += 1

        if k % 3 == 0 {
            let c = PoseMath.centre(pose)
            writer.appendTrail(TrailSample(t: t, x: c.x, y: c.y, z: c.z, yawDeg: PoseMath.yawDegrees(pose), tracking: "normal"))
        }

        let input = GateInput(trackingIsNormal: true, t: t, pose: pose, speedMS: speed.linear,
                              angularDegS: speed.angular, lastKept: lastKept)
        guard FrameGate.decide(input) == .keep else { continue }
        lastKept = (t, pose)
        info.counts.framesKept += 1

        let accepted = writer.enqueueFrame { index in
            let (metres, confidence) = FakeScene.renderDepth(pose: pose)
            guard let jpeg = ImageFiles.jpeg(FakeScene.renderImage(pose: pose), quality: 0.9),
                  let depthPNG = ImageFiles.png16(ImageFiles.millimetres(fromMetres: metres),
                                                  width: FakeScene.depthWidth, height: FakeScene.depthHeight),
                  let confidencePNG = ImageFiles.png8(confidence, width: FakeScene.depthWidth, height: FakeScene.depthHeight)
            else { return nil }
            let record = FrameRecord(
                index: index, hasDepth: true, hasConfidence: true, t: t,
                w: FakeScene.imageWidth, h: FakeScene.imageHeight, K: FakeScene.K.array,
                T_world_cam: PoseMath.rowMajor(pose), tracking: "normal",
                exposureS: 0.008333, iso: 640, lensPosition: 0.82, wbGains: [2.01, 1.0, 1.73],
                exifExposureS: 0.008333, exifISO: 640,
                speedMS: FakeScene.rounded(speed.linear), angularDegS: FakeScene.rounded(speed.angular),
                sharpness: sharpness[index % sharpness.count])
            return EncodedFrame(record: record, jpeg: jpeg, depthPNG: depthPNG, confidencePNG: confidencePNG)
        }
        writer.waitUntilIdle()   // one frame at a time keeps the simulation independent of encoder speed
        #expect(accepted)
    }

    let endTime = FakeScene.time(ofFrame: FakeScene.frameCount)
    writer.appendEvent(EventRecord(t: endTime, event: "session_stop", detail: "user"))
    info.endedAtUTC = SessionNaming.utcTimestamp(start.addingTimeInterval(2))
    info.stopReason = .user
    let finished = DispatchSemaphore(value: 0)
    writer.finish(info) { finished.signal() }
    finished.wait()
    return writer.folder
}

// MARK: - Reading it back

private func relativeFilePaths(in folder: URL) throws -> [String] {
    let all = try FileManager.default.subpathsOfDirectory(atPath: folder.path)
    return all.filter { path in
        var isDirectory: ObjCBool = false
        FileManager.default.fileExists(atPath: folder.appendingPathComponent(path).path, isDirectory: &isDirectory)
        return !isDirectory.boolValue && !path.hasSuffix(".DS_Store")
    }.sorted()
}

/// Decodes a JPEG to 8-bit RGBA, row-major from the top-left.
private func decodeRGBA(jpeg url: URL) throws -> (width: Int, height: Int, rgba: [UInt8]) {
    let source = try #require(CGImageSourceCreateWithURL(url as CFURL, nil))
    let image = try #require(CGImageSourceCreateImageAtIndex(source, 0, nil))
    var rgba = [UInt8](repeating: 0, count: image.width * image.height * 4)
    try rgba.withUnsafeMutableBytes { buffer in
        let context = try #require(CGContext(data: buffer.baseAddress, width: image.width, height: image.height,
                                             bitsPerComponent: 8, bytesPerRow: image.width * 4,
                                             space: CGColorSpace(name: CGColorSpace.sRGB)!,
                                             bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue))
        context.draw(image, in: CGRect(x: 0, y: 0, width: image.width, height: image.height))
    }
    return (image.width, image.height, rgba)
}

@Suite struct FakeARKitSessionTests {

    @Test func fakeSessionIsGeometricallyConsistentAndMatchesTheCheckedInFixture() throws {
        let session = try writeFakeSession(into: makeTemporaryFolder())

        // --- Structure: what a reader of §1.1 expects to find ---
        #expect(try relativeFilePaths(in: session) == [
            "confidence/000000.png", "confidence/000001.png", "confidence/000002.png",
            "depth/000000.png", "depth/000001.png", "depth/000002.png",
            "events.jsonl", "frames.jsonl",
            "images/000000.jpg", "images/000001.jpg", "images/000002.jpg",
            "session.json", "trail.csv",
        ])
        let info = try SessionJSON.readSessionInfo(from: session.appendingPathComponent("session.json"))
        #expect(info.sessionID == "20261112T061403Z_fixture_arkit")
        #expect(info.counts.framesSeen == 46)
        #expect(info.counts.framesKept == 3)   // turning at ~12.6°/s passes the 7° threshold every 17 frames
        let frames = try SessionJSON.readLines(FrameRecord.self, from: session.appendingPathComponent("frames.jsonl"))
        #expect(frames.map(\.i) == [0, 1, 2])
        let trail = try String(contentsOf: session.appendingPathComponent("trail.csv"), encoding: .utf8).split(separator: "\n")
        #expect(trail.count == 1 + 16)         // header + 10 Hz for 1.5 s

        // --- Geometry: everything below uses only what is on disk plus the scene definition ---
        for frame in frames {
            let pose = try #require(PoseMath.pose(rowMajor: frame.T_world_cam))
            let K = Intrinsics(fx: frame.K[0], fy: frame.K[1], cx: frame.K[2], cy: frame.K[3])

            // Colour image: the landmark's centre projects (§1.4 conversion) onto a red pixel, and a
            // wall point 0.6 m to its left does not. A flipped axis or a transposed pose fails here.
            let image = try decodeRGBA(jpeg: session.appendingPathComponent(frame.image))
            #expect(image.width == frame.w && image.height == frame.h)
            func pixel(at world: SIMD3<Double>) throws -> (r: Int, g: Int, b: Int) {
                let p = try #require(PoseMath.project(world, T_world_cam: pose, K: K), "frame \(frame.i): \(world) is not in view")
                let u = Int(p.u.rounded()), v = Int(p.v.rounded())
                try #require(u >= 0 && u < image.width && v >= 0 && v < image.height, "frame \(frame.i): \(world) projects outside the image")
                let at = (v * image.width + u) * 4
                return (Int(image.rgba[at]), Int(image.rgba[at + 1]), Int(image.rgba[at + 2]))
            }
            let onLandmark = try pixel(at: FakeScene.landmark)
            #expect(onLandmark.r > 180 && onLandmark.g < 90 && onLandmark.b < 90, "frame \(frame.i): \(onLandmark)")
            let besideIt = try pixel(at: FakeScene.landmark - SIMD3(0.6, 0, 0))
            #expect(!(besideIt.r > 180 && besideIt.g < 90), "frame \(frame.i): \(besideIt)")

            // Depth: 16-bit millimetres. Lifting depth pixels back into the world with the scaled
            // intrinsics and the pose must land on the wall or the floor.
            let depth = try GrayPNG(Data(contentsOf: session.appendingPathComponent(try #require(frame.depth))))
            let confidence = try GrayPNG(Data(contentsOf: session.appendingPathComponent(try #require(frame.confidence))))
            #expect(depth.width == 256 && depth.height == 144 && depth.bitDepth == 16)
            #expect(confidence.width == 256 && confidence.height == 144 && confidence.bitDepth == 8)
            #expect(Set(confidence.samples) == [0, 1, 2])
            #expect(depth.samples[0] == 0 && confidence.samples[0] == 0, "the no-return block is stored as 0")

            let Kd = Intrinsics(fx: K.fx * Double(depth.width) / Double(frame.w), fy: K.fy * Double(depth.height) / Double(frame.h),
                                cx: K.cx * Double(depth.width) / Double(frame.w), cy: K.cy * Double(depth.height) / Double(frame.h))
            var worstError = 0.0
            for j in stride(from: 10, to: depth.height, by: 16) {
                for i in stride(from: 10, to: depth.width, by: 16) {
                    let metres = Double(depth.samples[j * depth.width + i]) / 1000
                    // Depth pixel (i, j) holding depth d is the camera-space point d * ((i - cx) / fx, -(j - cy) / fy, -1).
                    let inCamera = metres * SIMD3((Double(i) - Kd.cx) / Kd.fx, -(Double(j) - Kd.cy) / Kd.fy, -1)
                    let world = PoseMath.rotation(pose) * inCamera + PoseMath.centre(pose)
                    let level = confidence.samples[j * depth.width + i]
                    let distanceToSurface = level == 2 ? abs(world.z - FakeScene.wallZ) : abs(world.y - FakeScene.floorY)
                    #expect(level == 1 || level == 2)   // the sampled pixels avoid the border and the no-return block
                    worstError = max(worstError, distanceToSurface)
                }
            }
            #expect(worstError < 0.001, "frame \(frame.i): depth is \(worstError) m off its surface")
        }

        // The three camera centres are not on one line (see FakeScene.pose).
        let centres = frames.compactMap { PoseMath.pose(rowMajor: $0.T_world_cam) }.map(PoseMath.centre)
        let triangleArea = simd_length(simd_cross(centres[1] - centres[0], centres[2] - centres[0])) / 2
        #expect(triangleArea > 0.001)

        // --- The checked-in fixture ---
        if ProcessInfo.processInfo.environment["AFDC_WRITE_FIXTURE"] == "1" {
            try? FileManager.default.removeItem(at: fixtureFolder)
            try FileManager.default.createDirectory(at: fixtureFolder.deletingLastPathComponent(), withIntermediateDirectories: true)
            try FileManager.default.copyItem(at: session, to: fixtureFolder)
            return
        }
        try #require(FileManager.default.fileExists(atPath: fixtureFolder.path),
                     "fixture missing; run: AFDC_WRITE_FIXTURE=1 swift test")
        #expect(try relativeFilePaths(in: fixtureFolder) == relativeFilePaths(in: session))
        for path in try relativeFilePaths(in: session) {
            let fresh = session.appendingPathComponent(path), checkedIn = fixtureFolder.appendingPathComponent(path)
            guard FileManager.default.fileExists(atPath: checkedIn.path) else { continue }   // already reported above
            if path.hasSuffix(".jpg") {
                // JPEG bytes can differ between OS versions; the pixel dimensions cannot.
                let a = try decodeRGBA(jpeg: fresh), b = try decodeRGBA(jpeg: checkedIn)
                #expect(a.width == b.width && a.height == b.height, "\(path)")
            } else if path.hasSuffix(".png") {
                // PNG compression may differ too, but the decoded values must be identical.
                // (Identical bytes are the usual case and need no decoding.)
                let a = try Data(contentsOf: fresh), b = try Data(contentsOf: checkedIn)
                #expect(try a == b || GrayPNG(a) == GrayPNG(b), "\(path) differs from the fixture")
            } else {
                #expect(try Data(contentsOf: fresh) == Data(contentsOf: checkedIn),
                        "\(path) differs from the fixture; if the format changed on purpose, run: AFDC_WRITE_FIXTURE=1 swift test")
            }
        }
    }
}
