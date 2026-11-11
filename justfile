# Shortcuts for this repository. Run `just` to list them.
#
# House rules, so this file stays small:
#   - This is the only justfile. No modules, no imports, no recipes that call other recipes in chains.
#   - Every recipe is a thin wrapper over one command that also works on its own; the README shows
#     both, so nothing here is required to use the project.
#   - Names are flat, with a short area prefix (data-, label-, capture-, ios-), grouped for listing.
#
# Heavy recipes run at background priority on macOS (efficiency cores only), so the laptop stays
# usable while they run. `just fast=1 <recipe>` runs at normal priority. Elsewhere it does nothing.
fast := ""
gentle := if fast != "" { "" } else if os() == "macos" { "taskpolicy -b" } else { "" }
# Scripts that have their own thread caps read this.
export GENTLE := if gentle != "" { "1" } else { "" }

[private]
default:
    @just --list --unsorted

# ---------------------------------------------------------------------------------------------

# Install the web app's dependencies (Node 24, pnpm 10)
[group('web app')]
install:
    pnpm install --frozen-lockfile

# Run the site locally with live reload
[group('web app')]
dev:
    pnpm dev

# Lint, type-check, unit tests and a production build: run before every commit
[group('web app')]
check:
    {{ gentle }} pnpm check

# Unit tests only
[group('web app')]
test:
    {{ gentle }} pnpm test

# Browser smoke tests (Playwright, headless Chromium)
[group('web app')]
e2e:
    {{ gentle }} pnpm e2e

# Production build into dist/
[group('web app')]
build:
    {{ gentle }} pnpm build

# Serve the production build locally
[group('web app')]
preview:
    pnpm preview

# Auto-format and apply safe lint fixes
[group('web app')]
format:
    pnpm format

# ---------------------------------------------------------------------------------------------

# Check a scene manifest against the schema, e.g. just validate-scene public/scenes/test/scene.json
[group('scenes')]
validate-scene PATH:
    pnpm validate-scene {{ PATH }}

# Download the development scan files listed in scripts/assets.json into public/scenes/
[group('scenes')]
assets-pull:
    pnpm assets:pull

# Regenerate the small synthetic scene the tests use (public/scenes/test/)
[group('scenes')]
make-test-scene:
    node scripts/make-test-scene.mjs

# Convert a trained splat (.ply or .spz) into a streamable .rad file next to it
[group('scenes')]
build-rad INPUT *FLAGS:
    {{ gentle }} scripts/build-rad.sh {{ INPUT }} {{ FLAGS }}

# ---------------------------------------------------------------------------------------------

# Build the unified dining tables into build/ (pass --from N to start at stage N)
[group('data')]
data-build *ARGS:
    {{ gentle }} uv run pipeline/build.py {{ ARGS }}

# Pipeline tests on the committed fixtures (no raw data needed)
[group('data')]
data-test:
    {{ gentle }} uv run pytest pipeline/tests

# Compare the new tables with the old pipeline's; writes build/checks/compare_to_old.md
[group('data')]
data-compare:
    {{ gentle }} uv run pipeline/checks/compare_to_old.py

# Rewrite public/data/ and src/engine/data-types.ts from build/ (stage 6 alone)
[group('data')]
data-export:
    {{ gentle }} uv run pipeline/export.py

# Fail if public/data/ or src/engine/data-types.ts differ from what build/ produces
[group('data')]
data-check:
    {{ gentle }} uv run pipeline/build.py --check

# Stanfood against the official menus of the same services; writes build/checks/stanfood_agreement.md
[group('data')]
data-agreement:
    {{ gentle }} uv run pipeline/checks/stanfood_agreement.py

# Diet label checks into build/checks/diet.md (--draw-gold appends the remaining dish strata to the sample)
[group('data')]
diet-checks *ARGS:
    {{ gentle }} uv run pipeline/checks/diet_checks.py {{ ARGS }}

# Download the pinned Open Food Facts taxonomies and rewrite the seed table (the only networked data step)
[group('data')]
data-seed-off COMMIT:
    uv run pipeline/annotate/seed_off.py {{ COMMIT }}

# Run one analysis script against the built tables, e.g. just eda 02_coverage.py
[group('data')]
eda SCRIPT *ARGS:
    {{ gentle }} uv run eda/{{ SCRIPT }} {{ ARGS }}

# ---------------------------------------------------------------------------------------------
# The menu collector that runs as a GitHub Action (collector/README.md). These run it by hand.

# Collect the official menus once, e.g. just collect-official --out /tmp/menus --only-hall Arrillaga
[group('collector')]
collect-official *ARGS:
    uv run collector/collect_official.py {{ ARGS }}

# Fetch Stanfood days, e.g. just collect-stanfood --out /tmp/stanfood --from 2026-11-02
[group('collector')]
collect-stanfood *ARGS:
    uv run collector/collect_stanfood.py {{ ARGS }}

# Copy the Action's collected-data branch into collected/ for the pipeline
[group('collector')]
collect-pull:
    collector/pull_collected.sh

# Collector tests on saved pages (no network)
[group('collector')]
collect-test:
    {{ gentle }} uv run --with requests --with beautifulsoup4 python -m pytest collector/tests

# ---------------------------------------------------------------------------------------------

# Review proposed labels for ingredient terms: one key to agree, or correct (saves as you go)
[group('labelling')]
label-ingredients *ARGS:
    uv run pipeline/annotate/label_app/server.py ingredients {{ ARGS }}

# Review proposed vegetarian / vegan labels for dishes
[group('labelling')]
label-dishes *ARGS:
    uv run pipeline/annotate/label_app/server.py dishes {{ ARGS }}

