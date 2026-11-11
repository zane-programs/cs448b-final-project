# Stanford dining halls, walked through

An interactive data visualization of Stanford dining hall menus, set inside a walkable 3D scan of
Arrillaga Family Dining Commons. You walk around the hall, and the data is drawn in the room and
over it. Final project for Stanford CS 448B (Data Visualization), Fall 2026, by Zane St. John.

> **Status, November 2026.** The medium is built: a library that lets D3 draw in a 3D scan, the
> data pipeline, and the tools to scan the hall. The visualization itself is not designed yet, and
> the hall has not been scanned. What you can run today is a placeholder scene with made-up
> numbers. This README is a skeleton and will change a good deal before submission.

## See it

```sh
just install    # once: pnpm install --frozen-lockfile
just dev        # pnpm dev, then open the address it prints
```

- `/?scene=test`: the placeholder scene in a small synthetic room. Walk with the arrow keys or the
  mouse wheel and drag to look around. Bars on a counter, a chart, a list and a short explainer
  all show the same made-up rows: hover or click one and it lights up everywhere.
- `/?scene=test&debug`: the same with the debug view.
- `/?scene=dev`, after `just assets-pull` (a 4 MB download): the same scene standing in a real
  Gaussian splat, the Spark project's public fireplace sample.

Every command, with the plain command it wraps: [`docs/commands.md`](docs/commands.md).

## How the repository is organised

| Folder | What is in it |
|---|---|
| [`lib/`](lib/README.md) | **d3-scene**, the library: D3 extended to a walkable 3D scene. It knows nothing about dining halls. |
| `src/` | **The project**: the Arrillaga scene, loading the data tables, the project's styles. The visualization will be written here. |
| `tools/` | Everything that is not the web page: the data pipeline, the menu collector, the scanning app and its processing pipeline, analysis scripts, and a small VS Code extension. |
| `data/` | Hand-made and reviewed labels (`annotations/`), and, on a working machine, the built tables and collected menus (not in git). |
| `public/` | What the page loads: scene files and the data tables the pipeline wrote. |
| `tests/`, `e2e/` | Unit tests (the same folders as `lib/` and `src/`) and browser tests. |
| `docs/` | Documentation for people. Start with [`docs/architecture.md`](docs/architecture.md). |
| `agents/` | Build specifications written for the AI coding assistants used on this project. |

## The library: d3-scene

The course teaches D3: selections, data joins, scales, transitions. The library lets all of that
draw in three dimensions. A 3D bar is a `<box>` joined to a row of data, exactly as an SVG bar is a
`<rect>`:

```ts
this.world.select("#warmer-1").selectAll("box")
    .data(rows, (d) => d.id)
    .join("box")
    .attr("fill", (d) => colour(d.kind))
  .transition().duration(600)
    .attr("height", (d) => metres(d.value));
```

Charts over the view are ordinary SVG; text can be written in Markdown with D3 blocks inside it;
the camera is moved with a D3 transition. [`docs/architecture.md`](docs/architecture.md) is the
guide and [`lib/README.md`](lib/README.md) the reference.

## The data

_To be written with the visualization._ Menus come from Stanford R&DE Dining's published pages
and from community archives of them. The pipeline in `tools/pipeline/` turns them into the tables
in `public/data/`, and records exactly what was added, inferred or labelled along the way
([`tools/pipeline/README.md`](tools/pipeline/README.md)).

## The scan

_To be written after the hall is scanned._ The room is a Gaussian splat made from phone video. The
capture app and the processing pipeline are in `tools/capture/`.

## Accessibility

The library aims at WCAG 2.2 AA: 3D marks can be reached by keyboard and named by a screen
reader, and every scene opens with a choice of less motion, more contrast and on-screen move
buttons. What it does, what is left to the author, and a checklist:
[`docs/accessibility.md`](docs/accessibility.md).

## What's next (Zane's to-do, written 2026-11-10)

The foundation is in place: the library, the data pipeline and diet labels, the capture tooling
and the menu collector. What remains is yours, most important first.

- [ ] **Design the visualization.** The single most important part, and nobody else's: what to
  show, the argument, and why. The library draws whatever you design, in `src/scenes/Arrillaga.ts`;
  on the data side a view needs one table file in `tools/pipeline/tables/`
  (`tools/pipeline/README.md`). To see the library working today, see "See it" above.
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
- [ ] **Try the VS Code extension** for Markdown explainers: `just vscode-install`, then open
  `lib/examples/demo-explainer.md` and type inside the `d3` fence. Its logic is tested, but it has
  not yet been tried in a real VS Code window (`tools/vscode-d3-scene/README.md`).
- [ ] **Rule on the diet label conflicts**, as soon as you can: `just label-conflicts` walks the
  211 dishes where published tags, ingredient lists, allergen codes and the model's review
  disagree. Your rulings override everything else.

## Before submission (Zane's to-do)

- [ ] **Go back through the reference labels yourself.** The check set for the diet labels
  (150 ingredient terms, 60 dishes) is currently Claude Sonnet's labels, accepted provisionally
  and wholesale on 2026-11-10. Run `just label-ingredients` and `just label-dishes`: each item shows
  Sonnet's label; `A` agrees, or set the right label and add a reason. It resumes where you stop.
  Start with the 11 terms where your own hand label and Sonnet's differ
  (`data/annotations/diet/gold/ingredient_gold.v1.disagreements.csv`). Until this is done, any accuracy
  figure in the write-up must be described as agreement with Sonnet's labels, apart from the 52
  terms you labelled by hand. Details: `data/annotations/diet/gold/README.md`.
- [ ] **Go through the accessibility checklist** in
  [`docs/accessibility.md`](docs/accessibility.md) on the finished visualization: the automated
  checks cover only part of it.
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
