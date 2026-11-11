// SessionWriter.swift
//
// Writes one session folder (agents/capture-tooling.md §1.1) and is the "writer queue" of §2.6:
// one serial DispatchQueue per session does all image encoding and all file I/O, so the camera
// callbacks never wait for the disk.
//
// How a crash is survived:
// - `session.json` is always replaced atomically (temp file + rename), so it is never half-written.
// - `.jsonl` and `.csv` files are appended one whole line per `write` call. FileHandle does not
//   buffer in user space, so a line that was written is in the kernel's hands even if the app dies.
// - A frame's image files are written BEFORE its `frames.jsonl` line, so every line refers to
//   files that exist. (A crash can leave one image without a line; readers go by `frames.jsonl`.)

import Foundation
import Synchronization

/// One kept frame, encoded and ready for disk.
public struct EncodedFrame: Sendable {
    public var record: FrameRecord
    public var jpeg: Data
    public var depthPNG: Data?        // present exactly when `record.depth` is non-nil
    public var confidencePNG: Data?   // present exactly when `record.confidence` is non-nil

    public init(record: FrameRecord, jpeg: Data, depthPNG: Data?, confidencePNG: Data?) {
        self.record = record
        self.jpeg = jpeg
        self.depthPNG = depthPNG
        self.confidencePNG = confidencePNG
    }
}

public struct SessionWriterError: Error, CustomStringConvertible {
    public var description: String
}

// `@unchecked Sendable`: the compiler cannot see it, but this class is safe to call from any
// thread because of one rule, kept by every method below: the mutable state (`files`,
// `framesWritten`, `hasReportedError`) is only read or written inside blocks running on `queue`,
// which is serial. The one value shared across threads, `queuedFrames`, is an atomic.
public final class SessionWriter: @unchecked Sendable {

    /// §2.6: "If more than 8 frames are queued, drop new kept frames."
    public static let maxQueuedFrames = 8

    public let folder: URL
    public let mode: CaptureMode

    // `.workItem` empties the autorelease pool after every block. Without it the temporary image
    // objects of each encoded frame (tens of MB at 4K) could pile up until the queue goes idle.
    private let queue = DispatchQueue(label: "afdc.session-writer", qos: .userInitiated, autoreleaseFrequency: .workItem)
    private let onError: @Sendable (String) -> Void
    private let queuedFrames = Atomic<Int>(0)   // frames handed to `enqueueFrame` and not yet on disk

    // Only touched on `queue` (and in `init`, before anything else can see the object).
    private var files: [String: FileHandle] = [:]
    private var framesWritten = 0
    private var hasReportedError = false

    /// Creates `<sessionsRoot>/<session_id>/` with its sub-folders and empty files, and writes the
    /// first `session.json`. This part is synchronous and throws, so a recording never starts on a
    /// disk that cannot be written.
    ///
    /// `onError` is called on the writer queue, at most once, with the first later failure.
    public init(sessionsRoot: URL, info: SessionInfo, onError: @escaping @Sendable (String) -> Void = { _ in }) throws {
        self.folder = sessionsRoot.appendingPathComponent(info.sessionID, isDirectory: true)
        self.mode = info.mode
        self.onError = onError

        let fm = FileManager.default
        guard !fm.fileExists(atPath: folder.path) else {
            // Session IDs have one-second resolution; never write into an existing session.
            throw SessionWriterError(description: "session folder already exists: \(info.sessionID)")
        }
        try fm.createDirectory(at: folder, withIntermediateDirectories: true)

        // (file name, header line or nil)
        var textFiles: [(String, String?)] = [(SessionLayout.eventsJSONL, nil)]
        switch info.mode {
        case .arkit:
            for name in SessionLayout.imageFolders {
                try fm.createDirectory(at: folder.appendingPathComponent(name), withIntermediateDirectories: false)
            }
            textFiles.append((SessionLayout.framesJSONL, nil))
            textFiles.append((SessionLayout.trailCSV, CSVFormat.trailHeader))
        case .dualLens:
            for lens in Lens.allCases {
                textFiles.append((SessionLayout.videoFramesCSV(lens), CSVFormat.videoFramesHeader))
            }
            textFiles.append((SessionLayout.motionCSV, CSVFormat.motionHeader))
        }
        for (name, header) in textFiles {
            let url = folder.appendingPathComponent(name)
            try Data((header.map { $0 + "\n" } ?? "").utf8).write(to: url)
            let handle = try FileHandle(forWritingTo: url)
            try handle.seekToEnd()
            files[name] = handle
        }

        try SessionJSON.writeAtomically(info, to: folder.appendingPathComponent(SessionLayout.sessionJSON))
    }

    // MARK: - Small appends (each returns immediately; the write happens on the writer queue)

    public func appendEvent(_ event: EventRecord) {
        queue.async {
            self.attempt("events.jsonl") { try self.append(SessionJSON.line(for: event), to: SessionLayout.eventsJSONL) }
        }
    }

