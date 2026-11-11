// The tags and attributes added for d3-scene (agents/d3-scene.md §5.2, §5.5): a tag of your own,
// models by address, fill and shading on models, matrix, face, the stored accessibility
// attributes, and <line>. <text> and <html> need a browser; e2e/ covers them.

import * as THREE from "three";
import { beforeEach, describe, expect, test } from "vitest";
import { ModelCache } from "../../../lib/world/ModelCache";
import { SceneDocument } from "../../../lib/world/SceneDocument";
import type { SceneEvent } from "../../../lib/world/SceneEvent";
import type { SceneNode, SceneSelection } from "../../../lib/world/SceneNode";
import { tag } from "../../../lib/world/tags";
import { useD3Clock } from "../../helpers/d3-clock";

const clock = useD3Clock();

/** d3's typings say `Element`; every node in these tests is a scene node. */
const nodeOf = (selection: { node(): unknown }) => selection.node() as SceneNode;
const meshesIn = (selection: { node(): unknown }) => {
  const meshes: THREE.Mesh[] = [];
  nodeOf(selection).object.traverse((child) => {
    if (child instanceof THREE.Mesh) meshes.push(child);
  });
  return meshes;
};
/** The one material of a mesh that must exist. */
function materialOf(mesh: THREE.Mesh | undefined): THREE.MeshBasicMaterial {
  if (!mesh) throw new Error("the node has no mesh");
  return mesh.material as THREE.MeshBasicMaterial;
}
const colourOf = (mesh: THREE.Mesh | undefined) => materialOf(mesh).color.getHexString();

/** A model of two red meshes, as a .glb with two parts would load. */
function twoPartModel(): THREE.Group {
  const part = () =>
    new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshBasicMaterial({ color: "red" }));
  return new THREE.Group().add(part(), part());
}

let fetched: string[];
let failing: Set<string>;
let world: SceneDocument;
let scene: SceneSelection;
beforeEach(() => {
  fetched = [];
  failing = new Set();
  const models = new ModelCache(async (url) => {
    fetched.push(url);
    if (failing.has(url)) throw new Error(`no file at ${url}`);
    return twoPartModel();
  });
  models.add("ready.glb", twoPartModel());
  world = new SceneDocument(new THREE.Group(), { models });
  scene = world.selection;
});

// One tag for the whole file: a tag name can be defined only once.
tag<THREE.Mesh<THREE.BoxGeometry, THREE.MeshBasicMaterial>>("test-flap", {
  create: () => new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshBasicMaterial()),
  attributes: {
    tilt: {
      get: (mesh) => mesh.rotation.x,
      set: (mesh, value) => {
        mesh.rotation.x = Number(value);
      },
    },
  },
});

describe("a tag of your own", () => {
  test("joins, takes its own attributes and the common ones, and transitions", () => {
    const flaps = scene
      .selectAll("test-flap")
      .data([0.2, 0.4])
      .join("test-flap")
      .attr("tilt", (d) => d)
      .attr("x", 3)
      .attr("fill", "blue");
    expect(flaps.size()).toBe(2);
    expect(nodeOf(flaps).object.rotation.x).toBe(0.2);
    expect(nodeOf(flaps).object.position.x).toBe(3);
    expect(flaps.attr("tilt")).toBe("0.2");
    expect(colourOf(meshesIn(flaps)[0])).toBe("0000ff");

    flaps.transition().duration(100).attr("tilt", 1);
    clock.advance(0);
    clock.advance(100);
    expect(nodeOf(flaps).object.rotation.x).toBeCloseTo(1, 9);
  });

  test("a name can be defined once, and must be a plain lower-case name", () => {
    const definition = { create: () => new THREE.Group() };
    expect(() => tag("test-flap", definition)).toThrow("<test-flap> is already defined");
    expect(() => tag("box", definition)).toThrow("<box> is already defined");
    expect(() => tag("Flap", definition)).toThrow("must start with a lower-case letter");
  });

  test("an unknown tag is an error that lists the tags there are", () => {
    expect(() => scene.append("flop")).toThrow(/unknown 3D tag <flop>.*box.*test-flap/);
  });
});

