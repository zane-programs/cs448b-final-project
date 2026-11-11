# 01 — Course spec, prior art, and the medium

*General Research lane. Compiled 2026-11-10. Facts and evidence only; design and data choices are left to the student. Opinions and inferences are labelled.*

**Evidence labels used throughout**

- **[verified]**: I checked it directly, by reading page source, running the live page in a headless browser, or reading code or data.
- **[source]**: a cited source says so, and I did not check it independently.
- **[inference]**: my own reasoning from the evidence. Treat it as unconfirmed.

Raw downloads and screenshots are in the scratchpad (`.../scratchpad/general-research/`). They are not in the repo.

---

## 1. CS 448B Fall 2026 final project: what the spec says

Sources:
- Final project page: https://magrawala.github.io/cs448b-fa26/finalProject.html
- Course home page: https://magrawala.github.io/cs448b-fa26/

Both were fetched 2026-11-10 and read as raw HTML [verified]. That matters because **several sections that look like requirements are inside HTML comments and do not appear on the rendered page.** Those sections are listed separately below.

### 1.1 Timeline

| Date (2026) | Item | Exact wording / notes | Source |
|---|---|---|---|
| Mon Oct 26 | Final project assigned (proposal) | Schedule: "Assigned: Final Project: Proposal (due Nov 2 by 10:30am)" | course home, Week 6 |
| **Mon Nov 2, 10:30am** | **Project proposal due** (already past as of today) | "Project Proposal Due: Monday Nov 02, 2026 by 10:30am", submitted via Canvas | finalProject.html |
| Mon Nov 2 | "Final Project: Website, Code and Video" assigned | "(due Dec 10 by 8:00pm)" | course home, Week 7 |
| Nov 23 & 25 | No class (Thanksgiving) | | course home |
| **Mon Nov 30 & Wed Dec 2** | **Design review and feedback (Week 10)** | Schedule lists "Final Project Design Review and Feedback" on both days. The project page says "More information on the timing of these reviews will be posted as we get closer to the 10th week." | course home; finalProject.html |
| **Thu Dec 10, 8:00pm** | **Final code + video due** | "Final Project Code and Video Due: Thursday Dec 10, 2026 by 8:00pm" | finalProject.html; course home ("Th Dec 10: Final Submission") |

Late policy: "We will deduct 10% for each day an assignment is late." (course home). The final project is worth **40%** of the course grade (course home, "Final Project (40%)").

### 1.2 What the project is (verbatim)

- Purpose: "The purpose of the final project is to provide hands-on experience analyzing a data set and producing a visual explainer style article for it."
- "a **data analysis and explainer project** involves **analyzing a data set** that has not previously been analyzed extensively, and producing an **interactive visual explainer** style article of the most interesting findings you uncover in the data set (e.g., an article like those found at pudding.cool or the New York Times)."
- Team size: "Projects will be carried out by a team of up to 3 people."
- **Core deliverable:** "The final implementation deliverable is interactive article containing at least **three substantially different interactive charts with accompanying text written in the form of a journalistic article** and a short video demo (up to 2 min long with voiceover) walking through the article."

### 1.3 Deliverables

1. **Proposal (Nov 2)**: "a project proposal that includes the names of the members of your group and a short (about 2 paragraph) description of the data analysis/explainer you plan to work on. You should think about the dataset and the types of interactivity you plan to support in your explainer. You should submit the proposal via Canvas."
2. **Design review (Week 10)**: "It is fine if your project is not yet in a fully 'complete' state, but by this point you should have made substantive progress, including working (if still rough) prototypes of your main visualizations and interactions." Also: "For this review you should prepare a short presentation of your work focusing on a demo of what you have working so far."
3. **Final (Dec 10)**:
   - "**Code:** an implementation of your project. **Please also post a link to a running version of your site.** If you have questions about how to serve your site please talk to us right away."
   - "**Video:** a 2 minute video demo (with voiceover) explaining your project. The video should demo the interactions in the visualizations and describe your main findings."
   - "**Submission:** You should submit your final deliverables (access to a running executable and a zip file of the code, or a link to a github repository as well as the video) via Canvas."

