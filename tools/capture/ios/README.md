# AFDCCapture: the iPhone capture app

AFDCCapture records the raw material for a Gaussian-splat scan of a large room. It has two modes. **ARKit mode** saves 4K camera frames, each with the camera's pose, its intrinsics, a LiDAR depth map and a depth-confidence map, and shows a live top-down map of where you have walked. **Dual-lens mode** records the 1× and 0.5× back cameras at the same time as two HEVC movies, plus device motion. In both modes exposure, white balance and focus are locked before recording, so a surface has the same colour in every frame. Each record → stop writes one session folder into the app's Documents directory; the processing pipeline in `tools/capture/pipeline/` reads those folders. The format is specified in `agents/capture-tooling.md` §1 and implemented in `CaptureCore/Sources/CaptureCore/SessionFormat.swift`.

Target device: iPhone 15 Pro Max, iOS 26. Built with Xcode 27.2. No third-party dependencies.

## Commands

Run these from the repository root. `just` is optional: each shortcut wraps the one ordinary command beside it.

| Shortcut | What it runs | What it does |
|---|---|---|
| `just ios-test` | `swift test --package-path tools/capture/ios/CaptureCore` | Runs the unit tests of everything that does not need a camera (about 55 tests, on the Mac). |
| `just ios-build` | `xcodebuild -project tools/capture/ios/AFDCCapture.xcodeproj -scheme AFDCCapture -destination 'generic/platform=iOS' CODE_SIGNING_ALLOWED=NO build` | Compiles the app for a device without signing it. A compile check; it installs nothing. |
| `just ios-open` | `open tools/capture/ios/AFDCCapture.xcodeproj` | Opens the project in Xcode. |

One more command, used rarely: `AFDC_WRITE_FIXTURE=1 swift test --package-path tools/capture/ios/CaptureCore` rewrites the pipeline's test fixture (see "The fixture" below).

## Running it on the phone

1. `just ios-open`.
2. In the project navigator click the blue **AFDCCapture** project, select the **AFDCCapture** target, and open **Signing & Capabilities**.
3. **Team:** choose your development team. It is deliberately empty in the repository (`DEVELOPMENT_TEAM = ""`).
4. **Bundle Identifier:** replace the placeholder `edu.stanford.CHANGEME.afdccapture` with your own, for example `edu.stanford.<sunet>.afdccapture`. The same identifier is what `tools/capture/pipeline/pull_from_phone.sh` needs to find the app's files.
5. Plug in the phone, pick it as the run destination, and press Run. The first launch asks for camera access.

The interface is portrait only. Saved images and video are always in the sensor's native landscape orientation, however the phone is held, so hold it whichever way gives the better view.

## Using it

1. Pick the mode. Type a zone label (letters, digits and hyphens; anything else becomes a hyphen).
2. Point the camera at a representative bright surface and tap **Lock**. The readout shows the locked values, for example `1/120 · ISO 640 · 3600 K · focus 0.82`. If the room is too dark for 1/120 s a **Use 1/60** button appears. **Reuse last lock** applies the values of the previous session in this mode, so zones shot on different nights match. **Unlock** returns to auto.
3. Tap **Record**, walk, tap **Stop**. Watch the warnings strip and, in ARKit mode, the trail map.
4. Copy sessions to the Mac with `tools/capture/pipeline/pull_from_phone.sh`, or drag them out of Finder → the phone → Files → AFDC Capture. Delete sessions from the phone under **Sessions** (swipe, then confirm).

Recording without a lock is possible, but a red banner says so and `session.json` then has an empty `camera_lock`.

## On-device checklist

From `agents/capture-tooling.md` §2.8. Tick each step and write down what you saw; the steps marked **report** settle questions the spec could not answer from documentation.

- [ ] **1. Install and open ARKit mode.** The preview runs. After one short recording, `session.json` shows `video_format` 3840×2160 at 30 and `depth_semantic: sceneDepth`. **Report:** if not, which format the app chose (the counter line shows it, and `events.jsonl` has a `video_format` line with the image size, pixel format and depth size).
      Saw: ___
