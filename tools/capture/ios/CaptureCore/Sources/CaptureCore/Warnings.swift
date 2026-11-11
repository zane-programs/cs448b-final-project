// Warnings.swift
//
// The warning banners of agents/capture-tooling.md §2.5 as pure rules: numbers in, warnings out.
// The app samples the numbers (speed from ARKit poses, ISO from the camera, free disk space,
// thermal state) a few times a second and feeds them to a `WarningTracker`.

import Foundation

public enum Warning: String, CaseIterable, Sendable {
    case notLocked = "not_locked"             // exposure, white balance and focus are still automatic
    case tooFast = "too_fast"                 // moving or turning too fast for sharp frames
    case lowLight = "low_light"               // ISO is at the format's maximum
    case trackingLimited = "tracking_limited" // ARKit tracking is not `.normal`
    case storageLow = "storage_low"
    case thermal = "thermal"
    case settingsDrift = "settings_drift"     // the camera is not doing what the lock asked for
}

public struct WarningLimits: Sendable {
    public var maxSpeedMS = 0.8
    public var maxAngularDegS = 45.0
    public var tooFastHoldS = 0.5                          // "too fast" must last this long before it shows
    public var storageWarnBytes: Int64 = 20_000_000_000    // 20 GB free: warn
    public var storageStopBytes: Int64 = 5_000_000_000     // 5 GB free: stop recording
    public var driftTolerance = 0.05                       // 5 % away from the lock counts as drift

    public init() {}
}

/// One camera's lock next to what that camera actually reports
/// (EXIF of the latest frame in ARKit mode, the device's own readout in dual-lens mode).
public struct ExposureCheck: Equatable, Sendable {
    public var lockedExposureS: Double
    public var lockedISO: Double
    public var observedExposureS: Double
    public var observedISO: Double

    public init(lockedExposureS: Double, lockedISO: Double, observedExposureS: Double, observedISO: Double) {
        self.lockedExposureS = lockedExposureS
        self.lockedISO = lockedISO
        self.observedExposureS = observedExposureS
        self.observedISO = observedISO
    }
}

/// Everything the rules look at, sampled at time `t`. Values that do not exist in the current
/// mode (speed in dual-lens mode, for example) are left nil or empty and their rule stays quiet.
public struct WarningInputs: Sendable {
    public var t: Double                                   // host clock seconds
    public var speedMS: Double?
    public var angularDegS: Double?
    public var isoReadings: [(iso: Double, maxISO: Double)] = []   // one per camera in use
    public var trackingIsLimited = false
    public var freeBytes: Int64?
    public var thermal = ThermalLevel.nominal
    public var isLocked = true
    public var exposureChecks: [ExposureCheck] = []        // one per locked camera

    public init(t: Double) {
        self.t = t
    }
}

public enum WarningRules {
    public enum Severity: Equatable, Sendable { case ok, warn, stop }

    public static func isTooFast(speedMS: Double, angularDegS: Double, _ l: WarningLimits = WarningLimits()) -> Bool {
        speedMS > l.maxSpeedMS || angularDegS > l.maxAngularDegS
    }

    /// ISO "at" the maximum. The camera reports ISO as a float, so allow 0.1 % of slack.
    public static func isLowLight(iso: Double, maxISO: Double) -> Bool {
        maxISO > 0 && iso >= maxISO * 0.999
    }

    public static func storage(freeBytes: Int64, _ l: WarningLimits = WarningLimits()) -> Severity {
        if freeBytes < l.storageStopBytes { return .stop }
        if freeBytes < l.storageWarnBytes { return .warn }
        return .ok
    }

    public static func thermal(_ level: ThermalLevel) -> Severity {
        switch level {
        case .nominal, .fair: return .ok
        case .serious: return .warn
        case .critical: return .stop
        }
    }

