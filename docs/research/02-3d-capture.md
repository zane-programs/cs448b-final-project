# 02: 3D capture and processing research (AFDC Gaussian-splat base scene)

Lane: 3D Capture Research · Written 2026-11-10 · Revised 2026-11-10 (second and third passes) · Status: research and recommendation only; nothing has been built.

**Third pass: owner decisions that supersede parts of this report.** The build spec is now **`agents/capture-tooling.md`**; where the two differ, that document wins.

- **We build our own capture app (`AFDCCapture`)** with an ARKit mode (1× frames + pose + LiDAR depth, locked settings, live trail map) and a dual-lens video mode. **SplatKing is the backup**, and the pipeline ingests its export.
- **FarmShare uses the owner's known-good conventions:** login `rice.stanford.edu`, transfer via `dtn.farmshare.stanford.edu`, scratch `/farmshare/user_data/$USER`, venv + `module load python/3.13.5` / `cuda`, `#SBATCH --partition=gpu --gres=gpu:1 --mem=64G --cpus-per-task=8 --time=48:00:00`. **No containers.** COLMAP comes from `pycolmap` / `pycolmap-cuda12` 4.2.1 wheels.
- **Alignment** uses a per-ARKit-world Sim(3) (`align.py`) instead of `colmap model_aligner`.
- **Masks** come from Apple Vision on the Mac (`personmask`). gsplat needs a ~15-line dataset patch, because the trainer already applies `data["mask"]`. The masked-loss patch described in §2.3 below is superseded.
- **Before the hall is shot,** the whole Mac pipeline is proven on a test room, including an AFDCCapture-vs-SplatKing comparison.

**Second pass.** This revision reconciles the report with the renderer spec, `agents/web-app-spec.md` (§0, §1, §4, §12.1, §13). Where the two documents overlap, **the spec owns the runtime contract**: `scene.json`, the anchor frame, `.rad` delivery and runtime cutouts. This report owns how the content gets made. Changes in this pass:

- The owner chose **whole-hall scope** (serving area plus all seating zones).
- Delivery is now `.rad` built by Spark's `build-lod`, with runtime cutouts and one `scene.json`.
- `occluders.glb`, mobile files and pre-cut station files are gone.
- Person masking is now a required step.
- I measured `.rad` sizes on a real 301k-splat scan (§5.3).

Points where I think the spec is wrong or risky are in **§7.5**.

Timeline used for planning (from `01-prior-art-and-project-spec.md`): design review Mon Nov 30 / Wed Dec 2; final code and video due Thu Dec 10, 8:00pm. Thanksgiving week (Nov 23–27) has no class. That leaves about **four working weeks**. The renderer's foundation is due to merge by Nov 16 (architecture.md §11). This plan aims for a **first whole-hall `.rad` by about Nov 21** and a polished one by about **Nov 28**.

Conventions: **[verified]** means I checked a primary source (repo, source code, release notes, official docs, App Store listing) today. **[measured]** means I ran it today. **[third-party]** means a secondary source I could not confirm against a primary one. **[estimate]** means my own engineering estimate.

---

## 0. Recommendation (read this first)

### Primary plan: shoot it yourself, solve it on FarmShare, check it on the Mac, deliver one `.rad`

