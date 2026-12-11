import * as d3 from "d3";
import { defineDataset } from "@/notebook/dataset";
import type { State } from "@/notebook/state";
import { count } from "../article/chart";
import {
  breaks,
  CLAIMS,
  type Claim,
  type Dish,
  dishes,
  type Hall,
  ingredientFacts,
  ingredientImages,
  servingDays,
} from "../article/data";
import type { Period } from "../article/Filters";

export interface Offence {
  claim: Claim["key"];
  ingredient: string;
  dish: Dish;
}

// found once so a filter change only walks these few hundred rows
export const offences = defineDataset(async ({ signal }) => {
  const [all, facts, images, days] = await Promise.all([
    dishes.load(signal),
    ingredientFacts.load(signal),
    ingredientImages.load(signal),
    servingDays.load(signal),
  ]);
  const found: Offence[] = [];
  for (const dish of all) {
    if (!dish.service_trusted || !dish.ingredients) continue;
    for (const claim of CLAIMS) {
      if (!claim.made(dish) || !claim.wrong(dish)) continue;
      const ingredient = dish.ingredients.find((name) => breaks(claim.key, facts.get(name)));
      if (ingredient) found.push({ claim: claim.key, ingredient, dish });
    }
  }
  const pictures = new Set(found.flatMap((d) => images.get(d.ingredient) ?? []));
  const outlines = new Map(
    await Promise.all([...pictures].map(async (url) => [url, await outline(url)] as const)),
  );
  const perKind = d3.rollup(
    found,
    (group) => group.length,
    (d) => d.claim,
    (d) => d.ingredient,
  );
  // the longest a subject gets in the whole record when one listing is one unit of its area
  const reach = ([name, n]: [string, number]) => {
    const { w, h, fill } = outlines.get(images.get(name) ?? "") ?? WHOLE;
    return Math.max(w, h) * Math.sqrt(n / fill);
  };
  return {
    found,
    images,
    outlines,
    days,
    biggest: d3.max(perKind.values(), (kinds) => d3.max(kinds.values())) ?? 1,
    longest: d3.max(perKind.values(), (kinds) => d3.max(kinds, reach)) ?? 1,
  };
});

// w and h are the share of the width and height of a picture its subject spans
// fill is the share of the area of the picture the subject covers
export interface Outline {
  w: number;
  h: number;
  fill: number;
}
const WHOLE: Outline = { w: 1, h: 1, fill: 1 };

// read from the transparency of the picture drawn small
async function outline(url: string): Promise<Outline> {
  const side = 64;
  const context = new OffscreenCanvas(side, side).getContext("2d");
  const response = await fetch(url);
  if (!context || !response.ok) return WHOLE;
  context.drawImage(await createImageBitmap(await response.blob()), 0, 0, side, side);
  const { data } = context.getImageData(0, 0, side, side);
  const alpha = d3.range(side * side).map((i) => data[i * 4 + 3] / 255);
  const solid = d3.range(side * side).filter((i) => alpha[i] > 0.15);
  const [left, right] = d3.extent(solid, (i) => i % side) as [number, number];
  const [top, bottom] = d3.extent(solid, (i) => Math.floor(i / side)) as [number, number];
  return {
    w: (right - left + 1) / side,
    h: (bottom - top + 1) / side,
    fill: d3.sum(alpha) / side ** 2,
  };
}

export interface Kind {
  key: string;
  claim: Claim;
  ingredient: string;
  image: string | undefined;
  outline: Outline;
  n: number;
  dishes: [name: string, n: number][];
}

export interface Pile extends Claim {
  total: number;
  kinds: Kind[];
}

type Loaded = Awaited<ReturnType<typeof offences.load>>;

const within = (dish: Dish, ticked: Set<Hall>, { from, to }: Period) =>
  ticked.has(dish.dining_hall) && (!from || dish.date >= from) && (!to || dish.date <= to);

// false when no hall served in the filters which is not the same as nothing found
export function served({ days }: Loaded, halls: readonly Hall[], period: Period) {
  const ticked = new Set(halls);
  return days.some((dish) => within(dish, ticked, period));
}

export function pilesOf(
  { found, images, outlines }: Loaded,
  halls: readonly Hall[],
  period: Period,
): Pile[] {
  const ticked = new Set(halls);
  const shown = found.filter((d) => within(d.dish, ticked, period));
  const byClaim = d3.group(shown, (d) => d.claim);
  return CLAIMS.map((claim) => {
    const rows = byClaim.get(claim.key) ?? [];
    const kinds = d3
      .groups(rows, (d) => d.ingredient)
      .map(
        ([ingredient, group]): Kind => ({
          key: `${claim.key} ${ingredient}`,
          claim,
          ingredient,
          image: images.get(ingredient),
          outline: outlines.get(images.get(ingredient) ?? "") ?? WHOLE,
          n: group.length,
          dishes: d3
            .rollups(
              group,
              (same) => same.length,
              (d) => d.dish.dish_name,
            )
            .sort((a, b) => b[1] - a[1] || d3.ascending(a[0], b[0])),
        }),
      )
      .sort((a, b) => b.n - a.n || d3.ascending(a.ingredient, b.ingredient));
    return { ...claim, total: rows.length, kinds };
  });
}

