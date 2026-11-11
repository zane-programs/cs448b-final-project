# 05: What "Life after death?" lets a reader see and do, and whether our framework can do the same

This report has two parts. The first is a reader-side inventory: every distinct thing The Pudding's
"Life after death?" (https://pudding.cool/2026/10/lifeafter/, Alvin Chang, October 2026) shows a
reader or lets a reader do. The second part checks each item against the web app's framework in
`src/`. It lists capabilities of the medium only. It does not suggest what this project's
visualization should show or look like.

Report 01 §2 already covers how the piece is built (stack, assets, performance). This report does not
repeat that. Where I rely on report 01 instead of my own observation, the claim is labelled [source].

> **What happened after this report (2026-11-10).** The report describes the framework as it was
> when the piece was examined. Four of the gaps it found were closed the same day: G1 (a scene's
> free layer, `Scene.layer()`), G2 (`Scene.label()` takes a function, so a label can follow a
> moving thing), G3 (the view hands the keyboard back to the scene after a click on a panel
> control) and G7 (a scroll step's content is HTML). Zane decided to leave the other three for
> now: G4 (an overhead camera), G5 (a second live view) and G6 (crowds of animated figures). They
> are capabilities to add if the design comes to need them.

## How I examined the piece

- **Date:** 2026-11-10 (Pacific time).
- **Browser:** headless Chromium, driven through Playwright. Each pass used a fresh profile with no
  cookies.
- **Desktop pass:** 1440 × 900 viewport, mouse and keyboard.
  - I went from first load to the very end of the room, then walked back.
  - Inputs used: mouse wheel, held ↑ and ↓ keys, mouse drag, clicks on doors, people, the minimap and
    every button, hover over doors, people and the legend, the Space key, Tab, Escape, the variable
    dropdown, and both wave buttons.
- **Reduced-motion pass:** the same viewport with `prefers-reduced-motion: reduce` emulated. I loaded
  the page, entered a door, walked, and pressed Space.
- **Phone pass:** 390 × 844 viewport, emulated as an iPhone 15 with touch (device pixel ratio 3, no
  hover).
  - Gestures: taps, and vertical and horizontal swipes sent as real touch events through the Chrome
    DevTools protocol.
  - I reached the fifth chart beat (age 29), opened a person's details, and opened the overhead map.
  - I did not walk to the end of the room on the phone.
- **Evidence:** at each state I took a screenshot and read the DOM from inside the page: position,
  z-index, pointer-events, overflow, scroll sizes, ARIA attributes, and `document.elementFromPoint`
  to tell HTML from canvas drawing. Screenshots are outside the repository, in
  `~/.claude/jobs/74cc68ec/tmp/pudding/`:
  - `d*.png`: desktop
  - `walk-*.png`: the desktop walk
  - `r*.png`: reduced motion
  - `p*.png`: phone
  - `sheet-*.png`: contact sheets
- **Limits:**
  - Headless audio is not audible. I verified that audio *plays* (the `<audio>` element's `paused`
    flag and `currentTime`) but did not hear it.
  - The first forward walk ran faster than my sampling, so I skipped some beats. I caught them on the
    walk back. I did not record every beat's wording, because the inventory is about kinds of things,
    not copy.
  - I did not test a real screen reader. The accessibility claims come from the DOM.

Labels:
- **[verified]**: I saw it on the live page on 2026-11-10.
- **[source]**: report 01, or the piece's code as quoted there.
- **[inference]**: my reading of what I saw.

Terms used below:
- **Overlay:** HTML or SVG laid over the 3D canvas.
- **Beat:** one unit of the story's narration.
- **aria-live region:** an element whose text changes are read aloud by screen readers.
- **sr-only:** text hidden visually but present for screen readers.
- **PiP** ("picture in picture"): a small live view inside a larger one.
- **Join:** D3's `selection.data(...).join(...)`.

## Part 1: Feature inventory

### Overall structure

**F1. One full-window 3D view; the page itself never scrolls.**
- `document.scrollHeight` equals the viewport height (900) [verified].
- The WebGL canvas fills the window, and every other visible thing is HTML positioned absolutely
  over it [verified].
- The z-order, bottom to top [verified]:

  | z-index | What sits there |
  |---|---|
  | 0 | WebGL canvas |
  | 4 | "speed-lines" canvas |
  | 5 | minimap canvas |
  | 9 | decade flash |
  | 10 | legend panel and story overlay |
  | 12 | light message |
  | 30 | buttons |
  | 40 | full-screen "mode veil" |
  | 999999 | two `position: fixed` side drawers |

**F2. Loading screen.**
- An inline loader with "loading…" and an animated squiggle covers the dimmed door scene before the
  scripts finish [verified, `r01-preboot.png`].
- After that, a "Loading people…" image and status text appear (`role="status"`) [verified in the
  accessibility snapshot].
- The loader paints before any JS runs and has a reduced-motion variant [source].

**F3. An intro scene inside the 3D world.**
- The title is drawn in the scene as neon signs: "The Pudding", "life after death?", "by alvin
  chang".
- Below it are three coloured doors labelled no, not sure and yes, and a "CLICK ON A DOOR" hint
  [verified, `d01-load.png`].
- Hovering a door makes its neon word glow brighter and the cursor becomes a pointer [verified,
  `d02-hover-door.png`].

**F4. The reader's choice sets a branch, followed by an automatic walk.**
- Clicking a door walks the camera through it into the room without further input [verified,
  `d05-door-*.png`].
- An aria-live region announces "Walking through the Unsure door, into the room among the youngest
  adults." [verified]
- The first narration beat is specific to the door: "You're among people who are unsure…"
  [verified].
- On the phone, walking backward past the start returned me to the door scene [verified,
  `p03-now.png`].

**F5. Narration and music (sound).**
- "Turn on narration (recommended)" is a button under the doors with a small equaliser icon
  [verified].
- Clicking it started `Sunday.mp3` (music). After a door was chosen, a per-beat narration file
  (`unsure1.mp3`) played [verified by `<audio>` state].
- The button then reads "Turn off narration and music" [verified].
- Several narration files returned 404 during my session (`14.mp3`, `17-5.mp3`, `20.mp3`, `23.mp3`)
  [verified, console].

**F6. Words highlighted as they are spoken.**
- Each narration word is its own `<span class="nw">`. Spoken words gain `is-said`, and the current
  word gains `is-spoken` [verified, DOM].
- On screen, words already spoken are bright and the rest are dim [verified, `d05-door-2000.png`].

**F7. Corner controls.**
- A music toggle (speaker icon plus a live equaliser) and an "INFO" button sit at the top right
  (z 30, `pointer-events: auto`) [verified].
- On the phone they become icon-only square buttons [verified].

**F8. "About this piece" drawer (credits and method note).**
- A 380 px `position: fixed` panel slides in from the right over the scene. It has `role="dialog"`
  and an aria-label, and it takes focus when it opens [verified, `d03-info.png`].
- It has its own scroll (`overflow-y: scroll`) and a sticky "Close panel ×" button. Escape closes it
  [verified].
- Content [verified]:
  - the credit;
  - the data sources, with links;
  - the sample size (1,500 of about 130,000 respondents);
  - a caveat ("Percentages are included in the charts, but what drives the findings… is the broad
    comparisons and the direction of change");
  - a contextual note on worldwide trends;
  - the music credits;
  - a newsletter link.

### Text over the 3D view

**F9. Narration caption.**
- A 600 px block, docked bottom-centre over the canvas, with no background of its own. A darker band
  across the bottom of the scene keeps it readable [verified, `story-overlay`, bottom 10 px,
  z 10].
- Keywords are inline spans with a background in that answer's colour, so the narration doubles as
  the colour legend: "unsure" in purple, "don't believe" in magenta, "believe" in amber [verified].
- On the phone it becomes a bottom sheet across the full width [verified, `p02-door.png`].

**F10. Control hints, introduced one at a time and worded for the device.**
- Each hint is an italic caps line with a key or gesture icon, centred above the caption [verified].
- The sequence on desktop [verified]:
  1. "SCROLL OR ARROW KEYS TO WALK"
  2. "DRAG OR ARROW KEYS TO TURN"
  3. "CLICK ON A PERSON TO SEE DETAILS"
  4. "CLICK THE MINIMAP OR SPACEBAR" (with a SPACE key icon)
- The phone wording [verified]: "TAP ON A DOOR", "SWIPE TO WALK", "DRAG TO TURN", "TAP THE MINIMAP".
- The device check is `(hover: hover) and (pointer: fine)`, which was false on the phone emulation
  [verified].

**F11. The story advances with the reader's position.**
- Walking forward (deeper into the room = older ages) changes the beat [verified].
- Walking back rewinds through the same beats in reverse [verified, walk-back log].
- There is no page scroll and no step counter. The only "where am I" indicators are the minimap's
  "Age NN" label and the decade flash.
- An aria-live region says "Now among ages 70 to 79." [verified]

**F12. Decade flash.**
- Large, spaced, centred text such as "AGES 30 TO 39" appears mid-screen as the reader crosses into
  a new decade, then fades [verified, `decade-flash`, z 9, `pointer-events: none`, about 520 × 80
  px].

**F13. Speed-lines layer.**
- A full-size second `<canvas class="speed-lines">` sits over the WebGL canvas with
  `pointer-events: none` [verified element].
- Faint diagonal streaks are visible in screenshots taken while moving. That it draws motion streaks
  is [inference].

### Charts and infographics

**F14. Line charts in place of the narration.**
- At chart beats, the bottom overlay swaps the narration for a `<figure class="story-chart">`
  [verified] containing:
  - a `<figcaption>` title, and sometimes a subtitle;
  - an HTML legend of coloured dots;
  - a hand-made `<svg>` (590 × 132 on desktop) of paths, circles and text;
  - percentage labels at both ends of each line;
  - age-bucket ticks ("18–29 … 70+").
- The `<svg>` is `aria-hidden="true"`, and a `<p class="sr-only">` describes the chart in words
  [verified].
- I saw at least eight such charts with one to three series each [verified, walk screenshots].
- There are no tooltips or hover on the charts [verified: I hovered with no effect].

**F15. "You are here" rule on the chart.**
- Each chart has a vertical line at the reader's age bucket [verified: at the 70+ tick while I stood
  at ages 73–79; at the 18–29/30s boundary at age 29 on the phone].
- That it tracks the reader's age continuously is [source]. Within one bucket I did not see it move.

**F16. Charts re-laid out for the phone.**
- On the phone the chart `<svg>` is 249 px wide instead of 590, and the x axis shows fewer labels
  (18–29, 40s, 60s) [verified, `sheet-phone-b.png`]. The text is the same size, not scaled down
  [verified].

**F17. Minimap.**
- A 240 × 472 `<canvas>` at the bottom right, dark purple with a light border [verified]. It shows:
  - a dot plot of every respondent (x = No / Unsure / Yes column, y = age 20–80+, with gridlines and
    labels);
  - a white dot for the reader;
  - a translucent view cone showing which way they face;
  - an "Age NN" label.
- It is hidden for the opening beats and appears with the "Here in the front are younger people"
  beat [verified].
- Dot colours follow the current colour variable (F18) [verified].
- It rotates its cone as the reader turns [verified, `d10-drag-look.png`].
- It has `role="button"`, `tabindex="0"` and `aria-label="Open the overhead map"` [verified].

**F18. Colour legend that follows the story.**
- At the top left: a bold variable title and a row of coloured category chips, for example
  "Belief in Life After Death: No / Unsure / Yes" [verified].
- The variable changes with the beat [verified]: "Changed Their Afterlife Answer", "Religious
  Affiliation", "Bothered by the Biggest Threat to Your Life", "How Often You Attend Religious
  Services", "How Often You Felt Down…".
- In explore mode the title becomes a `<select>`. A continuous variable gets a 0–10 gradient bar
  instead of chips [verified, `sheet-var.png`].

**F19. Infographic revealed by hovering the legend.**
- Hovering the legend opens "HOW EACH GROUP ANSWERED": one 100 % stacked bar per answer column (No,
  Unsure, Yes), with percentage labels [verified, `d23-legend-hover.png`].
- It is made of HTML `<div>`s and `<span>`s, not SVG [verified].
- Hovering or clicking one chip did not highlight anything in the crowd [verified].

**F20. Recolouring the 3D crowd.**
- Changing the variable (by beat, or by the dropdown in explore mode) recolours every figure with a
  short cross-fade, about half a second [verified, frames at 100 / 500 / 1500 ms].

### The 3D world and what is attached to it

**F21. 1,500 animated human figures.**
- Toon-shaded figures stand in three colour zones, and they walk and idle [verified visually].
- The room's left–right axis is the answer and its depth is age [source, report 01 §2.3].

**F22. Information cards pinned above nearby people.**
- Monospace cards (age, sex, marital status; country and ethnicity; religion; the current variable's
  answer in its colour) float above one to four nearby figures. A thin leader line runs down to each
  figure [verified].
- They are drawn **inside the WebGL canvas**, not as HTML: `elementFromPoint` on a card returns the
  canvas [verified].
- They shrink with distance, can overlap one another, and sit underneath HTML overlays such as the
  legend [verified].
- The answer line updates when the variable changes, e.g. "3 of 10" [verified].
- In explore mode more cards appear [verified]. On the phone the cards are drawn proportionally
  larger [verified].

**F23. Hover a person.**
- The figure brightens, its card stays, and the cursor becomes a pointer [verified,
  `d11-hover-person.png`].

**F24. Click a person to open a scrollable details drawer.**
- A drawer slides in from the left: 380 px wide on desktop, full-screen (390 px) on the phone, with
  `role="dialog"` and an aria-label [verified]. When closed it is `inert` [verified]. Focus moves
  into it when it opens [verified]. It contains [verified]:
  - a sticky "Close panel ×";
  - "2022-23 / 2024" wave buttons;
  - a generated prose summary of the person;
  - about 90 attributes in titled groups ("Demographics & Background", "Religion & Spirituality",
    …), with a small dot for a missing value.
- It scrolls on its own: content height 5,133 px against a 900 px window. The mouse wheel over it
  scrolled it (scrollTop 0 → 2000) and did not move the walker [verified].
- Switching waves re-renders the text and resets the scroll to the top [verified].
- Escape closes it, and focus returns to `<body>` [verified].

**F25. Wave toggle: the crowd physically rearranges.**
- Switching between "2022-23" and "2024" (in the drawer, or under the legend in explore mode) makes
  figures walk to their new positions over several seconds. The minimap dots move with them
  [verified, `sheet-wave.png`].

### Navigation, camera, modes

**F26. Movement inputs.**
- Desktop [verified]: the mouse wheel walks forward and back; ↑ and ↓ walk; ← and → turn; a mouse
  drag looks around.
- Phone [verified]: a vertical swipe walks (dragging the finger down moved forward, up moved back); a
  horizontal swipe turns.
- Pitch is clamped to ±60°. A right-drag changes eye height. Turning eases in and out [source].

**F27. Keyboard focus and order.**
- The WebGL canvas is not focusable. Walking keys work from anywhere on the page, including right
  after clicking a button [verified].
- The Tab order in explore mode [verified]:
  1. the variable `<select>`
  2. the 2022-23 button
  3. the 2024 button
  4. the minimap
  5. "Return to story"
  6. "Mute music"
  7. "About this piece"
  8. `<body>`
  9. "Skip to main content"
- All of these show a 2 px solid focus outline [verified].
- The `<select>` has no accessible name of its own (it reads as its first options) [verified].
- After pressing → and then Enter, no details drawer opened [verified]. Report 01 says arrow keys
  can cycle the selection in explore mode [source]. I could not confirm it.

**F28. Overhead map mode.**
- Space, or a click on the minimap, starts a three-part transition [verified, `sheet-space.png`]:
  1. the camera flies up and back above the crowd;
  2. the bodies fade out;
  3. the minimap grows into a centred 449 × 739 chart over the dark aerial view.
- "Skip to explore" becomes "Return to walk mode" [verified].
- There is a full-screen `mode-veil` layer (z 40) for these changes [verified element].

**F29. Live preview of the walking view.**
- In map mode, a 200 × 150 button at the bottom right shows the first-person view, and it changes as
  the reader moves. Clicking it returns to walking [verified, `d19`/`d20`, `aria-label="Return to
  walk mode"`].

**F30. Teleport by dragging yourself on the map.**
- In map mode the reader's dot shows a `grab` cursor. Dragging it from age 79 to 50 moved the reader
  there [verified, `sheet-mapdrag.png`].
- The legend variable and, after returning to walk mode, the narration and chart switched to the
  beat for that age [verified].
- The aria-live position text did not update after the teleport [verified].

**F31. Reduced motion.**
- With reduced motion emulated, Space faded to a dark veil instead of flying [verified,
  `sheet-rm.png`].
- At that early beat the overhead mode showed only the empty dark field and the preview button. The
  map had not been introduced yet [verified, one observation].
- The loader also has a reduced-motion variant [source].

**F32. Story mode and explore mode.**
- A "Skip to explore" button (bottom right) is present from the first beat. In explore mode it
  becomes "Return to story" [verified].
- Explore mode removes the narration and shows [verified]:
  - a `<select>` of 96 survey variables in 12 `<optgroup>`s;
  - the wave buttons under the legend;
  - more people cards.
- Returning to the story resumes at the beat for the reader's current position [verified].

**F33. The ending.**
- The last beats are about walking "to the light". A final hint reads "KEEP WALKING, OR TURN AROUND
  AND EXPLORE" with an EXPLORE button [verified].
- Walking into the light turns the whole screen pale. A centred monospace message, "Hi, it's good to
  see you. But you can't go in here right now.", appears (`role="status"`, z 12,
  `pointer-events: none`) [verified, `d08-light-later.png`].
- Everything except the music and Info buttons is hidden [verified].
- Walking back brings the story and its overlays back [verified].

### Accessibility, devices, robustness

**F34. What a screen reader gets.**
- A "Skip to main content" link [verified].
- Two `aria-live="polite"` regions: one mirrors the narration text, one announces position and door
  [verified]. There is also a `role="status"` light message and SvelteKit's assertive route
  announcer [verified].
- An sr-only description for each chart, with the `<svg>` hidden [verified].
- Labelled dialogs that are `inert` when closed [verified].
- The 3D scene, the people cards and the minimap have no text alternative beyond these [verified:
  they are canvas].

**F35. Phone layout.**
- The narration or chart and the minimap share the bottom of the screen side by side: text on the
  left, a 113 × 223 minimap on the right [verified, `sheet-phone-b.png`].
- The legend stays at the top left. The corner buttons are icon-only. The hints are reworded (F10).
  The cards are larger. The drawers go full-screen [verified].

**F36. Orientation cues in the space itself.**
- A glowing light at the far end of the room, rows of lamps along both walls converging on it, fog
  that dims distant figures, and the three zone colours that the copy and minimap repeat [verified
  visually; intent per source].

**F37. Without WebGL.**
- The page stays on "loading…" forever with no message [source, report 01 §2.7]. I did not
  re-test it.

## Part 2: The framework against the inventory

### What I read

- `docs/architecture.md` and `CLAUDE.md`.
- `src/pages/` (Page, HallPage, DemoArticle) and `src/scenes/` (Scene, DemoScene).
- `src/elements/` (BaseElement, Element2D, Element3D, ScrollSteps, DemoBarChart, DemoBars3D).
- In `src/engine/`: SceneView, Overlay, Navigation, reduced-motion. I also read the parts of
  navigation-math, Renderer and SceneNode that set limits.
- `src/styles/` (base.css, overlay.css, article.css).

### The constraints that decide most verdicts

These come from the code [verified by reading it].

- **What a Scene can draw on.** A Scene reaches the screen only through two methods:
  - `this.panel(slot)`: one of four grid cells, top, left, right or bottom.
  - `this.label(point)`: an HTML `<div>` kept over a **fixed** point in the room.

  `Scene.stage` and `SceneView.overlay` are private. So a scene has no layer it can place freely
  (centre of the screen, full cover, a corner of its own choosing).
- **What a Page can draw on.** A Page can. `SceneView.root` is public, and `.scene-view` is
  `position: relative; isolation: isolate`. A page can append an absolutely positioned element there
  and give it a z-index. The overlay layers use 1 (labels), 2 (panels) and 3 (loading, enter and
  error panels). A page can also put `position: fixed` elements on its own root.
- **Panels** (`overlay.css`):
  - Each is `pointer-events: auto; overflow: auto`, so a panel can scroll its own content.
  - Each has a background, 8 px radius, padding and margin by default.
  - The side panels are at most `min(22rem, 30cqw)` wide and no taller than the middle row.
  - The top and bottom panels span the full width, at most 30 % of the view's height.
  - An empty panel is `display: none`.
  - In a view narrower than 720 px (a container query, so it measures the view's box, not the
    window), all four panels stack along the bottom edge, each at most 25 % of the height.
  - All of this is plain CSS a stylesheet can override.
- **Labels** (`Overlay.ts`):
  - Each label is positioned every frame by writing `transform` only, with its bottom centre on the
    point.
  - It is hidden only when the point is behind the camera or more than `LABEL_MAX_DISTANCE` = 12 m
    away (a module constant).
  - It does not scale with distance and is never hidden by the scan.
  - Labels sit in `.ov-world` (z 1, `overflow: hidden`), below the panels.
  - `Overlay.label()` takes a *function* that returns the point each frame, but `Scene.label()`
    passes it a fixed `Vec3`.
- **Input** (`Navigation.ts`):
  - Keys, wheel and touch are taken **only while the canvas has focus**.
  - Escape blurs the canvas.
  - The wheel walks only when focused, and then calls `preventDefault`.
  - Touch is a virtual stick: the finger's offset from where it touched down sets speed.
  - The camera height is always `manifest.nav.eyeHeight`. `Pose` has no height, and pitch is clamped
    to ±60° everywhere, including `flyTo`.
- **Elements:**
  - `Element2D` defaults to an `<svg>` with a fixed `viewBox`, so it scales the whole drawing, text
    included, to its box.
  - `ScrollSteps.render()` writes each step with `.text()`.
  - `SceneNode`'s `model` tag is a static `model.clone()`: no skeleton and no animation clips.
  - Every scene node is one three.js object, which `docs/architecture.md` says suits "dozens or a few
    hundred marks".
- **Reduced motion:** `installReducedMotion` zeroes every d3 transition's duration and delay, and
  `flyTo` uses a d3 transition, so it becomes a cut.

### Verdicts

- **Covered:** the framework does it today and a demo shows it.
- **Writable:** nothing is missing; plain D3 or CSS inside the existing classes would do it, but no
  example shows it.
- **Gap:** the framework itself prevents it or forces a workaround. G1–G7 are listed after the
  table.

| # | Feature | Verdict | Reason |
|---|---|---|---|
| F1 | Full-window 3D view, page does not scroll | Covered | `HallPage` is one `SceneView` filling the window (`.hall-page { height: 100% }`). |
| F2 | Loading screen | Covered | `index.html` shows a static "Loading…" until `Page`'s constructor clears it, then `SceneView.show()` shows a loading panel whose text reports each stage. An animated squiggle would be CSS in `index.html`. |
| F3 | Intro scene with hoverable 3D objects | Writable | Use `new SceneView(…, { enterPanel: false })` and draw the objects as an `Element3D` whose join listens for `pointerenter` and `click`. `ScenePointer` already sets the pointer cursor over nodes with listeners. Title text goes in `this.panel("top")` or a `label()`. |
| F4 | Choice, then an automatic walk, with an announcement | Writable | The click handler sets a state field and calls `this.nav.flyTo(viewId)`, as `DemoArticle.goTo()` does. The announcement is a `<div aria-live="polite">` appended to a panel and filled in `draw()`. |
| F5 | Narration and music | Writable | `new Audio(url)` in the Page or Scene; play and pause from button handlers. The framework has no sound code and does not need any. |
| F6 | Word-by-word highlight | Writable | A join of `<span>` words in a panel; an `<audio>` `timeupdate` listener sets a "current word" field and calls `draw()`, which sets `classed("said", …)`. |
| F7 | Corner buttons | Covered | `DemoScene` puts a `<button>` in `this.panel("top")`. Right-aligning it is CSS on the panel. |
| F8 | About drawer (credits, method, scrollable, dialog) | Writable | A Page appends a `position: fixed` drawer to `this.root` with `role="dialog"`, `overflow: auto` and a sticky close button: page-level HTML outside the view. Focus handling is `node.focus()` and the `inert` attribute. |
| F9 | Narration caption with coloured keywords | Writable | A join of paragraphs or spans in `this.panel("bottom")`. Centring it at 600 px wide with no panel background is CSS (`--ov-panel-bg`, `max-width`). In article flow it is an ordinary paragraph; inside `ScrollSteps` see G7. |
| F10 | Staged, device-specific hints | Writable | A per-beat state field; `matchMedia("(hover: hover) and (pointer: fine)")` picks the wording. `SceneView`'s built-in enter panel has fixed keyboard-only wording ("Walk with W A S D…"), so a touch-aware intro needs `enterPanel: false`. |
| F11 | Story tied to position, rewinds when walking back | Writable | `this.nav.on("zone", …)` fires when the reader enters an anchor's trigger. For continuous position, read `this.nav.pose` in `tick()` and call `draw()` only when the derived beat changes. No demo uses zones or `tick()` yet. |
| F12 | Centred decade flash | Gap (G1) | A scene can only reach the four grid cells and fixed-point labels; none of them is the middle of the screen. A Page could do it through `view.root`. |
| F13 | Speed-lines layer over the 3D | Gap (G1) | Needs a full-cover, `pointer-events: none` layer updated from `tick()`, which a Scene cannot create. |
| F14 | Line charts with caption, legend and sr-only text over the 3D | Covered | `DemoScene` puts `DemoBarChart`, an ordinary D3 SVG join, in `this.panel("right")`. Any D3 chart works the same way, and `Element2D({ tag: "div" })` gives a figure with HTML caption and legend. `.ov-sr-only` exists for the description. |
| F15 | "You are here" rule linked to position | Writable | The scene derives the reader's bucket from `nav.pose` or a zone, puts it in the rows, and the chart joins one `<line>` from it. |
| F16 | Chart re-laid out at phone width | Writable | `Element2D`'s fixed `viewBox` scales text down with the drawing (590 → 249 px would leave text at 42 % size). To re-lay out like the Pudding, read the panel's width with a `ResizeObserver` into a state field, pass it in the data, and set the `viewBox` and tick count in `render()`. |
| F17 | Minimap with reader dot, view cone and age | Writable | An `Element2D` in a panel. Join the dots once in `draw()`; move only the reader marker from `nav.pose` in `tick()`. Its phone placement beside the text means overriding the `@container ov (width < 720px)` grid in CSS. |
| F18 | Legend that follows the beat, chips or gradient | Writable | `Element2D({ tag: "div" })` in `panel("top")` or `panel("left")`, joined on the current variable's categories, or a `<linearGradient>` for a continuous one. |
| F19 | Legend hover reveals stacked bars | Writable | The legend emits `"hover"`; the scene sets a field; `draw()` renders a second element, or `display: none`. |
| F20 | Recolour 3D marks with a cross-fade | Writable | `color` is a transitionable scene-node attribute (architecture.md table). `DemoBars3D` sets `color` but does not transition it; `.transition().attr("color", …)` would. |
| F21 | 1,500 walking human figures | Gap (G6) | `model` is a static `clone()` with no skeleton or animation mixer, and one three.js object per node is documented as fine for a few hundred, not thousands. |
| F22 | Cards above nearby people, with leader lines, content following the variable | Gap (G2) | `this.label(point)` gives an HTML card at a **fixed** point, with any content including an `Element2D`, and a leader line is a CSS `::after`. But `Scene.label()` cannot follow a moving mark, although `Overlay.label()` can. Showing the 1–4 nearest is writable with per-datum `label()` and `remove()` calls. Shrinking with distance needs a child element, because Overlay overwrites the label's own `transform` every frame. |
| F23 | Hover highlight and pointer cursor on a 3D mark | Covered | `DemoBars3D` emits `"hover"` on `pointerenter`, `DemoScene.highlight()` redraws, and `ScenePointer` sets `cursor: pointer`. |
| F24 | Click opens a scrollable details drawer; the wheel scrolls it | Writable | `.ov-panel` is `overflow: auto`. The wheel listener is on the canvas only, so the wheel over a panel scrolls the panel (as in the Pudding). On desktop the left panel works, though it sits between the top and bottom rows rather than full height. A full-height or phone full-screen drawer needs a CSS override, or a Page-level fixed drawer as in F8. Nothing shows a long scrolling panel yet. |
| F25 | Wave toggle: marks move to new places with transitions | Covered | `DemoScene.reseed()` changes the rows and `DemoBars3D` transitions `x` and `height` (the "New numbers" button). Walking animation of the figures is G6. |
| F26 | Wheel, arrows, drag, touch | Covered | `Navigation`: the wheel walks; ↑/↓ walk; ←/→ turn; W A S D also strafe; drag looks around; touch is a virtual stick (vertical walks, horizontal turns). Pitch ±60°, the same as the Pudding. |
| F27 | Keys keep working after the reader uses an overlay control | Gap (G3) | `Navigation` takes keys only while the canvas has focus. A click on any panel button or `<select>` moves focus there, and walking stops until the reader clicks the scene again. The canvas is private to `SceneView`, so a handler cannot hand focus back. |
| F28 | Overhead map mode (camera flies up, map over the view) | Gap (G4, G1) | The camera's height is always `manifest.nav.eyeHeight`, `Pose` has no height, and `clampPitch` limits even `flyTo` to ±60°, so no aerial camera is possible (G4). The large centred map and the full-screen veil need a free layer (G1). |
| F29 | Live first-person preview in map mode | Gap (G5) | A `SceneView` has one camera and one canvas; a second view of the same space would load it twice. |
| F30 | Drag yourself on the map to teleport | Writable | `d3.drag()` on the marker in the minimap element emits a target, and the scene calls `this.nav.flyTo(pose, 0)` (or with a duration). |
| F31 | Reduced motion | Covered | `installReducedMotion()` zeroes every d3 transition, 2D and 3D, and `flyTo` becomes a cut. A fade instead of a flight would be the same G1 layer. |
| F32 | Story or explore mode, variable dropdown | Writable | A `mode` field and a `variable` field on the scene. A `<select>` in a panel; its `change` handler sets the field and calls `draw()`. |
| F33 | Ending: full-screen message, other overlays hidden | Gap (G1) | Hiding panels is `draw()` rendering empty data (empty panels vanish). The full-screen pale layer with centred text has no place a scene can draw it. |
| F34 | Screen-reader support (skip link, live regions, chart descriptions, dialogs) | Writable | Panels are plain DOM; `.ov-sr-only` exists; an `aria-live` div, a skip link on the Page and `role="dialog"` are ordinary attributes. `SceneView`'s own panels already use `role="status"`. |
| F35 | Phone layout | Covered | The `@container ov (width < 720px)` rule moves the panels into a bottom sheet, and `Renderer` widens the field of view in portrait (75° against 60°). The Pudding's exact arrangement (text beside minimap) is a CSS override. |
| F36 | Orientation cues in the space (lights, converging lines, zone colours) | Writable | Spheres, planes and boxes as an `Element3D` on anchors. Fog is not exposed to scenes, and a real scan has its own lighting. |
| F37 | Behaviour without WebGL | Covered | `SceneView.show()` checks WebGL 2 and puts a plain message on the page (`NO_WEBGL2`), where the Pudding hangs. |

**Totals:** 37 features: **10 Covered, 19 Writable, 8 Gap**. The 8 Gap rows come from 6 distinct
gaps (G1–G6). A seventh, G7, comes from the article-flow check below and does not correspond to a
Pudding feature, because the Pudding has no article flow.

### The four things you named, over the 3D view and in the article's flow

| Capability | Over the 3D view | In the article's flow |
|---|---|---|
| **Overlaid text** | **In a panel slot: Covered.** `DemoScene`'s top-panel button and right-panel chart. **Pinned to a fixed point in the room: Covered.** `this.label([x,y,z])` (the demo caption). **Following a moving thing: Gap G2.** **Anywhere else on screen (centre, full cover, a corner that is not a slot): Gap G1** for a Scene; writable from a Page through `view.root`. | **Plain text and headings: Covered** (`DemoArticle`'s paragraphs). **Text in scroll steps: Covered** for plain strings. Inline styled words, links, images or a chart inside a step: **Gap G7** (`ScrollSteps` writes `.text()`). |
| **Infographics** | **In a panel: Covered.** `DemoBarChart` in `panel("right")`. **Inside a 3D-anchored label: Writable.** `new MyChart(this.label(p))`; give the `<svg>` an explicit width, because a label is a shrink-to-fit absolute `<div>` and a `width: 100%` SVG inside it has nothing to fill. **As 3D marks: Covered.** `DemoBars3D`. | **Covered.** The figure in `DemoArticle`. A chart beside the sticky 3D view, or inside a step, is G7 for steps and Writable otherwise. |
| **Scrollable panes** | **Writable, with limits you can change in CSS.** Each panel is `overflow: auto` and `pointer-events: auto`, so it scrolls its own content and the wheel over it scrolls it rather than walking. Size limits: side panels at most `min(22rem, 30cqw)` wide and no taller than the middle row; top and bottom at most 30 % of the height; on a narrow view each panel at most 25 % of the height. A full-height drawer needs a CSS override or G1. | **Writable.** Any `<div>` with `max-height` and `overflow: auto`. One interaction to know: after the reader clicks into the sticky 3D view, the mouse wheel walks (and the page does not scroll) until Escape or a click elsewhere, by design (`Navigation.onWheel`). |
| **Arbitrary D3 charts, styled any way** | **Covered in panels.** Any D3 join on an `Element2D` root. The panel's own look (background, padding, radius, font) is the `.ov-panel` rules and `--ov-panel-*` variables, all overridable. Caveats: the default fixed `viewBox` scales text with the chart (F16); `.ov-panel:empty` hides a panel with nothing in it; pointer events reach panels and labels but not the empty overlay area, which passes through to the canvas. | **Covered.** Ordinary D3 SVG or HTML, styled by any stylesheet. |