# Turn a diet worklist into batch files for a model pass: just diet-batches ingredient  (--repeat: the 10% second run)
[group('labelling')]
diet-batches PASS *FLAGS:
    uv run pipeline/annotate/make_batches.py {{ PASS }} {{ FLAGS }}

# Check a run's model output and append it to the diet table: just diet-ingest ingredient v1 1
[group('labelling')]
diet-ingest PASS VERSION RUN:
    uv run pipeline/annotate/ingest_model_output.py {{ PASS }} {{ VERSION }} {{ RUN }}

# Rule on conflicts between published, ingredient-derived and reviewed labels
[group('labelling')]
label-conflicts *ARGS:
    uv run pipeline/annotate/label_app/server.py conflicts {{ ARGS }}

# Try the review page on made-up items: just label-demo dishes  (or ingredients, conflicts)
[group('labelling')]
label-demo TASK="ingredients":
    uv run pipeline/annotate/label_app/server.py {{ TASK }} \
      --in pipeline/annotate/label_app/fixtures/{{ TASK }}_sample.{{ if TASK == "conflicts" { "csv" } else { "jsonl" } }} \
      --proposed pipeline/annotate/label_app/fixtures/{{ TASK }}_proposed.csv \
      --earlier pipeline/annotate/label_app/fixtures/{{ TASK }}_earlier.csv \
      --out build/label-demo/{{ TASK }}.csv

# ---------------------------------------------------------------------------------------------

# Unit tests for the capture app's camera-free code (also checks the pipeline's fixture)
[group('ios capture app')]
ios-test:
    {{ gentle }} swift test --package-path capture/ios/CaptureCore

# Compile the capture app for a device, unsigned (a compile check; installs nothing)
[group('ios capture app')]
ios-build:
    {{ gentle }} xcodebuild -project capture/ios/AFDCCapture.xcodeproj -scheme AFDCCapture -destination 'generic/platform=iOS' CODE_SIGNING_ALLOWED=NO build

# Open the capture app in Xcode
[group('ios capture app')]
ios-open:
    open capture/ios/AFDCCapture.xcodeproj

# ---------------------------------------------------------------------------------------------
# Capture pipeline: one recipe per stage, in run order. W is a work folder (outside git).
# Stages, inputs, outputs and what "worked" looks like: capture/pipeline/README.md.

# Copy capture sessions from the iPhone (set DEVICE and BUNDLE_ID; see the pipeline README)
[group('capture')]
capture-pull WORK *ARGS:
    capture/pipeline/pull_from_phone.sh {{ WORK }} {{ ARGS }}

# Report on one raw session: files, exposure and focus constancy, depth
[group('capture')]
capture-check SESSION:
    uv run capture/pipeline/check_session.py {{ SESSION }}

# Fuse one session's LiDAR depth into a point cloud, to see that poses and depth agree
[group('capture')]
capture-inspect SESSION:
    uv run capture/pipeline/inspect_session.py {{ SESSION }}

# Register sessions (or SplatKing zips, or image folders) as clips of a work folder
[group('capture')]
capture-ingest WORK *SOURCES:
    uv run capture/pipeline/ingest.py --work {{ WORK }} {{ SOURCES }}

# Extract the training frames of every clip
[group('capture')]
capture-frames WORK:
    {{ gentle }} uv run capture/pipeline/extract_frames.py --work {{ WORK }}

# Mask people, write the review sheets; then --drop NAME..., --strict, or --reviewed
[group('capture')]
capture-masks WORK *ARGS:
    {{ gentle }} uv run capture/pipeline/mask_people.py --work {{ WORK }} {{ ARGS }}

# Structure from motion (COLMAP) on the masked frames
[group('capture')]
capture-sfm WORK:
    {{ gentle }} uv run capture/pipeline/sfm.py --work {{ WORK }}

# Put the model in the renderer's frame: metres, +Y up, floor at 0 (first run: --init-frame)
[group('capture')]
capture-align WORK *ARGS:
    uv run capture/pipeline/align.py --work {{ WORK }} {{ ARGS }}

# Train a splat on this Mac with Brush (small scenes; the hall trains on FarmShare)
[group('capture')]
capture-train WORK *ARGS:
    {{ gentle }} capture/pipeline/train_brush.sh {{ WORK }} {{ ARGS }}

# Crop the trained splat to frame.json's box and remove stray splats
[group('capture')]
capture-cleanup WORK:
    uv run capture/pipeline/cleanup.py --work {{ WORK }}

# Convert the cleaned splat to a streamable .rad
[group('capture')]
capture-rad WORK:
    {{ gentle }} capture/pipeline/build_rad.sh {{ WORK }}

# Write a starter scene.json for the renderer into public/scenes/ID/
[group('capture')]
capture-scene WORK ID:
    uv run capture/pipeline/write_scene.py --work {{ WORK }} --id {{ ID }} --out public/scenes/{{ ID }}/

# Publish a scene: `local ID` for this machine, `r2 ID vN` to upload
[group('capture')]
capture-publish TARGET ID *VERSION:
    capture/pipeline/publish.sh {{ TARGET }} {{ ID }} {{ VERSION }}

# Capture pipeline tests (small fixtures; no camera, no cluster)
[group('capture')]
capture-test:
    {{ gentle }} uv run --with pytest pytest capture/pipeline/tests

# Copy a reviewed work folder to FarmShare (refuses until the mask review is confirmed)
[group('capture')]
farmshare-upload WORK PROJECT:
    capture/pipeline/farmshare/upload.sh {{ WORK }} {{ PROJECT }}

# Fetch a finished training job's splat from FarmShare
[group('capture')]
farmshare-download WORK PROJECT JOB:
    capture/pipeline/farmshare/download.sh {{ WORK }} {{ PROJECT }} {{ JOB }}
