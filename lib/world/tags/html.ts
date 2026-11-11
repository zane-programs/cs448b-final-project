import { Group } from "three";
import { CSS3DObject } from "three/examples/jsm/renderers/CSS3DRenderer.js";
import { tag } from "../tags";

/** At scale 1, one CSS pixel of the content is this many metres: a millimetre. */
export const METRES_PER_PIXEL = 0.001;

/**
 * <html>: ordinary HTML and SVG placed in the 3D world (HtmlNode.ts explains how D3 crosses over).
 *
 *   const card = world.select("#warmer-1").append("html").attr("y", 1.35);
 *   card.append("svg").datum(rows).call(chart);
 *
 * The browser draws the content with CSS 3D transforms (three.js's CSS3DRenderer), in the same
 * perspective as the scan, so it can stand at any angle. The node's position is the centre of its
 * content. At scale 1 a CSS pixel is a millimetre: a 300 px wide card is 30 cm wide.
 *
 *   .attr("face", "camera")    keep it turned toward the reader
 *   .attr("size", "screen")    also keep it the size its CSS says, however far away it is
 *
 * It is always drawn in front of the scan and of 3D marks, because it is not part of the canvas.
 * Text that must be hidden by things in front of it is a <text> node.
 */
tag<Group>("html", {
  create() {
    // The group is what position, rotation and scale move. The CSS3DObject inside carries the
    // millimetre scale, so .attr("scale", …) on the node multiplies it and does not replace it.
    const content = new CSS3DObject(document.createElement("div"));
    content.element.className = "d3s-html";
    // three.js makes the element clickable with an inline style. The stylesheet does that instead
    // (.d3s-html), so that a class of your own can make a label let clicks through.
    content.element.style.pointerEvents = "";
    content.scale.setScalar(METRES_PER_PIXEL);
    return new Group().add(content);
  },
  html: (group) => (group.children[0] as CSS3DObject).element,
  attributes: {
    size: {
      get: (_group, node) => (node.document.screenSized.has(node) ? "screen" : null),
      set(_group, value, node) {
        if (value !== "screen")
          throw new Error('scene attribute "size" on <html> can only be "screen"');
        node.document.screenSized.add(node);
        node.document.facing.add(node); // a flat label that is not facing the reader is unreadable
      },
    },
  },
});
