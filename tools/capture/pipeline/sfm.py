# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "pycolmap==4.2.1"]
# ///
"""Stage 6: structure from motion with pycolmap, in an arbitrary frame (align.py makes it metric and upright).

    uv run tools/capture/pipeline/sfm.py --work W [--mapper global|incremental] [--gpu]

1. SIFT features on W/images/, one OPENCV camera per clip folder; W/masks/ (if present) removes features on people.
   Clips with poses (ARKit, SplatKing) start from their own intrinsics.
2. Sequential matching, overlap 10, with vocabulary-tree loop detection (COLMAP downloads its default tree on first
   use, so the first run needs the network).
3. Global mapping (GLOMAP, default) or incremental mapping.
Writes W/colmap/database.db, W/colmap/sparse/<n>/ (largest model first, so sparse/0 is the one to use) and
W/reports/sfm.json.

GENTLE=1 in the environment caps it at 2 threads (with `taskpolicy -b`, the laptop stays usable; much slower).
On FarmShare use the pycolmap-cuda12 wheel and --gpu; the pycolmap installed by uv here is CPU-only.

Worked if: >= 95% of each clip's images are registered, mean reprojection error < 1.5 px, 1 model.
"""
import argparse
import shutil
import time
from pathlib import Path

import pycolmap

from common import check, die, gentle_threads, read_json, write_report


def known_intrinsics(database: Path, work: Path) -> None:
    """Posed clips (arkit/<clip>.json) know their intrinsics: start each clip's camera from them as a prior.

    Without this COLMAP guesses the focal length from the image size, and the global mapper warns that it "depends on
    reasonably good focal length priors". Bundle adjustment still refines them. Focus is locked for a whole clip, so
    the first frame's K stands for the clip; ARKit reports no distortion, so the OPENCV terms start at 0."""
    priors = {}
    for path in sorted((work / "arkit").glob("*.json")):
        frames = read_json(path)["frames"]
        if frames:
            priors[path.stem] = frames[0]["K"]
    if not priors:
        return
    db = pycolmap.Database.open(database)
    done = set()
    for image in db.read_all_images():
        clip = image.name.split("/")[0]
        if clip in priors and image.camera_id not in done:
            camera = db.read_camera(image.camera_id)
            camera.params = [*priors[clip], 0.0, 0.0, 0.0, 0.0]
            camera.has_prior_focal_length = True
            db.update_camera(camera)
            done.add(image.camera_id)
            print(f"  {clip}: camera {image.camera_id} starts from the clip's own K {priors[clip]}")
    db.close()


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", required=True, type=Path)
    ap.add_argument("--mapper", choices=["global", "incremental"], default="global")
    ap.add_argument("--gpu", action="store_true", help="CUDA feature extraction and matching (FarmShare)")
    args = ap.parse_args(argv)
    work = args.work.resolve()
    threads = gentle_threads() or -1  # -1 = all cores
    device = pycolmap.Device.cuda if args.gpu else pycolmap.Device.cpu
    if args.gpu and not pycolmap.has_cuda:
        die("--gpu given but this pycolmap has no CUDA (install pycolmap-cuda12==4.2.1)")

    images, masks = work / "images", work / "masks"
    names = sorted(str(p.relative_to(images)) for p in images.rglob("*.jpg"))
    if not names:
        die(f"no frames in {images}; run extract_frames.py first")
    print(f"read {len(names)} frames from {images}" + (f", masks from {masks}" if masks.exists() else ", no masks"))

    colmap = work / "colmap"
    shutil.rmtree(colmap, ignore_errors=True)  # a stale database would mix old and new image ids
    (colmap / "sparse").mkdir(parents=True)
    database = colmap / "database.db"
    t0 = time.time()

    # 1. Features. PER_FOLDER = one camera per clip; images are named <clip>/<name>.jpg.
    reader = pycolmap.ImageReaderOptions()
    reader.camera_model = "OPENCV"
    if masks.exists():
        reader.mask_path = str(masks)  # COLMAP reads <mask_path>/<image name>.png; black = no features
    extraction = pycolmap.FeatureExtractionOptions()
    extraction.num_threads = threads
    pycolmap.extract_features(database, images, camera_mode=pycolmap.CameraMode.PER_FOLDER, reader_options=reader,
                              extraction_options=extraction, device=device)
    print(f"features: {time.time() - t0:.0f} s")
    known_intrinsics(database, work)

    # 2. Sequential matching with loop closure. pycolmap's default vocab_tree_path is "." (no tree);
    # "" makes COLMAP fetch its default tree.
    pairing = pycolmap.SequentialPairingOptions()
    pairing.overlap = 10
    pairing.loop_detection = True
    pairing.vocab_tree_path = ""
    pairing.num_threads = threads
    matching = pycolmap.FeatureMatchingOptions()
    matching.num_threads = threads
    pycolmap.match_sequential(database, matching_options=matching, pairing_options=pairing, device=device)
    print(f"matching: {time.time() - t0:.0f} s")

    # 3. Mapping. Both mappers return {index: Reconstruction}; we rewrite them largest first.
    out = colmap / "mapper_out"
    out.mkdir()
    if args.mapper == "global":
        options = pycolmap.GlobalPipelineOptions()
        options.num_threads = threads
        options.mapper.num_threads = threads
        models = pycolmap.global_mapping(database, images, out, options)
    else:
        options = pycolmap.IncrementalPipelineOptions()
        options.num_threads = threads
        models = pycolmap.incremental_mapping(database, images, out, options)
    shutil.rmtree(out)
    print(f"mapping ({args.mapper}): {time.time() - t0:.0f} s")
    if not models:
        die("the mapper produced no model (too few matches?); check the frames, or try --mapper incremental")

    models = sorted(models.values(), key=lambda r: r.num_reg_images(), reverse=True)
    for i, rec in enumerate(models):
        (colmap / "sparse" / str(i)).mkdir()
        rec.write(colmap / "sparse" / str(i))
    print(f"wrote {len(models)} model(s) to {colmap / 'sparse'}")

    best = models[0]
    registered = {best.image(i).name for i in best.reg_image_ids()}
    clips = {}
    for name in names:
        c = clips.setdefault(name.split("/")[0], {"images": 0, "registered": 0})
        c["images"] += 1
        c["registered"] += name in registered
    for c in clips.values():
        c["share"] = round(c["registered"] / c["images"], 3)
    report = {
        "mapper": args.mapper,
        "images": len(names),
        "registered": len(registered),
        "per_clip": clips,
        "models": len(models),
        "model_sizes": [m.num_reg_images() for m in models],
        "mean_reprojection_error_px": round(best.compute_mean_reprojection_error(), 3),
        "points": best.num_points3D(),
        "seconds": round(time.time() - t0),
    }
    write_report(work, "sfm", report)
    print(f"model 0: {len(registered)}/{len(names)} images, {report['points']} points, "
          f"reprojection error {report['mean_reprojection_error_px']} px")
    print("Worked if:")
    for clip, c in clips.items():
        check(c["share"] >= 0.95, f"{clip}: {c['registered']}/{c['images']} registered ({c['share']:.0%} >= 95%)")
    check(report["mean_reprojection_error_px"] < 1.5, f"mean reprojection error {report['mean_reprojection_error_px']} px < 1.5")
    check(len(models) == 1, f"{len(models)} model(s), target 1")


if __name__ == "__main__":
    main()
