import { easeLinear, select } from "d3";
import { expect, test } from "vitest";
import { useD3Clock } from "./d3-clock";

const clock = useD3Clock();

/** A 1000 ms linear transition on a plain object; returns the object whose `t` it drives. */
function startTransition() {
  const target = { t: -1, ended: false };
  // d3 can run a transition on any object; its typings only admit DOM elements, hence the cast.
  select(target as unknown as Element)
    .transition()
    .duration(1000)
    .ease(easeLinear)
    .tween("t", () => (t: number) => {
      target.t = t;
    })
    .on("end", () => {
      target.ended = true;
    });
  return target;
}

test("a d3 transition on a plain object follows the fake clock exactly", () => {
  const target = startTransition();

  clock.advance(0);
  expect(target.t).toBe(0);
  clock.advance(250);
  expect(target.t).toBe(0.25);
  clock.advance(500);
  expect(target.t).toBe(0.75);
  clock.advance(250);
  clock.advance(0); // d3 fires "end" on the tick after the last value
  expect(target.t).toBe(1);
  expect(target.ended).toBe(true);
});

test("the clock is still usable in a second test in the same file", () => {
  const target = startTransition();
  clock.advance(0);
  clock.advance(500);
  expect(target.t).toBe(0.5);
});
