// Real d3-selection on scene nodes: structure, selectors, attributes and the calls that must fail.
// Transitions are in SceneNode.transitions.test.ts.

import type * as d3 from "d3";
import * as THREE from "three";
import { beforeEach, describe, expect, test } from "vitest";
import type { Anchor } from "../../../lib/render/Manifest";
import { ModelCache } from "../../../lib/world/ModelCache";
import { SceneDocument } from "../../../lib/world/SceneDocument";
import type { SceneNode, SceneSelection } from "../../../lib/world/SceneNode";

interface Row {
  id: string;
  value: number;
}
const rows = (...ids: string[]): Row[] => ids.map((id, i) => ({ id, value: i * 10 }));

const warmerModel = new THREE.Group().add(new THREE.Mesh());
let root: SceneNode;
let scene: SceneSelection;
beforeEach(() => {
  const models = new ModelCache(() => Promise.reject(new Error("no such file")));
  models.add("warmer.glb", warmerModel);
  ({ root, selection: scene } = new SceneDocument(new THREE.Group(), { models }));
});

/** The ids of a node's children, in document order. */
const childIds = (node: SceneNode = root) => node.children.map((child) => child.getAttribute("id"));
/** d3's typings say `Element`; every node in these tests is a scene node. */
const nodeOf = (selection: { node(): unknown }) => selection.node() as SceneNode;
/** The three.js objects under a node's object must be exactly its children's objects. */
function expectObjectsToMirrorNodes(node: SceneNode) {
  expect(new Set(node.object.children)).toEqual(new Set(node.children.map((c) => c.object)));
  expect(node.object.children).toHaveLength(node.children.length);
}