1. **Capture app (third pass): our own `AFDCCapture`** (spec: `agents/capture-tooling.md`), with **Gaussian SplatKing as the backup**. The text below describes SplatKing, which remains the backup. It is free; the Pro tier is a one-time in-app purchase. ([App Store v1.6.2, 2026-11-02, verified](https://apps.apple.com/app/id6759175085); [Radiance Fields on 1.0.2](https://radiancefields.com/splatking-1.0.2-native-colmap-export-from-lidar-a-redesigned-capture-interface-and-expanded-manual-controls).)
   - It locks ISO, shutter, white balance and focus, and enforces a minimum shutter speed.
   - It records the **0.5× and 1× lenses simultaneously**.
   - Its **LiDAR mode writes a COLMAP model on-device from ARKit poses** and refines those poses with on-device bundle adjustment.
   - Disclosure: SplatKing's developer founded RadianceFields.com, so treat that site's coverage as promotional.
   - Backup app: **Splatcatcher** ([App Store](https://apps.apple.com/app/id6759800588)), which also writes LiDAR → COLMAP.

   What to capture:
   - **Main pass:** dual-lens **video** of the **whole hall**, zone by zone, with one continuous "spine" loop tying the zones together.
   - **Short LiDAR-mode passes** per zone, for metric scale, gravity-up, pose priors and fallback poses.
   - **A LiDAR mesh** of the whole floor (3D Scanner App), used for the collision proxy, walkable polygons, anchor picking and the fallback base.
2. **Scope and night plan (whole hall):**
   - **Night 1:** pilot on **one serving line**.
   - **Night 2:** the full serving area, the seating zones that are empty, and the LiDAR mesh.
   - **Night 3:** the **south seating area and the late-night counter**. These are captured **last**, ideally just after closing (ask R&DE for that window). Otherwise capture them in gaps, from the aisles, with no close-ups of occupied tables.
   - **Night 4:** reserve.
3. **Processing split:**
   - **MacBook (M1 Pro):**
     - frame extraction and blur culling (ffmpeg);
     - **person masks** (on-device first, so raw frames with people never leave the Mac; §2.3);
     - quick **Brush** sanity trains of a station on the night of capture;
     - cleanup in SuperSplat and splat-transform;
     - **`build-lod` → `.rad`** (Spark v2.4.0, Rust; already built once on this Mac by the renderer lane in 76 s);
     - authoring `scene.json`, `collision.glb`, walkable polygons and anchors.
   - **FarmShare L40S (CUDA):**
     - **COLMAP 4.2** feature matching and mapping on 8–12k frames;
     - ARKit Sim(3) alignment (`align.py`, one Sim(3) per ARKit world; see capture-tooling.md §3.3);
     - **full-quality gsplat training**: MCMC with a hard cap, **`--antialiased`**, and a **masked loss (required)**.
4. **Deliverable (per architecture.md §13.1):**
   - **One uncut `hall.rad`** (`build-lod --quality --max-sh=…`) **already in the world frame** (+Y up, metres, floor at y = 0, origin at the centre of the walkable floor's bounding box).
   - **`scene.json`** (§12.1), holding `cutouts`, `anchors`, `views` and `nav` polygons inline, with provenance under `capture`.
   - **`collision.glb`**, replacement models, and debug-only `calibration.glb` and `lidar_reference.glb`.

### Size reality check (whole hall vs the 80 MB budget)

I measured `build-lod --quality` on a real 301k-splat scan. The SH bands were synthetic; details are in §5.3. Results per million input splats:

| SH degree | MB per million splats |
|---|---|
| SH0 | **21.2** |
| SH1 | **28.5** |
| SH2 | **39.5** |
| SH1 with `--cluster-sh` | 25.0 |
| SH2 with `--cluster-sh` | **26.9** |

So **80 MB holds about 3.8M splats at SH0, 2.8M at SH1, or 2.0M at SH2**. With `--cluster-sh` (an SH codebook), SH2 holds about **3.0M**.

A whole hall at good free-look quality probably wants **4–6M splats** [estimate; the pilot will calibrate it]. That is about **110–160 MB even at clustered SH2**. My preferred trade, in order:

1. Build at **SH2 with `--cluster-sh`**. It is nearly as cheap as SH1 and keeps the spec's SH2. If clustering visibly hurts on the pilot, drop to SH1 or SH0 instead. Steel and glass, which most need view-dependent colour, are being cut out and replaced anyway.
2. Spend splats unevenly: dense in the serving area, decimated in the seating zones and on ceilings.
3. Ask for the total to rise to about **120–150 MB**. Paged loading means the first view stays around 12 MB either way. If 80 MB is firm, ship about 3.0M splats and accept softer seating zones.

Details are in §7.5.

### Fallback ladder (decide each step by its date)

1. **Whole hall** (the primary plan).
2. **Serving area only as splat.** Seating comes from the LiDAR textured mesh or a low-poly blockout traced from it. Decide by about **Nov 21** if the seating zones won't register or the budget can't be met.
3. **Hero serving line only as splat**, with the rest from the LiDAR mesh or blockout. Decide by about **Nov 24**.
4. **Scaniverse on-device splats per zone** (free, unlimited on-device), aligned by hand in SuperSplat. Its splats are not anti-aliased, so the whole scene would switch to `splatRender.antialiased: false`.
5. **LiDAR textured mesh only**, with modeled stations.

The engine boots with `splats: []`, so steps 2–5 are **manifest changes, not code changes** (architecture.md §4.3).

### Cost and time

| Item | Cost | Notes |
|---|---|---|
| SplatKing, Splatcatcher, 3D Scanner App, Scaniverse (on-device) | $0, plus an optional one-time SplatKing Pro purchase | |
| FarmShare L40S | $0 | Course use is in policy. Access on the owner's account is unconfirmed (§8). |
| Paid cloud GPU (fallback only) | about **$20–40** for a whole-hall iteration cycle at ~$0.75–1.10 per GPU-hour | RunPod rates moved several times in 2026 ([pricing](https://www.runpod.io/gpu-cloud/pricing); [third-party tracker](https://www.usagepricing.com/blueprint/activity/runpod-2026-10-15-secure-cloud-second-hike)) |
| On-site time | Night 1 pilot ~1.5 h; Night 2 ~4 h; Night 3 ~2 h; Night 4 in reserve | **About 7–8 h over 3 nights**, plus a reserve night |
| Compute per whole-hall iteration [estimate] | masks 1–2 h (Mac) + COLMAP 2–4 h + training 3–6 h + `build-lod` minutes | Plus FarmShare queue time. A third party saw waits of up to ~15 h at midday (§2.2). |

### Top three risks (full register in §6)

1. **SfM mis-registers repeated stations or rows of identical tables.**
   - Continuous video with sequential and loop-closure matching.
   - Ultrawide context, and landmark start/end shots for every clip.
   - ARKit pose priors; LiDAR-mode poses as a last resort.
2. **Whole-hall quality vs the 80 MB `.rad` budget, and ugly steel and glass.**
   - Low SH, uneven splat spend, cutouts plus replacement models, and offline deletion of below-floor and behind-glass reflections.
3. **Iteration time.** Three capture nights, FarmShare queues near Thanksgiving, and the deadline.
   - Pilot this week, keep the Mac pipeline running in parallel, and submit jobs at night.
   - Paid GPU fallback running the same venv recipe.
   - The fallback ladder with dates.

---

## 1. Off-the-shelf vs roll-your-own capture

### 1.1 Survey of what each option gives you in Nov 2026

| Option | Status / latest | Training location | Splat export | Poses / depth / mesh out? | Cost and output licence | Hall-scale suitability |
|---|---|---|---|---|---|---|
| **Scaniverse** (Niantic Spatial) | v5.2.9, 2026-10-19. Marketed for "a single room to a warehouse". Cloud processing since 5.2.0 (Feb 2026). [verified: [App Store](https://apps.apple.com/us/app/-/id1541433223), [release notes](https://www.nianticspatial.com/capture/scaniverse-release-notes)] | Unlimited on-device (free); cloud uses credits | SPZ, PLY, GLB, FBX. USDZ splat + mesh added Jul 2026 [third-party: [AI Insider](https://theaiinsider.tech/2026/07/08/niantic-spatial-looks-to-close-the-robotics-sim-to-real-gap-with-usdz-export-in-scaniverse/)] | Mesh yes. **No camera-pose or depth export** that I could find (unverified). | Free tier: about **10 min/month of cloud processing**, **no 360°, no commercial rights**. Plus $20/mo, Pro $50/mo. [verified: [pricing](https://nianticspatial.com/pricing)] | Quick per-zone splats. You cannot control the training or get poses out. **Fallback step 4.** |
| **Polycam** | v7.0.9, 2026-11-10; repositioned toward AEC [verified: App Store] | Cloud | PLY [third-party] | LiDAR room mesh, floor plans | Free: **150 images / 3-min video** per capture. Basic $150/yr: 300 / 5 min. Business $400/yr/user: 2,000 / 30 min. [verified: [pricing](https://poly.cam/pricing)] | The per-capture caps rule it out for a hall. |
| **Luma 3D Capture** | v1.3.14, Jan 2026. Genie and Flythroughs sunset 2026-01-01; no longer actively developed. [verified: App Store; [Radiance Fields](https://radiancefields.com/luma-ai-to-sunset-flythroughs-on-january-1-2026)] | Cloud | PLY (sources disagree) | No | Free | **Avoid.** |
| **KIRI Engine** | 4.3 (2026). 3DGS is a Pro feature. [third-party: [Radiance Fields](https://radiancefields.com/kiri-engine-4-3-speeds-up-gaussian-splat-training)] | Cloud | PLY; 3DGS→mesh | Mesh | Pro about $79.99/yr [third-party] | Built for objects; no hall-scale evidence. |
| **3D Scanner App** | v2.6, 2026-10-19 [verified: [App Store](https://apps.apple.com/us/app/-/id1419913995)] | On-device LiDAR | No splats | **LiDAR mesh** (OBJ, GLB, USDZ…), point clouds, raw scan data | Free with in-app purchases | **Use for `lidar_reference.glb` and as the source for collision and nav.** |
| **Gaussian SplatKing** | v1.6.2, 2026-11-02 [verified: [App Store](https://apps.apple.com/app/id6759175085)] | Capture only; optional on-device training (Pro) | `.spz` (Pro) | **COLMAP model from ARKit + LiDAR**; dual-lens photo and video; RAW DNG; undistorted export | Free; Pro is a one-time purchase | **Recommended capture app.** |
| **Splatcatcher** | v1.3.1, 2026-10-17 [verified: App Store] | Capture; can send to a desktop trainer | — | COLMAP from ARKit + LiDAR | Free with in-app purchases | Backup capture app. |
| **Record3D** | RGB-D + ARKit poses; nerfstudio importer [verified: [nerfstudio docs](https://docs.nerf.studio/quickstart/custom_dataset.html)] | — | — | Poses + depth | Paid | Superseded by the two apps above. nerfstudio has had no push since Jul 2025. |
| **Spectacular AI** | SDK examples repo active | Desktop (nerfstudio) | via nerfstudio | VIO poses | SDK free for non-commercial use [verified: [docs](https://spectacularai.github.io/docs/sdk/tools/nerf.html)] | Not needed. |
| **Varjo Teleport** | €29.99/mo [third-party] | Cloud | Unclear | — | Subscription | Not needed. |
| **Insta360 Spatial Capture** | X4 Air / X5 / X6. Recommends areas of **about 100 m²**. [third-party: [Yahoo](https://tech.yahoo.com/cameras/articles/insta360-turns-action-cameras-free-163413856.html)] | Cloud | — | — | 4 free renders/mo | Room-sized only. |
| **World Labs Marble** | Splats from your own views in beta since about Oct 30, 2026; otherwise generative [third-party: [notes](https://docs.worldlabs.ai/marble/release-notes.md)] | Cloud | PLY (paid) | — | $20+ | Invents detail; wrong for a faithful base. |
| **Apple-native** | RealityKit 27 **renders** splats (WWDC26 session 279). **No Apple API captures or trains them.** RoomPlan targets single rooms of about 9×9 m. [verified: [WWDC26 279](https://developer.apple.com/videos/play/wwdc2026/279/); [Radiance Fields](https://radiancefields.com/platforms/apple); [RoomPlan size](https://developer.apple.com/forums/thread/707355)] | — | — | RoomPlan: parametric | Free | Not a capture path for this project. |
| **Shoot photos or video and run SfM yourself** | COLMAP 4.2.1 (2026-09-29) [verified: [releases](https://github.com/colmap/colmap/releases)] | Any | Any | Full control | Free | **The core of the primary plan.** |

Scale of the job: AFDC is a two-storey building of about 26,000–31,000 ft² with about 675 seats ([Campanile](https://thecampanile.org/?p=13228); [FoodService Director](https://www.foodservicedirector.com/operations/stanford-university-opens-new-dining-center-education-centerpiece) [third-party]). For planning I assume the dining floor is roughly **50 × 35 m** [estimate; measure it on night 1 from the LiDAR mesh]. That is a very large interior for one splat.

### 1.2 Would a custom ARKit capture app beat these?

**Superseded (third pass): the owner chose to build one**, `AFDCCapture` (`agents/capture-tooling.md` §2), for the extra control and data. The original assessment follows. SplatKing and Splatcatcher already ship the important pieces:

- ARKit-posed RGB plus LiDAR points, written as COLMAP;
- locked exposure, white balance and focus;
- a minimum-shutter floor;
- a gravity-aligned frame in metres.

SplatKing also does simultaneous dual-lens capture. NeRFCapture, the classic open-source recorder, was last pushed in Dec 2023.

If both apps fail on site, the **smallest custom app worth writing** takes about 1–2 days of Swift; Xcode 27 is installed. It would:

1. run `ARWorldTrackingConfiguration` with `sceneDepth` and the 4K video format if offered (`recommendedVideoFormatFor4KResolution`; not verified on iOS 26/27);
2. lock exposure, white balance and focus through `configurableCaptureDeviceForPrimaryCamera`;
3. save every Nth frame with its intrinsics, pose and depth to a nerfstudio `transforms.json`.

**Limitation of ARKit poses:** they drift over long walks, and SplatKing's LiDAR mode uses the 1× lens only. So use ARKit for **scale, gravity and priors**, and visual SfM for the **final poses**.

### 1.3 Lens and 360-camera verdict

- **Ultrawide (0.5×)** gives each frame more context. This is the main defence against SfM confusing identical stations or rows of identical tables. It is noisier at night.
- **Main (1×)** is cleaner and sharper.
- **Use both** via SplatKing dual-lens. On the pilot night, check whether dual-lens video stays at 4K per lens (I could not verify this). If it doesn't, use 0.5× for structure everywhere and 1× for the station detail passes.
- **5× tele:** not useful.
- **360 camera** (Insta360 X5, about $550 [third-party]): COLMAP 4.1 supports spherical cameras natively ([4.1.0 notes](https://github.com/colmap/colmap/releases)), and it would speed up covering the seating zones. Against it: small sensors at night, stitching seams, the operator always in frame, no LiDAR, and a new toolchain. **Do not buy one.** Borrow one only if it is free, and then only for the seating zones.

---

## 2. Training and processing pipeline (M1 Pro + FarmShare L40S)

### 2.1 Split of work

| Task | M1 Pro MacBook (16 GB) | FarmShare L40S (48 GB, CUDA) |
|---|---|---|
| Frame extraction, blur culling | ✅ ffmpeg is installed | ✅ |
| **Person masks (required)** | ✅ **preferred**, so raw frames with people stay local (§2.3) | ✅ SAM 3, if policy allows uploading those frames |
| SfM on 8–12k frames | ⚠️ COLMAP on macOS has no CUDA, so it runs on CPU (hours) | ✅ GPU SIFT, ALIKED/LightGlue, global mapper |
| Splat training, one station (≤300 images, ≤1M splats) | ✅ Brush, OpenSplat (MPS), 3D Splat App | ✅ |
| Splat training, whole hall (8–12k images, 4–6M splats) | ❌ | ✅ |
| CUDA-only variants (gsplat MCMC + AA + PPISP, 3DGUT, LichtFeld POPSpa) | ❌ | ✅ |
| Cleanup and editing (SuperSplat), splat-transform | ✅ | (headless only) |
| **`build-lod` → `.rad`** (Spark v2.4.0, Rust) | ✅ **here**. Already built at `…/scratchpad/architecture/ref/spark-src/rust/target/release/build-lod` (I timed a 301k-splat build at about 4 s; with `--cluster-sh` it took about 2–4.5 min). | Possible, but not needed |
| `scene.json`, `collision.glb`, walkable polygons, anchors | ✅ Blender plus the renderer's `?debug` pick tool | — |

The flow:

- **Night of capture (Mac):** Brush quick train on a SplatKing LiDAR-mode COLMAP folder for one station, with no SfM. Optionally a Scaniverse on-device splat as a reference.
- **Next day:**
  1. Masks on the Mac.
  2. Upload the masked frames.
  3. FarmShare runs COLMAP → align → gsplat, chained with `--dependency=afterok`.
  4. Download `master.ply`.
  5. Clean up.
  6. `build-lod`.
  7. Drop `hall.rad` and `scene.json` into `public/scenes/arrillaga/` and the asset host.

### 2.2 FarmShare: what the docs say (verified) and what they no longer say

**Current official docs** ([docs.farmshare.stanford.edu](https://docs.farmshare.stanford.edu/); source repo [stanford-rc/farmshare-docs](https://github.com/stanford-rc/farmshare-docs), last updated 2026-10-27):

- **Eligibility and policy:** open to any full-service SUNet ID, for "teaching, coursework, and unsponsored research". It is **"not approved for use with high-risk data, including protected health information and personally identifiable information"** ([Policy](https://docs.farmshare.stanford.edu/docs/policy/)).
- **Scheduler:** Slurm.
  - Partitions: `normal` (default), `bigmem`, **`gpu`**, plus hidden `interactive` and `caddyshack`.
  - QoS: `long`, `interactive`, `dev`, plus `bigmem` and **`gpu`**.
  - "It is not possible to run a long job on the gpu partition", but "it is possible for a job to allocate a GPU on the normal partition using the long quality of service".
  - **Default runtime on `normal` is two hours.** Jobs still running at the limit are killed.
  - **Interactive jobs may run for at most one day.**
  - GPUs are requested with `-G/--gpus`.
  ([Running Jobs](https://docs.farmshare.stanford.edu/docs/slurm/))
- **Hardware:** the docs say only that "oat" nodes have "specialized hardware (GPUs)". **No GPU model, and no QoS limits table any more.**
- **Storage:**
  - `$HOME` has a **50 GB** quota.
  - `/scratch/users/$USER` is purged of files "not modified within the last 90 days"; no quota is stated.
  - Node-local `/tmp` is flash, scoped to the job.
  - ([Storage](https://docs.farmshare.stanford.edu/docs/storage/))
- **Software:** Lmod modules, **uv**, Pixi, Micromamba, Spack, **Apptainer**, Podman ([Software](https://docs.farmshare.stanford.edu/docs/software/)).
- **Access:**
  - Password plus Duo; **"Public-key authentication is not supported."**
  - Kerberos/GSSAPI works for scripted access (`kinit`; tickets last 25 h and renew for 7 days).
  - OnDemand provides a browser shell, desktop and JupyterLab.
  - ([Connecting](https://docs.farmshare.stanford.edu/docs/connecting/))
- **Transfer:** `dtn.farmshare.stanford.edu` (scp, rsync, rclone) or Globus endpoint "SRCC FarmShare" ([Transfer](https://docs.farmshare.stanford.edu/docs/transfer/)).

**The L40S claim is verified from the docs' own history.**

- The Dec 2025 version of the docs (commit `be383c1c6c`) says: *"6 GPU nodes each with four NVIDIA L40S"*.
- That version printed this QoS table:
  - `gpu`: MaxJobsPU 4, MaxSubmitPU 32, `gres/gpu=6` per user;
  - `normal`: `gres/gpu=3`;
  - `interactive`: 1 GPU, 16 CPUs, 64 GB;
  - `dev`: 8 h, 1 GPU;
  - `long`: 7 days, 32 CPUs.
- L40S = **48 GB** GDDR6, sm_89 ([NVIDIA](https://www.nvidia.com/en-us/data-center/l40s/)).
- **[third-party] live check, 2026-10-20** ([PR](https://github.com/brando90/agents-config/pull/79)):
  - `gpu` QoS: **2-day wall time, 4 GPUs per user, 4 running and 32 submitted jobs**;
  - working flags: `-p gpu --qos=gpu --gres=gpu:N`;
  - about 17 of 24 GPUs busy at midday, with **~15 h estimated start**;
  - `/scratch` not mounted on the login node.
  - Confirm on first login with `sacctmgr show qos` and `sinfo -p gpu -o "%N %G"`.
- **Not documented:** port forwarding to compute nodes, and the `/scratch` quota. Don't depend on a live viewer; have jobs render evaluation images and a fly-through video instead.

**Implications:**

- One L40S per job is enough.
- Keep jobs under about 12 h.
- Data goes in `/scratch` (whole hall: about 40–100 GB per iteration [estimate]). Code and venvs go in `$HOME`.
- Copy results back promptly.
- Submit at night.

### 2.3 Person masking (now required)

Whole-hall scope means diners and staff will appear in the late-night-counter and south-seating footage. Seated people reconstruct as solid geometry. Masking is therefore a pipeline step, not an option.

1. **Mask on the Mac first (preferred).**
   - **Default:** Apple's Vision framework person segmentation (`VNGeneratePersonSegmentationRequest`, or the instance-mask request on macOS 14+) in a small Swift command-line tool. It runs on-device and is fast, needs no model download, and Xcode 27 is installed. Detection quality on small or far figures is unverified, so check it on the pilot.
   - **Alternative:** SAM 3 (text prompt "person"; [repo](https://github.com/facebookresearch/sam3), weights gated on Hugging Face) on MPS. Slower.
   - **Output:** one PNG mask per frame (white = keep). Dilate each mask by about 15 px.
   - **Before upload:** also blur or black out the masked pixels in the copy you upload to FarmShare, so no identifiable people leave the Mac.
2. **Train with masks.** Corrected in the third pass: gsplat's trainer (pinned commit `512d366`) **already applies `data["mask"]` to L1 and SSIM**. Only the COLMAP dataset lacks per-image masks; it supplies a per-camera undistortion mask.
   - **Minimal patch:** in `examples/datasets/colmap.py` `__getitem__`, load `masks/<image_name>.png`, apply the same remap and crop as the image, and AND it into `data["mask"]` (capture-tooling.md §3.4).
   - **Alternatives:** Brush supports a `masks/` folder natively ([README](https://github.com/ArthurBrussee/brush)). LichtFeld Studio has a mask loss and SAM 2 video masking, but needs a CUDA source build.
3. **Cull before masking where coverage allows.** Drop frames in which people cover more than about 30% of the image.
4. **Final check:** in SuperSplat, look for leftover human shapes and delete them **offline**. People must never appear, so they are not runtime cutouts.

### 2.4 FarmShare one-time setup (environment recipe + Slurm sketch)

**Superseded (third pass)** by `agents/capture-tooling.md` §4. That section uses the owner's venv + module conventions, `/farmshare/user_data/$USER` and `rice.stanford.edu`, with no containers; Apptainer is a fallback only if the gsplat CUDA build fails. The container sketch below is kept for reference only.

```bash
# --- once, from an interactive CPU job ---
salloc -p interactive --qos=interactive -c 8 --mem=32G -t 4:00:00
module load apptainer
mkdir -p /scratch/users/$USER/{sif,afdc} && cd /scratch/users/$USER/sif
apptainer pull colmap.sif docker://colmap/colmap:20261109.9263                  # official CUDA build
apptainer pull torch.sif  docker://pytorch/pytorch:2.9.1-cuda12.8-cudnn9-devel  # matches gsplat examples' torch==2.9.1
apptainer exec --nv torch.sif bash -lc '
  python -m venv --system-site-packages ~/venvs/gs && source ~/venvs/gs/bin/activate
  export TORCH_CUDA_ARCH_LIST="8.9"
  git clone https://github.com/nerfstudio-project/gsplat ~/gsplat     # pin the commit once it works; apply the mask patch (§2.3)
  pip install ~/gsplat && pip install -r ~/gsplat/examples/requirements.txt
'
```

```bash
#!/bin/bash
# train.sbatch: full-quality whole-hall gsplat run
#SBATCH -J afdc-gs
#SBATCH -p gpu
#SBATCH --qos=gpu
#SBATCH --gres=gpu:1
#SBATCH -c 16
#SBATCH --mem=128G
#SBATCH -t 12:00:00
#SBATCH -o logs/%x-%j.out
module load apptainer
D=/scratch/users/$USER/afdc
apptainer exec --nv -B "$D" /scratch/users/$USER/sif/torch.sif bash -lc "
  source ~/venvs/gs/bin/activate
  cp -r $D/colmap_aligned /tmp/data          # node-local flash; check /tmp capacity first (df -h /tmp)
  python ~/gsplat/examples/simple_trainer.py mcmc \
     --data_dir /tmp/data --data_factor 2 --result_dir $D/runs/\$SLURM_JOB_ID \
     --strategy.cap-max 6000000 --antialiased --max_steps 90000 --save_ply \
     [--depth_loss] [--post_processing ppisp] \
     --normalize_world_space=False   # else the exported PLY is in gsplat's normalised frame
"
```

Notes:

- **COLMAP job:** same pattern, using `colmap.sif`.
- **Login:** use `kinit` and GSSAPI in `~/.ssh/config` so `rsync` to `dtn.farmshare.stanford.edu` works without a Duo prompt every time.
- **Anti-aliasing must be on for every scan in the scene** (architecture.md §13.2 item 2). This includes Mac pilot trains if they are ever shipped; Brush's mip mode is tagged `SplatRenderMode: mip`.

### 2.5 SfM front end

| Front end | Status | Verdict |
|---|---|---|
| **COLMAP 4.2.1** (Sep 2026) | Includes the global mapper (ex-GLOMAP), ALIKED + LightGlue, LoMa, the Caspar GPU bundle adjuster, multi-component global mapping, rigs, `pose_prior_mapper` and `model_aligner` [verified: [releases](https://github.com/colmap/colmap/releases), [FAQ](https://github.com/colmap/colmap/blob/main/doc/faq.rst), `src/colmap/exe/model.cc`] | **Primary** |
| GLOMAP standalone | Archived; "fully migrated to COLMAP" [verified: [repo](https://github.com/colmap/glomap)] | Use COLMAP's `global_mapper` |
| ARKit poses (SplatKing / Splatcatcher COLMAP) | Refined on-device; 1× lens only | Scale, gravity, priors; fallback poses |
| Feed-forward (VGGT, π³, MapAnything, Depth Anything 3, MUSt3R) | Active research | Fine for a few hundred frames, not 8–12k. Possible rescue for one zone. |

**Recipe:**

1. Run `feature_extractor` with one camera per lens folder.
2. Run `sequential_matcher` with loop detection, plus exhaustive matching among the LiDAR-mode frames.
3. Map with **`global_mapper`** first. If stations or table rows fold onto each other, switch to the incremental `mapper` or `pose_prior_mapper`.
4. Use `image_registrator` to add the LiDAR-mode frames.
5. Bring the model into the ARKit frame (metres, +Y up). **Third pass:** use `align.py` (one Sim(3) per ARKit world via `pycolmap.estimate_sim3d_robust`, then the `frame.json` yaw/origin/floor), not `model_aligner`. Clips from different AR sessions have different ARKit frames.
6. Run `image_undistorter`.

For the whole hall, the **spine loop** (§3.2) is what keeps the zones in one model. COLMAP 4.2 returns disconnected components as separate models, which can be stitched back via their ARKit alignments.

### 2.6 Mac-side trainers (pilots and one-station checks)

- **Brush:** v0.3.0 has an Apple Silicon binary. `main` is active through Oct 2026 and adds training in metres, `--invert-masks`, and a max-splat cap [verified]. It reads COLMAP and nerfstudio data. This is the **recommended Mac trainer**.
- **OpenSplat 1.2.2:** MPS backend; exports `.ply`, `.spz` and `.rad` [verified: [README](https://github.com/pierotofy/OpenSplat)].
- **3D Splat App** (Laan): free, Metal, imports COLMAP [verified: App Store].
- **Not usable here:** Postshot is Windows/NVIDIA only [verified: [jawset.com](https://www.jawset.com/)], and nerfstudio is stale.
- **Speed:** I have no M1-Pro-normalised benchmarks. My estimate is tens of minutes to a couple of hours for one station at ≤1M splats.

### 2.7 Which splat variants matter

| Variant | Use here? |
|---|---|
| **3DGS + MCMC with `cap_max`** (gsplat, Brush) | **Yes, the default.** |
| **Anti-aliasing** (gsplat `--antialiased`) | **Yes, required by the spec.** Matches Spark's default mip-style mode. |
| Exposure/ISP compensation (gsplat bilateral grid / PPISP) | Yes, if residual exposure drift shows up across three nights of capture (likely). |
| Depth supervision (gsplat `--depth_loss`) | Yes, if floors or walls float; cheap. DN-Splatter: skip. |
| 2DGS | No. |
| Reflective/glass methods | Research only. Handle with offline deletion, cutouts and replacement models instead. |
| 3DGUT | Optional, if ultrawide edges blur. |
| Large-scene training (Hierarchical 3DGS, Octree-GS) | No. Spark's `.rad` LoD handles delivery. |
| Compaction (MCMC cap, splat-transform `--decimate-adaptive`, low SH, `build-lod --cluster-sh`) | **Yes, essential for the whole hall within the budget** (§5.3). |

---

## 3. Capture protocol for AFDC (whole hall)

### 3.1 Camera settings (AFDCCapture lock, or SplatKing manual mode as backup; both lenses)

- **Video:** 4K30 HEVC Max Fidelity, stabilisation off if the app allows it.
- **Shutter: 1/120 s.** Under 60 Hz mains the lights flicker at 120 Hz, and 1/120 s also limits blur. Set it as the minimum-shutter floor.
- **ISO:** whatever 1/120 s needs.
- **White balance:** fixed Kelvin. **Write the value down and reuse it on every night.**
- **Focus:** AF-lock at about 2–3 m.
- **Exposure:** manual, set on the brightest important surface. **Record the ISO and shutter values and reuse them across nights**, so the zones shot on different nights match.
- **Movement:** walk slowly (about 0.3–0.5 m/s), pan at ≤30°/s, and turn your body rather than your wrist.

### 3.2 Zones, order and paths

Visitors roam freely at 1.6 m eye height and can look anywhere (architecture.md §5). **Coverage must therefore be outward-facing as well as inward-facing, everywhere inside the walkable area.**

**Zones** (name them on the night-1 walk-through):

- Z1, Z2: serving lines.
- Z3: beverage stations.
- Z4: late-night counter.
- Z5, Z6: north and other seating zones.
- Z7: south seating.
- Plus one **spine loop** around the whole floor, which ties the zones into one SfM model.

**Order:**

| Night | What | Why |
|---|---|---|
| 1 (pilot) | **One serving line** (full protocol), its LiDAR-mode pass, a 10-min LiDAR mesh of that end of the hall, a flicker test, tape measurements, a floor-level check, and the station inventory | Validate settings and pipeline end to end (§3.8 measurements) |
| 2 | Z1–Z3 complete; empty seating zones; spine loop; LiDAR mesh of the whole floor | All the zones without people |
| 3 | **Z4 late-night counter and Z7 south seating last**, ideally **just after closing** (ask R&DE for a 30–60 min window). Otherwise wait for gaps. Plus re-shoots of anything night 2 missed. Re-shoot the spine loop through Z4 and Z7 so it connects to night 2. | People are present there during open hours |
| 4 | Reserve | Weather-free but people-dependent |

**Paths per zone:**

1. **Perimeter loop at eye height (1.6 m), facing inward.**
2. **The same loop facing outward** (toward walls, windows and doors). Free roam means visitors will look there.
3. **Interior aisles walked in both directions.** In seating zones, walk every aisle between table rows, at least every 4–5 m.
4. **Small-circle "orbit" turns** (about 0.5 m radius, never a pure pivot) at aisle intersections roughly every 5 m, for 360° views at eye height. These need parallax, which is why they are circles rather than spins on the spot.
5. **Low pass at about 1.0 m.** At stations and counters, angle 20–30° down. In seating, use it for table tops.
6. **Counters and stations:** lateral passes at 1.2 m and 2.0 m, angled down into the wells, from **both** sides.
   - **Counter fronts:** add a dedicated **straight-on low pass** along every counter face that will stand in front of data marks. The renderer relies on the scanned surface to hide marks behind it (architecture.md §13.2 item 7), so **thin or holey counter fronts will let marks show through.**
   - **Behind removable objects:** shoot down into the wells and the backsplash behind each warmer and sneeze guard from the high pass. A runtime cutout reveals whatever the scan has behind the object.
7. **One upward-tilted loop per zone** for the ceiling.

**General rules:**

- Start and end every clip on a unique landmark.
- Never point at blank surfaces.
- Do not move furniture between passes or between nights. If chairs are rearranged between nights, capture the overlap again.

**South seating with diners present** (if no after-close window is granted):

- Capture from the aisles at distance.
- **No close-ups of occupied tables.** Leave them for a second pass when they empty.
- Don't linger near people; keep phone and body language low-key.
- Note which clips contain people for culling and masking.

### 3.3 Image counts and duration [estimates]

| Zone | Video (dual-lens) | Frames kept per lens (2 fps → blur-culled) |
|---|---|---|
| Serving stations (×6–10) | 6–10 min each | 300–500 each |
| Serving area loops (in + out) | 20 min | 800–1,200 |
| Seating zones (×3, aisles + orbits + loops) | 20–30 min each | 1,000–1,500 each |
| Spine + ceiling loops | 15 min | 600–900 |
| **Total** | **~3.5–4.5 h over three nights** | **~7,000–10,000 per lens** |

To keep SfM and training manageable, use **0.5× frames everywhere and 1× frames only in the serving area**. That gives about **8–12k frames** in total. Train at `data_factor 2`.

### 3.4 Scale, gravity, origin

- **Scale and gravity:** COLMAP is aligned to the ARKit positions from the LiDAR-mode frames, giving metres and +Y up. Check scale against **at least 3 tape or laser distances of 5 m or more**, including **one long distance across the hall** (for example, wall to wall), plus counter-top heights.
- **Fallback:** fit the floor plane (SuperSplat 2-point vertical align; [release notes](https://github.com/playcanvas/supersplat/releases)) and scale from the tape.
- **Final frame (architecture.md §4.1):** right-handed, +Y up, metres, **serving-level floor at y = 0**, +X along the main serving line.
- **Origin:** place it at the **centre of the bounding box of the walkable floor** (the whole hall, not the serving area). This minimises the largest |x| and |z| for the whole-hall scope.
  - With the assumed 50 × 35 m footprint, the far ends sit at |x| ≤ ~25 m and |z| ≤ ~17.5 m.
  - **Name the nearest physical feature** (a column face or floor-joint intersection) and record the offset to it, so the origin can be re-measured.
  - Bake the transform into the master before `build-lod`. `scene.json` carries no `transform` for the scan (§12.1).

### 3.5 Hard materials

| Surface | Failure | Capture | Post (offline vs runtime) |
|---|---|---|---|
| Stainless warmers and wells | Highlights become floaters and "reflection worlds" | More angles, lower ISO | **Runtime cutout** per warmer (renderer), plus a replacement model. Delete floaters offline. |
| Glass sneeze guards | Haze or missing glass | Oblique views from both sides | **Runtime cutout** plus a glass replacement model, drawn after the splats (spec §13.2 item 12) |
| Glossy floor | Mirrored lights appear **below** the floor | Include floor texture | **Offline:** delete splats below y = −0.02 m (splat-transform `--filter-box`) |
| Black night windows | A phantom room behind the glass | Close blinds if allowed | **Offline:** delete splats beyond each window plane. Add a dark panel model if needed. |
| Menu screens | Changing content becomes mush | Film each one still | Mask in training. Optionally a runtime cutout plus a data plane. |
| White walls, ceiling | Holes | Keep textured edges in frame | Depth loss |
| Rows of identical tables and chairs (seating) | SfM confusion; repeated texture | Ultrawide; walk continuous aisles; landmarks at clip ends | Incremental mapper or pose priors if folding occurs |

### 3.6 Reference data to collect

1. **LiDAR mesh** of the whole floor (3D Scanner App, 2–3 walks, about 20–30 min). Becomes `lidar_reference.glb` and the source for `collision.glb` and nav polygons.
2. **AFDCCapture ARKit-mode clips** (or SplatKing LiDAR-mode clips as backup): 2–3 min per zone, plus the spine. Dual-lens video clips carry no poses, so **every zone needs ARKit-mode coverage** for metric alignment.
3. **Tape and laser measurements** (§3.4): counter heights, and tray-well length × width × depth per station type.
4. **Reference photos** of every warmer, guard and machine, for the replacement models.
5. **Station inventory:** station IDs and well contents, using **anchor IDs agreed with the data lane** (spec §13.3 item 6).
6. **Floor-level survey:** any steps, ramps or raised platforms in the walkable area. Navigation assumes one flat floor (spec §5.2, §13.4 item 1).
7. **Lighting notes:** colour temperature, and which lights are on in late-night mode.

### 3.7 Pre-flight checklist

- [ ] Written permission from R&DE (§4), **including the after-close window for night 3**.
- [ ] Phone: ≥ 200 GB free, battery at 100%, power bank, lens clean.
- [ ] Apps tested at home: AFDCCapture (on-device checklist in capture-tooling.md §2.8 passed), SplatKing as backup, 3D Scanner App, Scaniverse.
- [ ] Do Not Disturb on, auto-lock off, Low Power Mode off.
- [ ] Tape and laser; optional 1–1.5 m pole; grey card; zone map with planned paths and clip names.
- [ ] Mac with Brush and ffmpeg ready, plus the `build-lod` binary.
- [ ] Notebook page for ISO, shutter and Kelvin values to reuse across nights.

### 3.8 Pilot night (night 1): measurements to take

These answer the spec's open questions (§7.4).

- [ ] **Floor-level check.** Walk the whole intended walkable area. Note any steps, ramps or raised areas, with photos. Then check the night-2 LiDAR mesh for floor-height variation of more than 2 cm.
- [ ] **Cutout inventory.** Count the stations, warmers, sneeze guards, beverage machines and screens to be replaced. Measure one of each (L × W × H).
- [ ] **Floor footprint.** Measure the overall length and width of the walkable floor (the laser across the hall), to fix the origin and test the 50 × 35 m assumption.
- [ ] **Flicker test.** Film a white wall at 1/60, 1/100 and 1/120 s.
- [ ] Back home, run the pilot through the full pipeline (masks → COLMAP → gsplat AA → cleanup → `build-lod`) and record:
  - [ ] **`.rad` bytes per million splats** at `--max-sh=0`, `1` and `2`, each with and without `--cluster-sh`, on the real pilot scan;
  - [ ] **splats per square metre** needed for acceptable free-look quality on the pilot line. Multiply by the floor area to forecast the whole-hall count against the budget;
  - [ ] **position-stepping test.** Load the pilot `.rad` translated by +25 m in x (`splat-transform -t 25,0,0` before `build-lod`, or a `transform` in a dev manifest). Compare `pagedExtSplats` on vs off at close range;
  - [ ] **anti-aliasing check.** Compare the pilot in Spark with the spec's AA mode against SuperSplat;
  - [ ] **counter-front opacity.** Place an opaque test box 0.3 m behind a scanned counter front and look for show-through.

### 3.9 "Did it work?" checklist (on site, before leaving each night)

- [ ] Scrub 3 random clips per zone at 100% zoom: frames are sharp while walking.
- [ ] No flicker banding.
- [ ] Exposure and white balance stayed locked, and match the previous night's values.
- [ ] Every clip starts and ends on a landmark. The spine loop is complete and connects to the previous night's zones.
- [ ] Each station has low, eye-level and high passes from both sides, plus a straight-on counter-front pass.
- [ ] Seating: every aisle walked both ways; orbits at intersections; an outward-facing perimeter loop done.
- [ ] LiDAR-mode COLMAP export opens and looks like the room.
- [ ] Quick splat of one station (Scaniverse or SplatKing Pro) looks plausible.
- [ ] LiDAR mesh covers the walkable floor without large holes.
- [ ] Measurements recorded; origin feature photographed.
- [ ] Clips containing people are noted.
- [ ] Everything copied off the phone.

---

## 4. People, permission, privacy (short)

- **Permission:** Stanford's University Communications policy states that filming in **"student residences, dining halls, libraries, classrooms and laboratories" requires "advance written permission"**. Its rules for non-Stanford filming also bar content made for "company-owned channels", including websites ([UComm filming policy, verified](https://ucomm.stanford.edu/policies-and-guidance/filming-and-photography-campus)). A student course project published on a personal or course site is not obviously "personal use".
  - **Prudent step:** email R&DE / Stanford Dining management for AFDC before the pilot night. Describe the purpose, the late-night timing, no recording of people, and publication as a course project. Get a written OK, and tell the on-duty manager when you arrive.
  - The decision is the student's, but without written permission the scan could be asked to come down, which would sink the project.
- **People in frame:** diners and staff at the late-night counter and in the south seating area.
  - **Avoid capturing them:** schedule those zones last, wait for gaps, or skip close-ups.
  - **Remove them from the result:** masked training (SAM 3 text prompt "person" → masks → Brush masks folder / LichtFeld mask loss / patched gsplat loss), or drop frames containing people where coverage allows. Moving people mostly turn into sparse floaters that cleanup removes, but **seated, still people do get reconstructed**, so they must be masked or deleted.
  - **Final pass:** inspect the published splat in SuperSplat for any remaining human shapes and delete them.
- **Data handling:** FarmShare is "not approved for … personally identifiable information" ([policy](https://docs.farmshare.stanford.edu/docs/policy/)). Incidental faces are not the PHI/SSN-class data that policy targets, but the conservative path is to **mask or blur people on the Mac first, or drop those frames, before uploading**. Asking SRCC is cheap.
- **Publishing:** publish only the cleaned splat, never raw frames. No faces, no staff name badges, no screens showing personal information.

---

## 5. Post-processing to a web deliverable

### 5.1 Cleanup (offline; only for what must never be seen)

**Tools:**

- **SuperSplat** v3.7.0 ([releases](https://github.com/playcanvas/supersplat/releases)): crop, brush and lasso selection, the orient tool, an overdraw heat-map, PLY export.
- **splat-transform** v3.11.1 ([README](https://github.com/playcanvas/splat-transform)): `--filter-box`, `--filter-floaters`, `--filter-cluster`, `-V`, `-H`, `--decimate[-adaptive]`, `-t/-r/-s`, `--stats`.

**Order:**

1. **Bake the final transform** (§3.4).
2. `--filter-box` to the hall bounds, keeping **y ≥ −0.02** (removes below-floor reflections).
3. Delete splats behind each window plane.
4. `--filter-floaters`.
5. Delete leftover people by hand in SuperSplat.
6. Merge per-zone masters if training was split.
7. Apply the budget (§5.3).
8. Write `master.ply`.

**Do not pre-cut stations.** Warmers, sneeze guards and screens stay in the file and are hidden by `cutouts` at runtime (spec §13.2 item 6).

**Format caution for `build-lod`:** splat-transform's `--decimate` writes `opacity_linear` instead of the standard `opacity` logit. **Write the final PLY with `--ply-logit-opacity`** unless `build-lod` is confirmed to read `opacity_linear`. I did not check its PLY reader for that column.

### 5.2 Cutouts and replacement models (runtime)

- **Cutouts:** one box per warmer, sneeze guard, machine or screen to hide. Each entry has `id`, `shape: "box"`, centre `position`, `quaternion` and **full extents in `size`** (the renderer halves them internally), with `softEdge` of about 0.02. Enlarge each box by about 3–5 cm per side so the reflective halo goes too.
- **Expected count** for the whole hall: about **20–40** (§7.4 Q2).
- **Behind each cutout:** the scan shows whatever was captured behind the object, which may be thin. A replacement model must **fill the cutout's visible footprint**, or the capture must cover the wells and backsplash (§3.2 item 6).
- **Replacement models:** `.glb`, uncompressed or meshopt (no Draco or KTX2). Author them either in the world frame, or in an anchor's local frame with `anchor` set.

### 5.3 Splat budget, SH degree and `.rad` size (measured)

**Test.** Spark v2.4.0's `build-lod` (the binary built by the renderer lane), `--quality`, on a real scan: the 301k-splat `fireplace.spz` sample (SH0). I decoded it to PLY and added **synthetic** SH bands for degrees 1–2. The random coefficients have std of about 0.06 for band 1 and 0.04 for band 2. Random noise compresses no better than real SH, so treat the SH rows as **upper-bound-ish**. Script: `scratchpad/capture-research/scripts/spz2ply.py`. [measured]

| `build-lod` setting | `.rad` size | MB per million input splats | Max splats in 80 MB |
|---|---|---|---|
| SH0 | 6.39 MB | **21.2** | ~3.8M |
| SH1 | 8.57 MB | **28.5** | ~2.8M |
| SH2 | 11.89 MB | **39.5** | ~2.0M |
| SH1 + `--cluster-sh` | 7.53 MB | 25.0 | ~3.2M |
| SH2 + `--cluster-sh` | 8.10 MB | **26.9** | ~3.0M |

**Why it costs this much** [verified in `rust/spark-lib/src/rad.rs` at v2.4.0]:

- The LoD tree adds **about 28% more nodes** than input splats ("LoD growth factor: 1.278").
- `.rad` stores **centres as float32** (`Auto` resolves to `F32LeBytes` "to be safe"), opacity as f16, colour as 8-bit delta, scales as 8-bit log, orientation as octahedral 8-8-8, and SH as signed 8-bit per coefficient. Each property is DEFLATE-compressed per chunk.
- `--cluster-sh` replaces per-splat SH with a ≤64K-entry codebook plus a 16-bit label per splat. Clustering took 113 s (SH1) and 263 s (SH2) for 301k splats on the M1 Pro, using GPU clustering in f16. Scaling linearly, expect **about 30–75 min for 4–6M splats** [estimate]. The quality cost of a 64K codebook on real SH is **unverified**; compare against an unclustered build on the pilot.

**Whole-hall forecast** [estimate, to be replaced by the pilot's splats per m²]:

| Area | Splats |
|---|---|
| Serving area (dense; data lives here) | ~2–3M |
| Seating zones | ~2–3M |
| **Total for good free-look quality** | **~4–6M** |

At the measured rates, that is:

| SH setting | Size for 4–6M splats |
|---|---|
| SH0 | ~85–130 MB |
| SH2 + `--cluster-sh` | ~110–160 MB |
| SH2 unclustered | ~160–240 MB |

**It does not fit in 80 MB at the spec's `--max-sh=2` without both clustering and fewer splats.**

**What I will do within 80 MB unless the budget changes** (in this order):

1. **Build `--max-sh=2 --cluster-sh`.** If clustering artifacts show on the pilot, use SH1 + `--cluster-sh` (25.0 MB/M) or SH0 (21.2 MB/M) instead. Mobile already runs SH0 (spec §13.2 item 3). The steel and glass that benefit most from SH are cut out.
2. **Spend splats unevenly.** Serving area at full density. Seating and ceilings decimated with `splat-transform --decimate-adaptive` (applied per region with `--filter-box` splits, then merged).
3. Target about **3.0M splats at clustered SH2** (~80 MB), or **~3.8M at SH0**.

**If the renderer can raise the total to about 120–150 MB**, I would ship **~4.5–5.5M splats at clustered SH2**. Paged loading keeps the first interactive view at about 12 MB either way (spec §13.2 item 11). This is raised in §7.5.

**File count:** **one `hall.rad`**, as the spec prefers. `build-lod` on the merged 4–6M-splat master is fine offline (the runtime docs quote about 1–3 s per million splats for LoD building, and `--quality` is slower but still minutes). Use `--rad-chunked` only if the renderer asks for it. I see no capture-side reason for zone files, unless one zone has to be re-captured and rebuilt alone late in the schedule; that would be a 2–3-file escape hatch.

### 5.4 Collision proxy and walkable polygons (whole floor)

- **`collision.glb`:** hand-authored boxes in Blender over `lidar_reference.glb`:
  - floor slab(s), walls, counters, columns;
  - **table clusters in the seating zones as boxes**, with chairs ignored;
  - at most 5k triangles (≈ 400 boxes at 12 triangles each, which leaves room).
  - Used for pick occlusion and anchor picking (spec §5.5, §13.1). It does not need to be watertight. Estimated effort: **about 0.5–1 day for the whole floor.**
- **`nav.walkable` / `nav.obstacles`** (2D `[x, z]` polygons in `scene.json`; spec §5.2):
  - Trace them in Blender on a top-down view of the LiDAR mesh. A short script exports the polygon vertices to JSON.
  - **The walkable outer polygon must lie inside the well-captured envelope.** Draw it at least 0.5 m inside the captured camera trajectories. The splat degrades outside them, and the renderer does not read `cameras.json` (spec §13.2 item 8).
  - Obstacles: counters, table clusters and columns, inflated by nothing, because the renderer applies `nav.radius` = 0.3 m.
  - Whether visitors can walk *between* seating tables is a design choice. The default is wide aisles only, which keeps the obstacle count small.
- **Cross-check (optional):** splat-transform's voxel collision (`--voxel-carve 1.6,0.3 --collision-mesh`; [guide](https://developer.playcanvas.com/user-manual/splat-transform/collision/)) gives an automatic navigable-space map to compare against the hand-drawn polygons.
- **Views:** about 6–10 named `views` (entrance, each serving line, each seating zone) chosen from well-covered positions.

### 5.5 Anchors (per architecture.md §4.1 and §12.1)

- **Authoring:** use the renderer's `?debug` click-to-pick tool (raycasts `collision.glb` or `lidar_reference.glb` and copies position and normal; Lane E, about Nov 14), or Blender empties. Cross-check against tape measurements.
- **Anchor frame:** `position` is the attach point on the surface. Local **+Y = surface normal**, **+Z = toward the diner** standing in front, **+X = the diner's right**.
- **`surface`:** `{width, depth}` along local X and Z, centred on `position`.
- **Station anchors** carry `trigger: {radius}`.
- **Provenance** goes under `meta`.
- **What gets hidden** is listed in `cutouts`, not on anchors.

```jsonc
// excerpt of scene.json (shape per architecture.md §12.1)
{
  "splatRender": { "antialiased": true, "maxSh": { "desktop": 2, "mobile": 0 } },
  "cutouts": [
    { "id": "S03-warmer", "shape": "box", "position": [4.2, 0.6, -2.5], "quaternion": [0, 0, 0, 1],
      "size": [1.9, 1.3, 1.0], "softEdge": 0.02 }
  ],
  "anchors": [
    { "id": "S03-W2", "type": "tray_well", "station": "S03", "label": "Grill, well 2",
      "position": [4.212, 0.915, -2.48], "quaternion": [0, 0, 0, 1],
      "surface": { "width": 0.53, "depth": 0.325 },
      "meta": { "source": "picked-lidar", "confidence_m": 0.03 } },
    { "id": "S03", "type": "station", "label": "Grill",
      "position": [4.2, 0.9, -2.5], "quaternion": [0, 0, 0, 1], "trigger": { "radius": 2.0 } }
  ],
  "capture": { "frame": "afdc-v1", "units": "m", "up": "+Y", "origin": "bbox centre of walkable floor; 0.42 m E of column C4 face", "...": "..." }
}
```

### 5.6 One coordinate system and compositing (per the spec)

- **One frame, baked in.** Everything is delivered in the §4.1 frame. The real scan's `SplatAsset` has **no `transform`**.
- **gsplat:** set `normalize_world_space=False`, or apply the inverse transform, before export.
- **Compositing.** Spark draws splats after opaque meshes, depth-tested but without writing depth. As a result:
  - an opaque mark **in front of** the scan hides it;
  - a scanned surface **in front of** an opaque mark hides the mark wherever the scan is opaque (spec §1.2 spike).
- **Capture consequence:** counter fronts, table edges and other surfaces that stand between a visitor and data must be **densely and opaquely reconstructed**. That is why §3.2 adds counter-front passes and §3.8 adds a show-through test.
- **No occluder meshes** (spec §1.3 rule 4).
- **Glass replacements** are blended meshes drawn after the splats. They are correct as long as no scanned splats remain inside or directly in front of the pane, so make the cutouts generous.

---

## 6. Risk register

| # | Risk | Likelihood | Impact | Cheapest mitigation |
|---|---|---|---|---|
| 1 | SfM mis-registers repeated stations or **identical seating rows**, or splits into components | Med-High | High | Continuous video with sequential and loop matching; ultrawide; landmarks; spine loop; incremental or `pose_prior_mapper`; ARKit alignment of components; LiDAR-mode poses as a last resort |
| 2 | **Whole-hall quality exceeds the 80 MB budget** | High | Med-High | `--cluster-sh` (SH2 ≈ 26.9 MB/M), or SH1/SH0; uneven splat spend; ask for 120–150 MB (§7.5); fall back to "serving area only" |
| 3 | Steel, glass, glossy floor, black windows | High | Med | Offline below-floor and behind-window deletion; runtime cutouts plus replacement models |
| 4 | **Counter fronts thin or holey, so marks show through** (consequence of no occluders) | Med | Med | Counter-front passes; show-through test on the pilot; if needed, a replacement front panel model (opaque, so it composites correctly) |
| 5 | **People in Z4 and Z7**; masks miss small or far figures | High | Med | After-close window; capture those zones last; Vision or SAM 3 masks, dilated; frame culling; SuperSplat final sweep |
| 6 | **Cross-night inconsistency** (exposure, white balance, moved chairs) | Med | Med | Record and reuse manual values; PPISP or bilateral grid; spine re-shoot each night; do not move furniture |
| 7 | Not enough time (three nights plus processing) | High | High | Pilot this week; fallback ladder with dates; Mac pipeline in parallel |
| 8 | FarmShare queue waits and limits near Thanksgiving and the deadline | Med | High | Night submissions; shorter `--time` for backfill; RunPod running the same venv recipe |
| 9 | FarmShare access, environment, or policy on frames with people | Med | Med | Day-1 smoke test; mask and blur on the Mac before upload; ask SRCC |
| 10 | Permission refused, or no after-close window | Low-Med | Very high / Med | Written request now; if there is no window, use the gap-and-distance protocol in §3.2 |
| 11 | Floor not flat (steps, raised areas) | Unknown | Med | Night-1 floor survey; split walkable polygons; tell the renderer (2D nav assumes flat) |
| 12 | Scale, up-axis or origin wrong | Low-Med | High | ARKit alignment, ≥3 tape checks including one across the hall, `calibration.glb` |
| 13 | Position stepping at the far ends (float16 runtime packing) | Low | Low | Origin at the bbox centre; `pagedExtSplats` on (spec); pilot +25 m test |
| 14 | `build-lod` input quirks (e.g. `opacity_linear` after decimation) | Low-Med | Low | Write the final PLY with `--ply-logit-opacity`; validate with `--stats` and a Spark load |

---

## 7. Handoff to the renderer

### 7.1 Artifacts (per architecture.md §13.1)

All files use one frame: right-handed, +Y up, metres, serving-level floor at y = 0, origin at the bbox centre of the walkable floor, +X along the main serving line. The scan has no runtime `transform`.

| File | Contents |
|---|---|
| `scene.json` | Conforms to §12.1. Holds `splats` (one entry: `hall`, `paged: true`, `bytes`, `splats`), `splatRender` (`antialiased: true`; `maxSh` set to the degree the `.rad` was built with for desktop, and 0 for mobile), `cutouts` (~20–40), `models`, `anchors` (IDs from the data lane), `views` (6–10), `nav` (`eyeHeight` 1.6, `radius` 0.3, walkable and obstacles, spawn, `proxy: "meshes/collision.glb"`), and `capture` (transform chain, trainer and versions, capture dates, origin description, splats per m², measured `.rad` rates). |
| `splats/hall.rad` | `build-lod` at Spark **v2.4.0**, `--quality --max-sh=2 --cluster-sh` (fall back to `--max-sh=1` or `0` if clustering hurts; see §5.3, §7.5), trained **with** anti-aliasing, uncut, ≤ 80 MB unless the budget changes |
| `meshes/collision.glb` | Hand-authored boxes, ≤ 5k triangles |
| `meshes/<model>.glb` | Replacement warmers, guards, machines, screens (with the modeling work) |
| `meshes/calibration.glb`, `meshes/lidar_reference.glb` | Listed as `models` with `debug: true`; not shipped to users |
| (kept by capture, not shipped) | `master.ply`, COLMAP model, `cameras.json` (used only to draw the walkable polygon) |

Dropped from my first proposal: `occluders.glb`, `walkable.glb`, `anchors.json`, `walkable.json`, `scene_manifest.json` (all merged into `scene.json`), the `station_*` pre-cuts, the `*.mobile.*` files, and SOG/SPZ delivery.

### 7.2 Resolved with the renderer

My twelve questions are answered in **architecture.md §13.2**, and I have adopted those answers throughout this report:

- Spark 2.4.0 and `.rad` paged.
- Anti-aliasing on, for every file.
- SH: the spec says `--max-sh=2` if it fits, else 1; mobile at SH0. The size consequences are in §7.5.
- Spark's default budgets.
- Multiple splat files sort correctly, but one file is preferred.
- Runtime cutouts.
- No occluders.
- Eye height 1.6 m, 60/75° vertical FOV, walkable polygon inside the captured envelope.
- The frame as proposed, with float32 paged encoding.
- A `?debug` pick tool.
- LoD streaming with about 12 MB to first view.
- Opaque marks; glass drawn after the splats.

**Still open** (my side): none that block the pipeline. The budget question is in §7.5.

### 7.3 Changes made to match architecture.md §13.3

1. Merged into one `scene.json`.
2. Anchor fields adjusted: `surface` has no `normal`; `replaces_scan` became a `cutouts` entry; `meta` added; `frame`, `units` and `up` moved under `capture`.
3. Anchor frame convention adopted; station `trigger` added.
4. `occluders.glb`, `walkable.glb`, station pre-cuts and mobile files dropped.
5. `.rad` delivery via `build-lod`. The Rust toolchain is already installed (`~/.cargo/bin`).
6. Anchor IDs come from the data lane.

### 7.4 Answers to the spec's four remaining questions (§13.4)

1. **Is the serving level one flat floor everywhere the visitor may walk?**
   - **Research can't settle this.** AFDC is a two-storey building, and I found no floor plan. **Site check on night 1** (§3.8), then a LiDAR-mesh height check after night 2.
   - The dining floor counts as flat if its height varies by less than about 2 cm.
   - If there are steps or raised platforms, I will either exclude them from `nav.walkable` (obstacles) or flag them so the renderer can decide about per-polygon floor heights.
2. **Roughly how many cutouts?**
   - **Estimate: about 20–40 for the whole hall.** That is roughly 6–10 serving stations × (one warmer box + one sneeze-guard box), plus about 5–10 beverage machines and menu screens.
   - That is within the spec's "few dozen". People, below-floor and behind-window reflections are deleted offline, not cut at runtime.
   - **The exact count comes from the night-1 inventory.**
3. **`.rad` size per million splats at SH1 and SH2:**
   - **Measured on a proxy today** (§5.3): **SH1 28.5 MB/M, SH2 39.5 MB/M** (SH0 21.2; SH1 + `--cluster-sh` 25.0; SH2 + `--cluster-sh` 26.9).
   - These are upper-bound-ish because the SH coefficients were synthetic.
   - **The pilot scan will give real numbers** (§3.8).
   - Consequence: **SH2 caps an 80 MB file at about 2.0M splats, or about 3.0M with `--cluster-sh`.**
4. **Position stepping at the far ends with Spark's default encoding:**
   - **Partly answered from source.** The `.rad` file itself stores **float32 centres** (`RadCenterEncoding::Auto` → `F32LeBytes` in `rad.rs` v2.4.0), so the file loses no precision. Any stepping comes only from Spark's **runtime** float16 packing when `pagedExtSplats` is off.
   - With the origin at the floor's bbox centre and an assumed 50 × 35 m floor, the far ends sit at |x| ≈ 16–25 m, where float16 steps by 1/64 m ≈ 1.6 cm (between 8 and 16 m it is ≈ 0.8 cm).
   - **The pilot is one serving line near the origin, so it cannot show this by itself.** §3.8 adds a +25 m translated test to compare `pagedExtSplats` on vs off.
   - My expectation: barely visible on fine edges at close range. Keep `pagedExtSplats` on unless it costs measurable frame time on phones.

### 7.5 Disagreements with the renderer spec

1. **"Up to about 4M splats" and "`--max-sh=2`" and "≤ 80 MB" cannot all hold.**
   - Measured rates (§5.3) give ~160 MB for 4M splats at SH2, ~108 MB at SH2 with `--cluster-sh`, and ~85 MB at SH0.
   - **Proposal:** add **`--cluster-sh`** to the spec's `build-lod` command; it is the cheapest way to keep SH2. Drop to SH1 or SH0 only if clustering artifacts show, and set `splatRender.maxSh.desktop` to match.
   - **And** reconsider the 80 MB total for the whole-hall scope. With paged loading, the total mostly affects bandwidth and storage, not time to first view.
   - I would ask for **~120–150 MB** to keep the seating zones decent. If 80 MB is firm, the seating zones will be visibly softer than the serving area.
2. **One file for the whole hall is fine at runtime, but costly to iterate.** Any re-capture means re-merging and rebuilding the whole LoD tree, which with `--cluster-sh` takes tens of minutes. I will ship one file as preferred, but I may move to **2–3 files** (serving / seating north / seating south) if a late zone re-shoot happens. The spec allows up to about 6.
3. **Anti-aliasing, scene-wide, is fine for the primary plan.** But it binds the fallbacks: Scaniverse output (fallback step 4) and most app-trained splats are not AA. A Plan-C scene must set `antialiased: false`, and mixing AA and non-AA sources in one scene is not allowed. I flag this so nobody combines a gsplat hero line with Scaniverse seating.
4. **`.rad` from gsplat output:** no problem expected. `build-lod` reads standard 3DGS PLY, and the renderer lane built from a `.spz`. The one trap is splat-transform's decimated PLY (`opacity_linear`); I will write the standard logit (§5.1).
5. **No occluders:** agreed, given the spike. Recorded consequence: data placed behind thin scanned features (sneeze-guard frames, chair backs, railings) may partly show through. Keep marks in front of, or on top of, scanned surfaces, or behind solid counter fronts.

---

## 8. Open questions for the project owner

- **FarmShare:** is your account active? Any group allocation? Can you confirm the live QoS and that `/scratch` is mounted on GPU nodes?
- **Permission:** will you request written permission from R&DE, **including a 30–60 min after-closing window** for the south seating area and the late-night counter?
- **People and FarmShare:** is uploading frames with masked or blurred people acceptable, or must those frames stay on the Mac (then train those zones with Brush locally, or cull them)?
- **Station list** and IDs from the data lane.
- **Budget:** optional SplatKing Pro purchase; about $20–40 of fallback cloud GPU.
- **Walking between seating tables,** or aisles only?

## Sources (primary unless marked)

- Renderer spec: `agents/web-app-spec.md` (§0, §1, §4, §12.1, §13)
- Spark v2.4.0 source: `rust/spark-lib/src/rad.rs`, `rust/build-lod/src/main.rs` at https://github.com/sparkjsdev/spark/tree/v2.4.0 · docs https://sparkjs.dev/docs/lod-getting-started/ , https://sparkjs.dev/docs/performance/ , https://sparkjs.dev/docs/spark-renderer/
- `.rad` size measurements: `scratchpad/capture-research/radtest/` (inputs, logs, outputs) and `scratchpad/capture-research/scripts/spz2ply.py`
- COLMAP releases and FAQ: https://github.com/colmap/colmap/releases · https://github.com/colmap/colmap/blob/main/doc/faq.rst · GLOMAP: https://github.com/colmap/glomap
- gsplat: https://github.com/nerfstudio-project/gsplat · Brush: https://github.com/ArthurBrussee/brush · OpenSplat: https://github.com/pierotofy/OpenSplat · LichtFeld Studio: https://github.com/MrNeRF/LichtFeld-Studio · Postshot: https://www.jawset.com/ · SAM 3: https://github.com/facebookresearch/sam3
- PlayCanvas: https://github.com/playcanvas/splat-transform · https://github.com/playcanvas/supersplat/releases · https://developer.playcanvas.com/user-manual/splat-transform/collision/ · SOG: https://blog.playcanvas.com/playcanvas-open-sources-sog-format-for-gaussian-splatting/ · SPZ: https://github.com/nianticlabs/spz
- FarmShare: https://docs.farmshare.stanford.edu/ · history https://github.com/stanford-rc/farmshare-docs (commit `be383c1c6c`) · [third-party] https://github.com/brando90/agents-config/pull/79 · L40S: https://www.nvidia.com/en-us/data-center/l40s/
- App Store listings (iTunes lookup API, 2026-11-10): SplatKing id6759175085, Scaniverse id1541433223, 3D Scanner App id1419913995, Luma id1615849914, Splatcatcher id6759800588, 3D Splat App id6760239941, Polycam id1532482376
- Scaniverse pricing and notes: https://nianticspatial.com/pricing · https://www.nianticspatial.com/capture/scaniverse-release-notes · Polycam pricing: https://poly.cam/pricing
- Apple: https://developer.apple.com/videos/play/wwdc2026/279/ · https://radiancefields.com/platforms/apple [third-party] · RoomPlan: https://developer.apple.com/forums/thread/707355
- Stanford filming policy: https://ucomm.stanford.edu/policies-and-guidance/filming-and-photography-campus
- Secondary: Radiance Fields (SplatKing, KIRI, Luma, LuluSplat), SkyeBrowse, RunPod trackers, Insta360 coverage, World Labs notes, AFDC size (Campanile, FoodService Director)

**Could not verify:**

- Scaniverse camera-pose export.
- SplatKing per-lens resolution in dual-lens video.
- Apple Vision person-mask quality on small or far figures.
- M1 Pro training speeds.
- FarmShare's current QoS limits, port forwarding and `/scratch` quota.
- `build-lod` support for `opacity_linear`.
- Real (non-synthetic) SH compression in `.rad`.
- AFDC floor dimensions and flatness.
