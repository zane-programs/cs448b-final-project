// The ?debug view and the anchor pick tool (docs/architecture.md §12.1, Lane E).
//
// With ?debug, mount() calls installDebug() once the scene has loaded. It draws over the scan, in
// layers that the left panel switches on and off:
//
//   anchors     each anchor's axes (x red, y green, z blue), its surface outline (yellow), its id
//   cutouts     each cutout's box or sphere, see-through (orange; grey if scene.json disables it)
//   floor plan  the walkable outlines (cyan) and the obstacle outlines (pink), on the floor
//   proxy       the collision proxy, as a white wireframe
//   models      the scene's `debug: true` models, which only this file loads
//
// The panel also shows the pose and the frame time. The pick tool: a click (not the end of a drag)
// on the proxy or a debug model copies where it hit, as scene.json would write it, and marks the
// spot with the axes an anchor placed there would have. The geometry behind both (outlines, the
// copied numbers) is in debug-math.ts, with its tests.
//
// Without ?debug none of this exists: mount() does not call installDebug(), and nothing in this
// file runs when it is imported.

import * as d3 from "d3";
import {
  type Camera,
  Group,
  Matrix3,
  Mesh,
  MeshBasicMaterial,
  type Object3D,
  Raycaster,
  type Scene,
  Vector2,
} from "three";
import { type Edge, edgesOf, formatPick, type Pick, pickResult, rectangle } from "./debug-math";
import { CLICK_SLOP_PX } from "./nav";
import { createSceneDocument } from "./scene-dom";
import { loadModel } from "./scene-loader";
import type {
  Anchor,
  Cutout,
  Exhibit,
  Nav,
  Overlay,
  SceneManifest,
  SceneNode,
  SceneSelection,
  Vec3,
} from "./types";

const LINE = 0.02; // metres: the thickness of axes and surface outlines
const FLOOR_LINE = 0.03; // metres: the floor plan's lines, seen from further away
const AXIS_LENGTH = 0.25; // metres
// Lines are drawn with an opacity just below 1. That draws them after the splats and over the
// scan (§2.3 rule 2), so they show even where a mark is inside or behind a scanned surface, which
// is what a debug view is for. Opaque, they would be half-hidden by the large splats of a floor.
const SEE_THROUGH = 0.9;
const CUTOUT_OPACITY = 0.3;

const COLOUR = {
  surface: "#ffdd00",
  walkable: "#00e5ff",
  obstacle: "#ff4fd8",
  cutout: "#ff8c00",
  cutoutDisabled: "#9a9a9a",
  proxy: "#ffffff",
  pick: "#ffffff",
};

// A <box> stands on y = 0 and is centred in x and z (§3.3), so each axis is placed by the middle of
// its base: the x and z axes lie on the surface, the y axis stands up from it.
const AXES: { colour: string; position: Vec3; size: Vec3 }[] = [
  { colour: "#ff3333", position: [AXIS_LENGTH / 2, 0, 0], size: [AXIS_LENGTH, LINE, LINE] },
  { colour: "#33ff33", position: [0, 0, 0], size: [LINE, AXIS_LENGTH, LINE] },
  { colour: "#3388ff", position: [0, 0, AXIS_LENGTH / 2], size: [LINE, LINE, AXIS_LENGTH] },
];

const LAYERS = [
  { key: "anchors", label: "Anchors: axes, surfaces, ids" },
  { key: "cutouts", label: "Cutouts" },
  { key: "floor", label: "Walkable area and obstacles" },
  { key: "proxy", label: "Collision proxy" },
  { key: "models", label: "Debug models" },
] as const;
type LayerKey = (typeof LAYERS)[number]["key"];

// ---- The debug view

