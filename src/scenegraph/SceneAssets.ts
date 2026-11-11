// scene.json → splats, cutouts, models, collision proxy (docs/architecture.md §5.2).
// Anchors are not created here: app.ts turns them into scene nodes with a D3 join.

import {
  SparkRenderer,
  SplatEdit,
  SplatEditRgbaBlendMode,
  SplatEditSdf,
  SplatEditSdfType,
  SplatMesh,
} from "@sparkjsdev/spark";
import type { Object3D, Scene } from "three";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { isPhone } from "../engine/Renderer";
import { type Cutout, parseManifest, type SceneManifest, type SplatAsset } from "./Manifest";

const DEFAULT_SOFT_EDGE = 0.02; // metres

/** What a scene.json names, loaded: the manifest, models and collision proxy, and the cutouts. */
export class SceneAssets {
  readonly manifest: SceneManifest;
  /** The scene.json models by id, less the `debug` ones, for <model src="id">. */
  readonly models: Map<string, Object3D>;
  readonly proxy: Object3D | null;
  private readonly cutouts: Map<string, SplatEdit>;
  private readonly scene: Scene;

  /**
   * Loads everything a scene.json names and adds the splats and the enabled cutouts to `scene`,
   * which must be the one Renderer made. Resolves when every file has loaded; `onProgress`
   * is called with a short sentence for the loading panel as it goes.
   */
  static async load(
    manifestUrl: string,
    scene: Scene,
    onProgress: (stage: string) => void,
  ): Promise<SceneAssets> {
    onProgress("Reading the scene description");
    const url = new URL(manifestUrl, document.baseURI).href;
    const response = await fetch(url);
    if (!response.ok) throw new Error(`could not load ${url} (HTTP ${response.status})`);
    let manifest: SceneManifest;
    try {
      manifest = parseManifest(await response.json(), url);
    } catch (error) {
      throw new Error(`${url} is not a valid scene.json:\n${messageOf(error)}`);
    }

    // Anti-aliasing is one setting for every splat in the scene, on the SparkRenderer.
    // A scan trained with anti-aliasing wants Spark's defaults; one trained without wants the
    // classic fixed blur instead.
    const spark = scene.children.find((child) => child instanceof SparkRenderer);
    if (!spark) throw new Error("SceneAssets.load needs the scene that Renderer made");
    spark.blurAmount = manifest.splatRender.antialiased ? 0.3 : 0;
    spark.preBlurAmount = manifest.splatRender.antialiased ? 0 : 0.3;

    // `debug` models are for the ?debug view, which loads them itself with loadModel().
    const modelAssets = manifest.models.filter((model) => !model.debug);
    const proxyUrl = manifest.nav.proxy;

    // Every file downloads at once; progress counts them as they finish.
    const total = manifest.splats.length + modelAssets.length + (proxyUrl ? 1 : 0);
    let finished = 0;
    const report = () => onProgress(`Loading the scene: ${finished} of ${total} files`);
    function track<T>(what: string, loading: Promise<T>): Promise<T> {
      return loading.then(
        (value) => {
          finished += 1;
          report();
          return value;
        },
        (error) => {
          throw new Error(`could not load ${what}: ${messageOf(error)}`);
        },
      );
    }
    report();

    const maxSh = isPhone() ? manifest.splatRender.maxSh.phone : manifest.splatRender.maxSh.desktop;
    const [splatMeshes, modelObjects, proxy] = await Promise.all([
      Promise.all(manifest.splats.map((asset) => track(asset.url, loadSplat(asset, maxSh)))),
      Promise.all(modelAssets.map((asset) => track(asset.url, loadModel(asset.url)))),
      proxyUrl ? track(proxyUrl, loadModel(proxyUrl)) : null,
    ]);

    // Splats are Spark objects in the three.js scene, not scene nodes: D3 never sees them.
    for (const mesh of splatMeshes) scene.add(mesh);

    const models = new Map<string, Object3D>();
    modelAssets.forEach((asset, index) => {
      const object = modelObjects[index];
      if (object) models.set(asset.id, object);
    });

    // The proxy is only ever raycast, never drawn, so it is not added to the scene. Nothing else
    // would compute its world matrices, which raycasting needs.
    proxy?.updateMatrixWorld(true);

    const cutouts = new Map<string, SplatEdit>();
    for (const cutout of manifest.cutouts) {
      const edit = makeCutout(cutout);
      cutouts.set(cutout.id, edit);
      if (cutout.enabled !== false) scene.add(edit);
    }

    return new SceneAssets(manifest, models, proxy, cutouts, scene);
  }

