// On-screen buttons to walk and turn, and a list of places to go to (agents/d3-scene.md §9.1).
//
// Looking around is a drag, and on a touch screen so is walking. WCAG 2.2 (2.5.7) asks for a way
// to do anything a drag does with single taps or clicks; these buttons are that way. They also
// let someone whose screen reader keeps the arrow keys for itself walk the scene.
//
// A component in D3's style: `layer.call(moveButtons(walk, camera, views))` makes the controls
// the first time and finds them again on every later call.

import * as d3 from "d3";
import type { View } from "../render/Manifest";
import type { Walk } from "../walk/Walk";
import type { SceneSelection } from "../world/SceneNode";

/** The four buttons, each standing for the arrow key that does the same thing. */
const BUTTONS = [
  { code: "ArrowUp", label: "Walk forward", sign: "↑", area: "forward" },
  { code: "ArrowLeft", label: "Turn left", sign: "←", area: "left" },
  { code: "ArrowDown", label: "Walk back", sign: "↓", area: "back" },
  { code: "ArrowRight", label: "Turn right", sign: "→", area: "right" },
];

/** How long one activation without a press (a screen reader's "click") walks or turns. */
const STEP_MS = 350;
/** How long the camera takes to reach a place chosen from the list. */
const GO_MS = 900;

export function moveButtons(walk: Walk, camera: SceneSelection, views: View[]) {
  // biome-ignore lint/suspicious/noExplicitAny: any selection of one HTML element will do
  return function render(layer: d3.Selection<any, any, any, any>): void {
    const pad = layer
      .selectAll<HTMLDivElement, null>("div.d3s-move")
      .data([null])
      .join("div")
      .attr("class", "d3s-move")
      .attr("role", "group")
      .attr("aria-label", "Move");

    pad
      .selectAll<HTMLButtonElement, (typeof BUTTONS)[number]>("button")
      .data(BUTTONS)
      .join("button")
      .attr("type", "button")
      .attr("aria-label", (d) => d.label)
      .attr("title", (d) => d.label)
      .style("grid-area", (d) => d.area)
      .text((d) => d.sign)
      // Held down, a button walks for as long as it is held, like its key.
      .on("pointerdown", (_event, d) => walk.hold(d.code, true))
      .on("pointerup pointerleave pointercancel blur", (_event, d) => walk.hold(d.code, false))
      .on("keydown", (event: KeyboardEvent, d) => {
        if (event.key === "Enter" || event.key === " ") walk.hold(d.code, true);
      })
      .on("keyup", (_event, d) => walk.hold(d.code, false))
      .on("click", (event: MouseEvent, d) => {
        // detail is 0 for a click that no press produced: a screen reader activating the button.
        // It gets one step. A click from a real press has already walked while it was held.
        if (event.detail !== 0) return;
        walk.hold(d.code, true);
        d3.timeout(() => walk.hold(d.code, false), STEP_MS);
      });

    // Places: the views scene.json names. Choosing one walks the camera there.
    const places = layer
      .selectAll<HTMLLabelElement, null>("label.d3s-places")
      .data(views.length > 0 ? [null] : [])
      .join((enter) => {
        const label = enter.append("label").attr("class", "d3s-places");
        label.append("span").text("Go to");
        label.append("select");
        return label;
      });
    places
      .select<HTMLSelectElement>("select")
      .on("change", function go() {
        if (this.value === "") return;
        camera.transition().duration(GO_MS).call(walk.to, this.value);
        this.value = ""; // back to the prompt, so the same place can be chosen again
      })
      .selectAll<HTMLOptionElement, { id: string; label: string }>("option")
      .data([
        { id: "", label: "Choose a place…" },
        ...views.map((view) => ({ id: view.id, label: view.label ?? view.id })),
      ])
      .join("option")
      .attr("value", (d) => d.id)
      .text((d) => d.label);
  };
}
