// ImageFiles.swift
//
// Turns raw pixel values into the image files of agents/capture-tooling.md §1.1:
//   depth/NNNNNN.png       16-bit grayscale PNG, millimetres, 0 = no data
//   confidence/NNNNNN.png  8-bit grayscale PNG, values 0 / 1 / 2 (ARConfidenceLevel low / medium / high)
//   images/NNNNNN.jpg      JPEG
//
// This lives in CaptureCore (not in the app) so the fixture test writes its files with exactly
// the encoders the app uses. ImageIO and CoreGraphics exist on both iOS and macOS.

import CoreGraphics
import Foundation
import ImageIO
import UniformTypeIdentifiers

public enum ImageFiles {

    /// LiDAR depth arrives as Float32 metres. Stored as whole millimetres in 16 bits:
    /// NaN, infinities and non-positive values become 0 ("no data"); anything beyond 65.535 m
    /// saturates at 65535.
    public static func millimetres(fromMetres depth: [Float]) -> [UInt16] {
        depth.map { metres in
            guard metres.isFinite, metres > 0 else { return 0 }
            let mm = (Double(metres) * 1000).rounded()
            return mm >= 65535 ? 65535 : UInt16(mm)
        }
    }

    /// A 16-bit single-channel PNG. `pixels` is row-major, `width * height` values.
    public static func png16(_ pixels: [UInt16], width: Int, height: Int) -> Data? {
        guard pixels.count == width * height, width > 0, height > 0 else { return nil }
        let bytes = pixels.withUnsafeBufferPointer { Data(buffer: $0) }
        // The array is in the CPU's byte order, which is little-endian on every Apple device.
        // PNG stores 16-bit samples big-endian; declaring the source as `byteOrder16Little`
        // makes ImageIO swap the bytes when it writes the file.
        let info = CGBitmapInfo(rawValue: CGImageAlphaInfo.none.rawValue | CGBitmapInfo.byteOrder16Little.rawValue)
        return grayPNG(bytes, width: width, height: height, bitsPerSample: 16, bitmapInfo: info)
    }

    /// An 8-bit single-channel PNG. `pixels` is row-major, `width * height` values.
    public static func png8(_ pixels: [UInt8], width: Int, height: Int) -> Data? {
        guard pixels.count == width * height, width > 0, height > 0 else { return nil }
        let info = CGBitmapInfo(rawValue: CGImageAlphaInfo.none.rawValue)
        return grayPNG(Data(pixels), width: width, height: height, bitsPerSample: 8, bitmapInfo: info)
    }

    /// JPEG at the given ImageIO quality (0...1). The image's own colour space is embedded.
    public static func jpeg(_ image: CGImage, quality: Double) -> Data? {
        encode(image, as: .jpeg, properties: [kCGImageDestinationLossyCompressionQuality: quality])
    }

    private static func grayPNG(_ bytes: Data, width: Int, height: Int, bitsPerSample: Int, bitmapInfo: CGBitmapInfo) -> Data? {
        // The pixel values are measurements, not colours. A gray colour space is only there because
        // CGImage needs one; ImageIO writes the samples to the PNG unchanged.
        guard let provider = CGDataProvider(data: bytes as CFData),
              let image = CGImage(width: width, height: height,
                                  bitsPerComponent: bitsPerSample, bitsPerPixel: bitsPerSample,
                                  bytesPerRow: width * bitsPerSample / 8,
                                  space: CGColorSpaceCreateDeviceGray(), bitmapInfo: bitmapInfo,
                                  provider: provider, decode: nil, shouldInterpolate: false,
                                  intent: .defaultIntent)
        else { return nil }
        return encode(image, as: .png, properties: [:])
    }

    private static func encode(_ image: CGImage, as type: UTType, properties: [CFString: Any]) -> Data? {
        let out = NSMutableData()
        guard let destination = CGImageDestinationCreateWithData(out, type.identifier as CFString, 1, nil) else { return nil }
        CGImageDestinationAddImage(destination, image, properties as CFDictionary)
        return CGImageDestinationFinalize(destination) ? out as Data : nil
    }
}
