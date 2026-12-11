import * as d3 from "d3";
import { defineState, type State } from "@/notebook/state";
import { type Dish, HALLS, type Hall } from "../data";

export const RESTRICTIONS = [
  { key: "veg", name: "Vegetarian", stage: "Vegetarian", short: "Veg" },
  { key: "vgn", name: "Vegan", stage: "Vegan", short: "Vegan" },
  { key: "glf", name: "Gluten-free", stage: "Gluten-free", short: "GF" },
  { key: "hal", name: "Halal", stage: "Halal", short: "Halal" },
  {
    key: "jain",
    name: "No onion, garlic or root vegetables",
    stage: "No allium/root",
    short: "No allium",
  },
] as const;
export type Restriction = (typeof RESTRICTIONS)[number]["key"];

// one person needs a dish to fit every ticked diet and a group needs it to fit any one of them
export type Party = "one" | "group";
export const party = defineState<Party>("one");

interface Stage {
  name: string;
  stage: string;
  short: string;
}
function stages(picked: Restriction[], who: Party): Stage[] {
  const ticked = RESTRICTIONS.filter((d) => picked.includes(d.key));
  if (who === "one") return ticked;
  return [{ name: `Any of ${ticked.map((d) => d.name).join(", ")}`, stage: "Fits anyone", short: "Anyone" }];
}

export function restrictionStates() {
  return {
    veg: defineState(true),
    vgn: defineState(false),
    glf: defineState(false),
    hal: defineState(false),
    jain: defineState(false),
  } satisfies Record<Restriction, State<boolean>>;
}

// each hall keeps its colour whatever its rank and all pass 3:1 on white
export const HALL_COLORS: Record<Hall, string> = {
  Arrillaga: "#2a6fbb",
  Branner: "#a8590f",
  EVGR: "#5f5a53",
  "Florence Moore": "#27825a",
  "Gerhard Casper": "#c8372d",
  Lakeside: "#7a4fb0",
  Ricker: "#1f8a99",
  Stern: "#b23a7a",
  Wilbur: "#7d7a12",
};
const SHORT: Partial<Record<Hall, string>> = {
  "Florence Moore": "FloMo",
  "Gerhard Casper": "Casper",
};

// the official site is the only source from this day on and earlier years over-represent arrillaga
export const FROM = new Date(Date.UTC(2026, 8, 15));
// the official halal tag is last published on this day
export const HALAL_TO = new Date(Date.UTC(2026, 9, 19));

// the halls publish no allium or root tag so this is the model's reading of an ingredient list
function value(dish: Dish, key: Restriction): boolean | undefined {
  if (key !== "jain") return dish[`labeled_${key}`];
  const fromList =
    dish.inference_basis === "own_ingredients" || dish.inference_basis === "dish_ingredients";
  return fromList && dish.inferred_root !== undefined ? !dish.inferred_root : undefined;
}

// the step where a dish leaves the stream and whether it was ruled out or had no value there
function exit(dish: Dish, picked: Restriction[], who: Party) {
  if (who === "group") {
    const answers = picked.map((key) => value(dish, key));
    if (answers.includes(true)) return null;
    return { step: 0, out: !answers.includes(undefined) };
  }
  for (let step = 0; step < picked.length; step++) {
    const answer = value(dish, picked[step]);
    if (answer === false) return { step, out: true };
    if (answer === undefined) return { step, out: false };
  }
  return null;
}

// every number is dishes per lunch or dinner at that hall on average so the parts add up
export interface HallAnswer {
  hall: Hall;
  meals: number;
  all: number;
  fit: number;
  out: number[];
  unknown: number[];
  listed: number;
  unlisted: number;
}

export interface Answer {
  halls: HallAnswer[];
  missing: Hall[];
  to: Date;
  all: number;
  fit: number;
  out: number[];
  unknown: number[];
  listed: number;
  unlisted: number;
}

export function answer(all: Dish[], picked: Restriction[], who: Party = "one"): Answer {
  const steps = stages(picked, who);
  const shown = all.filter(
    (d) => d.service_trusted && d.date >= FROM && (d.meal === "lunch" || d.meal === "dinner"),
  );
  const to = picked.includes("hal") ? HALAL_TO : (shown[shown.length - 1]?.date ?? FROM);
  const byHall = d3.group(
    shown.filter((d) => d.date <= to),
    (d) => d.dining_hall,
  );
  const halls: HallAnswer[] = [];
  for (const [hall, rows] of byHall) {
    const meals = new Set(rows.map((d) => `${+d.date} ${d.meal}`)).size;
    const out = steps.map(() => 0);
    const unknown = steps.map(() => 0);
    let fit = 0;
    for (const dish of rows) {
      const left = exit(dish, picked, who);
      if (!left) fit++;
      else if (left.out) out[left.step]++;
      else unknown[left.step]++;
    }
    halls.push({
      hall,
      meals,
      all: rows.length / meals,
      fit: fit / meals,
      out: out.map((n) => n / meals),
      unknown: unknown.map((n) => n / meals),
      listed: rows.length,
      unlisted: d3.sum(unknown),
    });
  }
  halls.sort((a, b) => b.fit - a.fit || HALLS.indexOf(a.hall) - HALLS.indexOf(b.hall));
  return {
    halls,
    missing: HALLS.filter((hall) => !byHall.has(hall)),
    to,
    all: d3.sum(halls, (d) => d.all),
    fit: d3.sum(halls, (d) => d.fit),
    out: steps.map((_, step) => d3.sum(halls, (d) => d.out[step])),
    unknown: steps.map((_, step) => d3.sum(halls, (d) => d.unknown[step])),
    listed: d3.sum(halls, (d) => d.listed),
    unlisted: d3.sum(halls, (d) => d.unlisted),
  };
}

