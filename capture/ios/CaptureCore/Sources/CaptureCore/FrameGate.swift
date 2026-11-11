// FrameGate.swift
//
// Which ARKit frames are worth saving (agents/capture-tooling.md §2.2). ARKit delivers 30 frames a
// second; a splat needs views that differ from each other and are not motion-blurred. The gate is
// a pure function of numbers so it can be tested as a table.

import Foundation

/// The thresholds, written into `session.json` under `arkit.gating`.
public struct GatingParameters: Codable, Equatable, Sendable {
    public var minTranslationM = 0.15   // keep once the camera has moved this far since the last kept frame...
    public var minRotationDeg = 7.0     // ...or turned this much
    public var minIntervalS = 0.2       // but never more often than this
    public var maxSpeedMS = 0.8         // faster than this and the frame is likely blurred
    public var maxAngularDegS = 45.0

    public init() {}

    enum CodingKeys: String, CodingKey {
        case minTranslationM = "min_translation_m"
        case minRotationDeg = "min_rotation_deg"
        case minIntervalS = "min_interval_s"
        case maxSpeedMS = "max_speed_m_s"
        case maxAngularDegS = "max_angular_deg_s"
    }
}

public enum SkipReason: Equatable, Sendable {
    case tracking         // ARKit tracking is not `.normal`, so the pose cannot be trusted
    case tooSoon          // less than `minIntervalS` since the last kept frame
    case notMovedEnough   // would duplicate the last kept frame
    case tooFast          // has moved enough, but is moving too fast to be sharp
}

public enum GateDecision: Equatable, Sendable {
    case keep
    case skip(SkipReason)
}

public struct GateInput: Sendable {
    public var trackingIsNormal: Bool
    public var t: Double                 // this frame's timestamp, seconds
    public var pose: Pose                // this frame's camera -> world pose
    public var speedMS: Double           // from MotionEstimator, over the last ~0.2 s
    public var angularDegS: Double
    public var lastKept: (t: Double, pose: Pose)?   // nil before the first kept frame of a clip

    public init(trackingIsNormal: Bool, t: Double, pose: Pose, speedMS: Double, angularDegS: Double,
                lastKept: (t: Double, pose: Pose)?) {
        self.trackingIsNormal = trackingIsNormal
        self.t = t
        self.pose = pose
        self.speedMS = speedMS
        self.angularDegS = angularDegS
        self.lastKept = lastKept
    }
}

public enum FrameGate {
    /// The checks run in this order, and the first one that fails is the reported reason.
    /// The order matters for the counters: a frame is only counted as "too fast" when it would
    /// otherwise have been kept, so `skipped_motion` counts lost views, not every fast frame.
    public static func decide(_ f: GateInput, _ p: GatingParameters = GatingParameters()) -> GateDecision {
        guard f.trackingIsNormal else { return .skip(.tracking) }

        if let last = f.lastKept {
            guard f.t - last.t >= p.minIntervalS else { return .skip(.tooSoon) }
            let moved = PoseMath.translation(from: last.pose, to: f.pose) >= p.minTranslationM
            let turned = PoseMath.rotationDegrees(from: last.pose, to: f.pose) >= p.minRotationDeg
            guard moved || turned else { return .skip(.notMovedEnough) }
        }

        guard f.speedMS <= p.maxSpeedMS && f.angularDegS <= p.maxAngularDegS else { return .skip(.tooFast) }
        return .keep
    }
}
