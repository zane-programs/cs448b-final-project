import { DemoScene } from "./DemoScene";

/** The demo in the synthetic test room: a floor, a wall and a counter. The tests use this one. */
export class DemoRoom extends DemoScene {
  static readonly manifestUrl = "./scenes/test/scene.json";
}
