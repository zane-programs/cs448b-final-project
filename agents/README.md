# agents/

Build specs and implementation notes written for, and mostly by, coding agents. Documentation
meant for people (how the code is organised, the research reports) is in `docs/`.

Read the file for an area before changing that area. Source comments cite these files by section
number, so do not renumber sections.

| File | Area | What it is |
|---|---|---|
| `d3-scene.md` | `lib/`, `src/`, `tests/`, `e2e/`, repo layout | **The current word on the web code.** One unified scene; a library (`d3-scene`) that extends D3; Markdown explainers; accessibility in the library layer; the `lib/` `src/` `tools/` `data/` layout. Approved by Zane on 2026-11-10 and built; §14 lists where the build differs. |
| `web-app-rewrite.md` | (history) | The class-based design of 2026-11-10 (`Page`, `Element2D`, `Element3D`). Superseded the same day by `d3-scene.md`; kept for the reasoning behind decisions that carried over (state as fields, one `draw()`, no shared state object). |
| `web-app-spec.md` | `lib/render/`, `lib/world/`, `lib/walk/` | The first build's spec, kept for what it measured and decided: Spark, compositing, what D3 needs from a 3D node, navigation, loading, `scene.json`. Source comments cite it by section. Its app-shape sections are superseded. File paths in it are the old ones. |
| `data-pipeline.md` | `tools/pipeline/`, `data/annotations/`, `public/data/` | The data pipeline spec: sources, unified schema, diet labels, the browser's tables, validation. |
| `capture-tooling.md` | `tools/capture/` | The capture app and processing pipeline spec: session format, the iOS app, the Mac and FarmShare stages, acceptance. |

When a spec and the code disagree, the code and the owner's latest instruction win; fix the spec
in the same change.
