import CaptureCore
import Testing

@Suite struct WarningsTests {

    // MARK: The individual rules, as tables

    @Test func tooFastRule() {
        let rows: [(speed: Double, angular: Double, expected: Bool)] = [
            (0.0, 0, false),
            (0.4, 12, false),     // a normal scanning walk
            (0.8, 45, false),     // exactly at both limits is still fine
            (0.81, 0, true),      // walking too fast
            (0.1, 46, true),      // panning too fast
            (2.0, 120, true),
        ]
        for row in rows {
            #expect(WarningRules.isTooFast(speedMS: row.speed, angularDegS: row.angular) == row.expected, "\(row)")
        }
    }

    @Test func lowLightRule() {
        let rows: [(iso: Double, maxISO: Double, expected: Bool)] = [
            (640, 2304, false),
            (2300, 2304, false),
            (2304, 2304, true),
            (2303.9, 2304, true),   // the camera reports floats; "at the maximum" has 0.1 % of slack
            (100, 0, false),        // no known maximum: stay quiet
        ]
        for row in rows {
            #expect(WarningRules.isLowLight(iso: row.iso, maxISO: row.maxISO) == row.expected, "\(row)")
        }
    }

    @Test func storageRule() {
        let GB: Int64 = 1_000_000_000
        let rows: [(free: Int64, expected: WarningRules.Severity)] = [
            (200 * GB, .ok),
            (20 * GB, .ok),        // "< 20 GB free warns"
            (20 * GB - 1, .warn),
            (5 * GB, .warn),       // "< 5 GB stops"
            (5 * GB - 1, .stop),
            (0, .stop),
        ]
        for row in rows {
            #expect(WarningRules.storage(freeBytes: row.free) == row.expected, "\(row.free) bytes free")
        }
    }

    @Test func thermalRule() {
        #expect(WarningRules.thermal(.nominal) == .ok)
        #expect(WarningRules.thermal(.fair) == .ok)
        #expect(WarningRules.thermal(.serious) == .warn)
        #expect(WarningRules.thermal(.critical) == .stop)
    }

    @Test func settingsDriftRule() {
        // Locked at 1/120 s, ISO 640.
        let rows: [(exposure: Double, iso: Double, expected: Bool)] = [
            (1.0 / 120, 640, false),
            (1.0 / 120, 660, false),    // ISO 3 % off
            (1.0 / 120, 680, true),     // ISO 6 % off
            (1.0 / 120, 600, true),     // 6 % off downwards
            (1.0 / 100, 640, true),     // shutter 20 % off: auto-exposure has taken over
            (1.0 / 118, 640, false),    // shutter 1.7 % off: EXIF rounding
        ]
        for row in rows {
            let check = ExposureCheck(lockedExposureS: 1.0 / 120, lockedISO: 640,
                                      observedExposureS: row.exposure, observedISO: row.iso)
            #expect(WarningRules.hasDrift(check) == row.expected, "\(row)")
        }
    }

    @Test func stopReasonRule() {
        let GB: Int64 = 1_000_000_000
        #expect(WarningRules.stopReason(freeBytes: 100 * GB, thermal: .nominal) == nil)
        #expect(WarningRules.stopReason(freeBytes: 10 * GB, thermal: .serious) == nil)   // warnings only
        #expect(WarningRules.stopReason(freeBytes: 4 * GB, thermal: .nominal) == .storageLow)
        #expect(WarningRules.stopReason(freeBytes: 100 * GB, thermal: .critical) == .thermalCritical)
        #expect(WarningRules.stopReason(freeBytes: 4 * GB, thermal: .critical) == .thermalCritical)
        #expect(WarningRules.stopReason(freeBytes: nil, thermal: .fair) == nil)          // free space unknown
    }

    // MARK: The tracker: sustained conditions, change reporting, totals

    private func sample(_ t: Double, speed: Double = 0.3) -> WarningInputs {
        var s = WarningInputs(t: t)
        s.speedMS = speed
        s.angularDegS = 0
        return s
    }

    @Test func tooFastMustLastHalfASecond() {
        var tracker = WarningTracker()
        #expect(tracker.update(sample(0.0)).isEmpty)
        #expect(tracker.update(sample(0.1, speed: 1.2)).isEmpty)                // just started
        #expect(tracker.update(sample(0.4, speed: 1.2)).isEmpty)                // 0.3 s so far
        #expect(tracker.update(sample(0.65, speed: 1.2)) == [WarningChange(warning: .tooFast, isActive: true)])
        #expect(tracker.update(sample(0.7, speed: 1.2)).isEmpty)                // still on: no new change
        #expect(tracker.active == [.tooFast])
        #expect(tracker.update(sample(0.8)) == [WarningChange(warning: .tooFast, isActive: false)])
        #expect(tracker.active.isEmpty)
    }

