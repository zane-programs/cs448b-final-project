# Shortcuts for working on the article. Run `just` to list them.
# Each recipe is one or two plain commands; nothing here is needed to use pnpm directly.

# Heavy jobs run at background priority on macOS, so the laptop stays usable meanwhile.
quiet := if os() == "macos" { "taskpolicy -b" } else { "" }
# The data build also holds DuckDB to two threads when this is set (tools/pipeline/common.py).
export GENTLE := "1"

default:
    @just --list --unsorted

# Install dependencies
install:
    pnpm install

# Start the dev server: http://localhost:3000 (the article) and /example/ (the demo)
dev:
    pnpm exec next dev

# Build the static site into out/
build:
    {{quiet}} pnpm exec next build

# Build, then serve out/ at http://localhost:4173 the way a static host would
preview: build
    python3 -m http.server 4173 --directory out

# Everything that must pass before a deploy: lint, types, editor tests, build
check: lint types test build

# Lint and check formatting (Biome)
lint:
    pnpm exec biome check .

# Fix formatting and the lint problems that have a safe fix
format:
    pnpm exec biome check --write .

# Type-check the TypeScript files, then the MDX articles
types:
    pnpm exec next typegen
    pnpm exec tsc --noEmit
    node mdx/editor/check.mjs

# Test the MDX editor support: completion, type errors and syntax colouring in .mdx
test:
    node --test tests/*.test.mjs

# Test MDX support inside a real VS Code. Opens a separate window with an empty profile.
test-editor:
    node tools/test-mdx-editor.mjs

# Browser tests against the built site: every cell draws, no accessibility violations
e2e: build
    pnpm exec playwright test

# Delete build output and caches. Do this after editing a plugin in mdx/.
clean:
    rm -rf .next out

# Build and publish to Cloudflare (https://dining.shagworm.com)
deploy: build
    pnpm exec wrangler deploy

# Shrink a recording into public/video/demo.mp4 (and a poster) for the masthead's demo button
video file:
    mkdir -p public/video
    {{quiet}} ffmpeg -y -i "{{file}}" -c:v libx264 -preset medium -crf 28 -vf "scale='min(1920,iw)':-2" -pix_fmt yuv420p -c:a aac -b:a 96k -movflags +faststart public/video/demo.mp4
    ffmpeg -y -loglevel error -ss 3 -i public/video/demo.mp4 -frames:v 1 public/video/demo.jpg
    @ls -lh public/video/demo.mp4
    @test $(wc -c < public/video/demo.mp4) -le 26214400 || { echo "demo.mp4 is over Cloudflare's 25 MiB limit: raise -crf (e.g. 32) in the Justfile and run again"; exit 1; }

# Install this repo's VS Code extension for MDX. Changes your editor; run it yourself, once.
install-mdx-editor:
    node tools/install-mdx-editor.mjs

# ---------------------------------------------------------------------------------------------
# The data pipeline (Python, run with uv). What each step does: tools/pipeline/README.md.

# Copy the raw files the pipeline reads from the collector's folder into data/sources/
[group('data')]
data-sync *ARGS:
    uv run tools/pipeline/sync_sources.py {{ARGS}}

# Build the unified dining tables into data/build/, and the article's files into public/data/ (incl. all_dishes.csv)
[group('data')]
data-build *ARGS:
    {{quiet}} uv run tools/pipeline/build.py {{ARGS}}

# Pipeline and collector tests, on small made-up fixtures (no raw data, no network)
[group('data')]
data-test:
    {{quiet}} uv run pytest tools/pipeline/tests tools/pipeline/annotate
    {{quiet}} uv run --with requests --with beautifulsoup4 python -m pytest tools/collector/tests

# Fail if public/data/ (incl. all_dishes.csv) or src/data/data-types.ts differ from what data/build/ produces
[group('data')]
data-check:
    {{quiet}} uv run tools/pipeline/build.py --check

# Rewrite public/data/ and src/data/data-types.ts from data/build/ (stage 6 alone)
[group('data')]
data-export:
    {{quiet}} uv run tools/pipeline/export.py

# Run one analysis script against the built tables, e.g. just eda 02_coverage.py
[group('data')]
eda SCRIPT *ARGS:
    {{quiet}} uv run tools/eda/{{SCRIPT}} {{ARGS}}

# Run one agent-driven experiment (tools/experiments/README.md), e.g. just experiment cycle/lag_profile.py
[group('data')]
experiment SCRIPT *ARGS:
    {{quiet}} uv run tools/experiments/{{SCRIPT}} {{ARGS}}

# What is in public/data/all_dishes.csv: missing values by source, labels against inferred values
[group('data')]
data-dishes-report:
    {{quiet}} uv run tools/pipeline/checks/all_dishes_report.py

# Stanfood against the official menus of the same services; writes data/build/checks/stanfood_agreement.md
[group('data')]
data-agreement:
    {{quiet}} uv run tools/pipeline/checks/stanfood_agreement.py

# Compare the tables with the old pipeline's (needs its tables; see tools/pipeline/README.md)
[group('data')]
data-compare:
    {{quiet}} uv run tools/pipeline/checks/compare_to_old.py

# ---------------------------------------------------------------------------------------------
# Collecting menus (tools/collector/README.md). Both use the network.

# Sweep the official menu site into the laptop archive, as the hourly launchd job does
[group('collector')]
collect *ARGS:
    uv run tools/collector/collect.py {{ARGS}}

# Fetch Stanfood days into data/collected/stanfood/, e.g. just collect-stanfood --from 2026-11-12
[group('collector')]
collect-stanfood *ARGS:
    uv run tools/collector/collect_stanfood.py --out data/collected/stanfood {{ARGS}}

# ---------------------------------------------------------------------------------------------
# Diet labels: the annotation steps, in the order of tools/pipeline/README.md "Diet labels".

# Diet label checks into data/build/checks/diet.md (--draw-gold appends the remaining dish strata)
[group('diet labels')]
diet-checks *ARGS:
    {{quiet}} uv run tools/pipeline/checks/diet_checks.py {{ARGS}}

# Turn a diet worklist into batch files for a model pass: just diet-batches ingredient  (--repeat: the 10% second run)
# PASS is ingredient, dish_review, term_facts or dish_facts
[group('diet labels')]
diet-batches PASS *FLAGS:
    uv run tools/pipeline/annotate/make_batches.py {{PASS}} {{FLAGS}}

# Check a run's model output and append it to the diet table: just diet-ingest ingredient v1 1
[group('diet labels')]
diet-ingest PASS VERSION RUN:
    uv run tools/pipeline/annotate/ingest_model_output.py {{PASS}} {{VERSION}} {{RUN}}

# Apply a reviewer model's corrections: just diet-review term_facts v1 term_facts.v1.sonnet_1.jsonl claude-sonnet-5-5
[group('diet labels')]
diet-review PASS VERSION FILE MODEL:
    uv run tools/pipeline/annotate/apply_review.py {{PASS}} {{VERSION}} {{FILE}} --model {{MODEL}}

# Download the pinned Open Food Facts taxonomies and rewrite the seed table (uses the network; done once)
[group('diet labels')]
data-seed-off COMMIT:
    uv run tools/pipeline/annotate/seed_off.py {{COMMIT}}

# Review proposed labels for ingredient terms in the browser: one key to agree, or correct
[group('diet labels')]
label-ingredients *ARGS:
    uv run tools/pipeline/annotate/label_app/server.py ingredients {{ARGS}}

# Review proposed vegetarian / vegan labels for dishes
[group('diet labels')]
label-dishes *ARGS:
    uv run tools/pipeline/annotate/label_app/server.py dishes {{ARGS}}

# Rule on conflicts between published, ingredient-derived and reviewed labels
[group('diet labels')]
label-conflicts *ARGS:
    uv run tools/pipeline/annotate/label_app/server.py conflicts {{ARGS}}

# Try the review page on made-up items: just label-demo dishes  (or ingredients, conflicts)
[group('diet labels')]
label-demo TASK="ingredients":
    uv run tools/pipeline/annotate/label_app/server.py {{TASK}} \
      --in tools/pipeline/annotate/label_app/fixtures/{{TASK}}_sample.{{ if TASK == "conflicts" { "csv" } else { "jsonl" } }} \
      --proposed tools/pipeline/annotate/label_app/fixtures/{{TASK}}_proposed.csv \
      --earlier tools/pipeline/annotate/label_app/fixtures/{{TASK}}_earlier.csv \
      --out data/build/label-demo/{{TASK}}.csv