    public func appendTrail(_ sample: TrailSample) {
        appendCSVRow(CSVFormat.row(sample), to: SessionLayout.trailCSV)
    }

    public func appendVideoFrameTime(lens: Lens, frameIndex: Int, ptsSeconds: Double) {
        appendCSVRow(CSVFormat.videoFrameRow(frameIndex: frameIndex, ptsSeconds: ptsSeconds),
                     to: SessionLayout.videoFramesCSV(lens))
    }

    public func appendMotion(_ sample: MotionSample) {
        appendCSVRow(CSVFormat.row(sample), to: SessionLayout.motionCSV)
    }

    private func appendCSVRow(_ row: String, to name: String) {
        queue.async {
            self.attempt(name) { try self.append(Data((row + "\n").utf8), to: name) }
        }
    }

    // MARK: - Frames (ARKit mode)

    /// Whether `enqueueFrame` would accept a frame right now. The recorder asks first so it does
    /// not copy a 12 MB image only to have it turned away.
    public var hasRoomForFrame: Bool {
        queuedFrames.load(ordering: .relaxed) <= Self.maxQueuedFrames
    }

    /// Queues one kept frame. Returns false, and does nothing, when the queue is full; the caller
    /// counts that as `dropped_queue`.
    ///
    /// `encode` runs later on the writer queue. It receives the index this frame will get (the
    /// number of frames already written) and returns the encoded files plus the `frames.jsonl`
    /// record, or nil if encoding failed; a failed frame is reported and does not use up an index.
    ///
    /// "Queued" counts frames that are waiting plus the one being encoded right now.
    public func enqueueFrame(_ encode: @escaping @Sendable (_ index: Int) -> EncodedFrame?) -> Bool {
        let queuedIncludingThisOne = queuedFrames.add(1, ordering: .relaxed).newValue
        guard queuedIncludingThisOne - 1 <= Self.maxQueuedFrames else {
            queuedFrames.subtract(1, ordering: .relaxed)
            return false
        }
        queue.async {
            defer { self.queuedFrames.subtract(1, ordering: .relaxed) }
            self.attempt("frame \(self.framesWritten)") {
                guard let frame = encode(self.framesWritten) else {
                    throw SessionWriterError(description: "image encoding failed")
                }
                try self.write(frame)
            }
        }
        return true
    }

    /// Runs on the writer queue.
    private func write(_ frame: EncodedFrame) throws {
        let r = frame.record
        guard r.i == framesWritten, (r.depth != nil) == (frame.depthPNG != nil),
              (r.confidence != nil) == (frame.confidencePNG != nil) else {
            throw SessionWriterError(description: "frame record does not match its files")
        }
        try frame.jpeg.write(to: folder.appendingPathComponent(r.image))
        if let png = frame.depthPNG, let path = r.depth {
            try png.write(to: folder.appendingPathComponent(path))
        }
        if let png = frame.confidencePNG, let path = r.confidence {
            try png.write(to: folder.appendingPathComponent(path))
        }
        try append(SessionJSON.line(for: r), to: SessionLayout.framesJSONL)
        framesWritten += 1
    }

    // MARK: - session.json

    /// Rewrites `session.json` (atomically). Called at start, every 30 s, and from `finish`.
    ///
    /// In ARKit mode `counts.frames_kept` is replaced by the number of frames this writer has
    /// actually put on disk, so it always equals the number of lines in `frames.jsonl`.
    public func writeSessionInfo(_ info: SessionInfo) {
        queue.async {
            self.attempt("session.json") {
                var info = info
                if info.mode == .arkit { info.counts.framesKept = self.framesWritten }
                try SessionJSON.writeAtomically(info, to: self.folder.appendingPathComponent(SessionLayout.sessionJSON))
            }
        }
    }

    /// Writes the final `session.json` after everything already queued, closes the files, then
    /// calls `completion` (on the writer queue). Nothing may be appended after this.
    public func finish(_ finalInfo: SessionInfo, completion: @escaping @Sendable () -> Void = {}) {
        writeSessionInfo(finalInfo)
        queue.async {
            for handle in self.files.values {
                try? handle.close()
            }
            self.files.removeAll()
            completion()
        }
    }

    /// Blocks until everything queued so far is on disk. For tests and for app shutdown.
    public func waitUntilIdle() {
        queue.sync {}
    }

    // MARK: - Helpers (writer queue only)

    private func append(_ line: Data, to name: String) throws {
        guard let handle = files[name] else {
            throw SessionWriterError(description: "\(name) is not open (already finished, or wrong mode)")
        }
        try handle.write(contentsOf: line)
    }

    /// Runs one piece of file work and reports the first failure. Later failures are swallowed:
    /// once the disk is full every write fails, and one message is enough to stop the recording.
    private func attempt(_ what: String, _ work: () throws -> Void) {
        do {
            try work()
        } catch {
            guard !hasReportedError else { return }
            hasReportedError = true
            let reason = (error as? SessionWriterError)?.description ?? error.localizedDescription
            onError("Writing \(what) failed: \(reason)")
        }
    }
}
