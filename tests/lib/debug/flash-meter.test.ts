// The flash meter is fed frames of made-up luminances at made-up times: no clock is involved.

import { describe, expect, test } from "vitest";
import {
  FlashMeter,
  MAX_FLASHES_PER_SECOND,
  relativeLuminance,
} from "../../../lib/debug/flash-meter";

const CELLS = 100;
const FRAME_MS = 1000 / 60;

/** A frame in which the first `share` of the cells have luminance `lit` and the rest `rest`. */
function frame(lit: number, share = 1, rest = 0.2): Float32Array {
  return Float32Array.from({ length: CELLS }, (_, cell) => (cell < CELLS * share ? lit : rest));
}

/**
 * Feeds the meter `seconds` of frames at 60 a second, in which `picture(t)` gives the frame at
 * time t (seconds), and returns the most flashes it counted in any one second.
 */
function watch(seconds: number, picture: (t: number) => Float32Array): number {
  const meter = new FlashMeter();
  let most = 0;
  for (let i = 0; i <= seconds * 60; i++) {
    most = Math.max(most, meter.sample(picture(i / 60), i * FRAME_MS));
  }
  return most;
}

/** Whether a square wave of `hertz` cycles a second is in its bright half at time t. */
const bright = (t: number, hertz: number) => Math.floor(t * hertz * 2) % 2 === 0;

describe("FlashMeter", () => {
  test("a still picture has no flashes", () => {
    expect(watch(2, () => frame(0.5))).toBe(0);
  });

  test("the whole picture going dark and light five times a second is over the limit", () => {
    const flashes = watch(2, (t) => frame(bright(t, 5) ? 0.9 : 0.05));
    expect(flashes).toBeGreaterThan(MAX_FLASHES_PER_SECOND);
  });

  test("twice a second is within it", () => {
    const flashes = watch(2, (t) => frame(bright(t, 2) ? 0.9 : 0.05));
    expect(flashes).toBeGreaterThan(0);
    expect(flashes).toBeLessThanOrEqual(MAX_FLASHES_PER_SECOND);
  });

  test("a small part of the picture flashing fast does not count", () => {
    expect(watch(2, (t) => frame(bright(t, 8) ? 0.9 : 0.05, 0.1))).toBe(0);
  });

  test("a change too slight to matter does not count", () => {
    expect(watch(2, (t) => frame(bright(t, 8) ? 0.5 : 0.45))).toBe(0);
  });

  test("flicker between two bright states does not count: the darker one is not dark", () => {
    expect(watch(2, (t) => frame(bright(t, 8) ? 1 : 0.85))).toBe(0);
  });

  test("one slow fade up and down is a single flash, however many frames it takes", () => {
    // A triangle wave over two seconds: up for one second, down for the next.
    const flashes = watch(2, (t) => frame(0.05 + 0.85 * (1 - Math.abs(t - 1))));
    expect(flashes).toBeLessThanOrEqual(1);
  });

  test("a picture of a different size starts the count again", () => {
    const meter = new FlashMeter();
    meter.sample(frame(0.9), 0);
    expect(meter.sample(new Float32Array(50).fill(0.05), FRAME_MS)).toBe(0);
  });
});

describe("relativeLuminance", () => {
  test("black is 0, white is 1, and green counts for most of it", () => {
    expect(relativeLuminance(0, 0, 0)).toBe(0);
    expect(relativeLuminance(255, 255, 255)).toBeCloseTo(1, 9);
    expect(relativeLuminance(0, 255, 0)).toBeCloseTo(0.7152, 4);
    // Mid grey is much darker in luminance than its byte value suggests.
    expect(relativeLuminance(128, 128, 128)).toBeCloseTo(0.2159, 3);
  });
});
