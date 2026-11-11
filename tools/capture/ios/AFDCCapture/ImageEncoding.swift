// ImageEncoding.swift
//
// Everything that touches a CVPixelBuffer: copying ARKit's buffers out of the ARFrame, turning
// them into the files of agents/capture-tooling.md §1.1, and the sharpness score.
//
// The pixel-free half of the job (millimetre conversion, PNG and JPEG file encoding) is in
// CaptureCore's ImageFiles.swift, where it is unit-tested.
//
// Pixel-buffer facts used below:
// - `ARFrame.capturedImage` is bi-planar YCbCr 4:2:0 (plane 0 = luma at full size, plane 1 =
//   interleaved CbCr at half size), in the sensor's native landscape orientation. It is never
//   rotated here, so the intrinsics apply to the saved JPEG directly.
// - `ARDepthData.depthMap` is `kCVPixelFormatType_DepthFloat32`: one Float32 per pixel, metres.
// - `ARDepthData.confidenceMap` is `kCVPixelFormatType_OneComponent8`: one byte per pixel holding
//   an ARConfidenceLevel raw value (0 low, 1 medium, 2 high).
// - A row of a pixel buffer can be longer than width x bytes-per-pixel (padding), so rows are
//   always addressed through `bytesPerRow`, never assumed to be packed.

import Accelerate
import CaptureCore
import CoreImage
import CoreVideo
import Synchronization

/// A pixel buffer that this app allocated and filled itself (see `ImageEncoding.copy`).
///
// `@unchecked Sendable`: CVPixelBuffer is not Sendable because in general several threads could
// write to the same buffer. This one is created on the ARKit delegate queue, never modified after
// the copy completes, and handed to the writer queue exactly once, so no two threads ever touch it
// at the same time.
struct OwnedPixelBuffer: @unchecked Sendable {
    let buffer: CVPixelBuffer
}

/// A depth map copied out of its pixel buffer: row-major, `width * height` values in metres.
struct DepthCopy: Sendable {
    var width: Int
    var height: Int
    var metres: [Float]
}

/// A confidence map copied out of its pixel buffer: row-major, values 0 / 1 / 2.
struct ConfidenceCopy: Sendable {
    var width: Int
    var height: Int
    var levels: [UInt8]
}

enum ImageEncoding {

    /// One Core Image context for the whole app. Creating one is expensive; using one from several
    /// threads is allowed (CIContext is thread-safe and marked Sendable).
    private static let gpuContext = CIContext(options: [.cacheIntermediates: false])

    /// iOS does not let an app use the GPU once it is in the background. When a recording is
    /// stopped BY the app going to the background, a few frames are usually still waiting to be
    /// encoded; those are rendered on the CPU instead (slower, same result). The switch happens as
    /// soon as the app stops being active, one step before the background, so no frame can reach
    /// the GPU after the app has left the foreground. Created on first use.
    private static let cpuContext = CIContext(options: [.cacheIntermediates: false, .useSoftwareRenderer: true])
    private static let gpuIsAllowed = Atomic<Bool>(true)

    /// Called from the main thread when the app becomes active (true) or stops being active (false).
    static func setGPUAllowed(_ allowed: Bool) {
        gpuIsAllowed.store(allowed, ordering: .relaxed)
    }

    // MARK: - Copying out of the ARFrame (ARKit delegate queue)

