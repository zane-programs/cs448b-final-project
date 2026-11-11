import CaptureCore
import Foundation
import Synchronization
import Testing

/// A frame with tiny stand-in "files": these tests are about where bytes go, not about images.
private func stubFrame(index: Int, withDepth: Bool = true) -> EncodedFrame {
    let record = FrameRecord(index: index, hasDepth: withDepth, hasConfidence: withDepth, t: 100 + Double(index), w: 4, h: 3,
                             K: [1, 1, 2, 1.5], T_world_cam: [1, 0, 0, Double(index), 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1],
                             tracking: "normal", exposureS: 0.008333, iso: 640, lensPosition: 0.82, wbGains: [2, 1, 1.7],
                             exifExposureS: 0.008333, exifISO: 640, speedMS: 0.4, angularDegS: 10, sharpness: 100)
    return EncodedFrame(record: record, jpeg: Data("jpeg \(index)".utf8),
                        depthPNG: withDepth ? Data("depth \(index)".utf8) : nil,
                        confidencePNG: withDepth ? Data("confidence \(index)".utf8) : nil)
}

private func lines(of url: URL) throws -> [String] {
    try String(contentsOf: url, encoding: .utf8).split(separator: "\n").map(String.init)
}

private func exists(_ url: URL) -> Bool {
    FileManager.default.fileExists(atPath: url.path)
}

@Suite struct SessionWriterTests {

    @Test func createsTheARKitLayout() throws {
        let root = try makeTemporaryFolder()
        let info = exampleARKitSession()
        let writer = try SessionWriter(sessionsRoot: root, info: info)

        #expect(writer.folder.lastPathComponent == "20261112T061403Z_Z1-serving-A_arkit")
        for folder in ["images", "depth", "confidence"] {
            var isDirectory: ObjCBool = false
            #expect(FileManager.default.fileExists(atPath: writer.folder.appendingPathComponent(folder).path, isDirectory: &isDirectory) && isDirectory.boolValue)
        }
        // session.json is readable as soon as the session exists, before any frame.
        #expect(try SessionJSON.readSessionInfo(from: writer.folder.appendingPathComponent("session.json")) == info)
        #expect(try lines(of: writer.folder.appendingPathComponent("frames.jsonl")).isEmpty)
        #expect(try lines(of: writer.folder.appendingPathComponent("events.jsonl")).isEmpty)
        #expect(try lines(of: writer.folder.appendingPathComponent("trail.csv")) == ["t,x,y,z,yaw_deg,tracking"])
        #expect(!exists(writer.folder.appendingPathComponent("motion.csv")))
    }

