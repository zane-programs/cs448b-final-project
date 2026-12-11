import type * as D3 from "d3";

type Kind = "source" | "code" | "model" | "person";
type Side = "top" | "bottom" | "left" | "right";
type Spot = [column: number, row: number];

interface Node {
  id: string;
  kind: Kind;
  title: string;
  lines: string[];
  marks?: number;
  stack?: number;
  wide: Spot;
  narrow: number;
}

interface Edge {
  from: string;
  to: string;
  loop?: boolean;
  label?: string[];
  wide: [Side, Side];
  narrow: [Side, Side];
}

const KINDS: { kind: Kind; name: string }[] = [
  { kind: "source", name: "published menus" },
  { kind: "code", name: "code" },
  { kind: "model", name: "AI models" },
  { kind: "person", name: "Zane" },
];

// counts are from the transcripts and data/annotations/diet as of 2026-11-30
const NODES: Node[] = [
  {
    id: "eda",
    kind: "model",
    title: "First exploration",
    lines: ["Nov 2"],
    wide: [0, 0],
    narrow: 0,
  },
  {
    id: "v1",
    kind: "model",
    title: "v1 pipeline",
    lines: ["Nov 10–11", "120 Haiku labellers"],
    wide: [1, 0],
    narrow: 2,
  },
  {
    id: "gold",
    kind: "person",
    title: "Zane",
    lines: ["labelled 52 terms", "by hand"],
    wide: [2, 0],
    narrow: 1,
  },
  {
    id: "entree",
    kind: "source",
    title: "entree.today",
    lines: ["21,959 rows"],
    wide: [0, 1.15],
    narrow: 3,
  },
  {
    id: "stanfood",
    kind: "source",
    title: "Stanfood app",
    lines: ["172,962 rows"],
    wide: [0, 2.2],
    narrow: 4,
  },
  {
    id: "rde",
    kind: "source",
    title: "Official R&DE site",
    lines: ["28,917 rows"],
    wide: [0, 3.3],
    narrow: 5,
  },
  {
    id: "unify",
    kind: "code",
    title: "Unify",
    lines: ["Python + DuckDB"],
    wide: [1, 2.2],
    narrow: 6,
  },
  {
    id: "zane",
    kind: "person",
    title: "Zane",
    lines: ["set the three tiers"],
    wide: [3, 0],
    narrow: 7,
  },
  {
    id: "fable",
    kind: "model",
    title: "Fable orchestrator",
    lines: ["ran the agents,", "fixed code rules"],
    wide: [3, 1.05],
    narrow: 8,
  },
  {
    id: "haiku",
    kind: "model",
    title: "Haiku",
    lines: ["215 agents"],
    marks: 215,
    wide: [2, 2.2],
    narrow: 9,
  },
  {
    id: "sonnet",
    kind: "model",
    title: "Sonnet",
    lines: ["12 reviewers", "250 corrections"],
    stack: 12,
    wide: [3, 2.2],
    narrow: 10,
  },
  {
    id: "opus",
    kind: "model",
    title: "Opus",
    lines: ["2 checks", "180 corrections"],
    stack: 2,
    wide: [4, 2.2],
    narrow: 11,
  },
  {
    id: "build",
    kind: "code",
    title: "all_dishes.csv",
    lines: ["223,838 rows"],
    wide: [5, 2.2],
    narrow: 12,
  },
  {
    id: "article",
    kind: "code",
    title: "This article",
    lines: ["D3 + Next.js"],
    wide: [6, 2.2],
    narrow: 13,
  },
];

const EDGES: Edge[] = [
  { from: "eda", to: "v1", wide: ["right", "left"], narrow: ["right", "right"] },
  { from: "gold", to: "v1", wide: ["left", "right"], narrow: ["bottom", "top"] },
  { from: "v1", to: "unify", wide: ["bottom", "top"], narrow: ["left", "left"] },
  { from: "entree", to: "unify", wide: ["right", "left"], narrow: ["left", "left"] },
  { from: "stanfood", to: "unify", wide: ["right", "left"], narrow: ["left", "left"] },
  { from: "rde", to: "unify", wide: ["right", "left"], narrow: ["bottom", "top"] },
  { from: "unify", to: "haiku", wide: ["right", "left"], narrow: ["right", "right"] },
  { from: "zane", to: "fable", wide: ["bottom", "top"], narrow: ["bottom", "top"] },
  {
    from: "fable",
    to: "haiku",
    loop: true,
    label: ["once more: 4 terms", "and 2 dishes"],
    wide: ["left", "top"],
    narrow: ["bottom", "top"],
  },
  {
    from: "opus",
    to: "fable",
    loop: true,
    label: ["audit led to", "code fixes"],
    wide: ["top", "right"],
    narrow: ["left", "left"],
  },
  { from: "build", to: "article", wide: ["right", "left"], narrow: ["bottom", "top"] },
];