describe("joins and structure", () => {
  test("the anchor join in SceneView makes one positioned, selectable group per anchor", () => {
    const anchors: Pick<Anchor, "id" | "type" | "position" | "quaternion">[] = [
      { id: "S03", type: "station", position: [4.2, 0.9, -2.5], quaternion: [0, 0, 0, 1] },
      { id: "S03-W2", type: "tray_well", position: [4, 1, -2], quaternion: [0, 1, 0, 0] },
    ];
    const join = () =>
      scene
        .selectAll<d3.BaseType, (typeof anchors)[number]>("group.anchor")
        .data(anchors, (d) => d.id)
        .join("group")
        .attr("id", (d) => d.id)
        .attr("class", (d) => `anchor ${d.type}`)
        .attr("position", (d) => d.position)
        .attr("quaternion", (d) => d.quaternion);
    join();
    join(); // a second run finds the same nodes and adds none

    expect(childIds()).toEqual(["S03", "S03-W2"]);
    const well = scene.select("#S03-W2");
    expect(well.datum()).toBe(anchors[1]);
    expect(scene.selectAll(".tray_well").nodes()).toEqual([well.node()]);
    expect(nodeOf(well).object.position.toArray()).toEqual([4, 1, -2]);
    expect(nodeOf(well).object.quaternion.toArray()).toEqual([0, 1, 0, 0]);
    expect(nodeOf(well).object.parent).toBe(root.object);
  });

  test("a keyed join enters, updates, exits and reorders, and the three.js scene follows", () => {
    const draw = (data: Row[]) =>
      scene
        .selectAll<d3.BaseType, Row>("box")
        .data(data, (d) => d.id)
        .join("box")
        .attr("id", (d) => d.id)
        .attr("x", (_d, i) => i);

    draw(rows("a", "b", "c"));
    expect(childIds()).toEqual(["a", "b", "c"]);
    expectObjectsToMirrorNodes(root);
    const a = root.querySelector("#a");
    const b = root.querySelector("#b");

    const drawn = draw(rows("c", "a", "d"));
    expect(childIds()).toEqual(["c", "a", "d"]);
    expect(root.querySelector("#a")).toBe(a); // updated in place, not recreated
    expect(a?.object.position.x).toBe(1);
    expect(b?.parentNode).toBe(null);
    expect(b?.object.parent).toBe(null);
    expectObjectsToMirrorNodes(root);
    expect(drawn.data().map((d) => d.id)).toEqual(["c", "a", "d"]);
  });

  test("join with enter, update and exit functions calls each for the right nodes", () => {
    const draw = (data: Row[]) =>
      scene
        .selectAll<d3.BaseType, Row>("box")
        .data(data, (d) => d.id)
        .join(
          (enter) => enter.append("box").attr("id", (d) => d.id),
          (update) => update.attr("class", "updated"),
          (exit) => exit.attr("class", "exited"),
        );
    draw(rows("a", "b"));
    draw(rows("b", "c"));
    // With an exit function that does not remove, the exiting node stays where it was.
    expect(root.children.map((n) => [n.getAttribute("id"), n.getAttribute("class")])).toEqual([
      ["a", "exited"],
      ["b", "updated"],
      ["c", null],
    ]);
  });

  test("a join over nodes of several parents leaves nodes that are in order where they are", () => {
    const left = scene.append("group");
    const right = scene.append("group");
    left.append("box").attr("id", "a");
    right.append("box").attr("id", "b");
    right.append("box").attr("id", "c");

    // join() ends in order(), which would move a node it believed to be out of document order.
    scene
      .selectAll("box")
      .data(rows("a", "b", "c"))
      .join("box");

    expect(childIds(nodeOf(left))).toEqual(["a"]);
    expect(childIds(nodeOf(right))).toEqual(["b", "c"]);
  });

  test("sort, raise, lower, insert, append and remove move nodes as in the DOM", () => {
    const group = scene.append("group");
    const boxes = group
      .selectAll<d3.BaseType, Row>("box")
      .data(rows("a", "b", "c", "d"))
      .join("box")
      .attr("id", (d) => d.id);
    const order = () => childIds(nodeOf(group));

    boxes.sort((p, q) => q.value - p.value);
    expect(order()).toEqual(["d", "c", "b", "a"]);
    boxes.filter((d) => d.id === "c").raise();
    expect(order()).toEqual(["d", "b", "a", "c"]);
    boxes.filter((d) => d.id === "a").lower();
    expect(order()).toEqual(["a", "d", "b", "c"]);
    group.insert("sphere", "#b").attr("id", "s");
    expect(order()).toEqual(["a", "d", "s", "b", "c"]);
    group.append("cylinder").attr("id", "last");
    expect(order()).toEqual(["a", "d", "s", "b", "c", "last"]);
    group.select("#s").remove();
    boxes.filter((d) => d.id === "a").remove();
    expect(order()).toEqual(["d", "b", "c", "last"]);
    expectObjectsToMirrorNodes(nodeOf(group));
  });

  test("select() hands down the parent's datum only when the parent has one", () => {
    const group = scene.append("group");
    const boxes = group.selectAll("box").data(rows("a", "b")).join("box");

    // The group has no datum, so the box keeps its own. (d3 decides with `"__data__" in node`.)
    expect(group.select("box").datum()).toEqual({ id: "a", value: 0 });

    group.datum({ id: "parent", value: 1 });
    expect(group.select("box").datum()).toEqual({ id: "parent", value: 1 });
    expect(boxes.data().map((d) => d.id)).toEqual(["parent", "b"]);
  });
});

