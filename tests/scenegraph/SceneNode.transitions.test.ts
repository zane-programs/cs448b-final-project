// Real d3-transition on scene nodes, on the fake clock (tests/helpers/d3-clock.ts).

import * as d3 from "d3";
import * as THREE from "three";
import { beforeEach, expect, test, vi } from "vitest";
import { SceneDocument } from "../../src/scenegraph/SceneDocument";
import type { SceneNode, SceneSelection } from "../../src/scenegraph/SceneNode";
import { useD3Clock } from "../helpers/d3-clock";

const clock = useD3Clock();

interface Row {
  id: string;
  value: number;
}

let root: SceneNode;
let scene: SceneSelection;
beforeEach(() => {
  ({ root, selection: scene } = new SceneDocument(new THREE.Group(), new Map()));
});

const heights = () => root.children.map((node) => node.object.scale.y);

test("numbers reach setAttribute as numbers, and hold the interpolated value at each time", () => {
  const boxes = scene
    .selectAll("box")
    .data<Row>([
      { id: "a", value: 100 },
      { id: "b", value: 110 },
    ])
    .join("box")
    .attr("height", 0);
  const writes = vi.spyOn(root.firstChild as SceneNode, "setAttribute");

  boxes
    .transition()
    .duration(1000)
    .ease(d3.easeLinear)
    .attr("height", (d) => d.value);

  clock.advance(0);
  expect(heights()).toEqual([0, 0]);
  clock.advance(500);
  expect(heights()).toEqual([50, 55]);
  clock.advance(250);
  expect(heights()).toEqual([75, 82.5]);
  clock.advance(1000);
  expect(heights()).toEqual([100, 110]);

  const written = writes.mock.calls.map(([name, value]) => `${name}: ${typeof value}`);
  expect(written.length).toBeGreaterThan(3);
  expect(new Set(written)).toEqual(new Set(["height: number"]));
});

test("colours and x,y,z vectors interpolate", () => {
  const box = scene
    .append("box")
    .attr("color", "black")
    .attr("position", [0, 0, 0])
    .attr("size", [1, 1, 1]);
  box
    .transition()
    .duration(100)
    .ease(d3.easeLinear)
    .attr("color", "steelblue") // rgb(70, 130, 180)
    .attr("position", "10,20,30") // d3-transition's typings take the string form, not an array
    .attr("size", "2,4,6");

  clock.advance(0);
  clock.advance(50);
  const { object } = root.firstChild as SceneNode;
  expect(object.position.toArray()).toEqual([5, 10, 15]);
  expect(object.scale.toArray()).toEqual([1.5, 2.5, 3.5]);
  expect(box.attr("color")).toBe("rgb(35,65,90)");

  clock.advance(100);
  expect(object.position.toArray()).toEqual([10, 20, 30]);
  expect(object.scale.toArray()).toEqual([2, 4, 6]);
  expect(box.attr("color")).toBe("rgb(70,130,180)");
});

test("a new transition interrupts the old one and continues from the on-screen value", () => {
  const box = scene.append("box").attr("height", 0);
  const to = (height: number) =>
    box.transition().duration(1000).ease(d3.easeLinear).attr("height", height);

  to(100);
  clock.advance(0);
  clock.advance(500);
  expect(heights()).toEqual([50]);

  to(0);
  clock.advance(0);
  expect(heights()).toEqual([50]); // no jump back to 0 or on to 100
  clock.advance(100);
  expect(heights()).toEqual([45]);

  box.interrupt();
  clock.advance(5000);
  expect(heights()).toEqual([45]); // interrupt() leaves the node where it was
});

test("the enter, update and exit transitions of a join; exit.transition().remove() removes the object", () => {
  const draw = (data: Row[]) =>
    scene
      .selectAll<d3.BaseType, Row>("box")
      .data(data, (d) => d.id)
      .join(
        (enter) => enter.append("box").attr("height", 0),
        (update) => update,
        (exit) => exit.transition().duration(200).ease(d3.easeLinear).attr("height", 0).remove(),
      )
      .transition()
      .duration(1000)
      .ease(d3.easeLinear)
      .attr("height", (d) => d.value);

  draw([
    { id: "a", value: 2 },
    { id: "b", value: 4 },
  ]);
  clock.advance(0);
  clock.advance(1000);
  expect(heights()).toEqual([2, 4]);
  const exiting = root.lastChild as SceneNode;

  draw([{ id: "a", value: 3 }]);
  clock.advance(0);
  clock.advance(100);
  expect(heights()).toEqual([2.1, 2]); // "a" is updating; "b" is halfway out and still in the scene
  expect(exiting.object.parent).toBe(root.object);

  clock.advance(100);
  clock.advance(0); // d3 fires "end", and with it remove(), on the tick after the last value
  expect(root.children).toHaveLength(1);
  expect(exiting.parentNode).toBe(null);
  expect(exiting.object.parent).toBe(null);
  expect(root.object.children).toEqual([root.firstChild?.object]);
});

test("delay, named transitions, attrTween and transition events", () => {
  const boxes = scene.selectAll("box").data([0, 1, 2]).join("box").attr("height", 0);
  const ended: number[] = [];

  boxes
    .transition("rise")
    .delay((_d, i) => i * 100)
    .duration(100)
    .ease(d3.easeLinear)
    .attr("height", 1)
    .on("end", (d) => ended.push(d));
  boxes
    .transition("slide") // a different name, so it runs alongside "rise" instead of replacing it
    .duration(400)
    .ease(d3.easeLinear)
    .attrTween("x", () => (t) => String(t * 4));

  clock.advance(0);
  clock.advance(150);
  expect(heights()).toEqual([1, 0.5, 0]);
  expect(root.children.map((node) => node.object.position.x)).toEqual([1.5, 1.5, 1.5]);
  expect(ended).toEqual([0]);

  clock.advance(1000);
  expect(heights()).toEqual([1, 1, 1]);
  expect(ended).toEqual([0, 1, 2]);
});

test("a transition on a plain object, as nav.flyTo uses for camera moves", () => {
  const pose = { x: 0 };
  let ended = false;
  d3.select(pose as unknown as Element)
    .transition("fly")
    .duration(200)
    .ease(d3.easeLinear)
    .tween("pose", () => (t) => {
      pose.x = 10 * t;
    })
    .on("end", () => {
      ended = true;
    });

  clock.advance(0);
  clock.advance(50);
  expect(pose.x).toBe(2.5);
  clock.advance(150);
  clock.advance(0);
  expect(pose.x).toBe(10);
  expect(ended).toBe(true);
});

test("styleTween and textTween fail with the same named errors as style and text", () => {
  const box = scene.append("box");

  box.transition().styleTween("fill", () => () => "red");
  expect(() => clock.advance(0)).toThrow("do not support .style() or .styleTween()");
  box.interrupt(); // or the broken tween would throw again on every later tick

  box.transition().textTween(() => () => "hello");
  expect(() => clock.advance(0)).toThrow("do not support .text() or .textTween()");
  box.interrupt();
});
