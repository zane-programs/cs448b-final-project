# Accessibility

The target is WCAG 2.2, level AA. This page says what the library (`lib/`) does toward it, what
is left to whoever writes a scene, how it is checked, and where it falls short.

A WebGL canvas is one opaque picture: a keyboard cannot reach what is in it and a screen reader
cannot name it. D3 on SVG does not have that problem, and D3 on a canvas does. So the library
gives back what the canvas takes away, in a way that lets a scene be written as ordinary D3.

## What the reader gets

**A start screen with choices.** Every scene opens behind a dialog with three switches. Each
starts from what the browser already says, applies at once, and is remembered for the next visit.
An "Accessibility" button on the scene reopens it.

| Choice | What it does | Starts switched on when |
|---|---|---|
| Reduce motion | Every D3 transition, and every guided camera move, becomes a cut. | the system asks for reduced motion |
| More contrast | The scan is dimmed behind marks and text; panels become solid black with white borders; the focus ring becomes yellow. | the system asks for more contrast, or forced colours are on |
| On-screen move buttons | Buttons to walk, turn, look up and down, and a list of the named places to go to. | the device is a touch screen |

The accessible experience is opt-in, at the reader's first contact with the scene. Three things
make that sound:

1. The start screen is itself accessible: a labelled dialog, real checkboxes with visible labels,
   the keyboard on its button from the start, nothing moving. While it is up, everything behind
   it is inert; held movement and guided camera moves stop. Tab cycles through the dialog,
   and Escape closes it.
2. What the system has already asked for is taken as the answer, so nobody has to ask twice.
3. Nothing that would harm or shut someone out sits behind a switch. Keyboard access, the names
   screen readers need and a visible focus ring are always on, and the library's own effects
   never flash.

**3D marks that a keyboard and a screen reader can reach.** For each 3D mark that has a name or
can be clicked, the library keeps an invisible twin element on the page, placed where the mark is
drawn.

- Tab moves from mark to mark; the focus ring is drawn around the mark in the 3D view.
- Enter or Space clicks it.
- A screen reader reads its name and role.
- If the mark is out of view when it takes the focus, the camera turns to it.

**Walking without dragging and without a mouse.** Arrow keys walk and turn from anywhere on the
page. The move buttons do the same by click or tap, with two more buttons to look up and down.
The "Go to" list moves to a named place. Browser zoom gestures remain available.
W A S D work only while the 3D view has the focus, because WCAG 2.1.4 does not allow a
single-letter shortcut that is always on.

**Announcements.** Walking into a named place is said aloud ("At …"). Loading and errors are
status messages.

**Text that is text.** Panels, explainers and `<html>` nodes placed in the 3D world are real
HTML: they can be selected, resized by the browser, and read out. Layout follows the scene's own
width: on a narrow screen the panels stack along the bottom.

## What a scene's author does

The library cannot name your marks or describe your charts. These are the habits the placeholder
scene (`lib/examples/DemoScene.ts`) shows:

- **Name every mark that means something**, in the join, as on SVG:
  `.attr("aria-label", (d) => `${d.name}: ${d.value}`)`. A mark with a click listener and no name
  logs a warning in development.
- **Listen for `"pointerenter focus"` and `"pointerleave blur"`**, not for the pointer alone, so
  a keyboard highlights what a mouse highlights.
- **Give a chart a name and a way in.** An SVG chart whose bars can be clicked is
  `role="group"` with an `aria-label`, and each bar is `role="button"` with `tabindex="0"`, a
  name, and a `keydown` for Enter and Space (`demoBarChart.ts`). A chart that is only looked at
  is `role="img"` with an `aria-label` that says what it shows.
- **Use real controls.** A row that can be chosen is a `<button>` (`demoRowList.ts`).
- **Do not rely on colour alone**, and check the contrast of your own colours against the scan
  and against the panels: 4.5:1 for text, 3:1 for marks that carry meaning.
- **Say what a sighted reader would just see** with `this.announce("…")`.
- **Follow the reader's choices in your own drawing** where it matters: `this.prefers`.
- **Never flash.** No more than three flashes a second, anywhere in the picture. The debug view
  counts them.
- Mark decoration with `.attr("aria-hidden", "true")`.

## How it is checked

- **Automated**, in `e2e/accessibility.spec.ts`: axe-core's WCAG 2.0, 2.1 and 2.2 A and AA rules
  against the start screen, the scene, and the scene with every choice switched on; that Tab
  reaches a 3D mark, that focus acts as hover and Enter clicks; that the start screen holds the
  keyboard; that each choice does what it says.
- **By unit tests**: which nodes get a twin and what it says (`tests/lib/a11y/`), the reader's
  choices, the flash meter.
- **By the debug view** (`?debug`): the readout shows the flashes counted in the last second and
  warns in the console above three.

Automated checks find only some kinds of failure. The rest is this list, to be gone through by a
person on the finished visualization.

### Manual checklist

- [ ] **Keyboard only.** Unplug the mouse. Start the scene, walk to every place, reach every
  control and every mark that can be clicked, and operate each. The focus is always visible and
  never gets stuck.
- [ ] **Screen reader** (VoiceOver on macOS: ⌘F5). The start screen is announced as a dialog and
  its switches as checkboxes. Each chart and each mark has a name that makes sense without
  seeing it. Walking into a place is announced. With the move buttons on, the scene can be walked
  without the arrow keys.
- [ ] **Reduce motion.** With the choice on, nothing animates: changes and camera moves are cuts.
- [ ] **More contrast.** With the choice on, every piece of text and every mark that carries
  meaning stands out from what is behind it.
- [ ] **Forced colours** (Windows high contrast, or Chrome's rendering emulation). Panels,
  buttons and the focus ring are all still visible.
- [ ] **Zoom.** At 200 % browser zoom, and at a 320 px wide window, nothing is cut off and
  nothing needs sideways scrolling.
- [ ] **Colour.** No information is carried by colour alone; check the palette in a
  colour-blindness simulator.
- [ ] **Flashing.** Walk the whole scene with `?debug`: the flash count stays at three or under.
- [ ] **Touch.** On a phone, walk and turn by dragging, and by the move buttons alone.

## Where it falls short

- **The scan itself has no text alternative.** A screen-reader user gets the marks, the charts
  and the text, and the names of the places they walk into, but not a description of the room.
  A scene can add one with ordinary text.
- **A screen reader may keep the arrow keys for itself.** In its browse mode they move its own
  cursor and do not reach the page. The move buttons and the "Go to" list are the way to walk
  then, which is why they are offered on the start screen.
- **Contrast against a scan cannot be guaranteed.** The scan is a photograph-like image whose
  brightness varies. "More contrast" dims it; the library cannot check your colours against it.
- **Dimming is all "more contrast" does to the scan.** It does not remove colour from it.
- **HTML placed in the 3D world can become small or steep** as the reader moves. Use
  `size="screen"` for anything that has to stay readable.
- **The flash meter is an approximation** of WCAG's definition, for developers. It does not
  apply the standard's separate rule for saturated red.
- **Conformance is a property of a finished page.** What is here is a library whose own parts
  were checked; the finished visualization still has to go through the checklist above.
