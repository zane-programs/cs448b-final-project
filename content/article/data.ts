// The article's data: every dish listing, read from public/data/all_dishes.csv.gz and given
// types. The file's reference is docs/all-dishes-csv.md; read it before using a column.
//
// The one rule to keep in mind: a cell that says `__ZMD` in the file has NO VALUE. Here it
// becomes `undefined`. It is not false and not an empty list, so a count of "yes" or of "no"
// must leave such rows out.

import * as d3 from "d3";
import { defineDataset } from "@/notebook/dataset";

/**
 * The marker the pipeline writes where no value is available for a row.
 * Literal value `"__ZMD"`.
 *
 * (I picked this, not the LLM, hence the idiosyncrasy)
 */
const MISSING = "__ZMD";

/** The nine dining halls, under the names of tools/pipeline/reference/halls.csv. */
export const HALLS = [
  "Arrillaga",
  "Branner",
  "EVGR",
  "Florence Moore",
  "Gerhard Casper",
  "Lakeside",
  "Ricker",
  "Stern",
  "Wilbur",
] as const;
export type Hall = (typeof HALLS)[number];

/** A yes/no cell. `undefined` means no value is available. */
type Flag = boolean | undefined;
/** A list cell. `undefined` means no value is available; `[]` means "known, and none". */
type List = string[] | undefined;

/** One row of all_dishes.csv: one dish, at one hall, at one meal, on one date. */
export interface Dish {
  date: Date;
  meal: "breakfast" | "brunch" | "lunch" | "dinner";
  dining_hall: Hall;
  dish_name: string;
  ingredients: List;
  // What the source published.
  labeled_veg: Flag;
  labeled_vgn: Flag;
  labeled_glf: Flag;
  labeled_hal: Flag;
  source: "rde" | "entree-today" | "stanfood";
  /** Whose scrape of the official site the row came from; "" for the other two sources. */
  data_via: string;
  recipe_code: string | undefined;
  /** False when the pipeline doubts the meal was served. Leave such rows out by default. */
  service_trusted: boolean;
  labeled_allergens: List;
  // What this project's models judged from ingredient lists and dish names.
  inferred_veg: Flag;
  inferred_vgn: Flag;
  inferred_glf: Flag;
  inferred_hal: Flag;
  inferred_allergens: List;
  inferred_meat: Flag;
  inferred_animal_products: Flag;
  inferred_pork: Flag;
  inferred_root: Flag;
  inferred_alcohol: Flag;
  inference_basis: "own_ingredients" | "dish_ingredients" | "dish_name" | "none";
}

const flag = (cell: string): Flag => (cell === MISSING ? undefined : cell === "true");
const list = (cell: string): List => (cell === MISSING ? undefined : JSON.parse(cell));
const text = (cell: string) => (cell === MISSING ? undefined : cell);
const parseDate = d3.utcParse("%Y-%m-%d");

/** Every dish listing. Fetched once, the first time a cell reads it (about 3 MB). */
export const dishes = defineDataset(async ({ signal }) => {
  const response = await fetch("/data/all_dishes.csv.gz", { signal });
  if (!response.ok) throw new Error(`all_dishes.csv.gz: HTTP ${response.status}`);
  const csv = await unpack(await response.arrayBuffer());

  return d3.csvParse(csv, (row): Dish => {
    // The pipeline's own check guarantees that every row has every column.
    const cell = row as Record<keyof Dish, string>;
    // A hall missing from HALLS could never be ticked in a filter, so its rows would vanish
    // from every figure without a word. Stop instead.
    if (!HALLS.includes(cell.dining_hall as Hall)) {
      throw new Error(`all_dishes.csv has a hall that HALLS in data.ts lacks: ${cell.dining_hall}`);
    }
    return {
      date: parseDate(cell.date) as Date,
      meal: cell.meal as Dish["meal"],
      dining_hall: cell.dining_hall as Hall,
      dish_name: cell.dish_name,
      ingredients: list(cell.ingredients),
      labeled_veg: flag(cell.labeled_veg),
      labeled_vgn: flag(cell.labeled_vgn),
      labeled_glf: flag(cell.labeled_glf),
      labeled_hal: flag(cell.labeled_hal),
      source: cell.source as Dish["source"],
      data_via: cell.data_via,
      recipe_code: text(cell.recipe_code),
      service_trusted: cell.service_trusted === "true",
      labeled_allergens: list(cell.labeled_allergens),
      inferred_veg: flag(cell.inferred_veg),
      inferred_vgn: flag(cell.inferred_vgn),
      inferred_glf: flag(cell.inferred_glf),
      inferred_hal: flag(cell.inferred_hal),
      inferred_allergens: list(cell.inferred_allergens),
      inferred_meat: flag(cell.inferred_meat),
      inferred_animal_products: flag(cell.inferred_animal_products),
      inferred_pork: flag(cell.inferred_pork),
      inferred_root: flag(cell.inferred_root),
      inferred_alcohol: flag(cell.inferred_alcohol),
      inference_basis: cell.inference_basis as Dish["inference_basis"],
    };
  });
});

/** Turn the bytes of the .gz file into its text. */
async function unpack(bytes: ArrayBuffer): Promise<string> {
  // A gzip file starts with the bytes 1f 8b. Some web servers unpack a .gz file on the way
  // out (they send it with "Content-Encoding: gzip"), and then the browser hands over plain
  // text. Checking the first two bytes makes the page work on either kind of server.
  const [first, second] = new Uint8Array(bytes, 0, 2);
  if (first !== 0x1f || second !== 0x8b) return new TextDecoder().decode(bytes);

  const unpacked = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
  return new Response(unpacked).text();
}

/**
 * Is this dish vegetarian? The hall's own published label if there is one, and otherwise this
 * project's inferred value. `undefined` when the row has neither: leave it out of any share.
 */
export function vegetarian(dish: Dish): Flag {
  return dish.labeled_veg ?? dish.inferred_veg;
}
