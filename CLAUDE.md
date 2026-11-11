# Notes for coding agents

A graded, solo course project (Stanford CS 448B, final due 2026-12-10): an interactive
visualization of Stanford dining-hall menu data, shown inside a walkable Gaussian-splat scan of a
dining hall. The repository has four parts:

- `lib/`: **d3-scene**, a library that extends D3 to a walkable 3D scene (TypeScript, D3,
  three.js, Spark). It knows nothing about dining halls and never imports from `src/`.
- `src/`: the project, written with the library: the Arrillaga scene and the data loader.
- `tools/`: the data pipeline (`pipeline/`: Python, DuckDB), the menu collector, the capture
  tooling (`capture/`: an iOS app and processing scripts), analysis scripts, a VS Code extension.
- `data/`: annotations (in git), and the built tables and collected menus (not in git).

## The points that matter most

1. **Zane designs the visualization.** Do not propose which data to show, charts, encodings or a
   story. Build the medium. Anything drawn as an example is a labelled placeholder (`Demo…`,
   `demo…`, in `lib/examples/`).
2. **Readable beats clever.** Zane and the course staff must be able to read, debug and grade
   every file. Prefer the obvious design and less architecture; depth is welcome where it is
   local and visible (a shader, an interpolator). Comments say why, in plain language.
3. **The library is D3, extended; reach for a D3 idiom before inventing a method.** A scene is
   one `Scene` subclass: state as plain fields, one `draw()` that turns state into rows and joins
   them. Everything drawn on is a d3 selection (`this.world`, `this.overlay`, `this.camera`).
   Reusable pieces are `selection.call()` components with chained setters and `.on()`, like
   `d3.axisLeft`. Behaviours look like `d3.zoom()`. Add general extension points (a tag, an
   attribute, an event), not feature machinery. `docs/architecture.md` is the guide;
   `lib/README.md` the reference; `lib/index.ts` the whole public surface.
4. **One scene is the whole experience.** It fills the window and the page never scrolls. There
   is no page or article layer, and input always goes to the walk (`agents/d3-scene.md` §7, §8).
5. **Accessibility is part of the library** (WCAG 2.2 AA, `docs/accessibility.md`). New library
   UI must be operable by keyboard, named for screen readers, and pass `e2e/accessibility.spec.ts`.
   Examples name their marks (`aria-label`) and listen for `"pointerenter focus"`.
6. **Data honesty.** Everything added, inferred or labelled is tracked and stated exactly.
   `~/stanford-dining-data-exploration` is read-only and its scripts are never run. Stanfood photo
   URLs never leave the build tables. Do not send Zane's personal details to outside services.
7. **Tests that mean something.** Nothing timing- or load-dependent, nothing that restates the
   code. Unit tests are in `tests/` (`tests/lib/` mirrors `lib/`, `tests/src/` mirrors `src/`);
   browser tests are in `e2e/`.
8. **Git stays local.** Commit and merge locally; do not push or open pull requests unless Zane
   asks in that conversation.
9. **The laptop is in use.** Heavy jobs go through `just`, which runs them at background priority
   on macOS.

## Commands

`just` lists everything; `docs/commands.md` has the table with the raw command beside each
shortcut.

- `just check`: lint, types, unit tests, production build. `just e2e`: browser tests.
- `just dev`, then `/?scene=test`, `/?scene=test&debug`, `/?scene=dev`.
- `just data-test`, `just data-check`; `just capture-test`; `just collect-test`; `just ios-test`.
- `just vscode-build`: package the VS Code extension. Do not run `just vscode-install` yourself:
  it changes Zane's editor.

## Where to read

- `docs/` is for people: `docs/architecture.md` (how the web code is put together),
  `docs/accessibility.md`, `docs/commands.md`, and `docs/research/` (the reports the project
  started from). `README.md` is for people too.
- **`agents/` is for you**: the build specs for each area and the decisions behind them. Read
  `agents/README.md`, then the file for the area you are about to change.
- Area READMEs: `lib/README.md`, `tools/pipeline/README.md`, `tools/collector/README.md`,
  `tools/capture/ios/README.md`, `tools/capture/pipeline/README.md`, `tools/vscode-d3-scene/README.md`.
