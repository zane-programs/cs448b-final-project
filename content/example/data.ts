// The example's data, read from the files in ./data and given types.
// All of it is synthetic: see ./data/generate.mjs.

import itemRows from "./data/demo-items.csv";
import seriesRows from "./data/demo-series.json";

export interface Item {
  label: string;
  value: number;
  share: number;
}

// A CSV import gives every value as a string, so numeric columns are converted here.
export const items: Item[] = itemRows.map((row) => ({
  label: row.label,
  value: Number(row.value),
  share: Number(row.share),
}));

export interface SeriesPoint {
  label: string;
  year: number;
  value: number;
}

export const series: SeriesPoint[] = seriesRows;

export const years = { first: 2000, last: 2025 };

/** The sum over all items in one year. */
export function totalIn(year: number): number {
  let total = 0;
  for (const point of series) {
    if (point.year === year) total += point.value;
  }
  return total;
}
