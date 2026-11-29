import { createStore } from "zustand/vanilla";

/**
 * One shared value that cells, controls and React components can all read and write.
 *
 * It is a Zustand vanilla store holding a single value, so everything Zustand offers works on
 * it: `useStore(year)` in a React component, `year.subscribe(fn)` anywhere.
 */
export interface State<T> {
  getState(): T;
  getInitialState(): T;
  setState(next: T | ((current: T) => T)): void;
  /** Call `listener` after every change. Returns the function that stops listening. */
  subscribe(listener: (value: T, previous: T) => void): () => void;
}

/**
 * Declare a shared value in MDX:
 *
 *     export const year = defineState(2020)
 */
export function defineState<T>(initial: T): State<T> {
  const store = createStore<T>(() => initial);
  return {
    getState: store.getState,
    getInitialState: store.getInitialState,
    subscribe: store.subscribe,
    // Zustand merges an object into the previous state by default, which would turn an array
    // such as a brush extent into a plain object. A State holds one value, so always replace.
    setState: (next) => store.setState(next, true),
  };
}
