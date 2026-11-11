// scene.json: its types and its validation (docs/architecture.md §5.2).
//
// The types below are the definition of SceneManifest. The valibot schema after them must produce
// something assignable to it; parseManifest returns the parsed value as a SceneManifest, so the
// compiler checks that the two agree.
//
// This file is also run directly by Node (scripts/validate-scene.ts), so keep it to erasable
// TypeScript and to one runtime import, valibot. No DOM, no three.js, no other src/ file.

import * as v from "valibot";

// ---- What scene.json holds (docs/architecture.md §13.1)

export type Vec2 = readonly [number, number];
export type Vec3 = readonly [number, number, number];
/** x, y, z, w */
export type Quat = readonly [number, number, number, number];

export interface Pose {
  /** World metres on the floor plane. */
  x: number;
  z: number;
  /** Radians about +Y. 0 looks along -Z; positive turns left. */
  yaw: number;
  /** Radians. Positive looks up. Clamped to ±60°. */
  pitch: number;
}

export interface Transform {
  position: Vec3;
  quaternion: Quat;
  scale: number;
}

export interface SceneManifest {
  version: 1;
  id: string;
  /** If present, asset URLs resolve against this instead of the manifest URL. */
  assetBase?: string;
  /** May be empty. */
  splats: SplatAsset[];
  splatRender: {
    antialiased: boolean;
    maxSh: { desktop: 0 | 1 | 2 | 3; phone: 0 | 1 | 2 | 3 };
  };
  cutouts: Cutout[];
  models: ModelAsset[];
  anchors: Anchor[];
  views: View[];
  nav: NavSpec;
  /** Capture provenance. Not interpreted. */
  capture?: Record<string, unknown>;
}

export interface SplatAsset {
  id: string;
  /** .rad when `paged`; otherwise .spz, .ply or .sog. */
  url: string;
  /** true only for a .rad built by Spark's build-lod. */
  paged: boolean;
  /** Default identity. The real scan omits it: the frame is baked into the file. */
  transform?: Transform;
}

export interface Cutout {
  id: string;
  shape: "box" | "sphere";
  /** Centre, world metres. */
  position: Vec3;
  quaternion: Quat;
  /** Box: full extents along local x, y, z. Sphere: size[0] is the diameter. */
  size: Vec3;
  /** Metres. Default 0.02. */
  softEdge?: number;
  /** Default true. */
  enabled?: boolean;
}

export interface ModelAsset {
  /** Used by `<model src="id">`. */
  id: string;
  url: string;
  /** Load only with ?debug, and show it at the world origin. */
  debug?: boolean;
}

export interface Anchor {
  /** Stable id shared with the data, e.g. "S03-W2". Becomes the scene node's id. */
  id: string;
  /** Open set: "tray_well", "station", "screen", ... Becomes a class on the scene node. */
  type: string;
  station?: string;
  label?: string;
  /** Attach point, world metres. */
  position: Vec3;
  /** Local +Y = surface normal, +Z = toward the diner, +X = the diner's right. */
  quaternion: Quat;
  /** Usable extent along local X (width) and local Z (depth), centred on `position`. */
  surface?: { width: number; depth: number };
  /** Presence inside this radius (metres, on the floor) sets Navigation's zone. */
  trigger?: { radius: number };
  /** Not interpreted. */
  meta?: Record<string, unknown>;
}

export interface View {
  id: string;
  label?: string;
  pose: Pose;
}

export interface NavSpec {
  eyeHeight: number;
  /** Player collision radius, metres. */
  radius: number;
  /** Outer boundaries as [x, z] lists. */
  walkable: Vec2[][];
  /** Holes as [x, z] lists. */
  obstacles: Vec2[][];
  spawn: Pose;
  /** collision.glb: pick occlusion and debug picking. Never rendered outside ?debug. */
  proxy?: string;
}

// ---- The schema