- [ ] **2. Point at a lit counter, tap Lock.** The readout shows 1/120 and an ISO within the format's range; the red "Not locked" banner goes away and stays away.
      Saw: ___
- [ ] **3. Record 60 s walking slowly around a room, then stop.** About 120–180 frames kept; `dropped_queue` = 0; the trail shows the loop.
      Saw: ___
- [ ] **4. `pull_from_phone.sh`, then `uv run tools/capture/pipeline/check_session.py raw/<id>`.** All files present; EXIF exposure and ISO constant (spread < 5 %); lens position constant; **report** the depth PNG size (256×192 is expected, but see "Open questions" below); fraction of high-confidence depth.
      Saw: ___
- [ ] **5. `uv run tools/capture/pipeline/inspect_session.py raw/<id>`, open `points.ply`.** The fused LiDAR points form a clean room: walls flat, not doubled or smeared. This proves the pose and intrinsics conventions on real data.
      Saw: ___
- [ ] **6. Walk fast on purpose.** The "Too fast" banner shows; `skipped_motion` rises.
      Saw: ___
- [ ] **7. Unlock, then cover the lens or go somewhere dark.** The "Low light" banner shows when the ISO reaches its maximum. (With the lock on, ISO cannot move, so this step needs auto mode.)
      Saw: ___
- [ ] **8. Switch to Dual-lens, record a few seconds, read `dual_lens.multicam_formats` and `dual_lens.streams` in `session.json`.** **Report** the largest multi-cam size per lens and the sizes the app chose.
      Saw: ___
- [ ] **9. Record 60 s dual-lens; pull; `check_session.py`.** Two `.mov` files of equal duration (± one frame); each frame CSV has about 1800 rows; ffprobe shows HEVC at the expected size and bitrate.
      Saw: ___
- [ ] **10. A 20-minute ARKit recording in a warm room.** Note the thermal state over time (`events.jsonl` has a `thermal` line at each change) and `dropped_queue`. No crash; `session.json` is complete.
      Saw: ___
- [ ] **11. Send the app to the background mid-recording, then return.** The recording has stopped with `stop_reason: interrupted`; no error banner; the next clip has a new `world_id`; the lock readout is still the locked values (`events.jsonl` of the next clip starts with `lock_reapplied`). The last few `images/*.jpg` are normal pictures, not black.
      **Then the same in dual-lens mode** (lock the phone with the side button mid-recording, then return). The recording has stopped with `stop_reason: interrupted`; no error banner; both streams in `session.json` have `"complete": true`; each movie's duration matches the last `pts_s` of its frame CSV (± one frame).
      Saw: ___
- [ ] **12. Lock, record, stop, then Unlock, then Reuse last lock, and record again.** The same `camera_lock` values in both `session.json` files.
      Saw: ___

### Open questions the checklist answers

- **4K together with LiDAR depth** (step 1). If the 4K format delivers no depth within three seconds, or ARKit rejects it, the app moves to the next smaller format and tries again; the trail of attempts is in `events.jsonl` (`world_reset` and `video_format` lines).
- **The depth map's size and what it covers** (steps 4 and 5). ARKit's depth map is 256×192 with the default 4:3 video format. What it is with the 16:9 4K format is not documented. The app saves whatever arrives, and the fixture assumes the depth map covers the same field of view as the image (intrinsics scaled by `depth_w / w` and `depth_h / h`). If step 5 shows a room stretched vertically, that assumption is wrong for 4K and the pipeline needs the depth map's own crop.
- **Whether ARKit keeps the manual camera settings** (steps 2, 4, 11). Watch for the red "Not locked" or "Settings drift" banners coming back by themselves. ARKit runs with autofocus enabled, so it may move the focus back after Lock: `lens_position` in `frames.jsonl` should be the same on every line, and so should `exposure_s`, `exif_exposure_s` and `exif_iso`.
- **Whether a "Settings drift" right after Lock is real** (step 2). The warning compares the frame's EXIF values with the lock. If it appears right after Lock, compare `exif_iso` with `iso` (and `exif_exposure_s` with `exposure_s`) in `frames.jsonl`: if they differ by a constant factor while neither moves, EXIF uses a different scale and the warning is a false alarm.
- **Whether the cameras are free right after switching from ARKit to dual-lens** (step 8). If dual-lens mode says it cannot start, tap **Restart**, and note it.
- **Whether backgrounding loses video** (step 11). Do not lock the phone or leave the app during a dual-lens recording until step 11 has been checked in dual-lens mode too. If a movie writer fails anyway, the error banner says so and `session.json` marks that stream `"complete": false`.
- **The largest multi-cam format** (step 8).

