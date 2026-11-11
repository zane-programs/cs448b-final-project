// CameraLock.swift
//
// Locks exposure, white balance and focus on one AVCaptureDevice (agents/capture-tooling.md §2.4).
// Both modes use it: ARKit mode on the device ARKit exposes through
// `configurableCaptureDeviceForPrimaryCamera`, dual-lens mode on each of its two cameras.
//
// Why lock at all: a splat is trained on the assumption that a surface has the same colour in
// every frame. Auto-exposure and auto-white-balance break that as the camera pans from a bright
// counter to a dark corner.
//
// AVFoundation quirks handled here:
// - Every setter needs `lockForConfiguration()` first and throws an Objective-C EXCEPTION (a crash,
//   not a Swift error) for an out-of-range value, so every value is clamped to the device's own
//   limits immediately before it is set.
// - The current white-balance gains can sit slightly outside the legal 1...maxWhiteBalanceGain
//   range while auto white balance is running.
// - Nothing here touches the capture session, so it is safe while ARKit owns the session.

import AVFoundation
import CaptureCore

/// What a camera is doing right now. Read without locking the device.
struct CameraReadout: Sendable, Equatable {
    var exposureS: Double
    var iso: Double
    var maxISO: Double
    var lensPosition: Double
    var wbGains: [Double]   // [red, green, blue]
    /// True when exposure and white balance are both under manual control.
    var isLocked: Bool
}

/// The auto-exposure values at the moment Lock was tapped. Kept so the 1/60 s fallback can be
/// computed from the same reading after the camera has already left auto mode.
struct AutoExposureReading: Sendable, Equatable {
    var durationS: Double
    var iso: Double
}

/// The result of locking one camera.
struct LockOutcome: Sendable {
    var values: CameraLockValues    // what was applied
    var auto: AutoExposureReading   // what auto-exposure read when Lock was tapped
    var isoClampedAtMax: Bool       // true = too dark for this shutter time (the low-light case)
}

struct CameraLockError: Error, CustomStringConvertible {
    var description: String
}

enum CameraLock {

    static func readout(of device: AVCaptureDevice) -> CameraReadout {
        let gains = device.deviceWhiteBalanceGains
        return CameraReadout(
            exposureS: device.exposureDuration.seconds,
            iso: Double(device.iso),
            maxISO: Double(device.activeFormat.maxISO),
            lensPosition: Double(device.lensPosition),
            wbGains: [Double(gains.redGain), Double(gains.greenGain), Double(gains.blueGain)],
            isLocked: device.exposureMode == .custom && device.whiteBalanceMode == .locked)
    }

    static func autoExposure(of device: AVCaptureDevice) -> AutoExposureReading {
        AutoExposureReading(durationS: device.exposureDuration.seconds, iso: Double(device.iso))
    }

    /// The white balance the camera has currently settled on, as temperature (kelvin) and tint.
    /// Dual-lens mode reads this from the wide camera and gives it to both cameras.
    static func whiteBalance(of device: AVCaptureDevice) -> AVCaptureDevice.WhiteBalanceTemperatureAndTintValues {
        device.temperatureAndTintValues(for: legal(device.deviceWhiteBalanceGains, on: device))
    }

    /// §2.4 steps 2-4: turn what auto mode has settled on into a manual lock.
    ///
    /// - `auto`: the auto-exposure reading to match in brightness.
    /// - `targetShutterS`: 1/120 s normally, 1/60 s for the low-light fallback.
    /// - `frameDurationS`: one frame interval (1/30 s). The shutter cannot stay open longer than that.
    /// - `whiteBalance`: nil keeps this camera's own current white balance; a value sets that
    ///   temperature and tint instead (used to make the ultra-wide match the wide camera).
    ///
    /// Returns the values actually applied and whether the ISO had to be clamped at its maximum.
    static func lock(_ device: AVCaptureDevice, matching auto: AutoExposureReading, targetShutterS: Double,
                     frameDurationS: Double,
                     whiteBalance: AVCaptureDevice.WhiteBalanceTemperatureAndTintValues? = nil) throws
        -> (values: CameraLockValues, isoClampedAtMax: Bool) {
        let format = device.activeFormat
        let shortest = format.minExposureDuration.seconds
        let longest = max(shortest, min(format.maxExposureDuration.seconds, frameDurationS))
        let exposure = ExposureMath.lockedExposure(
            autoDurationS: auto.durationS, autoISO: auto.iso, targetDurationS: targetShutterS,
            durationRange: shortest...longest,
            isoRange: Double(format.minISO)...Double(max(format.minISO, format.maxISO)))

        // Temperature/tint -> this camera's own gains. The two lenses have different sensors, so
        // the same colour temperature means different gains on each.
        let gains = whiteBalance.map { device.deviceWhiteBalanceGains(for: $0) } ?? device.deviceWhiteBalanceGains

        let wanted = CameraLockValues(
            exposureDurationS: exposure.durationS, iso: exposure.iso,
            wbGains: [Double(gains.redGain), Double(gains.greenGain), Double(gains.blueGain)],
            wbTemperatureK: 0, wbTint: 0,   // filled in by `apply` from the gains actually set
            lensPosition: Double(device.lensPosition),
            geometricDistortionCorrection: false)
        return (try apply(wanted, to: device, frameDurationS: frameDurationS), exposure.isoClampedAtMax)
    }

