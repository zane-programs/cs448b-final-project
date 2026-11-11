// What the reader has asked for (agents/d3-scene.md §9.1): less motion, more contrast, on-screen
// move buttons. The start screen shows these as switches; a scene reads them as `this.prefers`.
//
// Each choice starts from what the browser already says (the system's "reduce motion" and
// "increase contrast" settings, whether the screen is a touch screen). A choice the reader makes
// on the start screen replaces that, and is kept for the next visit.

import { type Dispatch, dispatch } from "d3";

/** The choices a reader can switch on the start screen. */
export interface Choices {
  /** Transitions and guided camera moves become cuts. */
  reducedMotion: boolean;
  /** The scan is dimmed behind marks and text, and the library's own parts use stronger colours. */
  moreContrast: boolean;
  /** Buttons to walk and turn, and a list of places to go to: an alternative to dragging. */
  moveButtons: boolean;
}
export type Choice = keyof Choices;

/** What Preferences needs from the browser. The browser's own objects fit; tests pass stand-ins. */
export interface PreferenceSources {
  /** `window.matchMedia`: whether a media query holds now. */
  matches(query: string): boolean;
  /** `localStorage`, or null where there is none (a private window may refuse it). */
  storage: Pick<Storage, "getItem" | "setItem"> | null;
}

const STORAGE_KEY = "d3-scene.preferences";

// What the browser says about each choice before the reader has said anything.
const BROWSER_SAYS: Record<Choice, string> = {
  reducedMotion: "(prefers-reduced-motion: reduce)",
  // Forced colours (Windows high contrast) is a stronger request for the same thing.
  moreContrast: "(prefers-contrast: more), (forced-colors: active)",
  // A touch screen with no mouse: dragging is the only way to look around without the buttons.
  moveButtons: "(hover: none) and (pointer: coarse)",
};

/**
 * The reader's choices.
 *
 *   prefers.reducedMotion                 read one
 *   prefers.set("moreContrast", true)     change one: remembered, and announced
 *   prefers.on("change", () => …)         hear about changes, as on any D3 behaviour
 */
export class Preferences implements Choices {
  reducedMotion: boolean;
  moreContrast: boolean;
  moveButtons: boolean;

  private readonly sources: PreferenceSources;
  private readonly events: Dispatch<object> = dispatch("change");

  constructor(sources: PreferenceSources) {
    this.sources = sources;
    const stored = this.read();
    const start = (choice: Choice) => stored[choice] ?? sources.matches(BROWSER_SAYS[choice]);
    this.reducedMotion = start("reducedMotion");
    this.moreContrast = start("moreContrast");
    this.moveButtons = start("moveButtons");
  }

  /** Changes one choice, remembers it for the next visit, and announces "change". */
  set(choice: Choice, value: boolean): void {
    if (this[choice] === value) return;
    this[choice] = value;
    // Only what the reader chose is stored, so a choice never made keeps following the browser.
    try {
      this.sources.storage?.setItem(
        STORAGE_KEY,
        JSON.stringify({ ...this.read(), [choice]: value }),
      );
    } catch {
      // Storage may be readable but full or write-protected. The choice still applies now.
    }
    this.events.call("change", this);
  }

  /** Listen for "change", as on d3.zoom(): `.on("change.mine", null)` removes a listener. */
  on(type: string, listener: (() => void) | null): this {
    this.events.on(type, listener);
    return this;
  }

  /** The choices the reader has made before, if any could be read. */
  private read(): Partial<Choices> {
    try {
      const stored = JSON.parse(this.sources.storage?.getItem(STORAGE_KEY) ?? "{}");
      if (typeof stored !== "object" || stored === null) return {};
      const choices: Partial<Choices> = {};
      for (const choice of Object.keys(BROWSER_SAYS) as Choice[]) {
        if (typeof stored[choice] === "boolean") choices[choice] = stored[choice];
      }
      return choices;
    } catch {
      return {}; // unreadable, or storage refused: start from the browser's settings
    }
  }
}
