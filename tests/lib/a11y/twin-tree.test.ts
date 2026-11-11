// Which 3D nodes get a twin for keyboards and screen readers, built from real scene nodes.

import * as THREE from "three";
import { beforeEach, describe, expect, test } from "vitest";
import { flatten, twinsOf, unnamed } from "../../../lib/a11y/twin-tree";
import { SceneDocument } from "../../../lib/world/SceneDocument";
import type { SceneNode, SceneSelection } from "../../../lib/world/SceneNode";

let world: SceneDocument;
let scene: SceneSelection;
beforeEach(() => {
  world = new SceneDocument(new THREE.Group());
  scene = world.selection;
});

const twins = () => twinsOf(world.root.children);
/** What each twin says, parents before children: "role:label". */
const said = () => flatten(twins()).map((twin) => `${twin.role}:${twin.label ?? ""}`);

describe("twinsOf", () => {
  test("a mark with no name and no listener has no twin", () => {
    scene.append("box");
    scene.append("group").append("sphere");
    expect(twins()).toEqual([]);
  });

  test("a named mark is an image; one that can be clicked is a button Tab stops on", () => {
    scene.append("box").attr("aria-label", "A bar");
    scene
      .append("box")
      .attr("aria-label", "Bar a: 40")
      .on("click", () => {});
    const [image, button] = twins();
    expect(image).toMatchObject({ role: "img", label: "A bar", focusable: false });
    expect(button).toMatchObject({ role: "button", label: "Bar a: 40", focusable: true });
  });

  test("role and tabindex, when given, are used as given", () => {
    scene.append("box").attr("aria-label", "Total").attr("role", "meter").attr("tabindex", 0);
    scene
      .append("box")
      .attr("aria-label", "Skipped by Tab")
      .attr("tabindex", -1)
      .on("click", () => {});
    const [meter, skipped] = twins();
    expect(meter).toMatchObject({ role: "meter", focusable: true });
    expect(skipped).toMatchObject({ role: "button", focusable: false });
  });

  test("a named group holds the twins of what is inside it; an unnamed one is passed through", () => {
    const named = scene.append("group").attr("aria-label", "Warmer 1");
    named.append("box").attr("aria-label", "Bar a");
    named.append("box"); // nothing to say
    scene.append("group").append("box").attr("aria-label", "Loose bar");

    expect(said()).toEqual(["group:Warmer 1", "img:Bar a", "img:Loose bar"]);
    expect(twins()[0]?.children).toHaveLength(1);
  });

  test("twins keep the order of the tree", () => {
    scene
      .selectAll("box")
      .data(["a", "b", "c"])
      .join("box")
      .attr("aria-label", (d) => d);
    scene.select("box").lower();
    scene.selectAll("box").sort((a, b) => d3Descending(a as string, b as string));
    expect(said()).toEqual(["img:c", "img:b", "img:a"]);
  });

  test("a hidden node, or one with aria-hidden, is left out with everything inside it", () => {
    const hidden = scene.append("group").attr("visible", false);
    hidden.append("box").attr("aria-label", "Not drawn");
    const decorative = scene.append("group").attr("aria-hidden", "true");
    decorative.append("box").attr("aria-label", "Decoration");
    expect(twins()).toEqual([]);
  });

  test("the camera is not a mark", () => {
    world.walk = { pose: () => ({ x: 0, z: 0, yaw: 0, pitch: 0 }), setPose: () => {} };
    scene.append("camera").attr("aria-label", "Should not appear");
    expect(twins()).toEqual([]);
  });
});

describe("unnamed", () => {
  test("lists the clickable marks a screen reader could only call 'button'", () => {
    const withName = scene
      .append("box")
      .attr("aria-label", "Bar a")
      .on("click", () => {});
    const without = scene.append("box").on("click", () => {});
    expect(unnamed(twins())).toEqual([without.node() as unknown as SceneNode]);
    expect(unnamed(twins())).not.toContain(withName.node());
  });
});

function d3Descending(a: string, b: string): number {
  return a < b ? 1 : a > b ? -1 : 0;
}