### The gaps, from most limiting to least

**G1. A scene has no freely placed overlay layer.**
- It affects F12, F13, F28, F33, and any text or chart that is not in one of the four slots or on a
  fixed room point.
- This is the most general limit on "overlay text information anywhere" over the 3D view.
- Smallest fix: one more child of the overlay, a full-cover `.ov-free` div (`position: absolute;
  inset: 0; pointer-events: none`, with children opting back in, z between the panels and the
  modal), and a `Scene.layer()` that returns it as a selection. That is a few lines in `Overlay.ts`,
  one method in `Scene.ts` and one CSS rule.
- A Page can already do this through `SceneView.root`, so the alternative is to document that
  pattern and have scenes emit events for the page to draw.

**G2. `Scene.label()` only takes a fixed point.**
- It affects F22: a card cannot follow a mark that moves (a transitioning bar, a walking figure, a
  mark being dragged).
- `Overlay.label()` already takes a function.
- Smallest fix: let `Scene.label()` accept `Vec3 | (() => Vec3 | null)` and pass a function through.
  That is a one-line change plus its type.

**G3. Walking stops after the reader uses an overlay control.**
- It affects F27. Keys go to the canvas only while it has focus. Any button, select or link in a
  panel takes the focus, and the canvas is private.
- The Pudding keeps walking working throughout.
- Smallest fix: a public `SceneView.focus()` (a `canvas.focus({ preventScroll: true })`) that a page
  or scene handler calls after the control has done its job. An alternative is a `HallPage`-only
  option that listens for movement keys on `document` when the view fills the window.

