import { expect, test } from "vitest";
import { createState, initialState } from "./state";

test("set merges a patch and leaves other fields alone", () => {
  const state = createState(initialState());
  state.set({ zone: "S03", mode: "guided" });
  expect(state.get()).toMatchObject({ zone: "S03", mode: "guided", phase: "loading", hover: null });
});

test("the first takeChange reports the initial state with no previous state", () => {
  const state = createState(initialState());
  const first = state.takeChange();
  expect(first?.state).toBe(state.get());
  expect(first?.prev).toBeNull();
});

test("takeChange returns once per change, then null, and carries the previous state", () => {
  const state = createState(initialState());
  const before = state.takeChange()?.state;

  state.set({ zone: "S03" });
  state.set({ focus: "S03-W2" }); // two sets in one frame are one change

  const change = state.takeChange();
  expect(change?.state).toMatchObject({ zone: "S03", focus: "S03-W2" });
  expect(change?.prev).toBe(before);
  expect(state.takeChange()).toBeNull();
});

test("setting values identical to the current ones is not a change", () => {
  const state = createState(initialState());
  const filters = { hall: "Arrillaga" };
  state.set({ filters });
  state.takeChange();

  state.set({ filters, zone: null }); // same object, same value
  expect(state.takeChange()).toBeNull();

  state.set({ filters: { hall: "Arrillaga" } }); // equal contents, new object: exhibits compare by identity
  expect(state.takeChange()).not.toBeNull();
});
