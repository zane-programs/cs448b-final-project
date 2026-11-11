# agents/

Build specs and implementation notes written for, and mostly by, coding agents. Documentation
meant for people (how the code is organised, the research reports) is in `docs/`.

Read the file for an area before changing that area. Source comments cite these files by section
number, so do not renumber sections.

| File | Area | What it is |
|---|---|---|
| `d3-scene.md` | `lib/`, `src/`, repo layout | **Draft, awaiting Zane's approval (2026-11-10).** The next shape of the web code: one unified scene, a library (`d3-scene`) that extends D3, Markdown explainers, accessibility in the library layer, and the `lib/` `src/` `tools/` `data/` layout. Not built yet; until it is approved, the file below describes the code. |
| `web-app-rewrite.md` | `src/`, `tests/`, `e2e/` | The class-based design of the web app as approved on 2026-11-10: the rules, the classes, the demos, and the decisions the owner confirmed. The current word on how web-app code should be shaped. |
| `web-app-spec.md` | `src/` | The first build's spec, kept for what it measured and decided: Spark, compositing, what D3 needs from a scene node, navigation, loading, `scene.json`. Its app-shape sections are superseded by the file above. |
| `data-pipeline.md` | `tools/pipeline/`, `data/annotations/`, `public/data/` | The data pipeline spec: sources, unified schema, diet labels, the browser's tables, validation. |
| `capture-tooling.md` | `tools/capture/` | The capture app and processing pipeline spec: session format, the iOS app, the Mac and FarmShare stages, acceptance. |

When a spec and the code disagree, the code and the owner's latest instruction win; fix the spec
in the same change.
