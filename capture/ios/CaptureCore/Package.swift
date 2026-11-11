// swift-tools-version: 6.0
import PackageDescription

// CaptureCore holds everything in the capture app that does not need a camera:
// the session file format, pose maths, frame gating, warning rules and exposure maths.
// It imports no ARKit and no AVFoundation, so `swift test` runs it on the Mac.
let package = Package(
    name: "CaptureCore",
    // iOS is where the app runs. macOS is listed only so that `swift test` works on the Mac.
    // The minimums are the first releases with the `Synchronization` module (used for one atomic counter).
    platforms: [.iOS(.v18), .macOS(.v15)],
    products: [
        .library(name: "CaptureCore", targets: ["CaptureCore"]),
    ],
    targets: [
        .target(name: "CaptureCore"),
        .testTarget(name: "CaptureCoreTests", dependencies: ["CaptureCore"]),
    ],
    swiftLanguageModes: [.v6]
)