    @Test func aBriefJerkNeverShows() {
        var tracker = WarningTracker()
        for (t, speed) in [(0.0, 0.3), (0.1, 1.5), (0.3, 1.5), (0.4, 0.3), (0.5, 1.5), (0.9, 1.5), (0.95, 0.3)] {
            // Two fast bursts of 0.3 s and 0.45 s, separated by a slow sample: neither reaches 0.5 s.
            #expect(tracker.update(sample(t, speed: speed)).isEmpty, "t = \(t)")
        }
    }

    @Test func totalsAccumulateWhileActive() {
        var tracker = WarningTracker()
        var s = WarningInputs(t: 0)
        s.isoReadings = [(iso: 2304, maxISO: 2304)]
        s.thermal = .fair
        #expect(tracker.update(s) == [WarningChange(warning: .lowLight, isActive: true)])
        s.t = 0.25
        _ = tracker.update(s)
        s.t = 0.5
        s.thermal = .serious
        #expect(tracker.update(s) == [WarningChange(warning: .thermal, isActive: true)])
        s.t = 0.75
        s.isoReadings = [(iso: 400, maxISO: 2304)]
        s.thermal = .nominal
        _ = tracker.update(s)
        s.t = 1.0
        _ = tracker.update(s)

        #expect(abs(tracker.totals.lowLightS - 0.75) < 1e-9)   // active from t = 0 until the sample at 0.75
        #expect(tracker.totals.tooFastS == 0)
        #expect(tracker.totals.thermalMax == .serious)         // the maximum is remembered after it cools
        #expect(tracker.active.isEmpty)
    }

    @Test func aLongGapBetweenSamplesIsCapped() {
        var tracker = WarningTracker()
        var s = WarningInputs(t: 0)
        s.isoReadings = [(iso: 2304, maxISO: 2304)]
        _ = tracker.update(s)
        s.t = 3600   // the app was suspended for an hour
        _ = tracker.update(s)
        #expect(tracker.totals.lowLightS == 1.0)
    }

    @Test func driftEventsCountTransitionsAndAnyCameraCounts() {
        let fine = ExposureCheck(lockedExposureS: 1.0 / 120, lockedISO: 640, observedExposureS: 1.0 / 120, observedISO: 640)
        let drifted = ExposureCheck(lockedExposureS: 1.0 / 120, lockedISO: 500, observedExposureS: 1.0 / 60, observedISO: 500)
        var tracker = WarningTracker()
        var s = WarningInputs(t: 0)
        s.exposureChecks = [fine, fine]
        #expect(tracker.update(s).isEmpty)
        for (t, checks) in [(1.0, [fine, drifted]), (2.0, [fine, drifted]), (3.0, [fine, fine]), (4.0, [drifted, fine])] {
            s.t = t
            s.exposureChecks = checks
            _ = tracker.update(s)
        }
        #expect(tracker.totals.settingsDriftEvents == 2)   // on at t = 1, off at 3, on again at 4
        #expect(tracker.active == [.settingsDrift])

        // A new session starts while the drift is still showing: it counts once for that session.
        tracker.resetTotals()
        #expect(tracker.totals.settingsDriftEvents == 1)
    }

    @Test func everyRuleCanBeActiveAtOnceInDisplayOrder() {
        var tracker = WarningTracker()
        var s = WarningInputs(t: 10)
        s.isLocked = false
        s.speedMS = 2
        s.angularDegS = 0
        s.isoReadings = [(iso: 100, maxISO: 1600), (iso: 1600, maxISO: 1600)]   // the second camera is at its maximum
        s.trackingIsLimited = true
        s.freeBytes = 10_000_000_000
        s.thermal = .serious
        s.exposureChecks = [ExposureCheck(lockedExposureS: 0.01, lockedISO: 100, observedExposureS: 0.02, observedISO: 100)]
        _ = tracker.update(s)
        s.t = 10.5
        _ = tracker.update(s)   // half a second later "too fast" joins the rest
        #expect(tracker.activeSorted == [.notLocked, .tooFast, .lowLight, .trackingLimited, .storageLow, .thermal, .settingsDrift])
    }

    @Test func rulesWithoutInputsStayQuiet() {
        // Dual-lens mode has no speed and no tracking; unknown free space must not warn either.
        var tracker = WarningTracker()
        #expect(tracker.update(WarningInputs(t: 0)).isEmpty)
        #expect(tracker.update(WarningInputs(t: 5)).isEmpty)
        #expect(tracker.active.isEmpty)
    }
}