const positive = v.pipe(v.number(), v.gtValue(0));
const vec2 = v.strictTuple([v.number(), v.number()]);
const vec3 = v.strictTuple([v.number(), v.number(), v.number()]);
const quat = v.strictTuple([v.number(), v.number(), v.number(), v.number()]);
const size3 = v.strictTuple([positive, positive, positive]);
const polygon = v.pipe(v.array(vec2), v.minLength(3, "a polygon needs at least 3 points"));
const shDegree = v.picklist([0, 1, 2, 3]);
const freeForm = v.record(v.string(), v.unknown());
// Anchor ids and types become the id and class of a scene node, where D3 selects them as "#id" and
// ".type"; the same rule for every id keeps them all safe to use that way.
const name = v.pipe(v.string(), v.regex(/^[A-Za-z_][\w-]*$/, "use letters, digits, _ and - only"));

const pose = v.strictObject({
  x: v.number(),
  z: v.number(),
  yaw: v.number(),
  pitch: v.number(),
});

const splat = v.pipe(
  v.strictObject({
    id: name,
    url: v.string(),
    paged: v.boolean(),
    transform: v.optional(v.strictObject({ position: vec3, quaternion: quat, scale: positive })),
  }),
  // Paged loading reads Spark's own LoD format by byte range; no other format supports it.
  v.forward(
    v.check((s) => !s.paged || /\.rad$/i.test(s.url), "paged is true, so url must end in .rad"),
    ["paged"],
  ),
);

const cutout = v.strictObject({
  id: name,
  shape: v.picklist(["box", "sphere"]),
  position: vec3,
  quaternion: quat,
  size: size3,
  softEdge: v.optional(v.pipe(v.number(), v.minValue(0))),
  enabled: v.optional(v.boolean()),
});

const model = v.strictObject({
  id: name,
  url: v.string(),
  debug: v.optional(v.boolean()),
});

const anchor = v.strictObject({
  id: name,
  type: name,
  station: v.optional(v.string()),
  label: v.optional(v.string()),
  position: vec3,
  quaternion: quat,
  surface: v.optional(v.strictObject({ width: positive, depth: positive })),
  trigger: v.optional(v.strictObject({ radius: positive })),
  meta: v.optional(freeForm),
});

const view = v.strictObject({
  id: name,
  label: v.optional(v.string()),
  pose,
});

/** A list whose items each have an id nothing else in the list has: ids are how things are found. */
function listOf<Item extends v.GenericSchema<unknown, { id: string }>>(item: Item) {
  return v.pipe(
    v.array(item),
    v.checkItems(
      (entry, index, all) => all.findIndex((other) => other.id === entry.id) === index,
      "this id is already used earlier in the list",
    ),
  );
}

const manifestSchema = v.strictObject({
  version: v.literal(1),
  id: name,
  assetBase: v.optional(v.pipe(v.string(), v.endsWith("/", "must end with a /"))),
  splats: listOf(splat),
  splatRender: v.strictObject({
    antialiased: v.boolean(),
    maxSh: v.strictObject({ desktop: shDegree, phone: shDegree }),
  }),
  cutouts: listOf(cutout),
  models: listOf(model),
  anchors: listOf(anchor),
  views: listOf(view),
  nav: v.strictObject({
    eyeHeight: positive,
    radius: positive,
    walkable: v.array(polygon),
    obstacles: v.array(polygon),
    spawn: pose,
    proxy: v.optional(v.string()),
  }),
  capture: v.optional(freeForm),
});

/**
 * Checks a parsed scene.json and returns it with every asset URL made absolute: resolved against
 * `assetBase` if the manifest has one, otherwise against `manifestUrl` (which must be absolute).
 * Throws an Error whose message names each offending path, e.g. "anchors.3.position.1: …".
 */
export function parseManifest(json: unknown, manifestUrl: string): SceneManifest {
  const result = v.safeParse(manifestSchema, json);
  if (!result.success) {
    const lines = result.issues.map(
      (issue) => `${v.getDotPath(issue) ?? "scene"}: ${issue.message}`,
    );
    throw new Error(lines.join("\n"));
  }
  const manifest: SceneManifest = result.output;

  const base = new URL(manifest.assetBase ?? manifestUrl, manifestUrl);
  const absolute = (url: string) => new URL(url, base).href;
  for (const entry of manifest.splats) entry.url = absolute(entry.url);
  for (const entry of manifest.models) entry.url = absolute(entry.url);
  if (manifest.nav.proxy !== undefined) manifest.nav.proxy = absolute(manifest.nav.proxy);
  return manifest;
}
