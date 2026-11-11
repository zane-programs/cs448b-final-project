# Notes for coding agents

A graded, solo course project (Stanford CS 448B, final due 2026-12-10): an interactive
visualization of Stanford dining-hall menu data, shown inside a walkable Gaussian-splat scan of a
dining hall. Three parts: the web app (`src/`: TypeScript, D3, three.js, Spark, Vite), the data
pipeline (`tools/pipeline/`: Python, DuckDB), and the capture tooling (`tools/capture/`: an iOS app and
processing scripts).

## The points that matter most

1. **Zane designs the visualization.** Do not propose which data to show, charts, encodings or a
   story. Build the medium. Anything drawn as an example is a labelled placeholder (`Demo…`).
2. **Readable beats clever.** Zane and the course staff must be able to read, debug and grade
   every file. Prefer the obvious design and less architecture; depth is welcome where it is
   local and visible (a shader, an interpolator). Comments say why, in plain language.
3. **The web app is classes composed of classes, with idiomatic D3 inside.** A `Page` or a
   `Scene` holds state as plain fields and has one `draw()` that turns state into rows; an
   `Element2D` or `Element3D` owns one node and its `render(data)` is a D3 join; data goes down,
   events come up through `.on()`. One class per file, types beside the class, pure calculations
   as functions. `docs/architecture.md` is the guide.
4. **Data honesty.** Everything added, inferred or labelled is tracked and stated exactly.
   `~/stanford-dining-data-exploration` is read-only and its scripts are never run. Stanfood photo
   URLs never leave the build tables. Do not send Zane's personal details to outside services.
5. **Tests that mean something.** Nothing timing- or load-dependent, nothing that restates the
   code. Unit tests are in `tests/` (same folders as `src/`); browser tests are in `e2e/`.
6. **Git stays local.** Commit and merge locally; do not push or open pull requests unless Zane
   asks in that conversation.
7. **The laptop is in use.** Heavy jobs go through `just`, which runs them at background priority
   on macOS.

## Commands

`just` lists everything; the README has the table with the raw command beside each shortcut.

- `just check`: lint, types, unit tests, production build. `just e2e`: browser tests.
- `just dev`, then `/?scene=test`, `/?scene=test&debug`, `/?page=article`.
- `just data-test`, `just data-check`; `just capture-test`; `just ios-test`.

## Where to read

- `docs/` is for people: `docs/architecture.md` (how the web app is put together) and
  `docs/research/` (the reports the project started from).
- **`agents/` is for you**: the build specs for each area and the decisions behind them. Read
  `agents/README.md`, then the file for the area you are about to change.
- Area READMEs: `tools/pipeline/README.md`, `tools/collector/README.md`, `tools/capture/ios/README.md`,
  `tools/capture/pipeline/README.md`.