    /// Applies stored values exactly (the "Reuse last lock" button, and the re-apply after an
    /// interruption). Returns what was actually set, which differs from `wanted` only where a
    /// value had to be clamped to this device's current limits.
    @discardableResult
    static func apply(_ wanted: CameraLockValues, to device: AVCaptureDevice, frameDurationS: Double) throws -> CameraLockValues {
        guard device.isExposureModeSupported(.custom) else {
            throw CameraLockError(description: "\(device.localizedName) does not support manual exposure")
        }
        guard device.isWhiteBalanceModeSupported(.locked), device.isLockingWhiteBalanceWithCustomDeviceGainsSupported else {
            throw CameraLockError(description: "\(device.localizedName) does not support manual white balance")
        }
        guard wanted.wbGains.count == 3 else {
            throw CameraLockError(description: "stored lock has no white-balance gains")
        }
        try device.lockForConfiguration()
        defer { device.unlockForConfiguration() }
        var applied = wanted
        let format = device.activeFormat

        // Exposure. Clamped as CMTime / Float, the types the device compares against.
        let longest = min(format.maxExposureDuration, CMTime(seconds: frameDurationS, preferredTimescale: 1_000_000))
        let duration = max(format.minExposureDuration,
                           min(longest, CMTime(seconds: wanted.exposureDurationS, preferredTimescale: 1_000_000)))
        let iso = max(format.minISO, min(format.maxISO, Float(wanted.iso)))
        device.setExposureModeCustom(duration: duration, iso: iso, completionHandler: nil)
        applied.exposureDurationS = duration.seconds
        applied.iso = Double(iso)

        // White balance.
        let gains = legal(AVCaptureDevice.WhiteBalanceGains(redGain: Float(wanted.wbGains[0]),
                                                            greenGain: Float(wanted.wbGains[1]),
                                                            blueGain: Float(wanted.wbGains[2])), on: device)
        device.setWhiteBalanceModeLocked(with: gains, completionHandler: nil)
        applied.wbGains = [Double(gains.redGain), Double(gains.greenGain), Double(gains.blueGain)]
        let temperatureAndTint = device.temperatureAndTintValues(for: gains)
        applied.wbTemperatureK = Double(temperatureAndTint.temperature)
        applied.wbTint = Double(temperatureAndTint.tint)

        // Focus. A fixed-focus camera has nothing to lock; its lens position is recorded as it is.
        if device.isFocusModeSupported(.locked), device.isLockingFocusWithCustomLensPositionSupported {
            let position = max(0, min(1, Float(wanted.lensPosition)))
            device.setFocusModeLocked(lensPosition: position, completionHandler: nil)
            applied.lensPosition = Double(position)
        } else {
            applied.lensPosition = Double(device.lensPosition)
        }

        // Not changed, only recorded: whether the camera straightens lens distortion itself.
        applied.geometricDistortionCorrection =
            device.isGeometricDistortionCorrectionSupported && device.isGeometricDistortionCorrectionEnabled
        return applied
    }

    /// Back to continuous auto exposure, white balance and focus (the state before Lock).
    static func release(_ device: AVCaptureDevice) throws {
        try device.lockForConfiguration()
        defer { device.unlockForConfiguration() }
        if device.isExposureModeSupported(.continuousAutoExposure) { device.exposureMode = .continuousAutoExposure }
        if device.isWhiteBalanceModeSupported(.continuousAutoWhiteBalance) { device.whiteBalanceMode = .continuousAutoWhiteBalance }
        if device.isFocusModeSupported(.continuousAutoFocus) { device.focusMode = .continuousAutoFocus }
    }

    /// Gains clamped into the range the device accepts.
    private static func legal(_ gains: AVCaptureDevice.WhiteBalanceGains, on device: AVCaptureDevice) -> AVCaptureDevice.WhiteBalanceGains {
        let top = device.maxWhiteBalanceGain
        return AVCaptureDevice.WhiteBalanceGains(redGain: max(1, min(top, gains.redGain)),
                                                 greenGain: max(1, min(top, gains.greenGain)),
                                                 blueGain: max(1, min(top, gains.blueGain)))
    }
}
