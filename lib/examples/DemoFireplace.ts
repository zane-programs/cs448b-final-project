import { DemoScene } from "./DemoScene";

/**
 * The demo in a real Gaussian splat: Spark's public fireplace sample, which `just assets-pull`
 * downloads. Development only; its licence is not stated, so it is never deployed.
 */
export class DemoFireplace extends DemoScene {
  static readonly manifestUrl = "./scenes/dev/scene.json";
}