export function installDebug(app: {
  scene: Scene;
  camera: Camera;
  canvas: HTMLCanvasElement;
  manifest: SceneManifest;
  proxy: Object3D | null;
  nav: Nav;
  overlay: Overlay;
}): Exhibit {
  const { scene, camera, canvas, manifest, proxy, nav, overlay } = app;

  // The debug view has a scene DOM of its own, beside the app's rather than inside it, so that
  // scene-events.ts never picks a debug mark: an axis must not take the hover from an exhibit.
  // `models` is filled as the debug models arrive; <model src="id"> reads it.
  const models = new Map<string, Object3D>();
  const rootObject = new Group();
  scene.add(rootObject);
  const debug = createSceneDocument(rootObject, models).scene;
  const layers: Record<LayerKey | "pick", SceneSelection> = {
    anchors: debug.append("group"),
    cutouts: debug.append("group"),
    floor: debug.append("group"),
    proxy: debug.append("group"),
    models: debug.append("group"),
    pick: debug.append("group"),
  };

  // ---- Anchors: a group at each anchor's pose, holding its axes and its surface outline

  const anchors = layers.anchors
    .selectAll<d3.BaseType, Anchor>("group")
    .data(manifest.anchors, (d) => d.id)
    .join("group")
    .attr("position", (d) => d.position)
    .attr("quaternion", (d) => d.quaternion);
  drawAxes(anchors);
  anchors
    .selectAll<d3.BaseType, Edge>("box.outline")
    .data((d) => (d.surface ? edgesOf(rectangle(d.surface)) : []))
    .join("box")
    .attr("class", "outline")
    .attr("position", (d) => d.position)
    .attr("ry", (d) => d.ry)
    .attr("size", (d) => [d.length + LINE, LINE, LINE]) // + LINE closes the corners
    .attr("color", COLOUR.surface)
    .attr("opacity", SEE_THROUGH);

  // Ids are HTML labels in the overlay, which keeps each one over its anchor (§7). Anchors at the
  // same point (a station and one of its wells, say) share a label rather than overprint. Labels let
  // clicks through, so that one never covers a point someone wants to pick.
  const anchorsByPoint = d3.group(manifest.anchors, (anchor) => anchor.position.join(","));
  const labels = [...anchorsByPoint.values()].map((sharing) => {
    const label = document.createElement("div");
    label.textContent = sharing.map((anchor) => anchor.id).join(" · ");
    const position = sharing[0]?.position ?? null;
    overlay.label(label, () => position);
    return label;
  });
  d3.selectAll(labels)
    .style("pointer-events", "none")
    .style("padding", "1px 4px")
    .style("border-radius", "3px")
    .style("background", "rgb(0 0 0 / 0.65)")
    .style("color", "#fff")
    .style("font", "11px ui-monospace, monospace")
    .style("white-space", "nowrap");

  // ---- Cutouts: a group at each cutout's pose, holding a box or a sphere

  const cutouts = layers.cutouts
    .selectAll<d3.BaseType, Cutout>("group")
    .data(manifest.cutouts, (d) => d.id)
    .join("group")
    .attr("position", (d) => d.position)
    .attr("quaternion", (d) => d.quaternion);
  const cutoutColour = (d: Cutout) => (d.enabled === false ? COLOUR.cutoutDisabled : COLOUR.cutout);
  cutouts
    .selectAll<d3.BaseType, Cutout>("box")
    .data((d) => (d.shape === "box" ? [d] : []))
    .join("box")
    .attr("y", (d) => -d.size[1] / 2) // a box stands on y = 0; a cutout is centred on its position
    .attr("size", (d) => d.size)
    .attr("color", cutoutColour)
    .attr("opacity", CUTOUT_OPACITY);
  cutouts
    .selectAll<d3.BaseType, Cutout>("sphere")
    .data((d) => (d.shape === "sphere" ? [d] : []))
    .join("sphere")
    .attr("scale", (d) => d.size[0]) // the unit sphere's diameter is 1; size[0] is the diameter
    .attr("color", cutoutColour)
    .attr("opacity", CUTOUT_OPACITY);

  // ---- Floor plan: one box along each side of each polygon

  const floorEdges = [
    ...manifest.nav.walkable.flatMap((polygon) =>
      edgesOf(polygon).map((edge) => ({ ...edge, colour: COLOUR.walkable })),
    ),
    ...manifest.nav.obstacles.flatMap((polygon) =>
      edgesOf(polygon).map((edge) => ({ ...edge, colour: COLOUR.obstacle })),
    ),
  ];
  layers.floor
    .selectAll<d3.BaseType, Edge & { colour: string }>("box")
    .data(floorEdges)
    .join("box")
    .attr("position", (d) => d.position)
    .attr("ry", (d) => d.ry)
    .attr("size", (d) => [d.length + FLOOR_LINE, FLOOR_LINE, FLOOR_LINE])
    .attr("color", (d) => d.colour)
    .attr("opacity", SEE_THROUGH);

  // ---- Collision proxy. It is an arbitrary mesh, which no scene-node primitive can draw, so its
  // wireframe is a plain three.js copy put inside the layer's group. It is drawn over the scan as
  // the lines are: blended, not writing depth, after the splats (renderOrder 1, as scene-dom.ts).

  if (proxy) {
    const wireframe = new MeshBasicMaterial({
      color: COLOUR.proxy,
      wireframe: true,
      transparent: true,
      opacity: SEE_THROUGH,
      depthWrite: false,
    });
    const copy = proxy.clone(); // shares the geometry; only the copy's material changes
    copy.traverse((object) => {
      if (object instanceof Mesh) {
        object.material = wireframe;
        object.renderOrder = 1;
      }
    });
    objectOf(layers.proxy).add(copy);
  }

  // ---- The panel: a switch per layer, the pose and frame time, and the pick tool's result

  const panel = d3
    .select(overlay.panel("left"))
    .append("div")
    .attr("class", "debug-panel")
    .style("font-size", "13px");
  panel.append("strong").text("Debug view");
  const switches = panel.selectAll("label").data(LAYERS).join("label").style("display", "block");
  switches
    .append("input")
    .attr("type", "checkbox")
    .property("checked", true)
    .on("change", function (_event, d) {
      layers[d.key].attr("visible", this.checked);
      if (d.key === "anchors") {
        d3.selectAll(labels).style("display", this.checked ? "" : "none");
      }
    });
  switches.append("span").text((d) => ` ${d.label}`);
  const readout = panel.append("pre").attr("class", "debug-readout");
  const pickNote = panel
    .append("p")
    .attr("class", "debug-pick-note")
    .style("margin", "8px 0 0")
    .text("Click the collision proxy or a debug model to pick a point.");
  const pickJson = panel.append("pre").attr("class", "debug-pick");
  panel
    .selectAll("pre")
    .style("margin", "4px 0")
    .style("font", "12px ui-monospace, monospace")
    .style("white-space", "pre-wrap")
    .style("user-select", "text");

  // ---- Debug models, loaded here and shown at the world origin (§13.1), each as it arrives

  for (const asset of manifest.models.filter((model) => model.debug)) {
    loadModel(asset.url).then(
      (object) => {
        models.set(asset.id, object);
        layers.models
          .selectAll<d3.BaseType, string>("model")
          .data([...models.keys()], (id) => id)
          .join((enter) => enter.append("model").attr("src", (id) => id));
      },
      (error) => pickNote.text(`Could not load the debug model "${asset.id}": ${messageOf(error)}`),
    );
  }

  // ---- The pick tool. Its own listeners, because scene-events.ts reports clicks on scene nodes
  // only, and the proxy and debug models are not scene nodes of the app.

  const raycaster = new Raycaster();
  let pressedAt: { x: number; y: number } | null = null;
  canvas.addEventListener("pointerdown", (event) => {
    pressedAt = event.button === 0 ? { x: event.clientX, y: event.clientY } : null;
  });
  canvas.addEventListener("pointerup", (event) => {
    const press = pressedAt;
    pressedAt = null;
    // A press that travelled is the end of a look-around drag (nav.ts), not a pick.
    if (!press || Math.hypot(event.clientX - press.x, event.clientY - press.y) >= CLICK_SLOP_PX) {
      return;
    }
    pick(event);
  });

  function pick(event: PointerEvent) {
    const box = canvas.getBoundingClientRect();
    const at = new Vector2(
      ((event.clientX - box.left) / box.width) * 2 - 1,
      1 - ((event.clientY - box.top) / box.height) * 2,
    );
    raycaster.setFromCamera(at, camera);
    // Only what is drawn can be picked: a layer switched off is skipped (three.js would not).
    const targets = [layers.proxy, layers.models].map(objectOf).filter((object) => object.visible);
    const hit = raycaster.intersectObjects(targets, true)[0];
    if (!hit?.face) {
      pickNote.text("Nothing to pick there: only the collision proxy and debug models are picked.");
      return;
    }
    // The face normal is in the hit object's own frame; the normal matrix turns it into the world's.
    const normal = hit.face.normal
      .clone()
      .applyNormalMatrix(new Matrix3().getNormalMatrix(hit.object.matrixWorld));
    // A double-sided model can be hit from behind; the normal should face whoever clicked.
    if (normal.dot(raycaster.ray.direction) > 0) normal.negate();
    showPick(pickResult(hit.point.toArray(), normal.toArray(), camera.position.toArray()));
  }

  // The previous pick, so that two clicks measure a distance: the check of a scan's scale against a
  // tape measure (docs/capture-tooling.md §5.1).
  let previousPick: Vec3 | null = null;

  function showPick(result: Pick) {
    const [dx, dy, dz] = result.position.map((value, i) => value - (previousPick?.[i] ?? value));
    const distance = previousPick ? Math.hypot(dx ?? 0, dy ?? 0, dz ?? 0) : null;
    previousPick = result.position;
    const measured =
      distance === null ? "" : ` Distance from the previous pick: ${distance.toFixed(3)} m.`;

    // The spot, with the axes an anchor placed there would have.
    const marker = layers.pick
      .selectAll<d3.BaseType, Pick>("group")
      .data([result])
      .join("group")
      .attr("position", (d) => d.position)
      .attr("quaternion", (d) => d.quaternion);
    drawAxes(marker);
    marker
      .selectAll("sphere")
      .data([0])
      .join("sphere")
      .attr("scale", 0.04)
      .attr("color", COLOUR.pick)
      .attr("opacity", SEE_THROUGH);

    const json = formatPick(result);
    pickJson.text(json);
    pickNote.text("Copying…");
    // The clipboard needs a secure page (https or localhost) and the browser's consent.
    Promise.resolve()
      .then(() => navigator.clipboard.writeText(json))
      .then(
        () =>
          pickNote.text(
            "Copied to the clipboard. Paste position and quaternion into a scene.json anchor; " +
              `the quaternion's +Y is the normal, its +Z points to where you stood.${measured}`,
          ),
        () =>
          pickNote.text(`The browser would not copy it; select the text below instead.${measured}`),
      );
  }

  // ---- Per frame: the readout. Written four times a second, so that it can be read.

  let frameMs = 0;
  let sinceWritten = Number.POSITIVE_INFINITY;
  return {
    update() {}, // nothing here depends on the app state
    frame(dt) {
      frameMs += (dt * 1000 - frameMs) * 0.1; // smoothed over about ten frames
      sinceWritten += dt;
      if (sinceWritten < 0.25) return;
      sinceWritten = 0;
      // The pose as a scene.json view writes it: metres on the floor, radians.
      const { x, z, yaw, pitch } = nav.pose;
      const f = (n: number) => n.toFixed(3);
      readout.text(
        `pose  { "x": ${f(x)}, "z": ${f(z)}, "yaw": ${f(yaw)}, "pitch": ${f(pitch)} }\n` +
          `frame ${frameMs.toFixed(1)} ms`,
      );
    },
  };
}

/** Axes on each of a selection of <group> nodes: what an anchor's frame looks like. */
function drawAxes<Datum>(frames: d3.Selection<d3.BaseType, Datum, Element, unknown>) {
  frames
    .selectAll<d3.BaseType, (typeof AXES)[number]>("box.axis")
    .data(AXES)
    .join("box")
    .attr("class", "axis")
    .attr("position", (d) => d.position)
    .attr("size", (d) => d.size)
    .attr("color", (d) => d.colour)
    .attr("opacity", SEE_THROUGH);
}

/** The three.js object of the scene node a selection holds. d3 types its nodes as DOM elements. */
function objectOf(selection: SceneSelection): Object3D {
  return (selection.node() as unknown as SceneNode).object;
}

function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}
