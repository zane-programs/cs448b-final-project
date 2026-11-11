import * as d3 from "d3";
import * as THREE from "three";
import { expect, test } from "vitest";
import { installReducedMotion } from "../../src/engine/reduced-motion";
import { SceneDocument } from "../../src/scenegraph/SceneDocument";
import { useD3Clock } from "../helpers/d3-clock";

const clock = useD3Clock();

let reduced = false;
installReducedMotion(() => reduced);

function box() {
  const scene = new SceneDocument(new THREE.Group(), new Map()).selection;
  return scene.append("box").attr("height", 0);
}

test("with the flag on, a transition with a delay and a duration finishes on the next flush", () => {
  reduced = true;
  const mark = box();
  let ended = false;
  mark
    .transition()
    .delay(500)
    .duration(1000)
    .attr("height", 7)
    .on("end", () => {
      ended = true;
    });

  clock.advance(0);
  expect(mark.attr("height")).toBe("7");
  expect(ended).toBe(true);
});

test("with the flag on, a transition that never set a duration also finishes on the next flush", () => {
  reduced = true;
  const mark = box();
  mark.transition().attr("height", 9);
  mark
    .transition("slide")
    .delay(() => 300)
    .duration(() => 300)
    .attr("x", 4);

  clock.advance(0);
  expect(mark.attr("height")).toBe("9");
  expect(mark.attr("x")).toBe("4");
});

test("with the flag on, a chained transition and one on a plain object are cuts too", () => {
  reduced = true;
  const mark = box();
  mark.transition().duration(400).attr("height", 1).transition().attr("height", 2);
  const pose = { x: 0 };
  d3.select(pose as unknown as Element)
    .transition("fly")
    .duration(2000)
    .tween("pose", () => (t) => {
      pose.x = 10 * t;
    });

  clock.advance(0);
  expect(mark.attr("height")).toBe("2");
  expect(pose.x).toBe(10);
});

test("the flag is read when a transition is created, so turning it off restores motion", () => {
  reduced = false;
  const mark = box();
  mark.transition().delay(500).duration(1000).ease(d3.easeLinear).attr("height", 8);
  const untimed = box();
  untimed.transition().ease(d3.easeLinear).attr("height", 250); // d3's default: 250 ms

  clock.advance(0);
  clock.advance(125);
  expect(mark.attr("height")).toBe("0");
  expect(untimed.attr("height")).toBe("125");
  clock.advance(875);
  expect(mark.attr("height")).toBe("4");
  expect(mark.transition().duration(300).duration()).toBe(300);
});
