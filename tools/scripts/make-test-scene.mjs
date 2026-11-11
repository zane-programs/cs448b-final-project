// Writes the binary files of the committed test scene (agents/web-app-spec.md §5.3):
//
//   public/scenes/test/splat.ply              a few thousand splats: floor, back wall, a counter,
//                                             and one "scanned object" for the cutout to remove
//   public/scenes/test/meshes/collision.glb   the same floor, wall and counter as plain boxes
//   public/scenes/test/meshes/tray.glb        a small replacement model, in an anchor's local frame
//   public/scenes/test/meshes/calibration.glb a block on the counter that only ?debug shows
//
//   node tools/scripts/make-test-scene.mjs        (run from the repository root)
//
// The output is a pure function of the numbers below (no randomness), so re-running it rewrites
// identical files. public/scenes/test/scene.json is written by hand and must agree with them.

import { mkdirSync, writeFileSync } from "node:fs";

const OUT = new URL("../../public/scenes/test/", import.meta.url);

// ---- The room, in the world frame of §5.1: +Y up, metres, floor at y = 0.

const FLOOR = { min: [-4, 0, -4], max: [4, 0, 4] };
const WALL = { min: [-4, 0, -4], max: [4, 3, -4] };
const COUNTER = { min: [-2, 0, -3.4], max: [2, 0.9, -2.6] };
// The scene.json cutout "scanned-object" is a box around exactly this.
const SCANNED_OBJECT = { min: [1.625, 0.95, -3.125], max: [1.875, 1.2, -2.875] };

const splats = [];

/**
 * Fills a box with a regular grid of splats `spacing` apart. An axis along which the box has no
 * extent gets one layer of flat splats, which is how a surface is made.
 */
function fill({ min, max }, spacing, colourAt) {
  const counts = [0, 1, 2].map((axis) => Math.round((max[axis] - min[axis]) / spacing));
  const start = [0, 1, 2].map((axis) => (counts[axis] === 0 ? min[axis] : min[axis] + spacing / 2));
  // A standard deviation of 0.6 × spacing makes neighbours overlap into a surface with no gaps.
  const sigma = counts.map((count) => (count === 0 ? 0.005 : spacing * 0.6));
  for (let i = 0; i < Math.max(counts[0], 1); i++) {
    for (let j = 0; j < Math.max(counts[1], 1); j++) {
      for (let k = 0; k < Math.max(counts[2], 1); k++) {
        const position = [start[0] + i * spacing, start[1] + j * spacing, start[2] + k * spacing];
        splats.push({ position, sigma, colour: colourAt(position) });
      }
    }
  }
}

// One-metre tiles, so that walking shows the floor moving.
const floorTile = ([x, , z]) =>
  (Math.floor(x) + Math.floor(z)) % 2 === 0 ? [0.56, 0.56, 0.53] : [0.4, 0.4, 0.38];

fill(FLOOR, 0.25, floorTile);
fill(WALL, 0.2, () => [0.2, 0.45, 0.6]);
fill({ min: [-2, 0, -2.6], max: [2, 0.9, -2.6] }, 0.1, () => [0.6, 0.4, 0.25]); // counter front
fill({ min: [-2, 0.9, -3.4], max: [2, 0.9, -2.6] }, 0.1, () => [0.8, 0.8, 0.78]); // counter top
fill(SCANNED_OBJECT, 0.05, () => [0.85, 0.25, 0.15]);

// ---- splat.ply: the usual 3D Gaussian splatting layout, without the optional fields.

const PLY_FIELDS = ["x", "y", "z", "f_dc_0", "f_dc_1", "f_dc_2", "opacity"].concat([
  "scale_0",
  "scale_1",
  "scale_2",
  "rot_0",
  "rot_1",
  "rot_2",
  "rot_3",
]);
const SH_C0 = 0.28209479177387814; // colour = 0.5 + SH_C0 × f_dc
const OPACITY = Math.log(0.99 / 0.01); // stored as a logit; this is 99% opaque

function writePly() {
  const header = [
    "ply",
    "format binary_little_endian 1.0",
    `element vertex ${splats.length}`,
    ...PLY_FIELDS.map((field) => `property float ${field}`),
    "end_header\n",
  ].join("\n");
  const values = new Float32Array(splats.length * PLY_FIELDS.length);
  splats.forEach(({ position, sigma, colour }, index) => {
    values.set(
      [
        ...position,
        ...colour.map((channel) => (channel - 0.5) / SH_C0),
        OPACITY,
        ...sigma.map(Math.log), // scales are stored as natural logs
        ...[1, 0, 0, 0], // rotation as w, x, y, z: none
      ],
      index * PLY_FIELDS.length,
    );
  });
  writeFileSync(new URL("splat.ply", OUT), Buffer.concat([Buffer.from(header), bytes(values)]));
}

// ---- .glb files: one mesh of boxes each, positions and triangle indices only.

