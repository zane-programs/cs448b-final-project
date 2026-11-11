// The ?debug view and the anchor pick tool.
//
// With ?debug, SceneView constructs a DebugView once the scene has loaded. It draws over the scan,
// in layers that the left panel switches on and off:
//
//   anchors     each anchor's axes (x red, y green, z blue), its surface outline (yellow), its id
//   cutouts     each cutout's box or sphere, see-through (orange; grey if scene.json disables it)
//   floor plan  the walkable outlines (cyan) and the obstacle outlines (pink), on the floor
//   proxy       the collision proxy, as a white wireframe
//   models      the scene's `debug: true` models, which only this file loads
//
// The panel also shows the pose, the frame time and how many flashes the picture has had in the
// last second (flash-meter.ts), with a warning in the console when that is more than WCAG allows.
//
// The pick tool: a click (not the end of a drag)
// on the proxy or a debug model copies where it hit, as scene.json would write it, and marks the
// spot with the axes an anchor placed there would have. The geometry behind both (outlines, the
// copied numbers) is in debug-math.ts, with its tests.
//
// Without ?debug none of this exists: SceneView does not construct a DebugView, and nothing in
// this file runs when it is imported.

import * as d3 from "d3";
import { Group, Matrix3, Mesh, MeshBasicMaterial, type Object3D, Raycaster, Vector2 } from "three";
import type { Anchor, Cutout, ModelAsset, NavSpec, Vec3 } from "../render/Manifest";
import type { Renderer } from "../render/Renderer";
import { loadModel, type SceneAssets } from "../render/SceneAssets";
import type { HtmlSelection } from "../Scene";
import { CLICK_SLOP_PX, type Walk } from "../walk/Walk";
import { ModelCache } from "../world/ModelCache";
import { SceneDocument } from "../world/SceneDocument";
import type { SceneNode, SceneSelection } from "../world/SceneNode";
import { type Edge, edgesOf, formatPick, type Pick, pickResult, rectangle } from "./debug-math";
import { FlashMeter, MAX_FLASHES_PER_SECOND, relativeLuminance } from "./flash-meter";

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

export class DebugView {
  private readonly renderer: Renderer;
  private readonly canvas: HTMLCanvasElement;
  private readonly walk: Walk;
  /** The debug view's own tree of 3D nodes, beside the scene's. */
  private readonly document: SceneDocument;
  private readonly layers: Record<LayerKey | "pick", SceneSelection>;
  private readonly readout: d3.Selection<HTMLPreElement, unknown, null, undefined>;
  private readonly pickNote: d3.Selection<HTMLParagraphElement, unknown, null, undefined>;
  private readonly pickJson: d3.Selection<HTMLPreElement, unknown, null, undefined>;

  private readonly raycaster = new Raycaster();
  private pressedAt: { x: number; y: number } | null = null;
  // The previous pick, so that two clicks measure a distance: the check of a scan's scale against a
  // tape measure (docs/capture-tooling.md §5.1).
  private previousPick: Vec3 | null = null;

  // For the readout.
  private frameMs = 0;
  private sinceWritten = Number.POSITIVE_INFINITY;

  // The flash meter looks at a small copy of each frame: 32 × 18 cells is plenty to tell whether
  // a quarter of the picture changed brightness.
  private readonly flashMeter = new FlashMeter();
  private readonly thumbnail = document.createElement("canvas").getContext("2d", {
    willReadFrequently: true,
  });
  private flashes = 0;
  private warnedOfFlashes = false;