## How to read this code

Swift 6 language mode everywhere (`SWIFT_VERSION = 6.0` in the project, `swiftLanguageModes: [.v6]` in the package), so the compiler checks data races. The concurrency model is plain Grand Central Dispatch, four kinds of serial queue:

| Queue | Owned by | What runs on it |
|---|---|---|
| main thread | `CaptureModel` (`@MainActor`) and the SwiftUI views | All UI state; creating and finishing sessions; evaluating warnings |
| ARKit delegate queue | `ARKitRecorder` | Every `ARFrame`: speed estimate, frame gate, copying the buffers; camera lock in ARKit mode |
| capture queues (session + frames) | `DualLensRecorder` | Building and running the multi-camera session; every video frame of both cameras |
| writer queue | `SessionWriter` | All image encoding and all file I/O of one session |

The three classes that cross queues (`SessionWriter`, `ARKitRecorder`, `DualLensRecorder`) are marked `@unchecked Sendable`, each with a comment stating the rule that makes it safe: every mutable property belongs to one queue. The only other `@unchecked Sendable` is `OwnedPixelBuffer`, a pixel buffer the app copied itself and hands to the writer queue once.

### Which file does what

`CaptureCore/` is a local Swift package with no ARKit and no AVFoundation, tested with `swift test`:

| File | Job |
|---|---|
| `SessionFormat.swift` | The contract with the pipeline: `session.json`, `frames.jsonl`, `events.jsonl`, CSV rows, file names, session IDs. Every JSON key is spelled out next to its property. |
| `SessionWriter.swift` | Creates a session folder and writes into it on its own serial queue; the 8-frame back-pressure limit; atomic `session.json`. |
| `ImageFiles.swift` | Depth metres → 16-bit millimetres; grayscale PNG and JPEG encoding (ImageIO). |
| `PoseMath.swift` | The coordinate conventions of §1.4: ARKit ↔ OpenCV, projection, heading, speed between poses. Start here for anything about axes. |
| `FrameGate.swift` | Keep or skip a frame: a pure function of pose, time and speed. |
| `Warnings.swift` | The warning rules as pure functions, and a tracker that reports changes and sums durations. |
| `ExposureMath.swift` | The ISO that keeps brightness when the shutter time changes; why 1/120 s. |

`AFDCCapture/` is the app, a thin shell around Apple's frameworks:

| File | Job |
|---|---|
| `AFDCCaptureApp.swift` | Entry point. |
| `ContentView.swift` | The one screen, and the session list sheet. No logic. |
| `CaptureModel.swift` | App state on the main thread: modes, sessions, warnings, what the lock buttons do. |
| `ARKitRecorder.swift` | ARKit mode: the session, format selection with fallback, the per-frame path. |
| `DualLensRecorder.swift` | Dual-lens mode: the multi-camera session, two movie writers, CoreMotion. |
| `CameraLock.swift` | Lock and release exposure, white balance and focus on one camera. |
| `ImageEncoding.swift` | Everything that touches a `CVPixelBuffer`: copy, JPEG, depth and confidence extraction, sharpness. |
| `TrailMapView.swift` | The top-down trail map. |
| `CameraPreviews.swift` | The live camera pictures, wrapped for SwiftUI. |
| `Info.plist` | Camera and motion usage strings, file sharing, the `arkit` device requirement. |

`CaptureModel.swift` and `CameraPreviews.swift`, and in the package `SessionWriter.swift` and `ImageFiles.swift`, are not in the file list of `agents/capture-tooling.md` §2.1. They were split out so that no file has two jobs and so the fixture is written by the same encoders the app uses.

### The path of one frame, from `ARSession` to disk

