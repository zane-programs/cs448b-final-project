import CaptureCore
import Foundation
import Testing
import simd

/// True when two numbers agree to within `tolerance`.
private func close(_ a: Double, _ b: Double, tolerance: Double = 1e-9) -> Bool {
    abs(a - b) <= tolerance
}

@Suite struct PoseMathTests {

    // MARK: agents/capture-tooling.md §1.4 test vectors (the same table is in the pipeline's test_poses.py)

    @Test func specProjectionVectors() {
        let K = Intrinsics(fx: 1000, fy: 1000, cx: 960, cy: 540)   // a 1920x1080 image
        let pose = makePose(centre: SIMD3(1, 1.5, 2))              // R_wc = I: looking along world -Z

        let visible: [(world: SIMD3<Double>, u: Double, v: Double)] = [
            (SIMD3(1.0, 1.5, 0), 960, 540),    // straight ahead: the principal point
            (SIMD3(1.2, 1.5, 0), 1060, 540),   // world +X appears to the right
            (SIMD3(1.0, 1.7, 0), 960, 440),    // world up appears as image up (smaller v)
        ]
        for row in visible {
            let pixel = PoseMath.project(row.world, T_world_cam: pose, K: K)
            #expect(pixel != nil, "point \(row.world) should be visible")
            if let pixel {
                #expect(close(pixel.u, row.u) && close(pixel.v, row.v), "point \(row.world) projected to \(pixel)")
            }
        }

        // Behind the camera: rejected, not mirrored through the centre.
        #expect(PoseMath.project(SIMD3(1, 1.5, 4), T_world_cam: pose, K: K) == nil)
    }

    // MARK: ARKit -> OpenCV with a camera that is not axis-aligned

    @Test func openCVConversionForATurnedCamera() {
        // Turned 90° to the left: looking along world -X, with world -Z on its right.
        let pose = makePose(centre: SIMD3(2, 0, 0), yawDeg: 90)
        let (R_cw, t_cw) = PoseMath.worldToCameraOpenCV(pose)
        func inCamera(_ p: SIMD3<Double>) -> SIMD3<Double> { R_cw * p + t_cw }

        // OpenCV camera: +X right, +Y down, +Z forward.
        let ahead = inCamera(SIMD3(-3, 0, 0))    // 5 m in front
        let above = inCamera(SIMD3(-3, 1, 0))    // and 1 m up
        let right = inCamera(SIMD3(-3, 0, -1))   // and 1 m to the camera's right
        #expect(simd_distance(ahead, SIMD3(0, 0, 5)) < 1e-9)
        #expect(simd_distance(above, SIMD3(0, -1, 5)) < 1e-9)
        #expect(simd_distance(right, SIMD3(1, 0, 5)) < 1e-9)

        // Still a proper rotation (no mirror): determinant +1.
        #expect(close(R_cw.determinant, 1))
        // And the camera centre maps to the origin of camera space.
        #expect(simd_length(inCamera(SIMD3(2, 0, 0))) < 1e-9)
    }

    // MARK: Row-major files vs column-major simd

    @Test func rowMajorPutsTranslationInTheLastColumn() throws {
        let pose = makePose(centre: SIMD3(1, 2, 3), yawDeg: 90)
        let a = PoseMath.rowMajor(pose)
        #expect(a.count == 16)
        #expect([a[3], a[7], a[11]] == [1, 2, 3])
        #expect(Array(a[12...15]) == [0, 0, 0, 1])
        // Yaw +90° sends the camera's X axis (first COLUMN of R) to world -Z,
        // so the first column read down the rows is (0, 0, -1).
        #expect(close(a[0], 0) && close(a[4], 0) && close(a[8], -1))

        let back = try #require(PoseMath.pose(rowMajor: a))
        #expect(back == pose)
        #expect(PoseMath.pose(rowMajor: [1, 2, 3]) == nil)
    }

    @Test func floatPoseConvertsExactly() {
        var m = matrix_identity_float4x4
        m.columns.3 = SIMD4<Float>(0.25, -1.5, 3, 1)
        m.columns.0 = SIMD4<Float>(0, 0, -1, 0)
        let pose = PoseMath.pose(m)
        #expect(PoseMath.centre(pose) == SIMD3(0.25, -1.5, 3))
        #expect(PoseMath.rotation(pose).columns.0 == SIMD3(0, 0, -1))
    }

    @Test func intrinsicsFromARKitMatrix() {
        // ARKit's 3x3 intrinsics matrix is stored by column; cx and cy are in the third column.
        let m = simd_float3x3(columns: (SIMD3<Float>(1400, 0, 0), SIMD3<Float>(0, 1410, 0), SIMD3<Float>(960, 540, 1)))
        #expect(Intrinsics(arkitMatrix: m).array == [1400, 1410, 960, 540])
    }

