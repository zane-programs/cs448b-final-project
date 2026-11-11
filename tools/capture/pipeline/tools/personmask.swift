// personmask: person masks with Apple Vision (macOS 14+). Called by mask_people.py; compile with
//   swiftc -O personmask.swift -o personmask
//
// Usage: personmask <images_root> <masks_root> [--strict]
//   --strict: skip the person gate below and run the mask requests on every frame (see personMask).
//   stdin:  one line per image: "<relative path>\t<orientation>"; orientation is the EXIF code (1, 3, 6 or 8) that
//           makes the stored image upright. Vision finds people far more reliably when they stand upright.
//   output: <masks_root>/<relative path>.png, 8-bit gray, same size and orientation as the stored image,
//           white = keep, black = person (not dilated; mask_people.py dilates).
//   stdout: one line per image: "<relative path>\t<person fraction>\t<method>", method = instance | segmentation
//           | none | error.
//
// Method: by default only frames where Vision finds a body box or a face are masked (see personMask). The mask is
// VNGeneratePersonInstanceMaskRequest's, or, if it finds no person, VNGeneratePersonSegmentationRequest's with
// .accurate quality (agents/capture-tooling.md §3.3 stage 5). Method "none" = no person found.

import CoreImage
import Foundation
import ImageIO
import UniformTypeIdentifiers
import Vision

let ciContext = CIContext(options: [.workingColorSpace: NSNull()])  // masks are data, not colour

/// Moves an image's extent to start at (0, 0); CIImage.oriented keeps an offset origin otherwise.
func atOrigin(_ image: CIImage) -> CIImage {
    image.transformed(by: CGAffineTransform(translationX: -image.extent.minX, y: -image.extent.minY))
}

/// Whether Vision sees any sign of a person at all: a body box (any confidence) or a face.
func anyPerson(_ handler: VNImageRequestHandler) throws -> Bool {
    let bodies = VNDetectHumanRectanglesRequest()
    bodies.upperBodyOnly = false
    let faces = VNDetectFaceRectanglesRequest()
    try handler.perform([bodies, faces])
    return !(bodies.results ?? []).isEmpty || !(faces.results ?? []).isEmpty
}

/// Person probability (0...1) as a CIImage the size of `upright`, or nil when Vision finds nobody.
///
/// The mask requests alone hallucinate: on frames without people they returned masks on pipes (4 of 14 ETH3D "pipes"
/// frames) and over half of a flat grey image, which would cost whole blank-wall frames. So a frame is masked only if
/// a body box or a face is found anywhere in it. The mask itself is not cropped to those boxes.
///
/// The gate's cost: a person both detectors miss (far away, back turned, half hidden, cut by the frame edge, blurred)
/// gets no mask at all. With `gated` false (--strict) every frame goes to the mask requests, trading lost blank-wall
/// pixels for fewer missed people.
func personMask(upright: CIImage, gated: Bool) throws -> (CIImage, String)? {
    let handler = VNImageRequestHandler(ciImage: upright, options: [:])
    if gated, try !anyPerson(handler) { return nil }

    let mask: CIImage
    let method: String
    let instances = VNGeneratePersonInstanceMaskRequest()
    try handler.perform([instances])
    if let observation = instances.results?.first, !observation.allInstances.isEmpty {
        let buffer = try observation.generateScaledMaskForImage(forInstances: observation.allInstances, from: handler)
        mask = CIImage(cvPixelBuffer: buffer)
        method = "instance"
    } else {
        let segmentation = VNGeneratePersonSegmentationRequest()
        segmentation.qualityLevel = .accurate
        segmentation.outputPixelFormat = kCVPixelFormatType_OneComponent8
        try handler.perform([segmentation])
        guard let buffer = segmentation.results?.first?.pixelBuffer else { return nil }
        // This mask comes at Vision's own resolution; stretch it to the image.
        let small = CIImage(cvPixelBuffer: buffer)
        mask = small.transformed(by: CGAffineTransform(scaleX: upright.extent.width / small.extent.width,
                                                       y: upright.extent.height / small.extent.height))
        method = "segmentation"
    }
    return (mask, method)
}

