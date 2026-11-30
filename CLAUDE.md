# Notes for coding agents

A solo, graded course project (Stanford CS 448B, final due 2026-12-10, 8:00pm): one interactive
explainer article with D3 figures, written in MDX and built to a static site. This repository
is the template plus the article. `docs/AUTHORING.md` describes everything an author can do and
is the reference for how the pieces behave; read it before changing them.

## What matters

1. **Zane designs and writes the article.** Do not propose what data to show, which charts,
   encodings, or the story. Build and fix the medium. Anything you draw as an example is a
   labelled placeholder with made-up data, and lives in `content/example/`.
2. **Readable beats clever.** Zane and the course staff must be able to read, debug and grade
   every file. Prefer the obvious design and less machinery. Comments say why, in plain words.
3. **MDX is the authoring surface, and it should feel like a notebook.** A figure is a `<D3>`
   cell: a function `(d3, context) => node` written in the article. Shared values are
   `defineState` (a Zustand store). Before adding a component or a prop, check whether a plain
   cell, a `.tsx` file beside the article, or CSS already does the job.
4. **Editor support is part of the product.** Anything usable in MDX must complete and
   type-check in VS Code. If you add a component, register it in `mdx-components.tsx`; if you
   change how MDX is parsed, update `mdx/editor/` and the `mdx` block in `tsconfig.json` too.
   `just test` covers the language server and the syntax colouring; `just test-editor` runs
   the same checks inside a real VS Code (it opens a window). Colours come from the grammar in
   `tools/mdx-typescript-vscode/`; changing it means reinstalling the extension.
5. **Accessibility is part of the engine** (WCAG 2.2 AA). New engine UI must work from the
   keyboard, be named for screen readers, respect reduced motion, and pass `just e2e`.
   Never capture or alter the reader's scrolling.
6. **Data honesty.** Synthetic data is labelled synthetic. State exactly what was added,
   inferred or cleaned. Do not send Zane's personal details to outside services.

## Layout

- `content/article/`: the article. `content/example/`: the demo of every feature.
- `src/notebook/`: the cell, state, datasets, controls, `Scrolly`. `src/components/`: page
  furniture. `src/styles/`: all CSS; design tokens are in `theme.css`.
- `mdx/`: build-time MDX plugins. `mdx/editor/`: the MDX language server VS Code runs.
- `app/`: the Next.js shell (one route, fonts, the footer).
- `tools/pipeline/`: the data pipeline (Python, DuckDB): raw menus to unified tables to the
  files the article loads. `tools/pipeline/README.md` is its reference; `agents/data-pipeline.md`
  is the original design record. `tools/eda/`: analysis scripts over the built tables.
  `tools/collector/`: the menu collectors (laptop only).
- `tools/experiments/`: exploratory scripts agents ran on 2026-11-29, labelled as such. They
  and `docs/research/exploration/10-explainer-angles.md` are leads, not Zane's chosen angles
  or charts (rule 1 above still holds).
- `data/`: the pipeline's tracked inputs (`sources/`, `collected/`, `annotations/`); see
  `data/README.md`. `public/data/` and `src/data/data-types.ts` are written by the build.
- `public/data/all_dishes.csv`: every dish listing in one file; `docs/all-dishes-csv.md` is its
  reference. **A cell reading `__ZMD` means "no value is available for this row".** Never treat
  it as false, zero, null-meaning-no or an empty list, in the pipeline or in the article's code:
  leave such rows out of both the "yes" and the "no" count, and say so where it shows.
  `labeled_` columns hold only what a source published; `inferred_` columns are model judgements.
  `public/data/ingredients.csv` says what each ingredient name contains (same reference).
- `public/ingredients/`: the ingredient pictures the article's charts use. Most are AI-generated
  illustrations; `credits.json` beside them records each one's source and licence and feeds the
  site's Acknowledgements.

## Commands

`just` lists them. `just check` (lint, types incl. MDX, editor tests, build) and `just e2e`
(browser and accessibility tests) must pass before you call work done. Look at the page in a
browser as well; the checks do not judge layout.

- Heavy jobs go through `just`, which runs builds at background priority. The laptop is in use.
- After editing a plugin in `mdx/`, run `just clean` and restart the dev server: compiled
  articles are cached and the cache does not see plugin changes.
- Do not run `just install-mdx-editor` (it changes Zane's editor) or `just deploy` (it
  publishes) unless asked.
- After changing anything in `tools/pipeline/`, `tools/collector/` or `data/`: `just data-build`,
  `just data-check` and `just data-test` must pass (Python, run through `uv`). Never edit
  `data/sources/` or `public/data/` by hand; `just data-sync` and `just data-build` write them.
  `~/stanford-dining-data-exploration` is the collector's live archive: read it, never write it.
  Do not run `just collect` or `just collect-stanfood` (they call outside sites) unless asked.

## Next.js

This is Next.js 16 with Turbopack, as a static export (`output: 'export'`). It differs from
older versions you may remember. Its documentation ships in `node_modules/next/dist/docs/`;
read the relevant page before changing anything in `app/` or `next.config.mjs`. MDX plugins
must be named by package or file path in `next.config.mjs`, never passed as functions.
