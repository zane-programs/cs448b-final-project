// The start screen (agents/d3-scene.md §9.1): the scene's name, how to move, the accessibility
// switches, and a button to begin. The same screen opens again from the "Accessibility" button,
// so a choice can be changed later.
//
// It is what makes the accessible experience something a reader can opt into, so it has to be
// fully usable itself: it is a labelled dialog, the keyboard starts on its button, every switch
// is a real checkbox with a visible label, and nothing on it moves.

import type { HtmlSelection } from "../Scene";
import type { Choice, Preferences } from "./Preferences";

/** The switches, in the order shown. */
const CHOICES: { choice: Choice; label: string; hint: string }[] = [
  {
    choice: "reducedMotion",
    label: "Reduce motion",
    hint: "Changes and camera moves happen at once, without animation.",
  },
  {
    choice: "moreContrast",
    label: "More contrast",
    hint: "Dims the room behind text and marks, and strengthens outlines.",
  },
  {
    choice: "moveButtons",
    label: "On-screen move buttons",
    hint: "Buttons to walk and turn, and a list of places to go to, without dragging.",
  },
];

let dialogs = 0; // so that each dialog's title has an id of its own

/**
 * Shows the start screen in `layer` and resolves when the reader leaves it. While it is up, the
 * caller keeps the rest of the scene inert, so the keyboard and screen readers stay in the dialog.
 */
export function showStartScreen(
  layer: HtmlSelection,
  parts: {
    /** The scene's name, as the dialog's heading. */
    title: string;
    prefers: Preferences;
    /** What the button says: "Start" the first time, "Continue" when reopened. */
    action: string;
  },
): Promise<void> {
  const { title, prefers, action } = parts;
  const titleId = `d3s-start-title-${dialogs++}`;

  const dialog = layer
    .append("div")
    .attr("class", "d3s-message d3s-start")
    .attr("role", "dialog")
    .attr("aria-modal", "true")
    .attr("aria-labelledby", titleId);
  dialog.append("h2").attr("id", titleId).text(title);
  dialog
    .append("p")
    .text(
      "Walk with the arrow keys or the mouse wheel, and drag to look around. On a touch screen, " +
        "drag up and down to walk and sideways to turn.",
    );

  // The switches: one labelled checkbox per choice, made with a join over CHOICES.
  const group = dialog.append("fieldset").attr("class", "d3s-choices");
  group.append("legend").text("Accessibility");
  const rows = group.selectAll("label").data(CHOICES).join("label");
  rows
    .append("input")
    .attr("type", "checkbox")
    .attr("name", (d) => d.choice)
    .property("checked", (d) => prefers[d.choice])
    // Applied at once, so the reader sees what a switch does behind the dialog before starting.
    .on("change", function change(_event, d) {
      prefers.set(d.choice, this.checked);
    });
  const text = rows.append("span");
  text.append("strong").text((d) => d.label);
  text.append("small").text((d) => d.hint);

  const button = dialog.append("button").attr("type", "button").text(action);
  button.node()?.focus({ preventScroll: true }); // Enter or Space begins at once

  return new Promise((resolve) => {
    const close = () => {
      dialog.remove();
      resolve();
    };
    button.on("click", close);
    dialog.on("keydown", (event: KeyboardEvent) => {
      if (event.key === "Escape") close();
      if (event.key === "Tab") {
        // Inert scene layers do not include the page's skip link. Keep Tab in the modal.
        const first = dialog.select<HTMLInputElement>("input").node();
        const last = button.node();
        if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first?.focus();
        } else if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last?.focus();
        }
      }
    });
  });
}
