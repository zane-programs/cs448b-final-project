import CaptureCore
import Testing

@Suite struct ExposureMathTests {

    // A typical iPhone wide-camera format: shutter 1/50000 s ... 1/3 s, ISO 55 ... 2304.
    static let durationRange = (1.0 / 50000)...(1.0 / 3)
    static let isoRange = 55.0...2304.0

    @Test func isoScalingTable() {
        // (what auto-exposure chose) -> (what the lock at 1/120 s should use)
        let rows: [(autoDuration: Double, autoISO: Double, target: Double, iso: Double, atMax: Bool, atMin: Bool, what: String)] = [
            (1.0 / 60, 200, 1.0 / 120, 400, false, false, "half the time needs twice the ISO"),
            (1.0 / 120, 640, 1.0 / 120, 640, false, false, "already at the target: unchanged"),
            (1.0 / 240, 400, 1.0 / 120, 200, false, false, "twice the time needs half the ISO"),
            (1.0 / 30, 800, 1.0 / 120, 2304, true, false, "dim room: wants ISO 3200, clamps at the maximum"),
            (1.0 / 30, 800, 1.0 / 60, 1600, false, false, "the same room at the 1/60 s fallback fits"),
            (1.0 / 2000, 60, 1.0 / 120, 55, false, true, "sunlit: wants ISO 3.6, clamps at the minimum"),
        ]
        for row in rows {
            let lock = ExposureMath.lockedExposure(autoDurationS: row.autoDuration, autoISO: row.autoISO,
                                                   targetDurationS: row.target,
                                                   durationRange: Self.durationRange, isoRange: Self.isoRange)
            #expect(abs(lock.iso - row.iso) < 1e-6, "\(row.what): ISO \(lock.iso)")
            #expect(lock.durationS == row.target, "\(row.what)")
            #expect(lock.isoClampedAtMax == row.atMax, "\(row.what)")
            #expect(lock.isoClampedAtMin == row.atMin, "\(row.what)")
        }
    }

    @Test func brightnessIsPreservedWheneverNothingClamps() {
        // Brightness is proportional to shutter time x ISO.
        for (autoDuration, autoISO) in [(1.0 / 33, 125.0), (1.0 / 77, 900.0), (1.0 / 500, 300.0)] {
            let lock = ExposureMath.lockedExposure(autoDurationS: autoDuration, autoISO: autoISO,
                                                   targetDurationS: ExposureMath.targetShutterS,
                                                   durationRange: Self.durationRange, isoRange: Self.isoRange)
            #expect(!lock.isoClampedAtMax && !lock.isoClampedAtMin)
            #expect(abs(lock.durationS * lock.iso - autoDuration * autoISO) < 1e-9)
        }
    }

    @Test func aTargetOutsideTheFormatsShutterRangeIsClampedAndTheISOFollows() {
        // A format whose longest exposure is 1/240 s cannot do 1/120 s.
        let lock = ExposureMath.lockedExposure(autoDurationS: 1.0 / 240, autoISO: 800, targetDurationS: 1.0 / 120,
                                               durationRange: (1.0 / 8000)...(1.0 / 240), isoRange: Self.isoRange)
        #expect(lock.durationS == 1.0 / 240)
        #expect(abs(lock.iso - 800) < 1e-9)   // matched to the shutter time actually used, not to the target
    }

    @Test func relativeDifference() {
        #expect(abs(ExposureMath.relativeDifference(105, 100) - 0.05) < 1e-12)
        #expect(abs(ExposureMath.relativeDifference(95, 100) - 0.05) < 1e-12)
        #expect(ExposureMath.relativeDifference(0, 0) == 0)
        #expect(ExposureMath.relativeDifference(1, 0) == .infinity)
    }

    @Test func shutterLabels() {
        #expect(ExposureMath.shutterLabel(1.0 / 120) == "1/120")
        #expect(ExposureMath.shutterLabel(0.008333) == "1/120")   // as stored in session.json
        #expect(ExposureMath.shutterLabel(1.0 / 60) == "1/60")
        #expect(ExposureMath.shutterLabel(0.5) == "0.5 s")
        #expect(ExposureMath.shutterLabel(0) == "–")
    }
}