  constructor(parts: {
    renderer: Renderer;
    canvas: HTMLCanvasElement;
    assets: SceneAssets;
    walk: Walk;
    /** The scene's overlay: the debug panel is docked in it. */
    overlay: HtmlSelection;
  }) {
    const { renderer, canvas, assets, walk, overlay } = parts;
    const { manifest } = assets;
    this.renderer = renderer;
    this.canvas = canvas;
    this.walk = walk;
    if (this.thumbnail) {
      this.thumbnail.canvas.width = 32;
      this.thumbnail.canvas.height = 18;
    }

    // The debug view has a scene DOM of its own, beside the app's rather than inside it, so that
    // ScenePointer.ts never picks a debug mark: an axis must not take the hover from one of the scene's own marks.
    const rootObject = new Group();
    renderer.scene.add(rootObject);
    this.document = new SceneDocument(rootObject, {
      camera: renderer.camera,
      models: new ModelCache(loadModel),
    });
    const debug = this.document.selection;
    this.layers = {
      anchors: debug.append("group"),
      cutouts: debug.append("group"),
      floor: debug.append("group"),
      proxy: debug.append("group"),
      models: debug.append("group"),
      pick: debug.append("group"),
    };

    this.drawAnchors(manifest.anchors);
    this.drawCutouts(manifest.cutouts);
    this.drawFloorPlan(manifest.nav);
    if (assets.proxy) this.drawProxy(assets.proxy);

    // ---- The panel: a switch per layer, the pose and frame time, and the pick tool's result

    const { layers } = this;
    const panel = overlay
      .append("aside")
      .attr("class", "d3s-panel d3s-left d3s-scroll debug-panel")
      .attr("aria-label", "Debug view")
      .style("font-size", "13px");
    panel.append("strong").text("Debug view");
    const switches = panel.selectAll("label").data(LAYERS).join("label").style("display", "block");
    switches
      .append("input")
      .attr("type", "checkbox")
      .property("checked", true)
      .on("change", function (_event, d) {
        layers[d.key].attr("visible", this.checked);
      });
    switches.append("span").text((d) => ` ${d.label}`);
    this.readout = panel.append("pre").attr("class", "debug-readout");
    this.pickNote = panel
      .append("p")
      .attr("class", "debug-pick-note")
      .style("margin", "8px 0 0")
      .text("Click the collision proxy or a debug model to pick a point.");
    this.pickJson = panel.append("pre").attr("class", "debug-pick");
    panel
      .selectAll("pre")
      .style("margin", "4px 0")
      .style("font", "12px ui-monospace, monospace")
      .style("white-space", "pre-wrap")
      .style("user-select", "text");

    this.loadDebugModels(manifest.models);

    // The pick tool has its own listeners, because ScenePointer.ts reports clicks on scene nodes
    // only, and the proxy and debug models are not scene nodes of the app.
    canvas.addEventListener("pointerdown", this.onPointerDown);
    canvas.addEventListener("pointerup", this.onPointerUp);
  }

  // ---- Per frame: the readout. Written four times a second, so that it can be read.

  tick(dtSeconds: number): void {
    this.document.update(); // the anchor ids face the reader and keep their size
    this.frameMs += (dtSeconds * 1000 - this.frameMs) * 0.1; // smoothed over about ten frames
    this.sinceWritten += dtSeconds;
    if (this.sinceWritten < 0.25) return;
    this.sinceWritten = 0;
    // The pose as a scene.json view writes it: metres on the floor, radians.
    const { x, z, yaw, pitch } = this.walk.pose();
    const f = (n: number) => n.toFixed(3);
    this.readout.text(
      `pose  { "x": ${f(x)}, "z": ${f(z)}, "yaw": ${f(yaw)}, "pitch": ${f(pitch)} }\n` +
        `frame ${this.frameMs.toFixed(1)} ms\n` +
        `flashes in the last second: ${this.flashes}`,
    );
  }

  /**
   * Called right after each frame is drawn, while the canvas still holds it: copy it small, turn
   * each pixel into a luminance, and count flashes.
   */
  afterRender(nowMs: number): void {
    const { thumbnail } = this;
    if (!thumbnail) return;
    const { width, height } = thumbnail.canvas;
    thumbnail.drawImage(this.canvas, 0, 0, width, height);
    const { data } = thumbnail.getImageData(0, 0, width, height);
    const luminance = new Float32Array(width * height);
    for (let cell = 0; cell < luminance.length; cell++) {
      luminance[cell] = relativeLuminance(
        data[cell * 4] ?? 0,
        data[cell * 4 + 1] ?? 0,
        data[cell * 4 + 2] ?? 0,
      );
    }
    this.flashes = this.flashMeter.sample(luminance, nowMs);

    if (this.flashes > MAX_FLASHES_PER_SECOND && !this.warnedOfFlashes) {
      this.warnedOfFlashes = true; // once is enough; the panel keeps showing the count
      console.warn(
        `d3-scene: ${this.flashes} flashes in one second. WCAG 2.3.1 allows at most ` +
          `${MAX_FLASHES_PER_SECOND}, because flashing can trigger seizures. Slow the change ` +
          "down, make it smaller, or lower its contrast.",
      );
    }
  }

