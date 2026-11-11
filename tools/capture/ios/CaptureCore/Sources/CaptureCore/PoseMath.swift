// PoseMath.swift
//
// The coordinate conventions of agents/capture-tooling.md §1.4, in one place. The pipeline's
// `poses.py` mirrors this file, and both pass the same test vectors.
//
// ARKit world (worldAlignment = .gravity): right-handed, metres, +Y up. The origin is where the
// device was when the session started; -Z is the initial camera heading projected onto the floor.
//
// ARKit camera space: +X along the device's long axis, from the top of the phone towards the
// charging port (to the right when the phone is held in landscape with its top on the left),
// +Y up in that orientation, +Z out of the screen towards the user. The back camera therefore
// looks along -Z.
//
// A pose `T_world_cam` (ARCamera.transform) maps camera coordinates to world coordinates:
//     p_world = T_world_cam * p_cam
// Its top-left 3x3 block is the rotation R_wc (columns = camera axes expressed in the world) and
// its last column is the camera centre c in the world.
//
// Images are stored in the sensor's native landscape orientation, never rotated. Pixel +u (right)
// goes with camera +X; pixel +v (down) goes with camera -Y. Intrinsics K = [fx, fy, cx, cy] are in
// pixels with the principal point measured from the top-left corner.
//
// simd note: `simd_double4x4` is stored and indexed by COLUMN (`m[column][row]`, `m.columns.3` is
// the translation). Files on disk use ROW-major order, so only `rowMajor` and `pose(rowMajor:)`
// below convert between the two.

import Foundation
import simd

/// Camera -> ARKit world, in metres. The same matrix as `ARCamera.transform`, in double precision.
public typealias Pose = simd_double4x4

/// Pinhole intrinsics in pixels.
public struct Intrinsics: Equatable, Sendable {
    public var fx: Double
    public var fy: Double
    public var cx: Double
    public var cy: Double

    public init(fx: Double, fy: Double, cx: Double, cy: Double) {
        self.fx = fx
        self.fy = fy
        self.cx = cx
        self.cy = cy
    }

    /// From `ARCamera.intrinsics`, which is the usual matrix
    ///     | fx  0  cx |
    ///     |  0 fy  cy |
    ///     |  0  0   1 |
    /// stored by column: cx and cy are in the THIRD column, `m[2][0]` and `m[2][1]`.
    public init(arkitMatrix m: simd_float3x3) {
        self.init(fx: Double(m[0][0]), fy: Double(m[1][1]), cx: Double(m[2][0]), cy: Double(m[2][1]))
    }

    /// `[fx, fy, cx, cy]`, the order used for `K` in `frames.jsonl`.
    public var array: [Double] { [fx, fy, cx, cy] }
}

public enum PoseMath {

    // MARK: Conversions between simd and files

    /// ARKit hands out single-precision matrices; all maths here is done in double.
    public static func pose(_ m: simd_float4x4) -> Pose {
        Pose(columns: (SIMD4<Double>(m.columns.0), SIMD4<Double>(m.columns.1),
                       SIMD4<Double>(m.columns.2), SIMD4<Double>(m.columns.3)))
    }

    /// The 16 numbers of `T_world_cam` in `frames.jsonl`: row 0 first, so the translation is at
    /// indices 3, 7 and 11.
    public static func rowMajor(_ m: Pose) -> [Double] {
        var out: [Double] = []
        for row in 0..<4 {
            for column in 0..<4 {
                out.append(m[column][row])
            }
        }
        return out
    }

    public static func pose(rowMajor a: [Double]) -> Pose? {
        guard a.count == 16 else { return nil }
        var m = Pose()
        for row in 0..<4 {
            for column in 0..<4 {
                m[column][row] = a[row * 4 + column]
            }
        }
        return m
    }

    // MARK: Parts of a pose

    /// Camera centre in the world, metres.
    public static func centre(_ T_world_cam: Pose) -> SIMD3<Double> {
        let t = T_world_cam.columns.3
        return SIMD3(t.x, t.y, t.z)
    }

    /// R_wc: columns are the camera's X, Y and Z axes expressed in world coordinates.
    public static func rotation(_ T_world_cam: Pose) -> simd_double3x3 {
        let c = T_world_cam.columns
        return simd_double3x3(columns: (SIMD3(c.0.x, c.0.y, c.0.z), SIMD3(c.1.x, c.1.y, c.1.z), SIMD3(c.2.x, c.2.y, c.2.z)))
    }

    /// Unit vector the camera looks along, in the world: the camera's -Z axis.
    public static func viewDirection(_ T_world_cam: Pose) -> SIMD3<Double> {
        -rotation(T_world_cam).columns.2
    }

    // MARK: ARKit -> COLMAP / OpenCV (§1.4)