**G4. No camera height.**
- It affects F28's aerial view and the Pudding's eye-height change: `Pose` is x, z, yaw, pitch;
  `writeCamera()` always uses `manifest.nav.eyeHeight`; and `flyTo` clamps pitch to ±60°.
- Smallest fix: an optional `y` on `Pose`, honoured by `writeCamera()` and `flyTo()`, and no pitch
  clamp inside `flyTo`. Walking input would keep the clamp and the eye height.

**G5. No second live view of the same scene.**
- It affects F29. A static snapshot is the smallest stand-in: `SceneView` reads the last frame into
  an `<img>`. `Renderer.pixelAt()` shows that reading the frame back already works for the tests.
- A live second viewport would be a larger change to `Renderer`.

**G6. Animated or very numerous figures.**
- It affects F21: `model` nodes are static clones (no skeleton or clips), and one three.js object
  per node suits a few hundred marks.
- There is no small fix. Instanced or skinned crowds would go through the `mesh` tag's
  `.property("geometry"/"material", …)` escape hatch or a dedicated element.
- This matters only if the piece wants crowds of animated figures; it is not part of the
  page/article model.

**G7. `ScrollSteps` steps are plain text.**
- `render()` calls `.text(d.text)`, which replaces a step's children, so an article step cannot
  hold inline coloured words, links, an image or a chart.
- Smallest fix: write each step with `.html(d.html)` (the copy is the author's own, not user input),
  or have `render()` call a per-step function the page passes in, so the page can join its own
  content into each step.

### Things I am unsure of

- **F13:** whether the speed-lines canvas draws motion streaks. I saw the element and faint streaks,
  not the code.
- **F15:** whether the chart's "you are here" rule moves continuously within a bucket. I saw it only
  at bucket positions.
- **F26:** keyboard selection of people in explore mode (report 01 says arrow keys cycle and Enter
  opens). In my test → turned the view and Enter did nothing. I may have needed a different state.
- **F33 on the phone:** I did not reach the end of the room on the phone.
- **G1 against the rules:** whether G1 should be closed in the framework or by a documented Page
  pattern (`view.root`) is a judgement about "less architecture". Both work.
