import CaptureCore
import Testing
import simd

@Suite struct FrameGateTests {

    /// One row of the table: what happened since the last kept frame, and what the gate should say.
    struct Case: Sendable {
        var what: String
        var trackingIsNormal = true
        var hasLastKept = true
        var secondsSinceLastKept = 1.0
        var movedM = 0.0
        var turnedDeg = 0.0
        var speedMS = 0.0
        var angularDegS = 0.0
        var expected: GateDecision
    }

    static let table: [Case] = [
        Case(what: "first frame of a clip", hasLastKept: false, expected: .keep),
        Case(what: "first frame, but tracking is limited", trackingIsNormal: false, hasLastKept: false, expected: .skip(.tracking)),
        Case(what: "first frame, but swinging the phone", hasLastKept: false, angularDegS: 90, expected: .skip(.tooFast)),

        Case(what: "standing still", expected: .skip(.notMovedEnough)),
        Case(what: "slow walk, 0.2 m on", secondsSinceLastKept: 0.5, movedM: 0.2, speedMS: 0.4, expected: .keep),
        Case(what: "slow walk, only 0.1 m on", secondsSinceLastKept: 0.25, movedM: 0.1, speedMS: 0.4, expected: .skip(.notMovedEnough)),
        Case(what: "turned 10° on the spot", turnedDeg: 10, angularDegS: 20, expected: .keep),
        Case(what: "turned only 5° on the spot", turnedDeg: 5, angularDegS: 20, expected: .skip(.notMovedEnough)),
        Case(what: "small move and small turn do not add up", movedM: 0.1, turnedDeg: 5, expected: .skip(.notMovedEnough)),

        Case(what: "moved far enough, but too soon", secondsSinceLastKept: 0.1, movedM: 0.3, speedMS: 0.6, expected: .skip(.tooSoon)),
        Case(what: "exactly the minimum interval is allowed", secondsSinceLastKept: 0.2, movedM: 0.16, speedMS: 0.8, expected: .keep),

        Case(what: "fast walk", secondsSinceLastKept: 0.5, movedM: 0.6, speedMS: 1.2, expected: .skip(.tooFast)),
        Case(what: "fast pan", secondsSinceLastKept: 0.5, turnedDeg: 30, angularDegS: 60, expected: .skip(.tooFast)),
        Case(what: "exactly the speed limits are allowed", movedM: 0.5, speedMS: 0.8, angularDegS: 45, expected: .keep),
        Case(what: "fast, but not far enough to matter yet", secondsSinceLastKept: 0.3, movedM: 0.05, speedMS: 1.5, expected: .skip(.notMovedEnough)),

        Case(what: "limited tracking beats everything else", trackingIsNormal: false, movedM: 0.5, speedMS: 0.4, expected: .skip(.tracking)),
    ]

    @Test func decisionTable() {
        for c in Self.table {
            let lastKeptPose = makePose(centre: SIMD3(2, 1, -3), yawDeg: 40)
            let now = makePose(centre: SIMD3(2 + c.movedM, 1, -3), yawDeg: 40 + c.turnedDeg)
            let input = GateInput(trackingIsNormal: c.trackingIsNormal, t: 50 + c.secondsSinceLastKept, pose: now,
                                  speedMS: c.speedMS, angularDegS: c.angularDegS,
                                  lastKept: c.hasLastKept ? (t: 50, pose: lastKeptPose) : nil)
            #expect(FrameGate.decide(input) == c.expected, "\(c.what)")
        }
    }

    @Test func thresholdsComeFromTheParameters() {
        var relaxed = GatingParameters()
        relaxed.minTranslationM = 0.05
        relaxed.maxSpeedMS = 2.0
        let input = GateInput(trackingIsNormal: true, t: 1, pose: makePose(centre: SIMD3(0.1, 0, 0)),
                              speedMS: 1.5, angularDegS: 0, lastKept: (t: 0, pose: makePose()))
        #expect(FrameGate.decide(input) == .skip(.notMovedEnough))
        #expect(FrameGate.decide(input, relaxed) == .keep)
    }

    // MARK: The gate and the motion estimator together, on simulated 30 Hz walks

    /// Feeds `seconds` of a straight walk at `speedMS` through MotionEstimator and FrameGate the
    /// way ARKitRecorder does, and counts the decisions.
    private func simulateWalk(speedMS: Double, seconds: Double) -> (kept: Int, tooFast: Int) {
        var estimator = MotionEstimator()
        var lastKept: (t: Double, pose: Pose)?
        var kept = 0, tooFast = 0
        for frame in 0...Int(seconds * 30) {
            let t = Double(frame) / 30
            let pose = makePose(centre: SIMD3(speedMS * t, 1.5, 0))
            let speed = estimator.add(t: t, pose: pose)
            let input = GateInput(trackingIsNormal: true, t: t, pose: pose,
                                  speedMS: speed.linear, angularDegS: speed.angular, lastKept: lastKept)
            switch FrameGate.decide(input) {
            case .keep:
                kept += 1
                lastKept = (t, pose)
            case .skip(.tooFast):
                tooFast += 1
            case .skip:
                break
            }
        }
        return (kept, tooFast)
    }

    @Test func slowWalkKeepsAboutTwoAndAHalfFramesPerSecond() {
        // §2.2: "at a 0.4 m/s walk this keeps about 2.5 frames/s". 0.15 m takes 0.375 s, which at
        // 30 Hz rounds up to 12 frames = 0.4 s. Ten seconds: frames 0, 12, 24, ... 300.
        let result = simulateWalk(speedMS: 0.4, seconds: 10)
        #expect(result.kept == 26)
        #expect(result.tooFast == 0)
    }

    @Test func standingStillKeepsOnlyTheFirstFrame() {
        let result = simulateWalk(speedMS: 0, seconds: 10)
        #expect(result.kept == 1)
        #expect(result.tooFast == 0)
    }

    @Test func runningKeepsNothingAfterTheFirstFrameAndCountsTheLoss() {
        let result = simulateWalk(speedMS: 1.5, seconds: 5)
        #expect(result.kept == 1)       // the first frame has no speed estimate yet
        #expect(result.tooFast > 100)   // nearly every later frame would have been kept if it were sharp
    }
}
