import { Line2 } from "three/examples/jsm/lines/Line2.js";
import { LineGeometry } from "three/examples/jsm/lines/LineGeometry.js";
import { LineMaterial } from "three/examples/jsm/lines/LineMaterial.js";
import { type AttributeDefinition, tag } from "../tags";

/**
 * <line>: a straight line between two points, named as SVG names them, with a z for each end:
 *
 *   world.select("#warmer-1").append("line")
 *       .attr("x1", -0.4).attr("x2", 0.4)          // metres; an end left out is 0
 *       .attr("stroke", "white")
 *       .attr("stroke-width", 2);                  // pixels on screen, however far away it is
 *
 * It is drawn in the world, so the scan and other marks can hide it. three.js's ordinary lines are
 * always one pixel wide; this uses its Line2 add-on, which draws a line of any width.
 */
tag<Line2>("line", {
  create: () => {
    const geometry = new LineGeometry().setPositions([0, 0, 0, 0, 0, 0]);
    return new Line2(geometry, new LineMaterial({ color: 0xffffff, linewidth: 1 }));
  },
  attributes: {
    x1: end(0),
    y1: end(1),
    z1: end(2),
    x2: end(3),
    y2: end(4),
    z2: end(5),
    stroke: {
      get: (line) => line.material.color.getStyle(),
      set: (line, value) => {
        line.material.color.setStyle(String(value));
      },
    },
    "stroke-width": {
      get: (line) => line.material.linewidth,
      set: (line, value) => {
        line.material.linewidth = Number(value);
      },
    },
  },
});

/** One coordinate of one end: number `index` of [x1, y1, z1, x2, y2, z2]. */
function end(index: number): AttributeDefinition<Line2> {
  // The six numbers are kept on the object, because the geometry stores them in a form made for
  // the GPU and is rebuilt from them whenever one changes.
  const endsOf = (line: Line2): number[] => {
    line.userData.ends ??= [0, 0, 0, 0, 0, 0];
    return line.userData.ends;
  };
  return {
    get: (line) => endsOf(line)[index],
    set(line, value) {
      const ends = endsOf(line);
      ends[index] = Number(value);
      line.geometry.setPositions(ends);
    },
  };
}