Hosting: the spec only requires "a link to a running version of your site". It names no host. For Assignment 3, staff suggested "a standalone webpage, such as one hosted through GitHub pages" (https://magrawala.github.io/cs448b-fa26/a3.html) [verified]. No size limit or browser requirement is stated anywhere I could find.

### 1.4 Guidance that is published (verbatim excerpts, "Guidelines for a Successful Final Project")

- "**Consider the Audience**: Your visual explainer should be of interest to a group of people beyond your immediate circle."
- "**Pick a Unique Topic/Dataset**: … relatively unexplored. It's important and helpful to do some research on what has already been done for the topic/dataset(s)."
- "**Develop a Narrative**: … uncover patterns to help you form and shape a narrative through-line for the explainer."
- "**Design Visualization Interactions**: You should choose base visualizations that can support a high level of interactivity. Bubble charts, tree maps, and word clouds typically aren't the most effective choices. You should design interactive features that would enable viewers to interact with the data in a way that strengthens your narrative. **Simply supporting a tooltip is typically not enough interaction.** You can draw inspiration from sites like the New York Times, the Pudding, and various others that have been showcased in class."

### 1.5 Using existing code, data and AI

Course home, "Plagiarism Policy" (verbatim): "Assignments should consist primarily of your original work, building off of others' work–including 3rd party libraries, public source code examples, and design ideas–is acceptable and in most cases encouraged. However, failure to cite such sources will result in score deductions proportional to the severity of the oversight. **You may use AI-based tools, but you must note in the description that AI was used and you are solely responsible for the correctness of all of your work.**"

For context, Assignment 3 also asked students to "list [pre-existing resources such as Stack Overflow, GitHub, chatGPT, Claude] as part of your submission and explain how you used them" (a3.html). The final project page itself does not repeat this.

### 1.6 Sections that are commented out (not live)

The following appear in the HTML source but are inside `<!-- … -->` and do not render [verified]. They look like leftovers from earlier offerings. Do not treat them as current requirements:

- A **research-project track**: "Research projects involve making a novel contribution to the domain of visualization and typically include developing a software artifact or a user study/evaluation…". It is commented out. **The only live track is "data analysis and explainer."**
- **In-class final presentations** "on Tue Nov 17 and Thu Nov 19" with "5-10 minute oral presentation", plus a slide deadline. Commented out. Those weekdays also don't match 2026, when Nov 17 is a Tuesday but the class meets Mon/Wed.
- A **public poster session** and a **written report** (Introduction / Methods / Results / Discussion, with "1 screen shot"). Commented out.
- A **"Final Project Showcase"** list of past projects (NBA Bubble, Austenmania, and others). Commented out.

**So no written paper, poster or slides are required by the live spec.** The required pieces are the proposal, the design-review demo, the code plus live link, and the ≤2-min video [verified].

### 1.7 What the spec does *not* say (open questions)

- No grading rubric or point breakdown within the 40% is published.
- Whether a 3D scene, a minimap, or in-scene 3D marks count toward the "three substantially different interactive charts" is not addressed.
- No browser, device or performance requirement is given, and nothing says how graders will view the piece.
- Video format and hosting are not specified (only "a 2 minute video demo (with voiceover)").
- Design-review slot logistics are "to be posted".

Relevant course readings already assigned (course home), which a writeup or presentation may be expected to engage with:
- Week 6, "Visual Explainers": Segel & Heer, *Narrative Visualization*; Corum, *Design for an Audience*; read ≥3 Pudding articles; optional Hohman et al., *Communicating with Interactive Articles*.
- Week 7: Heer & Robertson, *Animated Transitions*; Tversky et al., *Animation: Can it facilitate?*
- Week 5: Cleveland & McGill, *Graphical Perception*.
- Week 8 (Nov 11): Kong & Agrawala, *Graphical Overlays*.

---

## 2. Teardown of The Pudding's "Life after death?"

URL: https://pudding.cool/2026/10/lifeafter/ (author Alvin Chang; published early Oct 2026, per the newsletter dated 2026-10-05).

Sources:
- Live page, loaded in headless Chromium at 1440×900 and with an emulated 390×844 touch phone [verified].
- JS bundles and network requests [verified].
- Public repo https://github.com/the-pudding/lifeafter (MIT). Created and last pushed 2026-09-29, so it is a **pre-publication snapshot**: the live site loads 32 clothed body models (`bodies_clothes/*_v1/_v2.glb`), while the repo has the 16 base bodies plus the garment script [verified].
- Author's behind-the-scenes post: https://newsletter.alv9n.com/archive/life-after-death/ [source].

Screenshots are in `scratchpad/general-research/pudding/lifeafter-*.png`.

### 2.1 Stack [verified]

| Layer | Finding | Evidence |
|---|---|---|
| App framework | **SvelteKit + Svelte 5**, statically prerendered | `_app/immutable/...` bundle layout; `window.__svelte.v` = "5"; repo `package.json`: `svelte ^5.55.9`, `@sveltejs/kit ^2.60.1`, `@sveltejs/adapter-static`, `vite ^8` |
| Template | Pudding **svelte-starter** (`"name": "svelte-starter", "version": "6.25.1"`) | repo package.json/README |
| 3D | **Raw Three.js r185**, imperative code inside one Svelte component, no Threlte or react-three-fiber | canvas `data-engine="three.js r185"`; `window.__THREE__ = "185"`; `three ^0.185.1` the only runtime dependency; no `@threlte` strings in bundle |
| Renderer | **WebGLRenderer (WebGL2)**, not WebGPU | WebGLRenderer code path in bundle; `renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))` in `Main.lifedeath.svelte` |
| 3D content | **Procedural room** (walls, doors, dust, facade built in code) plus **glTF/GLB low-poly rigged human figures** ("base_mesh_246_tri_walking_*"), each with Walk/Idle clips. **No photogrammetry, point clouds, or splats.** | `room/*.js`; `GLTFLoader`; `crowdModels.js` |
| Figure variety | 16 base bodies were run through a Python/Blender script (`shape_garments.py`, `make_garments.sh`) that randomly assigns outfits and hairstyles, giving 32 variants | repo `static/assets/app/`; newsletter: "I used a Python script to mess with the models a bit" |
| Look | `MeshToonMaterial` + flat shading + a custom `PencilOutlineEffect` (outline post-pass), vertex-colour "leg shadow" baked at load, fog | `crowd.js`, `crowdModels.js`, `utilities/PencilOutlineEffect.js` |
| 2D charts | **Hand-written SVG Svelte component (`StoryChart.svelte`), no D3 in it**. The data are pre-aggregated values hard-coded per chart (e.g. 6 age buckets × 1–3 series) | `StoryChart.svelte`; chart objects in bundle (`"CHANGE_BELIEF-AGE-LINE":{caption…,description…,series…}`) |
| Minimap | **2D `<canvas>`** dot plot of all 1,500 respondents (x = No/Unsure/Yes zone, y = age), with the walker's dot, view cone and "Age NN" label | `Minimap.lifedeath.svelte`; screenshot 04 |
| Labels on people | In-scene **billboarded text panels** (canvas-texture meshes facing the camera) above nearby figures, with leader lines | `nearbyPanels.js`, `textPanel.js`; screenshots 02–06 |
| Copy | ArchieML/Google Doc → `src/data/copy.json` via the starter's `npm run gdoc` | `google.config.js`, `copy.json` |
| d3 | `d3 ^7.9.0` comes from the starter. The bundle includes d3-dispatch/transition and d3-dsv (CSV parse) chunks | chunks `DnsWOCDb.js`, `DuSCzGJN.js` |
| Analytics | GoatCounter | `gc.zgo.at/count.js` |

### 2.2 Data and assets loaded [verified, desktop first load]

- ~**9.7 MB transferred** before the user clicks a door (58 resources).
  - **32 GLB figures ≈ 7.3 MB** (≈170–275 KB each; gzip doesn't shrink them). No Draco, meshopt or KTX2 in use: the loaders are present in Three's code but no compressed assets are requested.
  - `data/people.json`: 3.35 MB raw, **≈0.6 MB gzipped**. A columnar `{columns, rows}` export of 1,500 respondents × many survey variables.
  - `data/height26.csv`: country average heights, used to scale figures.
  - The main JS chunk is 956 KB raw / 245 KB gzipped (it includes Three.js).
  - Music (`Sunday.mp3` 1.25 MB, `Monday.mp3`) uses `preload="none"` and streams with range requests.
- The **mobile emulation loaded the same 32 GLBs**. I saw no lighter mobile asset tier.
- The loader is `Promise.all([fetch(people.json), csv, …GLTFLoader.load×32])`, then it builds the crowd and waits a few frames before revealing the scene.
- **Loading screen:** an inline `#preboot` overlay in `app.html` paints immediately, before any JS, with "loading…" and an animated squiggle. The comment in the source reads "deliberately uneven; an even sine reads as a progress bar". It is animated with compositor-only transforms "so the compositor keeps it moving while the bundle blocks the thread", and it has a `prefers-reduced-motion` variant. After mount, a "Loading people…" state appears over the door scene.

### 2.3 How the space encodes data [verified + source]

- The room **is** the chart. **x (left↔right) = belief zone**: No (left, magenta), Unsure (middle, purple), Yes (right, amber). **z (depth) = age**: young at the front, old at the back. One figure stands for one respondent, a "representative sample of 1,500 respondents" (Info panel) from the Global Flourishing Study.
- Positions use jittered placement with a spatial hash to avoid overlaps (`Cg` in bundle). Clicking a figure opens a respondent "details" modal. A "2022-23 / 2024" wave toggle moves people between zones to show belief change.
- In explore mode, a dropdown of roughly 50 survey variables recolours the crowd, with a categorical legend top-left (screenshot 06).
- Author's framing [source, newsletter]: "Data visualizations often try to tell the story from an allocentric viewpoint… But I wanted to combine that with the egocentric view—the experience of walking through the room, not being able to see everyone in the room, but instead running into people with different beliefs." Also: "The only unchangeable thing is how deep they are in the room, since that represents someone's age." Walls between sections were removed "to show just how fluid these beliefs can be."

### 2.4 Navigation [verified in code and in browser]

**Onboarding.** Three doors: "Click on a door" (desktop) or "Tap on a door" (touch). Choosing one triggers an automatic walk through that door. Copy is keyed per zone (`copy.no / copy.unsure / copy.yes`) plus shared `copy.all` beats. The zone is computed from the walker's *current* x position (`walkX < -5 → no`, `> 5 → yes`, else `unsure`), so the door sets your starting branch and moving sideways changes it.

**Walking: first person, free-roam within the room, but the story is gated by depth.**
- **Desktop:**
  - Mouse wheel / trackpad scroll moves forward or back along the current heading. `preventDefault` stops the page from scrolling.
  - **↑/↓** walk; **←/→** turn. Turning ramps up and down, and left/right turn rather than strafe.
  - Mouse drag looks around (pitch clamped to ±60°).
  - **Space** toggles a top-down map mode.
  - **Right-drag** changes eye height (an easter egg).
  - In explore mode, arrow keys can also cycle the selection among nearby people and Enter opens one; Esc closes panels.
- **Touch:** a swipe locks to one axis by whichever axis moves first. Vertical swipe walks, horizontal swipe turns, and a two-finger swipe changes height.
- **No pointer lock and no WASD.**
- **Story progression is tied to the walker's "age" (z position).** Each copy beat has `age`–`age_end` bounds, and the beat whose range contains your current depth is shown. Walking forward advances the story; walking back rewinds it. It is scroll-like in feel but spatial in implementation.
  - Beats begin at ages 16–18 ("Click on a door") and run to 85–86.
  - Charts are attached to 8-to-10-year spans (e.g. "CHANGE_BELIEF-AGE-LINE" at 28–30, "BELIEF-WITHOUT-RELIGION-LINE" at 32–40).
- **Hints are rewritten for the device.** A `(hover: hover) and (pointer: fine)` media-query check strips "or arrow keys"/"or spacebar" and swaps "Click"→"Tap" on touch devices. Hints are staged per beat: "Scroll or arrow keys to walk", then "Drag or arrow keys to turn", then "Click on a person to see details". On mobile the hint reads "SWIPE TO WALK".
- **"Skip to explore"** (bottom-right) drops the narrative into free exploration. "Return to story" goes back.

### 2.5 How 2D charts and text share the screen with 3D [verified, screenshots 02–06]

- **Narrative text:** a caption block docked at the bottom centre over the canvas (desktop), or a solid panel docked at the bottom (mobile). Copy uses coloured inline spans that match zone colours ("unsure", "do not believe") as the legend.
- **Line charts:** appear in the lower-centre HTML/SVG overlay during their beats. Each has:
  - a caption and subcaption;
  - **a vertical "you-are-here" rule at the walker's current age** on the chart's own age axis, so walking scrubs the chart. Comment in the source: "each tick anchors its decade's start, so the line tracks the minimap's age exactly";
  - a `<p class="sr-only">` text description, with the `<svg>` set to `aria-hidden`.
- **Minimap:** a canvas, right side, appearing after the opening beats (`hide_map` flags per beat). It shows the full population as dots with the user's position, heading cone and age. This is the orientation device that ties the egocentric view to the allocentric overview.
- **Colour legend / variable toggle:** top-left. In story mode the highlighted variable follows the beat (`var_color`), e.g. "Changed answer / Same answer".
- **In-scene labels:** monospace info cards float above up to 1–4 nearby figures (fewer while narration plays: "one panel while Sunday plays, three under Monday, four exploring").
- **Top-down transition:** pressing Space flies the camera up, fogs out the bodies, and fades the 2D map in "over the matching aerial view". It is one camera pose that swaps between canvases. **With reduced motion it does a "veiled snap" instead of the flight** (`requestModeChange`).

### 2.6 Mobile [verified, emulated iPhone-size viewport, touch]

- It works on a phone-sized viewport with the same scene and assets.
- Mobile-specific constants: `isMobileViewport = innerWidth <= 640` (camera pitch, panel scale `NEARBY_PANEL_MOBILE_SCALE = 1.18`).
- Narrative text moves into a solid bottom sheet. The door title layout reflows.
- The DPR is capped at 2.
- Caveat: headless emulation says nothing about real-device GPU performance. I did not test on a physical phone.

### 2.7 Accessibility and fallbacks [verified in code]

- "Skip to main content" link.
- `aria-live="polite"` regions announce state.
- Text descriptions for every chart (`sr-only`).
- `role="status"` loading text.
- Focus trap and `canTab` actions in the starter.
- Keyboard control for walking, turning, selecting and closing.
- `prefers-reduced-motion` handling in three places: the preboot animation, the top-down flight (snapped), and the audio-reactive equaliser.
- Optional narration audio ("Turn on narration (recommended)"): per-beat MP3s with word-level timings (`narration_timings.json`) that highlight words as they are spoken. Music is opt-in.
- The render loop reacts to `visibilitychange`, blur and focus. The Three.js context-lost handlers are the library defaults.
- **No no-WebGL fallback.** I found none in the repo snapshot or the bundle. I then loaded the page with WebGL context creation forced to fail (an init script making `getContext('webgl*')` return null). The page throws `THREE.WebGLRenderer: Error creating WebGL context` and **stays on the "loading…" screen indefinitely**, with no message. The About text is still readable in the DOM [verified; screenshot `lifeafter-nowebgl.png`].

### 2.8 Performance techniques [verified in code]

- 1,500 **individually cloned SkinnedMeshes** (`SkeletonUtils.clone`), each with its own `AnimationMixer`. **Not GPU instancing.** Very low-poly (~246-tri base mesh).
- **Distance LOD without mesh swaps:** beyond `LOD_FREEZE_DISTANCE = 5` world units the walk animation mixer stops updating. Distance bands dim body brightness (1 → 0.7 → 0.5 …) and thin the outlines.
- Fog hides far geometry. Animation start offsets are staggered so the crowd isn't in lockstep.
- Minimap dots drawn with cached sprite `drawImage` ("drawImage beats per-dot arc+fill by a lot").
- Label panels refreshed on an interval (`NEARBY_SELECTION_REFRESH_INTERVAL`) and capped in count.
- Hundreds of console warnings (`flatShading` not a property of MeshToonMaterial, deprecated `PCFSoftShadowMap`) show it shipped with harmless warnings.

### 2.9 Experience design, factually

- **Pacing:**
  - Opening: title on a neon sign, three doors, optional narration. The first beat is an auto-walk.
  - Middle: roughly 30 shared beats plus 2 per door. About 8 line charts are anchored to age bands. Beats end at age 86 with a closing reflection.
  - End: the user can keep exploring (variable dropdown, wave toggle, per-person modals) or return to the story.
- **Orientation aids:**
  - a vanishing-point "light" at the back of the room ("Keep walking toward the light!");
  - light rows on both walls acting as perspective lines;
  - persistent zone colour coding (magenta / purple / amber) mirrored in the copy and minimap;
  - the minimap with a view cone;
  - the age readout;
  - the top-down mode.
- **Author's stated intent** [source]: "nudge the reader to use their mental mapmaking skills to orient themselves in the room—nonbelievers on the left, unsure people in the middle, believers on the right."
- **Author's note on rigor** (Info panel, verbatim): "Percentages are included in the charts, but what drives the findings and the overarching story is the broad comparisons and the direction of change."
- **Author on the tech** [source]: "This app uses Three.js … My work is usually driven by pixel art—or 2D line art—so I hadn't explored this library too much… This project also forced me to finally learn Blender."

### 2.10 Differences from the project premise as described [inference, from the facts above]

- "Life after death?" uses **no captured real-world geometry**. Its room is abstract and procedurally generated, and **the room's axes are data axes** (belief × age), so walking is itself a reading of the chart. A splat of a real dining hall gives a space whose geometry is fixed by the building, not by the data.
- The "3D silhouettes" are toon-shaded, outlined low-poly 3D figures.
- The overlaid "scatterplot" is the minimap dot plot. The "line charts" are the SVG beat charts. Neither uses D3 for rendering.
- Navigation is arrow keys **plus scroll wheel, drag and swipe**. The story advances by depth, not by free roaming.

---

## 3. The other Pudding pieces, and The Pudding's toolchain

### 3.1 "Ethical NBA Championships, Ranked" (the "pile-o-heads" piece)

- URL: https://pudding.cool/2026/06/ethical-champions/. Page title "Ethical NBA Championships, Ranked", description "Which teams don't need asterisks by their title?" [verified via HTML].
- Repo: https://github.com/the-pudding/ethical-champions [verified].
- Author: Russell Samora [source: search snippet, and the Pudding newsletter https://buttondown.com/thepudding/archive/the-puddings-latest-basketball-ethics-restaurant/].
- Successor to the 2023 "asterisks"/CRUTCH piece, https://pudding.cool/2023/06/asterisks/ [source].
- **Technique [verified in repo]:** SvelteKit + Svelte 5 starter.
  - `Pile.svelte` uses **Matter.js 2D rigid-body physics** (`Engine`, `Bodies.fromVertices`, gravity, floor and walls) to drop player-head images into piles. It uses **rough.js** for hand-drawn styling and **D3** (`scaleSqrt`) to size heads, and is rendered on a `<canvas>` with hover hit-testing (`Query.point`).
  - Other components: `Swarm`, `StackedBar`, `Bar`, `Table`, `Lookup`.
  - Data ships as static CSV/JSON plus trimmed head PNGs.
- FlowingData reports heads are "sized by how much a player added to team wins" (https://flowingdata.com/2026/07/07/least-ethical-nba-championships/; that page returned 403 to my fetch, so this is from the search snippet only).
- **Not 3D.**

### 3.2 The lawn-mowing piece

- Story: https://pudding.cool/2026/06/mow/, titled "Why some people mow a lawn better than others", described as "We analyzed 132,003 attempts to mow a virtual lawn efficiently." [verified via HTML].
- Data-collection game first: https://pudding.cool/2026/06/mow/game/ [source: search result].
- Results newsletter: "You were one of over 30,000 people who played" (https://buttondown.com/thepudding/archive/the-mowing-experiment-story-is-live/). Collaborator: Citizen Codex [source].
- Kottke coverage: https://kottke.org/26/08/are-you-good-at-mowing-lawns [source].
- **Technique [verified in repo https://github.com/the-pudding/mow]:** SvelteKit + Svelte 5 + D3.
  - The game grid is **plain DOM/CSS `div` cells**. It is not canvas and not WebGL.
  - `Keypad.svelte` handles **arrow keys** and only "swallow[s] arrow-key scrolling while we're actually driving". It also has on-screen arrow buttons.
  - The story reuses the game as figures (`StoryGame`, `Sandbox`, `TwoMowers`, `SixLawns`, `HeatmapLayer`) plus D3 `Histogram`/`Scatter` charts.
  - The repo contains per-player CSVs of moves (`docs/assets/round2/*.csv`).
- **Not 3D.** It is relevant as a game-like, keyboard-driven interactive that doubles as a data-collection instrument.

### 3.3 The Pudding's toolchain [verified unless noted]

- **Starter:** https://github.com/the-pudding/svelte-starter (updated 2026-11-05). It provides:
  - SvelteKit with static, SSR-prerendered builds ("SSR static-hosted builds by default"), `adapter-static`;
  - **ArchieML via Google Docs/Sheets** as a micro-CMS (`npm run gdoc`);
  - Style Dictionary for CSS/JS token parity;
  - Lucide icons and Runed (Svelte 5 rune utilities);
  - CSV/JSON/SVG imports;
  - helper components (`Scrolly.svelte`, `Tap`, `Slider`, `Toggle`, `SortTable`);
  - **LayerCake** chart components (Scatter, Line, Beeswarm, Map, …);
  - actions such as `inView`, `focusTrap`, `canTab`;
  - Makefile targets for GitHub Pages staging and an AWS/pudding.cool deploy.
  - README notes: "Do not use or reproduce The Pudding logos or fonts without written permission."
- **Process and how-to posts:** https://pudding.cool/resources/ lists:
  - "How to Make Dope Shit" parts 1–3: https://pudding.cool/process/how-to-make-dope-shit-part-1 (also part-2 and part-3);
  - "Responsive Scrollytelling Best Practices": https://pudding.cool/process/responsive-scrollytelling/;
  - "Easier Scrollytelling with Position Sticky": https://pudding.cool/process/scrollytelling-sticky/;
  - "How to Implement Scrollytelling with Six Different Libraries": https://pudding.cool/process/how-to-implement-scrollytelling/;
  - "How Many Users Resize Their Browser?": https://pudding.cool/process/resize/;
  - "Continue, Pivot, or Put It Down": https://pudding.cool/process/pivot-continue-down/;
  - an editorial-process wiki: https://github.com/the-pudding/FYI/wiki/Editorial-Process;
  - a data repo: https://github.com/the-pudding/data;
  - live-coding playlists on YouTube.
  - **None of the resources page is about 3D or Three.js** [source: resources page, as summarised by fetch].
- **Three.js inside The Pudding:** a GitHub code search for `"three"` in `package.json` across the org returns 6 repos: `lifeafter`, `crokinole` (2024), `womens-sizing` (2025–26), `missed-queernections` (2025–26), `harmony` (2026, active today), `covid-science` (2021) [verified via `gh search code`; I did not open those stories]. 3D is uncommon but not new at The Pudding.
- Author newsletters with process notes:
  - Alvin Chang: https://newsletter.alv9n.com/archive/ (behind-the-scenes posts for most of his Pudding pieces);
  - The Pudding: https://buttondown.com/thepudding/archive/.

---

## 4. Prior art: data and media in captured or walkable 3D spaces (2022–2026)

Everything here was checked 2026-11-10. Entries were partly gathered by a delegated research pass. The pass inspected pages in headless Chromium or curl where it could. Labels are as in the rest of this document.

**Headline finding: no published newsroom piece I could find combines charts or data marks with an interactive Gaussian splat.**
- Newsroom splats so far are either scroll-driven camera paths with a video fallback (NZZ) or pre-rendered video (The New Yorker).
- The closest "data/events placed in a captured space" journalism uses Google photogrammetry 3D Tiles (NYT Maui), not splats.
- Academic and industry work uses splats as context for *annotations*, not charts.
- This is an absence of evidence from searches, not proof of absence. Reuters and NYT pages could not be searched directly by the tools.

### 4.1 Journalism and heritage in captured spaces

1. **NYT R&D, "Pushing the Limits of Gaussian Splatting for Spatial Storytelling" (2024-12-16)**: https://rd.nytimes.com/projects/gaussian-splatting/ — companion field guide: https://rd.nytimes.com/projects/gaussian-splatting-guide/
   - What it is: a research write-up, not a story.
   - Capture and processing: GoPro multi-camera rigs and phones; training in Postshot or RealityCapture; cleanup in SuperSplat. Scenes load into NYT's in-house 3D tool "Threebird", which links the mkkellogg GaussianSplats3D renderer [verified].
   - File size: cleanup can take "a 200+MB scene" down to "only a few megabytes" [source].
   - On navigation: "A finished splat always looks best when viewed from roughly the same angle and distance of its source images", so camera paths should be planned around this [source].

2. **NYT R&D, "Gaussian Splatting in Real World Journalism Workflows" (2026-07-20)**: https://rd.nytimes.com/projects/3dgs-gaussian-splatting-real-world-journalism/
   - Workflow: local training on an M2 MacBook Air with COLMAP and Brush; a five-GoPro rig; reuse of found footage such as NTSB drone video.
   - Experiments: 4D splats from single images [verified].
   - On delivery: 4D files are "quite large, and delivering them is quite complex" [source].
   - Related talk deck (A.J. Chavar, 2025): https://metaverse-standards.org/wp-content/uploads/Gaussian-Splats-Frontier-Workshop-SIGGRAPH-Vancouver-Aug25-FINAL.pdf

3. **NYT, "Inside the Deadly Maui Inferno, Hour by Hour" (2023-11-01)**: https://www.nytimes.com/interactive/2023/11/01/us/hawaii-maui-fire-timeline.html
   - What it is: a scroll-driven timeline. Geolocated social videos are synced onto a pre-fire 3D base.
   - Stack: Google Photorealistic 3D Tiles in **CesiumJS**, per the methodology and network traffic (`tile.googleapis.com` GLB tiles plus about 8 MP4s) [verified].
   - Navigation: scripted camera, no free roam [inference].
   - Award: OJA 2024 winner, https://awards.journalists.org/entries/inside-the-deadly-maui-inferno-hour-by-hour/ [source].
   - Related:
     - SIGGRAPH 2024 talk "Spatial storytelling in the Newsroom": https://doi.org/10.1145/3641233.3664727
     - NYT's open-source Three.js camera toolkit `nytimes/three-story-controls` (https://github.com/nytimes/three-story-controls, last push Oct 2023) [verified].

4. **NYT, "The Quest to Restore Notre Dame's Glorious Sound" (2023-03-03)**: https://www.nytimes.com/interactive/2023/03/03/magazine/notre-dame-cathedral-acoustics-sound.html
   - What it is: built from Andrew Tallon's laser scans.
   - Visuals are **pre-rendered video**: no `<canvas>`, 5 `<video>` elements.
   - Audio is live: `reverb.min.js`, ambisonic files [verified].
   - Storybench reports the team wanted free exploration but chose a fixed camera path for performance: https://www.storybench.org/?p=22115 [source].

5. **NZZ, "Einblick in das Lager auf Samos" (Feb 2026)**: https://www.nzz.ch/visuals/fluechtlingslager-in-griechenland-einblick-in-das-lager-auf-samos-ld.1916539
   - What it is: Gaussian splats of an asylum centre closed to the press. Sources were drone footage and residents' phone video. Credits name "Jon Cohrs … Gaussian Splats" [verified]. Raw splats are on SuperSplat: https://superspl.at/scene/304eb81b [verified].
   - Build write-up: https://radiancefields.com/nzz-team-details-how-it-built-gaussian-splats-of-a-restricted-asylum-center-on-samos [source]. It reports:
     - Svelte + Three.js + **Spark**, with SOG compression;
     - scroll-driven JSON camera steps;
     - a **startup device test (60 fps, 8 Mbps)** with a scroll-synced video fallback;
     - highlights as 2D viewport-locked overlays, because custom splat shaders "cost too much on mobile".
   - Headless Chromium got no canvas and loaded an MP4, which is consistent with the fallback path [verified + inference].

6. **The New Yorker, Lorna Simpson profile (2025-05-05)**: https://www.newyorker.com/magazine/2025/05/12/lorna-simpson-profile
   - The magazine's first splat project, delivered as **pre-rendered MP4** with no reader navigation [verified].
   - Background: https://radiancefields.com/gaussian-splatting-at-the-new-yorker [source].

7. **CyArk, "Celebrating America 250" Tapestry tours (2026)**: https://www.cyark.org/projects/america-250 — example viewer: https://tapestry.cyark.org/content/george-wythe-house
   - What it is: first-person browser splat walkthroughs with narration.
   - Streaming: PlayCanvas **Streamed SOG** (3 LOD levels, chunked WebP textures of about 1–1.9 MB each).
   - Interface: a "Start" gate, numbered stops 1–9, and an audio player [verified].
   - Renderer details (PlayCanvas/Spark, WebGPU, Cesium tiles): https://lidarnews.com/cyark-america-250-tapestry-collection/ [source].

8. **World Labs Marble**: https://marble.worldlabs.ai/
   - Generated (not captured) worlds, exported as SPZ/PLY splats plus collider meshes.
   - Its docs point to Spark for web display: https://docs.worldlabs.ai/marble/export/gaussian-splat [verified].

### 4.2 First-person, walk-through, or game-like navigation

9. **The Pudding, "Life after death?" (2026-10)**: full teardown in §2. Its walkable 3D space is *abstract*: the room's axes encode belief and age. Charts and a minimap are overlaid.
10. **Splatour / 3DGSMaps (Univ. of Chile)**: https://github.com/Nyveon/Splatour — demos: https://maps.eri.cl/
    - A Three.js first-person splat-tour system with invisible barriers, portals between scenes, Markdown "web artifacts" placed in the scene, and static export.
    - Formats: `.ply`, `.ksplat`, `.spz`.
    - Status: in maintenance mode since March 2025 [verified].
11. **Spark's built-in controls**: https://sparkjs.dev/docs/controls/
    - `FpsMovement`: WASD/arrows, Q/E rotate, gamepad, speed modifiers, optional WebXR.
    - `PointerControls`: mouse and two-finger touch with inertia [verified].
12. **The Pudding, "What it's like to walk across Massachusetts" (2025-10)**: https://pudding.cool/2025/10/walk/
    - A 2D scroll-to-walk metaphor with live step and mile counters and a text-vs-image mode.
    - No WebGL; about 1.8 MB transferred in a scroll-through [verified].
13. **The Pudding, mowing game/story (2026)**: §3.2. A keyboard-driven 2D game that doubles as a data-collection instrument.
14. I found **no verified 2022–2026 news piece combining WASD free-roam with charts.** The CyArk tours (guided stops) and "Life after death?" (depth-gated walking) are the nearest verified examples.

### 4.3 Splat- or radiance-field-based data visualization and annotation (non-news)

15. **SplatOverflow (CHI 2025)**: https://arxiv.org/abs/2411.02332
    - A splat of a user's hardware, registered to CAD, anchors remote troubleshooting instructions [verified].
    - Best-paper honourable mention; backgrounds removed by default for privacy [source].
16. **SpatialSync (Graphics Interface 2026)**: https://cs.uwaterloo.ca/~dvogel/gi2026/papers/1020a.pdf
    - Synchronized navigation between a splat and high-resolution 2D photos.
    - Labels and drawings stay "bidirectionally linked and spatially anchored" across both views [verified].
17. **AR disaster-response splat interface (arXiv, Feb 2026)**: https://arxiv.org/abs/2602.21874
    - World-in-Miniature navigation, filterable semantic points of interest, and streaming updates [verified, abstract].
18. **Vis4GS (IEEE VIS 2026 short)**: https://arxiv.org/abs/2606.26985
    - Visual analytics *of* splat training, not data *in* a splat [verified].
    - Other VIS 2025 splat papers concern volume rendering [source].
19. **GIS and digital-twin platforms**:
    - Esri `GaussianSplatLayer` (ArcGIS Maps SDK for JS 5.x): https://developers.arcgis.com/javascript/latest/references/core/layers/GaussianSplatLayer/ [verified].
    - Cesium splat tilesets with LOD (2026-04-27): https://cesium.com/blog/2026/04/27/3d-gaussian-splats-lod/ [source].
    - Hiverlab SpatialWork, IoT data bound to splats (vendor claim): https://radiancefields.com/hiverlab-folds-gaussian-splatting-into-spatialwork-s-tool-kit [source].
    - Earlier NeRF precedent, Magic NeRF Lens (2023): https://arxiv.org/abs/2307.09860.

### 4.4 Web splat renderers a Three.js project will encounter (status 2026-11-10)

| Library | Status | Works with Three.js? | Formats | Notes |
|---|---|---|---|---|
| **Spark** (World Labs) https://github.com/sparkjsdev/spark · https://sparkjs.dev/ | v2.4.0 (2026-10-20), MIT, active [verified] | Yes, peer `three >=0.180.0`; **WebGL2** [verified] | PLY (incl. compressed), SPZ, SPLAT, KSPLAT, SOG, `.RAD` LOD [verified] | Mixes splats with ordinary meshes. 2.0 added LOD, paged streaming, and the "Dyno" shader graph [verified]. Claims it "renders fast even on low-powered mobile" [source]. Docs suggest disabling antialiasing [source] |
| **Three.js native `GaussianSplat`** (r186+; latest r187, 2026-10-30) | Core addon [verified] | **`WebGPURenderer` only** (its forceWebGL fallback works; classic `WebGLRenderer` does not) [verified] | SPZ, PLY, KSPLAT, SPLAT, glTF `KHR_gaussian_splatting` [source: https://ben3d.ca/blog/how-to-use-threejs-native-gaussian-splats] | No LOD streaming or culling, aimed at "room-scale" scenes [source]. Has `raycast()` [verified] |
| **GaussianSplats3D** (mkkellogg) https://github.com/mkkellogg/GaussianSplats3D | v0.4.7 (Jan 2025). README: "no longer in active development … recommend … Spark" [verified] | Yes (`>=0.160`) | PLY, SPLAT, KSPLAT | README notes "sub-optimal performance on mobile" [verified] |
| **PlayCanvas engine + SuperSplat + splat-transform** https://github.com/playcanvas/supersplat · https://github.com/playcanvas/splat-transform | Very active (engine v2.24.0, 2026-11-09) [verified] | No (own engine) | PLY, SOG, Streamed SOG, SPZ, GLB… | SuperSplat is the common *editing/cleanup* tool even for Three.js pipelines. Has a splat-annotations tutorial [verified] |
| antimatter15/splat, gsplat.js, Luma web | Superseded, minimally maintained, or archived [verified] | No / own API / old Three | .splat etc. | Listed for completeness |
| **Niantic SPZ** https://github.com/nianticlabs/spz | v3.0.0 (May 2026) [verified] | File format | — | About 10× smaller than PLY (vendor claim) [source] |

[inference] Version coupling worth noting: "Life after death?" runs Three r185 with `WebGLRenderer`. Spark requires r180+ and runs on WebGL2. Three's native splats require `WebGPURenderer`. These are different renderer paths, and which one a project uses determines which splat option is available.

---

## 5. Literature notes: vocabulary and known pitfalls

This section collects findings that a 3D, walkable, situated data piece will likely be asked about. Citations are as reported by the papers or their abstracts [source]. Where a finding is my extrapolation to this project, it is marked [inference].

### 5.1 3D marks: perspective, occlusion, depth

- **Cleveland & McGill (1984), "Graphical Perception."** *JASA* 79(387). https://doi.org/10.1080/01621459.1984.10478080 (an assigned course reading).
  - People judge "position along a common scale" most accurately, then length, then angle/slope, then area. Volume and colour saturation are judged worst.
  - [inference] A bar rendered in perspective is no longer read on a common aligned scale: its apparent height depends on depth and viewing angle.
- **Munzner (2014), *Visualization Analysis and Design*, ch. 6: "No unjustified 3D."** Slides: https://www.cs.ubc.ca/~tmm/courses/436V-20/slides/rulesofthumb.pdf.
  - The rule rests on four problems: depth is a weak, non-linearly perceived channel; occlusion hides data; perspective distortion skews size comparisons; and tilted text is hard to read.
  - It explicitly allows 3D when the task concerns the shape of inherently 3D structure.
  - The slides say "3D bars very difficult to justify".
  - Useful framing: the room is inherently spatial, while quantities placed in it may not be.
- **Zacks, Levy, Tversky & Schiano (1998), "Reading Bar Graphs: Effects of Extraneous Depth Cues and Graphical Context."** *J. Exp. Psych.: Applied* 4(2). PDF: https://www.tc.columbia.edu/faculty/bt2158/faculty-profile/files/argraphs_Effectsofdepthcuesandgraphicalcontext.pdf.
  - Depth cues on bars reduced accuracy.
  - Nearby graphical context biased height judgements roughly an order of magnitude more than depth cues did.
- **Elmqvist & Tsigas (2008), "A Taxonomy of 3D Occlusion Management for Visualization."** *IEEE TVCG* 14(5). https://doi.org/10.1109/TVCG.2008.59.
  - Classifies 50 techniques into five patterns: multiple viewports, virtual X-ray, tour planners, interactive exploders, and projection distorters. This is standard vocabulary for handling hidden marks.
- **Ware & Franck (1996).** *ACM TOG* 15(2). https://doi.org/10.1145/234972.234975.
  - Motion parallax and stereo improved 3D graph-reading. Motion helped substantially even without stereo.
- **Whitlock, Smart & Szafir (2020), "Graphical Perception for Immersive Analytics."** IEEE VR. https://doi.org/10.1109/VR46266.2020.00084.
  - Measures channel accuracy across VR, AR and desktop displays. I have not verified the specific rankings.
- **Jansen, Dragicevic & Fekete (2013).** CHI. https://doi.org/10.1145/2470654.2481359.
  - Physical 3D bar charts outperformed on-screen 3D ones.
  - A later multiverse re-analysis shows the conclusions depend on analysis choices: https://idl.uw.edu/living-papers-paper/multiverse.

### 5.2 Data visceralization and physicalization

- **Lee, Brown, Lee, Hurter, Drucker & Dwyer (2021), "Data Visceralization: Enabling Deeper Understanding of Data Using Virtual Reality."** *IEEE TVCG* 27(2) (VIS 2020). https://doi.org/10.1109/TVCG.2020.3030435. arXiv: https://arxiv.org/abs/2009.00059.
  - Defines "visceralization" as data experienced at real physical scale, so that it is "felt".
  - The authors position it as a *complement* to conventional charts, which remain better for precise comparison. (Details beyond the abstract are only partly verified.)
- **Jansen et al. (2015), "Opportunities and Challenges for Data Physicalization."** CHI. https://doi.org/10.1145/2702123.2702180.
  - Sets out the vocabulary for "marks as objects", including active perception, engagement, and evaluation challenges.

### 5.3 Immersive analytics: when 3D or immersion helps

- **Marriott et al., eds. (2018), *Immersive Analytics*.** Springer LNCS 11190. https://doi.org/10.1007/978-3-030-01388-2.
  - Ch. 6, "Immersive Visual Data Stories" (Isenberg, Lee, Qu, Cordeil), covers immersive data stories.
  - Ch. 7 covers situated analytics.
- **Ens et al. (2021), "Grand Challenges in Immersive Analytics."** CHI. https://doi.org/10.1145/3411764.3446866.
  - Proposes 17 challenges. These include "Placing Visualisations Accurately in Space", "Designing Guidelines for Spatially Situated Visualisation", and perception and cognition in situated contexts.
  - In other words, design guidelines for situated 3D marks are an open research problem.
- **Kraus et al. (2020).** *IEEE TVCG* 26(1). https://doi.org/10.1109/TVCG.2019.2934395.
  - Immersion helped cluster identification in 3D point data.
  - This is evidence for inherently 3D data, not for reading 1D quantities.
- **Saffo et al. (2023).** A systematic review of 73 immersive-analytics studies: https://content.ieeevis.org/year/2023/paper_v-full-1606.html.

### 5.4 Embedded and situated visualization

- **Willett, Jansen & Dragicevic (2017), "Embedded Data Representations."** *IEEE TVCG* 23(1). https://doi.org/10.1109/TVCG.2016.2598608.
  - Key terms: the **physical referent**; **situated** (shown near the referent) versus **embedded** (shown overlapping the referent).
  - [inference] Under these definitions, marks rising from trays would be embedded, and a screen-fixed D3 overlay would be non-situated.
- **White & Feiner (2009), "SiteLens."** CHI. https://dblp.org/rec/conf/chi/WhiteF09. An early, often-cited origin of "situated visualization".
- **Bressa et al. (2022), "What's the Situation with Situated Visualization?"** *IEEE TVCG* 28(1). https://doi.org/10.1109/TVCG.2021.3114835.
  - Argues that situatedness goes beyond space and proposes five perspectives: **space, time, place, activity, community**.
- **Shin et al. (2024), "The Reality of the Situation: A Survey of Situated Analytics."** *IEEE TVCG* 30(8). https://doi.org/10.1109/TVCG.2023.3285546.
- **Lee, Sedlmair & Schmalstieg (2024), "Design Patterns for Situated Visualization in Augmented Reality."** *IEEE TVCG* 30(1). https://doi.org/10.1109/TVCG.2023.3327398.
  - Presents 10 patterns drawn from 293 papers, in two groups:
    - **embedded**: glyphs, trajectories, and decals on the referent;
    - **situated views**: panels and proxies.
- **Satriadi et al. (2020), "Maps Around Me."** ISS. https://doi.org/10.1145/3427329.
  - Users placed multiple views egocentrically around themselves.
- **Caveat [inference]:** Most situated-vis literature assumes AR in the *physical* space. A browser splat is a *virtual replica* of the referent space. Whether the situated-vis framing transfers to remote viewers of a captured replica is not settled in the papers above.

### 5.5 Narrative structure and navigation

- **Segel & Heer (2010), "Narrative Visualization: Telling Stories with Data."** *IEEE TVCG* 16(6). https://doi.org/10.1109/TVCG.2010.179 (an assigned course reading).
  - Describes seven genres and the author-driven ↔ reader-driven spectrum.
  - Describes three hybrid structures: **Martini Glass**, Interactive Slideshow, and Drill-Down Story.
  - Quote: the Martini Glass "begins with an author-driven approach… Once the author's intended narrative is complete, the visualization opens up" to reader exploration.
  - [inference] "Life after death?" (a story gated by walking depth, then "Skip to explore" or free exploration) is close to a Martini Glass with a spatial stem.
- **Hullman & Diakopoulos (2011), "Visualization Rhetoric."** *IEEE TVCG* 17(12). https://doi.org/10.1109/TVCG.2011.255.
  - Framing effects of annotation, omission, and anchoring.
  - [inference] Default camera positions and paths are framing choices in this sense.
- **Hullman et al. (2013), "A Deeper Understanding of Sequence in Narrative Visualization."** *IEEE TVCG* 19(12). https://doi.org/10.1109/TVCG.2013.119.
  - Proposes a transition-cost model. Sequences with parallel structure were preferred.
- **McKenna et al. (2017), "Visual Narrative Flow."** *CGF* 36(3). https://doi.org/10.1111/cgf.13195.
  - Identifies seven flow factors: navigation input, level of control, navigation progress, story layout, role of visualization, story progression, and navigation feedback.
  - In a crowdsourced study of 240 participants, visuals and navigation feedback affected engagement. Discrete versus continuous control may not have.
- **Zhi, Ottley & Metoyer (2019), "Linking and Layout."** *CGF* 38(3). https://doi.org/10.1111/cgf.13719.
  - With 180 participants, the slideshow layout beat vertical scrolling on comprehension.
  - Two-way text↔chart linking increased engagement.
- **Boy, Détienne & Fekete (2015), "Storytelling in Information Visualizations: Does it Engage Users to Explore Data?"** CHI. https://doi.org/10.1145/2702123.2702452.
  - In three field experiments on live sites, adding an introductory story *did not* increase exploration, contrary to the authors' hypothesis.
- **Hohman, Conlen, Heer & Chau (2020), "Communicating with Interactive Articles."** *Distill*. https://distill.pub/2020/communicating-with-interactive-articles/ (an optional course reading).
- **Victor (2011), "Explorable Explanations."** http://worrydream.com/ExplorableExplanations/. An essay, not a study.
- **Yang, Dwyer, Marriott, Jenny & Goodwin (2021), "Tilt Map."** *IEEE TVCG* 27(12). https://doi.org/10.1109/TVCG.2020.3004137.
  - Tilting animates choropleth → prism map → bar chart. Prism maps were more accurate; choropleths were faster.
  - Users preferred the tilt transition over side-by-side or toggle views.
  - This is direct evidence on transitioning between 3D and 2D encodings of the same data. Compare the Life-after-death walk ↔ top-down map transition (§2.5).
- **Méndez et al. (2025), "Immersive Data-Driven Storytelling: Scoping an Emerging Field Through the Lenses of Research, Journalism, and Games."** *IEEE TVCG* 31(10). Record: https://fis.tu-dresden.de/portal/en/publications/immersive-datadriven-storytelling(f8e50bdc-0174-444f-9fe5-0a93dcab99db).html.
  - Themes include spatial embodiment of narration and "guidance vs. serendipity".
- **Egocentric vs. allocentric.**
  - The standard definition is Klatzky (1998), LNCS 1404, https://doi.org/10.1007/3-540-69342-4_1.
  - Alvin Chang uses exactly this framing for "Life after death?" (§2.3).
  - I found no vis paper that frames walkable data stories this way. That is unverified, not a confirmed gap.
- **Course reading (Week 7):** Heer & Robertson (2007), "Animated Transitions in Statistical Data Graphics", and Tversky et al. (2002), "Animation: Can it facilitate?". Both are relevant to camera moves between views.

### 5.6 Gaussian splatting: what it is and where it breaks

- **Kerbl, Kopanas, Leimkühler & Drettakis (2023), "3D Gaussian Splatting for Real-Time Radiance Field Rendering."** *ACM TOG* 42(4) (SIGGRAPH). https://doi.org/10.1145/3592433. arXiv: https://arxiv.org/abs/2308.04079.
  - **What it is:** A scene photographed from many viewpoints is represented as millions of anisotropic 3D Gaussians, each with position, covariance, opacity, and view-dependent colour (spherical harmonics). They are optimized from structure-from-motion points and rasterized in real time.
  - **Limitations the paper reports (§7.4):** artifacts "in regions where the scene is not well observed", elongated or "splotchy" Gaussians, and "popping".
  - **Later work:**
    - "floaters": semi-transparent erroneous Gaussians (e.g. https://arxiv.org/html/2503.18458v3);
    - popping attributed to global depth sorting (https://arxiv.org/html/2504.12811v2).
  - [inference] Free roaming moves the camera off the capture path, which is where these artifacts concentrate. Mixing splats with mesh marks also raises depth-sorting and compositing questions.

### 5.7 Wayfinding, overview+detail, and motion sickness

- **Darken & Sibert (1996), "Wayfinding Strategies and Behaviors in Large Virtual Worlds."** CHI. https://doi.org/10.1145/238386.238459.
  - The foundational study on maps, grids, and landmarks as wayfinding aids in virtual environments. I did not verify the specific findings from the full text.
- **Cockburn, Karlson & Bederson (2008), review of overview+detail, zooming, and focus+context interfaces.** *ACM Computing Surveys* 41(1). https://www.microsoft.com/en-us/research/wp-content/uploads/2008/01/cockburn-ComputingSurveys09.pdf.
  - Supplies the vocabulary for a minimap paired with a first-person view: overview+detail separates views spatially; zooming separates them in time.
- **LaViola (2000), "A Discussion of Cybersickness in Virtual Environments."** *SIGCHI Bulletin* 32(1). https://www.eecs.ucf.edu/~jjl/pubs/cybersick.pdf.
- **Stoffregen et al. (2008).** *Human Factors* 50(2): https://cdgr.ucsb.edu/database/motion-sickness-and-postural-sway-console-video-games.
  - 42–56% of participants reported motion sickness when playing ordinary *screen-based* console games. Simulator sickness is not limited to VR headsets.
- **Fernandes & Feiner (2016).** IEEE 3DUI. https://doi.org/10.1109/3DUI.2016.7460053.
  - Dynamically narrowing the field of view during motion reduced sickness, and most users did not notice it. This was tested in a headset; transfer to desktop is unverified.

---

## 6. Web-experience norms for 3D pieces

### 6.1 Standards and APIs

**WCAG 2.2** (https://www.w3.org/TR/WCAG22/):

| Criterion | Level | What it requires |
|---|---|---|
| 2.1.1 Keyboard | A | All functionality is operable by keyboard. |
| 2.1.2 No Keyboard Trap | A | Focus can always be moved away with the keyboard. This matters if a canvas captures keys or the pointer. |
| 2.1.4 Character Key Shortcuts | A | Single-letter shortcuts such as WASD must be possible to turn off or remap. |
| 2.2.2 Pause, Stop, Hide | A | Applies to auto-starting motion longer than 5 s. |
| 2.3.3 Animation from Interactions | AAA | "Motion animation triggered by interaction can be disabled, unless … essential." Techniques are listed at https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html. |
| 2.5.1 Pointer Gestures | A | Path-based gestures need a single-pointer alternative. |
| 2.5.7 Dragging Movements | AA, new in 2.2 | Dragging needs a single-pointer alternative. |
| 1.1.1 Non-text Content | A | Text alternatives for the canvas. |
| 4.1.3 Status Messages | AA | Status announcements, e.g. via `aria-live` (https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-live). |

**`prefers-reduced-motion`** (https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion):
- It is Baseline widely available since January 2020.
- In JS, read it with `matchMedia('(prefers-reduced-motion: reduce)')` and listen for `change`.
- "Life after death?" uses it for its loader, for the camera "flight", and for the audio visualiser (§2.7).

**Pointer Lock** (https://developer.mozilla.org/en-US/docs/Web/API/Element/requestPointerLock):
- It requires a user gesture. Listen for `pointerlockchange` and `pointerlockerror`, because the returned Promise is not supported everywhere.
- Calling it again immediately after the user exits with Esc fails.
- If you also go fullscreen, lock the pointer first.
- **Support:** caniuse (https://caniuse.com/pointerlock) shows **no support on iOS Safari or Chrome for Android**, about 36% globally. Touch input needs its own path.
- "Life after death?" does not use pointer lock at all; it uses drag-to-look (§2.4).

**WebGL context loss** (https://developer.mozilla.org/en-US/docs/Web/API/HTMLCanvasElement/webglcontextlost_event):
- Call `preventDefault()` on `webglcontextlost` to request restoration, then rebuild GPU resources on `webglcontextrestored`.
- Test it with `WEBGL_lose_context.loseContext()`.

**Browser support** (caniuse, October 2026 data):
- **WebGL2** (https://caniuse.com/webgl2): about 97% globally; iOS Safari 15+.
- **WebGPU** (https://caniuse.com/webgpu): about 89%. Chrome/Edge 113+, Chrome Android on Android 12+ with Qualcomm or ARM GPUs (https://web.dev/blog/webgpu-supported-major-browsers), iOS Safari 26+.
- Sources disagree on Firefox's default-on status, and I have not resolved it.

### 6.2 three.js and splat tooling facts

**GLTFLoader compression hooks** (https://threejs.org/docs/pages/GLTFLoader.html):
- `setDRACOLoader` for Draco-compressed meshes
- `setKTX2Loader` for KTX2/Basis textures
- `setMeshoptDecoder` for meshopt
- "Life after death?" ships uncompressed GLBs (§2.2).

**`THREE.LoadingManager`** provides `onStart`, `onProgress(url, loaded, total)`, `onLoad`, and `onError`. These signatures are from general knowledge; the docs page did not render for my fetch.

**Pixel ratio:** "Life after death?" caps it with `Math.min(devicePixelRatio, 2)` [verified in its code]. Fill cost grows roughly with the square of the ratio [inference / general knowledge].

**Splat file formats:**
- **`.spz`** (Niantic, MIT): https://github.com/nianticlabs/spz. The vendor claims it is about 10× smaller than PLY.
- **`.sog`** (PlayCanvas): https://developer.playcanvas.com/user-manual/gaussian-splatting/formats/sog/. Lossy, "typically ~15–20× smaller than PLY", built with `splat-transform`, with a streamed-LOD variant.
- **Khronos glTF** has added Gaussian-splat extensions, including SPZ compression (secondary report: https://digitalproduction.com/2025/09/02/3d-gaussian-splats-officially-added-to-gltf-standard/).

Renderer status (Spark, others) is covered in §4.4.

### 6.3 How newsrooms handle 3D: loading, mobile, onboarding

**Archie Tse (NYT), Malofiej 2016, "Why We Are Doing Fewer Interactives"** (slides: https://github.com/archietse/malofiej-2016). Verbatim:
- "Readers just want to scroll."
- "If you make the reader click or do anything other than scroll, something spectacular has to happen."
- "If you make a tooltip or rollover, assume no one will ever see it."
- "Getting it to work on all platforms is expensive."

The widely quoted "85% ignore" figure is *not* in the slide text.

**NZZ asylum-centre splat piece**, per a third-party build write-up (https://radiancefields.com/nzz-team-details-how-it-built-gaussian-splats-of-a-restricted-asylum-center-on-samos) [source]:
- Stack: Spark + three.js + Svelte, with SOG compression.
- A device check at startup requires 60 fps and 8 Mbps; devices that fail get a scroll-synced video.
- Custom shaders were too slow on mobile, so it uses 2D overlays locked to the viewport.
- Navigation is guided scrollytelling only, with camera steps defined in editable JSON.

**NYT R&D photogrammetry**, per a vendor-hosted copy (https://capturingreality.com/nytimes-article-realitycapture) [source]:
- Scroll position drives a GSAP camera path.
- The model is about 1M triangles with six 2K textures and Draco compression.

**"Life after death?"** (§2) is the counter-example: free-ish first-person walking, the same assets on all devices, an inline pre-JS loader, device-specific control hints, and no WebGL fallback.

### 6.4 Game and VR conventions that bear on desktop first-person web pieces

**Game Accessibility Guidelines** (https://gameaccessibilityguidelines.com/full-list/):
- "Allow controls to be remapped / reconfigured"
- "Include interactive tutorials"
- "Indicate / allow reminder of controls during gameplay"
- allow field-of-view adjustment
- "Avoid any sudden unexpected movement or events"

**Meta locomotion best practices**, written for headsets (https://developers.meta.com/horizon/design/locomotion-best-practices/):
- Constant velocity is more comfortable than acceleration, because the vestibular system detects changes in motion.
- Reference speeds: walking about 1.4 m/s, running about 2.8 m/s.
- Vignettes reduce vection.
- A stable frame rate is essential.
- Offer a comfort mode.
- Applying these to desktop is an extrapolation [inference].

**What "Life after death?" does here** [verified, §2.4]:
- control hints are staged one at a time per story beat and rewritten for touch devices;
- turning eases in and out;
- no WASD or pointer lock;
- the camera only flies when the user asks, and snaps instead under reduced motion.

---

## 7. Open questions I could not resolve

1. **Grading rubric for the final project.** None is published on the course site. Canvas, Slack, and Ed are not accessible to me. Ask staff:
   - how the 40% is split;
   - whether a 3D scene, minimap, or in-scene marks count toward "three substantially different interactive charts";
   - whether novelty of medium is credited, given the research-project track is commented out (§1.6).
2. **Design-review logistics** (Nov 30 / Dec 2): slot sign-up, length, and format are "to be posted".
3. **Final-video and hosting specifics:** file format, where to upload, and whether graders need it to run on a particular browser or device.
4. **Whether the course will expect a written methods/design-rationale document.** The live spec requires only code, a link, and video. The commented-out writeup template (Intro/Methods/Results/Discussion) suggests it was required in past offerings. The AI-use disclosure ("note in the description that AI was used") implies *some* "description" accompanies the submission.
5. **"Life after death?" final source.** The public repo is a pre-publication snapshot (2026-09-29). The live bundle differs (clothed models, likely more copy and fixes). Claims in §2 that rely on repo code were checked against the live bundle where possible, but not exhaustively.
6. **Real-device performance** of "Life after death?" on phones: I only ran viewport and touch emulation.
7. **Reuters, FT, BBC, SCMP, Bloomberg, El País, Le Monde, and Google Arts & Culture** splat or photogrammetry pieces, 2022–2026. Searches found none that qualify. reuters.com and nytimes.com could not be searched directly by the tools. A manual check is worthwhile.
8. **The Washington Post Uvalde/Robb Elementary 3D reconstruction** could not be located. WaPo's Notre-Dame 2024 piece is photo and video only (https://www.washingtonpost.com/world/interactive/2024/notre-dame-cathedral-before-and-after/).
9. **Firefox WebGPU default status**: caniuse and web.dev disagree.
10. **Literature details** I could not confirm from full text:
    - the channel rankings in Whitlock et al. 2020;
    - the specific findings of Darken & Sibert 1996;
    - DOIs for SiteLens and LaViola 2000;
    - whether any vis paper explicitly frames walkable stories as egocentric vs. allocentric.

---

### Appendix: local artifacts (scratchpad, not in repo)

All paths below are under `/private/tmp/claude-501/-Users-zanestjohn-Documents-GitHub-cs448b-final-project/da940de4-c6f3-47e3-8390-aeabcdf2df4a/scratchpad/general-research/`.

- `course/`: raw HTML and text of the final-project page, the course home, A3, and project suggestions.
- `pudding/lifeafter-*.png`: screenshots:
  - desktop: load, after door, walking, chart beat, explore mode;
  - mobile: load, after door;
  - no-WebGL.
- `pudding/lifeafter-dl/`: live HTML, JS bundles, CSS, `people.json`, `height26.csv`.
- `pudding/lifeafter-repo/`: selected source files from github.com/the-pudding/lifeafter.
- `pudding/newsletter-lifeafter.html.txt`: the author's behind-the-scenes post.
- `priorart/`: downloads from the prior-art pass.