    // MARK: Heading

    @Test func yawTable() {
        let rows: [(pose: Pose, expected: Double, what: String)] = [
            (makePose(), 0, "identity looks along -Z"),
            (makePose(yawDeg: 90), 90, "a left turn is positive"),
            (makePose(yawDeg: -45), -45, "a right turn is negative"),
            (makePose(yawDeg: 180), 180, "facing backwards"),
            (makePose(yawDeg: 60, pitchDeg: 30), 60, "tilting up does not change the heading"),
            (makePose(yawDeg: 60, pitchDeg: -40, rollDeg: 25), 60, "nor does rolling the phone"),
            (makePose(centre: SIMD3(5, 1, -2), yawDeg: -120), -120, "position does not matter"),
            (makePose(pitchDeg: -90), 0, "straight down has no heading; reported as 0"),
        ]
        for row in rows {
            #expect(close(PoseMath.yawDegrees(row.pose), row.expected, tolerance: 1e-6), "\(row.what)")
        }
    }

    // MARK: Motion between two poses

    @Test func translationAndRotationBetweenPoses() {
        let a = makePose(centre: SIMD3(0, 1, 0))
        #expect(close(PoseMath.translation(from: a, to: makePose(centre: SIMD3(3, 1, 4))), 5))
        #expect(close(PoseMath.rotationDegrees(from: a, to: a), 0, tolerance: 1e-6))
        #expect(close(PoseMath.rotationDegrees(from: makePose(yawDeg: 10), to: makePose(yawDeg: 25)), 15, tolerance: 1e-6))
        #expect(close(PoseMath.rotationDegrees(from: makePose(yawDeg: 170), to: makePose(yawDeg: -170)), 20, tolerance: 1e-6))
        #expect(close(PoseMath.rotationDegrees(from: makePose(pitchDeg: -5), to: makePose(pitchDeg: 7)), 12, tolerance: 1e-6))
        // (acos is steep near 180°, so this one gets a looser tolerance.)
        #expect(close(PoseMath.rotationDegrees(from: makePose(), to: makePose(yawDeg: 180)), 180, tolerance: 1e-4))
    }

    @Test func speedsBetweenTimedPoses() {
        let a = makePose(centre: SIMD3(0, 0, 0))
        let b = makePose(centre: SIMD3(0.4, 0, 0), yawDeg: 9)
        let s = PoseMath.speeds(from: a, at: 10.0, to: b, at: 10.5)
        #expect(close(s.linear, 0.8) && close(s.angular, 18, tolerance: 1e-6))
        // Time not advancing gives zeros, not a division by zero.
        let stuck = PoseMath.speeds(from: a, at: 10, to: b, at: 10)
        #expect(stuck.linear == 0 && stuck.angular == 0)
    }

    // MARK: MotionEstimator (speed over the last ~0.2 s)

    @Test func estimatorReportsSteadySpeed() {
        var estimator = MotionEstimator()
        var last = (linear: -1.0, angular: -1.0)
        for frame in 0...30 {   // one second at 30 Hz, walking at 0.4 m/s and turning at 20°/s
            let t = Double(frame) / 30
            last = estimator.add(t: t, pose: makePose(centre: SIMD3(0.4 * t, 0, 0), yawDeg: 20 * t))
            if frame == 0 {
                #expect(last.linear == 0 && last.angular == 0, "nothing to compare the first frame with")
            }
        }
        #expect(close(last.linear, 0.4, tolerance: 1e-6))
        #expect(close(last.angular, 20, tolerance: 1e-6))
    }

    @Test func estimatorAveragesOverItsWindow() {
        // Standing still, then ARKit's pose jumps 3 cm in a single frame (tracking jitter).
        // Frame to frame that is 0.9 m/s; over the 0.2 s window it is 0.15 m/s.
        var estimator = MotionEstimator(window: 0.2)
        for frame in 0..<12 {
            _ = estimator.add(t: Double(frame) / 30, pose: makePose())
        }
        let jump = estimator.add(t: 12.0 / 30, pose: makePose(centre: SIMD3(0.03, 0, 0)))
        #expect(close(jump.linear, 0.15, tolerance: 1e-6))
    }

    @Test func estimatorStartsAgainWhenTimeGoesBackwards() {
        var estimator = MotionEstimator()
        _ = estimator.add(t: 100, pose: makePose())
        _ = estimator.add(t: 100.1, pose: makePose(centre: SIMD3(1, 0, 0)))
        // A restarted AR session has a new origin; comparing across the restart would be meaningless.
        let afterRestart = estimator.add(t: 5, pose: makePose(centre: SIMD3(9, 9, 9)))
        #expect(afterRestart.linear == 0 && afterRestart.angular == 0)
    }
}