describe("<model href>", () => {
  test("a model that has already arrived is in place at once, and still announces load", async () => {
    let loads = 0;
    const model = scene
      .append("model")
      .attr("href", "ready.glb")
      .on("load", () => loads++);
    expect(meshesIn(model)).toHaveLength(2);
    expect(loads).toBe(0); // announced a moment later, so a listener added after href hears it
    await Promise.resolve();
    expect(loads).toBe(1);
  });

  test("a file is fetched once, however many nodes name it", async () => {
    const models = scene.selectAll("model").data([1, 2, 3]).join("model").attr("href", "tray.glb");
    await world.models.load("tray.glb");
    await Promise.resolve();
    expect(fetched).toEqual(["tray.glb"]);
    expect(meshesIn(models)).toHaveLength(2);
  });

  test("a file that cannot be read announces error, with the reason as its message", async () => {
    failing.add("missing.glb");
    const messages: string[] = [];
    scene
      .append("model")
      .on("error", (event) => messages.push((event as unknown as SceneEvent).message))
      .attr("href", "missing.glb");
    await world.models.load("missing.glb").catch(() => {});
    await Promise.resolve();
    expect(messages).toEqual(["no file at missing.glb"]);
  });

  test("fill set before the file arrives is applied when it does", async () => {
    const model = scene.append("model").attr("fill", "lime").attr("href", "tray.glb");
    expect(meshesIn(model)).toHaveLength(0);
    await world.models.load("tray.glb");
    await Promise.resolve();
    expect(meshesIn(model).map(colourOf)).toEqual(["00ff00", "00ff00"]);
  });

  test("fill tints every part of one node and leaves other nodes of the same model alone", () => {
    const first = scene.append("model").attr("href", "ready.glb");
    const second = scene.append("model").attr("href", "ready.glb");
    first.attr("fill", "blue");
    expect(meshesIn(first).map(colourOf)).toEqual(["0000ff", "0000ff"]);
    expect(meshesIn(second).map(colourOf)).toEqual(["ff0000", "ff0000"]);
    expect(first.attr("fill")).toBe("rgb(0,0,255)");
  });

  test("a material property replaces every part's material: where a custom shader goes in", () => {
    const material = new THREE.ShaderMaterial({ uniforms: { glow: { value: 0 } } });
    const model = scene.append("model").attr("href", "ready.glb").property("material", material);
    model.attr("u-glow", 0.5);
    expect(meshesIn(model).every((mesh) => mesh.material === material)).toBe(true);
    expect(material.uniforms.glow?.value).toBe(0.5);
  });
});

describe("shading", () => {
  test("swaps the kind of material and keeps the node's fill and opacity", () => {
    const box = scene.append("box").attr("fill", "red").attr("opacity", 0.5).attr("shading", "lit");
    const [mesh] = meshesIn(box);
    expect(materialOf(mesh)).toBeInstanceOf(THREE.MeshStandardMaterial);
    expect(colourOf(mesh)).toBe("ff0000");
    expect(materialOf(mesh).opacity).toBe(0.5);

    box.attr("shading", "toon");
    expect(meshesIn(box)[0]?.material).toBeInstanceOf(THREE.MeshToonMaterial);
    box.attr("shading", "flat");
    expect(meshesIn(box)[0]?.material).toBeInstanceOf(THREE.MeshBasicMaterial);
    expect(box.attr("shading")).toBe("flat");
  });

  test("an unknown kind is an error that names the kinds", () => {
    expect(() => scene.append("box").attr("shading", "glossy")).toThrow('"flat", "lit" or "toon"');
  });
});

describe("matrix", () => {
  test("sets the whole local transform, a shear included, and transitions", () => {
    // makeShear(xy, xz, yx, …): the third number moves x in proportion to y.
    const shear = new THREE.Matrix4().makeShear(0, 0, 0.5, 0, 0, 0);
    const box = scene.append("box").attr("matrix", shear.elements);
    const object = nodeOf(box).object;
    object.updateMatrixWorld(true);
    // Sheared, a point one metre up has moved half a metre along x.
    expect(new THREE.Vector3(0, 1, 0).applyMatrix4(object.matrixWorld).x).toBeCloseTo(0.5, 9);
    expect(box.attr("matrix")).toBe(shear.elements.join(","));

    // d3's typings take a vector in a transition only as a string; "a,b,c" is what d3 makes of
    // an array anyway.
    box.transition().duration(100).attr("matrix", new THREE.Matrix4().elements.join(","));
    clock.advance(0);
    clock.advance(100);
    expect(object.matrix.equals(new THREE.Matrix4())).toBe(true);
  });

  test("removing it gives the transform back to position, rotation and scale", () => {
    const box = scene.append("box").attr("x", 2).attr("matrix", new THREE.Matrix4().elements);
    box.attr("matrix", null);
    nodeOf(box).object.updateMatrixWorld(true);
    expect(nodeOf(box).object.matrixWorld.elements[12]).toBe(2);
  });
});