// the first exploration and v1 and the hand labels came before the pipeline that runs now
const EARLIER = ["eda", "v1", "gold"];

const LINE = 15;
const PAD = 9;

function marksHeight(node: Node) {
  return node.marks ? 2 * cloudRadius(node.marks) + 8 : 0;
}

const cloudRadius = (n: number) => 3.6 * Math.sqrt(n) + 2;

function boxHeight(node: Node) {
  return 2 * PAD + (1 + node.lines.length) * LINE + 4 + marksHeight(node);
}

// a stack is one small box per agent and the few Opus boxes are drawn larger than the many Sonnet ones
// they pile up when the chart runs left to right and sit in a row when it runs top to bottom
function unitSize(count: number, wide: boolean) {
  if (count > 4) return wide ? { w: 44, h: 10, gap: 4 } : { w: 13, h: 18, gap: 5 };
  return wide ? { w: 56, h: 22, gap: 8 } : { w: 40, h: 22, gap: 8 };
}

const captionHeight = (node: Node) => (node.stack ? (1 + node.lines.length) * LINE + 10 : 0);

export function flow(d3: typeof D3, width: number) {
  const wide = width >= 900;
  const boxWidth = wide ? Math.min(164, width / 7 - 26) : Math.min(240, width - 130);
  const columnWidth = width / 7;
  const placed = new Map(
    NODES.map((node) => {
      if (!node.stack) return [node.id, { ...node, w: boxWidth, h: boxHeight(node), cx: 0, cy: 0 }];
      const unit = unitSize(node.stack, wide);
      const along = node.stack * (wide ? unit.h : unit.w) + (node.stack - 1) * unit.gap;
      const w = wide ? unit.w : along;
      const h = wide ? along : unit.h;
      return [node.id, { ...node, w, h, cx: 0, cy: 0 }];
    }),
  );
  type Placed = Node & { w: number; h: number; cx: number; cy: number };

  if (wide) {
    for (const node of placed.values()) {
      node.cx = (node.wide[0] + 0.5) * columnWidth;
      node.cy = 72 + node.wide[1] * 118;
    }
  } else {
    let y = 30;
    for (const node of [...placed.values()].sort((a, b) => a.narrow - b.narrow)) {
      node.cx = width / 2;
      node.cy = y + node.h / 2;
      y += node.h + captionHeight(node) + (node.id === "fable" ? 58 : node.id === "v1" ? 52 : 34);
    }
  }

  const port = (node: Placed, side: Side): [number, number] => {
    if (side === "top") return [node.cx, node.cy - node.h / 2];
    if (side === "bottom") return [node.cx, node.cy + node.h / 2 + captionHeight(node)];
    if (side === "left") return [node.cx - node.w / 2, node.cy];
    return [node.cx + node.w / 2, node.cy];
  };
  const normal: Record<Side, [number, number]> = {
    top: [0, -1],
    bottom: [0, 1],
    left: [-1, 0],
    right: [1, 0],
  };

  // a cubic leaves and enters each box square to its side so bends and side loops share one rule
  const edges = EDGES.map((edge) => {
    const [out, into] = wide ? edge.wide : edge.narrow;
    const a = port(placed.get(edge.from) as Placed, out);
    const b = port(placed.get(edge.to) as Placed, into);
    const reach = out === into ? 46 : Math.max(18, Math.hypot(b[0] - a[0], b[1] - a[1]) * 0.4);
    const c1 = [a[0] + normal[out][0] * reach, a[1] + normal[out][1] * reach];
    const c2 = [b[0] + normal[into][0] * (reach + 6), b[1] + normal[into][1] * (reach + 6)];
    const end = [b[0] + normal[into][0] * 6, b[1] + normal[into][1] * 6];
    const mid = [
      (a[0] + 3 * c1[0] + 3 * c2[0] + end[0]) / 8,
      (a[1] + 3 * c1[1] + 3 * c2[1] + end[1]) / 8,
    ];
    return { ...edge, d: `M${a}C${c1} ${c2} ${end}`, mid, out };
  });

  const unitsOf = (node: Placed) => {
    const unit = unitSize(node.stack ?? 0, wide);
    return d3.range(node.stack ?? 0).map((i) => ({
      x: node.cx - node.w / 2 + (wide ? 0 : i * (unit.w + unit.gap)),
      y: node.cy - node.h / 2 + (wide ? i * (unit.h + unit.gap) : 0),
      w: unit.w,
      h: unit.h,
    }));
  };
  // a fan runs along the reading direction and bends only across it so its lines never cross
  const bend = (a: number[], b: number[]) => {
    const mid = wide ? (a[0] + b[0]) / 2 : (a[1] + b[1]) / 2;
    return wide ? `M${a}C${mid},${a[1]} ${mid},${b[1]} ${b}` : `M${a}C${a[0]},${mid} ${b[0]},${mid} ${b}`;
  };
  const haiku = placed.get("haiku") as Placed;
  const sonnet = placed.get("sonnet") as Placed;
  const opus = placed.get("opus") as Placed;
  const build = placed.get("build") as Placed;
  const into = (u: { x: number; y: number; w: number; h: number }) =>
    wide ? [u.x - 7, u.y + u.h / 2] : [u.x + u.w / 2, u.y - 7];
  const outOf = (u: { x: number; y: number; w: number; h: number }) =>
    wide ? [u.x + u.w, u.y + u.h / 2] : [u.x + u.w / 2, u.y + u.h];
  const sonnetUnits = unitsOf(sonnet);
  const opusUnits = unitsOf(opus);
  // every reviewer read Haiku's labels and their work met in one place before the two final checks
  const meet = wide
    ? [(sonnet.cx + sonnet.w / 2 + opus.cx - opus.w / 2) / 2, sonnet.cy]
    : port(sonnet, "bottom");
  const fans = [
    ...sonnetUnits.map((u) => ({ d: bend(port(haiku, wide ? "right" : "bottom"), into(u)), head: true })),
    ...(wide ? sonnetUnits.map((u) => ({ d: bend(outOf(u), meet), head: false })) : []),
    ...opusUnits.map((u) => ({ d: bend(meet, into(u)), head: true })),
    ...(wide
      ? opusUnits.map((u) => ({ d: bend(outOf(u), [build.cx - build.w / 2 - 7, build.cy]), head: u === opusUnits[0] }))
      : [{ d: bend(port(opus, "bottom"), [build.cx, build.cy - build.h / 2 - 7]), head: true }]),
  ];

  const earlier = EARLIER.map((id) => placed.get(id) as Placed);
  const group = {
    x: (d3.min(earlier, (node) => node.cx - node.w / 2) ?? 0) - 12,
    y: (d3.min(earlier, (node) => node.cy - node.h / 2) ?? 0) - 28,
    right: (d3.max(earlier, (node) => node.cx + node.w / 2) ?? 0) + 12,
    bottom: (d3.max(earlier, (node) => node.cy + node.h / 2) ?? 0) + 12,
  };

  const bottom = d3.max(placed.values(), (node) => node.cy + node.h / 2 + captionHeight(node)) ?? 0;
  const noteY = wide ? bottom + 30 : bottom + 26;
  const height = noteY + (wide ? 14 : 40);

  const svg = d3
    .create("svg")
    .attr("class", "flow")
    .attr("viewBox", [0, 0, width, height])
    .attr("width", width)
    .attr("height", height)
    .attr("aria-hidden", "true");

  const defs = svg.append("defs");
  for (const [id, colour] of [
    ["flow-arrow", "var(--color-ink-soft)"],
    ["flow-arrow-loop", "var(--color-accent)"],
  ]) {
    defs
      .append("marker")
      .attr("id", id)
      .attr("viewBox", "0 0 10 10")
      .attr("refX", 2)
      .attr("refY", 5)
      .attr("markerWidth", 7)
      .attr("markerHeight", 7)
      .attr("orient", "auto")
      .append("path")
      .attr("d", "M0,0L10,5L0,10z")
      .attr("fill", colour);
  }

  defs
    .append("pattern")
    .attr("id", "flow-hatch")
    .attr("patternUnits", "userSpaceOnUse")
    .attr("width", 7)
    .attr("height", 7)
    .attr("patternTransform", "rotate(45)")
    .append("line")
    .attr("class", "flow-hatch")
    .attr("y2", 7);

  // the hatched box sits behind its three boxes and is drawn twice so the hatch lies on the fill
  const old = svg.append("g").attr("class", "flow-earlier");
  for (const hatched of [false, true]) {
    old
      .append("rect")
      .attr("x", group.x)
      .attr("y", group.y)
      .attr("width", group.right - group.x)
      .attr("height", group.bottom - group.y)
      .attr("rx", 3)
      .classed("hatched", hatched);
  }
  old
    .append("text")
    .attr("class", "flow-line")
    .attr("x", group.x + 9)
    .attr("y", group.y + 17)
    .text("earlier pipeline, not what runs now");

  svg
    .append("g")
    .selectAll("path")
    .data(edges)
    .join("path")
    .attr("class", (d) => (d.loop ? "flow-edge loop" : "flow-edge"))
    .attr("d", (d) => d.d)
    .attr("marker-end", (d) => (d.loop ? "url(#flow-arrow-loop)" : "url(#flow-arrow)"));

  svg
    .append("g")
    .selectAll("path")
    .data(fans)
    .join("path")
    .attr("class", "flow-edge fan")
    .attr("d", (d) => d.d)
    .attr("marker-end", (d) => (d.head ? "url(#flow-arrow)" : null));

  const box = svg
    .append("g")
    .selectAll("g")
    .data(placed.values())
    .join("g")
    .attr("class", (d) => `flow-node ${d.kind}`)
    .attr("transform", (d) => `translate(${d.cx - d.w / 2},${d.cy - d.h / 2})`);

  const plain = box.filter((d) => !d.stack);
  const stacks = box.filter((d) => !!d.stack);

  plain
    .append("rect")
    .attr("width", (d) => d.w)
    .attr("height", (d) => d.h)
    .attr("rx", (d) => (d.kind === "person" ? 18 : 3));

  plain
    .append("text")
    .attr("class", "flow-title")
    .attr("x", PAD)
    .attr("y", PAD + 12)
    .text((d) => d.title);

  // the name and the counts of a stack go under it where a box would have had them inside
  stacks
    .selectAll("rect")
    .data((d) => unitsOf(d).map((u) => ({ ...u, x: u.x - (d.cx - d.w / 2), y: u.y - (d.cy - d.h / 2) })))
    .join("rect")
    .attr("x", (u) => u.x)
    .attr("y", (u) => u.y)
    .attr("width", (u) => u.w)
    .attr("height", (u) => u.h)
    .attr("rx", 2);
  stacks
    .append("text")
    .attr("class", "flow-title")
    .attr("text-anchor", "middle")
    .attr("x", (d) => d.w / 2)
    .attr("y", (d) => d.h + 20)
    .text((d) => d.title);
  stacks
    .append("text")
    .attr("class", "flow-line")
    .attr("text-anchor", "middle")
    .selectAll("tspan")
    .data((d) => d.lines.map((line, i) => ({ line, x: d.w / 2, y: d.h + 20 + (i + 1) * LINE })))
    .join("tspan")
    .attr("x", (t) => t.x)
    .attr("y", (t) => t.y)
    .text((t) => t.line);

  // one dot per Haiku agent in a sunflower spiral
  const cloud = plain.filter((d) => (d.marks ?? 0) > 0);
  cloud
    .selectAll("circle")
    .data((d) =>
      d3.range(d.marks ?? 0).map((i) => ({
        i,
        r: 3.6 * Math.sqrt(i + 0.5),
        a: i * 2.39996,
        cx: d.w / 2,
        cy: PAD + LINE + 6 + cloudRadius(d.marks ?? 0),
      })),
    )
    .join("circle")
    .attr("class", "flow-mark")
    .attr("cx", (m) => m.cx + m.r * Math.cos(m.a))
    .attr("cy", (m) => m.cy + m.r * Math.sin(m.a))
    .attr("r", 1.5);

  plain
    .append("text")
    .attr("class", "flow-line")
    .selectAll("tspan")
    .data((d) =>
      d.lines.map((line, i) => ({ line, y: PAD + 12 + LINE + 4 + marksHeight(d) + i * LINE })),
    )
    .join("tspan")
    .attr("x", PAD)
    .attr("y", (t) => t.y)
    .text((t) => t.line);

  // a side loop on a phone has no room beside it for words
  const leftOfCurve = (edge: Edge) => wide && edge.from === "fable";
  const labelled = edges.filter((d) => d.label && (wide || !d.loop || d.out === "bottom"));
  svg
    .append("g")
    .selectAll("text")
    .data(labelled)
    .join("text")
    .attr("class", "flow-label")
    .attr("text-anchor", (d) => (leftOfCurve(d) ? "end" : "start"))
    .selectAll("tspan")
    .data((d) => (d.label ?? []).map((line, i) => ({ d, line, i })))
    .join("tspan")
    .attr("x", ({ d }) => d.mid[0] + (leftOfCurve(d) ? -8 : 8))
    .attr("y", ({ d, i }) => d.mid[1] - 8 + i * 14)
    .text((t) => t.line);

  svg
    .append("text")
    .attr("class", "flow-note")
    .attr("x", wide ? (2 * columnWidth + 5 * columnWidth) / 2 : width / 2)
    .attr("y", noteY)
    .attr("text-anchor", "middle")
    .selectAll("tspan")
    .data(
      wide
        ? ["No person checked the labels row by row."]
        : ["No person checked the", "labels row by row."],
    )
    .join("tspan")
    .attr("x", wide ? 3.5 * columnWidth : width / 2)
    .attr("dy", (_, i) => (i ? 17 : 0))
    .text(String);

  const root = d3.create("div").attr("class", "flow-figure");
  root
    .append("div")
    .attr("class", "chart-legend flow-legend")
    .selectAll("span")
    .data([...KINDS, { kind: "earlier", name: "earlier pipeline" }])
    .join("span")
    .attr("class", (d) => d.kind)
    .text((d) => d.name);
  root.append(() => svg.node());
  return root.node() as HTMLDivElement;
}
