// The app's state: one plain object. Anything two views could disagree about lives here
// (docs/architecture.md §4.2). There are no actions or subscriptions: call set(), and in the
// next frame app.ts hands the new state to every exhibit's update().

import type { AppState, State } from "./types";

/** Adding a state field means adding it to AppState (types.ts) and here. */
export function initialState(): AppState {
  return {
    phase: "loading",
    mode: "free",
    zone: null,
    focus: null,
    hover: null,
    selection: null,
    plate: [],
    filters: {},
  };
}

export function createState(initial: AppState): State {
  let current = initial;
  // What the last takeChange() handed out; null until the first one.
  let previous: AppState | null = null;
  // Starts true so the first frame draws everything.
  let changed = true;

  return {
    get: () => current,

    set(patch) {
      const keys = Object.keys(patch) as (keyof AppState)[];
      if (keys.every((key) => Object.is(patch[key], current[key]))) return;
      current = { ...current, ...patch };
      changed = true;
    },

    takeChange() {
      if (!changed) return null;
      const change = { state: current, prev: previous };
      previous = current;
      changed = false;
      return change;
    },
  };
}