export interface Spot {
  x: number;
  y: number;
}

// where circles rest when dropped one by one into the lowest place each can reach
// y is the height of the centre above the floor
export function heap(radii: number[], width: number) {
  const spots: Spot[] = [];
  radii.forEach((radius, i) => {
    let best = { x: width / 2, y: Number.POSITIVE_INFINITY };
    for (let x = radius; x <= Math.max(radius, width - radius); x += 1) {
      let y = radius;
      for (let j = 0; j < i; j++) {
        const reach = radius + radii[j];
        const apart = Math.abs(x - spots[j].x);
        if (apart < reach) y = Math.max(y, spots[j].y + Math.sqrt(reach ** 2 - apart ** 2));
      }
      const nearer = Math.abs(x - width / 2) < Math.abs(best.x - width / 2);
      if (y < best.y - 0.01 || (y < best.y + 0.01 && nearer)) best = { x, y };
    }
    spots.push(best);
  });
  return { spots, top: d3.max(spots, (spot, i) => spot.y + radii[i]) ?? 0 };
}

export interface Placed extends Pile {
  wide: boolean;
  width: number;
  radii: number[];
  spots: Spot[];
  top: number;
}

// what has the area of the count: the whole square picture or only the subject in it
export type Sizing = "picture" | "subject";

// one listing has the same area in every pile and the scale is set by the whole record
// the biggest picture spans four fifths of a column or the longest subject nearly all of it
// radii are half the side of each picture and gap is the room kept between two circles
// one puts every pile in a column of the whole width for a figure that shows one at a time
export function place(
  data: Loaded,
  piles: Pile[],
  width: number,
  sizing: Sizing = "picture",
  gap = 0,
  one = false,
) {
  const even = width >= 560;
  const columns = one ? 1 : even ? piles.length : 2;
  const narrow = (width - 16 * (columns - 1)) / columns;
  const placed = piles.map((pile): Placed => {
    const wide = !even && !one && pile.key === "alcohol";
    const room = wide ? width : narrow;
    const radii = pile.kinds.map(({ n, outline }) =>
      sizing === "subject"
        ? ((0.46 * narrow) / data.longest) * Math.sqrt(n / outline.fill)
        : ((0.4 * narrow) / Math.sqrt(data.biggest)) * Math.sqrt(n),
    );
    // a subject is dropped as a circle around itself and not around its picture
    const round = pile.kinds.map(({ outline }, i) =>
      sizing === "subject" ? radii[i] * Math.max(outline.w, outline.h) : radii[i] + gap / 2,
    );
    return { ...pile, wide, width: room, radii, ...heap(round, room) };
  });
  return { even, columns, placed };
}

// a guess at the height of a dropped pile that came within 14px of 65 piles measured in the browser
export function depth(pile: Placed) {
  const sides = pile.kinds.map(({ outline }, i) =>
    [outline.w, outline.h].map((s) => s * 2 * pile.radii[i]),
  );
  const area = d3.sum(sides, ([w, h]) => w * h);
  return area / pile.width + (d3.max(sides, ([w, h]) => Math.max(w, h)) ?? 0) / 2;
}

// the picture of an ingredient or the start of its name where there is none
export function picture(items: d3.Selection<HTMLButtonElement, Kind, d3.BaseType, unknown>) {
  items.each(function (kind) {
    const item = d3.select(this);
    if (kind.image)
      item.append("img").attr("src", kind.image).attr("alt", "").attr("draggable", "false");
    else item.classed("plain", true).text(kind.ingredient.slice(0, 3));
  });
}

// the alcohol claim is not a tag on a dish so its listings take no adjective
const TAGGED = {
  veg: "vegetarian ",
  vgn: "vegan ",
  glf: "gluten-free ",
  hal: "halal ",
  alcohol: "",
};

export const listings = (n: number, claim?: Claim) =>
  `${count(n)} ${claim ? TAGGED[claim.key] : ""}${n === 1 ? "listing" : "listings"}`;
export const dishCount = (n: number) => `${count(n)} ${n === 1 ? "dish" : "dishes"}`;
export const label = (kind: Kind) =>
  `${kind.ingredient}, ${listings(kind.n, kind.claim)} in ${dishCount(kind.dishes.length)}`;

export const most = (piles: Pile[]) =>
  d3.max(piles, (pile) => d3.max(pile.kinds, (kind) => kind.dishes[0][1])) ?? 1;