describe("selectors and classes", () => {
  test("*, tag, .class, #id and compounds select what they would in the DOM", () => {
    const anchor = scene.append("group").attr("id", "S03-W2").attr("class", "anchor tray_well");
    const hot = anchor.append("box").attr("class", "bar hot");
    anchor.append("box").attr("class", "bar");
    anchor.append("sphere");

    expect(scene.selectAll("*").size()).toBe(4);
    expect(scene.selectAll("box").size()).toBe(2);
    expect(scene.selectAll(".bar").size()).toBe(2);
    expect(scene.selectAll("box.bar.hot").nodes()).toEqual([hot.node()]);
    expect(scene.selectAll("sphere.bar").size()).toBe(0);
    expect(scene.select("#S03-W2").node()).toBe(anchor.node());
    expect(scene.select("group#S03-W2.anchor").node()).toBe(anchor.node());
    expect(scene.select("box#S03-W2").empty()).toBe(true);
    expect(scene.select("box").node()).toBe(hot.node()); // a descendant, not only a child

    expect(scene.selectChildren().nodes()).toEqual([anchor.node()]);
    expect(scene.selectChildren("box").size()).toBe(0);
    expect(anchor.selectChildren("box").size()).toBe(2);
    expect(anchor.selectChild().node()).toBe(hot.node());
    expect(anchor.selectChild("sphere").size()).toBe(1);
    expect(anchor.selectAll("*").filter(".hot").nodes()).toEqual([hot.node()]);
  });

  test("classed adds, removes and tests class names through the class attribute", () => {
    const box = scene.append("box").attr("class", "bar");
    box.classed("hot big", true);
    expect(box.attr("class")).toBe("bar hot big");
    expect(box.classed("hot")).toBe(true);
    expect(scene.selectAll(".big").size()).toBe(1);

    box.classed("bar hot", false);
    expect(box.attr("class")).toBe("big");
    expect(box.classed("hot")).toBe(false);

    box.attr("class", null);
    expect(box.attr("class")).toBe(null);
    expect(scene.selectAll(".big").size()).toBe(0);
  });
});