    /// Drift: the observed shutter time or ISO is more than 5 % away from the locked value.
    public static func hasDrift(_ c: ExposureCheck, _ l: WarningLimits = WarningLimits()) -> Bool {
        ExposureMath.relativeDifference(c.observedExposureS, c.lockedExposureS) > l.driftTolerance
            || ExposureMath.relativeDifference(c.observedISO, c.lockedISO) > l.driftTolerance
    }

    /// Whether recording has to stop right now, and why. Thermal wins when both apply.
    public static func stopReason(freeBytes: Int64?, thermal level: ThermalLevel,
                                  _ l: WarningLimits = WarningLimits()) -> StopReason? {
        if thermal(level) == .stop { return .thermalCritical }
        if let freeBytes, storage(freeBytes: freeBytes, l) == .stop { return .storageLow }
        return nil
    }
}

public struct WarningChange: Equatable, Sendable {
    public var warning: Warning
    public var isActive: Bool

    public init(warning: Warning, isActive: Bool) {
        self.warning = warning
        self.isActive = isActive
    }
}

/// Remembers which warnings are showing, so that changes can be logged once and the time each
/// warning was active can be summed for `session.json`.
public struct WarningTracker: Sendable {
    public var limits: WarningLimits
    public private(set) var active: Set<Warning> = []
    public private(set) var totals = WarningTotals()
    private var tooFastSince: Double?   // when the current run of too-fast samples began
    private var lastT: Double?

    public init(limits: WarningLimits = WarningLimits()) {
        self.limits = limits
    }

    /// The active warnings in a fixed order, for display.
    public var activeSorted: [Warning] {
        Warning.allCases.filter(active.contains)
    }

    /// Call when a recording starts: the totals are per session.
    public mutating func resetTotals() {
        totals = WarningTotals()
        // A drift that is already showing when the session starts counts as this session's first event.
        totals.settingsDriftEvents = active.contains(.settingsDrift) ? 1 : 0
    }

    /// Applies the rules to one sample. Returns the warnings that switched on or off.
    public mutating func update(_ s: WarningInputs) -> [WarningChange] {
        // Time since the previous sample is credited to whatever was active during it.
        // Capped so a long pause between samples cannot add a huge amount.
        let dt = lastT.map { max(0, min(s.t - $0, 1.0)) } ?? 0
        lastT = s.t
        if active.contains(.tooFast) { totals.tooFastS += dt }
        if active.contains(.lowLight) { totals.lowLightS += dt }
        totals.thermalMax = max(totals.thermalMax, s.thermal)

        // "Too fast" only shows once it has lasted `tooFastHoldS`, so a single jerk does not flash a banner.
        if let speed = s.speedMS, let angular = s.angularDegS,
           WarningRules.isTooFast(speedMS: speed, angularDegS: angular, limits) {
            if tooFastSince == nil { tooFastSince = s.t }
        } else {
            tooFastSince = nil
        }

        var now: Set<Warning> = []
        if !s.isLocked { now.insert(.notLocked) }
        if let since = tooFastSince, s.t - since >= limits.tooFastHoldS { now.insert(.tooFast) }
        if s.isoReadings.contains(where: { WarningRules.isLowLight(iso: $0.iso, maxISO: $0.maxISO) }) { now.insert(.lowLight) }
        if s.trackingIsLimited { now.insert(.trackingLimited) }
        if let free = s.freeBytes, WarningRules.storage(freeBytes: free, limits) != .ok { now.insert(.storageLow) }
        if WarningRules.thermal(s.thermal) != .ok { now.insert(.thermal) }
        if s.exposureChecks.contains(where: { WarningRules.hasDrift($0, limits) }) { now.insert(.settingsDrift) }

        let changes = Warning.allCases.compactMap { w -> WarningChange? in
            now.contains(w) == active.contains(w) ? nil : WarningChange(warning: w, isActive: now.contains(w))
        }
        if changes.contains(WarningChange(warning: .settingsDrift, isActive: true)) {
            totals.settingsDriftEvents += 1
        }
        active = now
        return changes
    }
}
