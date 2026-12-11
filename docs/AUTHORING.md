# Authoring guide

How to write the article: prose, figures, interaction, data. The article is one MDX file,
`content/article/index.mdx`. A second article, `content/example/index.mdx`, uses every feature
described here once; open it beside this guide.

- [Start](#start)
- [Editor setup (VS Code)](#editor-setup-vs-code)
- [The article file](#the-article-file)
- [Prose](#prose)
- [Cells: D3 in the article](#cells-d3-in-the-article)
- [Shared state](#shared-state)
- [Data](#data)
- [React components](#react-components)
- [Scroll-driven steps](#scroll-driven-steps)
- [Styling](#styling)
- [Accessibility](#accessibility)
- [Checks and publishing](#checks-and-publishing)
- [Things that will trip you up](#things-that-will-trip-you-up)

## Start

```bash
just install     # once
just dev         # http://localhost:3000 is the article, /example/ is the demo
```

Saving prose or a cell in MDX updates the open page with Fast Refresh. Cells redraw, and
top-level declarations in the edited module run again, including `defineState` initializers.
Editing the frontmatter updates the masthead and browser tab title on save as well.

`just` lists every command; each one is a line or two in the `justfile`, so you can also run the underlying `pnpm` commands directly.

Where things are:

| Path | What it is |
| :--- | :--- |
| `content/article/` | **Your article**: `index.mdx` and everything it imports (data, images, components, CSS). |
| `content/example/` | The demo article. A reference; delete it when you no longer want it. |
| `src/notebook/` | The cell (`D3.tsx`), shared state, datasets, controls, `Scrolly`. |
| `src/components/` | Page furniture: masthead, figure, notes, code blocks, acknowledgements. |
| `src/styles/` | All CSS. `theme.css` holds the colours, fonts and measures. |
| `mdx/` | Build-time plugins that add features to MDX, and `mdx/editor/`, the editor support. |
| `mdx-components.tsx` | The list of components usable in MDX without importing them. |
| `site.config.ts` | Site-wide switches (`includeExample`, `noindex`, the site URL). |

## Editor setup (VS Code)

Open the repository folder in VS Code and accept the recommended extensions (MDX, Tailwind CSS,
Biome). The status bar should show the language mode **MDX (TypeScript)** for an `.mdx` file.
You then get, inside cells and JSX:

- TypeScript colouring for the whole of a cell, and for `import`/`export` lines;
- completion for the D3 API, the cell context, your data's fields, component props and their
  allowed values, including on a line you have not finished typing;
- type errors underlined in place, for TypeScript written in the MDX file too;
- hover documentation, signature help, and go-to-definition into `.ts`/`.tsx` files.

Two pieces provide this. The project's MDX language server is in `mdx/editor/`. A small local
extension, **MDX TypeScript (workspace)**, in `tools/mdx-typescript-vscode/`, adds the language
mode and its colouring, and starts that server. It is the extension from your blog, at a newer
version (0.1.3). Install or update it with `just install-mdx-editor`, then run **Developer:
Reload Window**.

**Snippets.** Type `<D3`, `<Figure`, `<Aside`, `<Note`, `<PullQuote`, `<Slider`, `<Select`,
`<Toggle`, `<Reset`, `<Value`, `<Scrolly`, `defineState`, `defineDataset` or `subscribe` and
press Tab. They are in `.vscode/article.code-snippets`. Use them to start a component: while a
tag is unfinished (`<Fig` with no closing `/>` yet) MDX cannot read the file at all, so the
editor has no completions and shows one syntax error until the tag is closed. A snippet inserts
the whole tag at once.

If completion or errors stop appearing:

1. Check the language mode in the status bar says **MDX (TypeScript)**, not **MDX**.
2. Run **Developer: Reload Window**. (Needed after changing `tsconfig.json` or anything in
   `mdx/editor/`.)
3. Run `just types`. It asks the same language server for every article's errors and prints
   them, so it tells you whether the problem is the editor or the file.

`just test` checks the language server and the colouring without opening VS Code. `just
test-editor` checks them inside a real VS Code: it opens a separate window with an empty
profile, runs for about half a minute, and closes it.

## The article file

```mdx
---
title: "The headline"
dek: "One or two sentences under the headline."
author: "Zane St. John"
date: 2026-12-10
dropCap: true
---

import { items } from "./data"
import "./styles.css"

The first paragraph.
```

Frontmatter fields:

| Field | Meaning |
| :--- | :--- |
| `title` | Required. The headline and the browser tab title. |
| `dek` | The standfirst under the headline. |
| `author`, `date` | The byline. `date` is `YYYY-MM-DD`. |
| `description` | For search engines and link previews. Defaults to the dek. |
| `masthead` | `false` hides the automatic headline block, so you can write `<Masthead />` wherever you want it in the text. Default `true`. |
| `dropCap` | `true` (or `floral`) starts the first paragraph with a large initial on an ornament; `plain` gives the initial alone. Default off. |

After the frontmatter come `import` lines, then Markdown. Anything you `export const` in the
file is visible to everything below it.

To start writing, edit `content/article/index.mdx`. To drop the demo from the published site,
set `includeExample: false` in `site.config.ts`; `/example/` is then not built. To remove it
for good, delete `content/example/`, `public/example/` (its data file), and its imports, wrapper and route entry in
`app/[[...slug]]/articles.tsx` and `page.tsx`.

## Prose

Markdown, with GitHub's extensions (tables, footnotes, task lists, ~~strikethrough~~). Straight
quotes, `--` and `...` are turned into typographic quotes, dashes and ellipses.

Links open in a new tab by default with `rel="noopener noreferrer"`. Links to a place on the same
page (`#…`), which includes a footnote's number and its way back, stay in the tab. An explicit MDX
`<a>` can override the defaults.

A footnote is `some claim.[^note]` in the text and `[^note]: The qualification.` on its own line
anywhere in the file. They are numbered in the order they appear and collect at the end.

**Math** is KaTeX: `$x^2$` inside a line, `$$ … $$` on its own lines for a display formula.

**Code blocks** are highlighted at build time. After the language you can add options:

````md
```ts {2,4-6} title="scales.ts"
```

```md wrap
```
````

`{2,4-6}` highlights lines, `title="…"` shows a file name, `wrap` wraps long lines. Languages
loaded: js, jsx, ts, tsx, md, mdx, json, css, html, bash, python, sql, r, yaml, diff. Add others
to the list in `mdx/rehype-code.mjs`.

**Images** live beside the article and are written as Markdown, with an optional caption in the
title position:

```md
![What the image shows.](./images/photo.jpg "The caption.")
```

The build copies the file and reads its size, so the page does not jump when it loads. For a
wider image, or to caption something that is not an image, use `<Figure>`:

```mdx
import chart from "./images/chart.png"

<Figure src={chart} alt="What it shows." caption="The caption." width="wide" />

<Figure caption="A React chart with a caption.">
  <MyChart />
</Figure>
```

`width` is `"text"` (the default), `"wide"`, `"page"` or `"full"`. Cells take the same prop.

**Other pieces**, all available without an import:

```mdx
<Aside>A margin note. It sits beside the paragraph that follows it.</Aside>

<Note label="Methods">A boxed note for caveats and definitions.</Note>

<PullQuote cite="Who said it">A quotation set large.</PullQuote>
```

If a pull quote repeats a sentence already in the text, add `decorative` so a screen reader does
not read it twice. A Markdown `>` blockquote is styled as a quotation.

## Cells: D3 in the article

A cell is a function written in the MDX file. It receives `d3` and a context, builds a DOM
node, and returns it, as an Observable cell does. It runs in the reader's browser.

```mdx
<D3 alt="Bars for the eight items, A to H." caption="The caption." height={240}>
{(d3, { width, height }) => {
  const x = d3.scaleBand(items.map((d) => d.label), [0, width]).padding(0.2)
  const y = d3.scaleLinear([0, 100], [height, 0])

  const svg = d3.create("svg").attr("viewBox", [0, 0, width, height])

  svg.selectAll("rect")
    .data(items)
    .join("rect")
    .attr("x", (d) => x(d.label) ?? 0)
    .attr("y", (d) => y(d.value))
    .attr("width", x.bandwidth())
    .attr("height", (d) => y(0) - y(d.value))
    .attr("fill", "var(--color-mark)")

  return svg.node()
}}
</D3>
```

The node can be anything: an `<svg>`, a `<div>` you fill with D3, a `<canvas>`. Return `null`
to show nothing. The function may be `async`.

Props:

| Prop | Meaning |
| :--- | :--- |
| `alt` | **Required.** A description of the figure for readers who cannot see it. A cell without one is a type error. |
| `caption` | Text under the figure. |
| `controls` | Controls that belong to the figure, shown directly under the drawing and above the caption: `controls={<Slider of={year} label="Year" min={2000} max={2025} />}`. For several, wrap them in `<>…</>` or in a component of your own, such as the `<FilterPane>` in `content/article/Filters.tsx`. |
| `height` | Reserves this much room before the cell has drawn, and is passed to the cell. Without it the cell is as tall as what it returns, and `height` in the context is 320. |
| `width` | `"text"`, `"wide"`, `"page"` or `"full"`. |
| `watch` | A state, or an array of states. The cell runs again when one changes. See [Shared state](#shared-state). |
| `interactive` | Set it when the figure has parts a reader can focus or operate. See [Accessibility](#accessibility). |
| `showSource` | Adds a "View source" disclosure with the cell's code under the figure. |

The context (second argument):

| Field | Meaning |
| :--- | :--- |
| `width`, `height` | The cell's size in CSS pixels. |
| `signal` | An `AbortSignal`, aborted when the cell runs again or leaves the page. Pass it to `fetch`. |
| `invalidation` | A promise that resolves at that same moment, as in Observable. Stop timers, simulations and subscriptions with it: `invalidation.then(() => timer.stop())`. |
| `reducedMotion` | `true` if the reader asked their system for less motion. Use it to skip transitions: `.duration(reducedMotion ? 0 : 600)`. |

When a cell runs:

- once after the page loads;
- again when its width changes (the window is resized, a phone is rotated);
- again when a state in `watch` changes;
- again when you save the file in development.

Each run starts from nothing and replaces the previous output, so write the cell as a plain
top-to-bottom script. The old output stays on screen until the new one is ready.

If a cell throws, the message is shown in place of the figure and logged to the console.

### A cell in its own file

A long cell can live in a `.ts` file beside the article, such as `figures/bars.ts`, and be passed
in by name. The states that figure owns live in the same file, and the article imports what its
`controls` and `watch` props need:

```ts
// figures/bars.ts
import type { D3Props } from "@/notebook/D3"
export const year = defineState(2020)
export const bars: D3Props["children"] = (d3, { width, height }) => { … }
```

```mdx
import { bars, year } from "./figures/bars"

<D3 alt="…" watch={year}>
{bars}
</D3>
```

`showSource` only shows code written inline, so leave it off a cell that lives in a file. Biome
does not reformat files in `content/article/figures/`, so code moved there from a cell keeps its
shape.

## Shared state

A value that cells, controls and React components all read and write. Declare it in the MDX
file, where the text introduces it:

```mdx
import { defineState } from "@/notebook/state"

export const year = defineState(2012)
export const selected = defineState<string | null>(null)
```

Each one is a small [Zustand](https://zustand.docs.pmnd.rs) store holding one value:

```js
year.getState()                     // read
year.setState(2015)                 // write
year.setState((y) => y + 1)         // write from the current value
const stop = year.subscribe((value, previous) => { … })   // listen; call stop() to end
```

A cell reacts to a state in one of two ways.

**Run again.** List the state in `watch`. The cell is redrawn from scratch on every change.
This is the simple choice and is right for most figures.

```mdx
<D3 alt="…" watch={year}>
{(d3, { width }) => {
  const rows = series.filter((d) => d.year === year.getState())
  // …draw rows…
}}
</D3>
```

**Update in place.** Subscribe inside the cell and change the marks yourself. Use this when the
change should animate, or when redrawing would be too slow.

```mdx
<D3 alt="…" interactive>
{(d3, { invalidation }) => {
  // …draw `bars`…
  bars.on("click", (event, d) => selected.setState(d.label))

  function update() {
    bars.attr("fill", (d) => (d.label === selected.getState() ? "var(--color-accent)" : "var(--color-mark)"))
  }
  update()

  const stop = selected.subscribe(update)
  invalidation.then(stop)

  return svg.node()
}}
</D3>
```

Two cells that subscribe to the same state stay in step: a click in one updates both. That is
how the linked figures in the example work.

Controls bind to a state and can sit in a sentence or on their own line:

```mdx
<Slider of={year} label="Year" min={2000} max={2025} />
<Select of={measure} label="Measure" options={["value", "share"]} />
<Toggle of={showAll} label="Show all" />
<Reset of={selected} label="Clear selection" />

In <Value of={year} />, the total was <Value of={year} format={(y) => d3.format(",")(totalIn(y))} />.
```

`<Value>` prints the current value in the text and updates as it changes.

## Data

**Small tables: import them.** A CSV or JSON file beside the article is bundled into the page at
build time.

```js
import rows from "./data/items.csv"     // an array of objects; every value is a string
import series from "./data/series.json"
```

**Clean and type them in one place.** Put a `data.ts` beside the article that imports the raw
files, converts the columns, and exports arrays ready to plot. The cells then stay about
drawing, and the editor knows every field. See `content/example/data.ts`.

```ts
import itemRows from "./data/items.csv";

export interface Item { label: string; value: number }

export const items: Item[] = itemRows.map((row) => ({
  label: row.label,
  value: Number(row.value),
}));
```

**Large files: fetch them.** Put the file in `public/` and declare a dataset. It is fetched in
the browser the first time a cell reads it, once, and shared by every cell that uses it.

```mdx
import * as d3 from "d3"
import { defineDataset } from "@/notebook/dataset"

export const points = defineDataset(({ signal }) =>
  d3.csv("/data/points.csv", { signal }, (row) => ({ x: Number(row.x), y: Number(row.y) }))
)

<D3 alt="…" height={400}>
{async (d3, { width, height, signal }) => {
  const rows = await points.load(signal)
  // …
}}
</D3>
```

The cell shows "Loading…" until the data arrives, and the error if the request fails. Give such
a cell a `height` so the page does not jump.

**Tables from the data pipeline.** The dining data is built by a Python pipeline in
`tools/pipeline/` (its README explains it). Its last stage writes the files the article may load:
each `tools/pipeline/tables/<name>.sql` is one query over the built tables, and `just data-build`
turns it into `public/data/<name>.json`, describes it in `public/data/catalog.json`, and writes
its row type to `src/data/data-types.ts`. To get a new table, add a `.sql` file and rebuild. Read
one like any fetched file, with its generated type:

```mdx
import * as d3 from "d3"
import { defineDataset } from "@/notebook/dataset"
import type { CoverageByMonthRow } from "@/data/data-types"

export const coverage = defineDataset(async ({ signal }) =>
  (await d3.json<CoverageByMonthRow[]>("/data/coverage_by_month.json", { signal })) ?? []
)
```

The two tables there now (`coverage_by_month`, `listing_eras`) are starters that show the
format, not a suggestion of what to plot. A table written with `-- shape: columns` is one
object of arrays (`{ month: [...], hall: [...] }`), not an array of rows. Do not edit
`public/data/` or `data-types.ts` by hand: `just data-check` fails if they differ from what the
build produces.

**Every dish in one file.** `public/data/all_dishes.csv` has one row per dish, hall, meal and
date. [all-dishes-csv.md](all-dishes-csv.md) is its reference. Read that before using it: a cell
that says `__ZMD` has no value (it is not false and not an empty list), list columns hold JSON
text, and the `inferred_` columns are a model's judgement, not something the halls published.
The article loads the compressed copy, `/data/all_dishes.csv.gz`, because the plain file is too
large for the host. `content/article/data.ts` does that and exports the typed rows as `dishes`;
there `__ZMD` has become `undefined`. The same file loads `ingredients.csv` (what each ingredient
contains) and the ingredient pictures in `public/ingredients/`, whose sources and licences are in
`public/ingredients/credits.json` and shown in the site's Acknowledgements. The data sources
the Acknowledgements list (name, what it is, who made it, link, licence or permission) are in
`src/lib/data-sources.json`.

## React components

Anything a cell is too small for goes in a `.tsx` file beside the article:

```mdx
import Timeline from "./Timeline"

<Timeline year={year} />
```

Start the file with `"use client"` if it uses hooks or event handlers. To share state with
cells, pass the state in and read it with Zustand's hook:

```tsx
"use client";
import { useStore } from "zustand";
import type { State } from "@/notebook/state";

export default function Timeline({ year }: { year: State<number> }) {
  const current = useStore(year);       // re-renders when the year changes
  return <button onClick={() => year.setState(current + 1)}>{current}</button>;
}
```

`content/example/DemoTimeline.tsx` is a full example: React renders the chart, D3 supplies the
scales and axes, and the year is shared with a slider and a cell.

To make a component available everywhere without importing it, add it to `mdx-components.tsx`.

## Scroll-driven steps

A figure that stays in view while blocks of text scroll past, each one setting a step number:

```mdx
export const step = defineState(0)

<Scrolly of={step}>
  <Sticky>
    <D3 alt="…" height={420}>
    {(d3, { invalidation }) => {
      // …draw once…
      const stop = step.subscribe((index) => { /* move to arrangement `index` */ })
      invalidation.then(stop)
      return svg.node()
    }}
    </D3>
  </Sticky>

  <Step>The first block of text.</Step>
  <Step>The second.</Step>
</Scrolly>
```

A step becomes current when its top passes a line 60% of the way down the window. The page
scroll is never captured: the figure is held by CSS `position: sticky`, and the code only reads
the scroll position. On a narrow screen the figure pins to the top and the steps pass under it.

## Styling

Colours, fonts and measures are tokens in `src/styles/theme.css`. Each is a CSS variable and a
Tailwind utility:

| Token | In CSS or D3 | As a class |
| :--- | :--- | :--- |
| `--color-ink`, `--color-ink-soft`, `--color-ink-faint` | `var(--color-ink)` | `text-ink`, `fill-ink-soft`, … |
| `--color-paper`, `--color-tint`, `--color-rule` | `var(--color-rule)` | `bg-tint`, `stroke-rule`, … |
| `--color-accent`, `--color-accent-tint` | `var(--color-accent)` | `text-accent`, `fill-accent`, … |
| `--color-mark`, `--color-mark-muted` | `var(--color-mark)` | `fill-mark`, … |
| `--font-heading`, `--font-body`, `--font-mono` | `var(--font-mono)` | `font-mono`, … |

In a cell, use the variables directly: `.attr("fill", "var(--color-accent)")`. On a canvas,
read them once with `getComputedStyle(document.documentElement).getPropertyValue("--color-mark")`.

Text inside a cell is set in the mono face, and D3 axes take the soft ink colour, without any
code in the cell.

For styles that belong to the article (classes your cells set, hover and selected states,
transitions), keep a CSS file beside it and import it: `import "./styles.css"`. Setting a class
or attribute in the cell and styling it in CSS is usually shorter than styling in D3, and CSS
transitions are cheap. `content/example/styles.css` shows the pattern.

Tailwind classes work in MDX and TSX (`<div className="grid grid-cols-2 gap-4">`).

The text column, the breakout widths and the body size are variables at the top of
`theme.css` (`--measure-text`, `--measure-wide`, `--measure-page`, `--body-size`).

## Accessibility

The template aims at WCAG 2.2 AA. The engine handles focus styles, contrast of its own
colours, keyboard operation of its controls, reduced motion in CSS, and the collapsible
acknowledgements at the foot of the page.
What is left to you in each figure:

- **`alt`**: say what the figure shows and, if it makes a point, the point. It is required.
- **A static figure** needs nothing else. It is announced as one image with your `alt`.
- **A figure with parts the reader operates** takes `interactive`, and each such part needs
  three things: it can be focused (`tabindex="0"`, or use a real `<button>`), it has a name
  (`aria-label`, or visible text), and it answers the keyboard (Enter and Space) as well as the
  pointer. Listen for `"pointerenter focus"` and `"pointerleave blur"` together, so hover
  effects also work from the keyboard. Figure A in the example is the model.
- **Do not rely on colour alone** for a state such as "selected"; add an outline, a weight, or
  a label too.
- **Motion**: pass `reducedMotion` into your transition durations.
- **Zooming and dragging** need a keyboard alternative, such as buttons. Do not take over the
  scroll wheel: the example's canvas zooms on pinch or Ctrl/⌘ + wheel only.
- A focus ring appears when focus arrives by keyboard and not on a mouse click. That is set
  once for the whole site in `theme.css`; do not restyle `:focus` in a figure.

`just e2e` runs an automated accessibility scan (axe) over both articles.

## Checks and publishing

```bash
just check     # lint, types (TypeScript and MDX), editor tests, production build
just e2e       # browser tests on the built site: cells draw, no accessibility violations
just preview   # build, then serve the result at http://localhost:4173
just deploy    # build, then publish to https://dining.shagworm.com (Cloudflare Workers)
```

The site is static files in `out/`. `site.config.ts` has `noindex: true`, which asks search
engines not to list it; set it to `false` when the article is ready.

`just deploy` needs a Cloudflare login on this machine: `pnpm exec wrangler login`, once.

**Demo video.** Run `just video path/to/recording.mov`: it re-encodes the recording with ffmpeg
into `public/video/demo.mp4` (plus a poster, `demo.jpg`) and fails if the file is over
Cloudflare's 25 MiB per-file limit. When `public/video/demo.mp4` exists at build time, a "Play
demo video" button appears under the dek and opens the video in a dialog; delete the file and
it goes away. Captions are optional: put them beside it as `public/video/demo.vtt`.

## Things that will trip you up

- **MDX is stricter than Markdown.** A literal `{` or `<` in prose must be written `\{` or
  `\<` (or put in backticks). Leave a blank line between a JSX block and the paragraphs around
  it. A top-level declaration needs `export` (`export const year = …`).
- **TypeScript in MDX** covers annotations, `as`, `satisfies`, generics, and
  `type`/`interface` declarations (with `export`). Enums, namespaces and decorators do not
  work there; put them in a `.ts` file.
- **Cells run in the browser only.** `window` and `document` are fine inside a cell. At the
  top level of the MDX file (in an `export const`), they are not, because that code also runs
  during the build.
- **Clean up what a cell starts.** A timer, a force simulation or a subscription outlives the
  cell's node unless you stop it: `invalidation.then(() => simulation.stop())`.
- **After editing a plugin in `mdx/`**, run `just clean` and restart `just dev`. Compiled
  articles are cached, and the cache does not notice that a plugin changed.
- **Type errors in an article do not stop `just dev` or `just build`.** They show in the editor
  and in `just check`.