    /// COLMAP and OpenCV use a camera that looks along +Z with +Y down, and store world -> camera.
    /// Flipping the camera's Y and Z axes (F = diag(1, -1, -1)) converts ARKit's camera to that one:
    ///
    ///     R_wc_cv = R_wc_arkit * F          columns = OpenCV camera axes in the world
    ///     R_cw    = R_wc_cv^T
    ///     t_cw    = -R_cw * c               c = camera centre in the world
    ///
    /// A world point p then has OpenCV camera coordinates `R_cw * p + t_cw`.
    public static func worldToCameraOpenCV(_ T_world_cam: Pose) -> (R_cw: simd_double3x3, t_cw: SIMD3<Double>) {
        let F = simd_double3x3(diagonal: SIMD3(1, -1, -1))
        let R_cw = (rotation(T_world_cam) * F).transpose
        return (R_cw, -(R_cw * centre(T_world_cam)))
    }

    /// Projects a world point into the image. Returns nil when the point is behind the camera
    /// (or on its plane), where a pinhole projection means nothing.
    public static func project(_ worldPoint: SIMD3<Double>, T_world_cam: Pose, K: Intrinsics) -> (u: Double, v: Double)? {
        let (R_cw, t_cw) = worldToCameraOpenCV(T_world_cam)
        let p = R_cw * worldPoint + t_cw   // OpenCV camera coordinates: +Z is depth in front of the camera
        guard p.z > 1e-9 else { return nil }
        return (K.fx * p.x / p.z + K.cx, K.fy * p.y / p.z + K.cy)
    }

    // MARK: Heading and motion

    /// Heading of the camera about the world's +Y axis, in degrees, in (-180, 180].
    /// 0 means looking along world -Z (the initial heading); positive is a turn to the LEFT
    /// (counter-clockwise seen from above), which is a right-handed rotation about +Y.
    ///
    /// The heading is the view direction projected onto the floor. When the camera points almost
    /// straight up or down that projection vanishes and the heading is not defined; 0 is returned.
    public static func yawDegrees(_ T_world_cam: Pose) -> Double {
        let d = viewDirection(T_world_cam)
        // A rotation by yaw θ about +Y turns the view direction (0, 0, -1) into (-sin θ, 0, -cos θ).
        guard d.x * d.x + d.z * d.z > 1e-12 else { return 0 }
        return atan2(-d.x, -d.z) * 180 / .pi
    }

    /// Distance between two camera centres, metres.
    public static func translation(from a: Pose, to b: Pose) -> Double {
        simd_distance(centre(a), centre(b))
    }

    /// Angle of the single rotation that takes orientation `a` to orientation `b`, degrees, 0...180.
    /// For a rotation matrix R, trace(R) = 1 + 2 cos(angle).
    public static func rotationDegrees(from a: Pose, to b: Pose) -> Double {
        let relative = rotation(a).transpose * rotation(b)
        let trace = relative[0][0] + relative[1][1] + relative[2][2]
        let cosAngle = max(-1, min(1, (trace - 1) / 2))   // clamp: rounding can push it just outside
        return acos(cosAngle) * 180 / .pi
    }

    /// Average linear speed (m/s) and angular speed (deg/s) between two timed poses.
    /// Returns zeros when the times do not advance.
    public static func speeds(from a: Pose, at ta: Double, to b: Pose, at tb: Double) -> (linear: Double, angular: Double) {
        let dt = tb - ta
        guard dt > 0 else { return (0, 0) }
        return (translation(from: a, to: b) / dt, rotationDegrees(from: a, to: b) / dt)
    }
}

/// Camera speed "over the last ~0.2 s" (§2.2): the newest pose is compared with the pose from about
/// one window ago, which smooths out single-frame jitter in ARKit's tracking.
public struct MotionEstimator: Sendable {
    public var window: Double
    private var samples: [(t: Double, pose: Pose)] = []

    public init(window: Double = 0.2) {
        self.window = window
    }

    /// Adds the newest pose and returns the speeds measured against the reference pose.
    /// The very first sample (and the first after a time jump backwards) returns zeros.
    public mutating func add(t: Double, pose: Pose) -> (linear: Double, angular: Double) {
        if let last = samples.last, t <= last.t {
            samples.removeAll()   // a restarted session: old samples are from another timeline
        }
        samples.append((t, pose))
        // Keep exactly one sample that is at least `window` old; it is the reference.
        // (The small epsilon absorbs rounding in the timestamps.)
        while samples.count > 1 && samples[1].t <= t - window + 1e-9 {
            samples.removeFirst()
        }
        let reference = samples[0]
        return PoseMath.speeds(from: reference.pose, at: reference.t, to: pose, at: t)
    }

    public mutating func reset() {
        samples.removeAll()
    }
}