describe("attributes", () => {
  // name, value given to .attr(), how to read the three.js object, what it should hold,
  // and what .attr(name) reads back.
  const cases: [string, unknown, (mesh: THREE.Mesh) => unknown, unknown, string][] = [
    ["x", 1.5, (o) => o.position.toArray(), [1.5, 0, 0], "1.5"],
    ["y", 2.5, (o) => o.position.toArray(), [0, 2.5, 0], "2.5"],
    ["z", -3, (o) => o.position.toArray(), [0, 0, -3], "-3"],
    ["width", 2, (o) => o.scale.toArray(), [2, 1, 1], "2"],
    ["height", 3, (o) => o.scale.toArray(), [1, 3, 1], "3"],
    ["depth", 4, (o) => o.scale.toArray(), [1, 1, 4], "4"],
    ["scale", 0.5, (o) => o.scale.toArray(), [0.5, 0.5, 0.5], "0.5"],
    ["rx", 0.1, (o) => o.rotation.toArray(), [0.1, 0, 0, "XYZ"], "0.1"],
    ["ry", 0.2, (o) => o.rotation.toArray(), [0, 0.2, 0, "XYZ"], "0.2"],
    ["rz", 0.3, (o) => o.rotation.toArray(), [0, 0, 0.3, "XYZ"], "0.3"],
    ["position", [1, 2, 3], (o) => o.position.toArray(), [1, 2, 3], "1,2,3"],
    ["position", "4,5,6", (o) => o.position.toArray(), [4, 5, 6], "4,5,6"],
    ["size", [1, 2, 3], (o) => o.scale.toArray(), [1, 2, 3], "1,2,3"],
    [
      "rotation",
      [0.1, 0.2, 0.3],
      (o) => o.rotation.toArray(),
      [0.1, 0.2, 0.3, "XYZ"],
      "0.1,0.2,0.3",
    ],
    ["quaternion", [0, 1, 0, 0], (o) => o.quaternion.toArray(), [0, 1, 0, 0], "0,1,0,0"],
    ["visible", false, (o) => o.visible, false, "false"],
    ["opacity", 0.25, (o) => (o.material as THREE.Material).opacity, 0.25, "0.25"],
    ["fill", "steelblue", (o) => colorOf(o).getHexString(), "4682b4", "rgb(70,130,180)"],
    ["fill", "#ff0000", (o) => colorOf(o).getHexString(), "ff0000", "rgb(255,0,0)"],
  ];
  const colorOf = (mesh: THREE.Mesh) => (mesh.material as THREE.MeshBasicMaterial).color;

  test.each(cases)(
    "%s = %j writes the three.js object and reads back as a string",
    (name, value, read, held, text) => {
      const box = scene.append("box").attr(name, value as string);
      expect(read(nodeOf(box).object as THREE.Mesh)).toEqual(held);
      expect(box.attr(name)).toBe(text);
    },
  );

  // tag, then the corners of its bounding box at scale 1 (§3.3).
  const shapes: [string, number[], number[]][] = [
    ["box", [-0.5, 0, -0.5], [0.5, 1, 0.5]], // stands on y = 0, so height grows upward
    ["cylinder", [-0.5, 0, -0.5], [0.5, 1, 0.5]],
    ["sphere", [-0.5, -0.5, -0.5], [0.5, 0.5, 0.5]],
    ["plane", [-0.5, -0.5, 0], [0.5, 0.5, 0]],
  ];

  test.each(shapes)("a %s is the unit shape the spec gives it", (tag, min, max) => {
    const bounds = new THREE.Box3().setFromObject(nodeOf(scene.append(tag)).object);
    expect(bounds.min.toArray()).toEqual(min.map((v) => expect.closeTo(v)));
    expect(bounds.max.toArray()).toEqual(max.map((v) => expect.closeTo(v)));
  });

  test("opacity below 1 switches the material to blending after the splats, and back", () => {
    const box = scene.append("box");
    const mesh = nodeOf(box).object as THREE.Mesh<THREE.BufferGeometry, THREE.MeshBasicMaterial>;
    expect([mesh.material.transparent, mesh.material.depthWrite, mesh.renderOrder]).toEqual([
      false,
      true,
      0,
    ]);

    box.attr("opacity", 0.5);
    expect(mesh.material.transparent).toBe(true);
    expect(mesh.material.depthWrite).toBe(false);
    expect(mesh.renderOrder).toBeGreaterThan(0);

    box.attr("opacity", 1);
    expect([mesh.material.transparent, mesh.material.depthWrite, mesh.renderOrder]).toEqual([
      false,
      true,
      0,
    ]);
  });

  test("opacity leaves an alphaHash material in the opaque pass", () => {
    const material = new THREE.MeshBasicMaterial({ alphaHash: true });
    const mesh = scene.append("mesh").property("material", material).attr("opacity", 0.5);
    expect(material.opacity).toBe(0.5);
    expect([material.transparent, material.depthWrite]).toEqual([false, true]);
    expect(nodeOf(mesh).object.renderOrder).toBe(0);
  });

  test("each primitive has its own material", () => {
    const first = nodeOf(scene.append("sphere").attr("fill", "red")).object as THREE.Mesh;
    const second = nodeOf(scene.append("sphere")).object as THREE.Mesh;
    expect(colorOf(second).getHexString()).toBe("ffffff");
    expect(second.geometry).toBe(first.geometry);
  });

  test("a mesh takes a geometry, a material and u-* uniforms", () => {
    const geometry = new THREE.PlaneGeometry(2, 2);
    const material = new THREE.ShaderMaterial({ uniforms: { progress: { value: 0 } } });
    const mesh = scene
      .append("mesh")
      .property("geometry", geometry)
      .property("material", material)
      .attr("u-progress", 0.75);

    const object = nodeOf(mesh).object as THREE.Mesh;
    expect(object.geometry).toBe(geometry);
    expect(object.material).toBe(material);
    expect(mesh.property("material")).toBe(material);
    expect(material.uniforms.progress?.value).toBe(0.75);
    expect(mesh.attr("u-progress")).toBe("0.75");
  });

  test("a model node holds a copy of the loaded model its href names", () => {
    const model = scene.append("model").attr("href", "warmer.glb");
    const [clone, ...others] = nodeOf(model).object.children;
    expect(others).toEqual([]);
    expect(clone).not.toBe(warmerModel);
    expect(clone?.children[0]).toBeInstanceOf(THREE.Mesh);
    expect(model.attr("href")).toBe("warmer.glb");
  });
});