  // ---- Anchors: a group at each anchor's pose, holding its axes and its surface outline

  /** The view's height in CSS pixels changed; size="screen" labels depend on it. */
  resize(viewHeight: number): void {
    this.document.viewHeight = viewHeight;
  }

  private drawAnchors(manifestAnchors: Anchor[]): void {
    const anchors = this.layers.anchors
      .selectAll<d3.BaseType, Anchor>("group")
      .data(manifestAnchors, (d) => d.id)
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
      .attr("fill", COLOUR.surface)
      .attr("opacity", SEE_THROUGH);

    // Ids are <html> nodes in the anchors layer, so the layer's switch hides them with the rest.
    // Anchors at the same point (a station and one of its wells, say) share a label rather than
    // overprint. Labels let clicks through, so that one never covers a point someone wants to pick.
    const anchorsByPoint = d3.group(manifestAnchors, (anchor) => anchor.position.join(","));
    this.layers.anchors
      .selectAll<d3.BaseType, Anchor[]>("html")
      .data([...anchorsByPoint.values()])
      .join("html")
      .attr("class", "debug-label")
      .attr("position", (sharing) => sharing[0]?.position ?? [0, 0, 0])
      .attr("size", "screen")
      .text((sharing) => sharing.map((anchor) => anchor.id).join(" · "))
      .style("pointer-events", "none")
      .style("padding", "1px 4px")
      .style("border-radius", "3px")
      .style("background", "rgb(0 0 0 / 0.65)")
      .style("color", "#fff")
      .style("font", "11px ui-monospace, monospace")
      .style("white-space", "nowrap");
  }

  // ---- Cutouts: a group at each cutout's pose, holding a box or a sphere

  private drawCutouts(manifestCutouts: Cutout[]): void {
    const cutouts = this.layers.cutouts
      .selectAll<d3.BaseType, Cutout>("group")
      .data(manifestCutouts, (d) => d.id)
      .join("group")
      .attr("position", (d) => d.position)
      .attr("quaternion", (d) => d.quaternion);
    const cutoutColour = (d: Cutout) =>
      d.enabled === false ? COLOUR.cutoutDisabled : COLOUR.cutout;
    cutouts
      .selectAll<d3.BaseType, Cutout>("box")
      .data((d) => (d.shape === "box" ? [d] : []))
      .join("box")
      .attr("y", (d) => -d.size[1] / 2) // a box stands on y = 0; a cutout is centred on its position
      .attr("size", (d) => d.size)
      .attr("fill", cutoutColour)
      .attr("opacity", CUTOUT_OPACITY);
    cutouts
      .selectAll<d3.BaseType, Cutout>("sphere")
      .data((d) => (d.shape === "sphere" ? [d] : []))
      .join("sphere")
      .attr("scale", (d) => d.size[0]) // the unit sphere's diameter is 1; size[0] is the diameter
      .attr("fill", cutoutColour)
      .attr("opacity", CUTOUT_OPACITY);
  }

  // ---- Floor plan: one box along each side of each polygon

  private drawFloorPlan(nav: NavSpec): void {
    const floorEdges = [
      ...nav.walkable.flatMap((polygon) =>
        edgesOf(polygon).map((edge) => ({ ...edge, colour: COLOUR.walkable })),
      ),
      ...nav.obstacles.flatMap((polygon) =>
        edgesOf(polygon).map((edge) => ({ ...edge, colour: COLOUR.obstacle })),
      ),
    ];
    this.layers.floor
      .selectAll<d3.BaseType, Edge & { colour: string }>("box")
      .data(floorEdges)
      .join("box")
      .attr("position", (d) => d.position)
      .attr("ry", (d) => d.ry)
      .attr("size", (d) => [d.length + FLOOR_LINE, FLOOR_LINE, FLOOR_LINE])
      .attr("fill", (d) => d.colour)
      .attr("opacity", SEE_THROUGH);
  }

