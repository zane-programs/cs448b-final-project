// Counts flashes in the picture, for the ?debug view (agents/d3-scene.md §9.3).
//
// Flashing can trigger seizures. WCAG 2.3.1 allows at most three flashes in any one second, where
// (in its "general flash" definition, simplified here):
//
//   a flash        is a pair of opposing changes in brightness: up then down, or down then up
//   a change       counts when the relative luminance moves by at least 10 % of the maximum,
//                  and the darker of the two states is below 0.8
//   over an area   of at least a quarter of the picture at once
//
// This is a developer's aid, not a certificate. It watches a coarse grid of the frame (the debug
// view samples about 600 cells), treats "a quarter of the cells" as the area test, and ignores
// the standard's separate rule for saturated red. It is pure: it is handed numbers and counts.

/** A change smaller than this, as a share of the maximum luminance, is not a change. */
export const MIN_CHANGE = 0.1;
/** Changes only count when the darker state is below this luminance. */
export const DARK_ENOUGH = 0.8;
/** The share of the picture that has to change together. */
export const MIN_AREA = 0.25;
/** WCAG's limit: more flashes than this in one second is too many. */
export const MAX_FLASHES_PER_SECOND = 3;

const WINDOW_MS = 1000;

export class FlashMeter {
  /** Per cell: the luminance its last counted change ended at. */
  private reference: Float32Array | null = null;
  /** The times and directions of the changes that covered enough of the picture, newest last. */
  private changes: { timeMs: number; direction: 1 | -1 }[] = [];

  /**
   * Takes one frame: the relative luminance (0 black to 1 white) of each cell of the grid, and
   * when the frame was drawn. Returns how many flashes there have been in the last second.
   */
  sample(luminance: ArrayLike<number>, timeMs: number): number {
    if (!this.reference || this.reference.length !== luminance.length) {
      this.reference = Float32Array.from(luminance);
      this.changes = [];
      return 0;
    }
    const { reference } = this;

    // Which cells have got brighter, or darker, by enough since their last counted change.
    let brighter = 0;
    let darker = 0;
    for (let cell = 0; cell < luminance.length; cell++) {
      const now = luminance[cell] ?? 0;
      const before = reference[cell] ?? 0;
      if (Math.abs(now - before) < MIN_CHANGE || Math.min(now, before) >= DARK_ENOUGH) continue;
      if (now > before) brighter++;
      else darker++;
    }

    const enough = luminance.length * MIN_AREA;
    const direction = brighter >= enough ? 1 : darker >= enough ? -1 : 0;
    if (direction !== 0) {
      // A change continuing in the same direction (a fade still under way) is still one change.
      if (this.changes.at(-1)?.direction !== direction) this.changes.push({ timeMs, direction });
      // The cells that took part now measure their next change from here.
      for (let cell = 0; cell < luminance.length; cell++) {
        const now = luminance[cell] ?? 0;
        if (Math.sign(now - (reference[cell] ?? 0)) === direction) reference[cell] = now;
      }
    }

    // The changes alternate in direction, so every two of them in the window are one flash.
    this.changes = this.changes.filter((change) => timeMs - change.timeMs <= WINDOW_MS);
    return Math.floor(this.changes.length / 2);
  }
}

/** The relative luminance (WCAG's definition) of an sRGB colour given as bytes 0–255. */
export function relativeLuminance(r: number, g: number, b: number): number {
  const linear = (byte: number) => {
    const value = byte / 255;
    return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b);
}
