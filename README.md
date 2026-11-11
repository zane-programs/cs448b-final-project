# Stanford dining halls, walked through

An interactive data visualization of Stanford dining hall menus, set inside a navigable 3D scan
(a Gaussian splat) of Arrillaga Family Dining Commons. Data-driven 3D marks and ordinary 2D charts
are both written as D3, and they stay in step as you walk around. Final project for Stanford
CS 448B (Data Visualization), Fall 2026.

## Run it

Needs Node 24 and pnpm 10.

```sh
pnpm install
pnpm dev        # local dev server
pnpm check      # lint, type-check, unit tests, production build
```

## Read it

Start with [`docs/architecture.md`](docs/architecture.md), §1 "How to read this codebase". In short:
`src/main.ts` is the entry point, the frame loop is one function in `src/app.ts`, D3 chains turn into
three.js objects in `src/scene-dom.ts`, and the visualization itself lives in `src/exhibits/`.

## Repository map

| Path | What |
|---|---|
| `src/` | The web app (TypeScript, D3, three.js, Spark) |
| `public/scenes/` | Scene manifests (`scene.json`); the large scan files are hosted outside git |
| `public/data/` | Data tables for the browser, written by the pipeline |
| `pipeline/` | The data pipeline: raw menu sources → unified tables → `public/data/` |
| `capture/` | The capture app and the processing pipeline that turns a scan into a scene |
| `eda/` | Exploratory analysis scripts |
| `scripts/` | Small command-line tools (`validate-scene`, `build-rad.sh`, `assets:pull`) |
| `docs/` | Specs and research: architecture, data pipeline, capture tooling |

## Credits and AI use

Placeholder; to be completed before submission.

- **Data.** Menu data comes from Stanford R&DE Dining's published menus and from community
  archives of them, including Stanfood (https://stanfood.live) by Alexander Yue, used with
  permission. The full source list and per-source credit lines are generated into
  `public/data/catalog.json`.
- **Libraries.** D3, three.js, Spark (Gaussian splat renderer by World Labs).
- **AI use.** AI coding assistants (Claude) were used in researching, specifying and writing this
  project. A fuller statement of what was AI-assisted will go here.
