# Capture tooling spec: iOS capture app + processing pipeline

**Status:** 2026-11-10.

**Audience:** builder agents working in two lanes (§5.2), plus the owner, who runs the device and FarmShare steps.

**Related documents:**
- `docs/research/02-3d-capture.md` explains why things are done this way.
- `agents/web-app-spec.md` is the renderer. This spec must agree with its §4.1 (world frame), §12.1 (`scene.json`) and §13 (deliverables).

**Top rule: human-readable, interpretable code.** Prefer one obvious file per job over abstractions. Put comments where a convention, a unit or an Apple quirk matters. Depth is fine when it is local and visible. Do not use third-party dependencies in the app. In the pipeline, use only those named here.

**Legend:**
- **[V]** = verified today against Apple's documentation JSON, the tool's source or `--help`, or a local run.
- **[U]** = unverified. A device or cluster check is listed for each one.

---

## 0. Decisions at a glance

| Topic | Decision |
|---|---|
| Capture | **Our own app `AFDCCapture`** with two modes: **ARKit** (1× frames + pose + LiDAR depth) and **Dual-lens** (synchronized 0.5× + 1× video, no poses). **Gaussian SplatKing is the backup**, and the pipeline ingests its export too. |
| One clip | One **session folder** per record → stop. Clips recorded without restarting the AR session share an ARKit world (`arkit_world_id`). There is no `ARWorldMap` save/load. |
| Poses | Stored exactly as ARKit gives them: camera → world, ARKit axes, metres. Every conversion happens in **one** pipeline file, `poses.py`, which is mirrored by `PoseMath.swift` for the trail map. Shared test vectors are in §1.4. |
| Off the phone | `xcrun devicectl device copy from …` over USB-C, wrapped in `pull_from_phone.sh` [V]. Finder's Files tab is the manual fallback. |
| SfM | **pycolmap 4.2.1** from PyPI. On the Mac it is CPU-only (`macosx_14_0_arm64` wheel). On FarmShare use **`pycolmap-cuda12` 4.2.1** (`manylinux_2_28_x86_64` wheel) [V]. There is no COLMAP binary install and no container. |
| Metric frame | `align.py`: estimate a Sim(3) from SfM to each ARKit world from matched camera centres, then apply a hand-set `frame.json` (yaw, origin, floor) to reach the renderer frame (+Y up, metres, floor at y = 0). |
| People | `personmask`, a ~100-line Swift command-line tool using Apple Vision on the Mac. It writes masks, and the masked pixels are blacked out **before** any upload. |
| Train (test clip) | **Brush** `brush-cli`, built with `cargo install` from a pinned commit; flags verified from source [V]. Runs on the Mac with Metal. |
| Train (hall) | **gsplat** `examples/simple_trainer.py mcmc` at a pinned commit, on FarmShare in a **venv with modules** (owner's conventions). Needs a ~15-line dataset patch to load our masks (§3.4). |
| `.rad` | Spark `build-lod` v2.4.0, called through the renderer's `tools/scripts/build-rad.sh` (Lane E of architecture.md). |
| `scene.json` | `write_scene.py` writes a starter manifest. It is validated by the renderer's `tools/scripts/validate-scene.ts` (`pnpm validate-scene`). |
| Hosting | Local `public/scenes/<id>/` for tests. Cloudflare R2 via `rclone` for the real scan (architecture.md §9.3). |

---

## 1. The contract: session format and coordinate conventions

This section is the interface between the two lanes. **Both lanes implement it exactly.** Change it only by editing this document.

### 1.1 Session folder layout

The app writes into its Documents directory: `Documents/sessions/<session_id>/`.

`session_id = <UTC yyyyMMdd'T'HHmmss'Z'>_<zone>_<mode>`, for example `20261112T061403Z_Z1-serving-A_arkit`. Zone labels are restricted to `[A-Za-z0-9-]`.

```
<session_id>/
  session.json                 # both modes; written at start, rewritten at stop (atomic replace)
  events.jsonl                 # both modes; warnings, interruptions, lock re-applies, thermal changes
  # --- ARKit mode ---
  frames.jsonl                 # one JSON object per KEPT frame, appended as written
  images/000000.jpg …          # kept frames, JPEG, sensor-native orientation (never rotated)
  depth/000000.png …           # 16-bit grayscale PNG, millimetres, 0 = no data; LiDAR resolution (256x192 [U])
  confidence/000000.png …      # 8-bit grayscale PNG, values 0/1/2 = ARConfidenceLevel low/medium/high
  trail.csv                    # every ARFrame at ≤10 Hz: t,x,y,z,yaw_deg,tracking  (coverage + debugging)
  # --- Dual-lens mode ---
  video_wide.mov, video_ultrawide.mov            # HEVC
  video_wide_frames.csv, video_ultrawide_frames.csv   # frame_index,pts_s  (session synchronization clock, seconds)
  motion.csv                   # CoreMotion device motion, 100 Hz: t,qx,qy,qz,qw,gx,gy,gz,ax,ay,az
```

### 1.2 `session.json`

All times are in seconds on the **host clock**, which is the same timebase as `ARFrame.timestamp`. `CMLogItem.timestamp` is documented as "seconds since the device booted" [V]. Whether that equals the capture synchronization clock's host time is [U]; the pipeline does not depend on it.

```jsonc
{
  "schema_version": 1,
  "session_id": "20261112T061403Z_Z1-serving-A_arkit",
  "mode": "arkit",                       // "arkit" | "dual_lens"
  "zone": "Z1-serving-A",
  "note": "",                            // free text typed by the owner
  "app_version": "1.0 (1)",
  "device": { "model": "iPhone16,2", "system_version": "26.x" },
  "started_at_utc": "2026-11-12T06:14:03Z", "ended_at_utc": "…",
  "stop_reason": "user",                 // "user" | "thermal_critical" | "storage_low" | "interrupted"
  "camera_lock": {                       // per physical camera; ARKit mode has only "wide"
    "wide": { "exposure_duration_s": 0.008333, "iso": 640, "wb_gains": [2.01, 1.0, 1.73],
              "wb_temperature_k": 3600, "wb_tint": 0, "lens_position": 0.82,
              "geometric_distortion_correction": true },
    "ultrawide": { … }                   // dual-lens only
  },
  "arkit": {                             // null in dual-lens mode
    "world_id": "6F1C…",                 // UUID, new whenever the ARSession is (re)started or reset
    "world_alignment": "gravity",
    "video_format": { "width": 3840, "height": 2160, "fps": 30 },
    "depth_semantic": "sceneDepth",      // "sceneDepth" | "none"
    "video_hdr": false,
    "gating": { "min_translation_m": 0.15, "min_rotation_deg": 7, "min_interval_s": 0.2,
                "max_speed_m_s": 0.8, "max_angular_deg_s": 45 },
    "image": { "format": "jpeg", "quality": 0.9 }
  },
  "dual_lens": {                         // null in ARKit mode
    "streams": [ { "lens": "wide", "file": "video_wide.mov", "width": 1920, "height": 1440, "fps": 30,
                   "codec": "hevc", "bitrate_bps": 25000000, "complete": true },
                 { "lens": "ultrawide", … } ],
    "multicam_formats": { "wide": ["1920x1440@30", …], "ultrawide": [ … ] },   // everything isMultiCamSupported
    "hardware_cost": 0.71, "system_pressure_cost": 0.55,
    "stabilization": "off"
  },
  "counts": { "frames_seen": 0, "frames_kept": 0, "skipped_motion": 0, "skipped_tracking": 0, "dropped_queue": 0 },
  "warnings": { "too_fast_s": 0.0, "low_light_s": 0.0, "settings_drift_events": 0, "thermal_max": "nominal" }
}
```

**Details fixed by the app as built** (implemented in `tools/capture/ios/CaptureCore/Sources/CaptureCore/SessionFormat.swift`; the pipeline reads these):

- `dual_lens.streams[].complete` is `false` when that movie's writer failed (for example the app was sent to the background mid-recording): the `.mov` then holds only its finished 10-second fragments, and its frame CSV may list frames the movie lacks. The pipeline must not trust that CSV's tail. A stream that recorded no frames is left out of `streams` and its file deleted.
- Absent values are an explicit `null`, not a missing key: `arkit` / `dual_lens`, `ended_at_utc` and `stop_reason` in a session that was not closed, and a frame's `depth`, `confidence`, `exif_exposure_s`, `exif_iso`. `camera_lock` is `{}` when the cameras were not locked.
- CSV files have one header row with the column names of §1.1. `events.jsonl` lines are `{"t", "event", "detail"}`; events from before the recording started come first, so their `t` can precede the first frame.
- `counts` in dual-lens mode cover both lenses together. `frames_kept` always equals the number of lines in `frames.jsonl` (ARKit) or data rows in the two frame CSVs (dual-lens). `dropped_queue` counts writer-queue stalls, once each, not frames.
- `tracking` is `normal`, `not_available`, or `limited:` plus `initializing`, `excessive_motion`, `insufficient_features` or `relocalizing`.
- `motion.csv`: `gx,gy,gz` is rotation rate in rad/s; `ax,ay,az` is gravity plus user acceleration, in g.
- Depth is distance along the view axis. The fixture assumes the depth map covers the same field of view as the image (intrinsics scaled by `depth_w / w` and `depth_h / h`); whether that holds for the 16:9 4K format is settled on the device (checklist step 5).

### 1.3 `frames.jsonl` (ARKit mode, one line per kept frame)

```jsonc
{"i":123, "t":81234.567, "image":"images/000123.jpg", "depth":"depth/000123.png", "confidence":"confidence/000123.png",
 "w":3840, "h":2160, "K":[fx, fy, cx, cy],                 // pixels, for THIS image (ARCamera.intrinsics)
 "T_world_cam":[16 floats, row-major],                    // ARCamera.transform: camera -> ARKit world
 "tracking":"normal",                                     // "normal" | "limited:<reason>"
 "exposure_s":0.008333, "iso":640, "lens_position":0.82, "wb_gains":[2.01,1.0,1.73],   // read from the capture device
 "exif_exposure_s":0.008333, "exif_iso":640,              // from ARFrame.exifData (iOS 16+) [V]
 "speed_m_s":0.41, "angular_deg_s":12.0, "sharpness":183.2}   // gating inputs, logged for debugging
```

### 1.4 Coordinate conventions (and the test vectors both lanes must pass)

**ARKit world** (`worldAlignment = .gravity`) [V]:
- Right-handed, metres.
- **+Y up**: `(0,-1,0)` points along gravity.
- The origin is the device position when the session first ran.
- −Z is the initial camera heading projected onto the horizontal.

**ARKit camera space** (`ARCamera.transform` maps camera → world) [V, Apple docs]:
- **+X along the device's long axis** (to the right in `landscapeLeft`).
- **+Y up** in that orientation.
- **+Z out of the screen**, so the camera looks along **−Z**.

**Images:**
- `capturedImage` is in the **sensor-native landscape orientation** [V].
- `ARCamera.intrinsics` refers to that image, with the principal point measured from the top-left corner [V].
- The app saves images **unrotated**, so `K` applies directly.
- Pixel +u goes with camera +X; pixel +v goes with camera −Y.

**To COLMAP / OpenCV** (camera looks along +Z, +Y down), in `poses.py`:

```
F = diag(1, -1, -1)                       # flips camera Y and Z
R_wc_cv = R_wc_arkit @ F                  # columns = OpenCV camera axes in world
c       = t_wc                            # camera centre in world
R_cw    = R_wc_cv.T ;  t_cw = -R_cw @ c   # COLMAP stores world->camera (qvec from R_cw, tvec = t_cw)
```

**Test vectors.** Implement these as unit tests in both `CaptureCore` (Swift) and `poses.py` (pytest).

Setup: `K = [1000, 1000, 960, 540]` for a 1920×1080 image. Camera centre `c = (1, 1.5, 2)`. `R_wc = I`, so the camera looks along world −Z.

| World point | Expected pixel (u, v) |
|---|---|
| (1, 1.5, 0) | (960, 540) |
| (1.2, 1.5, 0) | (1060, 540) |
| (1, 1.7, 0) | (960, 440): world up appears as image up |
| (1, 1.5, 4) | behind the camera, so the projection is rejected |

**ARKit world → renderer frame** (architecture.md §4.1: +Y up, metres, floor at y = 0, +X along the main serving line):
- ARKit already has +Y up and metres. The remaining transform is a **rigid yaw about Y plus a translation**, read from `frame.json` (§3.3, stage 6).
- Never scale ARKit data.
- SfM data is first mapped into an ARKit world by Sim(3), then to the renderer frame the same way.

### 1.5 SplatKing export (backup input)

- **Format:** a zip containing images, `splatpack.json`, and (in LiDAR mode) a COLMAP model [V, App Store description].
- **COLMAP's world frame in that model** (ARKit world? gravity-up?) is **[U]**. `ingest.py` treats it as "a posed clip in an unknown metric frame":
  - its camera centres serve as a scale reference;
  - its up axis is checked against the floor fit, not assumed.

---

## 2. iOS app (`tools/capture/ios/`)

### 2.1 Project layout

```
tools/capture/ios/
  AFDCCapture.xcodeproj
  AFDCCapture/                      # app target, SwiftUI, iOS 26 deployment target, iPhone only
    AFDCCaptureApp.swift            # @main
    ContentView.swift               # the one screen (§2.5)
    TrailMapView.swift              # SwiftUI Canvas, top-down trail
    ARKitRecorder.swift             # ARSession delegate, gating, hand-off to SessionWriter
    DualLensRecorder.swift          # AVCaptureMultiCamSession + 2 AVAssetWriters + CoreMotion
    CameraLock.swift                # lock/unlock exposure, WB, focus on an AVCaptureDevice (used by both modes)
    ImageEncoding.swift             # CVPixelBuffer -> JPEG; depth Float32 -> 16-bit PNG mm; confidence -> 8-bit PNG
    Info.plist                      # NSCameraUsageDescription, NSMotionUsageDescription, UIFileSharingEnabled=YES,
                                    # LSSupportsOpeningDocumentsInPlace=YES, UIRequiredDeviceCapabilities: arkit
  CaptureCore/                      # local Swift package, NO ARKit/AVFoundation imports, tested with `swift test`
    Package.swift
    Sources/CaptureCore/
      SessionFormat.swift           # Codable structs for §1.2/§1.3 + atomic JSON write + JSONL append
      PoseMath.swift                # §1.4 conversions, yaw extraction, speed/angular speed from two poses
      FrameGate.swift               # keep/skip decision (§2.2) as a pure function
      Warnings.swift                # warning rules (§2.5) as pure functions of numbers
      ExposureMath.swift            # ISO for a target shutter at equal brightness; clamping
    Tests/CaptureCoreTests/         # §1.4 vectors, gating table, warning table, session.json round-trip
```

- The app links `CaptureCore` as a local package.
- Bundle ID: `edu.stanford.<owner>.afdccapture`. The owner sets it, using the existing signing team.

### 2.2 ARKit mode

**Configuration** (in `ARKitRecorder.start()`):

1. Create `ARWorldTrackingConfiguration()` and set `worldAlignment = .gravity`.
2. Depth: set `frameSemantics = [.sceneDepth]` if `supportsFrameSemantics(.sceneDepth)` [V]. Use the per-frame `sceneDepth`, not `smoothedSceneDepth`: the smoothed one averages across frames [V], which blurs depth relative to that frame's pose.
3. Video format: `videoFormat = ARWorldTrackingConfiguration.recommendedVideoFormatFor4KResolution ?? <largest supportedVideoFormats entry>`.
   - WWDC22 says 4K is **3840×2160 at 30 fps**, on iPhone 11 and later [V, WWDC22 session 10126].
   - **Whether 4K runs together with `.sceneDepth` is [U].** At runtime, check that the first frame has `sceneDepth != nil` and `capturedImage` is 3840×2160. If not, fall back to the largest format that delivers depth, and log which one was chosen.
4. `videoHDRAllowed = false`.
5. `isAutoFocusEnabled = true`; focus is then locked through the device (below).
6. No plane detection, no scene reconstruction, no people occlusion: they cost CPU and GPU and we do not use them.

**Locking camera settings under ARKit:**
- Use `ARWorldTrackingConfiguration.configurableCaptureDeviceForPrimaryCamera` (iOS 16+) [V]. Lock it, apply the settings in §2.4, then unlock.
  - Apple: "By altering the device's configuration, your app indirectly adjusts the visual properties of each AR frame's capturedImage."
  - WWDC22 names "exposure or white balance" and "triggering focus events" as things you can control [V].
- **Cannot be changed under ARKit:** frame rate and resolution (fixed by `videoFormat`). The exposure duration must fit within one frame interval: 1/30 s at 30 fps, so 1/120 s is fine.
- **Whether ARKit keeps or resets these settings** after an interruption, a relocalization or a backgrounding is [U]. The app handles this in three ways:
  - (a) it re-applies the stored lock on `sessionInterruptionEnded` and logs this to `events.jsonl`;
  - (b) it records the device's `exposureDuration`, `iso`, `lensPosition` and `deviceWhiteBalanceGains` with every kept frame, plus the EXIF exposure and ISO from `ARFrame.exifData` [V];
  - (c) it shows a **"settings drift"** warning when the EXIF exposure or ISO differs from the lock by more than 5%.

**Frame selection** (`FrameGate`, a pure function, run at 30 Hz on the AR delegate queue). Keep frame *f* if all of the following hold:
- tracking state is `.normal`;
- **and** at least 0.2 s has passed since the last kept frame;
- **and** (camera translation since the last kept frame ≥ 0.15 m **or** rotation ≥ 7°);
- **and** linear speed ≤ 0.8 m/s **and** angular speed ≤ 45°/s. Both speeds are computed from the poses over the last ~0.2 s.

Effect: at a 0.4 m/s walk this keeps about 2.5 frames/s.

Also compute a cheap **sharpness score** for logging only: the variance of a Laplacian over a 1/8-scale luma, using vImage. The app does not reject frames on sharpness; the pipeline does. Skipped frames are counted by reason in `counts`.

**Per kept frame:** copy `capturedImage` and the depth and confidence buffers (retain, don't hold the `ARFrame`), then hand them to the writer queue (§2.6). The values written are listed in §1.3.

**Encoding:**
- Image: JPEG at quality 0.9 via ImageIO, after converting YCbCr full-range → sRGB with Core Image. About 2–3 MB per 4K frame [U].
- Depth: `Float32` metres × 1000, rounded, written as a 16-bit PNG (0 = invalid or NaN; clamp to 65535).
- Confidence: 8-bit PNG.

JPEG and PNG are chosen so that the pipeline, COLMAP and Brush read them with no conversion step.

**Clips and frames:**
- One `ARSession` runs for as long as ARKit mode is open. Record → stop creates a session folder.
- Clips recorded in the same running session share `arkit.world_id`, so the trail map shows them together.
- A new `world_id` is generated on any `run(_:options:)` with reset, after a tracking failure that needs a reset, or after the app is backgrounded.
- **No `ARWorldMap` persistence.** At hall scale, ARKit drift makes cross-clip ARKit frames only roughly consistent anyway, and `align.py` solves a separate Sim(3) per world (§3.3). That makes shared frames unnecessary for the pipeline.

### 2.3 Dual-lens mode

**Session setup:**
- `AVCaptureMultiCamSession` (iOS 13+) [V].
- Two inputs: `.builtInWideAngleCamera` and `.builtInUltraWideCamera`, both back-facing.
- One `AVCaptureVideoDataOutput` per input, connected with `addInputWithNoConnections` and `addOutputWithNoConnections` plus explicit `AVCaptureConnection`s, as in Apple's multi-cam sample pattern.

**Formats:**
- Only formats with `isMultiCamSupported == true` may be used [V].
- For each device, pick the **largest** such format at 30 fps, preferring 4:3.
- After configuring, check `hardwareCost ≤ 1.0` [V] (above 1.0 the session cannot run). Also check `systemPressureCost`; above 1.0 the session can run only briefly [V].
- If either check fails, step both devices down to the next size and retry.
- Write every multicam-supported format into `session.json` so the owner can see what is possible.
- **Whether 4K per lens is possible on the iPhone 15 Pro Max is [U].** I found no Apple table, and third-party sources disagree. Expect 1920×1440 or 1920×1080 per lens until the device check proves otherwise. Treat this mode as **wide-context video**; the detail comes from ARKit 4K frames.

**Camera settings:**
- Lock each device separately (§2.4), at the **same shutter (1/120 s)** and **the same white balance temperature/tint**. Each lens gets its own ISO, chosen at lock time to match brightness, because the apertures differ.
- Set `isGeometricDistortionCorrectionEnabled` to its default (`true` where supported [V]) and record it.
- Video stabilization **off** (`preferredVideoStabilizationMode = .off`, which is the default [V]).
- HDR video off; colour space sRGB.

**Writing:**
- One `AVAssetWriter` per stream, HEVC (`AVVideoCodecType.hevc`).
- Average bitrate: **50 Mb/s at ≥ 3840 px**, **25 Mb/s** below that.
- `expectsMediaDataInRealTime = true`.
- Both writers start their sessions at the **first presentation time seen on either output**, so the two files share t = 0.
- Each frame's `pts_s` goes into `video_*_frames.csv`.
- All sample-buffer timestamps are on the session's `synchronizationClock` [V].
- How tightly the two sensors' exposures are synchronized is [U]. The pipeline treats the two streams as independent videos.

**CoreMotion:**
- `CMMotionManager.deviceMotion` at 100 Hz with `.xArbitraryZVertical`, written to `motion.csv`.
- **Recorded for later; the pipeline does not consume it.** Pipeline v1 only reports gravity consistency.

### 2.4 Camera lock procedure (shared by both modes, `CameraLock.swift`)

1. **Preview in auto.** The owner points the camera at a representative bright surface (a counter under the lights) and taps **Lock**.
2. **Exposure.** Read the auto-exposure values (`exposureDuration`, `iso`).
   - Target shutter **1/120 s**: at 60 Hz mains, LED lights flicker at 120 Hz.
   - New ISO = `iso × (exposureDuration / (1/120))`, clamped to the active format's `minISO…maxISO` [V].
   - Apply with `setExposureModeCustom(duration:iso:)` [V].
   - If the ISO clamps at `maxISO`, show the **low-light** warning and offer 1/60 s.
3. **White balance.** `setWhiteBalanceModeLocked(with:)` [V], using the current gains. Alternatively, a Kelvin/tint field converted to gains with `deviceWhiteBalanceGains(for:)` (the conversion API name is [U]). Gains are clamped to `1…maxWhiteBalanceGain` [V].
4. **Focus.** `setFocusModeLocked(lensPosition: current)` [V]. In dual-lens mode, do this per device.
5. **Reuse last lock.** A button reapplies the previous session's stored values (shutter, ISO, Kelvin and tint, lens position), so zones shot on different nights match.

### 2.5 UI: one screen

From top to bottom:

- **Mode** segmented control: ARKit / Dual-lens. Disabled while recording.
- **Zone label** text field, plus a picker of recent labels.
- **Lock row:**
  - **Lock** / **Reuse last lock** buttons;
  - a readout `1/120 · ISO 640 · 3600 K · focus 0.82`;
  - the readout turns red on drift.
- **Warnings strip.** Pure rules in `Warnings.swift`; each shows as a banner while active and is logged on change:
  - **Too fast:** speed > 0.8 m/s or angular speed > 45°/s for 0.5 s.
  - **Low light:** ISO at `maxISO`.
  - **Tracking limited:** ARKit tracking reason.
  - **Storage:** < 20 GB free warns; < 5 GB stops recording cleanly (`volumeAvailableCapacityForImportantUsage` [V]).
  - **Thermal:** `.serious` warns; `.critical` stops cleanly (`ProcessInfo.thermalState` [V]).
  - **Settings drift.**
- **Trail map** (ARKit mode only):
  - top-down x/z of camera positions from `trail.csv` data, for the current world;
  - a 1 m grid and a heading arrow;
  - kept-frame dots coloured by clip.
  - It auto-fits, and pinch zooms. It exists so gaps are visible on site.
- **Camera preview.** For ARKit mode use an `ARSCNView` or a plain Metal layer with no virtual content; for dual-lens mode, two small previews.
- **Counters:** elapsed time, frames kept, GB free.
- **Record / Stop** button.

### 2.6 Writing, thermal, storage

- **Writer queue.** One serial `DispatchQueue` per session does all encoding and file I/O, so the AR delegate never blocks.
  - If more than **8** frames are queued, drop new kept frames and count them in `dropped_queue`. A non-zero count means the gating is too eager for the encoder.
- **File writes.** `frames.jsonl` and `events.jsonl` are appended and flushed per line. `session.json` is written with a temp file and atomic rename at start, every 30 s, and at stop. A crash therefore leaves a readable session.
- **Data rates [U]:**
  - ARKit: about 2.5 frames/s × ~2.6 MB ≈ **6–7 MB/s, about 24 GB/h**.
  - Dual-lens: about 2 × 25 Mb/s ≈ **23 GB/h**.
  - The phone needs **≥ 200 GB free** for a capture night.
- **Thermal [U]:** 4K ARKit plus depth plus JPEG encoding for ~30 min has not been measured. The on-device checklist includes a 20-minute soak.

### 2.7 Getting data off the phone

- **Primary:** `tools/capture/pipeline/pull_from_phone.sh`, a wrapper around Xcode's `devicectl`. Over USB-C it needs no app UI and is scriptable.
  - `xcrun devicectl device info files --device <name> --domain-type appDataContainer --domain-identifier <bundle-id>` lists the sessions.
  - `xcrun devicectl device copy from --device <name> --domain-type appDataContainer --domain-identifier <bundle-id> --source Documents/sessions/<id> --destination raw/<id>` copies one [V, `--help` on Xcode 27.2].
  - It skips sessions already present locally (by name) and verifies file counts against `session.json`.
  - Using a USB 3 cable is recommended; the cable shipped with the phone may be USB 2 [U].
- **Fallback:** Finder → device → Files → AFDCCapture, drag out. This works because of `UIFileSharingEnabled`.
- **Not used:** AirDrop, which is not workable for tens of GB.
- **Deleting a session on the phone:** a swipe in an in-app list of sessions, with confirmation.

### 2.8 Verification

**Without a device** (builder lane, required before handing over):
1. `cd tools/capture/ios/CaptureCore && swift test` passes. It covers:
   - the §1.4 vectors;
   - a table of `FrameGate` cases (still, slow, fast, rotated, limited tracking);
   - a table of `Warnings` cases;
   - `ExposureMath` (ISO scaling and clamping);
   - a `session.json` encode → decode round trip;
   - `frames.jsonl` append.
2. `xcodebuild -project tools/capture/ios/AFDCCapture.xcodeproj -scheme AFDCCapture -destination 'generic/platform=iOS' build` succeeds, with code signing allowed to be skipped (`CODE_SIGNING_ALLOWED=NO`).
3. A unit test writes a **fake ARKit session** (3 frames, synthetic image, depth and confidence) through the same `SessionWriter` code. The checked-in output under `tools/capture/pipeline/tests/fixtures/fake_arkit_session/` is what the pipeline's tests ingest. **This fixture is the cross-lane contract test.**

**On-device checklist** (the owner runs it; expected results in brackets):

| # | Step | Expected |
|---|---|---|
| 1 | Install from Xcode on the iPhone 15 Pro Max; open ARKit mode | Preview runs. `session.json` shows `video_format` = 3840×2160 at 30 and `depth_semantic: sceneDepth`. **If 4K + depth fails, note which format the app chose.** |
| 2 | Point at a lit counter, tap Lock | Readout shows 1/120 s and an ISO within the format's range |
| 3 | Record 60 s walking slowly around a room, then stop | About 120–180 frames kept; `dropped_queue` = 0; trail shows the loop |
| 4 | `pull_from_phone.sh`, then `uv run tools/capture/pipeline/check_session.py raw/<id>` | Reports: all files present; **EXIF exposure and ISO constant (spread < 5%)**; lens position constant; depth PNG size printed (expect 256×192 [U]); fraction of high-confidence depth |
| 5 | `uv run tools/capture/pipeline/inspect_session.py raw/<id>` → open `points.ply` in any viewer (or SuperSplat) | The fused LiDAR points form a clean room: walls are flat, not doubled or smeared. **This proves the §1.4 pose and intrinsics conventions on real data.** |
| 6 | Walk fast on purpose | "Too fast" banner shows; `skipped_motion` rises |
| 7 | Cover the lens / go dark | "Low light" banner when ISO hits max |
| 8 | Switch to Dual-lens. Read the format list in `session.json` | Record the max multicam resolution per lens **and send it to the coordinator** (settles the open question) |
| 9 | Record 60 s dual-lens; pull; `check_session.py` | Two `.mov` files of equal duration (±1 frame time). Frame CSVs have ~1800 rows each. ffprobe shows HEVC at the expected size and bitrate. |
| 10 | 20-minute ARKit soak in a warm room | Note the thermal state over time and any frame drops. No crash; `session.json` is complete. |
| 11 | Background the app mid-recording, return | Recording has stopped cleanly with `stop_reason: interrupted`; a new `world_id` on the next clip |
| 12 | Lock, record, stop, then **Reuse last lock** on a new clip | Same values in both `session.json` files |

---

## 3. Processing pipeline (`tools/capture/pipeline/`)

### 3.1 Layout and conventions

```
tools/capture/pipeline/
  README.md                 # the stage table below, copied, plus "run the test clip" in 10 commands
  pull_from_phone.sh
  check_session.py  inspect_session.py
  ingest.py  extract_frames.py  mask_people.py  sfm.py  align.py  poses.py
  train_brush.sh  cleanup.py  build_rad.sh  write_scene.py  publish.sh
  tools/personmask.swift    # compiled on first use by mask_people.py: swiftc -O personmask.swift -o personmask
  farmshare/  env.sh  first_login_check.sh  setup_env.sh  upload.sh  download.sh
              sfm.sbatch  train.sbatch  submit.sh  gsplat_masks.patch
  tests/  fixtures/fake_arkit_session/  test_poses.py  test_ingest.py  test_align.py  test_write_scene.py
```

- **Every Python script** is a standalone `uv run` script with inline dependencies (`# /// script` block), matching `tools/eda/`. Allowed dependencies: `numpy`, `pillow`, `opencv-python-headless`, `pycolmap==4.2.1` (Mac) / `pycolmap-cuda12==4.2.1` (FarmShare), `plyfile`.
- **Every script:**
  - takes `--work <dir>`;
  - prints what it read and wrote;
  - exits non-zero with a one-line reason on failure;
  - writes a small `reports/<stage>.json` summary.
- **Work directory** (outside git, e.g. `~/capture-work/<project>/`):

```
raw/<session_id>/                 # untouched phone copies (and splatking/<name>.zip)
work/
  clips.json                      # from ingest: one entry per clip (source kind, path, world_id, zone)
  images/<clip>/<name>.jpg        # training-resolution frames (long edge 1920 px), masked pixels blacked out
  masks/<clip>/<name>.jpg.png     # white = keep, black = ignore (person); same name + ".png"
  arkit/<clip>.json               # per kept frame: name, K (scaled to 1920), T_world_cam, world_id
  colmap/database.db  colmap/sparse/0/    # SfM output (arbitrary frame)
  sparse/0/                       # aligned model: metric, renderer frame. W itself is then a standard COLMAP
                                  # dataset (images/ + masks/ + sparse/0) that Brush and gsplat both read directly
  frame.json                      # hand-edited: yaw, origin, floor, crop box (stage 6)
  train/…  splat/master.ply  splat/clean.ply  splat/hall.rad
  reports/*.json
```

**Naming.** COLMAP image names are `<clip>/<name>.jpg`. Masks use `<clip>/<name>.jpg.png`, which is what COLMAP's `mask_path` expects. Brush finds a mask whose stem equals the image file name [V, `find_mask_path` in Brush]. gsplat's patch looks it up the same way.

### 3.2 Installing on the Mac (once)

- `uv` is used by `tools/eda/` already; ffmpeg, Rust and Xcode are installed.
- **pycolmap:** no install step; it comes through `uv`'s inline dependencies.
  - Wheels exist for macOS arm64 on Python 3.10–3.13. Scripts pin `requires-python = ">=3.12,<3.14"`, because the local Python is 3.14 and there is no cp314 wheel [V].
- **Brush:**
  ```
  cargo install --git https://github.com/ArthurBrussee/brush --rev 1388f74c6fe0236f68ee4915564bf00e9d2e3747 brush-cli --locked
  ```
  - That commit is `main` as of 2026-10-03. It includes training in metres, masks and the max-splat cap.
  - The binary is `~/.cargo/bin/brush-cli` [V, `apps/brush-cli/Cargo.toml`].
  - The v0.3.0 release binary (Sep 2025) predates several flags; do not use it.
- **build-lod:** provided by the renderer's `tools/scripts/build-rad.sh` (Lane E). Before that exists, use the existing build at `<scratchpad>/architecture/ref/spark-src/rust/target/release/build-lod`, or `cargo build --release` in Spark v2.4.0's `rust/build-lod`.

### 3.3 Stages

All commands are run from the repo root as `uv run tools/capture/pipeline/<script> --work W …`.

**Stage 1. `pull_from_phone.sh`**
- In: the device and a bundle ID. Out: `raw/<id>/`.
- Command: `pull_from_phone.sh W [--only <id>]`.
- Worked if: the counts match `session.json`.

**Stage 2. `check_session.py` / `inspect_session.py`**
- In: `raw/<id>`. Out: a report, and `points.ply` (from LiDAR, confidence = 2, every 4th pixel, every 5th frame).
- Worked if: §2.8 items 4 and 5.

**Stage 3. `ingest.py`**
- In: `raw/*` (all three kinds). Out: `work/clips.json`, `work/arkit/*.json`.
- Command: `ingest.py --work W raw/A raw/B raw/splatking/x.zip`.
- Worked if: `clips.json` lists every clip with kind `arkit`, `dual_lens` or `splatking`, and the fixture test passes.

**Stage 4. `extract_frames.py`**
- In: the clips. Out: `images/<clip>/*.jpg` at a 1920 px long edge (JPEG q95) and `reports/frames.json`.
- Command: `extract_frames.py --work W`.
- What it does:
  - **Video:** `ffmpeg -i X.mov -vf fps=4 -q:v 2` into a temp folder, then keep the sharpest frame in each 0.5 s window (variance of Laplacian with OpenCV).
  - **ARKit frames:** drop frames whose sharpness is below 0.5 × the clip median, then resize and scale `K` by the same factor.
- Worked if: the report shows kept and dropped counts per clip, and the dropped share is under 30%.

**Stage 5. `mask_people.py`**
- In: `images/`. Out: `masks/` (dilated 15 px), with person pixels in `images/` blacked out.
- Command: `mask_people.py --work W`. Compiles `tools/personmask.swift` on first run.
- What `personmask` does:
  - Uses `VNGeneratePersonInstanceMaskRequest` (macOS 14+) [V] on every frame.
  - If that request returns nothing, it uses `VNGeneratePersonSegmentationRequest` with `.accurate` quality (macOS 12+) [V].
- **As built (2026-11-10), after a smoke run and the lead's review:**
  - Vision's mask requests invent people on pipes and blank walls, so by default a frame is masked only if Vision also finds a body box or a face in it (the mask itself is not cropped to those boxes). The price: a person both detectors miss gets no mask.
  - `--strict` skips that gate and masks whatever the requests return. Use it for any clip shot while people were around, where a lost patch of wall is the cheaper error.
  - Every frame is then reviewed by a person: `reports/mask_review/NNN.jpg` shows all frames in capture order, 80 to a sheet, masked area tinted. `--drop NAME …` removes a frame that shows someone; `--reviewed` records that the sheets were looked at (it goes stale when any image or mask changes).
  - `farmshare/upload.sh` refuses to run until every frame has a mask and the review is recorded. This is the project's privacy gate: FarmShare is not approved for personal information.
  - What this promises: every frame went through Vision and was seen by a person before upload. What it cannot: that Vision found everyone, or that the reviewer noticed every miss.
- Worked if: the report lists frames containing people per clip, and the review sheets show people covered and nothing else.

**Stage 6. `sfm.py`**
- In: `images/`, `masks/`. Out: `colmap/sparse/0` and `reports/sfm.json`.
- Command: `sfm.py --work W [--mapper global|incremental] [--gpu]`.
- What it does:
  1. `pycolmap.extract_features` with `ImageReaderOptions.mask_path = masks`, `camera_mode = PER_FOLDER` (one camera per clip) and `camera_model = OPENCV`. Masks remove features on people.
  2. `match_sequential` with `overlap = 10` and `loop_detection = True`, with `vocab_tree_path = ""`. Empty means COLMAP downloads its default tree [V, `controllers/pairing.cc`]. pycolmap's default is `"."`, so it must be overridden.
  3. `global_mapping` by default, or `incremental_mapping` [V, pycolmap 4.2.1 API].
- Worked if: the report shows registered / total images per clip (target ≥ 95%), mean reprojection error (< 1.5 px), the number of models (target 1), and the point count.

**Stage 7. `align.py`**
- In: the SfM model, `arkit/*.json` and `frame.json`. Out: `sparse/0` (aligned) and `reports/align.json`.
- Command: `align.py --work W`. First run: `align.py --work W --init-frame` writes a starter `frame.json` (below).
- Worked if:
  - per ARKit world, the Sim(3) inlier ratio is ≥ 80%;
  - the **scale spread across worlds is < 2%**;
  - the floor-fit RMS is < 2 cm;
  - a known tape distance (`frame.json.checks`) is within 2%.

**Stage 8 (Mac). `train_brush.sh`**
- In: `W` (`images/`, `masks/`, `sparse/0`). Out: `splat/master.ply`.
- Command: `train_brush.sh W [iters=30000] [max_splats=1500000]`.
- Worked if: the eval PSNR printed by Brush is above ~22 dB on the test room, and the PLY opens in SuperSplat with the floor at y ≈ 0.

**Stage 8 (FarmShare).** See §4.
- In: `W` (uploaded). Out: `train/…/ply/point_cloud_*.ply` → `splat/master.ply`.
- Worked if: the trainer's eval PSNR and the rendered eval images in `train/…/renders/` look right.

**Stage 9. `cleanup.py`**
- In: `master.ply`, `frame.json`. Out: `splat/clean.ply` and `reports/cleanup.json`.
- Command: `cleanup.py --work W`.
- What it does:
  - keeps splats inside `frame.json.crop_box`, with **y ≥ −0.02**;
  - drops splats with opacity < 0.02;
  - writes the standard opacity logit;
  - then hands off to SuperSplat for manual floaters and people, with the output saved back to `clean.ply`.
- Worked if: the removed counts are reported and the crop matches the walkable floor.

**Stage 10. `build_rad.sh`**
- In: `clean.ply`. Out: `splat/hall.rad`.
- Command: `build_rad.sh W [--max-sh 2] [--cluster-sh]`. It calls `tools/scripts/build-rad.sh` if present, otherwise `build-lod --quality --max-sh=N [--cluster-sh]`.
- Worked if: it prints the size in MB, the splat count and MB per million. The file stays under the budget in architecture.md §13.1.

**Stage 11. `write_scene.py`**
- In: `hall.rad`, the aligned cameras, `frame.json`. Out: `<scene-dir>/scene.json`.
- Command: `write_scene.py --work W --id room-test --out public/scenes/room-test/`.
- Worked if: `pnpm validate-scene public/scenes/room-test/scene.json` passes (renderer Lane E).

**Stage 12. `publish.sh`**
- In: the scene dir. Out: R2 objects, or a local copy.
- Command: `publish.sh local room-test`, or `publish.sh r2 arrillaga v3`.
- Worked if: `?scene=<id>` reaches `ready` in the renderer.

**`align.py` in detail.** It is about 150 lines of numpy plus pycolmap and has the most math in the pipeline.

1. **Match cameras.** For each ARKit world *w*, collect pairs of (SfM camera centre, ARKit camera centre) by image name.
2. **Per-world Sim(3).** Run `pycolmap.estimate_sim3d_robust(src=SfM, tgt=ARKit_w)` [V, pycolmap 4.2.1] with a 0.10 m inlier threshold. This gives scale *s_w*, rotation *R_w* and translation *t_w*.
3. **Pick the reference world**: the one with the most inliers. Report every world's scale relative to it; that spread is the metric-consistency check. Report the angle between each world's +Y mapped into the reference frame and the reference +Y (gravity agreement; expect < 1°).
4. **Apply.** Transform the reconstruction with the reference Sim(3) (`Reconstruction.transform(Sim3d)`). The model is now in ARKit world *ref*: metres, +Y up.
5. **Floor.** RANSAC a plane with normal within 5° of +Y, using sparse points lying more than 1.0 m below the median camera height. The floor height is that plane's y.
6. **Renderer frame.** Read `frame.json`:
   ```json
   { "yaw_deg": 0.0,
     "origin_xz": [0.0, 0.0],
     "floor_y": "auto",
     "crop_box": { "min": [-30, -0.02, -25], "max": [30, 4.0, 25] },
     "checks": [ { "label": "room width wall-to-wall", "a_image": "…", "b_image": "…", "metres": 4.12 } ]
   }
   ```
   - `yaw_deg` rotates about +Y so that +X runs along the main serving line.
   - `origin_xz` is the point (in the aligned frame) that becomes x = z = 0: the centre of the walkable bounding box for the hall; the room centre for the test.
   - `--init-frame` writes this file with `yaw_deg: 0`, `origin_xz` = mean of camera x/z, `floor_y: "auto"`, and a crop box of the camera bounding box ± 3 m.
   - The owner edits it after looking at the result.
   - **Fallback when SfM fails for a clip:** `align.py --arkit-only <clip>` builds a COLMAP model straight from ARKit poses (§1.4 conversion) and triangulates points with pycolmap. That clip's poses are then ARKit's own.
7. **Write.** Apply the yaw and translation (scale 1). Write `sparse/0`. Print the 4×4 for each step into `reports/align.json`, so `scene.json.capture` can record the chain.

### 3.4 Training details

**Brush** (`train_brush.sh`, flags read from source at the pinned commit [V]):

```
brush-cli W --total-train-iters 30000 --max-splats 1500000 --sh-degree 2 --render-mode mip \
  --max-resolution 1920 --eval-split-every 30 --eval-save-to-disk \
  --export-path W/train/brush --export-name 'splat_{iter}.ply' --export-every 30000
cp W/train/brush/splat_30000.ply W/splat/master.ply
```

- `--render-mode mip` gives anti-aliased training, matching the renderer's `splatRender.antialiased: true`.
- Brush reads COLMAP's `sparse/0` + `images/` and finds masks under `masks/` [V].
- Whether `--export-path` is relative to the dataset's parent is stated in the help text ("relative to the dataset's parent directory") [V]. Pass an absolute path.

**gsplat (FarmShare).**
- Pin: `nerfstudio-project/gsplat@512d366b67073d77ca099ede742683c165dfc23b` (2026-09-19). `examples/requirements.txt` pins `torch==2.9.1` [V].
- The trainer **already applies a per-pixel mask to L1 and SSIM** when `data["mask"]` is present (`simple_trainer.py` ~L956) [V]. The COLMAP dataset supplies only a per-camera undistortion mask today.
- `farmshare/gsplat_masks.patch` changes **only `examples/datasets/colmap.py` `Dataset.__getitem__`**, about 15 lines:
  - if `<data_dir>/masks/<image_name>.png` exists, read it;
  - apply the **same** `cv2.remap` and ROI crop as the image (and the same patch crop);
  - set `data["mask"]` to `(mask > 127)` AND the existing camera mask.
- Two settings matter:
  - **Train at `--data_factor 1`.** Frames are already at 1920 px. gsplat otherwise writes a resized **PNG** copy of every image (`_resize_image_folder`, `images_2_png`) [V], about 40 GB for the hall.
  - **Set `--normalize_world_space False`**, or the exported PLY is not in our frame [V, default `True`].

### 3.5 `write_scene.py` → starter `scene.json` (architecture.md §12.1)

```jsonc
{ "version": 1, "id": "room-test",
  "splats": [ { "id": "hall", "url": "splats/hall.rad", "paged": true, "bytes": <size>, "splats": <count> } ],
  "splatRender": { "antialiased": true, "maxSh": { "desktop": <max-sh used>, "mobile": 0 } },
  "cutouts": [], "models": [], "anchors": [],
  "views": [ { "id": "start", "pose": <first ARKit camera of the reference world, mapped; pitch 0> } ],
  "nav": { "eyeHeight": 1.6, "radius": 0.3,
           "walkable": [ <convex hull of camera x/z, shrunk 0.5 m> ], "obstacles": [],
           "spawn": <same as the start view> },
  "capture": { "transform_chain": <from reports/align.json>, "sessions": [<ids>], "trainer": "brush@1388f74 | gsplat@512d366",
               "build_lod": "spark v2.4.0 --quality --max-sh=N [--cluster-sh]", "mb_per_million": <n>, "frame": <frame.json> } }
```

- The convex-hull walkable area is a **starter only**. For the hall, the owner draws polygons in Blender over the LiDAR mesh (02-3d-capture.md §5.4) and pastes them in.
- Anchors and cutouts are authored later with the renderer's `?debug` pick tool.

---

## 4. FarmShare scripts (`tools/capture/pipeline/farmshare/`)

These follow the owner's known-good conventions from Feb 2026. **No containers**, unless the gsplat CUDA build fails with the module toolchain; in that case use Apptainer with `docker://pytorch/pytorch:2.9.1-cuda12.8-cudnn9-devel` [V, tag exists]. Only that one dependency would justify a container.

| File | Runs on | What it does |
|---|---|---|
| `env.sh` | Mac (sourced) | `FARMSHARE_USER` (required), `FS_LOGIN=rice.stanford.edu`, `FS_DTN=dtn.farmshare.stanford.edu`, `FS_ROOT=/farmshare/user_data/$FARMSHARE_USER/capture` |
| `first_login_check.sh` | FarmShare login node | Prints the facts the docs no longer state (below), then submits a 5-minute GPU job that prints the GPU-side facts |
| `setup_env.sh` | FarmShare (once, inside `srun -p gpu --gres=gpu:1 --time=1:00:00 --pty bash`) | Loads `python/3.13.5` and `cuda/12.x` (the highest 12.x that `module avail cuda` lists; record it). Creates venv `~/venvs/capture`. Installs: `pip install torch==2.9.1 --index-url https://download.pytorch.org/whl/cu128` (a cp313 manylinux wheel exists [V]), `pycolmap-cuda12==4.2.1` [V], `numpy opencv-python-headless pillow plyfile`. Clones gsplat at the pin into `~/gsplat`, `git apply gsplat_masks.patch`, then `TORCH_CUDA_ARCH_LIST=8.9 pip install ~/gsplat` and `pip install -r ~/gsplat/examples/requirements.txt`. Ends with `python -c "import gsplat, pycolmap, torch; print(torch.cuda.get_device_name(), pycolmap.has_cuda)"`. |
| `upload.sh` | Mac | `rsync -avP --partial` of `W/{images,masks,arkit,clips.json,frame.json}` plus `sparse/` and `colmap/` if they exist → `$FARMSHARE_USER@$FS_DTN:$FS_ROOT/<project>/`. Also copies `tools/capture/pipeline/*.py` to `$FS_ROOT/pipeline/`. |
| `sfm.sbatch` | FarmShare | `sfm.py --gpu` then `align.py` on the uploaded work dir (the same Python files, copied by `upload.sh`) |
| `train.sbatch` | FarmShare | gsplat `simple_trainer.py mcmc --data_dir $FS_ROOT/<project> --data_factor 1 --normalize_world_space False --antialiased --strategy.cap-max $CAP --max_steps $STEPS --save_ply --result_dir $FS_ROOT/<project>/train/$SLURM_JOB_ID` (check flag spellings with `--help` once; tyro booleans [U]) |
| `submit.sh` | FarmShare | `sbatch sfm.sbatch`, then `sbatch --dependency=afterok:<id> train.sbatch` |
| `download.sh` | Mac | `rsync` back `train/<job>/ply/*.ply`, `renders/`, `stats/` and `reports/` |

**Job header** (owner's, verbatim):

```
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --mem=64G
#SBATCH --cpus-per-task=8
#SBATCH --time=48:00:00
```

A shorter `--time` (for example 12 h) may start sooner through backfill.

**`first_login_check.sh` prints:**
- `hostname`;
- `sinfo -p gpu -o "%N %G %c %m %l"` (nodes, GPUs, CPUs, memory, time limit);
- `sacctmgr -nP show qos format=name,maxwall,maxtrespu,maxjobspu,maxsubmitpu`;
- `sacctmgr -nP show assoc user=$USER format=account,partition,qos`;
- `df -h $HOME /farmshare/user_data/$USER /scratch/users/$USER 2>/dev/null`;
- `quota -s 2>/dev/null`;
- `module avail python cuda 2>&1 | tail -20`.

The GPU job prints:
- `nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv`;
- `nvcc --version` after `module load cuda`;
- `df -h /tmp`.

Paste the output into `tools/capture/pipeline/farmshare/FACTS.md` (by hand).

**Data volume [U]:**
- Hall: about 10k frames × ~0.6 MB ≈ 6 GB of frames, plus masks, about 10–20 GB in total.
- Test clip: under 1 GB.

---

## 5. Acceptance

### 5.1 Test clip: end to end on the Mac (the owner shoots; about 30 min on site)

**Room (owner's decision, 2026-11-10):** the owner's own dorm room, a small single. It stands in for "an ordinary, furnished, lit room"; record one tape-measured wall-to-wall distance. The test proves the scanning infrastructure (app → pull → pipeline → renderer) and nothing about the visualization, so it needs no design decisions and waits for none.

**When:** after the foundation work has landed (the app's device checklist of §2.8 passed, the pipeline merged). It is not on the critical path of anything else and can be done in one sitting.

**Adjustments for a small room:**
- The three loops of capture A shrink to what the floor allows: stand near the middle and turn slowly facing outward, then walk the edge facing inward as far as furniture permits, then repeat lower. Around 2 minutes per capture is enough.
- Close-range surfaces (under about 0.5 m) blur and confuse feature matching. Keep the phone at arm's length from walls and shelves, and keep the "Too fast" banner off.
- Mirrors, windows at night and screens that are switched on reconstruct badly. Cover or avoid them, and note which were in view.
- The starter walkable polygon is small; the acceptance test is that walking stays inside it, not that there is room to roam.

**Privacy:** this is a private room. `data/capture/raw/` and `data/capture/work/` are git-ignored, and the scene is published with `publish.sh local room-test` only: it is never uploaded to R2 or deployed. Before the optional FarmShare run below, put away anything that should not be in an upload (mail, IDs, a lit screen); FarmShare is not approved for personal information.

**Optional fourth run, to prove the cluster path before the hall:** run capture A's training stage on FarmShare with the scripts of §4 (`first_login_check.sh`, `setup_env.sh`, submit, fetch) and compare its splat with the Mac's. It is optional for §5.1's "done", but it is the only rehearsal of the cluster scripts before the real capture.

| # | Capture | Length |
|---|---|---|
| A | AFDCCapture **ARKit** mode, zone `room`: perimeter loop facing inward at 1.6 m, then facing outward, then a low loop at 1.0 m | ~3 min |
| B | AFDCCapture **Dual-lens** mode, the same path | ~3 min |
| C | **SplatKing LiDAR mode**, the same path | ~3 min |

**Runs** (each one to `splat/master.ply`, then for A+B through to the renderer):

1. **A alone:** ingest → frames → masks → SfM → align → Brush → cleanup → `.rad` → `scene.json` → `publish.sh local room-test` → `pnpm dev` and open `?scene=room-test`.
2. **A+B:** the same stages. Compare against run 1.
3. **C alone** (SplatKing ingest): the same stages to `master.ply`.

**Done when:**

1. Run 1 reaches `phase: "ready"` in the renderer at `?scene=room-test&debug=1`:
   - the floor sits at y = 0 within 2 cm (debug pose readout while standing at the spawn);
   - the room is upright;
   - walking stays inside the starter polygon.
2. The tape distance measured in the splat (two picked points in `?debug`) is within **2%**.
3. `reports/sfm.json`: ≥ 95% of images registered in one model, for runs 1 and 2.
4. **Comparison table** in `tools/capture/pipeline/README.md`, for A / A+B / C:

   | Metric | A | A+B | C |
   |---|---|---|---|
   | Frames used | | | |
   | % registered | | | |
   | Reprojection error | | | |
   | Brush eval PSNR | | | |
   | Splats | | | |
   | `.rad` MB | | | |
   | Tape-distance error | | | |

   Plus one screenshot each from the same `views` pose. This decides whether our app is at least as good as SplatKing. If not, SplatKing becomes primary again for the hall.
5. Every stage's "worked if" (§3.3) printed as expected, with no hand edits beyond `frame.json`.

### 5.2 Lanes, ownership, definition of done

| Lane | Model | Owns | Done when |
|---|---|---|---|
| **F. iOS capture app** | **Strongest.** On-device-only failure modes: ARKit plus AVFoundation interplay, multi-cam limits, real-time encoding back-pressure, and no simulator coverage for cameras. | `tools/capture/ios/**`, `tools/capture/pipeline/tests/fixtures/fake_arkit_session/**` (generated by its test) | §2.8 "without a device" items 1–3 pass. The owner completes the §2.8 device checklist with expected results, or with the open items (4K + depth, multicam max resolution, thermal) answered and the fallback paths working. |
| **G. Pipeline + FarmShare** | Standard. Prescriptive; `align.py` and `poses.py` are pure and tested. Ask the lead to review `align.py`. | `tools/capture/pipeline/**` except the fixture | `uv run --with pytest pytest tools/capture/pipeline/tests` passes. It covers: the §1.4 vectors; ingest of the fixture; `align.py` on a synthetic SfM model made by applying a known Sim(3) + yaw to fixture poses (recovers it within 1e-6); and `write_scene.py` output passing `validate-scene.mjs` when it exists (a Python structural check of §12.1 required keys until then). The §5.1 test clip runs end to end on the Mac. FarmShare scripts pass `bash -n` and `shellcheck`. The owner runs `first_login_check.sh` and `setup_env.sh` successfully. |

- **Order:** Lane G can start immediately against the §1 contract and the fixture. Until Lane F lands the fixture, Lane G writes its own fixture from §1.3 and swaps it in.
- **Dependencies on the renderer:** `tools/scripts/build-rad.sh` and `pnpm validate-scene` (both on `main`), and `?scene=<id>` loading (Lane A).

**What the owner does by hand:**
1. Set the bundle ID and signing team in Xcode, and run on the phone.
2. The §2.8 device checklist.
3. Shoot the §5.1 test room (A, B, C) in the owner's dorm room, after the foundation work has landed.
4. Edit `frame.json` after the first alignment.
5. FarmShare: put `FARMSHARE_USER` in `env.sh`, run `first_login_check.sh` and paste the result into `FACTS.md`, then run `setup_env.sh`.
6. SuperSplat cleanup passes.
7. Create an R2 S3 API token and an `rclone` remote named `r2`. `wrangler` is not on `PATH` here, and `rclone` needs S3 keys, not the wrangler login.
8. Draw the hall's walkable polygons.

---

## 6. Deliberately not built

- **`ARWorldMap` save/load or relocalization** across clips or nights. Per-world Sim(3) alignment makes it unnecessary.
- **ARKit high-resolution still capture** (`captureHighResolutionFrame`) [V exists]. It would give larger 4:3 stills, but adds an async out-of-band path. Revisit only if 4K frames look soft.
- **Using CoreMotion data** in the pipeline; COLMAP rig modelling of the two lenses; using LiDAR depth as a training loss.
- **On-device training**, previews of the splat on the phone, cloud upload from the phone, and an in-app session browser beyond list and delete.
- **HEIC, ProRes or RAW output.** JPEG and HEVC keep the pipeline conversion-free.
- **SAM 3 or other ML masking models.** Apple Vision only. Add SAM 3 only if Vision misses people in the §5.1 test or at AFDC.
- **Automatic floater removal and automatic cutout and anchor authoring.** These are manual: SuperSplat, plus the renderer's pick tool.
- **A web UI or orchestration framework** for the pipeline. Scripts only.

---

## 7. Verification record

**[V] verified today:**

- **Apple documentation JSON** (developer.apple.com/tutorials/data/documentation/…):
  - `ARConfiguration.recommendedVideoFormatFor4KResolution` and `recommendedVideoFormatForHighResolutionFrameCapturing`
  - `configurableCaptureDeviceForPrimaryCamera`
  - `captureHighResolutionFrame(completion:)`
  - `WorldAlignment.gravity`
  - `FrameSemantics.sceneDepth` / `smoothedSceneDepth`
  - `isAutoFocusEnabled`
  - `ARCamera.transform` / `intrinsics` / `imageResolution`
  - `ARDepthData.depthMap` / `confidenceMap`
  - `ARFrame.capturedImage` / `exifData`
  - `getCurrentWorldMap` / `initialWorldMap`
  - `AVCaptureMultiCamSession`, `isMultiCamSupported`, `hardwareCost`, `systemPressureCost`
  - `setExposureModeCustom(duration:iso:)`, `setWhiteBalanceModeLocked(with:)`, `setFocusModeLocked(lensPosition:)`
  - `isGeometricDistortionCorrectionEnabled`, `preferredVideoStabilizationMode`
  - `AVCaptureSession.synchronizationClock`, `CMLogItem.timestamp`
  - `VNGeneratePersonSegmentationRequest`, `VNGeneratePersonInstanceMaskRequest`
  - `ProcessInfo.thermalState`, `volumeAvailableCapacityForImportantUsage`
- **WWDC22 session 10126:** 4K = 3840×2160 at 30 fps on iPhone 11+; exposure and white-balance control via the configurable device; EXIF on frames; HDR only on non-binned formats.
- **`xcrun devicectl device copy from` / `info files`:** `--help` on Xcode 27.2.
- **pycolmap 4.2.1:** wheels (macOS arm64 cp310–313; `pycolmap-cuda12` manylinux); API names and defaults (`extract_features`, `match_sequential`, `SequentialPairingOptions.loop_detection` / `vocab_tree_path`, `global_mapping`, `incremental_mapping`, `estimate_sim3d_robust`, `align_reconstruction_to_locations`, `ImageReaderOptions.mask_path`, `CameraMode.PER_FOLDER`), inspected in a throwaway `uv` environment.
- **COLMAP source:** default vocab tree when `vocab_tree_path` is empty.
- **Brush** at commit `1388f74`: CLI flags (`crates/brush-train/src/config.rs`, `brush-dataset/src/config.rs`, `brush-process/src/config.rs`), `SplatRenderMode {default, mip}`, mask lookup, `brush-cli` binary name.
- **gsplat** at commit `512d366`: mask handling in the loss, the `_resize_image_folder` PNG behaviour, the `normalize_world_space` default, the torch pin.
- **PyTorch and Docker tags:** `torch-2.9.1+cu128` cp313 wheel; `pytorch/pytorch:2.9.1-cuda12.8-cudnn9-devel`.

**[U] unverified; each has a check:**

| Claim | Check |
|---|---|
| 4K ARKit together with `.sceneDepth` on the 15 Pro Max | §2.8 #1 |
| ARKit preserving manual exposure, white balance and focus over a session | §2.8 #4, per-frame EXIF |
| Depth map resolution (256×192 expected) | §2.8 #4 |
| **Maximum multicam resolution per lens** | §2.8 #8 |
| Inter-lens exposure sync | Not needed by the pipeline |
| Host-clock equivalence of CoreMotion and capture timestamps | Not consumed |
| Data rates and thermal behaviour | §2.8 #3, #10 |
| The name of the Kelvin → gains conversion API | Compile time |
| SplatKing's COLMAP world frame | §5.1 run 3 |
| FarmShare module versions, `/farmshare/user_data` quota, and whether `pycolmap-cuda12` finds CUDA under the module | `first_login_check.sh`, `setup_env.sh` |
| tyro boolean flag spelling for `--normalize_world_space` | `--help` on first run |
| USB cable speeds | Not important |
