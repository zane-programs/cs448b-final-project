// PLACEHOLDER data for the demo elements. Random numbers from a seed; nothing here is dining data,
// and nothing here is a design proposal.

import * as d3 from "d3";

/** One made-up row. */
export interface DemoRow {
  id: string;
  group: "even" | "odd";
  /** Between 20 and 100. */
  value: number;
}

/**
 * A row as an element draws it: the datum, plus the state that changes how it looks. The scene or
 * page that owns the state adds these two flags before it calls render() (see DemoScene.draw).
 */
export interface DemoMark extends DemoRow {
  highlighted: boolean;
  selected: boolean;
}

const IDS = ["a", "b", "c", "d", "e", "f"];
// How many rows each seed gives. It varies so that a new seed makes bars enter and exit.
const COUNTS = [5, 3, 6, 4];

/** The same seed always gives the same rows. */
export function makeDemoRows(seed: number): DemoRow[] {
  const random = d3.randomLcg(seed);
  const count = COUNTS[seed % COUNTS.length] ?? 5;
  return IDS.slice(0, count).map((id, i) => ({
    id,
    group: i % 2 === 0 ? "even" : "odd",
    value: 20 + random() * 80,
  }));
}

const groupColour = d3.scaleOrdinal<string, string>(["even", "odd"], d3.schemeTableau10);

/** One colour rule for the 2D and the 3D marks, so the two cannot disagree. */
export function demoColour(d: DemoMark): string {
  if (d.highlighted) return "white";
  if (d.selected) return "gold";
  return groupColour(d.group);
}
