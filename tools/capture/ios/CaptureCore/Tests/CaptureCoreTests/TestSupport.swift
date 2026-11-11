// Helpers shared by the tests: building poses, temporary folders, and a small PNG reader.

import CaptureCore
import Foundation
import simd

/// A camera -> world pose from a camera centre and three angles, in degrees.
/// Yaw turns the camera about the world's +Y (positive = to the left), then pitch tilts it about
/// its own +X (positive = up), then roll spins it about its own +Z.
func makePose(centre: SIMD3<Double> = .zero, yawDeg: Double = 0, pitchDeg: Double = 0, rollDeg: Double = 0) -> Pose {
    func rotation(_ degrees: Double, about axis: SIMD3<Double>) -> simd_quatd {
        simd_quatd(angle: degrees * .pi / 180, axis: axis)
    }
    let q = rotation(yawDeg, about: SIMD3(0, 1, 0)) * rotation(pitchDeg, about: SIMD3(1, 0, 0)) * rotation(rollDeg, about: SIMD3(0, 0, 1))
    var m = Pose(q)
    m.columns.3 = SIMD4(centre.x, centre.y, centre.z, 1)
    return m
}

/// A fresh empty folder under the system temporary directory.
func makeTemporaryFolder() throws -> URL {
    let url = FileManager.default.temporaryDirectory.appendingPathComponent("CaptureCoreTests-\(UUID().uuidString)", isDirectory: true)
    try FileManager.default.createDirectory(at: url, withIntermediateDirectories: true)
    return url
}

/// A minimal reader for non-interlaced grayscale PNG files, written from the PNG specification.
///
/// It exists so that the tests check our depth and confidence files WITHOUT going through ImageIO
/// again: if `ImageFiles` got the bit depth or the byte order wrong, decoding with the same
/// library could hide it. This reader is what an independent consumer (the pipeline) sees.
struct GrayPNG: Equatable {
    var width: Int
    var height: Int
    var bitDepth: Int       // 8 or 16
    var samples: [UInt16]   // row-major, width * height values

    struct Unsupported: Error { var reason: String }

    init(_ file: Data) throws {
        let bytes = [UInt8](file)
        guard bytes.count > 8, Array(bytes[0..<8]) == [0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A] else {
            throw Unsupported(reason: "not a PNG file")
        }
        func bigEndian32(_ at: Int) -> Int {
            Int(bytes[at]) << 24 | Int(bytes[at + 1]) << 16 | Int(bytes[at + 2]) << 8 | Int(bytes[at + 3])
        }

        // A PNG is a list of chunks: 4-byte length, 4-byte type, data, 4-byte CRC.
        var header: [UInt8] = []
        var compressed: [UInt8] = []
        var offset = 8
        while offset + 8 <= bytes.count {
            let length = bigEndian32(offset)
            let type = String(decoding: bytes[(offset + 4)..<(offset + 8)], as: UTF8.self)
            let data = bytes[(offset + 8)..<(offset + 8 + length)]
            if type == "IHDR" { header = Array(data) }
            if type == "IDAT" { compressed += data }
            offset += 12 + length
        }
        guard header.count == 13 else { throw Unsupported(reason: "no IHDR chunk") }
        width = Int(header[0]) << 24 | Int(header[1]) << 16 | Int(header[2]) << 8 | Int(header[3])
        height = Int(header[4]) << 24 | Int(header[5]) << 16 | Int(header[6]) << 8 | Int(header[7])
        bitDepth = Int(header[8])
        let colourType = header[9], interlace = header[12]
        guard colourType == 0, interlace == 0, bitDepth == 8 || bitDepth == 16 else {
            throw Unsupported(reason: "only non-interlaced 8/16-bit grayscale is supported (colour type \(colourType), depth \(bitDepth))")
        }

        // IDAT holds a zlib stream: 2 header bytes, raw DEFLATE data, 4 checksum bytes.
        // NSData's `.zlib` algorithm wants only the raw DEFLATE part.
        let deflate = Data(compressed[2..<(compressed.count - 4)])
        let raw = [UInt8](try (deflate as NSData).decompressed(using: .zlib) as Data)

        // Each row is one filter-type byte followed by the row's bytes; undo the filter (PNG spec §9).
        let bytesPerPixel = bitDepth / 8
        let rowBytes = width * bytesPerPixel
        guard raw.count == height * (rowBytes + 1) else { throw Unsupported(reason: "unexpected data size") }
        var previous = [UInt8](repeating: 0, count: rowBytes)
        var samples: [UInt16] = []
        samples.reserveCapacity(width * height)
        for y in 0..<height {
            let start = y * (rowBytes + 1)
            let filter = raw[start]
            var row = Array(raw[(start + 1)..<(start + 1 + rowBytes)])
            for i in 0..<rowBytes {
                let left = i >= bytesPerPixel ? Int(row[i - bytesPerPixel]) : 0
                let up = Int(previous[i])
                let upLeft = i >= bytesPerPixel ? Int(previous[i - bytesPerPixel]) : 0
                let predicted: Int
                switch filter {
                case 0: predicted = 0
                case 1: predicted = left
                case 2: predicted = up
                case 3: predicted = (left + up) / 2
                case 4:   // Paeth: whichever neighbour is closest to left + up - upLeft
                    let p = left + up - upLeft
                    let (pa, pb, pc) = (abs(p - left), abs(p - up), abs(p - upLeft))
                    predicted = (pa <= pb && pa <= pc) ? left : (pb <= pc ? up : upLeft)
                default: throw Unsupported(reason: "bad filter type \(filter)")
                }
                row[i] = UInt8((Int(row[i]) + predicted) & 0xFF)
            }
            for x in 0..<width {
                // 16-bit samples are stored most significant byte first.
                samples.append(bitDepth == 16 ? UInt16(row[2 * x]) << 8 | UInt16(row[2 * x + 1]) : UInt16(row[x]))
            }
            previous = row
        }
        self.samples = samples
    }
}
