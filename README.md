# Stanford dining halls, walked through

An interactive data visualization of Stanford dining hall menus, set inside a navigable 3D scan
(a Gaussian splat) of Arrillaga Family Dining Commons. Data-driven 3D marks and ordinary 2D charts
are both written as D3, and they stay in step as you walk around. Final project for Stanford
CS 448B (Data Visualization), Fall 2026.

## Run it

Needs Node 24 and pnpm 10 for the web app, and [uv](https://docs.astral.sh/uv/) for the Python
tools. Everything can be run through [`just`](https://just.systems) (`brew install just`), a small
command runner: type `just` in the repository to list every shortcut. `just` is a convenience and
never a requirement. Each shortcut wraps one ordinary command, shown beside it below and readable
in the single [`justfile`](justfile).

```sh
just install    # pnpm install --frozen-lockfile
just dev        # pnpm dev        local dev server
just check      # pnpm check      lint, type-check, unit tests, production build
```

### Commands

| Shortcut | What it runs | What it does |
|---|---|---|
| **Web app** | | |
| `just install` | `pnpm install --frozen-lockfile` | Install dependencies |
| `just dev` | `pnpm dev` | Run the site locally with live reload |
| `just check` | `pnpm check` | Lint, type-check, unit tests, production build |
| `just test` | `pnpm test` | Unit tests only |
| `just e2e` | `pnpm e2e` | Browser tests on the real GPU (headless Chromium; first run `pnpm exec playwright install chromium`) |
| `just build` | `pnpm build` | Production build into `dist/` |
| `just preview` | `pnpm preview` | Serve the production build locally |
| `just format` | `pnpm format` | Auto-format and apply safe lint fixes |
| **Editor** | | |
| `just vscode-build` | `cd tools/vscode-d3-scene && pnpm install --frozen-lockfile && pnpm run package` | Package the VS Code extension for `d3` fences as a `.vsix` |
| `just vscode-install` | the same, then `code --install-extension vscode-d3-scene.vsix` | Build the extension and install it into your VS Code |
| **Scenes** | | |
| `just validate-scene PATH` | `pnpm validate-scene PATH` | Check a `scene.json` against the schema |
| `just assets-pull` | `pnpm assets:pull` | Download the development scan files |
| `just make-test-scene` | `node tools/scripts/make-test-scene.mjs` | Regenerate the small synthetic scene the tests use |
| `just build-rad INPUT` | `tools/scripts/build-rad.sh INPUT` | Convert a trained splat into a streamable `.rad` |
| **Data** | | |
| `just data-build` | `uv run tools/pipeline/build.py` | Rebuild the unified dining tables into `data/build/` (reads the raw data, never writes it) |
| `just data-test` | `uv run pytest tools/pipeline/tests` | Pipeline tests on small committed fixtures |
| `just data-compare` | `uv run tools/pipeline/checks/compare_to_old.py` | Regression report against the old pipeline's table |
| `just data-export` | `uv run tools/pipeline/export.py` | Rewrite `public/data/` and `src/data/data-types.ts` from `data/build/` |
| `just data-check` | `uv run tools/pipeline/build.py --check` | Fail if the committed data files differ from what `data/build/` produces |
| `just data-agreement` | `uv run tools/pipeline/checks/stanfood_agreement.py` | Report: Stanfood against the official menus of the same services |
| `just diet-checks` | `uv run tools/pipeline/checks/diet_checks.py` | Report: the diet labels against the reference labels, into `data/build/checks/diet.md` |
| `just eda SCRIPT` | `uv run tools/eda/SCRIPT` | Run one exploratory analysis script against the built tables |
| **Menu collector** ([`tools/collector/README.md`](tools/collector/README.md); runs three times a day as a GitHub Action) | | |
| `just collect-official --out DIR` | `uv run tools/collector/collect_official.py --out DIR` | Collect the official menus once, by hand |
| `just collect-stanfood --out DIR` | `uv run tools/collector/collect_stanfood.py --out DIR` | Fetch Stanfood for today (or `--from DATE`) |
| `just collect-pull` | `tools/collector/pull_collected.sh` | Copy what the Action collected into `data/collected/` for the pipeline |
| `just collect-test` | `uv run --with requests --with beautifulsoup4 python -m pytest tools/collector/tests` | Collector tests on saved pages |
| **Labelling** | | |
| `just label-ingredients` | `uv run tools/pipeline/annotate/label_app/server.py ingredients` | Review proposed labels for ingredient terms: agree or correct |
| `just label-dishes` | `uv run tools/pipeline/annotate/label_app/server.py dishes` | Review proposed vegetarian / vegan labels for dishes |
| `just diet-batches PASS` | `uv run tools/pipeline/annotate/make_batches.py PASS` | Turn a diet worklist into batch files for a model pass |
| `just diet-ingest PASS VERSION RUN` | `uv run tools/pipeline/annotate/ingest_model_output.py PASS VERSION RUN` | Check a run's model output and add it to the diet table |
| `just label-conflicts` | `uv run tools/pipeline/annotate/label_app/server.py conflicts` | Rule on label conflicts |
| `just label-demo TASK` | the same, on made-up sample items | Try the review page |
| **iOS capture app** ([`tools/capture/ios/README.md`](tools/capture/ios/README.md)) | | |
| `just ios-test` | `swift test --package-path tools/capture/ios/CaptureCore` | Unit tests for the capture app's camera-free code |
| `just ios-build` | `xcodebuild -project tools/capture/ios/AFDCCapture.xcodeproj -scheme AFDCCapture -destination 'generic/platform=iOS' CODE_SIGNING_ALLOWED=NO build` | Compile the app for a device, unsigned |
| `just ios-open` | `open tools/capture/ios/AFDCCapture.xcodeproj` | Open the app in Xcode |

| **Capture pipeline** (one shortcut per stage, `capture-pull` to `capture-publish`; the full table with each raw command is in [`tools/capture/pipeline/README.md`](tools/capture/pipeline/README.md)) | | |
| `just capture-masks W` | `uv run tools/capture/pipeline/mask_people.py --work W` | Mask people in the frames and write review sheets; nothing uploads until `--reviewed` |
| `just capture-test` | `uv run --with pytest pytest tools/capture/pipeline/tests` | Capture pipeline tests |
| `just farmshare-upload W PROJECT` | `tools/capture/pipeline/farmshare/upload.sh W PROJECT` | Copy a reviewed work folder to FarmShare |
 The data pipeline is described in [`tools/pipeline/README.md`](tools/pipeline/README.md).

**Background priority.** On macOS the heavy shortcuts (builds, tests, and later splat training and
data rebuilds) run at background priority, so the machine stays usable while they work. Add
`fast=1` to run at normal priority: `just fast=1 check`. On other systems this does nothing.

### The debug view

Add `debug` to the address, for example `http://localhost:5173/?scene=test&debug`. It draws each
anchor's axes, surface outline and id, the cutouts, the walkable area and obstacles, and the
collision proxy, each switchable in a panel, with the current pose and frame time. A click on a
surface (not a drag) copies that point as `position` and `quaternion`, ready to paste into an anchor
in `scene.json`; a second click also shows the distance from the first, in metres.

## Read it

Start with [`docs/architecture.md`](docs/architecture.md). In short: `src/main.ts` is the entry
point and constructs one page from `src/pages/`; a page or a scene (`src/scenes/`) holds state and
composes elements (`src/elements/`), each of which is one D3 join; the frame loop is
`SceneView.frame()` in `src/engine/SceneView.ts`; and D3 chains turn into three.js objects in
`src/scenegraph/SceneNode.ts`. Files named `Demo…` are placeholders that show the pattern.

## Repository map

| Path | What |
|---|---|
| `src/` | The web app (TypeScript, D3, three.js, Spark): `pages/`, `scenes/`, `elements/`, `engine/`, `scenegraph/`, `styles/` |
| `tests/`, `e2e/` | Unit tests (same folders as `src/`) and browser tests |
| `public/scenes/` | Scene manifests (`scene.json`); the large scan files are hosted outside git |
| `public/data/` | Data tables for the browser, written by the pipeline |
| `tools/pipeline/` | The data pipeline: raw menu sources → unified tables → `public/data/` |
| `tools/collector/` | The menu collector that runs as a GitHub Action, and the script that pulls what it collected |
| `tools/capture/` | The capture app and the processing pipeline that turns a scan into a scene |
| `tools/eda/` | Exploratory analysis scripts |
| `tools/scripts/` | Small command-line tools (`validate-scene`, `build-rad.sh`, `assets:pull`) |
| `tools/vscode-d3-scene/` | The VS Code extension for `d3` fences in Markdown explainers |
| `docs/` | For people: how the web app is put together, and the research reports |
| `agents/` | For coding agents: the build specs for the web app, the data pipeline and the capture tooling |
| `CLAUDE.md` (`AGENTS.md`) | The short brief coding agents read first |
| `justfile` | The one list of command shortcuts (see "Commands" above) |

## What's next (Zane's to-do, written 2026-11-10)

The foundation is in place: the web app, the data pipeline and diet labels, the capture tooling
and the menu collector. What remains is yours, most important first.

- [ ] **Design the visualization.** The single most important part, and nobody else's: what to
  show, the argument, and why. The engine draws whatever you design; on the data side a view needs
  one table file in `tools/pipeline/tables/` (`tools/pipeline/README.md`). To see the engine working today,
  see "Try it" below.
- [ ] **Phone evening** (planned for 11–12 November, to be picked up in a new session): sign the
  capture app (`just ios-open`: set your team and replace the placeholder bundle identifier), then
  run the 12-step on-device checklist in [`tools/capture/ios/README.md`](tools/capture/ios/README.md) and
  write down what you see at each step.
- [ ] **Test scan of your own room**, right after the checklist, to prove the scanning
  infrastructure end to end before the hall: three short captures, then the pipeline, then the room
  opens in the renderer. Needs no visualization design. Steps and pass criteria:
  `agents/capture-tooling.md` §5.1; the numbered run is in `tools/capture/pipeline/README.md`.
- [ ] **FarmShare first login**, needed before the hall scan can be trained: put your SUNet ID in
  `tools/capture/pipeline/farmshare/env.sh`, run `first_login_check.sh` there and paste its output into
  `FACTS.md`, then run `setup_env.sh` (`tools/capture/pipeline/README.md`, "FarmShare").
- [ ] **Cloudflare R2**, needed before the hall scene can be published: create an R2 bucket and an
  S3 API token, and an `rclone` remote named `r2` with those keys (`tools/capture/pipeline/publish.sh`).
- [ ] **Filming permission.** Stanford policy requires advance written permission to film in a
  dining hall; ask R&DE before the hall capture (`docs/research/02-3d-capture.md` §4).
- [ ] **Rule on the diet label conflicts**, as soon as you can: `just label-conflicts` walks the
  211 dishes where published tags, ingredient lists, allergen codes and the model's review
  disagree. Your rulings override everything else.

### Try it

```sh
just dev
```

then open the address it prints with one of:

- `?scene=test`: a small synthetic room with placeholder bars on a counter and the same rows as a
  2D chart. Walk with W A S D or the arrow keys, drag to look, hover or click a bar: the 3D bar and
  the 2D bar highlight together. "New numbers" draws another set, so bars enter, leave and resize.
- `?scene=test&debug`: the same with the debug view (anchors, floor plan, collision proxy); click a
  surface to copy an anchor position, click twice to measure a distance.
- `?scene=dev`, after `just assets-pull` (a 4 MB download): the same demo standing in a real
  Gaussian splat, the Spark project's public fireplace sample.
- `?page=article`: a lorem-ipsum article with a chart in the text and the test room held in view
  while three steps of text scroll past it; each step moves the camera and changes the numbers,
  and hovering a bar in the article highlights it in the room.

All of it is placeholder content that shows the medium working, not a design.

## Before submission (Zane's to-do)

- [ ] **Go back through the reference labels yourself.** The check set for the diet labels
  (150 ingredient terms, 60 dishes) is currently Claude Sonnet's labels, accepted provisionally
  and wholesale on 2026-11-10. Run `just label-ingredients` and `just label-dishes`: each item shows
  Sonnet's label; `A` agrees, or set the right label and add a reason. It resumes where you stop.
  Start with the 11 terms where your own hand label and Sonnet's differ
  (`data/annotations/diet/gold/ingredient_gold.v1.disagreements.csv`). Until this is done, any accuracy
  figure in the write-up must be described as agreement with Sonnet's labels, apart from the 52
  terms you labelled by hand. Details: `data/annotations/diet/gold/README.md`.
- [ ] Complete the "Credits and AI use" section below.

## Credits and AI use

Placeholder; to be completed before submission.

- **Data.** Menu data comes from Stanford R&DE Dining's published menus and from community
  archives of them, including Stanfood (https://stanfood.live) by Alexander Yue, used with
  permission. The full source list and per-source credit lines are generated into
  `public/data/catalog.json`.
- **Libraries.** D3, three.js, Spark (Gaussian splat renderer by World Labs).
- **AI use.** AI coding assistants (Claude) were used in researching, specifying and writing this
  project. A fuller statement of what was AI-assisted will go here.