  /** Use SceneAssets.load(). */
  private constructor(
    manifest: SceneManifest,
    models: Map<string, Object3D>,
    proxy: Object3D | null,
    cutouts: Map<string, SplatEdit>,
    scene: Scene,
  ) {
    this.manifest = manifest;
    this.models = models;
    this.proxy = proxy;
    this.cutouts = cutouts;
    this.scene = scene;
  }

  setCutout(id: string, enabled: boolean): void {
    const edit = this.cutouts.get(id);
    if (!edit) throw new Error(`scene "${this.manifest.id}" has no cutout "${id}"`);
    // Spark looks for SplatEdit objects in the scene on every frame, so adding or removing one
    // is the whole toggle.
    if (enabled) this.scene.add(edit);
    else this.scene.remove(edit);
  }
}

async function loadSplat(asset: SplatAsset, maxSh: number): Promise<SplatMesh> {
  // A .rad built by build-lod is read by byte range, coarse levels first, and never in full.
  // Any other format (the test and dev scenes only) is downloaded whole and drawn whole, without
  // levels of detail. Spark 2.4.0 can build them after loading (`lod: true`), but then, about one
  // load in four, the first view stays stuck on the coarsest level, one grey blob over everything,
  // until the camera moves: a second level-of-detail update that lands before the first was ever
  // drawn is dropped (SparkRenderer.updateLodIndices). Paged files take a different path.
  const mesh = new SplatMesh(asset.paged ? { url: asset.url, paged: true } : { url: asset.url });
  if (asset.transform) {
    mesh.position.fromArray(asset.transform.position);
    mesh.quaternion.fromArray(asset.transform.quaternion);
    mesh.scale.setScalar(asset.transform.scale);
  }
  // Cap view-dependent colour (spherical harmonics); phones get a lower cap from scene.json.
  mesh.maxSh = maxSh;
  mesh.updateGenerator();

  await mesh.initialized;
  // For a paged file `initialized` resolves before anything has been fetched, so a wrong URL
  // would show as an empty scene and no error. Reading the file's header settles it.
  await mesh.paged?.getRadMeta();
  return mesh;
}

/** A SplatEdit that makes the splats inside one box or sphere disappear. */
function makeCutout(cutout: Cutout): SplatEdit {
  // MULTIPLY scales the colour and opacity of each splat inside the shape by the shape's own,
  // and the shape's opacity is 0. `softEdge` fades the boundary over that many metres.
  const edit = new SplatEdit({
    rgbaBlendMode: SplatEditRgbaBlendMode.MULTIPLY,
    softEdge: cutout.softEdge ?? DEFAULT_SOFT_EDGE,
  });
  const [width, height, depth] = cutout.size;
  let shape: SplatEditSdf;
  if (cutout.shape === "box") {
    shape = new SplatEditSdf({ type: SplatEditSdfType.BOX, opacity: 0 });
    shape.scale.set(width / 2, height / 2, depth / 2); // Spark reads a box's scale as half-extents
  } else {
    shape = new SplatEditSdf({ type: SplatEditSdfType.SPHERE, opacity: 0, radius: width / 2 });
  }
  shape.position.fromArray(cutout.position);
  shape.quaternion.fromArray(cutout.quaternion);
  edit.add(shape);
  return edit;
}

const gltfLoader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);

/** Loads a .glb, plain or meshopt-compressed. Draco and KTX2 are not wired up. */
export async function loadModel(url: string): Promise<Object3D> {
  return (await gltfLoader.loadAsync(url)).scene;
}

function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}
