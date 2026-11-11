// PLACEHOLDER tag, kept as the pattern for a 3D mark of your own drawn by a shader. Not a design
// proposal.
//
// Importing this file defines <demo-gauge>: a flat ring, lying on whatever it is put on, of which
// a share from 0 to 1 is lit. Afterwards it is a tag like any other:
//
//   world.select("#warmer-1").append("demo-gauge")
//       .attr("scale", 0.26)                       // the common attributes work on every tag
//       .attr("fill", "white")                     // defined below: it sets the shader's tint
//       .transition().attr("u-level", 0.6);        // any uniform is an attribute named u-<name>

import { CircleGeometry, Color, Mesh, ShaderMaterial } from "three";
import { tag } from "../world/tags";

// A disc one metre across, turned to lie flat (its face up, toward +Y).
const DISC = new CircleGeometry(0.5, 64).rotateX(-Math.PI / 2);

const vertexShader = /* glsl */ `
  varying vec2 fromCentre;                  // -1..1 across the disc
  void main() {
    fromCentre = position.xz * 2.0;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

const fragmentShader = /* glsl */ `
  uniform float level;                      // 0..1: the share of the ring that is lit
  uniform vec3 tint;
  varying vec2 fromCentre;

  void main() {
    float radius = length(fromCentre);
    if (radius < 0.62 || radius > 1.0) discard;          // a ring, not a disc

    // How far round the ring this pixel is, 0..1, starting at the near side and going clockwise
    // as seen from above.
    float turn = atan(fromCentre.x, -fromCentre.y) / 6.2831853 + 0.5;
    float lit = step(turn, level);
    gl_FragColor = vec4(tint * mix(0.22, 1.0, lit), 1.0);
    #include <colorspace_fragment>          // three.js: convert to the screen's colour space
  }
`;

type Gauge = Mesh<CircleGeometry, ShaderMaterial>;

tag<Gauge>("demo-gauge", {
  // Each node gets its own material, so its uniforms are its own.
  create: () =>
    new Mesh(
      DISC,
      new ShaderMaterial({
        uniforms: { level: { value: 0 }, tint: { value: new Color("white") } },
        vertexShader,
        fragmentShader,
      }),
    ),
  attributes: {
    // A shader material has no colour of its own for the common `fill` to set, so this tag says
    // what fill means for it.
    fill: {
      get: (gauge) => tintOf(gauge).getStyle(),
      set: (gauge, value) => {
        tintOf(gauge).setStyle(String(value));
      },
    },
  },
});

function tintOf(gauge: Gauge): Color {
  const tint = gauge.material.uniforms.tint;
  if (!tint) throw new Error("<demo-gauge> has no tint uniform");
  return tint.value;
}
