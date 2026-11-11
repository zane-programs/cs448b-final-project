// The contract every element relies on, checked on a real scene graph: an element owns one root
// node under the parent it is given, render() is a join inside that root, events come out through
// on(), and remove() takes everything away.

import type * as d3 from "d3";
import { Group } from "three";
import { expect, test } from "vitest";
import { Element3D } from "../../src/elements/Element3D";
import { SceneDocument } from "../../src/scenegraph/SceneDocument";
import type { SceneSelection } from "../../src/scenegraph/SceneNode";

interface Row {
  id: string;
  metres: number;
}

class Posts extends Element3D<Row[], { hover: string }> {
  constructor(parent: SceneSelection) {
    super(parent, "hover");
  }

  render(rows: Row[]): void {
    this.root
      .selectAll<d3.BaseType, Row>("box")
      .data(rows, (d) => d.id)
      .join("box")
      .attr("height", (d) => d.metres)
      .on("pointerenter", (_event, d) => this.emit("hover", d.id));
  }
}

function emptyScene() {
  return new SceneDocument(new Group(), new Map());
}

test("an element appends one <group> to its parent and draws only inside it", () => {
  const { root, selection } = emptyScene();
  const other = selection.append("box"); // something else under the same parent
  const posts = new Posts(selection);
  posts.render([
    { id: "a", metres: 0.5 },
    { id: "b", metres: 1 },
  ]);

  expect(root.children.map((node) => node.tagName)).toEqual(["box", "group"]);
  const group = root.children[1];
  expect(group?.children.map((box) => box.object.scale.y)).toEqual([0.5, 1]);
  expect(other.selectAll("box").size()).toBe(0);
});

test("rendering again is a join: rows that left are removed, rows that stayed are updated", () => {
  const { root, selection } = emptyScene();
  const posts = new Posts(selection);
  posts.render([
    { id: "a", metres: 0.5 },
    { id: "b", metres: 1 },
  ]);
  const boxB = root.children[0]?.children[1];

  posts.render([{ id: "b", metres: 2 }]);
  const boxes = root.children[0]?.children ?? [];
  expect(boxes).toHaveLength(1);
  expect(boxes[0]).toBe(boxB); // the same node, not a new one
  expect(boxes[0]?.object.scale.y).toBe(2);
});

test("moveTo places the root in the parent's frame, in metres", () => {
  const { root, selection } = emptyScene();
  new Posts(selection).moveTo([1, 2, 3]);
  expect(root.children[0]?.object.position.toArray()).toEqual([1, 2, 3]);
});

test("events reach every listener, and a named listener can be taken off again", () => {
  const { selection } = emptyScene();
  const posts = new Posts(selection);
  posts.render([{ id: "a", metres: 1 }]);
  const heard: string[] = [];
  posts.on("hover", (id) => heard.push(id));
  posts.on("hover.page", (id) => heard.push(`page:${id}`));

  posts.root.select("box").dispatch("pointerenter");
  expect(heard).toEqual(["a", "page:a"]);

  posts.on("hover.page", null);
  posts.root.select("box").dispatch("pointerenter");
  expect(heard).toEqual(["a", "page:a", "a"]);
});

test("remove takes the root and everything in it out of the scene", () => {
  const { root, selection } = emptyScene();
  const posts = new Posts(selection);
  posts.render([{ id: "a", metres: 1 }]);
  posts.remove();
  expect(root.children).toEqual([]);
  expect(root.object.children).toEqual([]);
});