// Corner n of a box has x = max if n & 1, y = max if n & 2, z = max if n & 4.
// Each face is two triangles, counter-clockwise seen from outside, so raycasts hit the outside.
const BOX_TRIANGLES = [4, 5, 7, 4, 7, 6, 1, 0, 2, 1, 2, 3, 1, 3, 7, 1, 7, 5].concat([
  0, 4, 6, 0, 6, 2, 2, 6, 7, 2, 7, 3, 0, 1, 5, 0, 5, 4,
]);

function writeGlb(name, boxes, material) {
  const positions = new Float32Array(boxes.length * 8 * 3);
  const indices = new Uint16Array(boxes.length * BOX_TRIANGLES.length);
  boxes.forEach(({ min, max }, box) => {
    for (let corner = 0; corner < 8; corner++) {
      const xyz = [0, 1, 2].map((axis) => (corner & (1 << axis) ? max[axis] : min[axis]));
      positions.set(xyz, (box * 8 + corner) * 3);
    }
    indices.set(
      BOX_TRIANGLES.map((corner) => box * 8 + corner),
      box * BOX_TRIANGLES.length,
    );
  });
  const corners = boxes.flatMap(({ min, max }) => [min, max]);
  const bound = (pick) => [0, 1, 2].map((axis) => pick(...corners.map((corner) => corner[axis])));

  const gltf = {
    asset: { version: "2.0", generator: "scripts/make-test-scene.mjs" },
    scene: 0,
    scenes: [{ nodes: [0] }],
    nodes: [{ name, mesh: 0 }],
    meshes: [{ primitives: [{ attributes: { POSITION: 0 }, indices: 1, material: 0 }] }],
    materials: [material],
    extensionsUsed: Object.keys(material.extensions ?? {}),
    accessors: [
      {
        bufferView: 0,
        componentType: 5126,
        count: positions.length / 3,
        type: "VEC3",
        min: bound(Math.min),
        max: bound(Math.max),
      },
      { bufferView: 1, componentType: 5123, count: indices.length, type: "SCALAR" },
    ],
    bufferViews: [
      { buffer: 0, byteOffset: 0, byteLength: positions.byteLength, target: 34962 },
      {
        buffer: 0,
        byteOffset: positions.byteLength,
        byteLength: indices.byteLength,
        target: 34963,
      },
    ],
    buffers: [{ byteLength: positions.byteLength + indices.byteLength }],
  };

  // A .glb is a 12-byte header, then a JSON chunk and a binary chunk, each padded to 4 bytes.
  const json = padTo4(Buffer.from(JSON.stringify(gltf)), 0x20);
  const binary = padTo4(Buffer.concat([bytes(positions), bytes(indices)]), 0);
  const uint32 = (...numbers) => bytes(new Uint32Array(numbers));
  const glb = Buffer.concat([
    uint32(0x46546c67, 2, 12 + 8 + json.length + 8 + binary.length), // "glTF", version 2, total size
    uint32(json.length, 0x4e4f534a), // "JSON"
    json,
    uint32(binary.length, 0x004e4942), // "BIN"
    binary,
  ]);
  writeFileSync(new URL(`meshes/${name}.glb`, OUT), glb);
}

function bytes(typedArray) {
  return Buffer.from(typedArray.buffer, typedArray.byteOffset, typedArray.byteLength);
}

function padTo4(buffer, fill) {
  return Buffer.concat([buffer, Buffer.alloc((4 - (buffer.length % 4)) % 4, fill)]);
}

// The proxy needs volume, not surfaces: the floor and wall become slabs behind their visible face.
const slabBelow = ({ min, max }) => ({ min: [min[0], min[1] - 0.1, min[2]], max });
const slabBehind = ({ min, max }) => ({ min: [min[0], min[1], min[2] - 0.1], max });

mkdirSync(new URL("meshes/", OUT), { recursive: true });
writePly();
writeGlb("collision", [slabBelow(FLOOR), slabBehind(WALL), COUNTER], { name: "proxy" });
// Unlit, so its colour on screen is exactly this colour. Local frame of §5.1: origin at the attach
// point, +Y the surface normal; it covers a 0.5 × 0.3 m anchor surface.
writeGlb("tray", [{ min: [-0.25, 0, -0.15], max: [0.25, 0.04, 0.15] }], {
  name: "tray",
  pbrMetallicRoughness: { baseColorFactor: [0.1, 0.1, 0.1, 1] },
  extensions: { KHR_materials_unlit: {} },
});
// A `debug: true` model, which only the ?debug view loads and shows, in world coordinates: a
// 0.2 m magenta block standing on the counter between two anchors, for e2e/smoke.spec.ts to see
// and to pick.
writeGlb("calibration", [{ min: [-0.7, 0.9, -3.1], max: [-0.5, 1.1, -2.9] }], {
  name: "calibration",
  pbrMetallicRoughness: { baseColorFactor: [1, 0, 1, 1] },
  extensions: { KHR_materials_unlit: {} },
});
console.log(
  `wrote ${splats.length} splats, collision.glb, tray.glb and calibration.glb to public/scenes/test/`,
);