describe('face="camera"', () => {
  test("turns the node to the reader every frame, whatever its parent's turn", () => {
    const parent = scene.append("group").attr("ry", 1.2);
    const label = parent.append("plane").attr("face", "camera");
    world.camera.rotation.set(0.3, -0.7, 0, "YXZ");
    world.root.object.updateMatrixWorld(true);
    world.update();

    const turn = nodeOf(label).object.getWorldQuaternion(new THREE.Quaternion());
    expect(turn.angleTo(world.camera.quaternion)).toBeCloseTo(0, 9);
    expect(label.attr("face")).toBe("camera");

    // Taken out of the tree, or with the attribute removed, it is left alone.
    label.attr("face", null);
    expect(world.facing.size).toBe(0);
  });
});

test("screen-sized content keeps its pixel size off axis and under a scaled parent", () => {
  world.camera.fov = 60;
  world.camera.aspect = 1;
  world.camera.updateProjectionMatrix();
  world.viewHeight = 600;
  // A 200 px card is a 0.2 m plane before screen-size compensation (one px = one mm).
  const parent = scene.append("group").attr("scale", 2);
  const label = parent.append("plane").attr("position", [1, 0, -2]).attr("face", "camera");
  const node = nodeOf(label);
  world.screenSized.add(node);
  world.root.object.updateMatrixWorld(true);
  world.update();
  world.root.object.updateMatrixWorld(true);
  const left = new THREE.Vector3(-0.1, 0, 0)
    .applyMatrix4(node.object.matrixWorld)
    .project(world.camera);
  const right = new THREE.Vector3(0.1, 0, 0)
    .applyMatrix4(node.object.matrixWorld)
    .project(world.camera);
  expect((right.x - left.x) * 300).toBeCloseTo(200, 6);
});

describe("accessibility attributes", () => {
  test("are stored, read back and removed, as on an element", () => {
    const box = scene.append("box").attr("aria-label", "Bar a: 40").attr("role", "button");
    expect(box.attr("aria-label")).toBe("Bar a: 40");
    expect(box.attr("role")).toBe("button");
    box.attr("aria-label", null);
    expect(box.attr("aria-label")).toBeNull();
    expect(box.attr("tabindex")).toBeNull();
  });

  test("a change the accessibility layer shows moves the document's revision on", () => {
    const changed = (change: () => void) => {
      const before = world.revision;
      change();
      return world.revision > before;
    };
    const box = scene.append("box");
    expect(changed(() => box.attr("aria-label", "A bar"))).toBe(true);
    expect(changed(() => box.on("click", () => {}))).toBe(true);
    expect(changed(() => box.attr("visible", false))).toBe(true);
    expect(changed(() => box.remove())).toBe(true);
    // Where a mark is does not change what it is called.
    const other = scene.append("box");
    expect(changed(() => other.attr("x", 2).attr("fill", "red"))).toBe(false);
  });
});

describe("<line>", () => {
  test("its ends, stroke and width are attributes that read back and transition", () => {
    const line = scene
      .append("line")
      .attr("x2", 1)
      .attr("y2", 2)
      .attr("stroke", "red")
      .attr("stroke-width", 3);
    expect(line.attr("x1")).toBe("0");
    expect(line.attr("y2")).toBe("2");
    expect(line.attr("stroke")).toBe("rgb(255,0,0)");
    expect(line.attr("stroke-width")).toBe("3");

    line.transition().duration(100).attr("x2", 5);
    clock.advance(0);
    clock.advance(100);
    expect(line.attr("x2")).toBe("5");
    // The geometry holds both ends, as [x1, y1, z1, x2, y2, z2].
    const { geometry } = nodeOf(line).object as THREE.Mesh;
    const ends = geometry.getAttribute("instanceStart").array;
    expect(Array.from(ends).slice(0, 6)).toEqual([0, 0, 0, 5, 2, 0]);
  });
});
