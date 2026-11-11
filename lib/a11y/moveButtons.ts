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
  // A quick tap can begin and end between frames. In that case it still needs to take one step.
  const pressedAt = new Map<string, string>();
  const poseKey = () => JSON.stringify(walk.pose());
  const press = (code: string) => {
    if (!pressedAt.has(code)) pressedAt.set(code, poseKey());
    walk.hold(code, true);
  };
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
      .selectAll<HTMLButtonElement, (typeof BUTTONS)[number]>("button.d3s-step")
      .data(BUTTONS)
      .join("button")
      .attr("class", "d3s-step")
      .attr("type", "button")
      .attr("aria-label", (d) => d.label)
      .attr("title", (d) => d.label)
      .style("grid-area", (d) => d.area)
      .text((d) => d.sign)
      // Held down, a button walks for as long as it is held, like its key.
      .on("pointerdown", (_event, d) => {
        pressedAt.delete(d.code);
        press(d.code);
      })
      .on("pointerup pointerleave pointercancel blur", (_event, d) => walk.hold(d.code, false))
      .on("keydown", (event: KeyboardEvent, d) => {
        if ((event.key === "Enter" || event.key === " ") && !event.repeat) press(d.code);
      })
      .on("keyup", (_event, d) => walk.hold(d.code, false))
      .on("click", (event: MouseEvent, d) => {
        // A screen reader sends click alone. A quick real press may also have walked no frame.
        const before = pressedAt.get(d.code);
        pressedAt.delete(d.code);
        if (before !== undefined && before !== poseKey()) return;
        if (before === undefined && event.detail !== 0) return;
        walk.hold(d.code, true);
        d3.timeout(() => walk.hold(d.code, false), STEP_MS);
      });

    // Looking up and down also needs a single-click alternative to the canvas's vertical drag.
    pad
      .selectAll<HTMLButtonElement, { label: string; pitch: number; area: string }>(
        "button.d3s-look",
      )
      .data([
        { label: "Look up", pitch: Math.PI / 12, area: "up" },
        { label: "Look down", pitch: -Math.PI / 12, area: "down" },
      ])
      .join("button")
      .attr("class", "d3s-look")
      .attr("type", "button")
      .style("grid-area", (d) => d.area)
      .text((d) => d.label)
      .on("click", (_event, d) => {
        camera
          .transition()
          .duration(200)
          .call(walk.to, {
            ...walk.pose(),
            pitch: walk.pose().pitch + d.pitch,
          });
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
