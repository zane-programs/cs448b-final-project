// A fake clock for tests that involve d3 transitions.
//
// Why this is not just vi.useFakeTimers(): d3-timer keeps a reference to the `performance` object
// it saw when its module loaded. If Vitest fakes `performance`, it swaps in a *new* object that
// d3 never looks at, and transitions keep running on real time. So we fake only the timers and
// Date, and stub `performance.now` in place on the object d3 already holds.
//
// Use it once at the top of a test file:
//
//   const clock = useD3Clock();
//   test("...", () => { ...start a transition...; clock.advance(500); ...assert... });
//
// Do not call vi.useRealTimers() or vi.restoreAllMocks() in a file that uses this: d3-timer has
// module-level state (a cached "now" and a pending-frame flag) that would be left stale.

import { timerFlush } from "d3";
import { afterEach, beforeAll, vi } from "vitest";

export interface D3Clock {
  /** Move time forward and bring every d3 transition up to date. */
  advance(ms: number): void;
}

export function useD3Clock(): D3Clock {
  beforeAll(() => {
    vi.useFakeTimers({
      toFake: ["setTimeout", "clearTimeout", "setInterval", "clearInterval", "Date"],
    });
    const start = Date.now();
    vi.spyOn(performance, "now").mockImplementation(() => Date.now() - start);
  });

  // Let every transition from the finished test end, then let d3-timer clear its cached "now",
  // so the next test starts clean.
  afterEach(() => {
    vi.advanceTimersByTime(60_000);
    timerFlush();
    vi.advanceTimersByTime(50);
  });

  return {
    advance(ms) {
      vi.advanceTimersByTime(ms);
      timerFlush();
    },
  };
}