  // ---- Collision proxy. It is an arbitrary mesh, which no scene-node primitive can draw, so its
  // wireframe is a plain three.js copy put inside the layer's group. It is drawn over the scan as
  // the lines are: blended, not writing depth, after the splats (renderOrder 1, as SceneNode.ts).

  private drawProxy(proxy: Object3D): void {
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
    objectOf(this.layers.proxy).add(copy);
  }

  // ---- Debug models, loaded here and shown at the world origin (§13.1), each as it arrives

  private loadDebugModels(assets: ModelAsset[]): void {
    const { pickNote } = this;
    this.layers.models
      .selectAll<d3.BaseType, ModelAsset>("model")
      .data(
        assets.filter((model) => model.debug),
        (d) => d.id,
      )
      .join("model")
      .on("error", (event, d) =>
        pickNote.text(`Could not load the debug model "${d.id}": ${event.message}`),
      )
      .attr("href", (d) => d.url);
  }

  // ---- The pick tool

  private readonly onPointerDown = (event: PointerEvent) => {
    this.pressedAt = event.button === 0 ? { x: event.clientX, y: event.clientY } : null;
  };

  private readonly onPointerUp = (event: PointerEvent) => {
    const press = this.pressedAt;
    this.pressedAt = null;
    // A press that travelled is the end of a look-around drag (Navigation.ts), not a pick.
    if (!press || Math.hypot(event.clientX - press.x, event.clientY - press.y) >= CLICK_SLOP_PX) {
      return;
    }
    this.pick(event);
  };

  private pick(event: PointerEvent): void {
    const { camera } = this.renderer;
    const box = this.canvas.getBoundingClientRect();
    const at = new Vector2(
      ((event.clientX - box.left) / box.width) * 2 - 1,
      1 - ((event.clientY - box.top) / box.height) * 2,
    );
    this.raycaster.setFromCamera(at, camera);
    // Only what is drawn can be picked: a layer switched off is skipped (three.js would not).
    const targets = [this.layers.proxy, this.layers.models]
      .map(objectOf)
      .filter((object) => object.visible);
    const hit = this.raycaster.intersectObjects(targets, true)[0];
    if (!hit?.face) {
      this.pickNote.text(
        "Nothing to pick there: only the collision proxy and debug models are picked.",
      );
      return;
    }
    // The face normal is in the hit object's own frame; the normal matrix turns it into the world's.
    const normal = hit.face.normal
      .clone()
      .applyNormalMatrix(new Matrix3().getNormalMatrix(hit.object.matrixWorld));
    // A double-sided model can be hit from behind; the normal should face whoever clicked.
    if (normal.dot(this.raycaster.ray.direction) > 0) normal.negate();
    this.showPick(pickResult(hit.point.toArray(), normal.toArray(), camera.position.toArray()));
  }

  private showPick(result: Pick): void {
    const previous = this.previousPick;
    const [dx, dy, dz] = result.position.map((value, i) => value - (previous?.[i] ?? value));
    const distance = previous ? Math.hypot(dx ?? 0, dy ?? 0, dz ?? 0) : null;
    this.previousPick = result.position;
    const measured =
      distance === null ? "" : ` Distance from the previous pick: ${distance.toFixed(3)} m.`;

    // The spot, with the axes an anchor placed there would have.
    const marker = this.layers.pick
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
      .attr("fill", COLOUR.pick)
      .attr("opacity", SEE_THROUGH);

    const json = formatPick(result);
    const { pickNote } = this;
    this.pickJson.text(json);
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
    .attr("fill", (d) => d.colour)
    .attr("opacity", SEE_THROUGH);
}

/** The three.js object of the scene node a selection holds. d3 types its nodes as DOM elements. */
function objectOf(selection: SceneSelection): Object3D {
  return (selection.node() as unknown as SceneNode).object;
}
