import { Scene } from "d3-scene";

/**
 * Arrillaga Family Dining Commons: the scan, and the visualization drawn in it.
 *
 * Empty on purpose. The scan does not exist yet (scene.json is a placeholder with no splats), and
 * what is drawn here is Zane's to design. lib/examples/DemoScene.ts shows the pattern.
 */
export class Arrillaga extends Scene {
  static readonly manifestUrl = "./scenes/arrillaga/scene.json";
  static readonly title = "Arrillaga Family Dining Commons";
}