    /// A deep copy of a camera image, including its colour attachments.
    ///
    /// Why copy instead of just retaining ARKit's buffer: camera buffers come from a small fixed
    /// pool. Holding several of them while JPEGs encode can leave the camera with no free buffer,
    /// and then ARKit drops frames and tracking suffers. A 4K frame is about 12 MB, so the copy
    /// costs a few milliseconds and the worst case (a full writer queue) about 100 MB.
    static func copy(_ source: CVPixelBuffer) -> OwnedPixelBuffer? {
        var created: CVPixelBuffer?
        // An (empty) IOSurface properties dictionary makes the buffer IOSurface-backed, which lets
        // Core Image read it without another copy.
        let attributes = [kCVPixelBufferIOSurfacePropertiesKey: [:] as CFDictionary] as CFDictionary
        let status = CVPixelBufferCreate(kCFAllocatorDefault, CVPixelBufferGetWidth(source), CVPixelBufferGetHeight(source),
                                         CVPixelBufferGetPixelFormatType(source), attributes, &created)
        guard status == kCVReturnSuccess, let copy = created else { return nil }

        CVPixelBufferLockBaseAddress(source, .readOnly)
        CVPixelBufferLockBaseAddress(copy, [])
        defer {
            CVPixelBufferUnlockBaseAddress(copy, [])
            CVPixelBufferUnlockBaseAddress(source, .readOnly)
        }

        func copyRows(from src: UnsafeMutableRawPointer?, stride srcStride: Int,
                      to dst: UnsafeMutableRawPointer?, stride dstStride: Int, rows: Int) -> Bool {
            guard let src, let dst else { return false }
            // The two buffers can pad their rows differently, so copy row by row.
            let bytes = min(srcStride, dstStride)
            for row in 0..<rows {
                memcpy(dst + row * dstStride, src + row * srcStride, bytes)
            }
            return true
        }

        if CVPixelBufferIsPlanar(source) {
            for plane in 0..<CVPixelBufferGetPlaneCount(source) {
                guard copyRows(from: CVPixelBufferGetBaseAddressOfPlane(source, plane),
                               stride: CVPixelBufferGetBytesPerRowOfPlane(source, plane),
                               to: CVPixelBufferGetBaseAddressOfPlane(copy, plane),
                               stride: CVPixelBufferGetBytesPerRowOfPlane(copy, plane),
                               rows: CVPixelBufferGetHeightOfPlane(source, plane)) else { return nil }
            }
        } else {
            guard copyRows(from: CVPixelBufferGetBaseAddress(source), stride: CVPixelBufferGetBytesPerRow(source),
                           to: CVPixelBufferGetBaseAddress(copy), stride: CVPixelBufferGetBytesPerRow(copy),
                           rows: CVPixelBufferGetHeight(source)) else { return nil }
        }

        // The attachments say how to read the numbers as colour: which YCbCr matrix (BT.601 or
        // BT.709), which primaries, which transfer function. Without them Core Image would have to
        // guess, and the JPEG's colours could shift.
        CVBufferPropagateAttachments(source, copy)
        return OwnedPixelBuffer(buffer: copy)
    }

    static func depth(from buffer: CVPixelBuffer) -> DepthCopy? {
        guard CVPixelBufferGetPixelFormatType(buffer) == kCVPixelFormatType_DepthFloat32 else { return nil }
        let width = CVPixelBufferGetWidth(buffer), height = CVPixelBufferGetHeight(buffer)
        CVPixelBufferLockBaseAddress(buffer, .readOnly)
        defer { CVPixelBufferUnlockBaseAddress(buffer, .readOnly) }
        guard let base = CVPixelBufferGetBaseAddress(buffer) else { return nil }
        let stride = CVPixelBufferGetBytesPerRow(buffer)
        var metres: [Float] = []
        metres.reserveCapacity(width * height)
        for row in 0..<height {
            let start = (base + row * stride).assumingMemoryBound(to: Float32.self)
            metres.append(contentsOf: UnsafeBufferPointer(start: start, count: width))
        }
        return DepthCopy(width: width, height: height, metres: metres)
    }

    static func confidence(from buffer: CVPixelBuffer) -> ConfidenceCopy? {
        guard CVPixelBufferGetPixelFormatType(buffer) == kCVPixelFormatType_OneComponent8 else { return nil }
        let width = CVPixelBufferGetWidth(buffer), height = CVPixelBufferGetHeight(buffer)
        CVPixelBufferLockBaseAddress(buffer, .readOnly)
        defer { CVPixelBufferUnlockBaseAddress(buffer, .readOnly) }
        guard let base = CVPixelBufferGetBaseAddress(buffer) else { return nil }
        let stride = CVPixelBufferGetBytesPerRow(buffer)
        var levels: [UInt8] = []
        levels.reserveCapacity(width * height)
        for row in 0..<height {
            let start = (base + row * stride).assumingMemoryBound(to: UInt8.self)
            levels.append(contentsOf: UnsafeBufferPointer(start: start, count: width))
        }
        return ConfidenceCopy(width: width, height: height, levels: levels)
    }

    // MARK: - Encoding (writer queue)

