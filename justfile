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

# Rewrite public/data/ and src/data-types.ts from build/ (stage 6 alone)
[group('data')]
data-export:
    {{ gentle }} uv run pipeline/export.py

# Fail if public/data/ or src/data-types.ts differ from what build/ produces
[group('data')]
data-check:
    {{ gentle }} uv run pipeline/build.py --check

# Stanfood against the official menus of the same services; writes build/checks/stanfood_agreement.md
[group('data')]
data-agreement:
    {{ gentle }} uv run pipeline/checks/stanfood_agreement.py

# Run one analysis script against the built tables, e.g. just eda 02_coverage.py
[group('data')]
eda SCRIPT *ARGS:
    {{ gentle }} uv run eda/{{ SCRIPT }} {{ ARGS }}

# ---------------------------------------------------------------------------------------------

# Review proposed labels for ingredient terms: one key to agree, or correct (saves as you go)
[group('labelling')]
label-ingredients *ARGS:
    uv run pipeline/annotate/label_app/server.py ingredients {{ ARGS }}

# Review proposed vegetarian / vegan labels for dishes
[group('labelling')]
label-dishes *ARGS:
    uv run pipeline/annotate/label_app/server.py dishes {{ ARGS }}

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
