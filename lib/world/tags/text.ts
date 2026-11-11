import {
  CanvasTexture,
  DoubleSide,
  Group,
  Mesh,
  MeshBasicMaterial,
  PlaneGeometry,
  SRGBColorSpace,
} from "three";
import { tag } from "../tags";

/**
 * <text>: a line of text drawn in the world, written as SVG text is:
 *
 *   world.select("#warmer-1").selectAll("text").data(rows).join("text")
 *       .text((d) => d.name)
 *       .attr("x", (d) => x(d.id))
 *       .attr("font-size", 0.06)                   // the height of the letters, in metres
 *       .attr("text-anchor", "middle")             // "start" | "middle" | "end", as in SVG
 *       .attr("fill", "white");
 *
 * Unlike an <html> node it is part of the 3D picture, so the scan and other marks can hide it,
 * and it stands at whatever angle it is given; .attr("face", "camera") turns it to the reader.
 * A screen reader is given the same string (lib/a11y/).
 *
 * How it is drawn: the string is painted in white onto a small canvas, which becomes the texture
 * of a flat rectangle; `fill` tints it. Pixels more than half transparent are cut away, so the
 * letters have hard edges and sort correctly against the scan (a blended texture would show
 * through scanned surfaces in front of it; see appearance.ts).
 */

const FONT = "600 96px system-ui, sans-serif"; // painted large, then scaled to font-size
const LINE_HEIGHT = 124; // canvas pixels: the 96 px letters plus room for descenders
const PLANE = new PlaneGeometry(1, 1);

tag<Group>("text", {
  create() {
    const material = new MeshBasicMaterial({ alphaTest: 0.5, side: DoubleSide });
    const group = new Group().add(new Mesh(PLANE, material));
    group.userData.text = { string: "", fontSize: 0.1, anchor: "middle" };
    return group;
  },
  text: {
    get: (group) => group.userData.text.string,
    set(group, value) {
      group.userData.text.string = String(value);
      paint(group);
    },
  },
  attributes: {
    "font-size": {
      get: (group) => group.userData.text.fontSize,
      set(group, value) {
        group.userData.text.fontSize = Number(value);
        layOut(group);
      },
    },
    "text-anchor": {
      get: (group) => group.userData.text.anchor,
      set(group, value) {
        if (value !== "start" && value !== "middle" && value !== "end") {
          throw new Error(`text-anchor must be "start", "middle" or "end", got "${String(value)}"`);
        }
        group.userData.text.anchor = value;
        layOut(group);
      },
    },
  },
});

/** Paints the string onto a canvas the size of the text and makes it the rectangle's texture. */
function paint(group: Group): void {
  const mesh = group.children[0] as Mesh<PlaneGeometry, MeshBasicMaterial>;
  const canvas = document.createElement("canvas");
  const context = canvas.getContext("2d");
  if (!context) throw new Error("this browser cannot draw text for a <text> node");

  context.font = FONT;
  const width = Math.max(1, Math.ceil(context.measureText(group.userData.text.string).width));
  canvas.width = width;
  canvas.height = LINE_HEIGHT;
  context.font = FONT; // resizing a canvas resets everything set on its context
  context.fillStyle = "white";
  context.textBaseline = "middle";
  context.fillText(group.userData.text.string, 0, LINE_HEIGHT / 2);

  mesh.material.map?.dispose();
  mesh.material.map = new CanvasTexture(canvas);
  mesh.material.map.colorSpace = SRGBColorSpace;
  mesh.material.needsUpdate = true;
  group.userData.text.aspect = width / LINE_HEIGHT;
  layOut(group);
}

/** Sizes the rectangle to the string and the font size, and shifts it for the anchor. */
function layOut(group: Group): void {
  const { fontSize, anchor, aspect = 1 } = group.userData.text;
  const mesh = group.children[0] as Mesh;
  const height = fontSize * (LINE_HEIGHT / 96);
  const width = height * aspect;
  mesh.scale.set(width, height, 1);
  // The rectangle is centred on the node; "start" puts its left edge there, "end" its right.
  mesh.position.x = anchor === "start" ? width / 2 : anchor === "end" ? -width / 2 : 0;
}