// the dishes behind one ingredient as bars on a scale shared by the whole figure
export function dishBars(
  panel: d3.Selection<HTMLDivElement, undefined, null, undefined>,
  kind: Kind,
  widest: number,
  limit: number,
) {
  panel.selectAll("*").remove();
  const head = panel.append("div").attr("class", "dish-head");
  if (kind.image) head.append("img").attr("src", kind.image).attr("alt", "");
  const title = head.append("div");
  title.append("div").attr("class", "dish-title").text(kind.ingredient);
  title.append("div").text(`${listings(kind.n, kind.claim)} · ${dishCount(kind.dishes.length)}`);

  const shown = kind.dishes.slice(0, limit);
  const rows = panel
    .append("div")
    .attr("class", "dish-bars")
    .selectAll("div")
    .data(shown)
    .join("div")
    .attr("class", "dish-row");
  rows
    .append("span")
    .attr("class", "dish-name")
    .text(([name]) => name);
  const tracks = rows.append("span").attr("class", "dish-track");
  tracks
    .append("span")
    .attr("class", "dish-bar")
    .style("width", ([, n]) => `${(n / widest) * 100}%`);
  tracks
    .append("span")
    .attr("class", "dish-n")
    .text(([, n]) => count(n));

  const rest = kind.dishes.slice(limit);
  if (rest.length > 0) {
    panel
      .append("div")
      .attr("class", "dish-rest")
      .text(`and ${dishCount(rest.length)} more, ${listings(d3.sum(rest, ([, n]) => n))}`);
  }
}

// what a cut-out stands for in a few words, for the card that follows the pointer
export function tip(
  card: d3.Selection<HTMLDivElement, undefined, null, undefined>,
  kind: Kind,
  hint: string,
) {
  card.selectAll("*").remove();
  card.append("div").attr("class", "tip-title").text(kind.ingredient);
  const counts = card.append("div").attr("class", "tip-counts");
  const adjective = TAGGED[kind.claim.key];
  for (const [n, noun] of [
    [kind.n, `${adjective}${kind.n === 1 ? "listing" : "listings"}`],
    [kind.dishes.length, kind.dishes.length === 1 ? "dish" : "dishes"],
  ] as const) {
    counts.append("span").attr("class", "tip-n").text(count(n));
    counts.append("span").text(noun);
  }
  card.append("div").attr("class", "tip-hint").text(hint);
}

// puts the card over a node or beside it where there is no room above
export function beside(card: HTMLElement, node: Element, root: HTMLElement) {
  const frame = root.getBoundingClientRect();
  const box = node.getBoundingClientRect();
  const gap = 8;
  const x = box.left - frame.left;
  const y = box.top - frame.top;
  let left = x + box.width / 2 - card.offsetWidth / 2;
  let top = y - gap - card.offsetHeight;
  if (top < 0) {
    const onLeft = x - gap - card.offsetWidth;
    left = onLeft >= 0 ? onLeft : x + box.width + gap;
    top = y + box.height / 2 - card.offsetHeight / 2;
    if (onLeft < 0 && left + card.offsetWidth > frame.width) {
      left = x + box.width / 2 - card.offsetWidth / 2;
      top = y + box.height + gap;
    }
  }
  // a gap from the edge of the figure because that can be the edge of the screen
  card.style.left = `${Math.max(gap, Math.min(left, frame.width - card.offsetWidth - gap))}px`;
  card.style.top = `${Math.max(0, top)}px`;
}

// the width in px of the full list where it stands beside the piles
export const PANE = 336;

type Root = d3.Selection<HTMLDivElement, undefined, null, undefined>;
type Items = d3.Selection<HTMLButtonElement, Kind, HTMLDivElement, undefined>;

// fades every cut-out that is not this ingredient in all piles
export function light(root: Root, items: Items, kind: Kind | undefined) {
  root.attr("data-lit", kind ? "" : null);
  items.attr("data-lit", (other) => (kind && other.ingredient === kind.ingredient ? "" : null));
}

// hover and focus preview an ingredient and a click keeps it
// escape or a click on the empty part of a pile lets it go
// over and out come from the pile because the browser only looks again when the mouse moves
export function choose(
  root: Root,
  items: Items,
  picked: State<string | null>,
  show: (kind: Kind | undefined, preview: boolean) => void,
) {
  const kept = () => items.data().find((kind) => kind.key === picked.getState());
  function rest() {
    items.attr("aria-pressed", (kind) => String(kind.key === picked.getState()));
    show(kept(), false);
  }
  items
    .on("over focus", (_event, kind) => show(kind, true))
    .on("out blur", rest)
    .on("click", (_event, kind) =>
      picked.setState(picked.getState() === kind.key ? null : kind.key),
    );
  root.on("click", (event) => {
    if ((event.target as Element).classList.contains("heap-box")) picked.setState(null);
  });
  // on the document because a cut-out picked with the mouse does not hold the focus
  const onKey = (event: KeyboardEvent) => {
    if (event.key === "Escape") picked.setState(null);
  };
  document.addEventListener("keydown", onKey);
  rest();
  const stop = picked.subscribe(rest);
  return () => {
    stop();
    document.removeEventListener("keydown", onKey);
  };
}