const list = (names: readonly string[]) =>
  names.length < 3
    ? names.join(" or ")
    : `${names.slice(0, -1).join(", ")} or ${names[names.length - 1]}`;
const number = d3.format(".1f");
const day = d3.utcFormat("%-d %b %Y");

type Root = d3.Selection<HTMLDivElement, undefined, null, undefined>;
type Point = [number, number];

// a band between two vertical slices with smooth horizontal ends
function ribbon(x0: number, a: Point, x1: number, b: Point) {
  const mid = (x0 + x1) / 2;
  return `M${x0},${a[0]}C${mid},${a[0]} ${mid},${b[0]} ${x1},${b[0]}L${x1},${b[1]}C${mid},${b[1]} ${mid},${a[1]} ${x0},${a[1]}Z`;
}

const THIN = 1;

export function drawFlow(
  root: Root,
  result: Answer,
  picked: Restriction[],
  width: number,
  who: Party = "one",
) {
  const narrow = width < 560;
  const steps = stages(picked, who);
  const labelRight = narrow ? 104 : 170;
  const node = 6;
  const fan = narrow ? 40 : 100;
  const hallX = width - labelRight - node;
  const splitX = hallX - fan;
  const step = splitX / (steps.length + 1);
  const drop = Math.min(30, step * 0.45);
  const top = 48;
  const k = (narrow ? 150 : 200) / result.all;
  const h = (v: number) => v * k;
  const gap = narrow ? 16 : 22;
  const tagSpace = 14;

  // what is still in the stream before each step
  const remaining = [result.all];
  steps.forEach((_, i) => {
    remaining.push(remaining[i] - result.out[i] - result.unknown[i]);
  });

  const parts: { d: string; className: string; fill?: string }[] = [];
  const texts: { x: number; y: number; text: string; anchor: string; className: string }[] = [];
  const stageX = steps.map((_, i) => step * (i + 1));
  const label = (s: (typeof steps)[number]) => (narrow ? s.short : s.stage);

  texts.push({
    x: 0,
    y: top - 34,
    text: `${number(result.all)} dishes a meal`,
    anchor: "start",
    className: "quiz-flow-stage",
  });
  steps.forEach((s, i) => {
    const sx = stageX[i];
    texts.push({
      x: sx,
      y: i % 2 === 0 ? top - 6 : top - 20,
      text: label(s),
      anchor: "middle",
      className: "quiz-flow-stage",
    });
    const keep = top + h(remaining[i + 1]);
    const outY = keep + gap;
    let bottom = outY;
    if (h(result.out[i]) >= THIN) {
      parts.push({
        d: ribbon(sx, [keep, keep + h(result.out[i])], sx + drop, [outY, outY + h(result.out[i])]),
        className: "quiz-flow-out",
      });
      bottom = outY + h(result.out[i]);
      texts.push({
        x: sx + drop,
        y: bottom + 11,
        text: narrow || step < 80 ? number(result.out[i]) : `${number(result.out[i])} out`,
        anchor: "start",
        className: "quiz-flow-value",
      });
    }
    if (h(result.unknown[i]) >= THIN) {
      const from = keep + h(result.out[i]);
      const unknownY = bottom + tagSpace + 2;
      parts.push({
        d: ribbon(sx, [from, from + h(result.unknown[i])], sx + drop, [
          unknownY,
          unknownY + h(result.unknown[i]),
        ]),
        className: "quiz-flow-unknown",
      });
      texts.push({
        x: sx + drop,
        y: unknownY + h(result.unknown[i]) + 11,
        text: step < 80 ? `${number(result.unknown[i])}?` : `${number(result.unknown[i])} unknown`,
        anchor: "start",
        className: "quiz-flow-value",
      });
    }
  });
  const fitH = h(result.fit);
  // one outline for the whole main stream so no seams show between its steps
  const edge = stageX
    .map((sx, i) => `H${sx}V${top + h(remaining[i])}`)
    .reverse()
    .join("");
  parts.unshift({ d: `M0,${top}H${splitX}V${top + fitH}${edge}H0Z`, className: "quiz-flow-main" });

  // halls best first so the fan never crosses itself
  const slot = (d: HallAnswer) => Math.max(h(d.fit), 15);
  let at = top;
  let from = top;
  for (const d of result.halls) {
    const y = at + (slot(d) - h(d.fit)) / 2;
    if (h(d.fit) >= THIN) {
      parts.push({
        d: ribbon(splitX, [from, from + h(d.fit)], hallX, [y, y + h(d.fit)]),
        className: "quiz-flow-hall",
        fill: HALL_COLORS[d.hall],
      });
    }
    parts.push({
      d: `M${hallX},${y}h${node}v${Math.max(h(d.fit), 1)}h${-node}Z`,
      className: "quiz-flow-node",
      fill: HALL_COLORS[d.hall],
    });
    texts.push({
      x: hallX + node + 5,
      y: y + h(d.fit) / 2 + 4,
      text: `${narrow ? (SHORT[d.hall] ?? d.hall) : d.hall} ${number(d.fit)}`,
      anchor: "start",
      className: "quiz-flow-hall-label",
    });
    from += h(d.fit);
    at += slot(d) + 2;
  }

  const height = Math.ceil(Math.max(at, top + h(result.all) + gap + 2 * tagSpace + 12)) + 4;
  const svg = root
    .append("svg")
    .attr("class", "quiz-flow")
    .attr("width", width)
    .attr("height", height)
    .attr("viewBox", `0 0 ${width} ${height}`)
    .attr("role", "img")
    .attr("aria-label", flowText(result, steps));
  svg
    .append("g")
    .selectAll("path")
    .data(parts)
    .join("path")
    .attr("class", (d) => d.className)
    .attr("d", (d) => d.d)
    .attr("fill", (d) => d.fill ?? null);
  svg
    .append("g")
    .selectAll("text")
    .data(texts)
    .join("text")
    .attr("class", (d) => d.className)
    .attr("x", (d) => d.x)
    .attr("y", (d) => d.y)
    .attr("text-anchor", (d) => d.anchor)
    .text((d) => d.text);
}