describe("events", () => {
  test("on, dispatch, bubbling, stopPropagation and listener removal", () => {
    const seen: string[] = [];
    const group = scene.append("group").on("ping", (event) => seen.push(`group ${event.detail}`));
    const boxes = group
      .selectAll("box")
      .data(rows("a", "b"))
      .join("box")
      .on("ping.log", (event, d) => seen.push(`box ${d.id} ${event.detail}`));

    boxes.dispatch("ping", { bubbles: true, cancelable: false, detail: 1 });
    expect(seen).toEqual(["box a 1", "group 1", "box b 1", "group 1"]);

    seen.length = 0;
    boxes.dispatch("ping", { bubbles: false, cancelable: false, detail: 2 });
    expect(seen).toEqual(["box a 2", "box b 2"]);

    seen.length = 0;
    boxes.on("ping.stop", (event) => event.stopPropagation());
    boxes.dispatch("ping", { bubbles: true, cancelable: false, detail: 3 });
    expect(seen).toEqual(["box a 3", "box b 3"]);

    seen.length = 0;
    boxes.on("ping.log", null).on("ping.stop", null);
    boxes.dispatch("ping", { bubbles: true, cancelable: false, detail: 4 });
    expect(seen).toEqual(["group 4", "group 4"]);
  });
});

describe("what scene nodes do not support fails with a named error", () => {
  test("style, text, html and clone", () => {
    const box = scene.append("box");
    expect(() => box.style("fill", "red")).toThrow("3D nodes have no CSS");
    expect(() => box.style("fill")).toThrow("3D nodes have no CSS");
    expect(() => box.text("hello")).toThrow("<box> has no text");
    expect(() => box.text()).toThrow("<box> has no text");
    expect(() => box.html("<b>hello</b>")).toThrow("do not support .html()");
    expect(() => box.html()).toThrow("do not support .html()");
    expect(() => box.clone()).toThrow("do not support .clone()");
  });

  test("unknown tags", () => {
    expect(() => scene.append("rect")).toThrow("unknown 3D tag <rect>");
    expect(() => scene.append("svg:rect")).toThrow("unknown 3D tag <rect>");
    expect(() => scene.selectAll("circle").data([1]).join("circle")).toThrow(
      "unknown 3D tag <circle>",
    );
    expect(() => scene.append("toString")).toThrow("unknown 3D tag <toString>");
  });

  test("unknown attributes, on write and on read", () => {
    const box = scene.append("box");
    expect(() => box.attr("flavour", "sweet")).toThrow('unknown scene attribute "flavour"');
    expect(() => box.attr("flavour")).toThrow('unknown scene attribute "flavour"');
    expect(() => box.attr("u-progress", 1)).toThrow(
      'scene attribute "u-progress": no such uniform',
    );
  });

  test("attributes that the tag does not have", () => {
    const group = scene.append("group");
    expect(() => group.attr("fill", "red")).toThrow(
      'scene attribute "fill" is not valid on <group>',
    );
    expect(() => group.attr("opacity", 0.5)).toThrow('"opacity" is not valid on <group>');
    expect(() => group.attr("href", "warmer.glb")).toThrow('unknown scene attribute "href"');
    expect(() => group.property("geometry", new THREE.BufferGeometry())).toThrow(
      "<group> has no geometry property",
    );
  });

  test("values that are not numbers, and removing an attribute", () => {
    const box = scene.append("box");
    expect(() => box.attr("height", "tall")).toThrow(
      'scene attribute "height" expects a number, got tall',
    );
    expect(() => box.attr("height", () => Number.NaN)).toThrow(
      '"height" expects a number, got NaN',
    );
    expect(() => box.attr("position", [1, 2])).toThrow('"position" expects 3 numbers, got 1,2');
    expect(() => box.attr("height", null)).toThrow('scene attribute "height" cannot be removed');
  });

  test("unsupported selectors", () => {
    for (const selector of [
      "group box",
      "group > box",
      "box, sphere",
      "[x]",
      "box:first-child",
      "",
    ]) {
      expect(() => scene.selectAll(selector), selector).toThrow("unsupported scene selector");
      expect(() => scene.select(selector), selector).toThrow("unsupported scene selector");
    }
    expect(() => scene.append("box").filter("box box")).toThrow("unsupported scene selector");
  });

  test("children of anything but a group", () => {
    for (const tag of ["box", "cylinder", "sphere", "plane", "mesh", "model"]) {
      expect(() => scene.append(tag).append("box"), tag).toThrow(
        `scene <${tag}> cannot have children`,
      );
    }
    const group = scene.append("group");
    const inner = group.append("group");
    expect(() => inner.append(() => group.node() as Element)).toThrow(
      "cannot be put inside itself",
    );
  });
});