/// The orientation that undoes `code` (90 deg turns swap; 1 and 3 are their own inverse).
func inverse(_ code: UInt32) -> CGImagePropertyOrientation {
    switch code {
    case 6: return .left
    case 8: return .right
    default: return CGImagePropertyOrientation(rawValue: code) ?? .up
    }
}

/// Writes the keep-mask PNG and returns the person fraction.
func processImage(_ inputURL: URL, _ outputURL: URL, orientation: UInt32) throws -> (Double, String) {
    guard let source = CGImageSourceCreateWithURL(inputURL as CFURL, nil),
          let cgImage = CGImageSourceCreateImageAtIndex(source, 0, nil)  // stored pixels, orientation not applied
    else { throw NSError(domain: "personmask", code: 1, userInfo: [NSLocalizedDescriptionKey: "cannot read image"]) }
    let width = cgImage.width, height = cgImage.height

    let stored = CIImage(cgImage: cgImage)
    let upright = atOrigin(stored.oriented(CGImagePropertyOrientation(rawValue: orientation) ?? .up))

    var person = [UInt8](repeating: 0, count: width * height)
    var method = "none"
    if let (mask, how) = try personMask(upright: upright, gated: !strict) {
        method = how
        let back = atOrigin(mask.oriented(inverse(orientation)))  // back to the stored orientation
        ciContext.render(back, toBitmap: &person, rowBytes: width,
                         bounds: CGRect(x: 0, y: 0, width: width, height: height), format: .L8, colorSpace: nil)
    }

    var personPixels = 0
    var keep = [UInt8](repeating: 255, count: width * height)
    for i in 0..<keep.count where person[i] >= 128 {
        keep[i] = 0
        personPixels += 1
    }

    try FileManager.default.createDirectory(at: outputURL.deletingLastPathComponent(), withIntermediateDirectories: true)
    let provider = CGDataProvider(data: Data(keep) as CFData)!
    let gray = CGImage(width: width, height: height, bitsPerComponent: 8, bitsPerPixel: 8, bytesPerRow: width,
                       space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGBitmapInfo(rawValue: 0),
                       provider: provider, decode: nil, shouldInterpolate: false, intent: .defaultIntent)!
    guard let dest = CGImageDestinationCreateWithURL(outputURL as CFURL, UTType.png.identifier as CFString, 1, nil)
    else { throw NSError(domain: "personmask", code: 2, userInfo: [NSLocalizedDescriptionKey: "cannot write mask"]) }
    CGImageDestinationAddImage(dest, gray, nil)
    guard CGImageDestinationFinalize(dest)
    else { throw NSError(domain: "personmask", code: 3, userInfo: [NSLocalizedDescriptionKey: "cannot write mask"]) }
    return (Double(personPixels) / Double(width * height), method)
}

let args = CommandLine.arguments
guard args.count == 3 || (args.count == 4 && args[3] == "--strict") else {
    FileHandle.standardError.write("usage: personmask <images_root> <masks_root> [--strict] < list\n".data(using: .utf8)!)
    exit(2)
}
let imagesRoot = URL(fileURLWithPath: args[1])
let masksRoot = URL(fileURLWithPath: args[2])
let strict = args.count == 4

while let line = readLine() {
    let parts = line.split(separator: "\t").map(String.init)
    guard let relative = parts.first, !relative.isEmpty else { continue }
    let orientation = parts.count > 1 ? UInt32(parts[1]) ?? 1 : 1
    autoreleasepool {
        do {
            let (fraction, method) = try processImage(imagesRoot.appendingPathComponent(relative),
                                                      masksRoot.appendingPathComponent(relative + ".png"),
                                                      orientation: orientation)
            print("\(relative)\t\(String(format: "%.5f", fraction))\t\(method)")
        } catch {
            FileHandle.standardError.write("personmask: \(relative): \(error.localizedDescription)\n".data(using: .utf8)!)
            print("\(relative)\t-1\terror")
        }
    }
    fflush(stdout)
}