function flowText(result: Answer, steps: Stage[]) {
  const stages = steps.map(
    (s, i) =>
      `${s.name}: ${number(result.out[i])} ruled out${result.unknown[i] >= 0.05 ? `, ${number(result.unknown[i])} with no tag` : ""}`,
  );
  const halls = result.halls.map((d) => `${d.hall} ${number(d.fit)}`).join(", ");
  return `Flow of ${number(result.all)} dishes per lunch or dinner across all halls. ${stages.join(". ")}. ${number(result.fit)} fit, split by hall: ${halls}.`;
}

// the open state of the notes survives a redraw
let notesOpen = false;

export function drawAnswer(
  root: Root,
  result: Answer,
  picked: Restriction[],
  width: number,
  who: Party = "one",
) {
  const group = who === "group";
  const best = number(result.halls[0]?.fit ?? 0);
  const top = best === "0.0" ? [] : result.halls.filter((d) => number(d.fit) === best);

  const answer = root.append("div").attr("class", "quiz-result").attr("aria-live", "polite");
  answer.append("p").attr("class", "quiz-kicker").text("Your best bet (based on the data)");
  const name = answer.append("p").attr("class", "quiz-hall");
  if (top.length === 0) name.text("None of them");
  top.forEach((d, i) => {
    if (i > 0) name.append("span").attr("class", "quiz-or").text(i === top.length - 1 ? " or " : ", ");
    name.append("span").style("color", HALL_COLORS[d.hall]).text(d.hall);
  });
  const sub = answer.append("p").attr("class", "quiz-sub");
  if (top.length === 0) sub.text(`No hall serves a dish for ${group ? "any" : "all"} of these.`);
  else {
    sub.append("span").attr("class", "quiz-number").text(best);
    sub
      .append("span")
      .text(
        ` dishes a meal ${group ? "at least one of you" : "you"} can eat${top.length > 1 ? ", each" : ""}`,
      );
  }

  drawFlow(root, result, picked, width, who);

  const notes = root
    .append("details")
    .attr("class", "quiz-notes")
    .property("open", notesOpen)
    .on("toggle", function () {
      notesOpen = this.open;
    });
  notes.append("summary").text("How this is counted");
  const lines = [
    `Average dishes per lunch or dinner, ${day(FROM)} to ${day(result.to)}.`,
    group ? "A dish counts if it fits any ticked diet." : "A dish counts if it fits every ticked diet.",
    "Dishes with no tag count as neither in nor out.",
    `Halal stops at ${day(HALAL_TO)}, when the tag ends.`,
    "Onion, garlic and root is a model's reading of ingredients.",
  ];
  if (result.missing.length > 0) lines.push(`${list(result.missing)} posted no menus.`);
  notes.append("ul").selectAll("li").data(lines).join("li").text((d) => d);
}

// the menus cannot show this so the reader is told outright
export function jainNote(root: Root) {
  const note = root.append("p").attr("class", "quiz-addendum");
  note.append("strong").text("For Jain-friendly food, go to Casper. ");
  note.append("span").text("It runs a Jain station at weekday lunch and dinner, ");
  note
    .append("a")
    .attr("href", "https://stanforddaily.com/2026/04/06/jain-friendly-options-dining-halls/")
    .attr("target", "_blank")
    .attr("rel", "noopener")
    .text("The Stanford Daily reports");
  note
    .append("span")
    .text(
      ", but the online menus never list it, so this ranking leaves it out. Casper closes at times, such as the end of the quarter.",
    );
}