1. **ARKit delegate queue.** ARKit calls `ARKitRecorder.session(_:didUpdate:)` thirty times a second. Until the video format is confirmed (first frame with depth), `confirmFormat` decides whether to keep waiting, fall back to a smaller format, or go ahead.
2. `handle(_:)` reads the frame's timestamp, pose (`ARCamera.transform`, converted to double by `PoseMath.pose`), tracking state, the capture device's exposure readout and the frame's EXIF exposure. `MotionEstimator` turns the last 0.2 s of poses into a speed.
3. Every third frame a row goes to `trail.csv` and an `ARKitStatus` is posted to the main thread, where `CaptureModel` updates the trail map, the readout and the warnings.
4. If a recording is open, `FrameGate.decide` says keep or skip. A skip only increments a counter.
5. For a kept frame, `keep(...)` checks the writer has room, deep-copies the camera image (`ImageEncoding.copy`) and copies the depth and confidence values into arrays. Nothing after this refers to the `ARFrame`.
6. `SessionWriter.enqueueFrame` queues a closure. If more than 8 frames are already queued it refuses, and the stall is counted in `dropped_queue` (once, however many frames it turns away).
7. **Writer queue.** The closure converts the image to sRGB and encodes the JPEG (`ImageEncoding.jpeg` → `ImageFiles.jpeg`), encodes the two PNGs, measures sharpness, and builds the `FrameRecord`.
8. `SessionWriter.write` writes `images/NNNNNN.jpg`, `depth/NNNNNN.png` and `confidence/NNNNNN.png`, then appends the record as one line of `frames.jsonl`. The line comes last, so every line refers to files that exist.

## Details of the session format that the spec leaves open

These are implemented in `SessionFormat.swift` and are what the pipeline should expect.

- **CSV files have one header row**, with exactly the column names of §1.1.
- **`events.jsonl` lines** are `{"t": <host-clock seconds>, "event": "<name>", "detail": "<text>"}`. Events from before the recording started (the lock, the format choice) are written first, so their `t` can be earlier than the first frame.
- **Absent values are `null`, not missing keys**: `arkit` / `dual_lens`, `ended_at_utc` and `stop_reason` in a session that was not closed, and a frame's `depth`, `confidence`, `exif_exposure_s`, `exif_iso`.
- **`camera_lock` is `{}`** when the cameras were not locked at the start of the recording.
- **`motion.csv`:** `qx,qy,qz,qw` is the attitude quaternion (reference frame: Z vertical, X arbitrary); `gx,gy,gz` is the gyroscope's rotation rate in rad/s; `ax,ay,az` is total acceleration in g (gravity plus user acceleration, what an accelerometer reads).
- **`counts` in dual-lens mode** are for both cameras together: `frames_kept` equals the number of data rows in the two frame CSVs.
- **`dropped_queue` in ARKit mode** counts stalls of the writer queue, not frames: one stall counts once, however many frames it turned away.
- **`dual_lens.streams[].complete`** (a key §1.2 does not have): `false` when that movie's writer failed, for example because the app was suspended. The movie then holds only its completed 10-second fragments, and its frame CSV can list frames that are not in it. A stream that recorded no frame at all is left out of `streams`, and its movie file does not exist. Either case also shows an error banner and has an `error` line in `events.jsonl`.
- **`tracking`** is `normal`, `not_available`, or `limited:` followed by `initializing`, `excessive_motion`, `insufficient_features` or `relocalizing`.

## The fixture

`CaptureCore/Tests/CaptureCoreTests/FakeARKitSessionTests.swift` simulates a 1.5-second walk through a synthetic room (a wall, a floor, a red disc) and pushes it through the motion estimator, the frame gate, the image encoders and `SessionWriter`. The result is checked in at `tools/capture/pipeline/tests/fixtures/fake_arkit_session/`, where the pipeline's tests read it. `swift test` fails if the checked-in fixture is no longer what the code writes; after an intended format change, regenerate it with `AFDC_WRITE_FIXTURE=1 swift test --package-path tools/capture/ios/CaptureCore` and commit the result. The scene's geometry is described in the fixture's `session.json` `note`.
