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

// the rows of one day share one date object and the charts rely on the file being in date order
function datesInOrder() {
  let text = "";
  let latest = new Date(0);
  return (cell: string) => {
    if (cell !== text) {
      const next = parseDate(cell) as Date;
      if (next < latest) throw new Error("all_dishes.csv is not in date order");
      text = cell;
      latest = next;
    }
    return latest;
  };
}

export const dishes = defineDataset(async ({ signal }) => {
  const response = await fetch("/data/all_dishes.csv.gz", { signal });
  if (!response.ok) throw new Error(`all_dishes.csv.gz: HTTP ${response.status}`);
  const csv = await unpack(await response.arrayBuffer());

  const date = datesInOrder();
  return d3.csvParse(csv, (row): Dish => {
    const cell = row as Record<keyof Dish, string>;
    if (!HALLS.includes(cell.dining_hall as Hall)) {
      throw new Error(`all_dishes.csv has a hall that HALLS in data.ts lacks: ${cell.dining_hall}`);
    }
    return {
      date: date(cell.date),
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

// the first trusted listing of every hall on every day it served
export const servingDays = defineDataset(async ({ signal }) => {
  const seen = new Set<string>();
  return (await dishes.load(signal)).filter((dish) => {
    const key = `${dish.dining_hall} ${+dish.date}`;
    if (!dish.service_trusted || seen.has(key)) return false;
    seen.add(key);
    return true;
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

// in stacking order and the last two catch what the species above them miss
export const FISH = [
  { key: "salmon", name: "salmon", color: "#f08c78", named: /salmon/i },
  { key: "pollock", name: "pollock", color: "#a88714", named: /pollock/i },
  { key: "tilapia", name: "tilapia", color: "#27825a", named: /tilapia/i },
  { key: "basa", name: "basa", color: "#4cc2b5", named: /\bbasa\b/i },
  { key: "cod", name: "cod", color: "#2c5f9e", named: /\bcod\b/i },
  { key: "catfish", name: "catfish", color: "#9a7fd0", named: /catfish/i },
  { key: "other", name: "other fish", color: "#746f68", named: /rock ?fish|snapper|hoki/i },
  { key: "unnamed", name: "unnamed fish", color: "#cbc7c0", named: /\bfish\b/i },
] as const;
export type Fish = (typeof FISH)[number]["key"];

const fishNamed = (text: string) => FISH.find((fish) => fish.named.test(text))?.key;

// a vegetarian dish with a fish in its name is a lookalike such as tofu salmon
export function fishOf(dish: Dish): Fish | undefined {
  if (vegetarian(dish)) return undefined;
  const named = fishNamed(dish.dish_name);
  if (named !== "unnamed") return named;
  const listed = dish.ingredients?.map(fishNamed).find((fish) => fish && fish !== "unnamed");
  return listed ?? "unnamed";
}

export const fishDishes = defineDataset(async ({ signal }) => {
  const kinds = new Map<Dish, Fish>();
  for (const dish of await dishes.load(signal)) {
    const kind = fishOf(dish);
    if (kind) kinds.set(dish, kind);
  }
  return kinds;
});

export interface Service {
  hall: Hall;
  date: Date;
  meal: Dish["meal"];
  all: number;
  tagged: Record<Diet, number | undefined>;
  fitting: Record<Diet, number | undefined>;
}

// one row per hall, day and meal with how many of its dishes carry each tag and fit each diet
export const services = defineDataset(async ({ signal }) => {
  // a meal where nothing carries a value for a diet has no count for it
  const count = (group: Dish[], column: `labeled_${Diet}` | `inferred_${Diet}`) =>
    group.some((dish) => dish[column] !== undefined)
      ? group.filter((dish) => dish[column] === true).length
      : undefined;
  const trusted = (await dishes.load(signal)).filter((dish) => dish.service_trusted);
  return d3
    .flatGroup(
      trusted,
      (dish) => dish.dining_hall,
      (dish) => dish.date,
      (dish) => dish.meal,
    )
    .map(
      ([hall, date, meal, group]): Service => ({
        hall,
        date,
        meal,
        all: group.length,
        tagged: {
          veg: count(group, "labeled_veg"),
          vgn: count(group, "labeled_vgn"),
          glf: count(group, "labeled_glf"),
          hal: count(group, "labeled_hal"),
        },
        fitting: {
          veg: count(group, "inferred_veg"),
          vgn: count(group, "inferred_vgn"),
          glf: count(group, "inferred_glf"),
          hal: count(group, "inferred_hal"),
        },
      }),
    );
});

export interface Claim {
  key: Diet | "alcohol";
  name: string;
  made: (dish: Dish) => boolean;
  checked: (dish: Dish) => boolean;
  wrong: (dish: Dish) => boolean;
}

// a claim is a tag a hall publishes or the blanket statement that no recipe uses alcohol
export const CLAIMS: Claim[] = [
  ...DIETS.map((diet) => {
    // the column names are built once here and not once for every row
    const labeled = `labeled_${diet.key}` as const;
    const inferred = `inferred_${diet.key}` as const;
    return {
      key: diet.key,
      name: diet.name,
      made: (dish: Dish) => dish[labeled] === true,
      checked: (dish: Dish) => dish[inferred] !== undefined,
      wrong: (dish: Dish) => dish[inferred] === false,
    };
  }),
  {
    key: "alcohol",
    name: "No alcohol",
    made: () => true,
    checked: (dish) => dish.inferred_alcohol !== undefined,
    wrong: (dish) => dish.inferred_alcohol === true,
  },
];

export interface ClaimDay {
  hall: Hall;
  date: Date;
  claims: {
    made: number;
    checkedOwn: number;
    checkedOther: number;
    wrongOwn: Dish[];
    wrongOther: Dish[];
  }[];
}

// per day and hall and for every claim in the order of CLAIMS: how many listings carry it,
// how many an ingredient list can check and the ones a list contradicts
// own is the listing's own ingredient list and other is the same dish's list from another day
export const claimDays = defineDataset(async ({ signal }) => {
  const trusted = (await dishes.load(signal)).filter((dish) => dish.service_trusted);
  return d3
    .flatGroup(
      trusted,
      (dish) => dish.date,
      (dish) => dish.dining_hall,
    )
    .map(
      ([date, hall, group]): ClaimDay => ({
        hall,
        date,
        claims: CLAIMS.map((claim) => {
          const checked = group.filter((dish) => claim.made(dish) && claim.checked(dish));
          const own = checked.filter((dish) => dish.inference_basis === "own_ingredients");
          const other = checked.filter((dish) => dish.inference_basis === "dish_ingredients");
          return {
            made: group.filter(claim.made).length,
            checkedOwn: own.length,
            checkedOther: other.length,
            wrongOwn: own.filter(claim.wrong),
            wrongOther: other.filter(claim.wrong),
          };
        }),
      }),
    );
});
