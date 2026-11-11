# Commands

Everything can be run through [`just`](https://just.systems) (`brew install just`), a small
command runner: type `just` in the repository to list every shortcut. `just` is a convenience and
never a requirement. Each shortcut wraps one ordinary command, shown beside it below and readable
in the single [`justfile`](../justfile).

Needs Node 24 and pnpm 10 for the web code, and [uv](https://docs.astral.sh/uv/) for the Python
tools.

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
| **Menu collector** ([`tools/collector/README.md`](../tools/collector/README.md); runs three times a day as a GitHub Action) | | |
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
| **iOS capture app** ([`tools/capture/ios/README.md`](../tools/capture/ios/README.md)) | | |
| `just ios-test` | `swift test --package-path tools/capture/ios/CaptureCore` | Unit tests for the capture app's camera-free code |
| `just ios-build` | `xcodebuild -project tools/capture/ios/AFDCCapture.xcodeproj -scheme AFDCCapture -destination 'generic/platform=iOS' CODE_SIGNING_ALLOWED=NO build` | Compile the app for a device, unsigned |
| `just ios-open` | `open tools/capture/ios/AFDCCapture.xcodeproj` | Open the app in Xcode |

| **Capture pipeline** (one shortcut per stage, `capture-pull` to `capture-publish`; the full table with each raw command is in [`tools/capture/pipeline/README.md`](../tools/capture/pipeline/README.md)) | | |
| `just capture-masks W` | `uv run tools/capture/pipeline/mask_people.py --work W` | Mask people in the frames and write review sheets; nothing uploads until `--reviewed` |
| `just capture-test` | `uv run --with pytest pytest tools/capture/pipeline/tests` | Capture pipeline tests |
| `just farmshare-upload W PROJECT` | `tools/capture/pipeline/farmshare/upload.sh W PROJECT` | Copy a reviewed work folder to FarmShare |
 The data pipeline is described in [`tools/pipeline/README.md`](../tools/pipeline/README.md).

The data pipeline is described in [`tools/pipeline/README.md`](../tools/pipeline/README.md).

**Background priority.** On macOS the heavy shortcuts (builds, tests, and later splat training and
data rebuilds) run at background priority, so the machine stays usable while they work. Add
`fast=1` to run at normal priority: `just fast=1 check`. On other systems this does nothing.
