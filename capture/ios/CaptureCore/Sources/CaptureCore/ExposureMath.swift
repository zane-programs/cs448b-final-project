// ExposureMath.swift
//
// The arithmetic behind the Lock button (agents/capture-tooling.md §2.4).
//
// Image brightness is proportional to (shutter time x ISO) at a fixed aperture, and iPhone lenses
// have fixed apertures. So to change the shutter time without changing brightness, scale the ISO
// by the inverse ratio.
//
// Why 1/120 s: LED lighting on 60 Hz mains flickers at 120 Hz. A shutter of exactly one flicker
// period (or a whole number of them, such as 1/60 s) collects the same light in every frame, so
// frames do not differ in brightness or show rolling bands.

import Foundation

public enum ExposureMath {
    public static let targetShutterS = 1.0 / 120.0
    public static let fallbackShutterS = 1.0 / 60.0   // offered when 1/120 s needs more ISO than the camera has

    public struct LockedExposure: Equatable, Sendable {
        public var durationS: Double
        public var iso: Double
        /// True when the ISO that equal brightness asks for is above the format's maximum:
        /// the locked image is darker than the auto-exposed one. This is the low-light case.
        public var isoClampedAtMax: Bool
        /// True when it is below the minimum: the locked image is brighter than auto (very bright scene).
        public var isoClampedAtMin: Bool
    }

    /// The manual exposure that matches the brightness the auto-exposure has settled on,
    /// at `targetDurationS` instead of whatever shutter time auto chose.
    ///
    /// The duration and ISO ranges are the active capture format's limits; AVFoundation throws an
    /// exception for values outside them, so both results are always inside.
    public static func lockedExposure(autoDurationS: Double, autoISO: Double, targetDurationS: Double,
                                      durationRange: ClosedRange<Double>, isoRange: ClosedRange<Double>) -> LockedExposure {
        let duration = min(max(targetDurationS, durationRange.lowerBound), durationRange.upperBound)
        let wantedISO = autoISO * autoDurationS / duration
        let iso = min(max(wantedISO, isoRange.lowerBound), isoRange.upperBound)
        return LockedExposure(durationS: duration, iso: iso,
                              isoClampedAtMax: wantedISO > isoRange.upperBound,
                              isoClampedAtMin: wantedISO < isoRange.lowerBound)
    }

    /// |a - b| relative to b. Used for "differs from the lock by more than 5 %".
    public static func relativeDifference(_ a: Double, _ b: Double) -> Double {
        guard b != 0 else { return a == 0 ? 0 : .infinity }
        return abs(a - b) / abs(b)
    }

    /// "1/120" for 0.008333 s; "0.5 s" style for half a second or longer.
    public static func shutterLabel(_ durationS: Double) -> String {
        guard durationS > 0 else { return "–" }
        if durationS >= 0.5 { return String(format: "%.1f s", durationS) }
        return "1/\(Int((1 / durationS).rounded()))"
    }
}