    @Test func createsTheDualLensLayout() throws {
        let root = try makeTemporaryFolder()
        let writer = try SessionWriter(sessionsRoot: root, info: exampleDualLensSession())

        writer.appendVideoFrameTime(lens: .wide, frameIndex: 0, ptsSeconds: 12.5)
        writer.appendVideoFrameTime(lens: .ultrawide, frameIndex: 0, ptsSeconds: 12.5004)
        writer.appendVideoFrameTime(lens: .wide, frameIndex: 1, ptsSeconds: 12.533333)
        writer.appendMotion(MotionSample(t: 99, attitude: [0, 0, 0, 1], rotationRate: [0, 0, 0], acceleration: [0, 0, -1]))
        writer.waitUntilIdle()

        #expect(try lines(of: writer.folder.appendingPathComponent("video_wide_frames.csv")) ==
                ["frame_index,pts_s", "0,12.500000", "1,12.533333"])
        #expect(try lines(of: writer.folder.appendingPathComponent("video_ultrawide_frames.csv")) ==
                ["frame_index,pts_s", "0,12.500400"])
        #expect(try lines(of: writer.folder.appendingPathComponent("motion.csv")).count == 2)
        // No ARKit files in a dual-lens session.
        for name in ["frames.jsonl", "trail.csv", "images", "depth", "confidence"] {
            #expect(!exists(writer.folder.appendingPathComponent(name)), "\(name)")
        }
    }

    @Test func refusesToWriteIntoAnExistingSession() throws {
        let root = try makeTemporaryFolder()
        _ = try SessionWriter(sessionsRoot: root, info: exampleARKitSession())
        #expect(throws: SessionWriterError.self) {
            _ = try SessionWriter(sessionsRoot: root, info: exampleARKitSession())
        }
    }

    @Test func framesAreAppendedInOrderWithTheirFiles() throws {
        let root = try makeTemporaryFolder()
        let writer = try SessionWriter(sessionsRoot: root, info: exampleARKitSession())
        let framesFile = writer.folder.appendingPathComponent("frames.jsonl")

        #expect(writer.enqueueFrame { index in stubFrame(index: index) })
        writer.waitUntilIdle()
        // Appended and readable after one frame: a crash now would lose nothing already written.
        #expect(try lines(of: framesFile).count == 1)

        #expect(writer.enqueueFrame { index in stubFrame(index: index, withDepth: false) })
        #expect(writer.enqueueFrame { index in stubFrame(index: index) })
        writer.waitUntilIdle()

        let records = try SessionJSON.readLines(FrameRecord.self, from: framesFile)
        #expect(records.map(\.i) == [0, 1, 2])
        #expect(records.map(\.image) == ["images/000000.jpg", "images/000001.jpg", "images/000002.jpg"])
        #expect(records.map(\.depth) == ["depth/000000.png", nil, "depth/000002.png"])
        // Every file a line names exists and holds that frame's bytes.
        #expect(try Data(contentsOf: writer.folder.appendingPathComponent("images/000001.jpg")) == Data("jpeg 1".utf8))
        #expect(try Data(contentsOf: writer.folder.appendingPathComponent("depth/000002.png")) == Data("depth 2".utf8))
        #expect(try Data(contentsOf: writer.folder.appendingPathComponent("confidence/000002.png")) == Data("confidence 2".utf8))
        #expect(!exists(writer.folder.appendingPathComponent("depth/000001.png")))
    }

    @Test func aFrameThatFailsToEncodeIsReportedAndLeavesNoGap() throws {
        let root = try makeTemporaryFolder()
        let errors = Mutex<[String]>([])
        let writer = try SessionWriter(sessionsRoot: root, info: exampleARKitSession()) { message in
            errors.withLock { $0.append(message) }
        }
        #expect(writer.enqueueFrame { index in stubFrame(index: index) })
        #expect(writer.enqueueFrame { _ in nil })                           // encoding failed
        #expect(writer.enqueueFrame { index in stubFrame(index: index) })   // gets index 1, not 2
        #expect(writer.enqueueFrame { _ in nil })                           // a second failure is not reported again
        writer.waitUntilIdle()

        let records = try SessionJSON.readLines(FrameRecord.self, from: writer.folder.appendingPathComponent("frames.jsonl"))
        #expect(records.map(\.i) == [0, 1])
        #expect(errors.withLock { $0.count } == 1)
    }

    @Test func aFullQueueRejectsNewFramesUntilItDrains() throws {
        let root = try makeTemporaryFolder()
        let writer = try SessionWriter(sessionsRoot: root, info: exampleARKitSession())

        // Hold the writer queue inside the first frame's encode step, like a slow JPEG encode.
        let encoderMayFinish = DispatchSemaphore(value: 0)
        #expect(writer.enqueueFrame { index in
            encoderMayFinish.wait()
            return stubFrame(index: index)
        })
        // §2.6: frames are dropped once MORE than 8 are queued. One is queued now; 8 more are accepted.
        for _ in 1...SessionWriter.maxQueuedFrames {
            #expect(writer.enqueueFrame { index in stubFrame(index: index) })
        }
        // Nine queued: the next kept frames are dropped, and dropping does not disturb the queue.
        #expect(!writer.hasRoomForFrame)
        #expect(!writer.enqueueFrame { index in stubFrame(index: index) })
        #expect(!writer.enqueueFrame { index in stubFrame(index: index) })

        encoderMayFinish.signal()
        writer.waitUntilIdle()
        #expect(writer.hasRoomForFrame)
        #expect(writer.enqueueFrame { index in stubFrame(index: index) })   // room again
        writer.waitUntilIdle()

        let records = try SessionJSON.readLines(FrameRecord.self, from: writer.folder.appendingPathComponent("frames.jsonl"))
        #expect(records.map(\.i) == Array(0...9))   // 9 accepted + 1 after draining, contiguous indices
    }

    @Test func eventsAndTrailAreAppendedLineByLine() throws {
        let root = try makeTemporaryFolder()
        let writer = try SessionWriter(sessionsRoot: root, info: exampleARKitSession())
        writer.appendEvent(EventRecord(t: 10, event: "session_start", detail: "20261112T061403Z_Z1-serving-A_arkit"))
        writer.appendEvent(EventRecord(t: 12.5, event: "warning_on", detail: "too_fast"))
        writer.appendTrail(TrailSample(t: 10, x: 0, y: 0, z: 0, yawDeg: 0, tracking: "normal"))
        writer.appendTrail(TrailSample(t: 10.1, x: 0.04, y: 0, z: -0.01, yawDeg: 1.5, tracking: "normal"))
        writer.waitUntilIdle()

        let events = try SessionJSON.readLines(EventRecord.self, from: writer.folder.appendingPathComponent("events.jsonl"))
        #expect(events == [EventRecord(t: 10, event: "session_start", detail: "20261112T061403Z_Z1-serving-A_arkit"),
                           EventRecord(t: 12.5, event: "warning_on", detail: "too_fast")])
        #expect(try lines(of: writer.folder.appendingPathComponent("trail.csv")) ==
                ["t,x,y,z,yaw_deg,tracking", "10.000000,0.0000,0.0000,0.0000,0.00,normal", "10.100000,0.0400,0.0000,-0.0100,1.50,normal"])
    }

    @Test func finishWritesTheFinalSessionJSONWithTheTrueFrameCount() throws {
        let root = try makeTemporaryFolder()
        var info = exampleARKitSession()
        info.endedAtUTC = nil
        info.stopReason = nil
        let writer = try SessionWriter(sessionsRoot: root, info: info)
        for _ in 0..<3 {
            #expect(writer.enqueueFrame { index in stubFrame(index: index) })
        }

        // The recorder thinks it kept 5 (say two failed to encode); the file must say what is on disk.
        info.counts.framesKept = 5
        info.endedAtUTC = "2026-11-12T06:15:03Z"
        info.stopReason = .interrupted
        let finished = DispatchSemaphore(value: 0)
        writer.finish(info) { finished.signal() }
        finished.wait()

        let onDisk = try SessionJSON.readSessionInfo(from: writer.folder.appendingPathComponent("session.json"))
        #expect(onDisk.counts.framesKept == 3)
        #expect(onDisk.stopReason == .interrupted)
        #expect(onDisk.endedAtUTC == "2026-11-12T06:15:03Z")
        // The atomic replace leaves no temporary file behind.
        let names = try FileManager.default.contentsOfDirectory(atPath: writer.folder.path).sorted()
        #expect(names == ["confidence", "depth", "events.jsonl", "frames.jsonl", "images", "session.json", "trail.csv"])
    }
}
