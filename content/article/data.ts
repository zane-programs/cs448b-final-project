// a cell that reads __ZMD in the file has no value and becomes undefined here

import * as d3 from "d3";
import { defineDataset } from "@/notebook/dataset";

/**
 * The marker the pipeline writes where no value is available for a row.
 * Literal value `"__ZMD"`.
 *
 * (I picked this, not the LLM, hence the idiosyncrasy)
 */
const MISSING = "__ZMD";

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

type Flag = boolean | undefined;
type List = string[] | undefined;

export interface Dish {
  date: Date;
  meal: "breakfast" | "brunch" | "lunch" | "dinner";
  dining_hall: Hall;
  dish_name: string;
  ingredients: List;
  labeled_veg: Flag;
  labeled_vgn: Flag;
  labeled_glf: Flag;
  labeled_hal: Flag;
  source: "rde" | "entree-today" | "stanfood";
    data_via: string;
  recipe_code: string | undefined;
    service_trusted: boolean;
  labeled_allergens: List;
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

export const dishes = defineDataset(async ({ signal }) => {
  const response = await fetch("/data/all_dishes.csv.gz", { signal });
  if (!response.ok) throw new Error(`all_dishes.csv.gz: HTTP ${response.status}`);
  const csv = await unpack(await response.arrayBuffer());

  return d3.csvParse(csv, (row): Dish => {
    const cell = row as Record<keyof Dish, string>;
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

// some servers unpack a gz file themselves so check the gzip magic bytes first
async function unpack(bytes: ArrayBuffer): Promise<string> {
  const [first, second] = new Uint8Array(bytes, 0, 2);
  if (first !== 0x1f || second !== 0x8b) return new TextDecoder().decode(bytes);

  const unpacked = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
  return new Response(unpacked).text();
}

export interface Ingredient {
  name: string;
  contains: string[];
  gluten: Flag;
  alcohol: Flag;
  root: Flag;
}

export const ingredientFacts = defineDataset(async ({ signal }) => {
  const rows = await d3.csv("/data/ingredients.csv", { signal });
  return new Map(
    rows.map((row): [string, Ingredient] => {
      const cell = row as Record<keyof Ingredient | "ingredient", string>;
      return [
        cell.ingredient,
        {
          name: cell.ingredient,
          contains: JSON.parse(cell.contains),
          gluten: flag(cell.gluten),
          alcohol: flag(cell.alcohol),
          root: flag(cell.root),
        },
      ];
    }),
  );
});

export interface Credit {
  file: string;
  ingredients: string[];
  shows: string;
  source: string;
  title: string;
  author: string;
  license: string;
  url: string;
}

// ingredient name to the cut-out image that stands for it
export const ingredientImages = defineDataset(async ({ signal }) => {
  const response = await fetch("/ingredients/credits.json", { signal });
  const credits: Credit[] = response.ok ? await response.json() : [];
  return new Map(
    credits.flatMap((credit) =>
      credit.ingredients.map((name): [string, string] => [name, `/ingredients/${credit.file}`]),
    ),
  );
});

const MEAT = new Set([
  "beef",
  "pork",
  "other_red_meat",
  "meat_unspecified",
  "poultry",
  "fish",
  "shellfish",
  "other_animal",
]);

// does this ingredient break the claim
export function breaks(claim: Diet | "alcohol", ingredient: Ingredient | undefined) {
  if (!ingredient) return false;
  const { contains, gluten, alcohol } = ingredient;
  if (claim === "veg") return contains.some((category) => MEAT.has(category));
  if (claim === "vgn") return contains.length > 0;
  if (claim === "glf") return gluten === true;
  if (claim === "hal") return alcohol === true || contains.includes("pork");
  return alcohol === true;
}

export const DIETS = [
  { key: "veg", name: "Vegetarian", short: "Veg" },
  { key: "vgn", name: "Vegan", short: "Vegan" },
  { key: "glf", name: "Gluten-free", short: "GF" },
  { key: "hal", name: "Halal", short: "Halal" },
] as const;
export type Diet = (typeof DIETS)[number]["key"];

export const tagged = (dish: Dish, diet: Diet) => dish[`labeled_${diet}`] === true;
export const fits = (dish: Dish, diet: Diet) => dish[`inferred_${diet}`] === true;

// published tag first and the inferred value where the tag is missing
export const vegetarian = (dish: Dish): Flag => dish.labeled_veg ?? dish.inferred_veg;

export interface Claim {
  key: Diet | "alcohol";
  name: string;
  made: (dish: Dish) => boolean;
  checked: (dish: Dish) => boolean;
  wrong: (dish: Dish) => boolean;
}

// a claim is a tag a hall publishes or the blanket statement that no recipe uses alcohol
export const CLAIMS: Claim[] = [
  ...DIETS.map((diet) => ({
    key: diet.key,
    name: diet.name,
    made: (dish: Dish) => tagged(dish, diet.key),
    checked: (dish: Dish) => dish[`inferred_${diet.key}`] !== undefined,
    wrong: (dish: Dish) => dish[`inferred_${diet.key}`] === false,
  })),
  {
    key: "alcohol",
    name: "No alcohol",
    made: () => true,
    checked: (dish) => dish.inferred_alcohol !== undefined,
    wrong: (dish) => dish.inferred_alcohol === true,
  },
];