    /// YCbCr -> sRGB with Core Image (which reads the buffer's colour attachments), then JPEG
    /// with ImageIO. `RGBX8` has no alpha channel, which JPEG could not store anyway.
    static func jpeg(from buffer: CVPixelBuffer, quality: Double) -> Data? {
        let image = CIImage(cvPixelBuffer: buffer)
        let context = gpuIsAllowed.load(ordering: .relaxed) ? gpuContext : cpuContext
        guard let sRGB = CGColorSpace(name: CGColorSpace.sRGB),
              let rendered = context.createCGImage(image, from: image.extent, format: .RGBX8, colorSpace: sRGB)
        else { return nil }
        return ImageFiles.jpeg(rendered, quality: quality)
    }

    static func depthPNG(_ depth: DepthCopy) -> Data? {
        ImageFiles.png16(ImageFiles.millimetres(fromMetres: depth.metres), width: depth.width, height: depth.height)
    }

    static func confidencePNG(_ confidence: ConfidenceCopy) -> Data? {
        ImageFiles.png8(confidence.levels, width: confidence.width, height: confidence.height)
    }

    /// Sharpness score: the variance of the Laplacian of the luma, at 1/8 scale (§2.2).
    ///
    /// The Laplacian (each pixel minus the average of its four neighbours, times four) responds to
    /// edges. A sharp image has strong edges and so a wide spread of Laplacian values; motion blur
    /// flattens them. Luma is on a 0...255 scale, so the score compares with OpenCV's
    /// `cv2.Laplacian(gray, cv2.CV_64F).var()` on the same downscaled image. Only relative values
    /// within one clip mean anything. Returns nil if the buffer is not planar YCbCr.
    static func sharpness(of buffer: CVPixelBuffer) -> Double? {
        guard CVPixelBufferIsPlanar(buffer) else { return nil }
        CVPixelBufferLockBaseAddress(buffer, .readOnly)
        defer { CVPixelBufferUnlockBaseAddress(buffer, .readOnly) }
        guard let lumaBase = CVPixelBufferGetBaseAddressOfPlane(buffer, 0) else { return nil }
        var luma = vImage_Buffer(data: lumaBase,
                                 height: vImagePixelCount(CVPixelBufferGetHeightOfPlane(buffer, 0)),
                                 width: vImagePixelCount(CVPixelBufferGetWidthOfPlane(buffer, 0)),
                                 rowBytes: CVPixelBufferGetBytesPerRowOfPlane(buffer, 0))
        let width = luma.width / 8, height = luma.height / 8
        guard width >= 3, height >= 3 else { return nil }

        // Three small working images: 8-bit downscaled luma, the same as floats, and its Laplacian.
        var small = vImage_Buffer(), smallFloat = vImage_Buffer(), laplacian = vImage_Buffer()
        let none = vImage_Flags(kvImageNoFlags)
        guard vImageBuffer_Init(&small, height, width, 8, none) == kvImageNoError else { return nil }
        defer { free(small.data) }
        guard vImageBuffer_Init(&smallFloat, height, width, 32, none) == kvImageNoError else { return nil }
        defer { free(smallFloat.data) }
        guard vImageBuffer_Init(&laplacian, height, width, 32, none) == kvImageNoError else { return nil }
        defer { free(laplacian.data) }

        let kernel: [Float] = [0, 1, 0,
                               1, -4, 1,
                               0, 1, 0]
        guard vImageScale_Planar8(&luma, &small, nil, none) == kvImageNoError,
              // maxFloat 255 / minFloat 0 keeps the 0...255 scale instead of normalising to 0...1.
              vImageConvert_Planar8toPlanarF(&small, &smallFloat, 255, 0, none) == kvImageNoError,
              vImageConvolve_PlanarF(&smallFloat, &laplacian, nil, 0, 0, kernel, 3, 3, 0,
                                     vImage_Flags(kvImageEdgeExtend)) == kvImageNoError
        else { return nil }

        // variance = mean of squares - square of mean, summed row by row (rows may be padded).
        var sum = 0.0, sumOfSquares = 0.0
        for row in 0..<Int(height) {
            let values = (laplacian.data + row * laplacian.rowBytes).assumingMemoryBound(to: Float.self)
            var rowSum: Float = 0, rowSquares: Float = 0
            vDSP_sve(values, 1, &rowSum, vDSP_Length(width))
            vDSP_svesq(values, 1, &rowSquares, vDSP_Length(width))
            sum += Double(rowSum)
            sumOfSquares += Double(rowSquares)
        }
        let count = Double(width * height)
        let mean = sum / count
        return sumOfSquares / count - mean * mean
    }
}
